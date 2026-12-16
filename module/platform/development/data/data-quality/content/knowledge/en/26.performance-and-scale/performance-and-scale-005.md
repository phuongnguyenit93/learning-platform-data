# Leveraging Partitions, Indexes, and Predicates

**Chapter:** Performance and Scale  
**Module:** `DATA_QUALITY`  
**Language:** Vietnamese

A quality pipeline may run cleanly over 100,000 records yet grind to a halt once the raw table accumulates billions of deliveries, hundreds of tenants, and years of history. A completeness check for yesterday might scan three years of data; a duplicate check might sort hundreds of millions of rows; a reference check might bypass an index because a function wrapped a column in the filter. Under pressure, teams can be tempted to shrink denominators, check a small sample, or disable rules — producing false-green dashboards.

In `DATA_QUALITY`, performance always pairs with **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. The goal is not making queries fast at any cost, but **eliminating irrelevant physical work while verifying the complete target logical population**, honoring source manifests, and never mistaking checker outages for PASS.

This lesson focuses on three combined tools:

1. **Partitioning:** splitting tables by key so out-of-scope regions are skipped during evaluation.
2. **Indexing:** locating and joining records within scanned partitions using fewer I/Os while balancing read speed, insert overhead, storage, and maintenance.
3. **Predicate design:** expressing `WHERE`/`JOIN`/temporal bounds accurately for business semantics, enabling pushdown, index usage, and partition pruning where appropriate.

Examples use **PostgreSQL 14+** and **Java 17+** with completely synthetic data. Numbers, SLAs, and plan illustrations are examples — never claim real performance without measuring `EXPLAIN (ANALYZE, BUFFERS)` in your target environment. Never execute heavy benchmark queries on production without load assessment.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **evaluation scope** (target logical dataset) from **physical scan scope** (pages/partitions physically read).
2. Choose range/list/hash partitions by business date, event time, ingestion time, or tenant/source alongside late-arrival, retention, and skew trade-offs.
3. Write **half-open** time intervals without wrapping columns in functions that block index usage or partition pruning.
4. Design **multi-column B-tree, unique, partial, expression, covering `INCLUDE`, and BRIN indexes**, knowing when sequential scans win.
5. Read actual execution plans to detect extra partition scans, stale cardinality estimates, large sorts, hash spills, and join fan-out.
6. Optimize profiling, completeness, validity, accuracy, consistency, uniqueness, and timeliness via semantics-preserving query patterns.
7. Never miss silent expected sources/tenants, default partitions, late arrivals, historical corrections, or quarantined/held records.
8. Apply incremental checks, batch/stream windows, parameterized Java JDBC prepared statements, keyset pagination, and controlled cursor/fetch sizing.
9. Measure latency, CPU/I/O, buffer reads, temporary spills, write amplification, index maintenance, and mandatory rule measurement coverage.
10. Prove pre/post-optimization equivalence across **keysets, findings, decisions, denominators, snapshots, and policies**, not row counts alone.

## 1. Principle: Cut Unnecessary Work Without Altering Truth

### 1.1. Scanning Less Never Means Checking Less

Suppose `raw_payment_events` stores 600 million physical receipts over three years, 120 tenants, and multiple sources. One evaluation demands:

~~~text
tenant=A
source=CHECKOUT
business_date=2026-12-09
expected distinct logical business IDs=1,000,000
data_snapshot=RAW-S1
rule_policy=DATA_QUALITY-v4
~~~

Partitions and indexes can restrict reads to that tenant, source, and date. Yet if the authoritative manifest confirms 1,000,000 IDs while only 980,000 arrive, finishing fast over those 980,000 rows **never permits reporting 100% completeness**. Denominators come from an independent source registry/manifest; queries over arrived rows cannot detect completely silent sources.

### 1.2. Complete Evaluation Scope

~~~text
evaluation_id / asset_id
tenant/source/business_date or event window
expected_source_registry_version / manifest_id/state
source_snapshot_id / reference_snapshot_id
rule_id / rule_version / policy_version
processing_cutoff / watermark / allowed lateness
business_identity_grain / eligibility predicate
measurement_state / outcome / evidence_ref
~~~

Switching filters from `business_date` to `ingested_at` just for speed drops events generated yesterday that arrived today. **That changes measurement semantics**, not equivalent optimization.

### 1.3. Verifying Logical Equivalence

When comparing `old` and `new` plans on identical frozen snapshots and policy, ensure:

\[
\mathrm{ExpectedKeys}_{new}=\mathrm{ExpectedKeys}_{old},
\quad \mathrm{EligibleKeys}_{new}=\mathrm{EligibleKeys}_{old},
\]

\[
\mathrm{Findings}_{new}=\mathrm{Findings}_{old},
\quad \mathrm{Decisions}_{new}=\mathrm{Decisions}_{old}.
\]

Compare by **business identity + rule + outcome/reason + version**, plus numeric amounts, currencies, source coverage, and checker status. Matching `COUNT`s never prove identical key sets or per-key values.

### 1.4. Fake Optimizations

- Adding `LIMIT 1000` and reporting global PASS without checking everything.
- Grouping only sources that sent rows and ignoring absent expected sources.
- Counting physical retries as distinct business operations.
- Dropping quarantined, held, or rejected rows from denominators without cause.
- Scanning only today's ingest partition when `business_date` is yesterday.
- Disabling mandatory checkers to save runtime, mapping `CHECK_ERROR` or missing results to zero violations.
- Serving a stale PASS from an old snapshot for a newly produced candidate.

**Correctness gates are boundaries never traded for speed.**

## 2. Data Quality Workloads to Optimize

| Dimension | Typical query | Challenges at scale |
| --- | --- | --- |
| **Completeness** | Expected vs observed manifest/keysets, null checks. | Missing rows absent from actuals; silent expected sources. |
| **Validity** | Format, type, range, and enum rules. | Functions/casts on columns; regex full scans. |
| **Accuracy** | Per-key reconciliation against ledgers. | Large joins, amounts/currencies, version alignment. |
| **Consistency** | Referential and temporal joins. | Overlapping SCD ranges, skew, missing tenant join keys. |
| **Uniqueness** | `GROUP BY`/`ROW_NUMBER` over logical keys. | Huge Sort/HashAggregate steps, cross-partition keys. |
| **Timeliness** | Source readiness, deadlines, event/ingest/publish times. | Late arrivals, watermarks, clock drift. |
| **Profiling** | Null/distinct distributions, top-N, histograms. | Full scans, expensive exact distincts, privacy exposure. |
| **Monitoring** | Metrics per rule/window/scope. | High-cardinality labels, missed expected executions. |

No single index optimizes every rule. If a query inspects 95% of rows in a small partition, a sequential scan beats hundreds of thousands of random index lookups.

## 3. Execution Cost and Physical Trade-Offs

\[
T_{\text{query}}\approx
T_{\text{planning}}+
T_{\text{I/O}}+
T_{\text{CPU}}+
T_{\text{spill/wait}}+
T_{\text{network}}.
\]

Treat this as a mental model rather than a rigid predictor; stages overlap via parallelism and pipelining. Always track:

~~~text
estimated vs actual rows
buffers shared hit/read and temp read/written
Rows Removed by Filter
Sort Method and disk spill
join method and input/output cardinalities
planning vs execution time
partition count scanned vs expected
index size, write overhead and vacuum
CPU, I/O, concurrency and memory
~~~

### 3.1. Planning Workflow

~~~mermaid
flowchart TD
    A[Rule + authoritative expected scope] --> B[Pin snapshots / tenant / period]
    B --> C{Predicate on partition key?}
    C -->|Yes| D[Candidate partition pruning]
    C -->|No| E[Broader scan; check need]
    D --> F[Planner chooses scan/join/index]
    E --> F
    G[Statistics and indexes] --> F
    F --> H[Complete required DQ measurement]
    H --> I[Reconcile expected/actual and rule registry]
    I --> J{Measurement complete?}
    J -->|No| K[PENDING / CHECK_ERROR / HOLD]
    J -->|Yes| L[PASS or FAIL with evidence]
    K --> M[Capture plan and latency]
    L --> M
~~~

## 4. Partitioning: Which Workloads Benefit?

### 4.1. Range Partitioning and Partition Pruning

Suppose we partition by `business_date`:

~~~text
parent: raw_payment_events
  p_20261208: [2026-12-08, 2026-12-09)
  p_20261209: [2026-12-09, 2026-12-10)
  p_20261210: [2026-12-10, 2026-12-11)
  p_default : dates not covered (if configured)
~~~

Filtering cleanly on `business_date` lets PostgreSQL eliminate unrelated partitions. `Partition pruning` lowers child relations and I/O scanned, yet **never creates indexes** or cuts rows scanned inside surviving partitions.

### 4.2. Partition Key Trade-Offs

| Key | When appropriate | Risks |
| --- | --- | --- |
| `business_date` | DQ batches, reconciliations, business SLAs. | Late ingestion; must route back to the business date. |
| `event_time` | Event-time streaming and windowed rules. | Watermarks, finality, timezones. |
| `ingested_at` | Retention aligned strictly with arrival time. | Does not match business event date. |
| `tenant_id` | Moderate number of large, truly isolated tenants. | Many tiny partitions and extreme tenant skew. |
| `source_system` | Few large sources with source-specific rules. | Onboarding new sources and cross-source joins. |
| Stable-key `HASH` | Evenly distributed point lookups/reconciliation. | Time-based retention and range pruning are hard. |

Typically, **time partitions paired with composite tenant/source indexes** beat one partition per small tenant — decide with measurements rather than slogans.

### 4.3. Partition Granularity and Retention

Daily, weekly, and monthly partitions trade off differently:

- Daily narrows per-day scans, yet large partition counts add metadata, planning, and maintenance cost.
- Monthly limits child tables, yet daily checks may scan excess rows without selective indexes.
- Partitioning simplifies periodic drops/archives, provided retention, legal holds, and late-correction policies are respected.
- Indexing, `ANALYZE`, and vacuuming must cover newly added, backfilled historical, and cold partitions alike.
- Peak-day row/byte volume and skew matter more than neat paper diagrams.

**Uniqueness trap:** primary/unique constraints on PostgreSQL partitioned tables must include all partition key columns, so `UNIQUE (business_date, tenant_id, event_id)` **does not enforce** cross-day uniqueness of `event_id`; global uniqueness demands an explicit contract and operation ledger spanning partitions.

### 4.4. When Skipping Partitioning Wins

A 2-million-row table scanned daily may run faster unpartitioned with proper sequential scans or indexes. Spawning thousands of child tables upfront bloats DDL, stats, and planner time. **Partitioning manages scan boundaries**, not a universal guarantee of speedup.

## 5. PostgreSQL Lab: Creating Two Partitions and Synthetic Data

Examples target PostgreSQL 14+ using `TEMP TABLE` objects in **one isolated test session**. These are not production migrations; production requires partition lifecycle jobs, ACLs, `VACUUM`/`ANALYZE`, and source finality policies.

### 5.1. Creating Raw Event Receipts

~~~sql
CREATE TEMP TABLE dq_raw_events (
    business_date DATE NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    logical_event_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL,
    receipt_id TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (business_date,receipt_id)
) PARTITION BY RANGE (business_date);

CREATE TEMP TABLE dq_raw_20261209
  PARTITION OF dq_raw_events
  FOR VALUES FROM (DATE '2026-12-09')
               TO (DATE '2026-12-10');

CREATE TEMP TABLE dq_raw_20261210
  PARTITION OF dq_raw_events
  FOR VALUES FROM (DATE '2026-12-10')
               TO (DATE '2026-12-11');
~~~

Partitions store rows by **`business_date`**, not automatically by `ingested_at`. `PRIMARY KEY (business_date, receipt_id)` enforces receipt uniqueness within a partition — never claim it enforces business-operation uniqueness.

### 5.2. Seeding Synthetic Events Including Exact Retry and Late Arrival

~~~sql
INSERT INTO dq_raw_events VALUES
 (DATE '2026-12-09','A','CHECKOUT','E101',1,'r101',
  10000,'VND','PAID','fp-101',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:00:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E102',1,'r102',
  20000,'VND','PAID','fp-102',
  TIMESTAMPTZ '2026-12-09 09:01:00+07',
  TIMESTAMPTZ '2026-12-09 09:01:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E103',1,'r103',
  -500,'VND','PAID','fp-103',
  TIMESTAMPTZ '2026-12-09 09:02:00+07',
  TIMESTAMPTZ '2026-12-09 09:02:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E104',1,'r104',
  40000,'VND','REFUNDED','fp-104',
  TIMESTAMPTZ '2026-12-09 09:03:00+07',
  TIMESTAMPTZ '2026-12-09 09:03:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E105',1,'r105',
  50000,'VND','PAID','fp-105',
  TIMESTAMPTZ '2026-12-09 09:04:00+07',
  TIMESTAMPTZ '2026-12-09 09:04:10+07'),
 (DATE '2026-12-09','A','CHECKOUT','E106',1,'r106',
  60000,'VND','PAID','fp-106',
  TIMESTAMPTZ '2026-12-09 09:05:00+07',
  TIMESTAMPTZ '2026-12-10 00:10:00+07'),
 (DATE '2026-12-09','A','CHECKOUT','E101',1,'r107',
  10000,'VND','PAID','fp-101',
  TIMESTAMPTZ '2026-12-09 09:00:00+07',
  TIMESTAMPTZ '2026-12-09 09:06:00+07'),
 (DATE '2026-12-10','A','CHECKOUT','E201',1,'r201',
  70000,'VND','PAID','fp-201',
  TIMESTAMPTZ '2026-12-10 10:00:00+07',
  TIMESTAMPTZ '2026-12-10 10:00:05+07'),
 (DATE '2026-12-10','B','CHECKOUT','E301',1,'r301',
  80000,'VND','PAID','fp-301',
  TIMESTAMPTZ '2026-12-10 11:00:00+07',
  TIMESTAMPTZ '2026-12-10 11:00:05+07');
~~~

**Fixture:** tenant `A`, `CHECKOUT`, `business_date = 2026-12-09` holds **7 physical receipts and 6 distinct logical event IDs**. `E101` repeats with identical revision and fingerprint, while `E106` ingests after midnight. `E103` carries a negative amount — a violation whenever contract enforces `PAID.amount_minor >= 0` — whereas `E104=REFUNDED` obeys its own validation contract.

### 5.3. Independent Expected Registry and Manifest

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    manifest_id TEXT NOT NULL,
    manifest_state TEXT NOT NULL CHECK (
      manifest_state IN (
        'PENDING','COMPLETE','CHECK_ERROR'
      )
    ),
    expected_distinct_keys BIGINT,
    PRIMARY KEY (
      tenant_id,source_system,business_date
    )
);

