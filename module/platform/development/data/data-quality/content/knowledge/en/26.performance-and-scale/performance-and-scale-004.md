# Combining Multiple Metrics in a Single Pass

> **Chapter:** Performance and Scale  
> **Module:** DATA_QUALITY  
> **Goal:** Compute multiple data profiling and data quality metrics in a single logical processing pass using SQL/PostgreSQL and Java 17; understand how to use `FILTER`, `CASE`, conditional aggregation, and `GROUPING SETS`; preserve exact grain, denominators, scope, and P/F/U/N/A/MISSING states; distinguish a single logical aggregation pass from actual physical disk reads; measure CPU/I/O/memory costs, validate correctness after deduplication/replays, and apply these patterns to batch and streaming workloads at scale.

## 1. Why Combine Multiple Metrics in One Pass?

In a DATA_QUALITY pipeline, a single collection of orders typically must answer many questions simultaneously:

- How many events arrived compared to **expected logical events**?
- How often is `customer_id` SQL NULL, empty string, or whitespace-only?
- Does `status` belong to the valid code domain?
- For `PAID` transactions, is `amount_vnd` positive as required?
- How many events arrived later than the business threshold?
- How many **logical records have at least one defect**, as opposed to total rule failure instances across all rules?
- What is total monetary volume across arrived events, and specifically within the `PAID` cohort?
- How many transport deliveries were duplicated? Did any expected source records **never arrive**?
- Which checks return P/F, lack sufficient data (U), are not applicable (N/A), or **failed to produce an execution outcome**?

A naive approach submits many separate queries:

```sql
SELECT COUNT(*) FROM dq_perf.orders_canonical;
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE customer_id IS NULL;
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE BTRIM(customer_id) = '';
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE status NOT IN ('PAID','PENDING','CANCELLED','REFUNDED');
-- ... plus many more COUNT/SUM/AVG queries
```

If each query scans a large dataset, cumulative I/O, CPU, job startup, and snapshot inconsistency grow rapidly. An alternative is to **read each logical record once inside the same aggregation stage** and update multiple counters and sums over that exact row:

```sql
SELECT
    COUNT(*) AS logical_rows,
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS null_customers,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)=''
    ) AS blank_nonnull_customers,
    COUNT(*) FILTER (
        WHERE status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        ) OR status IS NULL
    ) AS invalid_statuses,
    SUM(amount_vnd) AS observed_amount_vnd
FROM dq_perf.orders_canonical;
```

This performs **one logical aggregation pass over the same row set**. Yet never claim "only one disk scan happened" without inspecting the execution plan: `DISTINCT`, `JOIN`, `GROUPING SETS`, CTEs, sorts, parallel workers, and disk spills can still make PostgreSQL read underlying data or intermediates multiple times. The objective is to **cut redundant queries and scans while locking a single consistent scope**, then prove gains via `EXPLAIN (ANALYZE, BUFFERS)` and reconciliation checks.

### 1.1. A Running End-to-End Example

Source `POS_A` for tenant `T1` has batch `B-2026-12-10` split into two partitions `p0` and `p1`. The source manifest is **sealed and verified**, expecting exactly **12 logical events**:

| Partition | Expected keys |
| --- | --- |
| `p0` | O01–O06 |
| `p1` | O07–O12 |

Raw transport logged **12 deliveries** yet only **11 logical events** arrived: `O04` was redelivered once; `O12` never arrived. After duplicate/source-revision resolution, canonical current state holds 11 logical records:

| Event | Partition | Customer | Amount VND | Status | Delay |
| --- | --- | --- | ---: | --- | ---: |
| O01 | p0 | C01 | 100 | PAID | 3 min |
| O02 | p0 | C02 | 200 | PAID | 3 min |
| O03 | p0 | `""` | 150 | PAID | 3 min |
| O04 | p0 | C04 | 80 | PAID | 3 min; 2 deliveries |
| O05 | p0 | C05 | -20 | PAID | 3 min |
| O06 | p0 | C06 | -30 | REFUNDED | 3 min |
| O07 | p1 | C07 | 70 | CANCELLED | 3 min |
| O08 | p1 | C08 | 90 | PENDING | 3 min |
| O09 | p1 | C09 | 50 | PAID | **21 min** |
| O10 | p1 | SQL NULL | 60 | PENDING | **35 min** |
| O11 | p1 | C11 | 120 | UNKNOWN_CODE | 3 min |
| O12 | p1 | **Never arrived** | — | — | No arrival |

**Exercise rules:**

1. Every SALE must have a usable `customer_id`: non-NULL and non-empty after stripping ordinary spaces.
2. `status` must be in `PAID, PENDING, CANCELLED, REFUNDED`.
3. `PAID_AMOUNT_POSITIVE` applies only when `status` is valid and equals `PAID`; for valid non-`PAID` statuses it returns `N/A`; for unrecognized statuses applicability returns `U`, **never defaulting to `N/A`**.
4. Timeliness evaluates `first_ingested_at - event_at <= 15 minutes` per canonical logical event; an unarrived event reports missing source separately.
5. Source arrival coverage divides **arrived logical keys by 12 expected keys**, never raw deliveries.
6. Total amount across arrived events illustrates `SUM`, and must **not** be treated as accuracy-verified revenue without an independent ledger/truth source.

### 1.2. Target Results to Reproduce

| Metric | p0 | p1 | Full batch |
| --- | ---: | ---: | ---: |
| Expected logical events | 6 | 6 | 12 |
| Raw deliveries | 7 | 5 | 12 |
| Canonical logical events | 6 | 5 | 11 |
| Missing expected events | 0 | 1 | 1 |
| Extra duplicate deliveries | 1 | 0 | 1 |
| Customer missing (NULL or blank) | 1 | 1 | 2 |
| Invalid status | 0 | 1 | 1 |
| PAID amount FAIL | 1 | 0 | 1 |
| Timeliness FAIL among arrived | 0 | 2 | 2 |
| Logical events with ≥1 rule FAIL | 2 | 3 | 5 |
| Total FAIL instances across 4 rules | 2 | 4 | 6 |
| Amount of canonical records (VND) | 480 | 390 | 870 |
| Amount of PAID group (VND) | 510 | 50 | 560 |

Verify the last two rows:

\[
100+200+150+80-20-30+70+90+50+60+120=870.
\]

\[
100+200+150+80-20+50=560\quad\text{(PAID group only)}.
\]

The gap between **5 defective records** and **6 rule failures** arises because `O10` fails both missing customer and late arrival. **Never sum per-rule FAIL counts** and call that unique defective records.

### 1.3. Performance Goals Never Trade Away Correctness

Speeding up while losing `O12` (because no row exists), double-counting `O04` (because of a retry), turning `U` into `PASS`, or using 12 raw deliveries as denominator instead of 12 expected logical events is **a data quality failure**. Always establish first:

```text
business grain
source / tenant / batch / partition scope
expected manifest and seal status
source revision / canonicalization policy
rule versions / applicability / business as-of
snapshot / watermark / report cutoff
metric numerator, denominator and unit
evidence state and consumer exposure
```

Only then optimize scan counts, latency, and memory.

## 2. Combining Metrics Starts with Measurement Design Before Writing SQL

### 2.1. Distinguishing Three Common Denominators

| Denominator | When to use | Sample value |
| --- | --- | ---: |
| Expected logical events | Source completeness/timeliness against manifest. | 12 |
| Arrived canonical logical events | Required fields, validity, profiling over received records. | 11 |
| Applicable rule instances | E.g., `PAID_AMOUNT_POSITIVE` on valid `PAID` rows only. | 6 |

Examples:

\[
\mathrm{source\_arrival\_coverage}=\frac{11}{12}\approx91.67\%.
\]

\[
\mathrm{customer\_required\_pass\_rate}
=\frac{9}{11}\approx81.82\%.
\]

\[
\mathrm{paid\_amount\_pass\_rate}
=\frac{5}{6}\approx83.33\%.
\]

Never use 11 as the denominator for source arrival coverage, or 12 as the denominator for `PAID` amount validity. When the applicable denominator equals 0, report `NOT_ESTIMABLE`/NULL alongside counts — never default to 100% or 0%.

### 2.2. Separating "Cannot Be Evaluated" from "Not Applicable"

In the fixture, for `PAID_AMOUNT_POSITIVE`:

- PASS: O01, O02, O03, O04, O09 → **5**.
- FAIL: O05 → **1**.
- Verified N/A: O06 (REFUNDED), O07 (CANCELLED), O08 and O10 (PENDING) → **4**.
- U (`status=UNKNOWN_CODE`, so contract applicability is unknown): O11 → **1**.

Total `5 + 1 + 4 + 1 = 11` canonical records. Pass rate is `5/6` across the **6 applicable** records, not `5/11`. `O11`'s status validity FAIL is still counted separately; never turn an invalid status into an automatic amount-rule exemption.

### 2.3. Never Confuse a Measurement Outage with a Data FAIL

A rule worker timing out on partition `p1` might emit zero result rows. If an aggregate reads only actual emitted result rows, `COUNT(FAIL)=0` despite **expected rule instances never executing**. Operations requires:

1. Pre-generated inventory of expected rule instances from rule catalogs and scopes.
2. Verified actual decision counts tagged with `rule_id/version, source revision, input snapshot, evaluated_at`.
3. `LEFT JOIN expected → actual` to count `MISSING_RESULT`, stale results, or timeouts.
4. Separation of execution/collection health from P/F/U/N/A outcomes.
5. Publish gates or SLOs checking evidence coverage, not solely P/F ratios over received results.

Scanning stored data content can never "see" a partition that **is absent from input**. Complete aggregation must join against an independent expected manifest/window inventory, even if pulled from another tier.

### 2.4. Preconditions Making Metrics Comparable

If metric A queries snapshot S12 at 10:00 while metric B queries S13 post-correction at 10:01, a unified dashboard can contradict itself. Running one aggregate SQL statement inside PostgreSQL helps via statement-level MVCC, yet MVCC alone cannot synchronize external source manifests, registries, or downstream warehouses. **Pin external inputs** explicitly or join by versioned as-of manifests.

### 2.5. Quality Dimensions That Simple Aggregates Cannot Prove Alone

- **Accuracy** is never proven by format or positive-amount checks; it requires independent truth sources and reconciliation.
- **Referential consistency** needs an as-of ready reference snapshot, not merely `NOT NULL`.
- **Uniqueness** of business events differs from duplicate transport retries; enforce stable keys and revisions.
- **Timeliness** demands event times, first arrivals, deadlines, and missing expected records, not job runtime alone.
- **Drift/anomalies** appear in distributions yet are not automatically defects.
- **P/F/U/N/A/M** relies on applicability context; a single `valid` boolean hides those states.

## 3. Thinking in "One Scan Pass, Many Accumulators"

### 3.1. From K Queries to K Accumulated States

Given `N` canonical records and `K` metrics:

```text
Naive repeated scan:
  for metric in metrics:
      scan N rows
      compute metric

Combined row processing:
  for row in canonical input:
      compute shared normalized fields once
      compute rule outcomes
      update K aggregate states
```

The second approach eliminates repeated reads of `N` rows, though per-metric evaluation CPU remains roughly `O(N × K)` for independent rules — never claim pure `O(N)` independent of `K`. With many grouping levels, large states, joins, distinct sets, or heavy regexes, bottlenecks shift from I/O to CPU or memory.

### 3.2. Fundamental Aggregate Primitives

| Operation | Meaning | State maintained |
| --- | --- | --- |
| `COUNT(*)` | Row count in scope. | Counter. |
| `COUNT(*) FILTER (WHERE predicate)` | Conditional count. | Counter per predicate. |
| `SUM(value) FILTER (...)` | Subset sum. | Accumulator, currency/overflow policy. |
| `MIN/MAX` | Extremes. | Running min/max. |
| `AVG(value)` | Arithmetic mean. | Sum + count (never average of averages). |
| `BOOL_OR/BOOL_AND` | Any/all satisfy condition. | Boolean state; mind NULL semantics. |
| `COUNT(DISTINCT key)` | Exact cardinality. | Hash/sort set or equivalent; memory-heavy. |
| `GROUPING SETS` | Emits multiple grains in one output. | Aggregate states across groups. |
| `approximate distinct` | Estimated cardinality. | Sketch; never replaces exact gates. |

### 3.3. Sharing Identical Normalization Expressions

```sql
WITH normalized AS (
    SELECT
        tenant_id, source_system, batch_id, partition_key,
        event_id, amount_vnd, status, event_at, ingested_at,
        NULLIF(BTRIM(customer_id), '') AS normalized_customer
    FROM dq_perf.orders_canonical
)
SELECT
    COUNT(*) AS logical_rows,
    COUNT(*) FILTER (
        WHERE normalized_customer IS NULL
    ) AS missing_customer_rows,
    COUNT(*) FILTER (
        WHERE status = 'PAID'
    ) AS paid_rows,
    SUM(amount_vnd) FILTER (
        WHERE status = 'PAID'
    ) AS paid_amount_vnd
FROM normalized;
```

`NULLIF(BTRIM(...),'')` enforces one consistent blank policy across checks. Still, **normalized_customer NULL** merges original SQL NULLs with non-null blank strings; if profiling requires distinguishing them, track `customer_id IS NULL` and `BTRIM(customer_id)=''` separately. `BTRIM` trims ordinary ASCII space by default; handling Unicode/zero-width spaces requires a versioned normalization policy and SQL/Java conformance tests.

### 3.4. SQL Three-Valued Logic Traps in Predicates

In SQL:

```sql
customer_id = ''      -- UNKNOWN when customer_id IS NULL
status NOT IN (...)   -- UNKNOWN when status IS NULL
SUM(CASE WHEN cond THEN 1 END) -- may return NULL
```

For null-catching conditions, test `IS NULL` explicitly:

```sql
COUNT(*) FILTER (
    WHERE customer_id IS NULL
       OR BTRIM(customer_id)=''
) AS missing_customer_count
```

`COUNT(*) FILTER` returns 0 on zero matches, whereas `SUM(...)` returns NULL when all inputs are NULL or empty. Apply `COALESCE` only after verifying empty-group semantics — **never** turn "zero expected data" into "quality failures = 0" without reporting denominators.

### 3.5. One Logical Aggregation Pass Need Not Mean One Raw Layer

Typically **two logical tiers** are needed:

1. Resolve canonical logical events (deduplication, source version/conflict guard).
2. Aggregate multiple rules and metrics concurrently over canonical rows.

Tier (1) may sort, hash, or scan, while Tier (2) aggregates. This remains a **single unified metric evaluation pass**, not a promise of one raw `Seq Scan`. Reading expected manifests, required rule catalogs, and reference readiness separately remains essential for valid populations.

## 4. PostgreSQL: Schema Separating Raw, Expected, and Canonical

This section uses **PostgreSQL** and a dedicated practice schema `dq_perf`. All records are synthetic; never execute these `INSERT`s against live data. All queries assume a consistent snapshot, a verified source manifest, and the Section 1 `dq-rules-v1` policy.

### 4.1. Expected Logical Keys Table Independent of Raw

```sql
CREATE SCHEMA IF NOT EXISTS dq_perf;

CREATE TABLE dq_perf.expected_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    event_id text NOT NULL,
    source_manifest_id text NOT NULL,
    manifest_verified boolean NOT NULL,
    due_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, batch_id, event_id
    )
);
```

Keying at the right grain lets us:

- Count expected events even when an entire partition fails to arrive.
- Isolate identical `event_id` strings belonging to distinct tenants or sources.
- Trace source manifests, keyspaces, due times, and trust states.
- Spot **unexpected keys** in raw data via reverse anti-joins.

