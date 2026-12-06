# Caching Aggregated Data for Reports and Dashboards

An operational dashboard may show **pending order counts, daily revenue, fulfillment rates, and hourly charts**. An executive report, by contrast, requires **reconcilable figures for the entire period**, reloadable months later and able to explain why any number changed. Both read aggregated data; both can benefit from caching. Yet **their correctness contracts are not the same**.

For a dashboard, a metric delayed by a few seconds is acceptable if viewers know when it was last updated. For a settlement report, that same discrepancy can fail an audit or drive flawed financial decisions. Therefore, cache design cannot begin with “What should the TTL be?” or “Is Redis faster than PostgreSQL?”. You must first answer **what the metric means, which dataset it belongs to, as of what point in time, what decisions it informs, and when the authoritative source must be re-verified**.

The lesson **“Caching Aggregated Data for Reports and Dashboards”** sits in the **Business Design** chapter of the **DATA_CACHING** module. The module’s goal is learning how to design caches to **reduce latency and data source load** while managing **correctness, freshness, and capacity**—applying cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching with **Caffeine, Redis, and Spring Cache**, then measuring operational effectiveness. This lesson uses a multi-tenant commerce platform example to connect **KPI definitions and business boundaries** to concrete caching decisions.

## 1. Distinguishing “Dashboards” from “Reports”

Two interfaces that look similar can serve deeply different purposes.

| Perspective | Operational dashboard | Management/reconciliation report |
| --- | --- | --- |
| Users | Dispatchers, support, team leads, real-time managers | Finance, auditors, business owners, executives |
| Primary question | “What needs attention right now?” | “What happened during the period?” |
| Read frequency | Continuous, potentially every few seconds | Scheduled, on-demand, or file export |
| Freshness | Important, yet bounded lag is acceptable | Depends on type: provisional or finalized |
| Accuracy level | Can show provisional/estimated figures | Usually requires exactness, traceable to raw facts |
| Mutability of numbers | Can update within seconds | Must explain corrections and published versions |
| Behavior on source error | Can show stale numbers with a warning label | Never publish “final” without reconciliation |
| Suitable cache | Short-lived snapshot, cadence/event-driven refresh | Snapshot by period and published edition |

**Do not evaluate both use cases with a single hit-rate KPI.** A dashboard with a 99% hit rate that lags by 45 minutes may fail operations; a 100% fresh report that cannot reproduce a closed period’s numbers also fails requirements.

### Two examples

- **Customer support dashboard:** “87 orders awaiting reply” can refresh every 10 seconds; an `asOf` timestamp helps users understand the lag.
- **Monthly revenue report:** “Recognized revenue for November” requires refund/cancellation rules, exchange rates, recognition timing, formula version, and reconciliation trails. Do not simply raise TTL to 30 days and call it an immutable report.

## 2. Start from the Business Contract, Not Cache Technology

Before writing `@Cacheable`, product and engineering must agree on at least:

1. **Metric name:** `paid_order_count`, `gross_sales_minor`, or `net_revenue_minor`?
2. **Definition:** which transactions/orders count, and which statuses are excluded?
3. **Granularity (grain):** by tenant, day, merchant, product, channel?
4. **Time window:** timezone, inclusive start and exclusive end?
5. **Permission scope:** who may see the result; is masking/row-level security needed?
6. **Accuracy type:** exact at snapshot, exact per watermark, bounded-stale, or approximate?
7. **Update cadence:** continuous, every minute, batched, or post-close?
8. **Acceptable lag:** maximum commit-to-visible delay and how it is measured?
9. **Failure behavior:** serve stale with warning or fail as unavailable?
10. **Audit:** must figures be reproducible under the same definition six months later?
11. **Corrective events:** how are late payments, refunds, backdated events, or FX changes handled?
12. **Owner:** who approves the formula and owns discrepancies?

The contract can be expressed as:

```yaml
metric: paid_order_count
definitionVersion: 4
grain: [tenant, businessDate, currency]
timeBasis: payment_completed_at
timezone: Asia/Ho_Chi_Minh
includedStates: [PAID]
consistency: EXACT_AS_OF_WATERMARK
freshnessSloSeconds: 30
displayWhenStale: WARN_WITH_AS_OF
authoritativeSource: postgresql-order-ledger
owner: finance-analytics
```

This is an **illustrative contract specification**, not a system configuration file to create. Values must be confirmed by business owners; never assume `PAID` status alone fits every revenue type.

## 3. Facts, Dimensions, Measures, and Grain

A reporting system typically works with:

- **Fact:** a recordable business event or line item, such as a settled payment.
- **Dimension:** a grouping axis, such as tenant, merchant, category, sales channel, or date.
- **Measure:** a quantitative value such as amount, transaction count, or item quantity.
- **Grain:** what one row represents: an order, payment, order line, or daily summary.
- **Metric:** a business definition built atop facts/measures, e.g., net revenue after refunds.

### Wrong grain produces wrong aggregates even when caching works flawlessly

Suppose order O-42 has two installment payments:

```text
order O-42: total = 1,000,000 VND
payment P1: 400,000 VND
payment P2: 600,000 VND
```

Joining `orders` with `payments` and computing `SUM(order.total_minor)` can yield:

```text
O-42 joined P1 -> 1,000,000
O-42 joined P2 -> 1,000,000
SUM = 2,000,000 (WRONG)
```

You must choose the **right grain**: sum payment amounts from payment facts, or sum order totals at order grain after deduplication. Caching cannot fix broken joins.

### Why does grain relate to cache keys?

Two queries—“revenue by order” and “total payments collected”—may share the same date and tenant yet carry **different business meanings**. Never assign them the same key simply because both return a monetary total. Put `metricId` and `definitionVersion` in the namespace.

## 4. Build a KPI Catalog with Unambiguous Definitions

Several metric names are easily confused:

| Metric | Possible definitions | Mandatory questions |
| --- | --- | --- |
| Total orders | Count all orders created in period | Are drafts or cancelled orders included? |
| Paid orders | Count orders with status PAID | Do partial payments/refunds alter status? |
| Gross sales | Total transaction value before refunds | Based on order or payment events? |
| Net sales | Gross minus refunds/discounts per policy | How are fees, taxes, and chargebacks treated? |
| AOV | Eligible revenue / eligible order count | Do numerator and denominator share the exact same set? |
| Conversion rate | Conversions / eligible sessions | Visitor/session/user, deduplication, and bots? |
| Active customer | Customers performing a defined action | Daily/weekly/monthly window? |
| SLA breach rate | Breached tasks / total SLA-bound tasks | How are pauses, holidays, and timezones handled? |
| Inventory available | Quantity available at a point in time | Are reservations deducted; can it commit orders? |

**A KPI is a versioned contract**, not an SQL query name. When product changes the AOV formula, bump the cache schema/definition version and update historical interpretation, avoiding reading old numbers under a new formula.

## 5. Exactness Differs from Freshness

These two statements are not synonymous:

- “This number was **computed with exact precision** from data up to point T.”
- “This number reflects **all latest commits** at request time.”

A snapshot can be exact as of T=10:00 yet stale by T=10:05. Conversely, an estimate refreshed every 1 second remains **approximate**—freshness does not make it exact.

| Property | Question | Example |
| --- | --- | --- |
| Exactness | Does the calculation reflect the input dataset exactly or approximately? | Exact `COUNT DISTINCT` vs. HyperLogLog |
| Completeness | Up to what point have inputs been collected? | CDC watermark at 10:00:30 |
| Freshness | How recent is the result relative to now/commit? | Stale at most 20 seconds |
| Coherence | Do KPIs share the same snapshot/watermark? | Count and Sum from the same generation |
| Auditability | Can it be reproduced from source and formula version? | November report edition v5 |
| Authorization | Is it scoped properly to user/tenant? | Merchant A never sees B’s figures |

**A dashboard badge** can accept `bounded-stale`. **Remaining payment limits** must never be decided from an eventual Redis counter when invariants demand authoritative transactions.

## 6. When Are Figures “Provisional”, “Reconciling”, or “Final”?

A reporting metric can follow a lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Provisional
    Provisional --> Reconciling: Period ends
    Reconciling --> Final: Reconciliation passes and approved
    Reconciling --> Provisional: Missing data detected
    Final --> Corrected: Post-close adjustment found
    Corrected --> Final: Publish versioned corrected edition