INSERT INTO dq_source_manifest VALUES
 ('A','CHECKOUT',DATE '2026-12-09',
  'MANIFEST-A-09','COMPLETE',6),
 ('A','CHECKOUT',DATE '2026-12-10',
  'MANIFEST-A-10','COMPLETE',1),
 ('B','CHECKOUT',DATE '2026-12-10',
  'MANIFEST-B-10','COMPLETE',1),
 ('C','CHECKOUT',DATE '2026-12-09',
  'MANIFEST-C-09','PENDING',NULL);

CREATE TEMP TABLE dq_expected_keys (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_event_id TEXT NOT NULL,
    manifest_id TEXT NOT NULL,
    PRIMARY KEY (
      tenant_id,source_system,business_date,logical_event_id
    )
);

INSERT INTO dq_expected_keys VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E102','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E103','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E104','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E105','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-09','E106','MANIFEST-A-09'),
 ('A','CHECKOUT',DATE '2026-12-10','E201','MANIFEST-A-10'),
 ('B','CHECKOUT',DATE '2026-12-10','E301','MANIFEST-B-10');
~~~

`dq_source_manifest` serves as the independent oracle here — **never derive it from `SELECT COUNT(*) FROM dq_raw_events`**. Still pair it with an external expected-source grid to spot sources lacking manifest rows completely. Tenant `C` on Dec 09 is `PENDING`/`UNKNOWN`; never claim 100% completeness just because observed equals 0.

### 5.4. Baseline Check Separating Physical and Logical Grain

~~~sql
SELECT
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT logical_event_id)
       AS distinct_logical_event_ids
FROM dq_raw_events
WHERE business_date >= DATE '2026-12-09'
  AND business_date < DATE '2026-12-10'
  AND tenant_id='A'
  AND source_system='CHECKOUT';
~~~

Expected: `7` and `6`. Across multiple tenants, sources, or dates, include full identity `(tenant, source, business_date, logical_event_id)`. Multi-revision streams require explicit current-version selection and conflict detection; single-column `DISTINCT` alone cannot prove unique business effects.

## 6. Predicates Enabling PostgreSQL Partition Pruning

### 6.1. Equality or Half-Open Ranges on the Partition Key

~~~sql
-- Easy to read; business_date is DATE.
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT';

-- Equivalent date range when bounds are DATE.
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date >= DATE '2026-12-09'
  AND business_date < DATE '2026-12-10'
  AND tenant_id='A'
  AND source_system='CHECKOUT';
~~~

In our two-partition lab, both can read solely `dq_raw_20261209`; confirm with `EXPLAIN` rather than assuming. Bind typed `DATE` parameters from JDBC so the database never relies implicitly on session timezone conversion.

### 6.2. What Is SARGability?

A predicate is **SARGable** in practice when the database engine can leverage an index or access path directly to narrow rows. For instance:

~~~sql
-- Typically favorable for a B-tree on ingested_at.
SELECT receipt_id
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND ingested_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND ingested_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

Notice **this query misses part of `business_date = 2026-12-09`** because `E106` ingested on Dec 10. Although fast, the predicate breaks **DQ completeness scope** if contract covers all `business_date=09` events. Reserve `ingested_at` filters strictly for ingestion latency or explicit as-of cutoffs.

### 6.3. Avoid Functions on Temporal Columns When Expecting Normal Index/Pruning

~~~sql
-- Tends to defeat ordinary indexes on occurred_at.
-- With TIMESTAMPTZ, DATE casting also depends on session TZ.
SELECT COUNT(*)
FROM dq_raw_events
WHERE occurred_at::DATE = DATE '2026-12-09';

-- For UTC+07 calendar days, use instant bounds.
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND occurred_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND occurred_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

**Never add `business_date=...` automatically** unless the source contract proves `business_date` matches the calendar day of `occurred_at`. Settlement calendars often differ from event timestamps, so adding an extra predicate can silently drop valid rows. Accurate optimization starts from semantics, not query shape alone.

### 6.4. Half-Open Intervals Avoid Losing Fractional Seconds

Wrong:

~~~sql
-- Misses fractional seconds at the end of the day.
SELECT *
FROM dq_raw_events
WHERE ingested_at BETWEEN
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND TIMESTAMPTZ '2026-12-09 23:59:59+07';
~~~

Right for an **ingest-day window**:

~~~sql
SELECT *
FROM dq_raw_events
WHERE ingested_at >=
      TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND ingested_at <
      TIMESTAMPTZ '2026-12-10 00:00:00+07';
~~~

In timezones observing Daylight Saving Time (DST), a local calendar day spans **23 or 25 hours**. Always convert **local calendar start/end bounds** to exact UTC instants via versioned zone IDs rather than blindly adding 24 hours. Vietnam does not currently use DST, yet multi-region platforms must handle zones that do.

### 6.5. Placing Predicates Where Pushdown Reaches the Source Scan

~~~sql
-- Explicit scope before aggregation.
SELECT tenant_id,source_system,
       COUNT(DISTINCT logical_event_id) AS current_keys
FROM dq_raw_events
WHERE business_date = DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT'
GROUP BY tenant_id,source_system;
~~~

The SQL planner often pushes filters through subqueries or CTEs, yet **not always**: volatile functions, window semantics, security barriers, outer joins, and `MATERIALIZED` CTEs can block pushdown. Never push a filter past a stage if it alters `ROW_NUMBER` ordering or denominators.

### 6.6. Filter Before or After `ROW_NUMBER`?

Suppose entities span multiple days of revisions and you ask for **"current revision across all history,"** not "latest revision inside one day." Filtering date inside the window:

~~~sql
SELECT *
FROM (
  SELECT r.*,
         ROW_NUMBER() OVER (
           PARTITION BY tenant_id,source_system,logical_event_id
           ORDER BY source_revision DESC,ingested_at DESC
         ) AS rn
  FROM dq_raw_events AS r
  WHERE business_date = DATE '2026-12-09'
) AS ranked
WHERE rn=1;
~~~

selects only the latest revision **within Dec 09**, which can diverge from global cross-day current state. Only place `business_date` inside the window when the business identity explicitly **includes `business_date`** by contract.

### 6.7. `OR` and Optional Predicates

~~~sql
-- Risks broad scans and poorly selective generic plans.
WHERE (tenant_id=:tenant OR :tenant IS NULL)
  AND (business_date=:day OR :day IS NULL)
~~~

For per-tenant/per-day DQ jobs, **forbid NULL tenant or date parameters** when mandatory by contract. Optional tenant predicates also risk accidentally scanning other tenants' records. For dynamic UI filters, build queries strictly from **allowlisted columns/operators** with parameter binding, keeping dedicated SQL templates for hot paths.

### 6.8. Watch Out for `WHERE` After `LEFT JOIN`

~~~sql
-- Wrong for finding rows missing a parent: filtering in WHERE
-- collapses the left join into inner-join behavior.
SELECT c.logical_event_id
FROM dq_raw_events AS c
LEFT JOIN dq_expected_keys AS p
  ON p.tenant_id=c.tenant_id
 AND p.source_system=c.source_system
 AND p.business_date=c.business_date
 AND p.logical_event_id=c.logical_event_id
WHERE c.business_date=DATE '2026-12-09'
  AND c.tenant_id='A'
  AND p.logical_event_id='E101';
~~~

To detect **extra actual keys** absent from the expected parent set:

~~~sql
SELECT DISTINCT c.logical_event_id
FROM dq_raw_events AS c
LEFT JOIN dq_expected_keys AS e
  ON e.tenant_id=c.tenant_id
 AND e.source_system=c.source_system
 AND e.business_date=c.business_date
 AND e.logical_event_id=c.logical_event_id
WHERE c.business_date=DATE '2026-12-09'
  AND c.tenant_id='A'
  AND c.source_system='CHECKOUT'
  AND e.logical_event_id IS NULL;
~~~

Never push `e.logical_event_id='E101'` into `WHERE` when unmatched rows must survive; place optional-parent conditions inside `ON` or pre-filtered CTEs. For completeness, always start from the **expected set** and `LEFT JOIN actual` or use `NOT EXISTS` — never start from actuals expecting to discover missing keys.

## 7. B-Tree Indexes: Column Ordering and Selectivity

### 7.1. B-Trees Support Equality, Ranges, and Sort Order

~~~sql
CREATE INDEX dq_raw_scope_event_idx
ON dq_raw_events (
  tenant_id,
  source_system,
  business_date,
  logical_event_id,
  source_revision DESC
);
~~~

Creating an index on a partitioned parent propagates corresponding indexes to child partitions in PostgreSQL. In production, deploying indexes across partitioned parents requires careful locking/DDL choreography, as concurrent creation on partitioned parents carries version-specific constraints.

Query:

~~~sql
SELECT logical_event_id,source_revision
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id,source_revision DESC;
~~~

matches equality on the leading columns and sort order on the trailing keys; the planner **may** select an index scan depending on cardinality, table size, and cost. Having an index never forces PostgreSQL to use it.

### 7.2. Design Composite Indexes by *Workload*, Not Maximum Column Count

| Workload | Candidate index | Rationale |
| --- | --- | --- |
| Lookup one logical event within tenant/day | `(tenant_id, source_system, business_date, logical_event_id)` | Matches equality predicates. |
| Daily report across all tenants | `(business_date, tenant_id, source_system)` or partition seq scan | Date leads; different key order. |
| Late arrivals by ingest time | `(business_date, ingested_at)` or BRIN if correlated | Scopes `business_date` + time range. |
| Latest revision per business identity | `(..., logical_event_id, source_revision DESC)` | Avoids extra sort on matching queries. |
| Referential lookup by external parent key | `(tenant_id, parent_id, valid_from)` on dimension | Supports prefix equality + temporal range. |

An index leading with `tenant_id` helps little for a **date-only** query spanning all tenants, where day-partition pruning + sequential scan often excels. Tailor indexes to your **top costly DQ queries**, never one index per SQL statement.

### 7.3. B-Trees Do Not Turn Every Aggregation into `O(1)`

`COUNT(*)`, `COUNT(DISTINCT)`, percentiles, and broad `GROUP BY` queries still traverse many index entries or heap pages. Indexes do not maintain precomputed "exact count per tenant/day" — that requires governed **summary/aggregate tables**. Indexes eliminate irrelevant reads rather than bypassing work on target records.

### 7.4. Ingestion Side Effects

Every insert or update updates all attached indexes; wide, numerous indexes expand storage, WAL volume, I/O, vacuum, and autovacuum load. Faster DQ reads can slow ingestion past SLAs. Measure **end-to-end pipelines**, never `SELECT` latency alone.

## 8. Partial, Expression, Covering, and BRIN Indexes

### 8.1. Partial Indexes for Rare Violations

When `PAID` `amount_minor < 0` runs often yet violations are rare:

~~~sql
CREATE INDEX dq_negative_paid_idx
ON dq_raw_events (
  tenant_id,source_system,business_date,logical_event_id
)
WHERE event_type='PAID' AND amount_minor < 0;

SELECT logical_event_id,amount_minor
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND event_type='PAID'
  AND amount_minor < 0;
~~~

The index stores only matching defective rows, making failure retrieval very cheap. **However, computing the full eligible `PAID` denominator** cannot rely on a violations-only partial index; collect eligible counts independently via scans or trusted summaries. Partial indexes also add update overhead when rows flip status.

### 8.2. Partial Indexes Require Predicates PostgreSQL Can Prove

~~~sql
-- Index covers event_type='PAID' AND amount_minor < 0
-- NOT guaranteed to match:
SELECT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND event_type=$$PAID$$
  AND amount_minor < 10;
~~~

Because `amount_minor < 10` **does not imply** `amount_minor < 0`, the partial index omits rows between 0 and 9 and cannot satisfy the query. Generic prepared plans with `amount_minor < ?` likewise cannot prove the predicate at plan time. Inspect `EXPLAIN` with realistic bind parameters instead of guessing.

### 8.3. Expression Indexes and Canonicalization

If the business contract explicitly specifies lowercase normalized strings:

~~~sql
CREATE INDEX dq_lower_event_type_idx
ON dq_raw_events (
  tenant_id,source_system,business_date,
  lower(event_type)
);

SELECT COUNT(*)
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND lower(event_type)='paid';
~~~

Treat this strictly as a technical pattern. If DQ rules mandate **case-sensitive** `PAID`, querying with `lower()` hides invalid lowercase `'paid'` records as PASS. Expression indexes must reflect **approved canonicalization rules**, never quietly redefine validity.

### 8.4. Covering Indexes with `INCLUDE`

~~~sql
CREATE INDEX dq_scope_amount_include_idx
ON dq_raw_events (
  tenant_id,source_system,business_date,logical_event_id
)
INCLUDE (amount_minor,currency);
~~~

An `Index Only Scan` can skip heap fetches when needed columns reside in the index — **provided the visibility map marks pages all-visible**. Freshly ingested or heavily updated partitions often leave `Heap Fetches` high. `INCLUDE` widens indexes, slows writes, and creates another replica of sensitive fields requiring security review.

### 8.5. BRIN for Columns Physically Correlated with Storage Order

~~~sql
CREATE INDEX dq_raw_ingested_brin_idx
ON dq_raw_events
USING BRIN (ingested_at);
~~~

BRIN indexes remain compact when `ingested_at` correlates tightly with physical page order inside large partitions, skipping cold page ranges. Heavy backfills, out-of-order writes, or updates degrade correlation and trigger heavy rechecks. BRIN is lossy and unsuited to selective point lookups by `logical_event_id`. Benchmark `BUFFERS`, `Rows Removed by Index Recheck`, and summarization state.

### 8.6. Unique Indexes vs DQ Uniqueness

Putting `UNIQUE (business_date, tenant_id, source_system, logical_event_id)` on **raw receipts** breaks pipelines whenever sources emit valid retries or new revisions. Instead, put unique constraints on **current accepted decisions** at the approved grain while keeping append-only raw receipts and verifying business duplicates independently.

## 9. Reading Execution Plans Properly

### 9.1. `EXPLAIN` vs `EXPLAIN ANALYZE`

~~~sql
-- Estimates only; does not run the SELECT.
EXPLAIN (VERBOSE, COSTS, SETTINGS)
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date=DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT';

-- Executes the SELECT; run only in lab or approved load windows.
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT COUNT(*)
FROM dq_raw_events
WHERE business_date=DATE '2026-12-09'
  AND tenant_id='A'
  AND source_system='CHECKOUT';
~~~

`EXPLAIN ANALYZE` **executes the statement**; on `INSERT`/`UPDATE`/`DELETE` it modifies data unless wrapped in a rolled-back transaction. Never run it in production assuming it is a harmless dry run.

### 9.2. Plan Nodes Worth Knowing