In production, a manifest may declare only expected counts or sequence ranges instead of enumerating keys. Use a dedicated count-level completeness model in that case — **never fabricate synthetic IDs to perform row-level joins**.

### 4.2. Raw Deliveries Are Not Canonical Business Events

```sql
CREATE TABLE dq_perf.raw_deliveries (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    partition_key text NOT NULL,
    delivery_id text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    event_type text NOT NULL,
    customer_id text,
    status text,
    amount_vnd numeric(20,0),
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, batch_id, delivery_id
    )
);

CREATE INDEX raw_logical_key_idx
ON dq_perf.raw_deliveries (
    tenant_id, source_system, batch_id,
    event_id, source_revision DESC, ingested_at
);
```

Retaining `delivery_id` makes at-least-once retries observable. When `D04` and `D12` both represent logical event `O04` with identical payload and source revision, raw audit preserves both while canonical state selects one authoritative event. **Never delete historical raw deliveries** merely to avoid double-counting.

### 4.3. Canonical View for Practice

```sql
CREATE VIEW dq_perf.orders_canonical AS
SELECT DISTINCT ON (
    tenant_id, source_system, batch_id, event_id
)
    tenant_id, source_system, batch_id,
    partition_key, delivery_id, event_id,
    source_revision, event_type, customer_id,
    status, amount_vnd, event_at, ingested_at,
    payload_hash
FROM dq_perf.raw_deliveries
ORDER BY
    tenant_id, source_system, batch_id, event_id,
    source_revision DESC,
    ingested_at ASC,
    delivery_id ASC;
```

This view is a **clean training model**; it does not safely handle arbitrary concurrent CDC corrections by itself. If identical `(event_id, source_revision)` carries conflicting payload hashes, **detect and quarantine the conflict** before trusting the view. When revisions advance, select authoritative versions by source sequence/cutoff and apply state replacement/compensation rather than letting `DISTINCT ON` naively add revisions as new events.

### 4.4. Same-Revision Conflict Preflight Before Aggregation

```sql
SELECT
    tenant_id, source_system, batch_id,
    event_id, source_revision,
    COUNT(*) AS transport_deliveries,
    COUNT(DISTINCT payload_hash) AS payload_variants
FROM dq_perf.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY
    tenant_id, source_system, batch_id,
    event_id, source_revision
HAVING COUNT(DISTINCT payload_hash) > 1;
```

Fixture expects **0 rows**. This verifies hash variants over stored hashes; production must hash verified canonical payload bytes under schema/canonicalization policy and revision contracts. When conflicts appear, never pick "earliest arrival" as truth without investigation.

### 4.5. Domain Constraints Carry Richer Meaning Than Data Types

`amount_vnd numeric(20,0)` allows negatives: a `REFUNDED` event may validly carry a negative amount, yet `PAID` here must be positive. `customer_id text` permits empty strings, and `status text` parses arbitrary unknown codes cleanly. DQ rules enforce **conditional business contracts**, beyond simple type syntax checks.

## 5. Seeding a Deterministically Reproducible Sample

### 5.1. Manifest Expecting 12 Keys Across Two Partitions

```sql
INSERT INTO dq_perf.expected_events (
    tenant_id,source_system,batch_id,partition_key,
    event_id,source_manifest_id,manifest_verified,due_at
)
SELECT
    'T1','POS_A','B-2026-12-10',
    CASE WHEN n <= 6 THEN 'p0' ELSE 'p1' END,
    'O' || LPAD(n::text,2,'0'),
    'MANIFEST-2026-12-10-S1',true,
    '2026-12-10 09:00:00+07'::timestamptz
FROM generate_series(1,12) AS g(n);
```

The manifest is verified in the fixture with due time 09:00; all sample arrivals have `ingested_at` before 09:00. **`O12`** has zero raw deliveries. With a sealed manifest past 09:00, `O12` is a **confirmed missing source event**; if the manifest were still provisional, we could not conclude that yet.

### 5.2. Seeding 11 Distinct Raw Logical Events

```sql
WITH orders(
    event_number, customer_id, amount_vnd,
    status, lag_minutes
) AS (
    VALUES
      ( 1,'C01'::text, 100::numeric,'PAID'::text,3),
      ( 2,'C02'::text, 200::numeric,'PAID'::text,3),
      ( 3,''::text,    150::numeric,'PAID'::text,3),
      ( 4,'C04'::text,  80::numeric,'PAID'::text,3),
      ( 5,'C05'::text, -20::numeric,'PAID'::text,3),
      ( 6,'C06'::text, -30::numeric,'REFUNDED'::text,3),
      ( 7,'C07'::text,  70::numeric,'CANCELLED'::text,3),
      ( 8,'C08'::text,  90::numeric,'PENDING'::text,3),
      ( 9,'C09'::text,  50::numeric,'PAID'::text,21),
      (10,NULL::text,   60::numeric,'PENDING'::text,35),
      (11,'C11'::text, 120::numeric,'UNKNOWN_CODE'::text,3)
)
INSERT INTO dq_perf.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    delivery_id,event_id,source_revision,event_type,
    customer_id,status,amount_vnd,event_at,
    ingested_at,payload_hash
)
SELECT
    'T1','POS_A','B-2026-12-10',
    CASE WHEN event_number <= 6 THEN 'p0' ELSE 'p1' END,
    'D' || LPAD(event_number::text,2,'0'),
    'O' || LPAD(event_number::text,2,'0'),
    1,'SALE',
    customer_id,status,amount_vnd,
    '2026-12-10 08:00:00+07'::timestamptz
       + event_number * INTERVAL '1 minute',
    '2026-12-10 08:00:00+07'::timestamptz
       + event_number * INTERVAL '1 minute'
       + lag_minutes * INTERVAL '1 minute',
    'fixture-hash-O' || LPAD(event_number::text,2,'0')
FROM orders;
```

`fixture-hash-Oxx` is a **synthetic stub**, not a cryptographic hash. The training dataset lets `O04` retries match cleanly; real pipelines verify canonical payload digests and provenance.

### 5.3. Inserting Duplicate Delivery `D12` for `O04`

```sql
INSERT INTO dq_perf.raw_deliveries (
    tenant_id,source_system,batch_id,partition_key,
    delivery_id,event_id,source_revision,event_type,
    customer_id,status,amount_vnd,event_at,
    ingested_at,payload_hash
)
SELECT
    tenant_id,source_system,batch_id,partition_key,
    'D12',event_id,source_revision,event_type,
    customer_id,status,amount_vnd,event_at,
    '2026-12-10 08:45:00+07'::timestamptz,
    payload_hash
FROM dq_perf.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
  AND delivery_id='D04';
```

This is a **transport replay** of `O04`, not a new `SALE`. `orders_canonical` selects `D04` due to its earlier `ingested_at`, keeping `O04`'s lag at **3 minutes** rather than falsely inflating to 41 minutes because `D12` arrived later. Measuring last-delivery freshness is a **different** SLI requiring a distinct metric name and denominator.

### 5.4. Input Count Check Ahead of Metrics

```sql
SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(DISTINCT (
        tenant_id,source_system,batch_id,event_id
    )) AS raw_distinct_logical_events
FROM dq_perf.raw_deliveries
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10';
```

Expected: **12 raw deliveries, 11 distinct logical events**. Bear in mind `COUNT(DISTINCT (...))` on raw tables incurs hash/sort memory and scans; production needs explicit canonicalization and provenance. Never infer business-event uniqueness solely from distinct transport IDs.

### 5.5. Two-Way Canonical Event Set Verification

```sql
-- Expected but not arrived.
SELECT
    e.partition_key,e.event_id
FROM dq_perf.expected_events AS e
LEFT JOIN dq_perf.orders_canonical AS c
  ON c.tenant_id=e.tenant_id
 AND c.source_system=e.source_system
 AND c.batch_id=e.batch_id
 AND c.event_id=e.event_id
WHERE e.tenant_id='T1'
  AND e.source_system='POS_A'
  AND e.batch_id='B-2026-12-10'
  AND e.manifest_verified
  AND c.event_id IS NULL
ORDER BY e.event_id;
```

Returns **`O12/p1`**. Reverse direction:

```sql
-- Arrived but not listed in the manifest.
SELECT
    c.partition_key,c.event_id
FROM dq_perf.orders_canonical AS c
WHERE c.tenant_id='T1'
  AND c.source_system='POS_A'
  AND c.batch_id='B-2026-12-10'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_perf.expected_events AS e
      WHERE e.tenant_id=c.tenant_id
        AND e.source_system=c.source_system
        AND e.batch_id=c.batch_id
        AND e.event_id=c.event_id
  );
```

Fixture returns **0 rows**. In production, unexpected events indicate stale manifests, late arrivals, cross-batch leaks, or unauthorized injections — **never discard them silently**. If a canonical row carries a different partition than the manifest under the same key, check partition/window consistency separately.

### 5.6. Running the Fixture Safely Without Corrupting Data

The `INSERT`s in Section 5 target a **single load on a clean schema**. Re-running them triggers primary key errors — which is desirable rather than silently hiding differences via `ON CONFLICT DO NOTHING`. Always benchmark against identical pinned snapshots and report cutoffs rather than comparing plans across mutated inputs.

## 6. PostgreSQL: Evaluating Rule Flags Once Then Aggregating Together

### 6.1. Evaluation Layer: Normalizing Shared Conditions

Instead of repeating `BTRIM(customer_id)` and code lists across multiple queries, compute rule flags once per canonical record in a CTE:

```sql
WITH evaluated AS (
    SELECT
        c.tenant_id,c.source_system,c.batch_id,
        c.partition_key,c.event_id,
        c.customer_id,c.status,c.amount_vnd,
        c.event_at,c.ingested_at,
        (c.customer_id IS NULL) AS customer_sql_null,
        (
            c.customer_id IS NOT NULL
            AND BTRIM(c.customer_id)=''
        ) AS customer_blank_nonnull,
        (
            c.customer_id IS NULL
            OR BTRIM(c.customer_id)=''
        ) AS customer_required_fail,
        (
            c.status IS NULL
            OR c.status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            )
        ) AS status_validity_fail,
        CASE
          WHEN c.status IS NULL
            OR c.status NOT IN (
                'PAID','PENDING','CANCELLED','REFUNDED'
            )
            THEN 'U'
          WHEN c.status<>'PAID' THEN 'N'
          WHEN c.amount_vnd>0 THEN 'P'
          ELSE 'F'
        END AS paid_amount_outcome,
        (
            c.ingested_at > c.event_at
                           + INTERVAL '15 minutes'
        ) AS timeliness_fail,
        EXTRACT(
            EPOCH FROM (c.ingested_at-c.event_at)
        ) / 60.0 AS arrival_lag_minutes
    FROM dq_perf.orders_canonical AS c
    WHERE c.tenant_id='T1'
      AND c.source_system='POS_A'
      AND c.batch_id='B-2026-12-10'
)
SELECT *
FROM evaluated
ORDER BY partition_key,event_id;
```

This layer is **unaggregated**: it aids record-level inspection and error attribution over deduplicated canonical rows (**one per logical event**, never raw deliveries).

### 6.2. Watch Out for NULL Amounts and Broken Timeliness Timestamps

`amount_vnd > 0` returns UNKNOWN when `amount_vnd` is NULL. The `CASE` falls into `ELSE` (`F`) for `PAID` rows with NULL amounts, matching the **required positive amount** rule here. Production reason reporting should distinguish `MISSING_AMOUNT` from `NON_POSITIVE_AMOUNT`. Although `event_at` and `ingested_at` are `NOT NULL` in DDL, negative durations can arise from clock skew or late edits; **never** treat `-10 <= 15` as timeliness PASS. Add timestamp integrity validation flagging `U`/`INVALID_MEASUREMENT` before releasing metrics.

### 6.3. Version Shared Flag Contracts Explicitly

To prevent silent semantic drift under identical metric names, version the contract:

```yaml
metric_definition_version: "dq-perf-metrics-v1"
rule_set_version: "dq-rules-v1"
grain: "tenant,source,batch,event_id"
customer_blank_policy: "SQL NULL or BTRIM(value) = empty"
status_domain: ["PAID","PENDING","CANCELLED","REFUNDED"]
positive_amount_applicability: "valid PAID only"
timeliness_threshold_minutes: 15
timeliness_basis: "first_ingested_at minus event_at"
manifest_policy: "sealed verified expected logical keys"
denominators:
  source_arrival: "expected logical keys"
  row_rules: "canonical arrived logical events"
  paid_amount_rate: "P+F applicable rule instances"
```

If `amount=0` becomes legal for `PAID` or new statuses are added, bump definition/rule versions and assess trend continuity. Never "optimize" predicates silently without updating the published contract.

## 7. PostgreSQL: Computing Over a Dozen Metrics in One Aggregate Layer

### 7.1. Logical-Event Rule Evaluation View

Create a view to eliminate expression duplication across training queries:

```sql
CREATE VIEW dq_perf.order_rule_evaluations AS
SELECT
    c.tenant_id, c.source_system, c.batch_id,
    c.partition_key, c.event_id,
    c.customer_id, c.status, c.amount_vnd,
    c.event_at, c.ingested_at,
    (c.customer_id IS NULL)
        AS customer_sql_null,
    (
        c.customer_id IS NOT NULL
        AND BTRIM(c.customer_id)=''
    ) AS customer_blank_nonnull,
    (
        c.customer_id IS NULL
        OR BTRIM(c.customer_id)=''
    ) AS customer_required_fail,
    (
        c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        )
    ) AS status_validity_fail,
    CASE
      WHEN c.status IS NULL
        OR c.status NOT IN (
            'PAID','PENDING','CANCELLED','REFUNDED'
        ) THEN 'U'
      WHEN c.status <> 'PAID'
        THEN 'N'
      WHEN c.amount_vnd > 0
        THEN 'P'
      ELSE 'F'
    END AS paid_amount_outcome,
    (
        c.ingested_at >
            c.event_at + INTERVAL '15 minutes'
    ) AS timeliness_fail,
    EXTRACT(
        EPOCH FROM (c.ingested_at-c.event_at)
    ) / 60.0 AS arrival_lag_minutes
FROM dq_perf.orders_canonical AS c;
```

Views do not store precomputed data; PostgreSQL inlines them per query. **Never confuse a view with shared cached computation across separate statements.** Sharing evaluated snapshots across jobs demands versioned materialization or a metric ledger with explicit refresh and watermark policies.

### 7.2. Computing All Row Metrics per Partition in One `SELECT`

```sql
SELECT
    partition_key,
    COUNT(*) AS canonical_rows,
    COUNT(*) FILTER (
        WHERE customer_sql_null
    ) AS customer_sql_null_rows,
    COUNT(*) FILTER (
        WHERE customer_blank_nonnull
    ) AS customer_blank_nonnull_rows,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS customer_required_fail_rows,
    COUNT(*) FILTER (
        WHERE NOT customer_required_fail
    ) AS customer_required_pass_rows,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS status_invalid_rows,
    COUNT(*) FILTER (
        WHERE NOT status_validity_fail
    ) AS status_valid_rows,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='P'
    ) AS paid_amount_pass,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS paid_amount_fail,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='N'
    ) AS paid_amount_na,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='U'
    ) AS paid_amount_unknown,
    COUNT(*) FILTER (
        WHERE timeliness_fail
    ) AS late_arrived,
    COUNT(*) FILTER (
        WHERE NOT timeliness_fail
    ) AS on_time_arrived,
    COUNT(*) FILTER (
        WHERE customer_required_fail
           OR status_validity_fail
           OR paid_amount_outcome='F'
           OR timeliness_fail
    ) AS rows_with_at_least_one_fail,
    SUM(
        customer_required_fail::integer
      + status_validity_fail::integer
      + (paid_amount_outcome='F')::integer
      + timeliness_fail::integer
    ) AS rule_fail_instances,
    SUM(amount_vnd) AS observed_amount_vnd,
    SUM(amount_vnd) FILTER (
        WHERE status='PAID'
    ) AS paid_amount_vnd,
    ROUND(AVG(arrival_lag_minutes),2)
        AS avg_lag_minutes,
    MAX(arrival_lag_minutes) AS max_lag_minutes
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY partition_key
ORDER BY partition_key;
```