```

For example:

- `PROVISIONAL`: today is not closed yet; late events still arrive.
- `RECONCILING`: verifying against payment providers/ledgers.
- `FINAL`: report closed under a specific policy.
- `CORRECTED`: published report requiring an adjusted edition.

**Never infer “FINAL” merely because TTL expired or midnight passed.** Finality is a business decision and reconciliation process, usually confirmed by an authorized person or job.

### Caching published reports

For closed reports, keys can be structured as:

```text
report:prod:v5:t:tenant-A:period:2026-11:
    edition:final-3:format:json
```

Instead of silently mutating `final-2`, publish `final-3` with a traceable audit trail. Line breaks are for readability; the actual key is one contiguous string.

## 7. Designing a Dashboard Response Contract

Instead of returning a “bare” number:

```json
{"paidOrderCount": 1250}
```

return a self-describing snapshot:

```json
{
  "dashboardId": "merchant-sales-overview",
  "dashboardVersion": 4,
  "scope": {
    "tenantId": "tenant-A",
    "merchantId": "merchant-17"
  },
  "window": {
    "timezone": "Asia/Ho_Chi_Minh",
    "businessDate": "2026-12-05",
    "fromUtc": "2026-12-04T17:00:00Z",
    "toUtcExclusive": "2026-12-05T17:00:00Z"
  },
  "snapshot": {
    "state": "PROVISIONAL",
    "asOf": "2026-12-05T03:00:30Z",
    "sourceWatermark": "sales-projection-1842",
    "hardExpiresAt": "2026-12-05T03:01:00Z"
  },
  "metrics": {
    "paidOrderCount": 1250,
    "paidTotalMinor": 386000000,
    "currency": "VND"
  }
}
```

Each field carries a distinct meaning:

- `asOf`: timestamp/snapshot reflected by the data, **not when the response was serialized**.
- `sourceWatermark`: pipeline progress per contract, with real operational meaning.
- `hardExpiresAt`: freshness limit that clients/caches must not extend when copying across tiers.
- `state`: business lifecycle state, not Redis hit status.
- `dashboardVersion`: definition/representation version.

If multiple metrics have different `asOf` values, **do not stamp a fake shared timestamp**. Either read a unified snapshot or attach per-metric metadata.

## 8. Consistent Snapshots Across Multiple KPIs

A dashboard often displays:

```text
Paid orders: 1,250
Total amount: 386,000,000 VND
Average order value: 308,800 VND
```

Here:

\[
AOV=\frac{386.000.000}{1.250}=308.800\text{ VND}
\]

If `paidOrderCount` comes from snapshot rev50 while `paidTotal` comes from rev51, AOV may correspond to **no valid business snapshot at all**.

### Three solutions

1. **Single physical query/snapshot:** compute COUNT and SUM in the same transactional source snapshot.
2. **Single materialized aggregate row:** update count/sum/revision in the same transaction.
3. **Watermarked metrics:** combine only when watermarks align, or explicitly display differences without claiming coherence.

```mermaid
flowchart TD
    UI[Dashboard request] --> Q[Query identity + authorization]
    Q --> S{Snapshot cache key}
    S -->|Hit: same generation| OUT[Return COUNT, SUM, AOV with shared asOf]
    S -->|Miss/stale| P[Projection/snapshot reader]
    P --> DB[(PostgreSQL / materialized view)]
    DB --> BUILD[Build single envelope with source watermark]
    BUILD --> PUT[Version-guarded cache put]
    PUT --> OUT
```

**A single cache entry for the whole dashboard** preserves coherence more easily; the trade-off is larger payloads and any change invalidating the entire snapshot. Caching per tile is flexible, provided you decide whether the UI may show metrics from different points in time.

## 9. Independent Widget or Whole-Integrity Report?

Design cache boundaries around **business rules**:

| Scenario | Suggested boundary |
| --- | --- |
| Open ticket count badge | Single independent metric key |
| AOV = SUM / COUNT | Single aggregate envelope holding numerator and denominator |
| 30-widget dashboard | Group widgets by freshness/cost profiles |
| Monthly report with totals + breakdown | Versioned/period-closed report snapshot |
| Top-K ranking + total revenue | Can cache separately, attaching `asOf`/watermark |
| Reconcilable/auditable financial totals | Materialized report snapshot from durable source |

**Do not cram every widget into one giant Redis value** if most change hourly while one changes every second. Conversely, do not split a tightly coupled metric across separate keys and pretend cross-key transactions exist.

## 10. Defining Business Time Windows

“Today” differs from “last 24 hours”:

- **Today in Vietnam business time:** `[2026-12-05 00:00+07, 2026-12-06 00:00+07)`.
- **Last 24 hours at T:** `[T-24h, T)`.
- **Revenue recognition date:** may depend on `paid_at`, `settled_at`, or accounting period.
- **Newly created orders:** may depend on `created_at`, not `paid_at`.
- **Closing date:** may follow a business calendar rather than strict calendar midnight.

In UTC for 2026-12-05 in Vietnam:

```text
fromUtc        = 2026-12-04T17:00:00Z
toUtcExclusive = 2026-12-05T17:00:00Z
```

In SQL, use half-open intervals:

```sql
WHERE paid_at >= :from_utc
  AND paid_at < :to_utc_exclusive
```

Never use `23:59:59.999` to represent end of day; precision and timezones can skip or double-count records.

### Timezones with DST

In timezones with daylight saving time, a local day can last **23 or 25 hours**. Convert two local midnights in the target timezone to UTC; never blindly add 86,400 seconds everywhere.

Cache keys must include **timezone or normalized UTC bounds**, along with which timestamp definition is used.

## 11. Distinguishing Event Time, Processing Time, and Business Time

A payment event can carry:

```text
order.created_at         = 2026-12-04T16:59:00Z
payment.completed_at     = 2026-12-04T17:01:00Z
cdc.observed_at          = 2026-12-04T17:01:15Z
consumer.processed_at    = 2026-12-04T17:02:30Z
settlement.business_date = 2026-12-06
```

These are **different timestamps with different meanings**. If “Revenue on Dec 05” uses `payment.completed_at`, this order belongs to Dec 05 Vietnam time. If based on business settlement date, it may belong to Dec 06.

**Changing time definitions alters all historical reports.** When changing formulas/periods, bump the metric version and decide whether to re-materialize historical snapshots or preserve historical publications.

## 12. Currency, Tax, Refunds, and Measurement Units

A monetary figure cannot be separated from **currency, accounting basis, and rounding policy**.

For example:

```text
Gross paid = 5,000,000 VND
Refunds    =   700,000 VND
Net paid   = 4,300,000 VND (under this assumed formula)
```

Yet many items cannot be handled by simple subtraction across all systems:

- Partial refunds per payment or line item.
- Chargebacks and unsettled funds.
- Tax/VAT calculated before vs. after discounts.
- Coupons funded by merchant vs. platform.
- Platform fees and payment processing fees.
- Multi-currency and **at which point in time** exchange rates apply.
- Distinct `AUTHORIZED`, `CAPTURED`, and `SETTLED` states.

### Formulas must be versioned

```text
netCollectedV1 = captured - refunds

netRecognizedRevenueV2 =
    recognizedGross - recognizedDiscount - recognizedRefund
    [per business-approved accounting standard]
```

Never share a single `netRevenue` key across both; define the metric, `minor` unit, and version explicitly.

### Precision and rounding errors

Never calculate exact financial amounts using uncontrolled binary floating-point types. Prefer integer minor units or exact decimals; enforce overflow, FX, rounding, and currency conversion rules in the domain layer.

For `AVG`, store `sum` and `count` and compute the weighted average:

\[
avg=\frac{\sum amount}{count}
\]

Never take an unweighted arithmetic mean of group averages having different record counts.

## 13. Reports Must Be Reproducible

Imagine a user downloads the **November report** on Dec 01, then downloads it again on Dec 15. A late refund arriving on Dec 05 can alter November’s numbers.

Two contracts can be valid:

1. **Dynamic reports:** each download snapshots the latest known figures and must state `asOf` and definition version.
2. **Published reports:** closed reports are stored by **edition ID**; corrections issue a new edition rather than silently overwriting the prior edition.

A published report should include:

```json
{
  "reportId": "monthly-sales",
  "definitionVersion": 5,
  "tenantId": "tenant-A",
  "period": "2026-11",
  "edition": 3,
  "state": "FINAL",
  "generatedAt": "2026-12-05T02:00:00Z",
  "sourceWatermark": "ledger-2026-12-05-0200",
  "checksum": "opaque-content-checksum",
  "totals": {
    "paidCount": 14821,
    "netPaidMinor": 4920000000
  }
}
```

When auditing is required, **published artifacts and manifests/checksums** belong in durable, version-controlled storage. Redis only accelerates reads; it must not be the sole store for final reports.

## 14. Cache Is Not a Data Warehouse or Ledger

Three tiers play distinct roles:

```mermaid
flowchart LR
    EV[Orders / payments / refunds] --> LEDGER[(Authoritative DB / ledger)]
    LEDGER --> PROJ[(Materialized reporting model)]
    PROJ --> CACHE[Redis shared snapshot cache]
    CACHE --> API[Dashboard / reporting API]
    API --> L1[Caffeine per JVM if appropriate]
    LEDGER --> AUDIT[Reconciliation / audit pipeline]
    PROJ --> AUDIT