| Node / metric | Meaning and caveats |
| --- | --- |
| `Seq Scan` | Sequential page read; often ideal when scanning high row fractions. |
| `Index Scan` | Index traversal plus heap fetches as needed. |
| `Index Only Scan` | Skips heap when visibility map permits; watch `Heap Fetches`. |
| `Bitmap Index / Heap Scan` | Collects TIDs then reads heap pages in physical order. |
| `Append` / `Parallel Append` | Combines partition scans; verify which child partitions ran. |
| `Subplans Removed` | Runtime/startup pruning count for parameterized partitions. |
| `Hash Join` | Builds hash table; monitor memory, batches, spills. |
| `Merge Join` | Merges sorted inputs; may trigger explicit `Sort` nodes. |
| `Nested Loop` | Fast with tiny outer sets + indexed inner; disastrous on unindexed huge sets. |
| `HashAggregate` | Hash grouping; watch for memory exhaustion and spills. |
| `GroupAggregate` | Stream grouping over presorted or index-ordered rows. |
| `Sort Method: external merge` | Disk-based sorting indicating memory spill and heavy I/O. |
| `Rows Removed by Filter` | Rows fetched before being discarded; signals wasted reads. |
| `Buffers: shared hit/read` | Shared buffer cache hits vs storage/OS reads; not direct disk bytes. |
| `estimated vs actual rows` | Large skew signals stale stats or correlated columns. |

In a 7-row fixture, a sequential scan on a child partition beats an index. **Having an index does not force the planner to pick it**; never force index usage just for a prettier plan diagram.

### 9.3. Verifying Pruning

1. Inspect actual child relations executed in the plan, not just the parent name.
2. With `business_date=2026-12-09`, verify only `dq_raw_20261209` is scanned.
3. Compare against a query filtering only `ingested_at`: pruning likely drops out.
4. Check parameter bind types, generic vs custom plans, and startup/runtime pruning.
5. Watch default partitions, late arrivals, and unbounded ranges.
6. Compare planning time, execution time, and buffer reads on the same frozen snapshot.

### 9.4. Cardinality Estimates and Stale Statistics

Estimating 100 rows on a peak day holding 10 million rows causes PostgreSQL to pick slow nested loops. Practices:

- Run `ANALYZE` on newly created/backfilled partitions and dimension tables.
- Track stats freshness, data skew, and correlated columns.
- Consider extended multivariate statistics across `(tenant_id, source_system, business_date)` where skew warrants.
- Check input/output cardinalities at every join, especially missing tenant keys.
- Never crank up `work_mem` broadly merely to hide broken scan scopes.

### 9.5. Sample Plan Inspection on the Fixture

~~~sql
ANALYZE dq_raw_events;
ANALYZE dq_source_manifest;
ANALYZE dq_expected_keys;

EXPLAIN (ANALYZE, BUFFERS)
SELECT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND event_type='PAID'
  AND amount_minor < 0;
~~~

Expected to return `E103`. Never publish throughput benchmarks from a handful of fixture rows; benchmark at representative synthetic scale across cold/warm caches and concurrency.

## 10. Completeness: Optimization Must Still Start from Expected

### 10.1. Anti-Join Detecting Missing Business Keys

~~~sql
WITH expected AS (
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
actual AS (
  SELECT DISTINCT
    tenant_id,source_system,business_date,logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT e.logical_event_id
FROM expected AS e
WHERE NOT EXISTS (
  SELECT 1
  FROM actual AS a
  WHERE a.tenant_id=e.tenant_id
    AND a.source_system=e.source_system
    AND a.business_date=e.business_date
    AND a.logical_event_id=e.logical_event_id
)
ORDER BY e.logical_event_id;
~~~

Expected: **0 missing keys**. The `actual` CTE allows date pruning, while unique expected keys and raw scope indexes accelerate matching. Crucially, **expected keys remain independent** of raw rows, preventing silent source losses.

### 10.2. Extra Keys Are Discrepancies Too

~~~sql
WITH expected AS (
  SELECT tenant_id,source_system,business_date,logical_event_id
  FROM dq_expected_keys
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
actual AS (
  SELECT DISTINCT
    tenant_id,source_system,business_date,logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
missing AS (
  SELECT * FROM expected
  EXCEPT SELECT * FROM actual
),
extra AS (
  SELECT * FROM actual
  EXCEPT SELECT * FROM expected
)
SELECT 'MISSING' AS problem,*
FROM missing
UNION ALL
SELECT 'EXTRA' AS problem,*
FROM extra
ORDER BY problem,logical_event_id;
~~~

Expected: 0 rows. Comparing scalar `expected=6, actual=6` can hide one missing key canceled out by one extra key. `COUNT(DISTINCT)` counts logical IDs without proving **keyset equality**.

### 10.3. Sources With Zero Rows Must Still Be Monitored

Grouping `GROUP BY tenant, source, date` directly on raw data makes zero-row Tenant `C` vanish. Introduce an **expected scope grid**:

~~~sql
CREATE TEMP TABLE dq_expected_scopes (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY (tenant_id,source_system,business_date)
);

INSERT INTO dq_expected_scopes VALUES
 ('A','CHECKOUT',DATE '2026-12-09',TRUE),
 ('A','CHECKOUT',DATE '2026-12-10',TRUE),
 ('B','CHECKOUT',DATE '2026-12-10',TRUE),
 ('C','CHECKOUT',DATE '2026-12-09',TRUE),
 ('D','CHECKOUT',DATE '2026-12-09',TRUE);

WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(DISTINCT logical_event_id) AS observed_keys
  FROM dq_raw_events
  WHERE business_date >= DATE '2026-12-09'
    AND business_date < DATE '2026-12-11'
  GROUP BY tenant_id,source_system,business_date
)
SELECT s.tenant_id,s.source_system,s.business_date,
       COALESCE(o.observed_keys,0) AS observed_keys,
       m.manifest_state,m.expected_distinct_keys,
       CASE
         WHEN m.manifest_id IS NULL
           THEN 'MISSING_MANIFEST'
         WHEN m.manifest_state <> 'COMPLETE'
           THEN 'PENDING_OR_CHECK_ERROR'
         WHEN m.expected_distinct_keys IS NULL
           THEN 'UNKNOWN_EXPECTED_COUNT'
         WHEN m.expected_distinct_keys=0
           THEN 'COMPLETE_ZERO_REVIEW'
         WHEN COALESCE(o.observed_keys,0)
              =m.expected_distinct_keys
           THEN 'COUNT_MATCH_NEED_KEYSET_CHECK'
         ELSE 'COUNT_MISMATCH'
       END AS scope_state
FROM dq_expected_scopes AS s
LEFT JOIN dq_source_manifest AS m
  ON m.tenant_id=s.tenant_id
 AND m.source_system=s.source_system
 AND m.business_date=s.business_date
LEFT JOIN observed AS o
  ON o.tenant_id=s.tenant_id
 AND o.source_system=s.source_system
 AND o.business_date=s.business_date
WHERE s.required
ORDER BY s.business_date,s.tenant_id;
~~~

Expected: `C/09 = PENDING_OR_CHECK_ERROR` and `D/09 = MISSING_MANIFEST`. Both observe 0 rows yet **must never** imply 100% completeness. `COUNT_MATCH` is only a coarse filter — never promote to `PASS` without exact keyset, snapshot, and manifest verification.

### 10.4. Measurement States Must Remain Intact

| State | Meaning and action |
| --- | --- |
| `COMPLETE/PASS` | Every required scope measured completely and satisfied the rule. |
| `COMPLETE/FAIL` | Violation confirmed across the full declared scope. |
| `PARTIAL_WITH_CONFIRMED_FAIL/FAIL` | Defect confirmed early, while total defect count stays unknown. |
| `PENDING/UNKNOWN` | Awaiting source, window, or manifest finality. |
| `CHECK_ERROR/UNKNOWN` | Checker, DB, permission, or reference unavailable. |
| `MISSING_RESULT/UNKNOWN` | Mandatory rule expected yet failed to emit an outcome. |
| `COMPLETE_ZERO` | Authoritative manifest expected 0 and actual is 0; 0/0 rate is N/A. |

Sampled or profiling checks can report `PROVISIONAL`, **never** fake `COMPLETE`. Short-circuiting on the first defect proves `FAIL`, yet **must never** report total violations = 1 without finishing the scan.

### 10.5. Incremental Completeness

When past source snapshots stay immutable, policy holds constant, and corrections touch only a subset of partitions, re-evaluate only impacted partitions rather than scanning all history. Enforce:

~~~text
manifest/expected source grids complete
immutable source and reference snapshot references
change log identifies every affected business period
late events and backfill covered
policy/reference changes invalidate dependent results
historical evaluated-as-of and SLA preserved
~~~

**Never** inspect only today's ingest partition if late corrections modify older `business_date` partitions. Reference edits spanning multiple periods require dependency-based invalidation across all impacted scopes.

## 11. Validity: Indexes for Rare Defects, Scans for Denominators

### 11.1. Error Lookups vs Eligible Counts Are Distinct Queries

Illustrative rule: **only `event_type='PAID'` events must satisfy `amount_minor >= 0`**. Our fixture has 5 distinct `PAID` IDs with `E103` negative.

~~~sql
WITH scoped AS (
  SELECT logical_event_id,event_type,amount_minor
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
),
eligible AS (
  SELECT COUNT(DISTINCT logical_event_id) AS eligible_count
  FROM scoped WHERE event_type='PAID'
),
invalid AS (
  SELECT COUNT(DISTINCT logical_event_id) AS invalid_count
  FROM scoped
  WHERE event_type='PAID' AND amount_minor < 0
)
SELECT e.eligible_count,i.invalid_count,
       ROUND(
         100.0*i.invalid_count
         / NULLIF(e.eligible_count,0),2
       ) AS invalid_pct
FROM eligible AS e CROSS JOIN invalid AS i;
~~~

Expected: **5 eligible logical IDs, 1 invalid, 20%**. `E101` appears in two physical receipts without becoming two eligible events. In multi-revision streams, select current revisions and guard conflicts **prior** to eligible/invalid counting rather than letting `DISTINCT` mask contradictions.

### 11.2. When Partial Indexes Fit

`dq_negative_paid_idx` from Section 8 accelerates pulling **rare negative defects** for triage and quarantine holds. Still, computing the **eligible denominator** requires covering all `PAID` keys in scope — a violations-only partial index cannot tell you how many `PAID` events arrived. Never report `invalid_count=0` if the checker aborted mid-scan.

### 11.3. Regexes, Parsing/Casts, and Computed Values

~~~sql
-- Example: careless cast rules can throw an exception
-- and abort the whole query instead of flagging one bad row.
SELECT amount_minor::NUMERIC
FROM dq_raw_events
WHERE business_date=DATE '2026-12-09';
~~~

On raw string columns, `CAST(raw_amount AS NUMERIC)` crashes on malformed text. Enforce **safe parsing** or conditional SQL/Java checks emitting row error codes alongside `CHECK_ERROR` for infrastructure faults — never drop non-matching rows silently via `WHERE raw_amount ~ 'regex'`. Expression indexes over canonicalized text remain valid only when canonicalization is contract-approved.

### 11.4. Predicate Pushdown with Nullable Fields

`field NOT NULL` rules divide **`null_count` by all eligible keys**, never merely scanning `WHERE field IS NOT NULL` and passing everything. Structure evaluation cleanly:

~~~text
Step 1: determine eligible population from business contract
Step 2: count/verify missing and invalid among eligible keys
Step 3: store outcome and coverage
Step 4: optionally expose sampled invalid case refs
~~~

A null-only partial index speeds finding lookups without changing that denominator rule.

## 12. Uniqueness: Never Confuse Receipt Retries with Business Duplicates

### 12.1. Counting Exact Retries by Revision and Fingerprint

~~~sql
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       payload_fingerprint,
       COUNT(*) AS physical_receipts
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision,
         payload_fingerprint
HAVING COUNT(*)>1;
~~~

Expected: `E101 / revision 1 / fp-101` shows 2 physical receipts. This signals an **idempotent retry**, not automatically a duplicate billing charge; confirm side effects against an operation ledger or external provider evidence.

### 12.2. Conflicting Same-Revision Payloads

~~~sql
SELECT tenant_id,source_system,business_date,
       logical_event_id,source_revision,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_payload_versions
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY tenant_id,source_system,business_date,
         logical_event_id,source_revision
HAVING COUNT(DISTINCT payload_fingerprint)>1;
~~~

Expected: 0 rows. When identical key/revision pairs carry distinct fingerprints, **never arbitrarily let "last receipt win"**; HOLD/quarantine and preserve evidence. Indexes speed grouping/sorting without replacing conflict policy.

### 12.3. Selecting Current Revisions After Verifying Zero Conflicts

~~~sql
WITH scoped AS (
  SELECT *
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,logical_event_id
)
  tenant_id,source_system,business_date,
  logical_event_id,source_revision,
  amount_minor,currency,event_type
FROM scoped
ORDER BY tenant_id,source_system,business_date,
         logical_event_id,source_revision DESC,
         ingested_at DESC,receipt_id DESC;
~~~

Expected: 6 current IDs. Breaking ties via `receipt_id` under matching revisions/fingerprints keeps the fixture deterministic, yet **must never** hide conflicting same-revision payloads. When business grain spans days globally, a single-day query cannot determine *global current*.

### 12.4. Cross-Partition Uniqueness and Business Side Effects

`UNIQUE (business_date, tenant, event_id)` never prevents the same `event_id` from recurring across two dates. Global operation uniqueness demands a **global idempotency/operation ledger** enforced on `(tenant, operation_type, operation_id)` or cross-partition verification over the retention contract. Neither PostgreSQL nor Kafka deduplication guarantees provider payment "exactly once" across separate transaction boundaries.

### 12.5. Memory and High-Cardinality Grouping

When grouping hundreds of millions of rows:

- Restrict tenant, source, and date when business rules allow.
- Align index ordering with `GROUP BY`/`ORDER BY` to avoid sorts, though required scans stay intact.
- For global deduplication across partitions, never sum partition-local distinct counts if keys can span partitions.
- When large hash aggregates spill, track `temp read/written`, memory pressure, and group cardinality.
- Approximate distinct sketches rarely qualify as hard gates for exact business duplicate checks.

## 13. Accuracy: Keyed Reconciliation with Monetary Context

### 13.1. Independent Authoritative Reference

~~~sql
CREATE TEMP TABLE dq_amount_ledger (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT NOT NULL,
  expected_amount_minor BIGINT NOT NULL,
  expected_currency TEXT NOT NULL,
  ledger_snapshot_id TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,logical_event_id
  )
);

INSERT INTO dq_amount_ledger VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101',10000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E102',20000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E103',-500,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E104',40000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E105',49000,'VND','LEDGER-R1'),
 ('A','CHECKOUT',DATE '2026-12-09','E106',60000,'VND','LEDGER-R1');
~~~

The ledger expects `49,000` minor units for `E105` against `50,000` in raw — a **synthetic fixture mismatch**, not a real payment incident.

### 13.2. Per-Key Accuracy Instead of Scalar Sums

~~~sql
WITH current_raw AS (
  SELECT DISTINCT ON (
    tenant_id,source_system,business_date,logical_event_id
  )
    tenant_id,source_system,business_date,
    logical_event_id,amount_minor,currency
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  ORDER BY tenant_id,source_system,business_date,
           logical_event_id,source_revision DESC,
           ingested_at DESC,receipt_id DESC
),
ledger AS (
  SELECT *
  FROM dq_amount_ledger
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
    AND ledger_snapshot_id='LEDGER-R1'
)
SELECT COALESCE(c.logical_event_id,l.logical_event_id)
         AS logical_event_id,
       c.amount_minor,l.expected_amount_minor,
       c.currency,l.expected_currency,
       CASE
         WHEN c.logical_event_id IS NULL THEN 'MISSING_SOURCE'
         WHEN l.logical_event_id IS NULL THEN 'EXTRA_SOURCE'
         ELSE 'AMOUNT_OR_CURRENCY_MISMATCH'
       END AS discrepancy
FROM current_raw AS c
FULL OUTER JOIN ledger AS l
  ON l.tenant_id=c.tenant_id
 AND l.source_system=c.source_system
 AND l.business_date=c.business_date
 AND l.logical_event_id=c.logical_event_id
WHERE c.logical_event_id IS NULL
   OR l.logical_event_id IS NULL
   OR c.amount_minor IS DISTINCT FROM l.expected_amount_minor
   OR c.currency IS DISTINCT FROM l.expected_currency;
~~~

Expected: only `E105` mismatches. `FULL OUTER JOIN` preserves both missing and extra keys; filter scope **inside both CTE inputs** rather than placing `WHERE c.business_date=...` outside, which silently drops ledger-only rows.

### 13.3. Why Indexes Cannot Rescue a Broken Join

An index on `(tenant, source, date, event_id)` accelerates joins, yet omitting `tenant_id` in `ON` can collide across tenants, multiply rows, or leak sensitive data. Summing mixed USD and VND amounts fails accuracy no matter how fast it runs. **Currency, units, revisions, effective dates, and source/reference snapshots** belong inside the semantic key of the check.

## 14. Consistency: Temporal Joins and Parent Lookups

### 14.1. Effective-Dated Reference Table

~~~sql
CREATE TEMP TABLE dq_event_customer_link (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  logical_event_id TEXT NOT NULL,
  customer_ref TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,logical_event_id
  )
);

INSERT INTO dq_event_customer_link VALUES
 ('A','CHECKOUT',DATE '2026-12-09','E101','C1'),
 ('A','CHECKOUT',DATE '2026-12-09','E102','C2'),
 ('A','CHECKOUT',DATE '2026-12-09','E103','C3'),
 ('A','CHECKOUT',DATE '2026-12-09','E104','C4'),
 ('A','CHECKOUT',DATE '2026-12-09','E105','C5'),
 ('A','CHECKOUT',DATE '2026-12-09','E106','C6');

CREATE TEMP TABLE dq_customer_dim (
  tenant_id TEXT NOT NULL,
  customer_ref TEXT NOT NULL,
  valid_from DATE NOT NULL,
  valid_to DATE NOT NULL,
  segment TEXT NOT NULL,
  PRIMARY KEY (tenant_id,customer_ref,valid_from),
  CHECK (valid_to > valid_from)
);

INSERT INTO dq_customer_dim VALUES
 ('A','C1',DATE '2026-01-01',DATE '2027-01-01','RETAIL'),
 ('A','C2',DATE '2026-01-01',DATE '2027-01-01','RETAIL'),
 ('A','C3',DATE '2026-01-01',DATE '2027-01-01','RETAIL'),
 ('A','C4',DATE '2026-01-01',DATE '2027-01-01','BUSINESS'),
 ('A','C5',DATE '2026-01-01',DATE '2027-01-01','RETAIL');

CREATE INDEX dq_dim_tenant_customer_valid_idx
ON dq_customer_dim (tenant_id,customer_ref,valid_from);
~~~

Customer `C6` is intentionally absent to evaluate `MISSING`/`PENDING` parent handling under reference snapshot finality — never assume `C6` is nonexistent in reality.

### 14.2. Temporal Join Preserving Missing Parents

~~~sql
WITH current_keys AS (
  SELECT DISTINCT
    tenant_id,source_system,business_date,logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
)
SELECT e.logical_event_id,l.customer_ref,
       COUNT(d.customer_ref) AS matched_parent_versions,
       CASE
         WHEN COUNT(d.customer_ref)=0
           THEN 'UNRESOLVED_PARENT'
         WHEN COUNT(d.customer_ref)=1
           THEN 'MATCHED'
         ELSE 'AMBIGUOUS_PARENT_OVERLAP'
       END AS result
FROM current_keys AS e
LEFT JOIN dq_event_customer_link AS l
  ON l.tenant_id=e.tenant_id
 AND l.source_system=e.source_system
 AND l.business_date=e.business_date
 AND l.logical_event_id=e.logical_event_id
LEFT JOIN dq_customer_dim AS d
  ON d.tenant_id=l.tenant_id
 AND d.customer_ref=l.customer_ref
 AND e.business_date>=d.valid_from
 AND e.business_date<d.valid_to
GROUP BY e.logical_event_id,l.customer_ref
ORDER BY e.logical_event_id;
~~~

Expected: `E101–E105` return `MATCHED`, while `E106` returns `UNRESOLVED_PARENT`. Overlapping intervals for `C1` trigger `count > 1` and `AMBIGUOUS_PARENT_OVERLAP`. Never "optimize" into an `INNER JOIN` that drops `E106` — running over fewer rows by discarding the defect invalidates the rule.

### 14.3. Choosing Indexes for Reference Joins

When joining on equality of `(tenant_id, customer_ref)` plus `valid_from <= business_date < valid_to`, a B-tree on `(tenant_id, customer_ref, valid_from)` accelerates prefix/range seeks while `valid_to` acts as a residual filter. On large temporal intervals or exclusion constraints, range types with `GiST` can help after ops review — benchmark actual join patterns and maintenance cost before adopting `GiST`.

### 14.4. Separating Pending References from Confirmed Orphans

While customer dimensions await source finality, `E106` stays `PENDING_REFERENCE`. Once finality confirms and the customer remains missing per contract, emit `CONSISTENCY_FAIL`. Fast indexes and pruning **never authorize declaring a source complete**; manifests, heartbeats, and allowed lateness remain independent evidence.

## 15. Timeliness: Two Non-Interchangeable Clocks

### 15.1. Event Time, Ingestion Time, Business Date, and Deadlines

~~~text
occurred_at         business event occurrence time
ingested_at         receipt ingestion timestamp
business_date       contractual business evaluation calendar
source_published_at source snapshot/manifest publish time
evaluated_at        check completion timestamp
published_at        snapshot promoted to serving
business_deadline   consumer SLA time for usable data
~~~

Timeliness checks may inspect `ingested_at - occurred_at` for transport lag, whereas `business_date` completeness covers all expected current keys. Never swap two clocks merely because one column has an index.

### 15.2. Finding Late Arrivals Within the Right Business Partition

~~~sql
SELECT logical_event_id,
       occurred_at,ingested_at,
       EXTRACT(
         EPOCH FROM (ingested_at - occurred_at)
       ) AS ingestion_lag_seconds
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND ingested_at > occurred_at + INTERVAL '10 minutes'
ORDER BY ingested_at;
~~~

Expected: `E106` appears late (~**15 hours 5 minutes**). Note exact retry `E101` arriving 6 minutes later does not turn into two separate late business operations. Clarify in contracts whether lateness tracks **first valid arrival**, **latest retry**, or **current revision arrival**.

### 15.3. Totally Silent Sources

Zero Kafka consumer lag only confirms consumers caught up to delivered offsets — never that producers emitted everything. Similarly, recent `MAX(ingested_at)` never proves all source partitions are ready. Enforce expected-source heartbeats, manifest registries, and **window finality**.

### 15.4. Historical SLAs Under Backfill

Suppose Dec 09 usable data is due at 08:00 on Dec 10. A corrected snapshot arrives at 09:30 and passes all DQ checks. **Current correctness** passes, yet **`on_time_at_original_deadline`** stays FAIL (90 minutes late). Never overwrite historical `published_at`/`ready_at` with `occurred_at` to beautify dashboards.

### 15.5. An Index on One Clock Does Not Serve Another

A BRIN index on `ingested_at` aids latest arrivals; B-tree/partitioning on `business_date` aids per-period backfills. Querying lateness globally across periods may touch multiple partitions or rely on **versioned precomputed DQ metrics** synchronized with late corrections.

## 16. Data Profiling, Statistics, and Aggregation Cost

### 16.1. When Full Scans Are Unavoidable

To know the **exact number of distinct `customer_id`s** in a partition, `COUNT(DISTINCT)` or an exact equivalent must inspect the full population. Indexes can skip heap fetches or presort, yet never magically return exact distinct counts in `O(1)`.

~~~sql
SELECT
    event_type,currency,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT logical_event_id) AS logical_ids,
    COUNT(*) FILTER (WHERE amount_minor < 0)
      AS physical_negative_rows
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
GROUP BY event_type,currency
ORDER BY event_type,currency;
~~~