This emits one row for `p0` and one for `p1`; every counter and sum draws from the **exact same normalized canonical input**, avoiding repeated table reads per metric. `rule_fail_instances` sums only FAILs across the four contracted rules — excluding `U`/`N`/`A` and never counting duplicate deliveries as rule failures.

### 7.3. Expected Outputs Verified Arithmetically

| Metric | p0 | p1 |
| --- | ---: | ---: |
| Canonical rows | 6 | 5 |
| Customer SQL NULL | 0 | 1 |
| Customer blank non-NULL | 1 | 0 |
| Customer required FAIL | 1 | 1 |
| Customer required PASS | 5 | 4 |
| Status invalid / valid | 0 / 6 | 1 / 4 |
| PAID amount P / F / N / U | 4 / 1 / 1 / 0 | 1 / 0 / 3 / 1 |
| Late / on-time arrived | 0 / 6 | 2 / 3 |
| Rows with ≥1 FAIL | 2 | 3 |
| Total rule FAIL instances | 2 | 4 |
| Observed amount VND | 480 | 390 |
| PAID amount VND | 510 | 50 |
| Average first-arrival lag (min) | 3.00 | 13.00 |
| Maximum first-arrival lag (min) | 3 | 35 |

Why `p1 rule_fail_instances=4`: `O09` arrived late, `O10` failed both missing customer and late arrival, and `O11` failed status validity → `1 + 2 + 1 = 4` FAIL instances across three logical records.

Verify mean lag: `p1 = (3+3+21+35+3)/5 = 65/5 = 13`; full batch = `(6×3 + 65)/11 = 83/11 ≈ 7.5455 minutes`. Never take the unweighted average of 3 min (`p0`) and 13 min (`p1`): `(3+13)/2 = 8` is wrong because group sizes differ.

### 7.4. Computing Rates with Exact Denominators in the Same Aggregate

```sql
WITH metrics AS (
    SELECT
        COUNT(*) AS arrived,
        COUNT(*) FILTER (
            WHERE NOT customer_required_fail
        ) AS customer_pass,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='P'
        ) AS paid_pass,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='F'
        ) AS paid_fail,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='U'
        ) AS paid_unknown,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='N'
        ) AS paid_na,
        COUNT(*) FILTER (
            WHERE NOT timeliness_fail
        ) AS on_time
    FROM dq_perf.order_rule_evaluations
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
)
SELECT
    arrived, customer_pass,
    ROUND(
        customer_pass::numeric
        / NULLIF(arrived,0),4
    ) AS customer_pass_share,
    paid_pass, paid_fail, paid_na, paid_unknown,
    ROUND(
        paid_pass::numeric
        / NULLIF(paid_pass+paid_fail,0),4
    ) AS paid_amount_pass_share_on_applicable,
    on_time,
    ROUND(
        on_time::numeric
        / NULLIF(arrived,0),4
    ) AS on_time_share_among_arrived
FROM metrics;
```

Results: `customer=9/11 ≈ 0.8182`; `PAID amount=5/6 ≈ 0.8333`; `on_time_arrived=9/11 ≈ 0.8182`. Note **`O12` is not yet accounted for** in arrived-only punctuality here; end-to-end punctuality over expected scope requires `9/12 = 0.75` backed by a verified external manifest.

### 7.5. Why Use `FILTER` Instead of Outer `WHERE` Queries?

`COUNT(*) FILTER (WHERE p)` scopes individual counters within a shared group, whereas an outer `WHERE p` **drops rows before any other metric runs**. For example:

```sql
-- Wrong for an all-record quality dashboard:
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS null_customers
FROM dq_perf.orders_canonical
WHERE status='PAID';
```

This reports accurately **within `PAID` rows only**, yet must never be labeled `total_rows_for_all_statuses`. Place shared scope constraints (source/tenant/batch/snapshot) in `WHERE` and per-metric predicates inside `FILTER` or `CASE`.

### 7.6. `COUNT(*) FILTER` and `SUM(CASE...)` Are Not Always Identical

```sql
SELECT
    COUNT(*) FILTER (
        WHERE status='PAID'
    ) AS paid_count,
    SUM(
        CASE WHEN status='PAID' THEN 1 ELSE 0 END
    ) AS paid_count_via_case
FROM dq_perf.orders_canonical;
```

On non-empty inputs they match. On empty inputs, `COUNT(*)` returns `0` whereas `SUM(...)` returns `NULL`; wrap in `COALESCE(SUM(...), 0)` if `0` is desired. Distinguish **empty population** from **zero applicable records**: a count of 0 never automatically means "100% pass."

### 7.7. `COUNT(*)` Cannot Reveal How Many Source Keys Are Missing

Canonical currently holds 11 rows, which confirms only that 11 **arrived**, not how many were expected. A bare query:

```sql
SELECT COUNT(*) FROM dq_perf.orders_canonical
WHERE batch_id='B-2026-12-10';
```

cannot detect `O12`. Join `expected_events` and verify manifests or an expected-count contract. Combining metrics must never trade away **population completeness**.

## 8. PostgreSQL: One Metrics Table by Partition **and** Whole Batch

### 8.1. `GROUPING SETS` Instead of Multiple Nearly Identical Aggregate Queries

```sql
SELECT
    CASE
      WHEN GROUPING(partition_key)=1 THEN 'ALL_PARTITIONS'
      ELSE partition_key
    END AS partition_level,
    GROUPING(partition_key) AS is_batch_total,
    COUNT(*) AS arrived_logical_events,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS customer_missing,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS status_invalid,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='F'
    ) AS paid_amount_fail,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='U'
    ) AS paid_amount_unknown,
    COUNT(*) FILTER (
        WHERE paid_amount_outcome='N'
    ) AS paid_amount_na,
    COUNT(*) FILTER (
        WHERE timeliness_fail
    ) AS late_arrived,
    COUNT(*) FILTER (
        WHERE customer_required_fail
           OR status_validity_fail
           OR paid_amount_outcome='F'
           OR timeliness_fail
    ) AS distinct_bad_logical_rows,
    SUM(amount_vnd) AS observed_amount_vnd,
    SUM(amount_vnd) FILTER (
        WHERE status='PAID'
    ) AS paid_amount_vnd
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY GROUPING SETS (
    (partition_key),
    ()
)
ORDER BY is_batch_total,partition_level;
```

Output:

| Level | Arrived | Missing cust | Invalid status | PAID fail | PAID U | PAID N/A | Late | Bad rows | Amount |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| p0 | 6 | 1 | 0 | 1 | 0 | 1 | 0 | 2 | 480 |
| p1 | 5 | 1 | 1 | 0 | 1 | 3 | 2 | 3 | 390 |
| ALL_PARTITIONS | 11 | 2 | 1 | 1 | 1 | 4 | 2 | 5 | 870 |

`GROUPING(partition_key)=1` separates the **grand total** from a genuine `partition_key IS NULL` group. Although `partition_key` is `NOT NULL` in this view, this guard is crucial on nullable schemas. With many grouping sets, PostgreSQL may pick `MixedAggregate`, `HashAggregate`, or sorts requiring higher memory; benchmark in practice.

### 8.2. Never Average Group Means Without Weights

Suppose `p0: AVG lag=3, count=6` and `p1: AVG lag=13, count=5`. The batch mean is:

\[
\bar{x}_{batch}=\frac{6\times3+5\times13}{6+5}
=\frac{83}{11}\approx7.5455.
\]

In streaming accumulators, merge **`SUM(lag)` and `COUNT(lag)`** and divide at the end; never average precomputed averages. Likewise, combine ratios across partitions using **numerators and denominators**, not unweighted means of percentages.

### 8.3. Distinct Across Multiple Grains

Never abuse `GROUPING SETS` to sum non-additive statistics:

- `COUNT(*)` across disjoint partitions → additive.
- `SUM(amount)` in identical currency over disjoint events → additive.
- `COUNT(DISTINCT customer_id)` per partition → **non-additive** when customers span partitions.
- `p95(lag)` per partition → **never average `p95`** to estimate batch p95.
- Distinct source event counts → additive across partitions only when the partition contract guarantees disjoint key spaces.

Approximate sketches can merge **if algorithms and parameters match**, yet error bounds must be disclosed and never replace exact uniqueness gates.

### 8.4. Bounding Memory Group Cardinality

Grouping by `(tenant, source, batch, partition, status, region, customer_id)` explodes group count: 100 tenants × 100 sources × 24 hours × 200 partitions × 5 statuses creates massive state. Always:

- Group only at the grain dashboards genuinely require.
- Aggregate per bounded partition/window, then merge additive states.
- Separate **high-cardinality drill-downs** from low-cardinality metrics.
- Keep `event_id, customer_id, payload_hash, trace_id` out of large-scale time-series `GROUP BY` labels.
- Maintain a restricted-access exact key ledger for investigations instead of stuffing raw IDs into metric labels.

### 8.5. Structure Metric Payloads for Auditability

Rather than outputting only `metric_value=81.82`, emit structured payloads:

```json
{
  "metric_id": "dq.customer_required_pass_share",
  "definition_version": "dq-perf-metrics-v1",
  "rule_version": "dq-rules-v1",
  "scope": {
    "tenant": "T1",
    "source": "POS_A",
    "batch": "B-2026-12-10",
    "partition": "ALL_PARTITIONS"
  },
  "as_of_cutoff": "2026-12-10T10:00:00+07:00",
  "numerator": 9,
  "denominator": 11,
  "value": 0.8181818182,
  "unit": "ratio",
  "expected_source_records": 12,
  "observed_canonical_records": 11,
  "source_manifest_verified": true,
  "evaluation_state": "COMPLETE_FOR_ARRIVED_SCOPE",
  "evidence_ref": "restricted-dq-perf-run1",
  "metric_revision": 1
}
```

`COMPLETE_FOR_ARRIVED_SCOPE` does not claim the source itself is complete — `O12` is still missing. Metric payloads must carry arrival coverage and expected controls separately. `evidence_ref` is an illustrative locator, not an external artifact produced by this fixture.

## 9. Combining Source and Row Metrics via Manifest-Driven Aggregation

### 9.1. When Must the Expected Manifest Drive the Base Set?

To report both **12 expected** and defects over **11 arrived** in one place, start from `expected_events` and `LEFT JOIN` canonical records so `O12` never vanishes from the population:

```mermaid
flowchart LR
    E["Expected manifest: 12 logical keys"] --> J["LEFT JOIN canonical by source logical key"]
    R["Raw deliveries: 12 receipts"] --> D["Canonicalize / revision guard: 11 keys"]
    D --> J
    J --> F["Per-key flags: arrived / missing / DQ rules"]
    F --> A["Single grouped aggregation"]
    A --> P["p0 metrics"]
    A --> Q["p1 metrics"]
    A --> T["Batch total"]
    A --> H["Evidence + denominator + cutoff"]
```

**Manifest-driven one-pass** means a single aggregation pass over the **joined key set once sources and canonical rows are prepared**. It does not mean zero physical joins or a single raw disk scan: manifest loads, canonicalization, and joins all carry cost.

### 9.2. Query Combining Manifest, Row Quality, and Timeliness

```sql
WITH expected_scoped AS (
    SELECT
        tenant_id,source_system,batch_id,
        partition_key,event_id
    FROM dq_perf.expected_events
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
      AND manifest_verified
),
joined AS (
    SELECT
        e.partition_key,
        e.event_id AS expected_event_id,
        v.event_id AS arrived_event_id,
        v.amount_vnd,
        v.status,
        v.customer_required_fail,
        v.status_validity_fail,
        v.paid_amount_outcome,
        v.timeliness_fail,
        v.arrival_lag_minutes
    FROM expected_scoped AS e
    LEFT JOIN dq_perf.order_rule_evaluations AS v
      ON v.tenant_id=e.tenant_id
     AND v.source_system=e.source_system
     AND v.batch_id=e.batch_id
     AND v.event_id=e.event_id
),
aggregated AS (
    SELECT
        CASE
          WHEN GROUPING(partition_key)=1
            THEN 'ALL_PARTITIONS'
          ELSE partition_key
        END AS scope_partition,
        GROUPING(partition_key) AS total_level,
        COUNT(*) AS expected_logical_events,
        COUNT(arrived_event_id) AS arrived_logical_events,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NULL
        ) AS missing_source_events,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND customer_required_fail
        ) AS customer_required_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND status_validity_fail
        ) AS status_validity_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='P'
        ) AS paid_amount_pass,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='F'
        ) AS paid_amount_fail,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='N'
        ) AS paid_amount_na,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND paid_amount_outcome='U'
        ) AS paid_amount_unknown,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND NOT timeliness_fail
        ) AS arrived_on_time,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND timeliness_fail
        ) AS arrived_late,
        COUNT(*) FILTER (
            WHERE arrived_event_id IS NOT NULL
              AND (
                  customer_required_fail
                  OR status_validity_fail
                  OR paid_amount_outcome='F'
                  OR timeliness_fail
              )
        ) AS bad_logical_rows,
        SUM(amount_vnd) AS observed_amount_vnd,
        SUM(amount_vnd) FILTER (
            WHERE status='PAID'
        ) AS paid_amount_vnd,
        SUM(arrival_lag_minutes) AS lag_minutes_sum,
        COUNT(arrival_lag_minutes) AS lag_samples
    FROM joined
    GROUP BY GROUPING SETS (
        (partition_key),
        ()
    )
)
SELECT
    scope_partition,total_level,
    expected_logical_events,arrived_logical_events,
    missing_source_events,customer_required_fail,
    status_validity_fail,paid_amount_pass,
    paid_amount_fail,paid_amount_na,
    paid_amount_unknown,arrived_on_time,
    arrived_late,bad_logical_rows,
    observed_amount_vnd,paid_amount_vnd,
    ROUND(
        arrived_logical_events::numeric
        / NULLIF(expected_logical_events,0),4
    ) AS arrival_coverage,
    ROUND(
        arrived_on_time::numeric
        / NULLIF(expected_logical_events,0),4
    ) AS on_time_over_expected,
    ROUND(
        paid_amount_pass::numeric
        / NULLIF(paid_amount_pass+paid_amount_fail,0),4
    ) AS paid_amount_pass_share,
    ROUND(
        lag_minutes_sum
        / NULLIF(lag_samples,0),2
    ) AS mean_arrival_lag_minutes
FROM aggregated
ORDER BY total_level,scope_partition;
```

Expected batch totals:

```text
scope                p0        p1        ALL
expected              6         6         12
arrived               6         5         11
missing_source        0         1          1
customer_fail         1         1          2
status_fail           0         1          1
paid_P                4         1          5
paid_F                1         0          1
paid_N                1         3          4
paid_U                0         1          1
on_time_arrived       6         3          9
late_arrived          0         2          2
bad_logical_rows      2         3          5
amount_vnd          480       390        870
paid_amount_vnd     510        50        560
arrival_coverage 1.0000    0.8333     0.9167
on_time_expected  1.0000    0.5000     0.7500
mean_lag_minutes   3.00     13.00       7.55
```

Notice `on_time_over_expected = 9/12 = 75%` vs `on_time_among_arrived = 9/11 ≈ 81.82%`. These are two distinct SLIs: one tracks speed among arrivals only, whereas the other counts **absent expected events** as not arriving on time (given a sealed manifest and passed deadline).