```

- **Authoritative source:** decides facts and transactions.
- **Reporting projection/materialized model:** durably maintained structures supporting reporting queries and calculations.
- **Cache:** optimizes repeated reads, has TTL/eviction, and can vanish at any time.

Never use Redis `INCRBY` as the **sole** persistent record of settlement revenue. Redis can evict, be flushed, lose writes near failover, or be double-incremented by duplicate events. Auditable figures must be rebuildable from raw sources or officially recoverable projections.

## 15. Reference Architecture for Near-Real-Time Dashboards

A workable architecture:

```mermaid
flowchart TD
    W[Order/Payment writer] --> DB[(PostgreSQL transaction)]
    DB --> OUT[Transactional outbox / CDC]
    OUT --> CON[Projection consumer]
    CON --> P[(Reporting projection)]
    CON --> INV[Generation / invalidation event]
    UI[Dashboard clients] --> F[Authorized API facade]
    F --> L1[Caffeine snapshot L1]
    L1 -->|miss| L2[Redis snapshot L2]
    L2 -->|miss| P
    INV --> L2
    INV --> F
```

**Write** and **read** paths are independent pipelines:

- Writers commit authoritative facts.
- Projections ingest changes and derive metrics at defined milestones.
- Caches invalidate or switch generations once projections are updated properly.
- APIs read snapshots aligned with the freshness SLO.
- Caffeine across JVMs needs its own coherence mechanism if L1 is used.

An `OrderChanged` event **does not guarantee the projection has finished updating**, unless the event/contract explicitly carries that meaning. Emitting invalidation before the projection is ready allows miss-loaders to refill old projection data as stale.

## 16. Cache-Aside for a Dashboard Snapshot

Simple flow:

```text
readDashboard(scope, window):
    authorize(scope)
    key = canonicalDashboardKey(scope, window, version)

    cacheHit = readCache(key)

    if HIT and envelope meets freshness/consistency:
        return envelope

    if MISS or STALE:
        acquire bounded source load permit
        snapshot = projection.readCoherentSnapshot(scope, window)
        putIfAllowedAndNotOlder(key, snapshot)
        return snapshot

    if CACHE_UNAVAILABLE:
        bounded fallback to projection/source
        or return explicit degraded/unavailable
```

**Use cache-aside only if the source path fits capacity budgets when the cache is cold.** If loading one dashboard takes 5 seconds scanning 20 large tables, a Redis outage can crash the database. In that case, materialized read models take priority over adding a TTL.

## 17. SQL Example at the Right Grain

Suppose the `payments` table has one row per **payment attempt** with that payment’s own amount:

```sql
SELECT
    COUNT(*) AS captured_payment_count,
    COALESCE(SUM(p.amount_minor), 0) AS captured_total_minor,
    COUNT(DISTINCT p.customer_id) AS unique_payers
FROM payments p
WHERE p.tenant_id = :tenant_id
  AND p.merchant_id = :merchant_id
  AND p.currency = :currency
  AND p.status = 'CAPTURED'
  AND p.captured_at >= :from_utc
  AND p.captured_at < :to_utc_exclusive;
```

Facts to verify:

- One order can have multiple captures; `captured_payment_count` **is not order count**.
- `COUNT(DISTINCT customer_id)` ignores NULLs under SQL semantics.
- `SUM` over zero rows returns NULL without `COALESCE`.
- Filtering only captured payments does not deduct refunds.
- Payments may be corrected/reversed; definitions must specify how.
- A point-in-time query does not guarantee the projection has ingested all recent events.
- Indexing/partitioning speeds up sources without altering semantics.

**Optimize aggregate queries via indexing/materialization before adding a cache if recomputation costs exceed budgets.**

## 18. Materialized Aggregate Rows per Tenant/Day

Instead of scanning millions of transactions per request:

```sql
CREATE TABLE merchant_daily_sales (
    tenant_id            UUID NOT NULL,
    merchant_id          UUID NOT NULL,
    business_date        DATE NOT NULL,
    currency             VARCHAR(3) NOT NULL,
    definition_version   INTEGER NOT NULL,
    captured_count       BIGINT NOT NULL,
    captured_total_minor NUMERIC(30,0) NOT NULL,
    projection_revision  BIGINT NOT NULL,
    updated_at           TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, merchant_id, business_date,
        currency, definition_version
    )
);
```

This table is an **illustrative schema**. Choose column types, indexing, transaction isolation, partitioning, and revision generation suited to your production system.

An API reading 7 days can aggregate 7 daily rows instead of scanning all payment facts:

```sql
SELECT
    COALESCE(SUM(captured_count), 0) AS count,
    COALESCE(SUM(captured_total_minor), 0) AS total_minor
FROM merchant_daily_sales
WHERE tenant_id = :tenant_id
  AND merchant_id = :merchant_id
  AND business_date >= :first_date
  AND business_date < :last_date_exclusive
  AND currency = :currency
  AND definition_version = :definition_version;
```

**Do not assign a single revision to claim “all 7 days are mutually consistent” if each row has its own independent revision.** Use a shared projection watermark or transactional snapshot depending on dashboard requirements.

## 19. Incremental Updates Help, Yet Require Invariants

A new payment fact may apply:

```text
capture_count += 1
captured_total_minor += amount_minor
```

Yet changes are not limited to INSERTs:

- Payment transitions CAPTURED → REVERSED.
- Amounts adjusted via valid corrections.
- Merchant/category/tenant attribution reassigned.
- Refunds occurring on a different date than capture.
- Payment events arriving duplicated or out of order.
- Historical data backfills after projections closed.

### Do not treat deltas identically across all metrics

| Metric | Relatively simple delta? | Conditions |
| --- | --- | --- |
| COUNT captures | Yes | Know old/new membership and event idempotency |
| SUM captured amount | Yes | Know signed delta/currency and transaction basis |
| AVG captured amount | Yes if keeping sum + count | Never update a pre-rounded average directly |
| COUNT DISTINCT customers | Harder | Requires membership/reference counts or recomputation |
| MIN/MAX | Hard on extremum removal | Must find next extremum |
| Top 10 products | Needs index/ranking | Late changes, ties, and validation |
| Percentile p95 | Never update via `p95 += delta` | Requires distributions/sketches/materialization |
| Conversion rate | Depends on two source sets | Numerator and denominator must stay aligned |

For some metrics, **cache-aside invalidation and recomputation** carry lower total risk cost than intricate incremental updaters.

## 20. Event Delivery: At-Least-Once Does Not Mean Apply-Once

A consumer receives `PaymentCaptured(E-123)`:

```text
T0 consumer processes event E-123: counter += 1
T1 consumer crashes before ACK
T2 broker redelivers E-123
T3 consumer processes again: counter += 1
```

That causes **double counting** without idempotency. Redis `INCRBY` is atomic on a single key, yet has no knowledge of whether an event was already applied.

A resilient pipeline needs:

- Event ID or business deduplication identity.
- Awareness of old/new states and source revisions.
- Dedup check + delta application inside the same transaction/atomic scope.
- Dedup retention long enough to cover the replay window.
- Gap/reordering handling.
- Reconciliation against the authoritative source.
- Recovery when projection/cache state is lost.

Never claim end-to-end exactly-once merely because a broker offers an “exactly-once” feature within a narrow scope. **DB, broker, projection, and Redis are separate state domains.**

## 21. Place Idempotency in a Durable Read Model

A safer pattern than treating Redis as a ledger:

```text
Projection DB transaction:
    verify event_id not applied
    verify source revision/transition
    update materialized daily bucket
    insert processed_event_id
    commit

After commit:
    emit DashboardProjectionUpdated(revision)
    invalidate/bump Redis cache generation