**Counts at different grains are never interchangeable**: physical negative = 1 here and logical invalid = 1, yet retries on a negative row inflate `physical_negative_rows` above `distinct_invalid`. Grouping by `(currency, event_type)` must also respect privacy rules and guard conflicting revisions on identical logical keys.

### 16.2. Approximate Metrics Only Where Policy Allows

Sampling, approximate distincts, and sketches help **exploratory profiling and drift detection** at scale, provided you:

- Declare `estimate`, sampling method, error bounds/assumptions, coverage, and versions.
- Keep unapproved approximations off critical **exact-required** uniqueness and settlement gates.
- Record `UNKNOWN` if source scope is incomplete or samplers fail.
- Never sum partition-level distinct counts when logical IDs cross partitions.
- Never present sampled failures as the complete population violation count.

### 16.3. Statistics Guide Planners Rather Than Validating Data

`ANALYZE` refreshes planner statistics — it **neither certifies data quality** nor replaces authoritative source manifests. `pg_stats` supplies distribution estimates, not exact business truth. Refresh stats after bulk loads, backfills, or distribution skew changes; never assume yesterday's fast plan survives peak day traffic.

### 16.4. Privacy Is Part of Performance Design

Indexing email/phone/account fields, attaching raw PII via `INCLUDE`, or exposing top-N values copies sensitive data across storage and backups. Index only authorized fields governed by retention, ACLs, encryption, and deletion workflows. Keep literal PII and sensitive business keys out of shared `EXPLAIN` outputs and diagnostic logs.

## 17. Java 17+: Safe DQ Queries with PreparedStatement

### 17.1. Bind Values Instead of Concatenating Input into SQL

**Wrong:**

~~~java
// WRONG: SQL injection and dangerous optional tenant scope.
String sql = "SELECT * FROM dq_raw_events WHERE tenant_id='"
    + userTenant + "' AND business_date='"
    + day + "'";
~~~

A clean repository enforcing typed `Scope`, bound parameters, and separation of physical vs logical counts:

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.Objects;

public final class DqScopeRepository {
    private DqScopeRepository() {}

    public record Scope(
            String tenantId,
            String sourceSystem,
            LocalDate businessDate) {
        public Scope {
            if (tenantId == null || tenantId.isBlank()
                    || sourceSystem == null
                    || sourceSystem.isBlank()
                    || businessDate == null) {
                throw new IllegalArgumentException(
                    "DQ scope requires tenant, source, date");
            }
        }
    }

    public record ScopeCounts(
            long physicalReceipts,
            long distinctLogicalIds) {
        public ScopeCounts {
            if (physicalReceipts < 0 || distinctLogicalIds < 0
                    || distinctLogicalIds > physicalReceipts) {
                throw new IllegalArgumentException(
                    "Impossible scope counts");
            }
        }
    }

    public static ScopeCounts measureObserved(
            Connection connection, Scope scope)
            throws SQLException {
        Objects.requireNonNull(connection);
        Objects.requireNonNull(scope);

        final String sql = """
            SELECT COUNT(*) AS physical_receipts,
                   COUNT(DISTINCT logical_event_id)
                       AS distinct_logical_ids
            FROM dq_raw_events
            WHERE tenant_id = ?
              AND source_system = ?
              AND business_date = ?
            """;
        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, scope.tenantId());
            statement.setString(2, scope.sourceSystem());
            statement.setDate(
                3, Date.valueOf(scope.businessDate()));
            statement.setQueryTimeout(30);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Count query returned no result");
                }
                return new ScopeCounts(
                    rs.getLong("physical_receipts"),
                    rs.getLong("distinct_logical_ids"));
            }
        }
    }
}
~~~

**Important:** `measureObserved` measures only **observed rows**. It must **never return PASS solely because `observed == expected`**; callers verify manifests, exact keysets, required rules, pinned snapshots, and source finality. On `SQLException`, record `CHECK_ERROR`/`UNKNOWN` — **never** return zero. Validate tenant scope against a trusted authorization context rather than an unverified client string.

### 17.2. Parameter Binding Does Not Automatically Guarantee Optimal Plans

`PreparedStatement` switches between custom and generic plans depending on driver, server config, and execution frequency. Under heavy tenant skew or partial-index predicates, generic plans may diverge from custom plans. Benchmark with exact JDBC drivers, bind types, and representative tenant sizes — **never** revert to string interpolation just to coax an index.

### 17.3. The N+1 Query Trap

Looping over one million logical events and running `SELECT parent` per event generates one million database roundtrips. Replace it with:

- A set-based `LEFT JOIN` / `NOT EXISTS` across the business scope.
- Bounded batch lookups with bound parameters.
- Pinned reference snapshots and tenant/as-of indexes.
- Join cardinality and snapshot consistency checks post-rewrite.

Set-based queries run faster, yet omitting `tenant_id` in `ON` still causes cross-tenant fan-out or data exposure.

## 18. Java: Keyset Pagination, Cursors, and Memory Bounds

### 18.1. Large `OFFSET` Skips Vast Numbers of Rows

~~~sql
SELECT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
ORDER BY logical_event_id
OFFSET 1000000 LIMIT 500;
~~~

When paging large keysets, **keyset pagination** avoids scanning past skipped rows:

~~~sql
-- Cursor "E103" is a synthetic example.
SELECT DISTINCT logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND logical_event_id > 'E103'
ORDER BY logical_event_id
LIMIT 500;
~~~