### 9.3. Two Mandatory Safety Checks Before the JOIN

1. **Canonical events must be unique on the join key.** Raw duplicates would fan out expected keys on join, inflating `COUNT(*)` to 13 and corrupting expected counts.
2. **Detect unexpected sources and partition mismatches.** Left-joining from the manifest **misses** raw events absent from the manifest; run the reverse anti-join and compare canonical vs expected partition keys:

```sql
SELECT
    e.event_id,
    e.partition_key AS expected_partition,
    c.partition_key AS arrived_partition
FROM dq_perf.expected_events AS e
JOIN dq_perf.orders_canonical AS c
  ON c.tenant_id=e.tenant_id
 AND c.source_system=e.source_system
 AND c.batch_id=e.batch_id
 AND c.event_id=e.event_id
WHERE e.tenant_id='T1'
  AND e.source_system='POS_A'
  AND e.batch_id='B-2026-12-10'
  AND c.partition_key IS DISTINCT FROM e.partition_key;
```

Fixture returns 0 rows. On mismatch, never silently bucket the event under the raw partition; check source windows, manifests, and versions under consistency rules.

### 9.4. When the Source Manifest Contains Only Counts, Not Keys

Read expected counts per partition from the manifest table:

```text
(source,tenant,batch,partition,expected_count,sealed,verified)
```

Join against `COUNT(DISTINCT logical_key)` from canonical per partition, keeping in mind:

- `expected_count - observed_count` cannot identify **which keys** are missing.
- One unexpected key paired with one missing expected key yields matching counts despite **wrong set membership**.
- Until the source manifest seals, missing counts are provisional.
- Row-level replay requires locating an authoritative key inventory or sequence trace.

Under count-only manifests, report `COVERAGE_COUNT_MATCHED`, not `ALL_EXPECTED_KEYS_MATCHED`.

### 9.5. Why `COALESCE(SUM(amount), 0)` Must Be Conditional

On `p1` (5 canonical rows with amounts), `SUM = 390` is accurate. On an expected partition where zero rows arrived, `SUM(amount)` yields NULL. Coercing NULL to 0 misleads readers into thinking actual revenue was 0 when **data is simply missing**. Emit explicitly:

```text
observed_amount_sum = null or 0 with explicit observed_count
expected_count > 0
source_arrival_state = MISSING_OR_INCOMPLETE
financial_truth_reconciliation = UNKNOWN
```

Only when a business source delivers a **verified zero-volume manifest** and contract allows zero volume may official total equal 0.

## 10. Measuring Real Cost: Read Passes, CPU, RAM, and Latency

### 10.1. A Simple Conceptual Cost Model

Reading `N` rows averaging `W` bytes/row for `K` checks across `G` grouping keys:

```text
Repeated scans:
  row fetch / decompression cost ~ K * N * W
  plus K query startup/planning/execution costs

Combined aggregate:
  row fetch / decompression cost ~ N * W
  predicate CPU cost ~ N * K
  aggregate-state cost ~ G * number_of_metrics
  plus sorting/hash/dedup/joins/materialization costs
```

This is a **conceptual model**, not a universal law. In columnar stores, specialized queries may touch tiny column subsets; in PostgreSQL buffer caches, subsequent scans read memory; with parallel workers and optimizer rewrites, both behave subtly. Benchmark your exact workload and plan.

### 10.2. Establishing Comparable Baselines

Evaluate one pinned batch snapshot across:

1. **Baseline:** separate `COUNT`/`SUM` queries with identical predicates and snapshot.
2. **Combined:** `FILTER`/`GROUPING SETS` over identical scope.
3. **Manifest-driven:** `LEFT JOIN` expected + canonical + grouped metrics.
4. **Precomputed canonical:** when source dedup is costly, compare against a versioned canonical snapshot table.

Keep workloads, optimizer stats, cache warmth, and concurrency identical. Never compare one syntax on 100 rows against another on 10 million rows.

### 10.3. Using `EXPLAIN (ANALYZE, BUFFERS)`

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
SELECT
    partition_key,
    COUNT(*) AS n,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS invalid_status,
    SUM(amount_vnd) AS observed_amount
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10'
GROUP BY partition_key;
```

Inspect `Execution Time`, actual rows, `Buffers: shared hit/read`, `temp read/written`, sort/hash memory, and parallel workers. On tiny fixtures, startup/measurement noise dominates execution milliseconds; **never extrapolate those milliseconds to billion-row scale**.

### 10.4. Execution Plan Nodes Worth Inspecting

| Node or signal | Conditional interpretation |
| --- | --- |
| `Seq Scan` | Often efficient on large slices; not automatically "slow." |
| `Index Scan / Index Only Scan` | Helps selective filters; index-only depends on visibility map. |
| `HashAggregate / GroupAggregate` | Distinct grouping engines with varying CPU, memory, and sort costs. |
| `Sort / Unique` | Often introduced by `DISTINCT ON` deduplication. |
| `Hash Join / Merge Join / Nested Loop` | Join costs for manifest/canonical/reference; watch cardinality estimates. |
| `Materialize / CTE Scan` | Shares work or adds intermediate storage overhead. |
| `Buffers shared read/hit` | Separates storage fetches from buffer hits; not all I/O layers. |
| `temp read/written` | Indicates disk spills or oversized intermediate state. |
| `Parallel Seq Scan / Gather` | Leverages extra CPU cores while adding startup/gather overhead. |

A single `SELECT` aggregate statement can still execute `Seq Scan raw`, `Sort`, `Unique`, `Hash Join` expected, and `HashAggregate`. Report **logical pass count alongside actual physical plan details** rather than advertising "1 physical pass" unverified.

### 10.5. Avoiding Benchmark Bias from Cache and Plan Shifts

Running baseline before combined warms buffers for the second query. Experimental discipline:

- Pre-warm both options if measuring warm cache, or test cold and warm separately under environment rules.
- Repeat trials, alternate execution order, and report median/p95 plus spread.
- Assert **exact outcome parity** across all metrics before comparing timings.
- Inspect `BUFFERS` and scanned rows alongside wall time.
- Record DB version, hardware, active concurrency, table sizes, planner GUCs, and indexes.
- Never run unguarded `EXPLAIN ANALYZE` writes in production; use read-only `SELECT`s as shown.
- Account for **canonical refresh and materialization build costs** inside total cost.

### 10.6. CTE `MATERIALIZED`: Shared Computation or Optimization Barrier?

Modern PostgreSQL can inline CTEs automatically. `MATERIALIZED` helps when an expensive subplan feeds multiple branches, yet can block predicate pushdown and induce temp spills:

```sql
WITH expensive_input AS MATERIALIZED (
    SELECT *
    FROM dq_perf.order_rule_evaluations
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
)
SELECT
    COUNT(*) AS rows_read,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS invalid_status
FROM expensive_input;
```

This syntax is illustrative — **never sprinkle `MATERIALIZED` blindly**. On selective joins or views, inlining lets the planner push down better. To share results across separate jobs or queries, persist **versioned snapshot tables or incremental aggregates** with explicit lineage/refresh protocols rather than expecting a CTE to cross statements.

### 10.7. Throughput and Cost Telemetry on Verified Data

Track these operational metrics:

```text
input_canonical_rows_per_second
expected_logical_keys_per_second
cpu_seconds_per_million_records
read_bytes_per_million_records
temporary_spill_bytes
peak_group_state_memory
metric_snapshot_publish_latency
source_to_metric_as_of_lag
percent_expected_rules_accounted
metric_correctness_reconciliation_rate
```

If throughput climbs 5× while expected rule coverage slips from 100% to 90%, optimization **failed**. Surface unknown/missing coverage and release gates explicitly so speed never masks unmeasured data.

## 11. Java 17: Multi-Metric Accumulator in a Single Canonical Pass

The code below uses **standard Java 17** with zero external dependencies. It ingests a verified manifest, iterates over all **11 canonical logical events once**, and updates multiple metrics concurrently per partition and full batch. It does not accept raw retry `D12` directly: upstream deduplication and revision guards are an **evidenced preprocessing stage**, preventing `D12` from masquerading as a new sale.

### 11.1. Implementation Strategy

```text
verified expected manifest:
  seed expected counts per partition + ALL

canonical input stream:
  for each unique logical event:
      verify source/partition/key against manifest
      classify customer/status/amount/timeliness
      update partition metrics
      update global metrics

end at verified batch cutoff:
  missing = expected - arrived
  divide by correct denominators
  compare totals with independent SQL/manifest evidence
```

Each `Metrics.add(record)` updates multiple counters while still executing CPU per predicate; metric state memory stays `O(partitions × metrics)`. Keeping the **expected/seen key Sets** in RAM takes `O(expected records)`; at billion-event scale, key inventories and exact deduplication rely on external partitioned indexes or signed sequence/manifest controls.

### 11.2. Complete Java 17 Program with Assertions for the Entire Fixture

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class SinglePassDqProfiler {

    record Key(
        String tenant, String source,
        String batch, String eventId
    ) {}

    record Event(
        Key key,
        String partition,
        String customerId,
        String status,
        BigDecimal amountVnd,
        Instant eventAt,
        Instant firstIngestedAt
    ) {}

    // This fixture treats only ordinary ASCII space as
    // removable whitespace, matching default SQL BTRIM.
    static boolean missingCustomer(String value) {
        if (value == null) return true;
        for (int i=0; i<value.length(); i++) {
            if (value.charAt(i) != ' ') return false;
        }
        return true;
    }

    static boolean validStatus(String status) {
        return "PAID".equals(status)
            || "PENDING".equals(status)
            || "CANCELLED".equals(status)
            || "REFUNDED".equals(status);
    }

    static final class Metrics {
        long expected;
        long arrived;
        long customerNull;
        long customerBlankNonNull;
        long customerFail;
        long statusFail;
        long amountP;
        long amountF;
        long amountN;
        long amountU;
        long onTime;
        long late;
        long badRows;
        long failInstances;
        long lagSecondsSum;
        long maxLagSeconds;
        BigDecimal observedAmount = BigDecimal.ZERO;
        BigDecimal paidAmount = BigDecimal.ZERO;

        void expectedKey() {
            expected++;
        }

        void add(Event e) {
            if (e.eventAt() == null
                || e.firstIngestedAt() == null) {
                throw new IllegalArgumentException(
                    "Missing event/ingest timestamp"
                );
            }
            Duration lag = Duration.between(
                e.eventAt(),e.firstIngestedAt()
            );
            if (lag.isNegative()) {
                throw new IllegalArgumentException(
                    "Negative duration; check clocks and evidence"
                );
            }

            boolean customerMissing =
                missingCustomer(e.customerId());
            boolean statusInvalid =
                !validStatus(e.status());
            boolean amountFailed = false;
            boolean delayed =
                lag.compareTo(Duration.ofMinutes(15)) > 0;

            arrived++;
            if (e.customerId() == null) {
                customerNull++;
            } else if (customerMissing) {
                customerBlankNonNull++;
            }
            if (customerMissing) customerFail++;
            if (statusInvalid) statusFail++;

            if (statusInvalid) {
                amountU++;
            } else if (!"PAID".equals(e.status())) {
                amountN++;
            } else if (e.amountVnd() != null
                && e.amountVnd().signum() > 0) {
                amountP++;
            } else {
                amountF++;
                amountFailed = true;
            }

            if (delayed) late++;
            else onTime++;

            long failures =
                (customerMissing ? 1 : 0)
              + (statusInvalid ? 1 : 0)
              + (amountFailed ? 1 : 0)
              + (delayed ? 1 : 0);
            failInstances += failures;
            if (failures > 0) badRows++;

            // Fixture timestamps are whole seconds.
            // Production can preserve nanos or choose a
            // documented metric-precision policy.
            long lagSeconds = lag.getSeconds();
            lagSecondsSum = Math.addExact(
                lagSecondsSum, lagSeconds
            );
            maxLagSeconds = Math.max(
                maxLagSeconds, lagSeconds
            );

            if (e.amountVnd() != null) {
                observedAmount = observedAmount.add(
                    e.amountVnd()
                );
                if ("PAID".equals(e.status())) {
                    paidAmount = paidAmount.add(
                        e.amountVnd()
                    );
                }
            }
        }

        long missingExpected() {
            return expected-arrived;
        }

        BigDecimal avgLagMinutes() {
            if (arrived == 0) return null;
            return BigDecimal.valueOf(lagSecondsSum)
                .divide(
                    BigDecimal.valueOf(60L*arrived),
                    MathContext.DECIMAL64
                );
        }

        BigDecimal arrivalCoverage() {
            if (expected == 0) return null;
            return BigDecimal.valueOf(arrived)
                .divide(
                    BigDecimal.valueOf(expected),
                    MathContext.DECIMAL64
                );
        }

        BigDecimal onTimeAmongExpected() {
            if (expected == 0) return null;
            return BigDecimal.valueOf(onTime)
                .divide(
                    BigDecimal.valueOf(expected),
                    MathContext.DECIMAL64
                );
        }

        BigDecimal paidAmountPassShare() {
            long applicable = amountP+amountF;
            if (applicable == 0) return null;
            return BigDecimal.valueOf(amountP)
                .divide(
                    BigDecimal.valueOf(applicable),
                    MathContext.DECIMAL64
                );
        }
    }

    static final class Collector {
        private final Set<Key> expectedKeys;
        private final Map<Key,String> expectedPartitions;
        private final Set<Key> seen = new HashSet<>();
        private final Metrics all = new Metrics();
        private final Map<String,Metrics> byPartition =
            new HashMap<>();

        Collector(Map<Key,String> verifiedManifest) {
            if (verifiedManifest == null) {
                throw new IllegalArgumentException(
                    "Expected manifest is required"
                );
            }
            expectedPartitions = Map.copyOf(
                verifiedManifest
            );
            expectedKeys = Set.copyOf(
                expectedPartitions.keySet()
            );

            for (Map.Entry<Key,String> entry
                    : expectedPartitions.entrySet()) {
                String partition = entry.getValue();
                if (partition == null) {
                    throw new IllegalArgumentException(
                        "Missing expected partition"
                    );
                }
                all.expectedKey();
                byPartition
                    .computeIfAbsent(
                        partition, ignored -> new Metrics()
                    ).expectedKey();
            }
        }

        void acceptCanonical(Event e) {
            if (e == null || e.key() == null
                || e.partition() == null) {
                throw new IllegalArgumentException(
                    "Invalid canonical event"
                );
            }
            if (!expectedKeys.contains(e.key())) {
                throw new IllegalArgumentException(
                    "Unexpected event, investigate manifest"
                );
            }
            if (!expectedPartitions
                    .get(e.key()).equals(e.partition())) {
                throw new IllegalArgumentException(
                    "Partition mismatch against manifest"
                );
            }
            if (!seen.add(e.key())) {
                throw new IllegalArgumentException(
                    "Duplicate canonical logical event"
                );
            }
            all.add(e);
            byPartition.get(e.partition()).add(e);
        }

        Metrics all() {
            return all;
        }

        Metrics partition(String id) {
            return byPartition.get(id);
        }
    }

    static void require(
        boolean condition,String message
    ) {
        if (!condition) throw new AssertionError(message);
    }

    static void assertMetric(
        Metrics m,
        long expected,long arrived,long missingCustomer,
        long badRows,long failInstances,
        long statusInvalid,long amountP,long amountF,
        long amountN,long amountU,
        long late,long onTime,
        long amount,long paidAmount
    ) {
        require(m.expected == expected, "Expected count");
        require(m.arrived == arrived, "Arrived count");
        require(m.missingExpected() == expected-arrived,
            "Missing count");
        require(m.customerFail == missingCustomer,
            "Customer count");
        require(m.badRows == badRows, "Bad rows");
        require(m.failInstances == failInstances,
            "Rule failures");
        require(m.statusFail == statusInvalid,
            "Invalid status");
        require(m.amountP == amountP
            && m.amountF == amountF
            && m.amountN == amountN
            && m.amountU == amountU,
            "Amount P/F/N/U");
        require(m.late == late && m.onTime == onTime,
            "Timeliness");
        require(m.observedAmount.compareTo(
            BigDecimal.valueOf(amount)
        ) == 0,"Observed sum");
        require(m.paidAmount.compareTo(
            BigDecimal.valueOf(paidAmount)
        ) == 0,"PAID sum");
    }

    public static void main(String[] args) {
        final String tenant = "T1";
        final String source = "POS_A";
        final String batch = "B-2026-12-10";

        Map<Key,String> manifest = new HashMap<>();
        for (int n=1; n<=12; n++) {
            String eventId = String.format("O%02d",n);
            manifest.put(
                new Key(tenant,source,batch,eventId),
                n<=6 ? "p0" : "p1"
            );
        }

        Collector collector = new Collector(manifest);
        int[] amounts = {
            100,200,150,80,-20,-30,70,90,50,60,120
        };
        String[] statuses = {
            "PAID","PAID","PAID","PAID","PAID",
            "REFUNDED","CANCELLED","PENDING",
            "PAID","PENDING","UNKNOWN_CODE"
        };
        Instant base = OffsetDateTime.parse(
            "2026-12-10T08:00:00+07:00"
        ).toInstant();

        for (int n=1; n<=11; n++) {
            String eventId = String.format("O%02d",n);
            String customer = n==3 ? ""
                : (n==10 ? null
                    : String.format("C%02d",n));
            Instant occurredAt = base.plus(
                Duration.ofMinutes(n)
            );
            int lagMinutes = n==9 ? 21
                : (n==10 ? 35 : 3);
            Instant firstArrival = occurredAt.plus(
                Duration.ofMinutes(lagMinutes)
            );

            collector.acceptCanonical(new Event(
                new Key(tenant,source,batch,eventId),
                n<=6 ? "p0" : "p1",
                customer, statuses[n-1],
                BigDecimal.valueOf(amounts[n-1]),
                occurredAt,firstArrival
            ));
        }

        Metrics p0 = collector.partition("p0");
        Metrics p1 = collector.partition("p1");
        Metrics all = collector.all();

        assertMetric(
            p0,6,6,1,2,2,0,
            4,1,1,0,0,6,480,510
        );
        assertMetric(
            p1,6,5,1,3,4,1,
            1,0,3,1,2,3,390,50
        );
        assertMetric(
            all,12,11,2,5,6,1,
            5,1,4,1,2,9,870,560
        );
        require(
            all.customerNull==1
            && all.customerBlankNonNull==1,
            "NULL and blank distinction"
        );
        require(
            all.lagSecondsSum==83L*60L,
            "83 total arrival lag minutes"
        );
        require(
            all.maxLagSeconds==35L*60L,
            "35 max lag minutes"
        );

        System.out.println(
            "expected=" + all.expected
            + ", arrived=" + all.arrived
            + ", missing=" + all.missingExpected()
            + ", badRows=" + all.badRows
            + ", failInstances=" + all.failInstances
        );
        System.out.println(
            "observedAmount=" + all.observedAmount
            + ", paidAmount=" + all.paidAmount
            + ", arrivalCoverage=" + all.arrivalCoverage()
            + ", onTimeExpected=" + all.onTimeAmongExpected()
            + ", avgLagMinutes=" + all.avgLagMinutes()
        );
    }
}
```