```

If a crash occurs after projection commit yet before Redis invalidation, the event needs **retry or reconciliation**. Redis may hold the old snapshot during the published stale window; strict SLOs require revision guards/version checks.

### SQL outline, not a complete implementation

```sql
BEGIN;

INSERT INTO applied_reporting_events(event_id, tenant_id)
VALUES (:event_id, :tenant_id)
ON CONFLICT DO NOTHING;

-- Update aggregate only when event_id was genuinely inserted.
-- Prior to updating, verify valid old/new state and revision.

UPDATE merchant_daily_sales
SET captured_count = captured_count + :count_delta,
    captured_total_minor = captured_total_minor + :amount_delta,
    projection_revision = projection_revision + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND merchant_id = :merchant_id
  AND business_date = :business_date
  AND currency = :currency
  AND definition_version = :definition_version;

COMMIT;
```

**Do not copy-paste this SQL as a complete idempotent transaction.** It omits gating the update on dedup insert success, missing-row creation, old/new state transitions, event ordering, and version gaps. It merely outlines operations to bind within a properly guarded transaction.

## 22. Late Events and Corrections to Past Periods

A payment occurs on Nov 30 yet the CDC consumer processes it on Dec 02:

```text
eventTime   = 2026-11-30T16:00:00Z
processTime = 2026-12-02T03:00:00Z
```

If business date follows capture time, this affects the **November bucket** even though the event arrived in December.

Decide:

1. Are old buckets still open for updates?
2. If already closed, issue an **adjustment entry or new edition**?
3. Should last month’s dashboard change automatically or show “corrected”?
4. Which cache key versions need invalidation?
5. Must already-exported reports be re-run?
6. Who gets notified of discrepancies?

**Do not purge historical data simply because a TTL expired** and assume late events no longer matter. TTL is a cache attribute; fact/report lifecycles are business rules.

## 23. Dashboard Invalidation Is a Dependency Problem

A single new payment can affect:

```text
merchantTodayTotal
merchantTodayCount
tenantTodaySummary
channelTodayRevenue
merchantWeekTotal
productTopK
monthlyProvisionalReport
...
```

```mermaid
flowchart TD
    E[PaymentCaptured / Refunded] --> DAILY[Daily merchant bucket]
    DAILY --> T[Tenant dashboard]
    DAILY --> M[Merchant dashboard]
    DAILY --> W[Weekly report]
    E --> TOP[Product ranking projection]
    TOP --> T
    TOP --> M
```

**One source change can affect many query keys.** Never delete only `paymentById` and expect every widget to update automatically.

### Two invalidation models

- **Targeted eviction:** derive affected dashboard/metric scopes from the event and delete matching keys.
- **Generation-based namespace:** advance the generation of a domain scope; old-generation keys become unreachable and age out via TTL.

Both require clear semantics for “to which revision has the projection updated” and handling stale-load races.

## 24. Generation-Based Keys Avoid Deleting Thousands of Filter Variants

A dashboard supporting category, channel, and date filters generates many cache keys. Instead of wildcard scans:

```text
generation:
  report-gen:t:A:merchant:17:daily-sales -> 1842

snapshot:
  report:v5:t:A:m:17:g:1842:q:<canonical-filter-hash>
```

Once the projection updates for that scope:

```text
new projection revision 1843
-> publish generation 1843
-> subsequent reads use key g:1843
-> key g:1842 ages out via TTL/eviction
```

Conditions:

- Generations originate from a trustworthy source.
- Advancing generation **never precedes** the projection reaching sufficient freshness, or readers will fill old snapshots into the new generation.
- Generations never reset backward to resurrect old cache keys.
- Caffeine L1 does not retain old generations past the freshness budget.
- Memory headroom accommodates two generations coexisting briefly.
- Query params are always canonicalized and properly scoped.

**Generations do not create cross-Redis-Cluster/DB transactions.** They are a versioning/invalidation pattern, not an absolute correctness guarantee.

## 25. Cache Keys: Metric, Scope, Time, View, and Version

Sample logical identity:

```text
namespace:
  domain = merchant-analytics
  env = prod
  report = daily-sales
  definitionVersion = 5
  representationVersion = 3

scope:
  tenantId = A
  merchantId = 17
  visibility = merchant-owner

time:
  businessDate = 2026-12-05
  timezone = Asia/Ho_Chi_Minh

filters:
  currency = VND
  channel = ONLINE
  status = CAPTURED
```

Canonicalized key:

```text
analytics:prod:daily-sales:dv5:rv3:t:A:m:17:
role:owner:d:2026-12-05:tz:Asia_Ho_Chi_Minh:
cur:VND:channel:ONLINE:state:CAPTURED
```

Line breaks are for display only. In code, keys are single strings or canonical hashes with verified scope components.

### Do not replace authorization with permission fields in keys

`role:owner` helps only when representations differ across roles. If a user’s access is revoked, a key carrying their old role **does not verify** whether the request remains authorized. Authorization must execute at an always-called boundary, **before cache hits**.

When aggregates depend on complex visibility rules, consider including a **policy version/scope ID** in keys or avoiding shared caches for sensitive representations.

## 26. Normalize Filters to Prevent Key Explosion

Two filter sets can be equivalent:

```text
statuses = [CAPTURED, SETTLED]
statuses = [SETTLED, CAPTURED]
```

If order merely represents a set of statuses, normalize by sorting/deduplicating before key generation. However, some parameters are **order-sensitive**, such as sort priority and top-K tie-breakers.

Rules:

1. Validate permitted dimensions.
2. Normalize enum casing per domain rules.
3. Sort collections when semantics are set-based.
4. Distinguish missing, null, and empty filters.
5. Normalize time windows by timezone/UTC.
6. Include formula/metric schema version.
7. Encode/escape segments to prevent collisions.
8. Use stable hashing for long query fingerprints; never use runtime `Object.hashCode()` when keys must remain stable across JVMs.
9. Keep PII, tokens, and sensitive raw queries out of keys and logs.
10. Restrict caching of query combinations that rarely repeat.

### Illustrative key cardinality

Suppose 100 tenants × 50 merchants × 7 days × 3 currencies × 4 channels:

\[
100\times50\times7\times3\times4=420.000
\]

That is **420,000 potential keys**, before counting metrics, versions, or filters. Not every key merits materialization. Use frequency-based admission, per-region/tenant budgets, and monitor cache hits vs. memory.

## 27. Zero, Null, Missing, and Unavailable Must Stay Distinct

When a dashboard starts a new day:

```json
{"paidOrderCount":0,"paidTotalMinor":0}
```

that can be a **valid snapshot**. If Redis lacks an entry, that is `CACHE_MISS`; if Redis times out, that is `CACHE_UNAVAILABLE`; if the merchant does not exist, that is `NOT_FOUND`.

| Outcome | Meaning | Behavior |
| --- | --- | --- |
| `FOUND(count=0)` | Valid zero metric | Cacheable |
| `FOUND(total=0)` | Zero sum per formula | Cacheable |
| `NOT_FOUND(merchant)` | Merchant does not exist | Short negative cache TTL if appropriate |
| `CACHE_MISS` | No aggregate entry cached yet | Load source within budget |
| `CACHE_UNAVAILABLE` | Cache backend error | Bounded fallback or degraded |
| `SOURCE_UNAVAILABLE` | Source cannot verify | Never fabricate 0 |
| `INSUFFICIENT_DATA` | Insufficient inputs to compute metric | Explicit domain state, never fabricate 0 |

SQL normally returns `COUNT(*)=0` yet `SUM(amount)` over an empty set is `NULL` without `COALESCE`. Business logic must define NULL/0 mapping explicitly instead of treating every null as “do not cache”.

### Clear domain interface

```java
sealed interface DashboardResult
    permits DashboardFound, DashboardMissing, DashboardUnavailable {}

record DashboardFound(DashboardSnapshot snapshot)
    implements DashboardResult {}

record DashboardMissing(String reason)
    implements DashboardResult {}

record DashboardUnavailable(String reason)
    implements DashboardResult {}