This retrieves one page — **not** a complete DQ evaluation. Mutating sources across pages introduce gaps or duplicates unless pinned via frozen snapshots or proper transaction isolation. For composite identities, cursors must carry **all sort keys**.

### 18.2. Java 17: Fetching Keyset Pages Using Two Fixed SQL Templates

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class DqKeysetPages {
    private DqKeysetPages() {}

    public static List<String> readPage(
            Connection connection,
            DqScopeRepository.Scope scope,
            String afterId,
            int pageSize) throws SQLException {
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException(
                "pageSize must be in [1,1000]");
        }
        if (afterId != null && afterId.isBlank()) {
            throw new IllegalArgumentException(
                "Cursor cannot be blank");
        }

        final String base = """
            SELECT DISTINCT logical_event_id
            FROM dq_raw_events
            WHERE tenant_id=?
              AND source_system=?
              AND business_date=?
            """;
        final String sql = base
            + (afterId == null
                ? " ORDER BY logical_event_id LIMIT ?"
                : " AND logical_event_id > ?"
                  + " ORDER BY logical_event_id LIMIT ?");

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1, scope.tenantId());
            ps.setString(2, scope.sourceSystem());
            ps.setDate(3, Date.valueOf(scope.businessDate()));
            int i = 4;
            if (afterId != null) {
                ps.setString(i++, afterId);
            }
            ps.setInt(i,pageSize);
            ps.setQueryTimeout(30);

            List<String> result = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(rs.getString(1));
                }
            }
            return List.copyOf(result);
        }
    }
}
~~~

Authorize `scope` upstream and avoid logging sensitive business keys. Pin stable collations, deterministic ordering, and frozen snapshots across pages, verifying page completeness. For exact reconciliation, **set-based in-database anti-joins** generally beat streaming every ID into the JVM.

### 18.3. JDBC Fetch Size and Cursors

`PreparedStatement.setFetchSize(500)` activates server-side cursors in pgJDBC **when driver prerequisites hold** (auto-commit disabled and forward-only `ResultSet`). Balance:

~~~text
fetch size vs JVM heap and network round trips
read-only transaction vs consistent snapshot
long transaction vs vacuum bloat and connection pool
query timeout/cancel vs reliable CHECK_ERROR reporting
logging progress without exposing raw business IDs
~~~

Timeouts or broken connections emit `CHECK_ERROR`/`UNKNOWN`, never treating partially streamed rows as full PASS. Avoid holding read transactions open excessively; prefer set-based summaries where feasible.

### 18.4. Never Put User Input into SQL Identifiers

Prepared statements bind **values**, never table or column names. When selecting dynamic assets, resolve approved catalog IDs against fixed allowlisted SQL templates with tenant/role checks — never concatenate schema, table, or partition strings from HTTP parameters. Normally query the **partitioned parent** and let PostgreSQL prune automatically.

## 19. Batch, Streaming, and Revalidation When Data Changes

### 19.1. Batch per `business_date`

~~~text
1. Load expected required source/day scopes
2. Verify source manifest and finality
3. Pin raw/reference/policy snapshot versions
4. Evaluate scoped DQ rules (partitioned scans)
5. Reconcile expected->accepted/quarantine/hold
6. Verify mandatory execution registry
7. Promote candidate atomically or HOLD
8. Publish safe metrics with audit evidence
~~~

When a partition/source stalls with zero data, unrelated tasks may exit 0. Never interpret `status=SUCCESS` of completed subtasks as full batch PASS when expected inventory stays incomplete.

### 19.2. Streaming Event-Time Windows

With window `[09:00, 09:10)` and 5-minute allowed lateness:

~~~text
event_time=09:09, ingested_at=09:12
source manifest/finality still=PENDING
window quality measurement=PENDING/UNKNOWN

after independently verified finality:
  unresolved missing required parent -> FAIL/HOLD
  correction -> new versioned evaluation
~~~

Zero consumer lag verifies offset progress — never source completeness. Watermarks do not replace authoritative source manifests.

### 19.3. Corrections Landing in Historical Partitions

`E106` carries `business_date=09` yet ingested on Dec 10. If `E103` receives a correction on Dec 12 for `business_date=09`, the platform must:

- Route the correction to the proper business partition and revision policy.
- Log the change and impacted partitions.
- Re-evaluate validity, accuracy, uniqueness, and downstream outputs.
- Preserve `on_time_at_original_deadline` untouched by backfills.
- Reject stale `PASS` verdicts carried over from old snapshots.

Never scan only the newest ingest partition simply because "today's files landed there."

### 19.4. Materialized Metrics and Invalidation

A summary table keyed by:

~~~text
tenant/source/business_date/rule_id/rule_version
input_snapshot_id/reference_snapshot_id/policy_version
eligible_count/invalid_count/measurement_state
evaluated_at/checked_as_of/evidence_ref
~~~

speeds dashboard lookups without re-scanning raw storage. Whenever sources, references, or policies change, emit a **new evaluation version** and supersede/invalidate stale rows with audit — never sum two evaluations for one period as separate events, and surface `STALE`/`CHECK_ERROR` when summary builds fail rather than showing "0 violations."

### 19.5. Partition Maintenance Is Real Operational Workload

Partition pruning remains reliable only when operations sustain:

~~~text
future partition creation before next event arrival
default partition monitoring and migration
index creation/attachment and statistics per child
retention/archive process with required legal holds
late-correction and revalidation routing
partition size/skew and row count checks
~~~

Missing child partitions break inserts or divert rows into a default partition where pruning/planning behaves unpredictably. **Never** delete default-partition rows just because "they don't match today"; triage and inspect source contracts.

## 20. Fair Benchmarking: Correctness First, Speed Second

### 20.1. Fixing Comparison Conditions

Two queries qualify for speed comparison only after proving **identical DQ findings/metrics** under pinned context:

~~~text
workload_id / SQL revision
rule_id / rule_version / policy_version
business identity grain / eligibility
tenant/source/business period
source/reference/expected snapshots
actual data volume and distribution
index/partition layout and statistics age
PostgreSQL/driver versions and settings
concurrent workloads / pool size
cache warmup policy / run count
~~~

Never pit an old query scanning all tenants against a new query scanning tenant A, or physical counts against distinct logical IDs — those are **two different computations**.

### 20.2. Key Telemetry Metrics

| Metric | Meaning | Accompanying context |
| --- | --- | --- |
| `latency_p50/p95/p99` | Runtime distribution. | Trials, cache state, concurrency. |
| `planning_time` | Optimizer overhead. | Partition count, SQL complexity. |
| `execution_time` | SQL runtime. | Frozen scope, indexes/stats. |
| `shared_hit/read_buffers` | Buffer cache hits vs reads. | Plans and cache warmth. |
| `temp_read/written` | Sort/hash disk spills. | `work_mem` / workers. |
| `estimated vs actual rows` | Cardinality estimate accuracy. | Stats freshness, skew. |
| `partitions_scanned` | Effective pruning. | Expected partition set. |
| `CPU/I/O pressure` | System-wide resource load. | Concurrent workloads. |
| `insert throughput` | Index write maintenance cost. | WAL, storage, vacuum. |
| `index/storage growth` | Long-term footprint. | Retention and maintenance. |
| `mandatory_eval_coverage` | Correctness safeguard. | Expected rule instances. |
| `source/readiness lateness` | End-to-end product timeliness. | Original business deadline. |

Dropping query time from 20 min to 2 min while pushing ingestion lag up by 30 min degrades **end-to-end timeliness**. Benchmark source-expected through verified-usable delivery, not `SELECT` alone.

### 20.3. Illustrative Analysis Table

**All figures are hypothetical, not live system measurements:**

| Metric | Design A | Design B |
| --- | ---: | ---: |
| Eligible logical IDs | 1,000,000 | 1,000,000 |
| Expected distinct IDs | 1,000,000 | 1,000,000 |
| DQ finding IDs | 1,250 | 1,250 |
| Execution latency p95 | 48 s | 11 s |
| Shared read buffers | 80,000 | 18,000 |
| Ingest throughput | 50k/s | 42k/s |
| Mandatory evaluation coverage | 100% | 100% |

Never judge Design B superior from `p95` alone if ingest overhead or replication lag breaches SLAs; always confirm **exact finding identities/reasons, snapshots, and counts** first.

### 20.4. Why Plans Shift Across Tenants

- Tenant A is massive while Tenant B is tiny.
- Peak sales skew `event_type`, amount, and sources.
- Backfills/corrections cluster into old partitions.
- Stats lag behind bulk ingestion (`ANALYZE` stale).
- JDBC `PreparedStatement` flips between custom and generic plans.
- Cold vs warm caches and concurrent DDL/autovacuum.
- `work_mem`, parallel worker availability, and connection load.
- Multiple SCD validity rows in references.

Never use one small tenant to validate all tenants. Benchmark across size cohorts, periods, correction loads, and concurrency.

### 20.5. Asserting Exact Findings Ahead of Timing

~~~sql
-- Synthetic fixture comparing two outputs under equal policy/snapshot.
WITH old_findings(event_id,rule_id,error_code) AS (
  VALUES ('E103','PAID_NONNEGATIVE','NEGATIVE_AMOUNT'),
         ('E105','LEDGER_AMOUNT_MATCH','AMOUNT_MISMATCH')
),
new_findings(event_id,rule_id,error_code) AS (
  VALUES ('E103','PAID_NONNEGATIVE','NEGATIVE_AMOUNT'),
         ('E105','LEDGER_AMOUNT_MATCH','AMOUNT_MISMATCH')
),
old_minus_new AS (
  SELECT * FROM old_findings
  EXCEPT SELECT * FROM new_findings
),
new_minus_old AS (
  SELECT * FROM new_findings
  EXCEPT SELECT * FROM old_findings
)
SELECT 'OLD_ONLY' AS side,*
FROM old_minus_new
UNION ALL
SELECT 'NEW_ONLY' AS side,*
FROM new_minus_old;
~~~

Expected: 0 rows. Production diffs check tenant, source, date, business key, rule version, reason, severity, decisions, numeric metrics, and measurement coverage. Because `EXCEPT` removes duplicates, verify multiplicity per business key separately when duplicate occurrences matter.

## 21. Advanced Optimizations and Essential Limits

### 21.1. Partition-Wise Joins and Aggregates

PostgreSQL can execute partition-wise joins/aggregates when partition keys and schemes match, depending on version and GUC flags. Check `EXPLAIN` to confirm. When global uniqueness demands **`DISTINCT` across partitions**, never sum per-partition `COUNT(DISTINCT ...)` values. Never invent fake date-equality join keys between misaligned calendars solely to force partition-wise execution.

### 21.2. Planner Pruning vs Row-Level Filtering

Partition pruning skips child relations before/during execution. Index scans locate candidate tuples inside surviving children. `Filter` operators discard non-matching rows **after fetching**. Never lump all predicates under "pruning": read plan nodes, `Subplans Removed`, executed children, and `Rows Removed by Filter`.

### 21.3. Rollups and Materialized Views

Per-`(tenant, source, date, rule)` summary tables speed dashboards only when maintaining:

- One active evaluated version per scope with explicit snapshot and policy IDs.
- Automatic invalidation upon late corrections or reference changes.
- Mathematically valid combiners across distinct keys and revisions.
- Expected source and rule coverage metrics inside the summary.
- Explicit separation of `PENDING`/`CHECK_ERROR`/`MISSING_RESULT` from `0`.
- Strict ACLs over sensitive cohorts or rule metadata.

### 21.4. Implicit Casts in Expressions and Indexes

Implicit casts (e.g., text vs date, local timezone vs UTC) silently break index matching or change semantics. Bind exact types and contracts. Build expression indexes only for approved business canonicalization — never lowercase an enum whose rule specifies case-sensitive checks merely to use an index.

### 21.5. Parallelism and Memory Pressure

Parallel scans/aggregates cut wall time on huge partitions, subject to trade-offs:

- `work_mem` applies **per sort/hash operator per worker**, not as a global query cap.
- Tenant skew funnels disproportionate rows into a single worker.
- Concurrent workers contend with ingestion for CPU and I/O.
- Excess workers can lower overall system throughput.
- Primary WAL amplification and replica lag still restrict downstream timeliness.

Benchmark under realistic concurrency and resource budgets rather than chasing fastest isolated latency.

### 21.6. Replica Lag and Snapshot Alignment

A `PASS` evaluated on a read replica at source snapshot `S1` cannot authorize publishing a candidate built from `S2`. Bind every verdict to:

~~~text
source_snapshot_id
reference_snapshot_id
replica_replay_position / lag
manifest_id / checked_at
candidate_output_snapshot_id
rule_policy_version
~~~

Accept evaluations only once the replica confirms all required snapshots arrived; unknown replay positions remain `PENDING`/`CHECK_ERROR`, never PASS.

## 22. Governance and DQ Performance Operations

### 22.1. Budgeting by Rule Criticality

~~~text
critical prepublish gates:
  exact and mandatory
  HOLD when coverage/measurement uncertain

exploratory profiling:
  approved samples/estimates
  labeled PROVISIONAL with error bounds

postpublish monitoring:
  incremental metrics and summaries
  must preserve freshness/coverage evidence
~~~

Never downgrade critical full-scan gates to sampling while keeping `COMPLETE`/`PASS`. Timeouts record `CHECK_ERROR` and enforce `HOLD`/retry/last-known-good per policy — never fail open just because time ran out.

### 22.2. Change Review for New Indexes and Partitions

Adding indexes expands storage/backups, WAL volume, autovacuum overhead, replication lag, unrelated query plans, and copies of sensitive fields. Document:

~~~text
change ID and owner
affected tables/partitions/rules
before/after EXPLAIN and measured workload
index/DDL deployment and lock strategy
write throughput and maintenance cost
rollback plan and regression tests
post-deploy observation window
~~~

Never copy lab indexes straight to production; roll out via authorized, lock-safe migrations.

### 22.3. Monitoring Beyond Latency

Essential SLIs:

| SLI | Denominator / scope |
| --- | --- |
| `dq_gate_latency_p95` | Completed mandatory evaluations in scope. |
| `mandatory_rule_coverage` | Expected mandatory check instances. |
| `manifest_coverage` | Expected required source/day scopes. |
| `partition_pruning_ratio` | Relevant partitions vs actually scanned, per workload. |
| `index_hit/read_profile` | Buffer hits/reads on representative queries. |
| `query_timeout_count` | Failed DQ executions (distinct from data FAILs). |
| `late_partition_recheck_lag` | Correction arrival to verified re-evaluation. |
| `source_to_usable_lag` | Original deadline vs verified usable snapshot availability. |
| `index_write_amplification` | Measured write throughput and storage cost impact. |
| `plan_regression_rate` | Tested plans exceeding approved resource budgets. |
| `default_partition_backlog` | Unrouted/unclassified rows or scopes in default partition. |
| `replica_snapshot_lag` | Required snapshot vs replica replay position. |