### 11.3. Expected Program Output

```text
expected=12, arrived=11, missing=1,
badRows=5, failInstances=6

observedAmount=870
paidAmount=560
arrivalCoverage≈0.9166666667
onTimeExpected=0.75
avgLagMinutes≈7.545454545

p0: expected=6, arrived=6, badRows=2, failInstances=2
p1: expected=6, arrived=5, badRows=3, failInstances=4
```

The code prints two lines from `main`, while the `p0`/`p1` metrics above are verified via assertions. All monetary sums use `BigDecimal`. `MathContext.DECIMAL64` formats illustrative ratios and averages here, not replacing currency-scale/rounding policies in financial systems.

### 11.4. Why Not Collapse Every Rule into One `boolean isValid`?

A single boolean per record cannot separate:

- `O10`: missing customer **and** late arrival.
- `O11`: invalid status leaving amount applicability `U`, never `N/A`.
- `O12`: absent event, so no row-level `PASS`/`FAIL` can come from the canonical stream.
- Unready reference: entity-existence `U` is not equivalent to required customer field `FAIL`.
- Worker timeout: `MISSING_RESULT` is not a data `FAIL`.

Tracking multiple counters and outcomes preserves **both throughput and diagnostic precision**. In production, drive rules from a catalog/version with dynamic metric states instead of hardcoding rules, while controlling cardinality, CPU, and memory.

### 11.5. Why This Snippet Is Not Yet a Production Streaming Engine

The Java demo leaves out:

1. Upstream deduplication handled `D12` beforehand; feeding a duplicate to `acceptCanonical` **throws/rejects** rather than absorbing it.
2. Source revisions `n+1` or retractions need delta/recomputation logic; the demo refuses to double-process an existing key.
3. Holding the manifest in RAM works here, yet fails at billion-event scale without partitioned state.
4. It reads no rule-worker ledgers or reference snapshots, so true measurement coverage is unverified.
5. It lacks out-of-order watermark management, persistent state, checkpoints, atomic commits, and rollback.
6. It omits payload hash verification, business calendars, and ACL/PII guards.
7. It lacks retry-safe metric snapshot publishing and consumer recovery.

Production requires adapters to authoritative data/manifests, rule/source versioning, durable state stores, and idempotent updates keyed by batch, window, and revision.

### 11.6. Audit Source Behavior Before Micro-Optimizing Java

Optimizing hot loops harms correctness if you swap `BigDecimal` for `double` on money, call `String.trim()` without aligning with SQL `BTRIM`, pass `null` to immutable `Set.contains()` (`NullPointerException`), or treat negative lag as "on time." Run property-based conformance tests matching SQL, Java, and source ground truth across NULLs, Unicode, clock skew, replays/corrections, and unknown codes.

## 12. Combining Metrics Differs Between Batch and Stream

### 12.1. Batch: Seal the Snapshot, Then Aggregate

A sealed/verified batch enables:

```text
expected manifest S1
  -> raw delivery snapshot R1
  -> source revision canonicalization
  -> rule/reference snapshots pinned
  -> combined aggregate
  -> evidence/reconciliation
  -> immutable metric snapshot revision 1
```

Batch computes many metrics on one canonical dataset and publishes **a single versioned metric snapshot** once completeness and evaluation coverage satisfy policy. If a partition lacks `O12`, publish as **partial data / incomplete source** rather than marking the batch `PASS`; governance may expose early numbers labeled `PROVISIONAL`.

### 12.2. Stream: Manage Windows, Watermarks, and Late Data

In streaming, "one pass" means updating in-memory or keyed state incrementally as events arrive:

```mermaid
flowchart TD
    A["Event / correction / replay delivery"] --> B["Validate identity and source revision"]
    B --> C{"New logical effect?"}
    C -->|Same event/revision| D["Idempotent: no duplicate aggregate effect"]
    C -->|New authoritative revision| E["Retract old contribution + add new"]
    C -->|Version conflict| F["Quarantine + evidence"]
    E --> G["Windowed metric states"]
    D --> G
    G --> H{"Manifest & watermark finalized?"}
    H -->|No| I["Provisional version"]
    H -->|Yes| J["Verified metric snapshot"]
    J --> K["Late correction -> new revision, keep old audit"]
```

**Watermarks do not prove every expected key arrived.** Watermarks govern event-time progress and lateness policies; completeness requires an independent source manifest, sequence bounds, or key inventory plus readiness proof.

### 12.3. Why Incremental Updates Need Retractions

Suppose `O05` originally arrived as `amount=-20, PAID` and later corrected authoritatively to `amount=20, PAID`:

```text
before correction:
  observed amount contribution = -20
  PAID_AMOUNT_POSITIVE = FAIL

after authoritative correction:
  observed amount contribution = +20
  PAID_AMOUNT_POSITIVE = PASS

required delta:
  observed_amount: +40
  paid_amount: +40
  amount_fail_count: -1
  amount_pass_count: +1
  affected_logical_event_count: unchanged
```

If metrics merely **add** the new record without **retracting** the old contribution, sum becomes `-20 + 20 = 0` instead of current `20`. Under revision `n+1` for the same `event_id`, require prior-state lookup/compensation and monotonic version fencing — never treat a correction as a brand-new event and claim uniqueness passed.

### 12.4. Which Aggregations Support Delta Updates?

| Metric | Direct delta / retraction? | Caveats |
| --- | --- | --- |
| `COUNT` / `SUM` | Yes, via signed deltas and source key ledger. | Enforce single authoritative revision and prevent overflow. |
| `AVG` | Yes, when tracking `(SUM, COUNT)`. | Never compute unweighted averages of averages. |
| Conditional counts | Yes, retract old P/F/U/N/A then add new. | Rule/reference version changes may force full re-evaluation. |
| `MIN` / `MAX` | No simple inverse on delete. | Removing current extreme requires a multiset/heap or rebuild. |
| Exact `DISTINCT` | Needs membership ref-counts. | Same value across multiple rows means deleting one doesn't decrement distinct count. |
| Exact median / p95 | Needs order-statistic structures or recompute. | Never add/average per-partition p95 values. |
| Approximate sketches | Some merge; few support deletions cleanly. | Never use for hard exact gates if error is unacceptable. |
| Referential accuracy | Tied to reference snapshot/as-of. | Reference edits can invalidate many persisted verdicts at once. |

**Correct delta metric maintenance** is fundamentally a data consistency and versioning problem, not just execution speed.

### 12.5. Choosing Stable Window Keys

For example:

```text
(tenant_id, source_system, business_window,
 partition_key, rule_set_version, metric_definition_version)
```

Event-time windows differ from processing-time windows. When `O09` belongs to the 08:00 business window yet arrives at 08:30, do not shift it to the 08:30 window simply because arrival was late. Version late-acceptance and retention policies so evaluations remain reproducible.

### 12.6. Snapshot State Is Not Exactly-Once Message Delivery

A metric worker may:

1. Process batch `B`.
2. Write metric snapshots.
3. Time out before sending `ACK`.
4. Retry batch `B`.

If retrying blindly `INSERT`s new rows without idempotency, dashboard counts double. Enforce a scoped **idempotency key**:

```text
tenant + source + batch/window + partition/grain
  + metric_definition_version + source_snapshot_version
  + rule/reference snapshot version + revision
```

Write metric snapshots alongside transactional outboxes where possible, using consumer inboxes/dedup/compare-and-swap to attain **exactly-once business effect**. Never promise network-level exactly-once delivery.

### 12.7. Late Source or Reference Data Shifts the Denominator

Before cutoff: manifest expected 12, arrived 11 (`O12` missing). When `O12` arrives late:

```text
arrival_coverage: 11/12 -> 12/12
arrival_late_over_expected:
  remains a historical breach for O12 if arrived after due
row-level rule denominators:
  canonical arrived 11 -> 12 after re-evaluation
published batch metric:
  revision 1 (as-of cutoff) preserved
  revision 2 (after backfill) may replace current view
```

Never rewrite history to make a missed timeliness deadline look on time. If the window had not sealed and the manifest revised expected counts, treat that as a **metric restatement** governed by change control.

## 13. Additional Optimizations: Filter Pushdown, Projection, and Partition Pruning

### 13.1. Filter Scope Early Without Shrinking Denominators

Pushing `(tenant, source, batch)` into the base scan trims rows needing canonicalization. However, pushing `status='PAID'` down to the base scan eliminates rows required for invalid-status, missing-customer, and completeness checks. Separate:

- **Scope filters:** `tenant_id, source_system, batch_id, source_window`.
- **Metric predicates:** `status='PAID'`, `customer_id IS NULL`, lateness.

Pushing a metric predicate too early yields **exact math on the wrong subset** — more dangerous than a slower query.

### 13.2. Projection: Skip Unused Heavy Columns

Suppose raw tables hold bulky JSON payloads and PII while metrics read only `event_id, customer_id, status, amount_vnd, event_at, ingested_at`. Extract **canonical typed columns** / projections so large JSON blobs aren't parsed millions of times. Store raw forensic payloads separately behind ACLs and pass only locators/hashes rather than shipping payloads into the metric engine or telemetry.

### 13.3. Index Common Access Paths Instead of "One Index per Rule"

Our raw index `(tenant, source, batch, event_id, source_revision, ingested_at)` supports logical-key and version lookups. In production, measure:

- Rows scanned per source/window.
- Single-batch lookups vs multi-day scans.
- Duplicate density and revision churn.
- Index write amplification and storage overhead.
- Index-only scan potential vs visibility-map freshness.

Adding separate indexes for `customer_id IS NULL`, `status IN (...)`, and lateness expressions **slows writes** while planners still prefer full-batch sequential/partition scans when computing 20+ rules together.

### 13.4. Physical Partitions vs Business Partitions

Fixture `partition_key = p0/p1` is a business partition. Production PostgreSQL may physically range-partition by `event_at`, batch day, or tenant — a storage decision. Never conflate:

```text
business partition = expected source scope and quality grouping
physical partition = storage layout and pruning strategy
stream partition = broker lane/order guarantee
```

A late event can arrive in tomorrow's ingest partition while belonging to today's business window. Inferring completeness or timeliness solely from physical ingest partitions misleads without event-time and manifest alignment.

### 13.5. Range Predicates and Partition Pruning

On time-partitioned tables, write clean range bounds:

```sql
SELECT
    COUNT(*) AS observed_events,
    SUM(amount_vnd) AS observed_amount
FROM dq_perf.orders_canonical
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND event_at >= '2026-12-10 08:00:00+07'::timestamptz
  AND event_at <  '2026-12-10 09:00:00+07'::timestamptz;
```

Batch matching still requires joining against manifest/batch keys; time ranges alone **do not prove** all expected keys fell inside scope. Avoid wrapping partition keys in functions (`DATE(event_at)=...`) when literal range literals allow clean pruning and index usage.

### 13.6. High Cardinality and Skew Exhausting Worker RAM

If one source dumps 99% of events into a single partition while others sit nearly empty, grouping metrics by `tenant + source + partition` stalls on that hot key. Mitigations:

- Sub-shard heavy inputs and merge additive partial states.
- Use hash-based partial aggregates for additive counts/sums with valid global combiners.
- Enforce per-partition memory quotas and spill-safe aggregation.
- Isolate high-cardinality exact distinct checks from low-cardinality rollups.
- Never drop metrics silently when exhausted; emit `PARTIAL`/`ERROR`.

### 13.7. Sharing Costly Computed Columns Carefully

Parse timestamps, normalize customer strings, and calculate `lag_seconds` once per canonical row before feeding accumulators. Still, never cache normalized results across rule changes without version-based invalidation. When a source correction modifies raw fields, invalidate and recompute cached flags over the authoritative snapshot.

### 13.8. Materialized Snapshot, Incremental Table, or Live View Query?

| Strategy | Benefits | Costs / risks |
| --- | --- | --- |
| Live canonical view query | Always sees current statement snapshot. | Repeats sorting/dedup across dashboards and jobs. |
| Materialized canonical snapshot | Reused by many aggregates; avoids repeated dedup. | Refresh cost, versioning, staleness, concurrency. |
| Preaggregated partition metrics | Fast dashboards, tiny row counts. | Retractions, missing evidence, version skew. |
| Stream state accumulator | Early visibility, low latency. | Watermarks, replay, idempotency, late data, RAM state. |
| Hybrid batch reconciliation | Audits streaming estimates against batch truth. | Higher ops load, yet exposes silent drift. |