```

This models domain outcomes, not an invitation to cache `DashboardUnavailable` as a normal report. Infrastructure errors must be classified and governed by separate deadlines.

## 28. TTL Must Pair with `asOf` and Hard Deadlines

Suppose:

```text
T=0  projection materialized through sourceWatermark 1842
T=1  Redis L2 stores snapshot, physical TTL 60s
T=55 Caffeine L1 pulls snapshot via Redis
T=60 business hard freshness deadline
T=70 L1 still retains entry if expireAfterWrite 30s started at T=55
```

If readers check only L1’s physical TTL, stale numbers can be served until T=85.

**Retain source metadata:**

```json
{
  "sourceWatermark": "1842",
  "asOf": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "metrics": {"paidCount":1250}
}
```

When copying L2 → L1, **never reset `asOf` or `hardExpiresAt` to promotion time**. Physical TTL manages memory cleanup; hard freshness dictates **whether the value remains valid for business use**.

### Soft TTL and hard TTL

- **Soft TTL:** when background refresh should start; snapshots may still be served during reload if policy allows.
- **Hard TTL:** beyond this point, the snapshot must not be served as a valid policy-compliant value.

If a dashboard tolerates 30s staleness while refreshing takes 10s, refresh can start ahead of expiry with single-flight. For a “FINAL” report, revalidation relies not on short TTLs but on **published editions/versions**.

## 29. Do Not Set One TTL for All Metrics

An illustrative **policy proposal for discussion, not a mandatory standard**:

| Metric/result type | Update behavior | Cache strategy |
| --- | --- | --- |
| Dashboard ticket backlog | Changes continuously | 5–15s refresh, short TTL, show `asOf` |
| Open daily revenue | Continuous events/corrections | Projection + invalidation, bounded stale |
| Unique visitors this week | Approximate acceptable | Bucketed HLL/sketches + error disclosure |
| Closed monthly totals | Rarely changes; versioned corrections | Immutable/versioned snapshots |
| Hourly top-product rankings | Shifts with traffic | Cadence refresh, bounded top-K |
| 1-million-row CSV report | On-demand/published export | Object storage artifact; cache metadata/job status |
| Sellable inventory count | Real-time transactions | Cache is hint only; verify source at commit |

TTLs must reflect **business SLOs + update propagation lag + load budgets**, not merely “the data usually changes slowly”.

## 30. Scheduled Snapshots vs. Event-Driven Refreshes

At least three snapshot update strategies exist:

1. **On-demand cache-aside:** query upon miss.
2. **Scheduled refresh:** precompute every N seconds/minutes.
3. **Event-triggered refresh/invalidation:** update when the source changes.

### Scheduled refresh

Suits heavily viewed dashboards where fixed-window lag is acceptable:

```text
00:00 snapshot gen100
00:01 snapshot gen101
00:02 snapshot gen102
...
```

Pros: steady API hits, minimal miss storms. Cons: snapshots begin aging immediately after refresh; delayed/failed jobs make all dashboards lag. Requires heartbeats/watermarks and alerts.

### Event-triggered refresh

Suits moderate change rates requiring quick reflection. However, refreshing expensive dashboards on every single event causes **refresh storms**. Debounce/coalesce per scope, maintain incremental materialized aggregates, or route through bounded queues.

### Hybrid

Many systems combine:

```text
event-driven projection update
    -> invalidate or bump generation
    -> readers load fresh snapshot
scheduled reconciliation
    -> repair drift from missed/reordered events
```

**No strategy removes the need to verify the freshness of displayed figures.**

## 31. Redis Snapshot Cache and Caffeine L1

Two-tier architecture:

```mermaid
flowchart LR
    A[API JVM A] --> CA[Caffeine A]
    B[API JVM B] --> CB[Caffeine B]
    C[API JVM C] --> CC[Caffeine C]
    CA --> R[Redis shared snapshots]
    CB --> R
    CC --> R
    R --> P[(Reporting projection)]
```

Benefits:

- Caffeine eliminates Redis round trips for hot dashboards inside a JVM.
- Redis shares snapshots across multiple instances.
- Reporting projections avoid expensive raw-table scans.
- Proper TTL/invalidation maintains freshness and bounds source load.

Risks:

- Redis `DEL` **does not automatically** clear Caffeine across JVMs.
- Multiple JVMs missing L2 simultaneously can still hit the projection together.
- Different JVMs can temporarily hold different snapshot revisions.
- L2→L1 promotion can extend source age if mishandled.
- Local L1 multiplies RAM usage by instance count.
- Redis Cluster shards/replicas/failovers mean it is a cache, not durable storage.
- Two `CacheManager` beans do not automatically form an L1→L2 pipeline.

**Add tiers only when marginal latency/QPS gains outweigh memory, coherence, and incident complexity.**

## 32. Spring Cache: Annotation Option for Simple Read Models

For snapshots already materialized in a reporting projection, a simple cached reader can use `@Cacheable`:

```java
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record DashboardQuery(
    UUID tenantId,
    UUID merchantId,
    LocalDate businessDate,
    String currency,
    int definitionVersion
) {}

record DashboardSnapshot(
    long paidCount,
    java.math.BigInteger totalMinor,
    String sourceWatermark,
    java.time.Instant asOf,
    java.time.Instant hardExpiresAt
) {}

@Service
class CachedDashboardReader {
    private final ReportingProjectionRepository repository;

    CachedDashboardReader(ReportingProjectionRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "redisCacheManager",
        cacheNames = "merchantDashboardV5",
        key = "#p0.tenantId().toString() + ':'"
            + " + #p0.merchantId().toString() + ':'"
            + " + #p0.businessDate().toString() + ':'"
            + " + #p0.currency() + ':'"
            + " + #p0.definitionVersion()"
    )
    public DashboardSnapshot read(DashboardQuery query) {
        return repository.loadCoherentSnapshot(query);
    }
}
```

This is a **declarative sketch** requiring real repositories/interfaces, serializers, Redis cache configuration, and dependency injection. Never assume a snapshot is fresh enough solely because `@Cacheable` returned a hit.

### Handling hard freshness requirements

Standard Spring annotations do not inspect `hardExpiresAt` inside cached values on each hit. When per-request validation is required:

- Build an adapter offering `readValidSnapshot` with explicit outcomes.
- Keep physical TTLs within hard deadlines, accounting for refresh/promotion.
- Include version/generation in cache keys and validate them in the facade.
- Bypass annotations when consistency/admission logic is complex.

**Do not stuff transactions, generations, and security logic into SpEL key expressions.** An explicit domain service/adapter is far easier to test.

## 33. Authorization Must Execute Before the Cached Reader

Dangerous bug:

```java
@Cacheable(cacheNames = "merchantDashboard", key = "#merchantId")
public DashboardSnapshot read(UserPrincipal actor, UUID merchantId) {
    authorization.assertCanReadMerchant(actor, merchantId);
    return repository.loadSnapshot(merchantId);
}
```

On cache hits, **the method body may not execute**, bypassing body-only authorization. Keying solely by `merchantId` also drops tenant and visibility scope.

### Separating facade and reader

```java
@Service
class DashboardFacade {
    private final DashboardAuthorization authorization;
    private final CachedDashboardReader cachedReader;

    DashboardFacade(DashboardAuthorization authorization,
                    CachedDashboardReader cachedReader) {
        this.authorization = authorization;
        this.cachedReader = cachedReader;
    }