A sub-200ms query that **skipped mandatory checkers** is a failure, not a win. Display coverage beside latency on every view.

### 22.4. Preventing Data Leaks Through Plans and Benchmarks

`EXPLAIN` literals, bound-parameter logs, APM traces, screenshots, and indexes can expose account numbers, emails, tokens, or sensitive keys. Share only synthetic inputs, opaque IDs, and aggregated plan metrics; enforce least privilege, retention caps, and tenant isolation over diagnostics.

## 23. Common Mistakes

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Assuming partitioning automatically prunes every query | Broad scans and planning overhead | Inspect actual child scans in `EXPLAIN` |
| Filtering `ingested_at` for `business_date` completeness | Drops valid late events | Scope by `business_date`; use ingest time for latency |
| Timezone-dependent `DATE(ts)` casts | Missed partitions and wrong day buckets | Use calendar-aligned typed half-open instants |
| `BETWEEN ...23:59:59` on timestamps | Drops end-of-day fractional seconds | Use `>= start AND < next_start` |
| Omitting tenant/source predicates | Bloated scans and cross-tenant exposure | Enforce trusted auth and mandatory scopes |
| Filtering optional parents in `WHERE` after `LEFT JOIN` | Hides missing/unmatched children | Place parent conditions inside `ON` with expected-left |
| Indexing as many columns as possible | Heavy writes, ignored indexes | Match key order to top query workloads |
| Using partial indexes as denominators | Wrong failure rates | Measure eligible counts independently |
| Using `LIMIT 1` to count violations | Reports partial fails as "1 error" | Record partial fails with `UNKNOWN` totals |
| Treating raw `COUNT(*)` as business ops | Retries inflate business counts | Key by stable logical IDs and revisions |
| Putting `UNIQUE` on raw tables blocking retries | Drops audit receipts and replays | Use append-only raw + separate DQ dedup ledger |
| Summing partition-local distincts | Drops cross-partition duplicates | Group globally or enforce disjoint contracts |
| Indexing without `ANALYZE` or skew checks | Planner picks catastrophic plans | Refresh stats and benchmark skewed cohorts |
| Forcing Index Scans on high-fraction reads | Random I/O loses to sequential scan | Compare actual buffers and latency |
| Promoting stale `PASS` across snapshots | Releases unverified candidate data | Bind verdicts strictly to exact snapshots |
| Disabling checkers to meet SLAs | False-green monitoring | Emit `CHECK_ERROR`/`HOLD` and fix performance safely |
| Measuring `SELECT` time alone | Degrades ingestion and end-to-end SLA | Run end-to-end workload benchmarks |
| Reading lagging replicas as current | Misses latest events/corrections | Pin snapshot/replay attestation |
| Ignoring default partitions and backfills | Rows vanish or stall out of scope | Monitor partition lifecycle and backlogs |
| Exiting 0 when CI quality queries find errors | Broken hard gates | Propagate nonzero assertions properly |
| Concatenating identifiers/values into SQL | SQL injection and tenant bypass | Use allowlists and parameter binding |
| Sharing raw keys in `EXPLAIN` diagnostics | PII leakage | Redact literals and use opaque references |

## 24. Sixty Boundary Test Cases

Each case captures `test_id, source/reference/policy snapshot, expected scope, fixture, expected findings/measurement_state, expected plan behavior, evidence`. Performance testing requires both **logical equivalence** and **resource budgets**; a clean execution plan missing business keys still FAILS.

### 24.1. Group A — Partitions, Time Predicates, and Pruning (T01–T15)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T01** | `business_date=09` with 09 and 10 child partitions. | Exact Dec 09 rows; plan prunes partition 10 where applicable. |
| **T02** | `E106` has `business_date=09`, `ingested_at=10`. | `business_date=09` completeness still counts `E106`. |
| **T03** | Replace `business_date=09` with `ingest_day=09`. | Equivalence FAIL; rejected as invalid optimization. |
| **T04** | `BETWEEN 00:00 AND 23:59:59` timestamp filter. | Drops trailing sub-seconds; switch to half-open bounds. |
| **T05** | Adding fixed `+24h` across a DST boundary. | Wrong on 23h/25h days; convert local bounds via zone ID. |
| **T06** | `occurred_at::DATE` across changing session TZs. | Scope drifts; require explicit timezone/calendar contract. |
| **T07** | Partition `2026-12-11` absent on arrival. | Alerts on insert failure or default routing, never silent drop. |
| **T08** | Default partition catches out-of-range rows. | Inventoried and triaged, never purged to clean dashboards. |
| **T09** | 1,000 daily partitions for a single-day rule. | Verify planning overhead and pruning via plan inspection. |
| **T10** | Daily check against monthly partitions. | Reads extra rows; evaluate index/granularity benchmarks. |
| **T11** | Dec 09 correction lands on Dec 12. | Revalidates Dec 09 partition, not just latest ingest partition. |
| **T12** | Identical `event_id` across two business days. | Never claim global uniqueness from per-day constraints alone. |
| **T13** | Generic prepared plan skips pruning unlike custom plan. | Tune plans/parameters safely without string interpolation. |
| **T14** | Query filters `tenant_id` with no partition key. | Scans multiple partitions; verify via actual plan. |
| **T15** | Missing child partition index or `ANALYZE` stats. | Detect missing maintenance and gate per policy. |

### 24.2. Group B — Indexes, Optimizer, and Memory (T16–T30)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T16** | Composite `(tenant, source, date, event)` with full equality. | Candidate index path verified; exact output matches. |
| **T17** | Date-only filter against tenant-leading index. | Planner may `Seq Scan`; measure rather than forcing indexes. |
| **T18** | Partial index `PAID amount<0`, rare violations. | Speeds defect lookups while denominator scans eligible set. |
| **T19** | `amount<10` query vs `amount<0` partial index. | Partial index cannot cover `<10`; never force misuse. |
| **T20** | `INCLUDE(amount, currency)` with dirty visibility map. | `Index Only Scan` still incurs `Heap Fetches`; measure live. |
| **T21** | BRIN `ingested_at` under random historical backfills. | Correlation drops and rechecks spike; test B-tree/seq scans. |
| **T22** | 95% of partition rows eligible. | `Seq Scan` wins; judge by I/O/latency rather than node name. |
| **T23** | Stats stale after 10× growth. | Cardinality skews; run `ANALYZE` and re-benchmark. |
| **T24** | Small tenant runs fast while giant tenant stalls. | Benchmark across skewed cohorts and plans. |
| **T25** | `Sort` or `HashAggregate` spills to temp disk. | High `temp read/written`; tune scope, indexes, or `work_mem`. |
| **T26** | Adding 8 indexes drops ingestion rate. | Measure end-to-end freshness and write amplification. |
| **T27** | Overlapping SCD parent multiplies join rows. | Fan-out FAILS check regardless of low query latency. |
| **T28** | `Index Only Scan` reports high `Heap Fetches`. | Do not assume zero heap I/O without visibility checks. |
| **T29** | Planner picks Nested Loop over 10M outer rows. | Fix estimates, indexes, and stats rather than raising `work_mem` blindly. |
| **T30** | More parallel workers raise overall tail latency. | Measure p95 throughput under concurrency, not single-run lows. |

### 24.3. Group C — Semantics of Six DQ Dimensions (T31–T45)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T31** | 7 receipts, 6 logical IDs, manifest expects 6. | Completeness = 6/6, never 7/6. |
| **T32** | 6 actual keys with 1 missing + 1 extra. | Exact keyset diff FAILS even though counts match. |
| **T33** | Required source C `PENDING`, observed=0. | `PENDING`/`UNKNOWN`, never PASS. |
| **T34** | Required source D lacks a manifest row. | `MISSING_MANIFEST`/`UNKNOWN`; alerts on expected scope. |
| **T35** | Complete manifest expects 0, observes 0. | `COMPLETE_ZERO`, 0/0 rate reported N/A. |
| **T36** | Checker times out mid-run. | `CHECK_ERROR`/`UNKNOWN`, never 0 violations. |
| **T37** | Partial scan hits one critical defect before stopping. | Outcome `FAIL`, total violations `UNKNOWN`, release `BLOCKED`. |
| **T38** | `LIMIT 100` checking 1M IDs. | Cannot certify `COMPLETE`/`PASS`. |
| **T39** | `E103` `PAID` negative amount. | Validity FAIL under eligible `PAID` contract. |
| **T40** | `E104` `REFUNDED` under `PAID`-only rule. | Properly excluded from eligible denominator. |
| **T41** | `E101` retry with identical revision/fingerprint. | Retry count increments; business duplicate effect unconfirmed. |
| **T42** | Identical key/revision with differing fingerprints. | Conflict HOLD, never last-writer-wins. |
| **T43** | `E105` amount diverges from authoritative ledger. | Per-key accuracy mismatch; aggregate sums cannot mask it. |
| **T44** | Parent `C6` lacks sealed reference snapshot. | `PENDING_REFERENCE`/`UNKNOWN` until final; never inner-join away. |
| **T45** | Corrected data ready 09:30 past 08:00 deadline. | Historical on-time FAIL (90m late) even when current accuracy PASSes. |

### 24.4. Group D — JDBC, Operations, and Safety (T46–T60)

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| **T46** | Nullable tenant via optional `OR`. | Enforce auth and non-null bounds; no full-tenant bypass. |
| **T47** | Client supplies arbitrary table name string. | Enforce allowlists; prohibit string concatenation. |
| **T48** | JDBC timeout mid-scan. | `CHECK_ERROR` and partial state `UNKNOWN`, never PASS. |
| **T49** | Keyset paging across mutating snapshots. | Detect or prevent torn pages using pinned snapshots. |
| **T50** | `OFFSET 1,000,000 LIMIT 500`. | Switch to keyset pagination and confirm exact output parity. |
| **T51** | Single-column cursor over composite sort keys. | Fix cursor to cover the full deterministic sort key. |
| **T52** | Server cursor holds long read transaction. | Manage pool exhaustion, vacuum bloat, and timeouts. |
| **T53** | Replica evaluated S1 while candidate uses S2. | Snapshot mismatch; block publishing S2. |
| **T54** | Un-invalidated rollup summary after correction. | `STALE`/revalidate; never serve prior PASS. |
| **T55** | Missing mandatory rule execution result. | `MISSING_RESULT`/`UNKNOWN`; hold pre-publish gate. |
| **T56** | SQL surfaces violations yet process exits 0. | Wire proper assertions and nonzero CI exits. |
| **T57** | Faster query drops 1,000 invalid keys. | Logical equivalence FAIL; reject optimization. |
| **T58** | Covering `INCLUDE` index copies raw emails/accounts. | Security/privacy review and least privilege applied. |
| **T59** | Fast `SELECT` slows ingest past SLA. | End-to-end regression; revisit index/design. |
| **T60** | Critical DQ FAIL while weighted score = 99.9%. | Hard gate BLOCKS independently of composite score. |

### 24.5. Five Recommended Mutation Drills

**Drill A — One Missing Key**

~~~text
input: manifest E101..E106
mutate: remove E106 from a normalized candidate
expected:
  missing-key anti-join detects E106
  completeness FAIL despite fast runtime
  release gate BLOCK if critical
~~~

**Drill B — Ingestion vs Business Date**

~~~text
input: E106 has business_date=09, ingested_at=10
mutate: change filter from business_date to ingest date
expected:
  exact keyset comparison shows changed population
  optimization rejected as semantically invalid
~~~

**Drill C — Parent Fan-Out**

~~~text
input: one customer has two overlapping SCD versions
expected:
  consistency duplicate-parent finding
  candidate not silently accepts multiplied facts
  join/cardinality checks fail independent of latency
~~~

**Drill D — Checker Outage**

~~~text
input: mandatory completeness checker times out
expected:
  CHECK_ERROR/UNKNOWN, no reported zero violations
  expected rule execution coverage incomplete
  release HOLD
~~~

**Drill E — Stale Snapshot**

~~~text
input:
  data source updated from S1 to S2
  cached summary and replica still on S1
expected:
  evaluation snapshot IDs mismatch
  stale PASS rejected; revalidate S2
  old historical evaluation retained for audit
~~~

Execute chaos/mutation drills in isolated synthetic sandboxes. If a drill fails to run due to test-harness failure, record `CHECK_ERROR` and executed count rather than reporting PASS.

## 25. Practice Exercises

### Exercise A — Partition Pruning and Business-Date Semantics

Given Section 5's fixture:

~~~text
business_date=2026-12-09, tenant A, source CHECKOUT
physical receipts: 7
distinct logical IDs: 6
E106 business_date=09, ingested_at=10
business_date=2026-12-10 contains E201(A), E301(B)
~~~

**Tasks:**

1. Write the optimal filter for tenant A's Dec 09 DQ completeness check.
2. Write the Dec 09 `ingested_at` filter and state what it misses.
3. State which partitions prune under the date predicate.
4. Explain why inspecting `EXPLAIN` is mandatory instead of assuming index use.
5. Contrast switching from daily to monthly partitions.
6. Distinguish a `DATE` partition key from half-open `TIMESTAMPTZ` bounds.
7. If a Dec 09 correction arrives on Dec 12, describe how to re-evaluate.
8. Explain why `UNIQUE (business_date, receipt_id)` never proves global business uniqueness.

### Exercise B — Index Design and Execution Plan Reading

A synthetic data product has:

~~~text
500 million raw receipts, 24 months
80 tenants, 3 source types
top rule 1: per-tenant/per-day exact keyset match
top rule 2: detect PAID amount_minor<0
top rule 3: lookup current operation revision
top rule 4: per-day aggregate across all tenants
~~~

**Tasks:**

1. Recommend a partition key and granularity to benchmark.
2. Propose two candidate composite indexes and their column orderings.
3. Propose a partial index for rare invalid rows.
4. Explain why that partial index cannot replace eligible denominators.
5. State when BRIN on `ingested_at` helps vs hurts.
6. What happens if `Index Only Scan` reports many `Heap Fetches`?
7. Name 6 execution plan metrics to compare.
8. When partition count grows and planning slows down, what options help?
9. Why can adding many indexes hurt end-to-end SLAs?
10. Is a `Seq Scan` on a daily partition always a regression?

### Exercise C — Writing SQL Across Six DQ Dimensions Within Scope

On the fixture:

~~~text
manifest A/CHECKOUT/09 COMPLETE expected6
raw receipts7; distinct current IDs6
PAID eligible logical IDs5
E103 PAID amount_minor=-500
authoritative ledger E105 expected=49,000 vs raw=50,000
customer parent C6 unresolved
E106 late arrival ingested next day
~~~

**Tasks:**