Never choose solely by "fastest single benchmark run"; weigh total pipeline cost, replay correctness, SLAs, and auditability.

## 14. Combining Multiple Checks Without Mixing Quality States

### 14.1. Six DATA_QUALITY Dimensions on the Same Batch

| Dimension | Metrics computable in one pass | Independent evidence still required |
| --- | --- | --- |
| Completeness | Blank/null required fields, expected-vs-arrived post-join. | Verified manifest/keyspace and applicability. |
| Validity | Code domains, conditional amounts, datatypes/ranges. | Rule version, valid catalogs, business exceptions. |
| Accuracy | Row-to-truth mismatches once truth is pre-joined. | Authoritative, complete, as-of external truth. |
| Consistency | Cross-source mismatches after pinned joins. | Versioned references and consumer checkpoints. |
| Uniqueness | Duplicate business-key flags post-canonical/ledger. | Grain, revision/CDC semantics, idempotency. |
| Timeliness | Per-event lag, late counts, expected punctuality. | Event time, source deadlines, manifests, clock health. |

Never issue "6 dimensions PASS" from one grouped SQL query if external truths, references, or evidence are missing. You can calculate numbers in one pass, yet **every dimension still keeps its own prerequisites**.

### 14.2. Accuracy Requires Reconciliation, Not Just "Plausible Values"

Checking `amount_vnd > 0` for `PAID` proves only sample contract validity — **not** that `O01`'s 100 VND matches the customer invoice. True accuracy checks need:

```sql
-- Schematic: independent verified truth is required.
SELECT
    COUNT(*) FILTER (
        WHERE truth_verified
          AND source_amount IS DISTINCT FROM truth_amount
    ) AS confirmed_amount_mismatch,
    COUNT(*) FILTER (
        WHERE NOT truth_verified
    ) AS amount_truth_unknown
FROM verified_joined_orders;
```

This is a **conceptual query pattern**; `verified_joined_orders` is not built in the fixture because no external invoice ledger exists here. Never run this directly against the training schema or infer accuracy solely from `SUM(amount)=870`.

### 14.3. Referential Rules When the Reference Is Unready

Suppose the customer registry is sealed for `p0` yet unsealed for `p1`. Under `CUSTOMER_EXISTS`:

- `p0`: 5 nonblank customer rows can check existence against the verified snapshot; `O03` lacks the required field and should not be flagged as an "orphan ID" solely for being blank.
- `p1`: 4 nonblank customer rows face an unsealed reference; failing to find them in `JOIN` **does not prove** invalid IDs.
- `O10`: missing customer in raw fails the required-field rule directly, leaving entity-existence with no candidate key to verify.

Report `INSUFFICIENT_DATA/BLOCKED_BY_REQUIRED_FIELD` for missing IDs and `INSUFFICIENT_DATA/REFERENCE_NOT_READY` for present IDs when references lag. Where contract designates true `N/A`, persist proof — never mark every lookup failure `N/A`.

### 14.4. Expected Rule Instances and Collection Status

A mandatory rule over 11 canonical records expects **11 outcomes**. Suppose workers complete 9 and time out on 2:

```text
expected_checks = 11
trusted_results = 9
missing_or_untrusted = 2
P/F/U/N among trusted = separately counted
decision_coverage = 9/11 ≈ 81.82%
```

Aggregating only the 9 emitted rows gives `COUNT(FAIL)=0` while hiding two missing verdicts. Pair metrics with a **collector-coverage check**. Note that `order_rule_evaluations` in our fixture is a SQL predicate view (not a worker decision ledger), so **it does not by itself prove an external rule evaluator succeeded across workers**.

### 14.5. Not Every Metric Shares the Same Release Status

A single batch can report concurrently:

```text
customer_field_completeness = COMPUTED_ON_11_ARRIVED
source_arrival_completeness = FAIL_1_OF_12_EXPECTED
status_validity = COMPUTED_ON_11_ARRIVED
paid_amount_applicability = P5/F1/N4/U1
reference_accuracy = INSUFFICIENT_DATA
external_billing_accuracy = NOT_MEASURED
consumer_recovery = NOT_EVALUATED
```

Never slap one global `PASS` onto the batch merely because computed SQL counts returned numbers. Dashboards must distinguish **metric computed** from **quality meets threshold** and **evidence verified**.

## 15. Persisting Metric Snapshots and Publishing Consistent Sets

### 15.1. Why Not Push Naked Numbers Straight to Dashboards?

Suppose the pipeline reports `source_arrival_coverage=0.9167` at 10:00, `O12` arrives via backfill at 11:00, and the dashboard overwrites it with `1.0`. Without versioned history, operations forgets the batch **breached its deadline** and missed source data. Store full metadata:

```text
tenant/source/batch/partition/grain
source_manifest_id + verified/sealed state
canonical_source_revision / snapshot_id
rule/reference/metric-definition versions
as_of_cutoff and produced_at
numerator / denominator / unit
quality_outcome and measurement_state
evidence_ref / digest / revision
```

Metrics complete over arrived rows may still face **insufficient source coverage**. Persist both **measurement state** and **quality evaluation outcome**.

### 15.2. PostgreSQL: Versioned Snapshot Table Schema

```sql
CREATE TABLE dq_perf.metric_snapshots (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    batch_id text NOT NULL,
    scope_partition text NOT NULL,
    metric_id text NOT NULL,
    metric_definition_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    rule_set_version text NOT NULL,
    manifest_id text NOT NULL,
    as_of_cutoff timestamptz NOT NULL,
    metric_revision bigint NOT NULL CHECK (
        metric_revision >= 1
    ),
    numerator numeric(24,6),
    denominator numeric(24,6),
    value numeric(24,10),
    unit text NOT NULL,
    measurement_state text NOT NULL CHECK (
        measurement_state IN (
            'COMPLETE','PROVISIONAL',
            'INSUFFICIENT_DATA','ERROR'
        )
    ),
    dq_outcome text NOT NULL CHECK (
        dq_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE','NOT_EVALUATED'
        )
    ),
    evidence_ref text NOT NULL,
    produced_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,batch_id,
        scope_partition,metric_id,
        metric_definition_version,source_snapshot_id,
        as_of_cutoff,metric_revision
    ),
    CHECK (
        denominator IS NULL OR denominator >= 0
    )
);
```

A `dq_outcome` derives from **approved quality thresholds**; this lesson defines calculations rather than production thresholds for every metric. Never stamp `PASS` just because a query returned numbers. `measurement_state='COMPLETE'` means evidence for **that metric scope** is complete — not that the dataset has zero defects. Size `NUMERIC` precision/scale appropriately for large counts or financial units in production.

### 15.3. Illustrative Metric Record Carrying Both Numerator and Denominator

```sql
INSERT INTO dq_perf.metric_snapshots (
    tenant_id,source_system,batch_id,scope_partition,
    metric_id,metric_definition_version,source_snapshot_id,
    rule_set_version,manifest_id,as_of_cutoff,
    metric_revision,numerator,denominator,value,unit,
    measurement_state,dq_outcome,evidence_ref,produced_at
) VALUES (
    'T1','POS_A','B-2026-12-10','ALL_PARTITIONS',
    'source.arrival_coverage','dq-perf-metrics-v1',
    'CANONICAL-S1','dq-rules-v1',
    'MANIFEST-2026-12-10-S1',
    '2026-12-10 10:00+07',
    1,11,12,0.9166666667,'ratio',
    'COMPLETE','FAIL',
    'restricted-manifest-reconciliation-run1',
    '2026-12-10 10:01+07'
);
```

Here `FAIL` reflects a policy demanding **100% of expected keys before due**: the manifest sealed while `O12` is missing. Under a looser threshold, `dq_outcome` might differ, yet the `11/12` numerator/denominator never bends to fit expectations. `restricted-*` is an illustrative summary label.

### 15.4. Atomic Publication and Holistic Versioning

When a batch emits 25 metrics, consumers must never read 10 metrics from revision 2 mixed with 15 from revision 1 while thinking they describe one snapshot. Maintain a **metric run manifest**:

```yaml
metric_run_id: "dq-perf-run1"
source_snapshot: "CANONICAL-S1"
source_manifest: "MANIFEST-2026-12-10-S1"
rule_set: "dq-rules-v1"
metric_definition: "dq-perf-metrics-v1"
as_of_cutoff: "2026-12-10T10:00:00+07:00"
expected_metric_groups: 3
expected_metric_ids_per_group: 25
expected_metric_records: 75
metric_records_written: 75
seal_status: "VERIFIED"
evidence_ref: "restricted-metric-run1"
```

Here `75 = 3 groups × 25 metrics` illustrates a publication contract — not an assertion that the Section 9 query wrote 25 distinct metric IDs. In production, expected inventories come from metric catalogs rather than `COUNT(actual metrics)`.

### 15.5. Preventing Partial Batches from Marking `COMPLETE`

A clean protocol:

1. Write all metric rows tagged with `metric_run_id`, idempotency key, and revision.
2. Verify expected metric inventory, source/manifest evidence, and invariants.
3. Atomically transition the run manifest from `BUILDING` to `VERIFIED`/`PUBLISHED`.
4. Restrict consumers to sealed, verified runs while retaining prior revisions for audit.
5. Publish notifications via a transactional outbox if using messaging.
6. On retries after commit before ACK, deduplicate by run/revision/metric key to avoid duplicate effects.

Never declare full run success just because "70/75 rows inserted." When consumers require partial updates, label them **`PROVISIONAL`** with explicit scope/counts rather than faking completeness.

### 15.6. Events Requiring a New Metric Revision

- `O12` arrives late, moving arrival coverage `11/12 → 12/12`.
- `O05` corrects amount from `-20` to `20`.
- A sealed reference snapshot allows `U` rules to resolve into `P`/`F`.
- Rule definitions change status/amount applicability.
- A source manifest issues a corrigendum adding or revising expected keys.
- Incident/truth reviews expose previously unseen accuracy errors.
- A past run lacked trusted outputs or mismatched evidence hashes.

Keep `as_of_cutoff` and `produced_at` distinct: an 11:00 correction recomputes an 08:00 business window without **erasing the historical SLA breach**. Restating the same cutoff appends `metric_revision + 1` with reason metadata while preserving earlier revisions.

## 16. Post-Optimization Verification: Invariants, Property Tests, and Reconciliation

### 16.1. Canonical Grain Conservation Invariants

In our fixture post-deduplication with a verified manifest:

\[
\begin{aligned}
\mathrm{expected}&=12 \\
\mathrm{arrived}&=11 \\
\mathrm{missing\_source}&=1 \\
\mathrm{raw\_deliveries}&=12 \\
\mathrm{extra\_delivery}&=1.
\end{aligned}
\]

Note `expected = arrived + missing` holds only when **unexpected keys are absent and joins do not multiply rows**. If unexpected keys exist, perform two-way set reconciliation and report extras separately; raw count arithmetic alone proves nothing.

### 16.2. Rule State Partition Invariants

Over the 11 arrived canonical rows:

```text
customer_pass + customer_fail
  = 9 + 2 = 11

status_valid + status_invalid
  = 10 + 1 = 11

paid_amount_P + F + N + U
  = 5 + 1 + 4 + 1 = 11

timeliness_on_time + late
  = 9 + 2 = 11

bad_logical_rows = 5
rule_fail_instances = 6
bad_logical_rows <= rule_fail_instances
```

In live systems, `MISSING_RESULT` can leave `P+F+U+N` below `expected` when reading emitted decisions alone. Account for `MISSING`/`STALE` states explicitly or reconcile expected vs actual inventories; never assert `P+F+U+N = expected` without full collection coverage.

### 16.3. Amount and Replay Invariants

```text
sum(canonical logical amounts) = 870
sum(all raw delivery amounts)    = 950
duplicate D12 amount             = 80

raw amount - canonical amount    = 80
```

The difference of 80 reflects **transport duplication in the fixture**, not automatically "downstream revenue overcounted by 80" if sinks are idempotent. When canonical amounts change via corrections or raw deliveries carry conflicting payloads, simple subtraction breaks down; use a keyed effect/revision ledger.

### 16.4. Cross-Checking SQL and Java on Identical Inputs

| Check | PostgreSQL | Java 17 |
| --- | --- | --- |
| Expected | Manifest-driven `COUNT(*)` | `Metrics.expected` |
| Arrived | Canonical JOIN / `COUNT(event_id)` | `Metrics.arrived` |
| Customer NULL/blank | `IS NULL` / `BTRIM=''` | `missingCustomer` (space-only) |
| Status invalid | `NOT IN + IS NULL` | `validStatus` |
| PAID applicability | `CASE P/F/N/U` | P/F/N/U branches |
| Timeliness | Interval comparison | `Duration.compareTo` |
| Distinct bad rows | `COUNT FILTER(OR flags)` | `failures > 0` |
| Rule fail instances | Sum boolean casts | Sum four boolean indicators |
| Average lag | `SUM(lag)/COUNT(lag)` | `lagSecondsSum/(60×arrived)` |
| Exact VND sum | `NUMERIC` | `BigDecimal` |

Match event times, ingestion timestamps, sources, versions, normalization, and rounding rules. Never match only rounded ratios — `0.9167` can emerge coincidentally from a wrong scope. Reconcile numerators, denominators, key sets, and snapshot metadata.

### 16.5. Essential Property-Based Tests

**Property 1 — Delivery replay invariance:** adding `D12` matching `O04` leaves canonical metrics **unchanged** while incrementing raw delivery count by 1.

**Property 2 — Partition permutation invariance:** shuffling input order of the 11 canonical rows leaves `COUNT`/`SUM`/outcomes, max, and mean identical.

**Property 3 — Metric composition:** pooling additive states of `p0` and `p1` reproduces batch totals. **Never** assert global `p95` or `COUNT DISTINCT` equals sums of subgroup values.

**Property 4 — Missing source visibility:** dropping all raw `p1` rows leaves `p1 expected=6` and `missing=6` via manifest rather than collapsing `p1` to `expected=0`.

**Property 5 — Shared failure overlap:** `O10` has two `FAIL`s, giving 5 distinct bad rows vs 6 fail instances; tests summing per-rule counts to get unique bad records must fail.

**Property 6 — Unknown applicability:** `O11`'s unknown status puts `PAID` amount into `U`, never `N/A` or amount `FAIL`.

**Property 7 — Correction safety:** revision `n+1` updates current amount/flags without bumping distinct arrived count, keeping deltas and sums accurate.

**Property 8 — Clock integrity:** anomalous `ingested_at < event_at` triggers an integrity check rather than silently scoring PASS.

**Property 9 — Empty denominator:** zero applicable `PAID` rows gives `NULL`/`NOT_ESTIMABLE`, never `100%`.

**Property 10 — Snapshot coherence:** a metric run transitions to `PUBLISHED` only when expected records, evidence, and versions are complete.

### 16.6. Arithmetic Self-Check Query