    public DashboardSnapshot view(UserPrincipal actor,
                                  DashboardQuery query) {
        authorization.assertCanRead(actor, query.tenantId(),
                                    query.merchantId());
        return cachedReader.read(query);
    }
}
```

Every request passes through the facade, even when Redis hits. If permissions vary by **column/field/metric**, cached payloads/keys must reflect access levels or cache only properly partitioned data; never share raw sensitive aggregates across all actors.

### Aggregated data can still be sensitive

Even `COUNT=1` can disclose an event for a small group. Domain privacy policies may require **suppressing small cells, rounding, adding noise, or enforcing granular permissions**. Apply those policies consistently on both cache hits and misses.

## 34. Redis Cluster: Hash Slots Do Not Make Dashboards Atomic

If a snapshot is split across multiple Redis keys:

```text
dash:{tenant-A:merchant-17}:count
dash:{tenant-A:merchant-17}:total
dash:{tenant-A:merchant-17}:revision
```

Hash tags keep keys in the **same Redis Cluster slot**, enabling slot-scoped Lua/transactions in certain setups. Still:

- Keys across slots fail multi-key commands with `CROSSSLOT`.
- Even in one slot, Redis transactions **are not transactional with PostgreSQL**.
- Failover can drop under-replicated writes.
- Caffeine L1 instances across JVMs remain independent.
- Broad hash tags like `{tenant-A}` for all reports of tenant A can create **hot slots**.

Many dashboards are simpler as **one unified snapshot envelope** under a single key, returning all metrics at the same revision together. If payloads grow too large or change at divergent rates, design explicit decomposition with clear consistency contracts.

## 35. Why Not Use Redis `INCRBY` for Closed-Period Reports?

Redis `INCRBY`/`HINCRBY` and Lua are great for high-throughput counters. Yet **atomic updates on one key** do not equal **business-level apply-once**.

Example:

```redis
INCRBY "sales-count:{tenant-A:2026-12-05}" 1
```

Duplicate event deliveries double-increment the counter. If the key gets evicted, `INCRBY` on a missing key restarts from 0, losing the authoritative baseline. If count and sum live on separate keys/shards, network failures can split updates.

### When are Redis counters appropriate?

Better suited for:

- Monitoring/estimated metrics tolerant of reconciliation.
- Ephemeral rate counters.
- Fast read copies of projections backed by rebuild pipelines.
- Counters updated by deduplicated/ordered pipelines with version/fencing.

Never use them as the **sole source** for auditable financial reports. When exactness is required, figures must be rebuildable from facts or transactionally maintained projections with reconciliation.

## 36. Stale Fill: Old Numbers Resurrecting After Invalidation

Timeline:

```mermaid
sequenceDiagram
    participant R as Reader A
    participant P as Projection
    participant W as Writer/consumer
    participant C as Redis snapshot cache
    R->>P: Load dashboard at gen 17
    P-->>R: count=1250, gen17
    W->>P: Publish gen18 count=1251
    W->>C: Invalidate gen17 key
    R->>C: PUT count=1250 gen17 after invalidate
    Note over C: Can resurrect stale entry
```

A 400ms load easily spans a projection update.

### Ways to reduce risk

- Use **versioned/generation keys** and check current generation before serving.
- Use **version-aware put/CAS** on cache entries.
- Retain a **revision floor/tombstone** when stale fills must be blocked after value deletion.
- Enforce hard deadlines on snapshots.
- Re-read projections if candidate versions fall below required revisions.
- For read-your-writes, pass **`minRevision`** on requests so older copies are rejected.
- Run reconciliation to recover from lost invalidations/events.

**Never pick a single order’s revision** as the revision for an entire multi-order dashboard. Revisions must represent the relevant **reporting projection/scope**.

## 37. Cache Stampedes After Refresh or Concurrent Dashboard Opens

Suppose:

```text
12 JVMs
3,000 dashboard reads/s
On snapshot miss, projection query takes 400ms
```

Within 400ms, arrivals can reach:

\[
3.000\times0{,}4=1.200\text{ request arrivals}
\]

If each JVM uses Caffeine per-key single-flight, an ideal wave drops to roughly **12 loads**, though not automatically 1 load cluster-wide.

### Mitigations

1. **Precompute** snapshots on schedule for frequently viewed dashboards.
2. **Single-flight** by exact dashboard key inside each JVM.
3. **Redis L2** shares snapshots once populated.
4. **Cross-JVM coalescing** when source cost justifies coordination overhead.
5. **Source bulkheads/semaphores** cap concurrent loads.
6. **TTL jitter** keeps multiple widgets from expiring together.
7. **Stale-while-revalidate** strictly within soft/hard freshness budgets.
8. **Bounded retries, follower wait deadlines, and circuit breakers.**
9. **Avoid refreshing every dashboard on every event** when debouncing/materialization works.

Thousands of users opening the same report should never trigger thousands of redundant SQL scans.

## 38. Fault Tolerance: Cache Unavailable Does Not Mean Report Equals Zero

Outcomes to classify:

```text
HIT_VALID(snapshot)
MISS
HIT_STALE(snapshot, deadline)
CACHE_UNAVAILABLE(error)
PROJECTION_UNAVAILABLE(error)
SOURCE_UNAVAILABLE(error)
REPORT_NOT_READY(state)
FORBIDDEN(scope)
```

When Redis times out:

- Never return `paidCount=0` simply because cache lookup failed.
- Never unleash all 3,000 requests/s onto the DB unthrottled.
- If a stale snapshot sits within the **hard deadline** and policy permits, return it with `asOf`/warning.
- If the dashboard cannot verify the source and has no valid snapshot, return an explicit degraded/unavailable state.
- If a report is still closing and has not reached FINAL, never publish provisional figures labeled FINAL.
- Enforce source/retry caps to protect projections/DBs during outages.

### Example degraded response

```json
{
  "state": "DEGRADED",
  "message": "Latest reporting snapshot is temporarily unavailable",
  "lastKnownAsOf": "2026-12-05T03:00:00Z",
  "metrics": null
}
```

This is one possible contract shape, not a mandate that all APIs use identical HTTP codes. Whenever stale values are served, responses must clearly distinguish **provisional display from confirmed values** so users do not overcommit decisions.

## 39. Large Reports Should Not Be Stuffed Whole into Redis

A 500 MB CSV report or multi-million-row table differs fundamentally from a 2 KiB JSON snapshot.

**Never automatically cache whole large files in one Redis String** because:

- Redis RAM is expensive and constrained per node/shard.
- Network/serialization spikes p99 latency.
- Evicting giant files can displace many hot entries.
- Giant reads/writes cause memory/latency spikes.
- Copying huge files into JVM Caffeine harms GC.
- Published reports need durability/auditing, which Redis does not provide as primary storage.

A better architecture:

```text
Report generation job
    -> authoritative reporting projection
    -> generate object in durable object storage
    -> publish report edition metadata
    -> Redis/Caffeine cache metadata/status/download manifest
    -> short-lived authorized download URL per policy