1. Compute raw keyset completeness and explain why `7/6` is wrong.
2. Compute the `PAID` amount invalid rate.
3. Distinguish `E101` retry from confirmed duplicate business effects.
4. Explain the SQL detecting `E105`'s accuracy mismatch.
5. Describe `E106`'s consistency state under source finality.
6. Compute `E106`'s approximate ingestion lag.
7. If execution times out right after `E103`, is `1` the total defect count?
8. Design a two-way anti-join plus multiplicity check.
9. Where must tenant/date filters go so `LEFT JOIN` stays intact?
10. List 3 measurements that `SELECT COUNT(*)` cannot replace.

### Exercise D — Optimizing Without Changing Results

A team edits a check:

~~~sql
-- Old: full scoped population.
SELECT COUNT(DISTINCT logical_event_id)
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09';

-- New: cap at 100 rows for speed.
SELECT COUNT(DISTINCT logical_event_id)
FROM (
  SELECT logical_event_id
  FROM dq_raw_events
  WHERE tenant_id='A'
    AND source_system='CHECKOUT'
    AND business_date=DATE '2026-12-09'
  LIMIT 100
) AS sample;
~~~

**Tasks:**

1. On the 7-row fixture, can both queries match? Why does that prove nothing?
2. At 1 million rows, may the new query report `COMPLETE`/`PASS`?
3. Propose a partition/index optimization dropping zero records.
4. Specify exact equivalence verification across keysets and findings.
5. If stopping early after one confirmed violation, how do you record state and counts?
6. When a checker times out, what must the release gate decide?
7. Name at least 6 benchmark metrics to measure.
8. If the new query runs faster while ingestion slows down, how should you judge it?

### Exercise E — Java/JDBC and Snapshot Consistency

A Java 17 service uses `PreparedStatement` to page results:

~~~text
pageSize=500
ORDER BY logical_event_id
afterId=last key from previous page
transaction isolation=READ COMMITTED
source table receives new/updated rows concurrently
SQL exception on page 4
~~~

**Tasks:**

1. How can gaps or duplicates appear between pages?
2. After reading 3 pages cleanly, can you declare full completeness `PASS`?
3. Why must cursors enforce matching types, order, and collations?
4. How do you ensure consistent snapshots without long-running transactions?
5. What DQ state must be emitted upon the page 4 `SQLException`?
6. Why must tenant/table strings never be concatenated from HTTP requests?
7. Contrast keyset pagination, `OFFSET`, and set-based anti-joins.
8. If keys carry personal identifiers, what logging controls apply?

### Exercise F — Streaming, Late Corrections, and Reference Snapshots

A system operates under:

~~~text
event-time window [09:00,09:10)
allowed lateness 5 minutes
source parent manifest PENDING at 09:12
consumer deadline 09:18
correction arrives at 09:20
read replica at source snapshot S1
candidate output depends on source S2
~~~

**Tasks:**

1. At 09:12, is a missing parent already a confirmed `FAIL`?
2. Once the manifest seals `COMPLETE`, which validations must re-run?
3. If data becomes usable at 09:30, what is historical timeliness?
4. Can replica `S1`'s `PASS` release candidate `S2`?
5. List 5 fields mandatory in DQ evidence.
6. Which partitions need rechecking when corrections arrive?
7. Distinguish ingestion lag, consumer lag, and data completeness.
8. Why is timezone-dependent timestamp `DATE` casting risky?

### Exercise G — Designing End-to-End DQ Platform Optimizations

Given simulated production metrics:

~~~text
required source/day scopes = 100
verified authoritative manifests = 96
mandatory DQ check instances = 2000
completed mandatory instances = 1920
CHECK_ERROR=50; MISSING_RESULT=30
daily raw volume = 100 million physical receipts
distinct business operations = 98 million
query latency p95 before index = 60 seconds
query latency p95 after index = 12 seconds
ingest throughput before = 100k receipts/s
ingest throughput after = 70k receipts/s
late corrections affect 3 older business partitions
~~~

**Tasks:**

1. Calculate source manifest coverage and mandatory check coverage.
2. May you declare 100% completeness or full batch `PASS`?
3. Distinguish 100M physical receipts from 98M business operations.
4. Recommend partition key/granularity and two indexes to benchmark.
5. Outline the revalidation plan for the 3 corrected partitions.
6. Calculate `p95 SELECT` speedup and ingest throughput degradation.
7. When current correctness passes yet timeliness misses SLA, how do you report metrics?
8. Define at least 8 SLIs/SLOs and 4 critical release gates.
9. Design a logical-equivalence benchmark plan with at least 8 test cases.
10. Draft an evidence-based executive summary without claiming "optimization done" while coverage lags.

## 26. Suggested Answers and Rationale

### Answer Key A — Partitions and Business Dates

1. Filter `WHERE tenant_id='A' AND source_system='CHECKOUT' AND business_date=DATE '2026-12-09'`, then reconcile against the expected manifest/keyset over the identical scope rather than counting raw rows alone.
2. Filtering `ingested_at >= TIMESTAMPTZ '2026-12-09 00:00+07' AND ingested_at < TIMESTAMPTZ '2026-12-10 00:00+07'` captures **6 physical receipts and 5 distinct logical IDs** on Dec 09, missing `E106` (ingested 00:10 Dec 10) despite `business_date=09`. It also risks pulling rows from other business dates ingested that day.
3. With equality on partition key `business_date`, the planner can scan only `dq_raw_20261209` and prune `dq_raw_20261210` — verify via live execution plans rather than assuming.
4. The planner weighs costs, stats, cache, and row counts; on 7 rows, sequential scan wins easily. An index may be skipped — `EXPLAIN` reveals the actual plan, pruning, and buffers.
5. Monthly cuts partition metadata overhead while making single-day queries read larger slices or rely on selective indexes; daily narrows scans at higher DDL/stats/maintenance cost. Benchmark workload, retention, and planning time.
6. `business_date` is a contract-normalized calendar date; `TIMESTAMPTZ` represents instants needing timezone-aware `>= start AND < next_start` half-open intervals to preserve sub-seconds.
7. A Dec 12 correction for `business_date=09` must target the Dec 09 partition, revalidate against pinned source/reference/policy snapshots, refresh downstream consumers, and preserve historical SLAs.
8. Per-day unique `receipt_id` never prevents an event/business operation ID from recurring on multiple days, nor stops retries/revisions from creating multiple receipts per business key. Global business uniqueness needs a dedicated operation ledger.

### Answer Key B — Indexes and Planner

1. Range-partition by `business_date` and benchmark daily vs weekly/monthly granularity by row volume, retention, and query pattern. Never switch partition keys to `ingested_at` merely for convenience when `business_date` differs.
2. Candidates: `(tenant_id, source_system, business_date, logical_event_id, source_revision DESC)` for per-tenant/day lookups and current-revision selection, plus `(business_date, tenant_id, source_system)` for all-tenant daily aggregations (benchmark against partition sequential scans).
3. `CREATE INDEX ... ON dq_raw_events (tenant_id, source_system, business_date, logical_event_id) WHERE event_type='PAID' AND amount_minor<0`. Populate realistic data scale before expecting the planner to pick it over sequential scans.
4. The partial index tracks only negative `PAID` violations, lacking all non-negative eligible `PAID` rows needed for the denominator.
5. BRIN excels when `ingested_at` correlates tightly with physical append order for range scans; it degrades under scattered backfills/updates or selective ID lookups.
6. Non-all-visible visibility maps force heap fetches, increasing physical I/O; measure `BUFFERS` and `Heap Fetches` rather than assuming zero heap access.
7. Compare any six with interpretation: child partitions scanned, estimated vs actual rows, buffers hit/read, `Rows Removed by Filter`, sort temp spills, planning/execution time, join algorithm, parallel workers.
8. Reduce excessive partitioning (daily → weekly/monthly), confirm pruning works, tune stats/schemas, adopt versioned rollups, and measure planner overhead.
9. Every insert updates all indexes, inflating WAL, storage, vacuum load, and replication lag — risking ingestion and freshness SLAs.
10. Not necessarily: on narrow partitions or high row selectivity, `Seq Scan` can outperform index lookups. Judge by exact output parity, buffers, and p95 under representative load.

### Answer Key C — Six Dimensions and Logical Correctness

1. `RawKeyCoverage = 6/6 = 100%` over exact verified keys. `7/6 ≈ 116.67%` mixes physical receipts with expected logical IDs (**wrong grain**) because `E101` retried identically once.
2. Eligible `PAID` IDs = `E101, E102, E103, E105, E106` (5). Negative `PAID` defect = `E103` (1). `InvalidRate = 1/5 = 20%`. Refund `E104` stays out of the `PAID`-only rule.
3. `E101`'s two physical receipts share ID, revision, and fingerprint — an **exact retry candidate**. Confirming zero duplicate business charges requires operation-ledger or payment-provider evidence, never message counts alone.
4. Pin canonical raw selection and ledger `R1`, join on `(tenant, source, business_date, logical_event_id)`, and test `amount_minor IS DISTINCT FROM expected_amount_minor` plus currency; only `E105` diverges (50,000 vs 49,000 minor VND).
5. `E106` links to customer `C6`, which finds no SCD parent. Emit `PENDING_REFERENCE` if reference finality is open, or `CONSISTENCY_FAIL` once confirmed finalized — never silently drop `E106` via inner join.
6. `E106` spanned Dec 09 09:05 to Dec 10 00:10 (~**15 hours 5 minutes**). Clarify first-receipt vs current-revision basis under retries.
7. No. Emit `PARTIAL_WITH_CONFIRMED_FAIL`/`FAIL` with `invalid_total = UNKNOWN` if aborted early. Infrastructure timeouts also write `CHECK_ERROR` metadata rather than treating 1 as total.
8. `expected EXCEPT actual` catches missing keys; `actual EXCEPT expected` catches extras; `GROUP BY full business key HAVING COUNT(*) <> 1` on current decisions checks multiplicity after preflighting same-revision fingerprints.
9. Put child/preserved-side tenant/date filters in scoped CTEs or `WHERE` cleanly; put optional parent match/validity conditions inside `ON` so unmatched child rows stay visible.
10. Examples: exact source→raw keyset completeness (needs manifest), per-key/currency financial accuracy (needs ledger), duplicate business effects (needs operation ledger), source readiness (needs manifest), multi-clock timeliness, and expected check execution coverage.

### Answer Key D — Never Trade Completeness for Sampling

1. On a 7-row fixture, `LIMIT 100` fetches everything and returns 6 accidentally. At production scale it truncates uninspected keys; accidental equality proves zero equivalence.
2. No. `LIMIT 100` covers a partial sample only and can never certify `COMPLETE`/`PASS` for 1M IDs.
3. Combine `business_date` partition pruning, composite `(tenant, source, date, key)` indexes, set-based anti-joins/aggregates, updated stats, and benchmarks without trimming denominators.
4. On identical frozen snapshots, run `old EXCEPT new` and `new EXCEPT old` over full business keys, rule IDs/versions, outcomes/reasons, and numeric metrics, plus duplicate multiplicity and execution coverage.
5. An early confirmed defect yields `FAIL` for that scope while total violation count remains `UNKNOWN`; separate early-stop alerts from complete measurement.
6. Emit `CHECK_ERROR`/`UNKNOWN`; retry or enforce `HOLD`/last-known-good per mandatory gate, never defaulting to 0 invalid.
7. Measure p50/p95/p99 latency, planning/execution time, buffer hits/reads, temp spills, rows examined/filtered, index footprint, ingest throughput, mandatory coverage, replication lag, and resource utilization.
8. Evaluate end-to-end latency from source arrival to verified usable data. If index write amplification pushes ingestion past SLA, revisit index width/count or query design.

### Answer Key E — Java/JDBC, Paging, and Snapshot Consistency

1. Under `READ COMMITTED`, each page query reads a fresh snapshot; concurrent inserts, deletes, or key/revision edits shift boundaries and create gaps or duplicate keys across pages (worse with `OFFSET`).
2. No. Reading three pages is a **partial scan**; verify the complete keyset against a frozen snapshot and manifest before certifying completeness.
3. Cursors require matching column types, collations, deterministic `ORDER BY`, and tie-breakers. Using `event_id` alone on composite identities skips colliding keys across tenants or revisions.
4. Read from immutable source snapshot/run IDs or bounded repeatable-read transactions without holding pools/vacuum open too long; at scale prefer in-DB set comparisons or versioned chunks.
5. Page 4 `SQLException` produces `CHECK_ERROR`/`UNKNOWN` for incomplete measurement — never PASS or 0 defects. Preserve confirmed partial defects without fabricating totals.
6. Bind parameter values; verify tenant authorization from trusted context and map asset identifiers from allowlists. Concatenating tenant/table strings invites SQL injection and cross-tenant leaks.
7. Keyset avoids scanning skipped rows like `OFFSET` yet still needs deterministic ordering and consistent snapshots. In-database set-based anti-joins outperform hauling millions of keys into the JVM.
8. Never log or export raw sensitive business keys; emit aggregate counters, safe correlation IDs, ACL-protected vault references, and retention controls.

### Answer Key F — Streaming and Reference Snapshots

1. Not yet: at 09:12, grace/finality for the window ending 09:10 may still be open; wait for manifest/parent finality before calling orphan FAIL. Watermarks alone do not prove finality.
2. Once the manifest seals, re-run expected keyset checks, as-of parent consistency, validity, uniqueness/revisions, accuracy, and timeliness across the window and dependencies.
3. Data becoming usable at 09:30 against an 09:18 deadline records **usable-data lateness = 12 minutes**. Current completeness/accuracy can PASS while historical on-time FAILS; report both separately.
4. No. Replica `S1` PASS never validates candidate `S2`; wait for the replica to catch up to `S2` or evaluate directly where `S2` snapshots reside, checking attestation.
5. Any five: `source_manifest_id/state, source_snapshot_id, reference_snapshot_id, policy/rule_version, tenant/source/window, watermark/grace, evaluated_at, measurement_state, consumer deadline, evidence_ref`.
6. Recheck partitions matching the **business/event dates** inside the change log, not only arrival day; reference updates can impact many historical windows simultaneously.
7. Ingestion lag = event occurrence to receipt; consumer lag = received broker offset to consumer progress; completeness = expected business keys/sources vs observed/accepted per manifest. All three are distinct.
8. `occurred_at::DATE` varies by session timezone and shifts business buckets, while DST days aren't always 24 hours. Pin explicit calendars, half-open UTC instants, and versioned contracts.

### Answer Key G — Evaluating Index Trade-Offs Under Load