```sql
WITH metric AS (
    SELECT
        COUNT(*) AS n,
        COUNT(*) FILTER (
            WHERE customer_required_fail
        ) AS customer_f,
        COUNT(*) FILTER (
            WHERE NOT customer_required_fail
        ) AS customer_p,
        COUNT(*) FILTER (
            WHERE status_validity_fail
        ) AS status_f,
        COUNT(*) FILTER (
            WHERE NOT status_validity_fail
        ) AS status_p,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='P'
        ) AS amount_p,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='F'
        ) AS amount_f,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='N'
        ) AS amount_n,
        COUNT(*) FILTER (
            WHERE paid_amount_outcome='U'
        ) AS amount_u,
        COUNT(*) FILTER (
            WHERE timeliness_fail
        ) AS late,
        COUNT(*) FILTER (
            WHERE NOT timeliness_fail
        ) AS on_time
    FROM dq_perf.order_rule_evaluations
    WHERE tenant_id='T1'
      AND source_system='POS_A'
      AND batch_id='B-2026-12-10'
)
SELECT
    n,
    customer_p+customer_f=n AS customer_partition_ok,
    status_p+status_f=n AS status_partition_ok,
    amount_p+amount_f+amount_n+amount_u=n
        AS paid_rule_partition_ok,
    on_time+late=n AS timeliness_partition_ok
FROM metric;
```

Expect `n=11` and all four booleans **true**. These are **necessary arithmetic checks**, not proof of business truth — wrong rules can still be internally consistent. Pair with negative fixtures and independent truth/manifest reconciliation.

### 16.7. Ensuring Optimizations Catch Edge-Case Bugs

Include in automated regression suites:

| Input | Must verify |
| --- | --- |
| `customer_id=''` and SQL NULL | Track blank non-null vs SQL NULL separately; both fail required. |
| `status=NULL` / unknown code | Invalid status; amount applicability `U` lacking a contract exception. |
| `PAID` amount NULL/0/negative | Fails required-positive with specific reason codes. |
| Negative `REFUNDED` amount | Does not fail `PAID`-only rule; `REFUNDED` may have separate rules. |
| Arrival past due with sealed manifest | Preserves historical timeliness breach even after replay. |
| Duplicate delivery with same payload | One logical canonical effect; raw count rises. |
| Same source revision, differing payload hash | Conflict/quarantine, never pick arbitrarily. |
| New source revision correction | Retract/replace by source truth; bump snapshot version. |
| Entire expected partition absent | Retain expected group and missing-source metric. |
| Reference CDC unready | Emit `U`, never fabricate orphan failures. |
| Rule worker timeout | `MISSING_RESULT`, never map 0 failures to PASS. |
| Two tenants sharing `event_id` | Never deduplicate across tenants. |
| Single customer spanning partitions | Global `DISTINCT(customer)` ≠ sum of per-partition distincts. |

Keep these counterexamples in automated regression tests; verifying optimizations solely on happy paths hides metric degradation.

## 17. Operational Runbook for Multi-Metric Pipelines at Scale

### 17.1. Step A — Lock the Measurement Contract Before Optimizing

1. Define source, tenant, business window/batch, physical partition, grain, and key/version.
2. Verify sealed source manifests/keyspaces, expected counts, and due times.
3. Catalog rule IDs, applicability, P/F/U/N/A, and `MISSING`/`STALE` policies.
4. Document numerators, denominators, units, thresholds, and exclusions.
5. Pin external truth/reference snapshots, readiness, as-of times, and consumer contexts.
6. Fix `metric_definition_version` and `rule_set_version` before reporting.
7. Build negative fixtures catching commonly masked defects: missing source, duplicate replay, unknown status, nulls, lateness, overlapping failures.

**Output:** a versioned metric contract reviewable by data owners, not unexplained SQL.

### 17.2. Step B — Prepare Safe Canonical Input

1. Ingest raw deliveries scoped strictly to tenant/source/batch.
2. Catch payload variants sharing the same `(logical_key, source_revision)`.
3. Separate transport retries from legitimate source corrections while keeping raw audits.
4. Pick authoritative revisions by policy — never resolve conflicts with arbitrary `MIN`/`MAX` amounts.
5. Verify current canonical key uniqueness.
6. Two-way join against the expected manifest to spot missing, unexpected, or mis-partitioned keys.
7. Confirm source/reference/window readiness before ever issuing PASS.

**Output:** a provenance-backed canonical snapshot over a verified population free of business-event duplicates.

### 17.3. Step C — Combine Per-Row Metrics Cleanly

1. Compute shared normalized flags once: blank checks, status applicability, amount outcome, arrival lag.
2. Use `FILTER` for conditional counts/sums and `CASE` for mutually exclusive buckets.
3. Compute **row-level `OR`** for distinct defective records and **`SUM` of flags** for rule FAIL instances.
4. Apply `GROUPING SETS` for partition/batch views when faster than separate queries.
5. When measuring against expected population, `LEFT JOIN` from the manifest so zero-arrival partitions never disappear.
6. Retain `SUM` + `COUNT` for `AVG`; never average rates/ratios across unequal denominators.
7. Publish numerators, denominators, sample sizes, U/N/A/M counts, and measurement states.

**Output:** a unified metric run snapshot reconcilable against independent source controls.

### 17.4. Step D — Benchmark Rigorously

Test on an approved environment using identical snapshots and representative scale:

```text
Baseline: separate scans, same snapshot and metrics
Combined: conditional FILTER aggregates
Combined + grouping sets: partition and batch totals
Manifest-driven: expected-vs-arrived one joined aggregate
Optional: precomputed canonical snapshot
```

Capture `EXPLAIN (ANALYZE, BUFFERS)`, CPU, I/O, temp spills, peak memory, rows processed, and result parity. Measure across volumes, skews, concurrency, and repeated trials. Never claim "10× faster" without matched measurements.

### 17.5. Step E — Seal Outputs and Gate Publishing

1. Assert arithmetic invariants and source manifest coverage.
2. Reconcile external truths/references, actual decision inventories, and evidence signatures.
3. Verify all expected metric groups and metric IDs were produced.
4. When P/F/U/N/A/M violate gates, publish `PROVISIONAL`/`INSUFFICIENT_DATA` or HOLD per policy instead of faking PASS.
5. Persist immutable metric snapshots, revisions, and run manifests atomically.
6. Emit outbox events and verify consumers adopt matching versions.
7. Retain source/metric lineage for replays and restatements after corrections.

**Output:** consumers observe one atomic versioned snapshot, never torn revisions.

### 17.6. Step F — Monitor the Measurement System Itself

Configure alerts for:

- `expected_source_windows_not_accounted` — missing manifests or partitions.
- `expected_rule_instances_missing` — worker/collector failures.
- `metric_run_not_sealed_by_deadline` — incomplete runs.
- `metric_run_age_seconds` — stale dashboards.
- `canonical_revision_conflicts` — same key/revision payload collisions.
- `unexpected_source_keys` — arrivals outside the manifest.
- `metric_reconciliation_mismatches` — SQL/Java/source divergence.
- `aggregate_temp_spill_bytes` / memory pressure — scaling bottlenecks.
- `worker_retry_duplicate_effects` — broken idempotency.
- `backfill_revision_backlog` — uncomputed historical corrections.

**Independent heartbeats and expected-window inventories** are vital: a dead pipeline stops emitting both errors and its own heartbeats. Use an external scheduler/inventory to flag silent absences.

### 17.7. Step G — Handle Corrections and Revalidation

When `O05` corrects or `O12` arrives late:

1. Never delete historical metric snapshots.
2. Pin corrected source revision/manifest and window.
3. Re-run canonicalization and check conflicts/replays.
4. Apply deltas/retractions or rebuild metrics under the same contract version.
5. Re-verify expected/applicable denominators and historical timeliness.
6. Emit `metric_revision + 1` with evidence and rationale.
7. Confirm consumer adoption and reconciliation while keeping past SLA breach records.
8. Watch for regressions or recurring upstream issues.

### 17.8. Step H — Report Performance Alongside Quality

A strong summary covers:

```text
Input shape:
  source/tenant/partition/window counts,
  expected source keys, canonical rows, delivery retries

Correctness:
  invariant checks, missing/U/N/A/M states,
  source truth and consumer reconciliation,
  aggregate error budget, metric revisions

Performance:
  rows/sec, CPU, reads, temp spill,
  p50/p95 execution, memory peak,
  concurrency, cache regime, indexes

Operational risk:
  missing metric runs, overdue windows,
  source/reference readiness, replay conflicts,
  root-cause action owners and SLA
```

Never boast about record speed if the job skipped hard rules or missed absent sources. **Measurement integrity** validates any claimed speedup.

## 18. Anti-Patterns and Counterexamples

| Mistake | Why it is dangerous | How to fix it |
| --- | --- | --- |
| Running `K` separate `COUNT(*)` queries unmeasured | Re-reads batches redundantly | Consolidate with conditional aggregates; benchmark identical inputs |
| Claiming `GROUPING SETS` always does one disk scan | Planner may sort, hash, spill, or materialize | Inspect actual execution plans and `BUFFERS` |
| Putting `status='PAID'` in base `WHERE` on multi-rule dashboards | Hides other statuses and skews denominators | Put source scope in `WHERE`; per-metric logic in `FILTER` |
| Aggregating raw deliveries directly | Duplicate `D12` inflates business counts and amounts | Deduplicate with source revision guards first |
| Deleting `D12` from raw to remove duplicates | Destroys forensic transport audit | Preserve raw; separate canonical current view |
| Using raw `COUNT` as expected count | Totally absent `O12` vanishes silently | Reconcile independent verified manifests |
| Computing on-time over arrived rows and calling the whole source timely | Missing and unarrived data escape the rate | Track `on-time/expected` and `on-time/arrived` separately |
| Writing `status NOT IN (...)` without `IS NULL` | SQL UNKNOWN lets NULLs pass | Pair explicitly with `IS NULL` |
| Relying on `BTRIM` without Unicode policy | SQL and Java diverge on Unicode spaces | Version normalization and run conformance tests |
| `SUM(CASE WHEN p THEN 1 END)` on empty scope | Returns NULL instead of 0 | Manage empty populations explicitly |
| Dividing PASS by total rows instead of applicable rows | `N/A`/`U` distorts pass rates | Compute `P/(P+F)` and report `N/A`/`U`/`M` separately |
| Classifying invalid status `O11` as `PAID` amount `N/A` | No basis to determine applicability | Track `U` separately from status validity `FAIL` |
| Calling 6 rule FAILs "6 bad records" | `O10` hits two rules | OR rule flags per record before counting |
| Adding per-partition `COUNT DISTINCT(customer)` | Customers spanning partitions double-count | Global exact distinct or mergeable bounded-error sketches |
| Taking unweighted mean of partition means | Sample sizes differ across partitions | Pool `SUM` and `COUNT` before dividing |
| Checking `SUM(amount)` alone for accuracy | No truth source; offsetting errors cancel out | Row-level truth, currency, and version reconciliation |
| Plotting 100% pass rate from surviving workers | Masks `MISSING`/`STALE` worker dropouts | Track expected rule inventory and collector health |
| Putting `event_id`/`customer_id` into metric labels | Cardinality explosion and PII leakage | Keep dashboard labels bounded; restrict drill-down ledgers |
| `COALESCE(SUM, 0)` on missing sources | Misleads unknown revenue as confirmed 0 | Expose measurement/source states and denominators |
| Slapping `MATERIALIZED` on every CTE | Blocks pushdown and spikes temp I/O | Test actual plans and reuse needs |
| Indexing every rule predicate | Slows writes and bloats storage | Match indexes to real workload access paths |
| Measuring SQL runtime while skipping dedup/refresh | Hides true end-to-end cost | Track end-to-end cost and source-to-metric lag |
| Streaming additions without retractions on corrections | Stale failures persist and sums double | Use version-aware deltas/compensation or rebuilds |
| Substituting watermarks for expected manifests | Silent source stalls look normal | Enforce independent expected-key/source readiness |
| Un-idempotent writer retries | Inflates metrics on duplicate writes | Scoped idempotency keys and transactional commits |
| Overwriting historical snapshots on late arrivals | Erases historical SLA breaches | Append metric revisions with full audit |
| Using approximate DISTINCT for hard uniqueness gates | Unapproved false negatives | Enforce exact gates on critical keys; sketches are advisory |
| Marking everything PASS upon query completion | Computed metrics ≠ healthy data | Separate `measurement_state` from `dq_outcome` |
| Benchmarking different snapshots | Conflates data drift with optimizer speedup | Pin source, rule, and reference versions |

### 18.1. When One Scan Might Be Slower Than Separate Queries

If each metric scans **one highly selective column** supported by columnar projection or covering indexes, a single wide query touching many columns can consume more I/O and CPU than targeted index scans. Likewise, bundling expensive regexes or massive reference joins into one query can bottleneck parallelism. Better pattern:

1. Fuse **low-cost additive metrics** into one shared pass.
2. Isolate **expensive semantic/reference joins** into cached, versioned stages.
3. Pin a shared snapshot/manifest so outputs reconcile cleanly.
4. Use incremental materialization when serving many downstream consumers.
5. Benchmark throughput, latency, accuracy parity, and contention.

**"One pass" is a design hypothesis to benchmark**, not a dogma regardless of workload.

### 18.2. When Approximate Metrics Still Make Sense

Approximate cardinality/quantiles trim memory and cost for billion-row profiling when publishing:

```text
algorithm and parameters
error/confidence assumptions
sample or sketch merge policy
scope / as-of / version
whether metric is exploratory or hard control
```

Use sketches to spot *distinct-customer swings*, then trigger exact verification on suspect partitions — never substitute estimates for mandatory uniqueness gates.

### 18.3. When "One Read" Still Lacks Source Evidence

A pipeline holding raw rows and rule flags yet lacking **expected manifests, truth sources, or collector checkpoints** cannot prove completeness, accuracy, or recovery. The fix isn't "run another `COUNT(*)`" — it's ingesting missing evidence streams and emitting `INSUFFICIENT_DATA`. In DATA_QUALITY performance engineering, **optimize over the true population**, not merely SQL runtime.

## 19. Practice Exercises with Answers

### Exercise 1 — Three Distinct Denominators

Manifest expects 12 logical events; canonical received 11. Among those 11, 6 are valid applicable `PAID` rows, and 5 pass `PAID` amount positivity.

**Task:** calculate arrival coverage, customer-required PASS rate (9 PASS), and `PAID` amount pass rate.

**Answer:**

```text
source arrival = 11/12 ≈ 91.67%
customer required = 9/11 ≈ 81.82%
PAID amount among applicable = 5/6 ≈ 83.33%
```

Never use 12 raw deliveries as denominator (a duplicate delivery is not a new logical event), and keep `N/A`/`U` out of the `P/(P+F)` denominator.

### Exercise 2 — Counting Raw, Canonical, and Missing Source

Raw has `D01..D11` plus `D12` repeating `O04`; manifest lists `O01..O12`, missing `O12` in raw.

**Answer:** raw deliveries = 12, canonical logical events = 11, extra delivery = 1, expected source records = 12, missing expected = 1 (`O12`). `12 raw deliveries = 12 expected` **does not** prove completeness because a duplicate masked the missing record.

### Exercise 3 — NULL vs Blank

`O03` has `customer_id=''`, `O10` has SQL NULL, and the remaining nine have valid IDs.

**Answer:** SQL NULL = 1, blank non-NULL = 1, total missing-customer FAIL = 2, PASS = 9:

```sql
SELECT
  COUNT(*) FILTER (WHERE customer_id IS NULL) AS sql_null,
  COUNT(*) FILTER (
      WHERE customer_id IS NOT NULL
        AND BTRIM(customer_id)=''
  ) AS blank_nonnull,
  COUNT(*) FILTER (
      WHERE customer_id IS NULL
         OR BTRIM(customer_id)=''
  ) AS missing_customer
FROM dq_perf.orders_canonical
WHERE batch_id='B-2026-12-10';
```

With multiple tenants/sources sharing batch names, add `tenant_id` and `source_system` filters as in the main queries.

### Exercise 4 — Conditional Status/Amount Rule

Valid statuses are `PAID, PENDING, CANCELLED, REFUNDED`; `O11` has `UNKNOWN_CODE`. `O05` has `PAID` amount `-20`.