```

Caching **metadata/job states and previews** yields major gains without stuffing full artifacts into memory. Download permissions must be checked every time per policy, not inferred from unscoped cache keys.

## 40. Parameterized Report Caching Can Struggle with Hit Rates

An endpoint allowing:

```text
from=arbitrary timestamp
to=arbitrary timestamp
filter=arbitrary query
groupBy=arbitrary dimensions
sort=arbitrary order
```

can produce **millions of combinations**, mostly single-use. Caching every new result only to evict it shortly causes memory churn with minimal source load relief.

### Options

- Whitelist commonly repeated report shapes.
- Canonicalize filter sets.
- Replace arbitrary rolling windows with predefined daily/hourly buckets where appropriate.
- Materialize frequently queried dimensions.
- Cache **reusable sub-aggregates** instead of arbitrary ad-hoc queries.
- Apply admission based on expected reuse, load cost, and size.
- Enforce `maximumWeight`/TTLs and per-tenant quotas.
- Use asynchronous report generation for rare, very expensive queries.

**Optimizing queries with caches must consider the hit-rate curve against memory budgets, not just small payloads.** Millions of `count=0` entries still consume substantial RAM in keys, metadata, and overhead.

## 41. Approximate Problems: Unique Counts and Top-K

### Unique users

Exact `COUNT(DISTINCT user_id)` can be expensive at scale. Redis HyperLogLog provides **cardinality estimates**:

```redis
PFADD "unique-users:{tenant-A:2026-12-05}" "u-1"
PFADD "unique-users:{tenant-A:2026-12-05}" "u-2"
PFCOUNT "unique-users:{tenant-A:2026-12-05}"
```

Caveats:

- Error bounds must be disclosed.
- Never replace exact distinct counts for billing/audits.
- Removing a user cleanly has no simple decrement counterpart.
- Privacy/retention and late corrections must be planned.
- Date/window keys still require exact time semantics.

### Top-K

Redis Sorted Sets can hold materialized rankings:

```redis
ZINCRBY "top-products:{tenant-A:2026-12-05}" 1 "p-42"
ZREVRANGE "top-products:{tenant-A:2026-12-05}" 0 9 WITHSCORES
```

Yet duplicate events, refunds, and late updates skew scores. Never rely solely on a sorted set as a sales ledger. When exact reports are required, derive from facts/materialized projections and cache rankings post-reconciliation.

**A trend dashboard** can use estimates; **settlement statements** demand exactness and traceability per contract.

## 42. Performance and Cost Math

A 2 KiB snapshot read 20,000 times/s that costs 300ms at the source is a strong cache candidate when reuse is high. A once-a-day report does not belong indefinitely in Redis.

### Two-tier hit rate

Suppose a dashboard receives **20,000 requests/s**:

- Caffeine L1 hits 80%.
- Redis L2 hits 95% **of L1 misses**.

Then:

\[
Q_{L2}=20.000(1-0{,}80)=4.000\text{ lookups/s}
\]

\[
Q_{projection}=4.000(1-0{,}95)=200\text{ loads/s}
\]

Fraction absorbed before hitting the source:

\[
H_{\text{combined}}
=0{,}80+0{,}20\times0{,}95=99\%
\]

During a Redis outage, L1 misses can drive **4,000** fallback requests/s, not 200. If the projection safely handles only 300 loads/s, load limits and degraded modes are essential.

### Capacity math

Suppose 5,000 hot snapshots × 4 KiB measured footprint × 12 JVMs:

\[
M_{L1}\approx5.000\times4\text{ KiB}\times12
=240.000\text{ KiB}
\approx234{,}4\text{ MiB}
\]

This is only assumed resident data, excluding unmeasured heap object overhead, transient allocations, GC, and metadata. Redis L2 adds key/value overhead, fragmentation, replication, and per-shard skew.

**Adding Caffeine can cut Redis QPS while multiplying total RAM across JVMs.** Measure the marginal cost of each tier.

## 43. Metrics Proving Dashboard Caching Truly Helps

| Group | Metrics | Question |
| --- | --- | --- |
| API | Request QPS, p50/p95/p99 | Is the dashboard faster? |
| Caffeine | Hit/miss, size/weight, evictions | Does local caching justify heap cost? |
| Redis | Hit/miss, used memory, evictions, latency | Is shared cache offloading cleanly? |
| Projection | Query/load QPS, p99, materialization lag | Is the reporting source relieved? |
| CDC/outbox | Lag, retries, DLQ, processed watermark | How caught up are events? |
| Freshness | `now - asOf` and commit-to-visible | Do snapshots meet SLO? |
| Correctness | COUNT/SUM reconciliation delta | Do values drift from source? |
| Coherence | Mixed-generation dashboard responses | Are metrics assembled consistently? |
| Scope/security | Cross-tenant prevention tests/audits | Any data leaks through cache? |
| Capacity | Entries per region/tenant, payload size | Are query combinations exploding? |
| Failure | Redis timeouts, fallbacks, DB pool wait | Do cache outages cascade to sources? |
| Report lifecycle | Provisional/final/corrected counts | Any mislabeled statuses published? |

**Never use raw tenant IDs, user IDs, query filters, or cache keys as unbounded metric labels.** Use metric names, providers, cache regions, and bounded aggregate groupings.

### Hit rate does not replace reconciled accuracy

A dashboard with 99.9% hits yet wrong revenue totals is broken. Track alongside:

\[
\text{Error}(M)=\text{cachedMetric}(M)-\text{authoritativeMetric}(M)
\]

For `EXACT_AS_OF` snapshots, compare at the **exact same period/watermark and metric definition**. Never compare a 10:00 snapshot against a 10:05 DB state and call the difference a calculation bug.

## 44. Reconciliation and Data Auditing

A periodic reconciliation workflow:

1. Select scope, report edition/definition version, and snapshot watermark.
2. Recompute results from the authoritative source using identical semantics.
3. Compare counts, sums, distincts/rankings against per-metric tolerances.
4. Classify discrepancies as **late events, source corrections, logic bugs, or cache staleness**.
5. If wrong, mark the projection/report untrusted and fix the pipeline.
6. Rebuild materialized models and safely bump generations/invalidate caches.
7. Record results, timestamps, sources, and approvals when auditing requires it.
8. Re-verify differences post-fix and add regression tests.

Example record:

```json
{
  "metric": "captured_total_minor",
  "scope": "tenant-A:merchant-17:2026-12-05:VND",
  "definitionVersion": 5,
  "reportWatermark": "1842",
  "expectedMinor": 386000000,
  "observedMinor": 385750000,
  "differenceMinor": -250000,
  "status": "MISMATCH_REQUIRES_INVESTIGATION"
}
```

Never manually patch `observedMinor += 250000` in Redis just to make a dashboard look right. Trace **which facts/pipeline steps were missed/duplicated** and repair the underlying derivation.

## 45. A Reporting API Should Expose Source State

Instead of:

```json
{"total":0}
```

an API can define states:

```text
READY_EXACT
READY_BOUNDED_STALE
READY_APPROXIMATE
REPORT_BUILDING
REPORT_RECONCILING
REPORT_FINAL
REPORT_CORRECTED
SOURCE_UNAVAILABLE
NOT_AUTHORIZED
```

You do not need to expose these exact identifiers; they form a **contract framework** avoiding fake zeros when pipelines fail.

Sample response structure:

```json
{
  "state": "READY_BOUNDED_STALE",
  "metrics": {
    "paidCount": 1250
  },
  "asOf": "2026-12-05T03:00:00Z",
  "maximumStalenessSeconds": 30,
  "warning": "Projection is catching up"
}
```

Verify **actual staleness** before emitting status labels. A recent `asOf` timestamp does not prove the projection ingested recent events if the watermark stalled while timestamps kept advancing.

## 46. HTTP Caching Can Complement Reporting

When a dashboard/report API returns `ETag` or `Cache-Control`:

- Browsers/CDNs can avoid re-downloading unchanged bodies.
- `If-None-Match` can yield `304 Not Modified`.
- However, `304` **does not automatically eliminate SQL queries** if origin recomputes the snapshot to derive the ETag.
- Private/tenant-specific payloads require proper `private`/`no-store` policies.
- Authorization must run before issuing 304 responses.
- Strong ETags must reflect **representation variants** and content codings.
- ETags generated from stale Redis revisions can produce **false 304s** when freshness contracts demand newer data.

A versioned report ETag might look like:

```http
ETag: "report-v5-tenantA-2026-11-edition3"
Cache-Control: private, max-age=30
```

This is illustrative; avoid exposing sensitive tenant identifiers in headers. For published FINAL reports, use immutable/versioned URLs or object storage; for live dashboards, use short TTLs and conditional revalidation aligned with freshness policies.

## 47. Test Business Logic First, Then Test Caching

Test matrix:

| Case | Must hold true |
| --- | --- |
| Tenants A/B share a merchant ID | KPIs never bleed across tenants |
| Roles have distinct permissions | Cache hits never bypass authorization |
| Zero transactions in period | `COUNT=0` is valid, not a cache miss |
| SUM over empty set | Correct domain NULL/0 mapping |
| One order has two payments | Order amount is not summed twice |
| Partial refund | Net formula computes accurately |
| Currency change | VND and USD never mixed |
| Metric definition changes v4→v5 | Cache keys/report editions versioned cleanly |
| Two KPIs from same snapshot | COUNT/SUM/AOV coherent |
| Two KPIs with different `asOf` | UI clarifies or refuses misleading combination |
| Rolling 24h with no mutations | Values still shift as time advances |
| Late event from prior period | Projection/report correction works properly |
| Duplicate event delivery | No double counting |
| Out-of-order event delivery | Gaps/versions detected and handled safely |
| Redis key evicted | Rebuilt from projection, counter never restarts at 0 |
| Old reader puts after invalidation | Stale-fill guards obey policy |
| Caffeine L1 at gen17, L2 at gen18 | Never served past hard deadline |
| Redis Cluster reshard/failover | Cache unavailable never becomes `COUNT=0` |
| 12 JVMs miss together | Source protected via coalescing/bulkhead |
| FINAL report corrected | Old edition remains traceable, new edition clear |
| Reordered query filters | Canonicalization aligns for set semantics |
| Small-group PII metrics | Privacy suppression consistent on hit and miss |
| 500 MB export | Never shoved unconditionally into Redis/Caffeine |
| Web/CDN cache tenant scope | Private aggregates never public-cached |
| Reconciliation mismatch | Detected and alerted, never silent |
| Both Redis and projection out | Degraded/error returned per contract |

**Unit tests for aggregate SQL and business rules** must precede cache tests. An integration test showing a Redis hit does not prove the revenue formula is correct.

## 48. Reproducing Races with Controlled Tests

### Race 1 — Stale fill

```text
1. Reader A starts loading dashboard gen17, pauses before PUT.
2. Projection commits gen18.
3. Invalidation/generation gen18 is emitted.
4. Reader B loads gen18 and populates cache.
5. Release Reader A to complete PUT gen17.
6. Verify API never serves gen17 when contract demands >= gen18.
```

### Race 2 — Duplicate event

```text
1. Projection has captured_count=100.
2. Consumer receives payment event E1.
3. Consumer commits and crashes before broker ACK.
4. Event E1 is redelivered.
5. Final count must be 101, not 102.
```

### Race 3 — Mixed dashboard snapshot

```text
1. Read paid_count at gen20.
2. Projection updates to gen21.
3. Read paid_total at gen21.
4. Never attach a fake shared sourceWatermark across both.
```

### Race 4 — Peak-hour cache loss

```text
1. Warm Caffeine L1 and Redis L2.
2. Shut down Redis in test environment.
3. Drive realistic peak request traffic.
4. Measure projection/DB concurrency, fallback p99, and error rate.
5. Verify traffic does not flood the source unthrottled.
```

Use latches/barriers and fault injection to lock down interleaving; never rely purely on random sleeps hoping a race happens.

## 49. Runbook When a Dashboard Shows Wrong Figures

1. **Check metric definition:** formula version, statuses, tenant, currency, timezone, grain.
2. **Check dataset:** join duplication, soft deletes, refunds, or corrections missing?
3. **Check projection:** watermark, lag, dead-letter/replay, row generation.
4. **Check cache key:** scope, query normalization, definition/representation versions.
5. **Check Caffeine/Redis:** TTL, `hardExpiresAt`, evictions, generation, serializers.
6. **Check events:** duplicate/out-of-order/dropped deliveries, outbox progress.
7. **Check races:** old readers putting after commit/invalidation.
8. **Check UI:** are KPIs with differing `asOf` combined while hiding timestamps?
9. **Check permissions:** did responses accidentally leak across tenants/roles?
10. **Recompute from source:** matching period/scope/definition and compatible snapshot.
11. **Classify incident:** acceptable staleness, SLO breach, or wrong aggregate.
12. **Remediate:** fix projection/rebuild + bump generation/invalidate cleanly.
13. **Protect source:** never flush all caches and trigger DB stampedes without a plan.
14. **Update tests/alerts and file incident report** per operational standards.

When financial reports are wrong, **never just increase TTL or hand-edit Redis values**. Reconcile from raw facts, preserve audit/correction trails, and re-verify published figures.

## 50. Case Study: Multi-Tenant Revenue Dashboards and Reports

A commerce platform runs:

```text
12 Spring Boot JVMs
Caffeine L1: expireAfterWrite=10s for small snapshots
Redis Cluster L2: TTL 60s, shared
PostgreSQL: orders/payments/refunds ledger
Projection table: merchant_daily_sales
CDC/outbox: updates projection and emits invalidations