1. Manifest coverage = `96/100 = 96%`; mandatory check completion = `1,920/2,000 = 96%`. 80 required checks remain incomplete (`50 CHECK_ERROR`, `30 MISSING_RESULT`).
2. No. Four required scopes lack verified manifests and 80 mandatory checks are incomplete. Critical policy mandates `HOLD` rather than declaring 100% PASS from surviving tasks.
3. 100M measures physical receipts; 98M measures distinct logical business operations. The 2M surplus mixes retries, revisions, and possible conflicts — **never assume** all 2M are benign retries.
4. Baseline `business_date` partitions (daily/weekly/monthly per benchmark), test `(tenant, source, business_date, event_id, revision DESC)` for scoped reconciliation/current state plus partial `WHERE event_type='PAID' AND amount_minor<0` for rare invalid lookups — while preserving full denominator scans and source registries.
5. Identify the 3 impacted business partitions from the change log, pin new source/reference snapshots, find dependent rules/consumers, re-evaluate, retain prior evaluations and historical SLAs, and invalidate stale caches.
6. Query `p95` dropped 60 → 12 s: **48 s cut, an 80% reduction (5× faster elapsed query)**. Ingest dropped 100k → 70k/s: **30% throughput loss**. At steady rates, 100M receipts take **1,000 s vs 1,429 s**, adding ~**429 s (7 min 9 s)** of ideal ingest time before parallelism/queue overhead.
7. Publish current snapshot DQ correctness as `PASS` (if evidenced), keep `on_time_at_original_deadline = FAIL`, and track time-to-usable, correction lag, last-known-good age, and consumer readiness separately.
8. SLIs: manifest coverage, mandatory completion coverage, critical FAILs, query `p95`, full check `p95`, partition pruning ratio, buffers/spills, index write amplification, ingest throughput, late recheck lag, replica snapshot lag, source-to-usable latency. Gates: required source manifests complete, mandatory checks complete, zero critical confirmed defects, approved privacy/access, matching snapshot attestation, safe side-effects.
9. Minimum test cases: missing 1 key, extra 1 key, offsetting missing + extra, same-revision fingerprint conflict, late event `E106`, SCD overlap, checker timeout, missing mandatory outcome, snapshot mismatch, cross-partition duplicate, default-partition item, exact old/new equivalence across skewed cohorts (>0 assertions).
10. Sample summary:

   > Test metrics show the new index design cuts query `p95` latency from 60 to 12 seconds while dropping ingest throughput from 100,000 to 70,000 receipts/s. Over the same period, verified manifests cover 96/100 source scopes and 1,920/2,000 mandatory DQ checks completed, leaving 80 instances in `CHECK_ERROR` or `MISSING_RESULT`. Evidence is therefore insufficient to declare full data readiness `PASS`. Next steps will verify exact pre/post keyset and finding parity, assess write-side ingestion SLAs under peak load, re-evaluate the 3 backfilled partitions, and close all missing source and rule coverage prior to release approval.

Never declare optimization finished solely from improved `SELECT` latency when mandatory quality coverage remains incomplete.

## 27. Connecting Performance to Real Release Gates

### 27.1. A Query Finding Defects Does Not Automatically Turn CI Red

A `SELECT` returning 1 violation row usually exits with code 0 because the SQL itself succeeded. Mandatory hard gates require an **enforced assertion** converting defects into nonzero process failure.

~~~sql
-- Synthetic invalid candidate: intentionally drops E106.
CREATE TEMP TABLE dq_normalized_bad AS
SELECT DISTINCT
  tenant_id,source_system,business_date,logical_event_id
FROM dq_raw_events
WHERE tenant_id='A'
  AND source_system='CHECKOUT'
  AND business_date=DATE '2026-12-09'
  AND logical_event_id <> 'E106';

-- Intentionally raises an exception in the lab.
DO $$
DECLARE
  missing_keys BIGINT;
BEGIN
  SELECT COUNT(*) INTO missing_keys
  FROM dq_expected_keys AS e
  WHERE e.tenant_id='A'
    AND e.source_system='CHECKOUT'
    AND e.business_date=DATE '2026-12-09'
    AND NOT EXISTS (
      SELECT 1 FROM dq_normalized_bad AS a
      WHERE a.tenant_id=e.tenant_id
        AND a.source_system=e.source_system
        AND a.business_date=e.business_date
        AND a.logical_event_id=e.logical_event_id
    );

  IF missing_keys > 0 THEN
    RAISE EXCEPTION
      'DQ keyset FAIL: % expected keys missing',
      missing_keys;
  END IF;
END
$$;
~~~

Expected: **1 missing logical ID (`E106`)** triggering `RAISE EXCEPTION`. In CI, run with flags stopping on SQL errors (`psql -X -v ON_ERROR_STOP=1`) and forbid `continue-on-error` on mandatory gates. This block **intentionally FAILS** to verify blocking behavior rather than passing every statement.

**Limitation:** this assertion checks only missing expected keys; a full hard gate also verifies **extra keys, multiplicity, accepted/quarantine/hold verdicts, validity/accuracy, checker completion, manifest state, reference snapshots, and privacy rules** per contract. Each rule preserves its own state and evidence — one constraint never replaces the suite.

### 27.2. Release Verdicts Never Depend on Speed

~~~text
candidate snapshot S2 built from source S2
expected manifest verified COMPLETE
keyset checker COMPLETE / FAIL (E106 missing)
latency = 120 milliseconds

release verdict = BLOCKED
not "PASS because fast"
~~~

When an optimized query times out:

~~~text
checker = CHECK_ERROR / UNKNOWN
invalid_count = UNKNOWN
mandatory gate = HOLD
next action = investigate query/DB/resource issue
~~~

When a partial query finds a violation and halts early:

~~~text
checker = PARTIAL_WITH_CONFIRMED_FAIL
outcome = FAIL
invalid_total = UNKNOWN
critical release verdict = BLOCKED
~~~

All three drive distinct remediation paths, yet **none ever maps to `COMPLETE`/`PASS`**.

## 28. Checklist for Partitioning, Indexing, and Predicates

### 28.1. Scope and Business Accuracy

- [ ] Independent expected source/tenant/day registry covers silent sources.
- [ ] Source manifest/finality status logged explicitly (`COMPLETE`/`PENDING`/`CHECK_ERROR`).
- [ ] Approved business identity grain, revisions, and eligibility predicates fixed.
- [ ] Physical receipts separated from distinct logical IDs, current decisions, and duplicate effects.
- [ ] Source/input/reference snapshots and rule/policy versions pinned.
- [ ] `business_date` never swapped for `ingested_at` without proven equivalence.
- [ ] Timeliness tracks event, ingest, ready, and deadline timestamps cleanly per calendar.
- [ ] Two-way key reconciliation checks missing/extra keys, multiplicity, and per-key amounts.
- [ ] Quarantined, held, and rejected items never vanish silently from scope.
- [ ] Query changes pass exact result equivalence, not count matching alone.

### 28.2. Partition Design and Pruning

- [ ] Partition keys and intervals suit top DQ workloads, retention, and late arrivals.
- [ ] Half-open interval bounds aligned accurately with timezones and business calendars.
- [ ] Future partitions pre-created ahead of ingestion windows.
- [ ] Default partitions have owners, backlog alerts, and migration workflows.
- [ ] Cross-partition business uniqueness enforced via dedicated ledgers where required.
- [ ] Historical corrections and replays route to and revalidate impacted partitions.
- [ ] Execution plans confirm unrelated child partitions actually prune.
- [ ] Planning overhead measured under realistic partition counts.
- [ ] Per-partition indexes, statistics, and vacuum maintenance verified.
- [ ] Partition archival/drops honor retention, legal holds, and recovery policies.

### 28.3. Indexing and Query Patterns

- [ ] Composite indexes reflect real workload predicates and ordering, not intuition.
- [ ] B-tree, partial, expression, BRIN, and `INCLUDE` chosen per access profile.
- [ ] Partial-index predicates match contractual rules and eligibility exactly.
- [ ] Eligible denominators measured independently; rare-defect indexes assist lookups only.
- [ ] Index expressions never mutate business canonicalization or validity meanings.
- [ ] `Index Only Scan` audited for `Heap Fetches` and visibility-map health.
- [ ] BRIN benchmarked against physical sort correlation and backfill scatter.
- [ ] Sensitive columns added to indexes cleared by security/privacy reviews.
- [ ] Predicate pushdown preserves window functions and outer-join semantics.
- [ ] Plans, cardinality estimates, and stats verified post-ingest and on skew shifts.

### 28.4. Benchmarks, Java, and Operations

- [ ] `EXPLAIN (ANALYZE, BUFFERS)` run strictly on safe/approved workloads.
- [ ] Identical scopes, snapshots, rules, policies, and datasets before vs after.
- [ ] Captured p50/p95, buffers, spills, CPU/I/O, ingest throughput, and concurrency.
- [ ] Evaluated cold/warm caches and skewed large/small tenant cohorts.
- [ ] JDBC values bound via `PreparedStatement`; tenant scopes authorized upstream.
- [ ] Keyset pagination enforces deterministic keys and frozen snapshots without partial PASSes.
- [ ] SQL errors/timeouts emit `CHECK_ERROR` instead of fake zero violations.
- [ ] Read-replica attestation matched against candidate source snapshots.
- [ ] Summaries/rollups invalidated on source, reference, or policy changes.
- [ ] Mandatory rule registry tracks completed, missing, and errored coverage.
- [ ] Hard DQ gates isolated from weighted scores and runtime budgets.
- [ ] Logs and diagnostic benchmarks strip PII, secrets, and raw business keys.
- [ ] End-to-end consumer usable-data SLAs monitored continuously.

## 29. Mini-Project: Optimizing While Keeping Exact DQ Parity

### 29.1. Integrated Assignment

Using the synthetic SQL fixtures from Sections 5 and 10–15 plus Java 17+ from Sections 17–18, build a lab running three **logically equivalent** check implementations in an isolated PostgreSQL schema:

1. Create a range-partitioned raw table spanning two days; seed `E101–E106`, one exact retry, and `E106` late arrival.
2. Seed authoritative expected source manifests/keysets, including Tenant C `PENDING` and Tenant D missing manifest.
3. Compare physical `COUNT(*)` vs `COUNT(DISTINCT business_id)` and two-way exact-keyset anti-joins.
4. Run `EXPLAIN` verifying `business_date` pruning; contrast against `ingested_at` filtering and prove non-equivalence.
5. Build a composite B-tree, negative-`PAID` partial index, and `ingested_at` BRIN; record plan choices on the fixture and explain why tiny data cannot prove speedup.
6. Generate a controlled larger synthetic dataset including tenant skew and scattered backfills; benchmark reads, writes, and concurrency end-to-end.
7. Verify `PAID` amount validity, `E101` physical retry, `E105` accuracy mismatch, `E106` unresolved parent, and `E106` ingestion lag.
8. Write parameterized Java `PreparedStatement` queries scoped strictly by tenant/source/date; confirm JDBC exceptions never yield PASS.
9. Compare full scans vs keyset pagination under consistent snapshots without leaking raw keys in logs.
10. Intentionally drop `E106` from a normalized candidate; verify SQL assertions catch it and fail the test runner.
11. Introduce a source correction for `E103` on the older `business_date` and revalidate affected partitions and summaries.
12. Persist a quality evaluation record capturing expected mandatory rules, `measurement_state`, outcomes, evidence refs, and snapshot IDs.
13. Produce a before/after benchmark table covering `p95`, buffers, spills, index size, ingest throughput, and last-known-good age.
14. Compare exact findings/decisions; approve optimization only when logical equivalence and mandatory rule coverage both pass.
15. Write an engineering report covering index choices, observed pruning, maintenance overhead, residual risks, and release verdict.

### 29.2. Minimum Verification Checkpoints

~~~text
fixture A/CHECKOUT/09 physical receipts = 7
fixture distinct logical IDs           = 6
expected manifest distinct IDs         = 6
raw missing/extra keys                 = 0/0
PAID eligible logical IDs              = 5
PAID negative amount invalid IDs       = 1 (E103)
accuracy mismatch IDs                  = 1 (E105)
unresolved customer parent             = E106
late ingested logical event            = E106
intentional normalized gap             = E106

source C/09 measurement                = PENDING/UNKNOWN
source D/09 measurement                = MISSING_MANIFEST
checker timeout                        = CHECK_ERROR/UNKNOWN
optimized query skips E106             = REJECT_EQUIVALENCE
SQL assertion on missing E106          = FAIL as expected
critical candidate with confirmed gap  = BLOCKED
~~~

### 29.3. Suggested Rubric

| Criterion | Points |
| --- | ---: |
| Scope, manifests, denominators, and typed states | 20 |
| Partition keys/pruning and half-open intervals | 15 |
| Index patterns, cost awareness, and plan reading | 15 |
| SQL across six DQ dimensions and exact equivalence | 20 |
| Java JDBC, snapshot pinning, and authorization | 10 |
| End-to-end benchmarking and maintenance impact | 10 |
| Mutations, fail-closed gates, and reporting | 10 |
| **Total** | **100** |

Points serve purely as an educational rubric; **critical data-integrity failures can never be offset by high performance scores**. A 95/100 solution that drops one expected bank/payment transaction still blocks critical release.

## 30. Summary

- **Partitioning narrows physical scan scope** when predicates match partition keys — without creating data completeness automatically.
- **Indexes speed row retrieval**, yet must align with top workloads, accept WAL/storage/insert/vacuum costs, and aren't always chosen by the planner.
- **Predicates must honor business semantics.** Ingestion date is not business occurrence date; half-open ranges and calendars protect correctness, not just speed.
- **Independent expected registries and manifests underpin completeness.** Silent sources must never vanish from dashboards solely for lacking raw rows.
- **Physical receipts differ from logical business keys.** Separate exact retries, revisions, conflicts, global uniqueness, and external side effects.
- **Never substitute tiny samples for mandatory gates while claiming `PASS`.** An early defect fails hard gates, yet total violations remain `UNKNOWN` under partial scans.
- **Inspect real execution plans:** pruned partitions, row estimates, index/seq scans, heap fetches, disk spills, and concurrency — never guess speed from index names.
- **Accept optimizations only when logical outcomes stay invariant:** identical source/reference snapshots, eligibility, missing/extra keys, findings, decisions, denominators, and coverage.
- **Batch and streaming require versioned revalidation:** late arrivals, corrections, and policy/reference changes touch past partitions; backfills never wipe historical SLA breaches.
- **JDBC must bind values and enforce access control; SQL errors emit `CHECK_ERROR`.** Pagination needs consistent snapshots and never equates one page to full verification.
- **Performance is end-to-end:** faster checks that throttle ingest, lag replicas, or delay consumer readiness degrade operations overall.
- In `DATA_QUALITY`, applying **partitions, indexes, and predicates** properly cuts I/O and CPU **while protecting completeness, validity, accuracy, consistency, uniqueness, and timeliness** — yielding proven optimization rather than error-hiding shortcuts.