**Answer:** status validity P=10, F=1; `PAID` amount P=5, F=1, N/A=4, U=1. `O11` gets applicability `U` (never `N/A`), `O05` fails positive amount, and `O06` (`REFUNDED`, `-30`) is outside the **`PAID`-only** rule.

### Exercise 5 — One Record Failing Two Rules

`O10` has SQL NULL customer and 35-minute arrival lag. Other defects: `O03` missing customer, `O05` negative `PAID` amount, `O09` late, `O11` invalid status.

**Answer:** 5 distinct defective logical records vs 6 rule FAIL instances. Count distinct records via `COUNT(*) FILTER (WHERE rule1_fail OR ... OR rule4_fail)` and fail instances by summing indicator flags without hiding either failure on `O10`.

### Exercise 6 — Canonical SUM vs Raw Delivery SUM

Canonical amounts: `100,200,150,80,-20,-30,70,90,50,60,120`; raw adds `D12` at 80.

**Answer:** canonical SUM = **870 VND**, raw delivery SUM = **950 VND**. The 80 gap stems from the fixture retry — never declare downstream marts "overcounted by 80" without verifying consumer effects. Canonical SUM is merely observed input volume, not ledger-verified accuracy.

### Exercise 7 — `PAID` Amount SUM

`PAID` events `O01, O02, O03, O04, O05, O09` carry `100, 200, 150, 80, -20, 50`.

**Answer:** `100 + 200 + 150 + 80 − 20 + 50 = 560 VND`. `SUM(amount_vnd) FILTER (WHERE status='PAID')` includes `O05` despite failing positivity; never drop failing rows silently from an observed total. Define a separate "accepted PAID revenue" metric if exclusion is desired.

### Exercise 8 — Partition vs Batch Mean Lag

`p0` has 6 records at 3 min; `p1` has 5 records at `3, 3, 21, 35, 3`.

**Answer:** `p0` mean = 3; `p1` mean = 13; full batch = `(6×3 + 5×13)/11 = 83/11 ≈ 7.5455 minutes`. Simple `(3+13)/2 = 8` ignores sample sizes; merge `SUM(lag)` and `COUNT(lag)`.

### Exercise 9 — On-Time Rate Across Two Denominators

Of 11 arrivals, 9 are on-time and 2 exceed 15 min. Manifest expects 12, with `O12` absent at cutoff.

**Answer:** `on_time_among_arrived = 9/11 ≈ 81.82%`, while `on_time_among_expected = 9/12 = 75%` once manifest and deadline seal. Never cite `81.82%` to claim the expected population met SLAs.

### Exercise 10 — Completely Absent Partition

A new batch expects `p0=6, p1=6`, yet raw has zero rows for `p1`.

**Answer:** raw-only queries **lose `p1` entirely**; manifest-driven `LEFT JOIN` still outputs `p1: expected=6, arrived=0, missing=6`. Classify delay/failure per manifest seal/cutoff rather than emitting 6 row-level validity failures when **zero rows existed to check**.

### Exercise 11 — Detecting Raw Hash Conflicts

A new `O04/source_revision=1` delivery brings a different payload hash than `D04`; `DISTINCT ON` still picks one arbitrary winner.

**Answer:** preflight with `GROUP BY tenant, source, batch, event_id, source_revision HAVING COUNT(DISTINCT payload_hash) > 1`, flag `SOURCE_VERSION_CONFLICT`, and quarantine rather than letting `DISTINCT ON` pick first arrival. Legitimate updates require revision-guard advancement and correction protocols.

### Exercise 12 — When `SUM(CASE)` Diverges from `COUNT FILTER`

Scope has 0 arrived rows. Compare:

```sql
COUNT(*) FILTER (WHERE status='PAID')
SUM(CASE WHEN status='PAID' THEN 1 ELSE 0 END)
```

**Answer:** first returns **`0`**, second returns **`NULL`** on zero rows. `COALESCE(SUM(...), 0)` yields a zero count, yet the pass **rate** stays `NULL`/`NOT_ESTIMABLE` when applicable denominator = 0 — never 100% PASS.

### Exercise 13 — Designing a Multi-Metric Query

Count arrived events, missing customers, invalid statuses, late arrivals, and `SUM(amount_vnd)` in one query over the canonical view.

**Suggested solution:**

```sql
SELECT
    COUNT(*) AS n,
    COUNT(*) FILTER (
        WHERE customer_required_fail
    ) AS customer_fail,
    COUNT(*) FILTER (
        WHERE status_validity_fail
    ) AS status_fail,
    COUNT(*) FILTER (
        WHERE timeliness_fail
    ) AS late,
    SUM(amount_vnd) AS observed_amount
FROM dq_perf.order_rule_evaluations
WHERE tenant_id='T1'
  AND source_system='POS_A'
  AND batch_id='B-2026-12-10';
```

Expected: `n=11, customer_fail=2, status_fail=1, late=2, observed_amount=870`. Never assert one disk scan without running `EXPLAIN`, since the underlying canonical view performs deduplication sorting.

### Exercise 14 — `GROUPING SETS` and Grain

Compute both `p0`/`p1` metrics and batch totals without sending three `SELECT` queries.

**Answer:** use `GROUP BY GROUPING SETS ((partition_key), ())` plus `GROUPING(partition_key)` to identify the grand total row. Additive counts and sums reconcile cleanly (`11 arrived, 2 customer fail, 1 invalid status, 870 VND`). Never average means unweighted or sum per-partition distinct customers.

### Exercise 15 — Why Adding More Indexes Can Slow Everything Down

A batch job scans most canonical rows to compute 25 metrics; an engineer builds 25 single-predicate indexes.

**Answer:** writes slow down, storage/cache bloat, and full-batch scans ignore those indexes anyway. Measure plans, selectivity, maintenance overhead, partition pruning, and spills — index core scope keys or materialize canonical snapshots rather than indexing every rule condition.

### Exercise 16 — Negative-to-Positive Amount Correction

`O05` (`PAID`, `-20`) authoritatively corrects to `+20`; all others stay fixed.

**Answer:** batch SUM shifts `870 → 910`; `PAID` SUM shifts `560 → 600`. `PAID` amount FAIL drops `1 → 0`, PASS rises `5 → 6`; canonical count stays 11, customer/status/late counts hold, bad rows fall `5 → 4`, fail instances `6 → 5`. Retract the old contribution before adding the new one instead of appending `+20` as a new event, and emit a new metric revision preserving old audit records.

### Exercise 17 — Faster Job With Degraded Measurement Coverage

Job A processes 10M canonical rows in 20s with 100% expected checks; Job B takes 8s yet skips 8% of mandatory rule instances due to worker timeouts.

**Answer:** never crown Job B "better" from runtime alone. Missing 8% of required rule coverage triggers `HOLD` or a measurement incident; compare full CPU/I/O/spills/cost, expected rule inventory, P/F/U/N/A/M states, source coverage, snapshot parity, and retries. Performance only counts alongside **correctness and evidence SLOs**.

### Exercise 18 — Multi-Metric Architecture for Large Batch/Stream Pipelines

A platform spans 200 sources, billions of daily events, expected manifests, CDC corrections, at-least-once brokers, reference snapshots, PostgreSQL, and stream consumers. Design a multi-metric pipeline avoiding dropped errors or inconsistent states.

**Verified design checklist:**

1. **Catalog:** versioned rules, dimensions, eligible populations, numerators/denominators/units, source/tenant/window grain.
2. **Expected inventory:** signed manifests/sequences/keyspaces independent of arrivals, paired with cutoff/watermark/correction rules.
3. **Canonical ingestion:** raw audit + logical key/source revision, same-revision conflict guard, idempotent current projection.
4. **Shared flags:** parse/normalize once per canonical row emitting P/F/U/N/A, while tracking `MISSING`/`STALE` in a collector ledger.
5. **Combined aggregates:** SQL `FILTER`/`CASE`, conditional counts, `SUM`/`COUNT`, `GROUPING SETS` on bounded dimensions; Java stateful accumulators in streaming.
6. **Proper denominators:** track expected source, arrived canonical, and applicable instances separately; preserve unknown/not-applicable status.
7. **References/truth:** pinned as-of snapshots and readiness checks; never deduce accuracy solely from format checks.
8. **State:** additive sums/counts, specialized distinct/quantile handling, versioned late/retraction/CDC transitions.
9. **Performance:** partition pruning, projection, targeted indexes, skew mitigation, memory/spill guards, `EXPLAIN (ANALYZE, BUFFERS)`, fair benchmarks.
10. **Outputs:** atomic metric run manifests, expected metric inventories, idempotency keys, revisions, ACL/retention-bound evidence, provisional vs verified gates.
11. **Reconciliation:** two-way key diffs, source totals, P/F/U/N/A/M accounting, SQL-vs-Java and property-test invariants.
12. **Monitoring:** external heartbeats, missing sources/checks/results, stale metrics, duplicate effects, backfill queues, consumer version lag.
13. **Governance:** data-owner sign-offs, completeness/accuracy SLOs, containment, incident/RCA links, preserved SLA history.
14. **Safety:** keep PII off metric labels; prohibit unapproved approximate sketches on hard gates.

**Message:** optimization succeeds when **multiple metrics stay synchronized over trusted data, exact denominators, and explicit versions** — never when fast queries drop missing sources, double-count retries, or disguise unverified states as PASS.

## 20. Implementation Checklist and Summary

### 20.1. Correct Scope, Grain, and Denominators

- [ ] Tenant, source, batch, window, partition, source revision, and business grain defined.
- [ ] Expected source keys or verified count/sequence manifests independent of observed data.
- [ ] Raw transport deliveries separated from canonical logical events and consumer business effects.
- [ ] Same-revision payload conflicts caught and quarantined, never resolved by picking arbitrary first rows.
- [ ] Canonical event keys namespaced by tenant/source, avoiding cross-tenant collisions.
- [ ] Source arrival completeness divides by expected logical records, not raw deliveries.
- [ ] Required-field validity divides by canonical arrived/applicable records.
- [ ] Conditional rule pass rates use `P/(P+F)` over applicable records, excluding `U` and `N/A`.
- [ ] Missing sources distinguished cleanly from row-level `F` and worker `MISSING_RESULT`.
- [ ] Source, reference, rule, and metric-definition versions, business as-of, and report cutoffs pinned.
- [ ] Expected zero-arrival partitions preserved rather than dropped silently.
- [ ] Two-way anti-joins check missing keys, unexpected keys, and partition mismatches.

### 20.2. Combining Metrics Without Corrupting Results

- [ ] Common source scopes placed in `WHERE`; per-metric conditions placed in `FILTER`/`CASE`.
- [ ] Explicit `IS NULL` paired with `NOT IN` / comparisons to guard SQL UNKNOWN.
- [ ] Customer NULL and non-null blanks separated when profiling.
- [ ] SQL/Java normalization rules aligned and conformance-tested for Unicode where needed.
- [ ] Unknown status puts dependent conditional rules into `U`, never fake `N/A`.
- [ ] Distinct defective rows counted via per-row `OR`; rule FAIL instances counted separately.
- [ ] `SUM`/`COUNT`/`AVG` handle empty inputs and zero denominators via `NOT_ESTIMABLE`.
- [ ] Monetary sums use `NUMERIC`/`BigDecimal` with versioned currency/unit/rounding policy.
- [ ] Observed totals never mislabeled as accuracy-verified without independent truth.
- [ ] `GROUPING SETS` use `GROUPING()` metadata to separate totals from genuine NULL keys.
- [ ] Never sum non-additive `DISTINCT` across overlapping partitions or average subgroup means/p95s unweighted.
- [ ] `LEFT JOIN` manifests before aggregating expected scopes without fanning out canonical rows.
- [ ] Publish numerators, denominators, and sample counts alongside computed ratios.
- [ ] Reconcile `P/F/U/N/A/M` against expected rule-instance inventories for authoritative DQ statuses.

### 20.3. Measurable Performance and Scalable Design

- [ ] Separate-scan baseline and combined query tested on identical snapshots and workloads.
- [ ] Audited `EXPLAIN (ANALYZE, BUFFERS)`, actual rows, CPU, memory, temp spills, joins, and scans.
- [ ] Never assert a single `SELECT` aggregate guarantees one physical disk scan unverified.
- [ ] Project required columns only; store heavy JSON/PII behind separate evidence ACLs.
- [ ] Scope predicates written cleanly to enable partition pruning and index scans where helpful.
- [ ] Avoid blindly indexing every rule predicate when full-batch scans outperform.
- [ ] Validate CTE `MATERIALIZED` vs inlining experimentally rather than guessing.
- [ ] Bound group cardinality; keep high-cardinality customer/event IDs off dashboard labels.
- [ ] Mitigate hot-key skew, concurrency contention, resource caps, and disk spills.
- [ ] Define explicit exact vs approximate policies for `COUNT DISTINCT` and quantiles.
- [ ] When using sketches, publish error bounds/compatibility and keep off hard gates.
- [ ] Benchmark across trials, cold/warm cache regimes, and skewed representative distributions.
- [ ] Include raw deduplication, canonical refresh, aggregation, persistence, and delivery in total cost.
- [ ] Ensure latency/throughput gains never drop expected source or rule coverage.

### 20.4. Batch, Stream, Corrections, and Metric Publication

- [ ] Batch expected manifests/watermarks verified; incomplete scopes marked `PROVISIONAL`/`U` per policy.
- [ ] Streams maintain stable keys, revisions, windows/watermarks, and late policies.
- [ ] Replays of identical logical revisions stay idempotent without inflating totals.
- [ ] Corrections (`n+1`) retract prior contributions or rebuild cleanly instead of adding revisions together.
- [ ] `MIN`/`MAX`, exact `DISTINCT`, and quantiles use state/rebuild strategies supporting retractions.
- [ ] Metric snapshots carry run IDs, definition/rule/source/reference versions, cutoffs, and revisions.
- [ ] Writers validate expected metric IDs/groups prior to sealing runs.
- [ ] Atomic run publication prevents consumers from reading mixed metric revisions.
- [ ] Transactional outboxes / consumer inboxes achieve **exactly-once effect** rather than promising network delivery.
- [ ] Historical source/timeliness SLA breaches stay preserved after late backfills finish.
- [ ] Consumers verify applied metric generations/versions consistently.
- [ ] External heartbeats / expected window monitors catch absent or stale metric runs.
- [ ] Evidence locators, hashes, permissions, retention, and audits follow policy without logging PII as labels.

### 20.5. Seven Essential Principles

1. **Optimize only after locking populations.** Expected source keys, canonical rows, and applicable checks have distinct denominators that cannot be swapped.
2. **One logical aggregation pass computes many metrics, yet rarely means one physical disk read.** Inspect plans, sorts, hashes, joins, memory, and I/O before claiming gains.
3. **Normalize and flag per row before accumulating.** `FILTER`/`CASE` eliminate repeated scans while preserving distinct defective records separately from violation counts.
4. **Absent data leaves no rows to scan.** Independent manifests and rule inventories uncover missing `O12` and `MISSING_RESULT`; never let silent failures masquerade as "100% PASS."
5. **Merge with mathematically valid combiners.** `COUNT`, `SUM`, and `(SUM, COUNT)` for `AVG` compose cleanly; exact `DISTINCT`, post-delete `MIN`/`MAX`, `p95`, and reference accuracy require dedicated strategies.
6. **Version both batch and streaming outputs.** Retries, source corrections, late arrivals, and consumer ACKs alter numbers; safeguard idempotency, retractions, revisions, and historical evidence.
7. In **DATA_QUALITY**, pair profiling, checks across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, SQL/PostgreSQL, Java 17, expected manifests, and metric/evidence ledgers to run **faster while remaining accurate, reconcilable, and auditable**.