Dashboard:
    20,000 requests/s
    L1 hit = 80%
    L2 hit on L1 misses = 95%
    Projection query on cache miss = 300ms
    Safe projection budget = 300 loads/s

Metrics:
    paid_count
    paid_total_minor VND
    AOV = total/count
    unique_payers (both exact and approximate options)

Business rules:
    Dashboard staleness <= 30s per asOf/watermark
    Monthly FINAL reports must be reproducible and editioned
    Partial refunds and late payment events occur
    Merchant admins must never read other tenants' data

Events:
    T0  projection gen17, count=1,250
    T1  Reader A reads gen17, not yet put to cache
    T2  Payment CAPTURED, DB COMMIT
    T3  Projection gen18, count=1,251
    T4  Cache invalidation gen17
    T5  Reader A attempts to put gen17
    T6  User B sends dashboard request
```

### Questions

1. How do live dashboards differ from monthly FINAL reports in commitment type?
2. Is `paid_count=0` a cache miss? Why?
3. When one order has two payments, does `COUNT(*)` on `payments` count orders or payments?
4. Which components must share the same snapshot for AOV?
5. When changing net revenue formula from v4 to v5, which key/contract components must change?
6. Why must local dates in Vietnam be converted accurately to UTC bounds?
7. How does a late November payment arriving in December affect report editions?
8. If a refund arrives after period close, when should a correction edition be published rather than editing the old FINAL edition?
9. If `PaymentCaptured(E1)` is redelivered, what happens with direct `INCRBY`?
10. Can `payment.revision` serve as the revision of the entire dashboard?
11. When Reader A puts gen17 after gen18, what is the risk and how do you block it?
12. Caffeine A holds gen17 after Redis invalidated; does L1 clear itself automatically?
13. Why do two `CacheManager` beans not automatically create an L1→L2 cache tier?
14. During a Redis outage, how many L1 misses/s could hit the projection?
15. Given a backend budget of 300 loads/s, what protections should be applied?
16. If a dashboard returns 20 KPIs, cache all together or group them?
17. How do clients tell whether figures are provisional, approximate, or exact?
18. Why is `Cache-Control: public` dangerous for per-tenant reports?
19. When should HyperLogLog be used vs. mandatory exact distinct?
20. Which metrics confirm caching lowers load without drifting from the source?

### Suggested Answers and Math

Traffic reaching Redis L2:

\[
Q_{L2}=20.000(1-0{,}80)=4.000\ \text{lookups/s}
\]

Source load when L2 hits 95% of L1 misses:

\[
Q_{\text{projection}}=4.000(1-0{,}95)=200\ \text{loads/s}
\]

If Redis is unavailable, up to **4,000 L1 misses/s** could hit the projection unthrottled, exceeding the **300 loads/s** budget. You need coalescing, bulkheads/rate limits, finite retries, hard-deadline stale serving where allowed, and degraded responses when the source cannot absorb load.

Within 300ms while a key is cold:

\[
N_{\text{arrivals}}\approx4.000\times0{,}3=1.200
\]

This represents **potential incoming requests**, not guaranteed 1,200 DB queries, due to key distribution, L1/local coalescing, and source permits.

With paid count 1,250 and paid total 386,000,000 VND:

\[
AOV=\frac{386.000.000}{1.250}=308.800\text{ VND}
\]

If count advances to 1,251 while total remains at gen17, a valid AOV cannot be derived from two mismatched snapshots.

**Consistency:** T5 must verify candidate gen17 does not satisfy gen18 if contracts require version floors/monotonic snapshots. **Authorization:** facades check permissions before cache hits. **Reporting:** FINAL editions persist durably and corrections are versioned; caches are strictly read accelerators.

### Design checklist

- [ ] Users and business decisions identified for each dashboard/report.
- [ ] Metric dictionary established with formulas, grain, dimensions, and versions.
- [ ] Exactness, completeness, freshness, coherence, and auditability distinguished.
- [ ] Appropriate PROVISIONAL/RECONCILING/FINAL/CORRECTED states defined.
- [ ] Real `asOf`/watermarks and hard freshness deadlines attached.
- [ ] Count/Sum/AOV share snapshots or disclose separate versions.
- [ ] Keys scoped accurately by tenant, merchant, role/view, filters, and time window.
- [ ] Currency/timezone/refund/late-event semantics clarified.
- [ ] Materialized reporting projections/aggregates built for expensive source queries.
- [ ] Redis/Caffeine used strictly as caches, never as sole ledgers.
- [ ] Idempotent event pipeline checks ordering/gaps and runs reconciliation.
- [ ] Invalidation/generation matches dependency fan-out.
- [ ] Guards prevent old loaders from stale filling.
- [ ] Hard deadlines never reset when promoting L2→L1.
- [ ] Source loads use single-flight/bulkheads/fallbacks during Redis failures.
- [ ] Query cardinality, payload sizes, and cache admission are budgeted.
- [ ] Authorization/private data checks still execute on cache hits.
- [ ] Published reports preserve editions/manifests and audit trails.
- [ ] Tests cover concurrency, fault injection, duplicate/late events.
- [ ] DB/projection QPS, p95/p99, stale lag, reconciliation diff, and cache memory measured.
- [ ] High hit rates never used alone as proof of report accuracy.

## Conclusion

**Caching aggregated data for reports and dashboards is a business design decision before it is a Caffeine or Redis decision.** Dashboards need freshness and read speed with clear `asOf`/watermark states; formal reports need **metric definitions, snapshots, reconcilability, and published editions**. COUNT, SUM, AVG, DISTINCT, top-K, revenue, and time windows all carry distinct semantics; caching a miscalculated number only serves errors faster.

A reliable architecture separates **authoritative source → reporting projection/materialized read model → Redis/Caffeine cache → API/dashboard**, backed by post-commit events, idempotency, versioning/generations, invalidation, and reconciliation. `@Cacheable` reduces boilerplate for simple read paths yet does not maintain consistency across DB/Redis/JVMs or guard cross-tenant access on its own. When combining TTLs, cache keys, stampede protection, availability, and capacity bounds, measure **latency, source load, freshness, reconciliation deltas, and access permissions** together. A good dashboard is fast **and trustworthy**; a good report is **explainable, auditable, and reproducible**, even if every cache is wiped.
