# Pushing Quality Checks Down to Data Storage

## 1. The Problem: Accurate Checks Reading Far Too Much Data

A **DATA_QUALITY** pipeline must verify completeness, validity, accuracy, consistency, uniqueness, and timeliness. A naive implementation **reads every record** from storage into a Java application before filtering by date or tenant, deduplicating retries, and running rules. The logic works on small datasets, yet once sources scale to hundreds of millions of rows, **I/O, data transfer, CPU, memory, and completion time** escalate rapidly.

For example, suppose operations needs to check only **2026-12-09** data for **tenant A**:

```text
Unoptimized:
  read all 3 days + every tenant
  → ship all rows to the application
  → filter date/tenant
  → resolve logical events
  → compute null rates, validity, reconciliations

With pushdown:
  specify the source snapshot and target date/tenant
  → storage skips irrelevant partitions/row groups
  → process remaining rows under safe deduplication rules
  → transfer only required metrics/invalid evidence
  → reconcile independent coverage/manifest
```

**Predicate pushdown** moves eligible filter conditions down to the layer actually scanning data, rather than filtering after shipping everything to the application. **Projection pushdown** reads only needed columns. **Partial aggregation pushdown** computes intermediate totals close to storage. **Partition pruning** skips partitions unable to match filters; these mechanisms complement one another but are **not synonymous**.

**Core rule:** an optimization succeeds only if **DATA_QUALITY verdicts remain identical** for the same snapshot, scope, denominator, rule version, and evaluation semantics. Scanning less while dropping errors, corrupting denominators, or skipping source coverage is a **failure**, not a performance win.

### 1.1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **pre-read filtering (pushdown)** from post-read filtering; recognize partition pruning, data skipping, projection, and partial aggregates.
2. Determine which checks should run close to storage in SQL and which still require Java, domain services, or reference snapshots.
3. Write **SARGable** queries enforcing proper timestamps, tenants, partitions, null semantics, and denominators.
4. Analyze how deduplication, late corrections, join cardinality, and filter ordering impact rule correctness.
5. Compute control numbers on a fixed dataset of **14 physical receipts / 12 logical events**, including two redelivery receipts, three daily partitions, and two tenants.
6. Compare the scan path **14 → 6 physical rows** from single-day pruning, **6 → 4 matching physical rows** for tenant A, and **3 logical evaluations** — without equating matched row count to physical bytes actually read.
7. Practice PostgreSQL `VALUES` / `GROUP BY FILTER` and Java 17 to preserve exact parity between baseline and optimized plans.
8. Inspect `EXPLAIN (ANALYZE, BUFFERS)`, design fair benchmarks, monitor source/evaluation coverage, and prevent optimizations from corrupting data verdicts.

### 1.2. Performance Metrics Differ from Quality Metrics

| Group | Metric | Question answered |
|---|---|---|
| **Performance** | Physical bytes/rows read, partitions scanned, elapsed time, CPU, network traffic | How many resources did executing the check consume? |
| **Rule outcomes** | `invalid_n, assessed_n, pass_n, fail_n`, reason codes | Does the data satisfy the rule? |
| **Coverage** | Expected/observed/evaluated logical records and windows | Was any data dropped or did any rule fail to execute? |
| **Identity** | Verified duplicate receipts, identity conflicts, event revisions | Which deliveries map to the same logical event? |
| **Reproducibility** | Snapshot, rule/code version, reference cutoff, query plan version | Are two benchmarks measuring the exact same problem? |

If bytes scanned drop by 80% while `assessed_n` drops because a filter accidentally omitted invalid rows, **never** claim the rule became more efficient overall. Maintain two verification tracks: **performance counters** and a **quality equivalence oracle**.

## 2. What Does Pushing Checks Down to Storage Mean?

### 2.1. Four Typical Layers

```mermaid
flowchart LR
    A["Source manifest + snapshot"]
    B["Storage: partitions, indexes, row groups"]
    C["Query engine: filters, joins, aggregates"]
    D["Rule engine: SQL/Java semantics"]
    E["DQ ledger: outcomes, coverage, evidence"]
    A --> B
    B --> C
    C --> D
    D --> E
    A --> E
```

Being able to **push down one predicate** does not mean the entire rule runs inside storage. Some engines push predicates or aggregates down to storage connectors, yet you must inspect the **physical plan** to confirm it happened and stays safe for schemas and semantics.

### 2.2. Partition Pruning

Suppose a store partitions data by `business_day`:

```text
orders/business_day=2026-12-08/part-...
orders/business_day=2026-12-09/part-...
orders/business_day=2026-12-10/part-...
```

If a query filters `WHERE business_day=DATE '2026-12-09'` and the engine understands partition metadata, it can open only the December 9 partition. Without a partition filter, the engine may inspect every day; wrapping the column in a function (such as `DATE(event_ts)`) makes pruning depend on engine support, partition expressions, and optimizer rewrites.

**Limitation:** partition pruning only skips mismatched partitions via metadata. How many row groups must still be read inside a selected partition depends separately on **data skipping, indexes, and projection**.

### 2.3. Predicate Pushdown, Indexes, and Row-Group Skipping

The predicate `tenant_id='A'` can execute at three layers:

1. **After reading** the entire Dec 09 partition (application-side filter): still physically reads all six receipts for that day.
2. **Inside the query engine after storage reads:** reduces rows passed to downstream operators, though physical I/O may still equal six.
3. **At the storage connector/index/row group:** if metadata, ordering, indexes, or clustering isolate tenant A vs B, storage can skip bytes/blocks containing only tenant B.

Never assume "only four receipts match tenant A, so storage read only four receipts" without physical-plan proof. A Parquet row group mixing A and B may still require reading pages/blocks for certain columns; an SQL B-tree supports lookups, yet the optimizer will not always choose an index scan.

### 2.4. Projection Pushdown

A rule needing `event_id, tenant_id, business_day, customer_id, quantity, unit_price, declared_total` should not pull huge payloads packed with addresses, notes, attachments, or raw PII.

```sql
SELECT
  event_id,tenant_id,business_day,
  customer_id,quantity,unit_price,declared_total
FROM dq_raw_order_receipts
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A';
```

With columnar storage and connector support, the engine reads only requested columns. However, row-oriented stores still read full data pages containing entire rows; **number of columns in `SELECT` does not equal physical bytes saved**. Verify via physical counters rather than guessing.

### 2.5. Partial Aggregation Pushdown

A distributed store can aggregate per shard:

```text
shard 1: assessed_n=100, invalid_n=9
shard 2: assessed_n=200, invalid_n=31
combined: assessed_n=300, invalid_n=40
invalid_rate=40/300=13.33...%
```

**Correct:** combine the two **counts** before dividing. **Wrong:** simply average the two rates `9%` and `15.5%` to `12.25%`, which ignores denominators. Similarly, never sum local `COUNT(DISTINCT business_key)` values across shards if the same key can appear in multiple shards; require global distinct aggregation or a disjoint partition-key contract.

### 2.6. Data-Skipping Metadata Cannot Replace Rule Evaluation

Object storage tracks **min/max, null counts, row counts, dictionaries, and Bloom filters** per row group or file. These statistics help **skip irrelevant regions**, yet cannot prove:

- Referential integrity against an external customer catalog at the pinned snapshot/as-of.
- Accuracy relative to a versioned source of truth.
- Dataset-wide uniqueness when keys span multiple partitions.
- Completeness against an independent expected manifest (especially when entire partitions fail to arrive).
- Java UDF expressions, regex/collations, and nested fields whose semantics differ from SQL.

If statistics are missing, stale, lossy, or lagging behind deletes/updates, fall back to scanning and full verification. Use **approximate distinct counts or sampling** for trend alerts where contractually permitted, never silently replacing **exact critical release gates**.

## 3. Safety Conditions for Moving Checks Close to Data

### 3.1. Scope Filtering vs Rule-Outcome Filtering Are Different Operations

For the question "missing customer ID rate for tenant A on Dec 09," the predicates:

```sql
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
```

define the **target population under inspection**. They can usually be pushed down safely when they reference **stable, verified identity attributes**.

In contrast:

```sql
WHERE customer_id IS NOT NULL
```

must **never** run before computing the missing-customer rate, because it **eliminates the exact defective records being measured**. Evaluating only "valid" records shrinks the denominator and reports false greens. Keep `assessed_n` across all eligible records and count `invalid_n` conditionally.

### 3.2. Checks Well Suited to SQL Pushdown

| Check type | Near-storage execution example | Required conditions |
|---|---|---|
| Completeness | `COUNT(*) FILTER (WHERE customer_id IS NULL)` | Population and coverage clearly defined. |
| Validity | `COUNT(*) FILTER (WHERE quantity<=0)` | Explicit numeric type, null policy, and units. |
| Cross-field consistency | `quantity*unit_price IS DISTINCT FROM declared_total` | Decimal precision and versioned business rule. |
| Uniqueness | `GROUP BY tenant_id,order_id HAVING COUNT(*)>1` | Transport retries deduplicated; scope and revisions clear. |
| Timeliness | `received_at-event_time > SLA` | Clear timezone, watermarks, source completeness, clock semantics. |
| Source coverage | Anti-join expected manifest vs observed events | Independent expected source at identical cutoff. |
| Aggregate reconciliation | `SUM(amount)` against expected control total | Matching grain, currency, snapshot, inclusion policy. |

**Not everything written in SQL automatically pushes down to storage.** SQL may execute in an application DB or distributed coordinator while the connector still fetches rows. Verify via execution plans and scan counters before claiming pushdown.

### 3.3. Checks Commonly Needing a Two-Tier Approach

| Rule | What pushes down? | What stays outside? |
|---|---|---|
| Customer reference lookup | Date/tenant filters, key/column selection, possibly colocated equi-join. | Reference authority, as-of, completeness, temporal validity. |
| Fuzzy entity matching | Pre-filtering candidate pairs via blocking keys/ranges. | Scoring, cluster dedup semantics, human adjudication. |
| Cross-source accuracy | Per-source aggregates/counts and projected columns. | Cross-system comparison and snapshot alignment. |
| Streaming lateness | Time-range scans, watermark indexes, local counts. | Event-time finality, out-of-order corrections/retractions. |
| Complex Java validation | SQL preflight type/required checks, pruned row extraction. | Domain Java UDFs whose semantics have no exact SQL equivalent. |
| Missing source partitions | Reading manifests/metadata before scans. | Missing partitions cannot be detected from surviving rows alone. |

Never "optimize" by translating a Java rule into an **inequivalent** SQL regex and declaring parity. Test edge cases: NULLs, empty strings, Unicode, timezones, rounding, nested arrays, duplicate keys, and schema evolution.

### 3.4. One Rule Often Spans Multiple Execution Tiers

```mermaid
flowchart TB
    A["Expected manifest / snapshot contract"]
    B["Storage pruning: date, tenant, needed columns"]
    C["Canonical event identity & revision"]
    D["SQL aggregate: assessed, missing, invalid, sum"]
    E["Java/Domain check: specialized semantics"]
    F{"Quality gate + coverage"}
    G["PASS / FAIL / NOT_EVALUATED + evidence"]
    A --> F
    B --> C --> D --> F
    C --> E --> F
    F --> G
```

**Never let a successful SQL execution mark PASS when the expected source manifest has not arrived or the reference snapshot is unavailable.** Check optimization typically produces a **hybrid plan**, not pushing every rule into a single `WHERE` clause.

## 4. Verification Dataset: 14 Receipts, 12 Logical Events, Three Days, and Two Tenants

To compare baseline against pushdown, we use a **purely synthetic** dataset containing no real user PII or live money. Each logical event represents an order record for a day; `event_id` is stable and `event_version='v1'` across all rows. `business_day` is a contract-normalized business date (not arbitrarily `DATE(ingested_at)`).

### 4.1. Twelve Base Logical Events

| Event | Business day | Tenant | Order ID | Customer | Qty | Unit price | Declared total | Data finding |
|---|---|---|---|---|---:|---:|---:|---|
| E01 | 2026-12-08 | A | O-101 | C-01 | 2 | 50 | 100 | Valid. |
| E02 | 2026-12-08 | A | O-102 | **NULL** | 1 | 80 | 80 | Missing customer. |
| E03 | 2026-12-08 | B | O-201 | C-07 | 1 | 20 | 20 | Valid. |
| E04 | 2026-12-08 | A | O-103 | C-03 | **0** | 90 | 0 | Non-positive quantity. |
| E05 | **2026-12-09** | **A** | O-104 | C-04 | 2 | 50 | 100 | Valid. |
| E06 | **2026-12-09** | **A** | O-105 | **NULL** | 1 | 70 | 70 | Missing customer. |
| E07 | **2026-12-09** | **A** | O-106 | C-06 | 3 | 40 | 120 | Valid. |
| E08 | 2026-12-09 | B | O-202 | C-08 | 2 | 60 | 120 | Valid, different tenant. |
| E09 | 2026-12-10 | A | O-107 | C-07 | 1 | 150 | 150 | Valid. |
| E10 | 2026-12-10 | A | O-108 | C-08 | 1 | 100 | **90** | Declared amount mismatch (expected 100). |
| E11 | 2026-12-10 | B | O-203 | **NULL** | 1 | 35 | 35 | Missing customer. |
| E12 | 2026-12-10 | B | O-204 | C-09 | 1 | 65 | 65 | Valid. |

Two transport retries share **identical ID/version/payload**:

```text
receipt-13 = verified redelivery of E05/v1
receipt-14 = verified redelivery of E08/v1
```

Therefore:

\[
\begin{aligned}
\mathrm{PhysicalReceipts}&=12+2=14,\\
\mathrm{DistinctLogicalEvents}&=12,\\
\mathrm{VerifiedRedeliverySurplus}&=2,\\
\mathrm{IdentityConflicts}&=0.
\end{aligned}
\]

**Redelivered receipts are not two new orders.** Having the same `event_id/version` with a differing payload is an **identity conflict**, not an exact retry safe to drop. In production, scope event identity by source/tenant/version; `event_id` is globally unique here strictly by fixture design.

### 4.2. Three Partitions and Physical Receipt Counts

| Partition `business_day` | Distinct logical events | Original receipts | Retry receipts | Physical receipts |
|---|---:|---:|---:|---:|
| 2026-12-08 | 4 | 4 | 0 | **4** |
| **2026-12-09** | **4** | 4 | 2 | **6** |
| 2026-12-10 | 4 | 4 | 0 | **4** |
| **All** | **12** | **12** | **2** | **14** |

Target scope for checks in this lesson:

```text
environment=training
business_day=2026-12-09
tenant_id=A
source=synthetic-order-events
rule_version=v1
manifest=final for all required logical events at cutoff
```

Within this scope:

| Tier | Row count | Explanation |
|---|---:|---|
| Total physical receipts in storage | **14** | Three days, two tenants. |
| Physical receipts remaining after day pruning | **6** | Dec 09 partition, covering E05–E08 and both retries. |
| Receipts **matching tenant A** on Dec 09 | **4** | E05, E06, E07, and retry of E05. |
| Canonical logical evaluations to score | **3** | E05, E06, E07 after verified deduplication. |
| Missing-customer logical evaluations | **1** | E06. |
| Valid-customer logical evaluations | **2** | E05, E07. |
| Invalid quantity / amount mismatch in scope | **0 / 0** | Unaffected by out-of-scope E04/E10. |
| SUM declared amount in scope | **290** | 100 + 70 + 120, without double-counting E05 retry. |

**The missing-customer rate denominator is 3**, so:

\[
\mathrm{MissingCustomerRate}
=\frac{1}{3}=33.33\ldots\%.
\]

Filtering `customer_id IS NOT NULL` **before** evaluation leaves two rows and could report **0/2 = 0%**: a **wrong verdict**, not a safe pushdown. Summing raw receipts before deduplicating yields `SUM = 390` because E05's 100 gets counted twice.

### 4.3. Numbers That Must Not Be Over-Interpreted

To illustrate cost, assume **each physical receipt occupies exactly 1 KiB to read from storage** in an uncompressed layout without caching or metadata overhead:

```text
Baseline scan all three partitions: 14 KiB
Partition-pruned day09 scan:         6 KiB
Physical scan reduction:            8 KiB = 57.142...%
Scan ratio optimized/baseline:      6/14 = 42.857...%
```

This is a **mathematical assumption of the model**, not a real benchmark. With row-group compression, indexes, data pages, and caching, actual bytes differ substantially. Filtering by tenant cuts **6 → 4 matching receipts**, yet **does not automatically cut physical bytes from 6 KiB to 4 KiB**; real indexing, clustering, or page-skipping is needed for that claim.

All windows in the base dataset assume complete expected manifests and an identical snapshot. If the manifest expects `E13` yet storage lacks it, both baseline and pushdown miss it identically; **parity between two queries never proves source completeness**.

## 5. PostgreSQL: Baseline vs Pushdown Plan for the Same Rule

### 5.1. Separating Correctness Verification from I/O Benchmarking

The first SQL query below is a **self-contained fixture** holding synthetic rows in `VALUES` and running two paths over identical inputs:

- **Baseline:** canonicalize all 14 receipts first, then filter to Dec 09 / tenant A.
- **Scoped plan:** select Dec 09 / tenant A receipts first before canonicalizing within scope, relying on the invariant of **immutable partition/tenant per logical event/version**.

Both paths must match on **event ID set, denominator, defect counts, and monetary sum**. However, the PostgreSQL optimizer may **rewrite or inline CTEs**, so running on `VALUES` is **not a trustworthy physical-scan benchmark**. Section 8 shows how to inspect physical plans on **actual partitioned and indexed tables**.

### 5.2. Complete Cross-Check Query on the Golden Fixture

```sql
WITH
raw_events(
    event_id,business_day,tenant_id,order_id,
    customer_id,quantity,unit_price,declared_total,event_version
) AS (
    VALUES
      ('E01'::text,DATE '2026-12-08','A'::text,
       'O-101'::text,'C-01'::text,2::integer,
       50::numeric,100::numeric,'v1'::text),
      ('E02',DATE '2026-12-08','A',
       'O-102',NULL::text,1,80,80,'v1'),
      ('E03',DATE '2026-12-08','B',
       'O-201','C-07',1,20,20,'v1'),
      ('E04',DATE '2026-12-08','A',
       'O-103','C-03',0,90,0,'v1'),
      ('E05',DATE '2026-12-09','A',
       'O-104','C-04',2,50,100,'v1'),
      ('E06',DATE '2026-12-09','A',
       'O-105',NULL,1,70,70,'v1'),
      ('E07',DATE '2026-12-09','A',
       'O-106','C-06',3,40,120,'v1'),
      ('E08',DATE '2026-12-09','B',
       'O-202','C-08',2,60,120,'v1'),
      ('E09',DATE '2026-12-10','A',
       'O-107','C-07',1,150,150,'v1'),
      ('E10',DATE '2026-12-10','A',
       'O-108','C-08',1,100,90,'v1'),
      ('E11',DATE '2026-12-10','B',
       'O-203',NULL,1,35,35,'v1'),
      ('E12',DATE '2026-12-10','B',
       'O-204','C-09',1,65,65,'v1')
),
raw_receipts AS (
    SELECT
      'original-' || event_id AS receipt_id,
      e.*
    FROM raw_events AS e
    UNION ALL
    SELECT
      'redelivery-' || event_id AS receipt_id,
      e.*
    FROM raw_events AS e
    WHERE event_id IN ('E05','E08')
),
all_identity AS (
    SELECT
      event_id,
      COUNT(*) AS physical_receipts,
      COUNT(DISTINCT ROW(
        business_day,tenant_id,order_id,
        customer_id,quantity,unit_price,
        declared_total,event_version
      )) AS payload_variants
    FROM raw_receipts
    GROUP BY event_id
),
all_canonical AS (
    SELECT DISTINCT ON (r.event_id) r.*
    FROM raw_receipts AS r
    JOIN all_identity AS p USING(event_id)
    WHERE p.payload_variants=1
    ORDER BY r.event_id,r.receipt_id
),
baseline_scoped AS (
    SELECT *
    FROM all_canonical
    WHERE business_day=DATE '2026-12-09'
      AND tenant_id='A'
),
day_receipts AS (
    SELECT *
    FROM raw_receipts
    WHERE business_day=DATE '2026-12-09'
),
tenant_receipts AS (
    SELECT *
    FROM day_receipts
    WHERE tenant_id='A'
),
scope_identity AS (
    SELECT
      event_id,
      COUNT(DISTINCT ROW(
        business_day,tenant_id,order_id,
        customer_id,quantity,unit_price,
        declared_total,event_version
      )) AS payload_variants
    FROM tenant_receipts
    GROUP BY event_id
),
pushed_scoped AS (
    SELECT DISTINCT ON (r.event_id) r.*
    FROM tenant_receipts AS r
    JOIN scope_identity AS p USING(event_id)
    WHERE p.payload_variants=1
    ORDER BY r.event_id,r.receipt_id
),
baseline_metrics AS (
    SELECT
      COUNT(*)::bigint AS assessed_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS missing_customer_n,
      COUNT(*) FILTER (
        WHERE quantity IS NULL OR quantity<=0
      )::bigint AS invalid_quantity_n,
      COUNT(*) FILTER (
        WHERE declared_total IS DISTINCT FROM
              quantity::numeric*unit_price
      )::bigint AS amount_mismatch_n,
      COALESCE(SUM(declared_total),0::numeric)
        AS declared_total_sum,
      STRING_AGG(event_id,',' ORDER BY event_id)
        AS event_ids
    FROM baseline_scoped
),
pushed_metrics AS (
    SELECT
      COUNT(*)::bigint AS assessed_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS missing_customer_n,
      COUNT(*) FILTER (
        WHERE quantity IS NULL OR quantity<=0
      )::bigint AS invalid_quantity_n,
      COUNT(*) FILTER (
        WHERE declared_total IS DISTINCT FROM
              quantity::numeric*unit_price
      )::bigint AS amount_mismatch_n,
      COALESCE(SUM(declared_total),0::numeric)
        AS declared_total_sum,
      STRING_AGG(event_id,',' ORDER BY event_id)
        AS event_ids
    FROM pushed_scoped
)
SELECT
    (SELECT COUNT(*) FROM raw_receipts)
      AS all_physical_receipts,
    (SELECT COUNT(*) FROM day_receipts)
      AS day_physical_receipts,
    (SELECT COUNT(*) FROM tenant_receipts)
      AS scoped_physical_receipts,
    (SELECT COUNT(*) FROM all_canonical)
      AS all_canonical_events,
    (SELECT COALESCE(SUM(physical_receipts-1)
            FILTER (WHERE payload_variants=1),0::numeric)
     FROM all_identity) AS verified_retry_surplus,
    (SELECT COUNT(*) FROM all_identity
     WHERE payload_variants>1) AS identity_conflict_ids,
    b.assessed_n AS baseline_assessed,
    p.assessed_n AS pushed_assessed,
    b.missing_customer_n AS baseline_missing,
    p.missing_customer_n AS pushed_missing,
    b.invalid_quantity_n AS baseline_bad_qty,
    p.invalid_quantity_n AS pushed_bad_qty,
    b.amount_mismatch_n AS baseline_bad_amount,
    p.amount_mismatch_n AS pushed_bad_amount,
    b.declared_total_sum AS baseline_sum,
    p.declared_total_sum AS pushed_sum,
    b.event_ids AS baseline_ids,
    p.event_ids AS pushed_ids,
    (
      ROW(
        b.assessed_n,b.missing_customer_n,
        b.invalid_quantity_n,b.amount_mismatch_n,
        b.declared_total_sum,b.event_ids
      ) =
      ROW(
        p.assessed_n,p.missing_customer_n,
        p.invalid_quantity_n,p.amount_mismatch_n,
        p.declared_total_sum,p.event_ids
      )
    ) AS same_results
FROM baseline_metrics AS b
CROSS JOIN pushed_metrics AS p;
```

### 5.3. Expected Result

The query returns **one row**:

```text
all_physical_receipts=14
day_physical_receipts=6
scoped_physical_receipts=4
all_canonical_events=12
verified_retry_surplus=2
identity_conflict_ids=0

baseline_assessed=3
pushed_assessed=3
baseline_missing=1
pushed_missing=1
baseline_bad_qty=0
pushed_bad_qty=0
baseline_bad_amount=0
pushed_bad_amount=0
baseline_sum=290
pushed_sum=290
baseline_ids=E05,E06,E07
pushed_ids=E05,E06,E07
same_results=true
```

**`same_results=true` proves only that the compared metric columns agree on this fixture and snapshot.** It does not prove both methods agree across arbitrary inputs, nor does it prove a real storage engine read 6 rather than 14 physical receipts.

### 5.4. Why Identity Checks Must Be Careful When Filtering Early

In the fixture, every logical event/version belongs to an **immutable tenant and `business_day`**. Thus scoping by day and tenant prior to verified deduplication cannot hide a cross-scope conflict.

Now imagine `E05/v1` had:

```text
receipt-A: tenant=A, business_day=2026-12-09, amount=100
receipt-B: tenant=B, business_day=2026-12-09, amount=999
```

If the source **guarantees `E05/v1` is a globally unique ID**, this is an **identity payload conflict**. Filtering `tenant=A` before reconciling receipts keeps A and hides the conflict. If instead the source permits identical event IDs across tenants, **the identity key must include tenant/source**, and the two rows represent two valid events — never a fake global ID.

**Safe design:** establish the **canonical identity contract** before optimizing; maintain a global/source-scoped conflict ledger and scope-invariant metadata; when a partition key itself can be corrected, consult committed canonical revisions/mappings before scanning pruned partitions or include affected partitions. Never let a filter decide whether a record "exists at all."

### 5.5. Where Should Source Scope Filters Sit?

Once event identities are canonicalized with trustworthy partition metadata:

```sql
-- On a hypothetical table holding one row per canonical event/version.
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (
    WHERE customer_id IS NULL
  ) AS missing_customer_n,
  COUNT(*) FILTER (
    WHERE quantity IS NULL OR quantity<=0
  ) AS invalid_quantity_n
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
  AND canonical_snapshot_id=:snapshot_id;
```

In real systems, snapshot pinning may live at the **catalog/table-version/transaction** level rather than a `canonical_snapshot_id` column. Either way, enforce identical committed snapshots and tenant access policy. This example query **does not create** `dq_canonical_orders`; it expresses the contract for prepared storage.

### 5.6. Checking a "Broken Optimization" in SQL

Wrong:

```sql
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (WHERE customer_id IS NULL)
    AS missing_customer_n
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
  AND customer_id IS NOT NULL;
-- Logical result on fixture: assessed=2, missing=0 (WRONG for the rule).
```

Right:

```sql
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (
    WHERE customer_id IS NULL
  ) AS missing_customer_n
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A';
-- Canonical fixture: assessed=3, missing=1.
```

Never use `COUNT(customer_id)` as `assessed_n` for a null check: it **counts only non-NULL values** (2), whereas `COUNT(*)` counts all 3 eligible canonical rows. `SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END)` matches filtered count on nonempty sets, though `SUM` returns `NULL` on empty sets; enforce explicit zero-denominator handling.

## 6. SQL Semantics That Alter Verdicts Under Careless Pushdown

### 6.1. SQL Three-Valued Logic and NULLs

With `quantity=NULL`:

| Predicate | SQL value | `WHERE` behavior |
|---|---|---|
| `quantity > 0` | UNKNOWN | Row excluded. |
| `quantity <= 0` | UNKNOWN | Row excluded. |
| `quantity IS NULL` | TRUE | Row included. |
| `quantity IS NULL OR quantity<=0` | TRUE | Row included. |

If a validity rule requires quantity to be both present and positive, `WHERE quantity <= 0` **misses NULLs**. A proper pattern distinguishes them:

```sql
CASE
  WHEN quantity IS NULL THEN 'MISSING_QUANTITY'
  WHEN quantity<=0 THEN 'NON_POSITIVE_QUANTITY'
  ELSE 'OK'
END
```

In our fixture, `E04.quantity=0` is invalid while all remaining rows have `quantity > 0`. In production, if quantity is missing because the parser never ran, separate **invalid field** from **`NOT_EVALUATED`** when payloads went unread or schema parsing failed.

### 6.2. `IS DISTINCT FROM` and Monetary Comparisons

A consistency rule:

```sql
declared_total IS DISTINCT FROM quantity * unit_price
```

In PostgreSQL, `IS DISTINCT FROM` evaluates cleanly to a boolean even with NULLs, unlike `<>` which yields UNKNOWN. However, **DQ policy** may require labeling missing inputs as `NOT_EVALUATED_DEPENDENCY_MISSING` instead of an automatic mismatch. Treat the predicate above as valid **only when missing-as-mismatch is specified by contract**. To separate them:

```sql
CASE
  WHEN quantity IS NULL OR unit_price IS NULL
       OR declared_total IS NULL
    THEN 'NOT_EVALUATED_MISSING_INPUT'
  WHEN quantity::numeric*unit_price <> declared_total
    THEN 'AMOUNT_MISMATCH'
  ELSE 'OK'
END
```

For currency amounts, use `numeric`/`DECIMAL` with explicit scale and rounding policy; Java uses `BigDecimal`. Floating-point `double` comparisons or FX conversions lacking a pinned snapshot can introduce discrepancies the moment logic is "optimized" from Java into SQL.

### 6.3. Text Collations, Unicode, and Normalized Strings

Whether `customer_id='abc'` equals `customer_id='ABC'` depends on:

- Case sensitivity and collations.
- Unicode normalization (NFC vs NFD).
- Trimming/whitespace and UDF transformations.
- Domain-specific field canonicalization.

If Java applies Unicode normalization before comparing customer IDs while pushed-down SQL runs only `LOWER(customer_id)`, the two **may not match**. Maintain edge-case test fixtures and version canonicalization explicitly. Moving a check to storage must never silently change business rules.

### 6.4. Timezones and SARGability

These two predicates may diverge whenever `event_ts` carries a session timezone different from the business timezone:

```sql
WHERE event_ts::date=DATE '2026-12-09'
```

versus:

```sql
WHERE event_ts >= TIMESTAMPTZ '2026-12-09 00:00:00+00'
  AND event_ts < TIMESTAMPTZ '2026-12-10 00:00:00+00'
```

The first casts `timestamptz` to `date` using the **session time zone**. The second specifies a **fixed UTC half-open interval**, which typically favors B-tree indexes and min/max data skipping when storage partitions on event timestamps. When business days follow a non-UTC timezone, **convert business-day bounds into exact UTC instants**, respecting DST via explicit zone IDs and versioned contracts.

**Never** substitute `DATE(received_at)` for `business_day` when rules evaluate by event occurrence date. Late events arriving the next day would be excluded from their true target day.

### 6.5. Empty-Population Policy

If `expected_n=0` and the manifest confirms that day **genuinely had zero events**:

- `invalid_n / assessed_n` has denominator zero and should be **`N/A`/`NOT_APPLICABLE`** per contract, not automatically `0%`.
- An empty expected window can achieve complete coverage under a valid source manifest, yet should not imply "100% quality."
- If the manifest has not arrived, source coverage is **`UNKNOWN`** — never assign `expected_n=0` just because the query returned 0 rows.

In PostgreSQL, guard ratios with `NULLIF(assessed_n, 0)` alongside an explicit status column:

```sql
CASE WHEN assessed_n=0 THEN NULL::numeric
     ELSE invalid_n::numeric/assessed_n
END AS invalid_rate
```

In streaming pipelines, verify the expected window grid and watermarks first; **having zero rows to scan does not prove zero bad data**.

## 7. Java 17: Comparing Baseline vs Partition-Pruned Scans Without Altering Rules

### 7.1. Purpose of the Program

This pure **JDK 17** example uses no database or network. It simulates a store backed by a date-partitioned `Map<LocalDate, List<Receipt>>`:

- **Baseline:** reads all 14 receipts, canonicalizes everything, then filters Dec 09 / tenant A.
- **Pruned:** opens only the Dec 09 partition (6 receipts), filters tenant A down to 4 matching receipts, canonicalizes into 3 events, and scores the exact same rules.
- A simulated independent manifest asserts the expected scope IDs are `E05, E06, E07`.
- Both paths must return identical **event ID sets, counts, invalid reasons, and sums**; only `physicalRead` differs.
- Also simulates the **broken optimization** dropping null customers ahead of rate computation, verifying that `assessed=2, missing=0` diverges from the oracle.

This code **does not** prove a Parquet or SQL connector executes physical pushdown; `physicalRead` is a **simulated counter of receipts fetched from the partition map**. Real storage requires `EXPLAIN` and I/O counters.

### 7.2. Full `QualityPushdownDemo.java`

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class QualityPushdownDemo {
    static final LocalDate TARGET_DAY =
        LocalDate.parse("2026-12-09");
    static final String TARGET_TENANT = "A";
    static final Set<String> EXPECTED_SCOPE_IDS =
        Set.of("E05","E06","E07");

    record OrderEvent(
        String eventId,
        LocalDate businessDay,
        String tenant,
        String orderId,
        String customerId,
        Integer quantity,
        BigDecimal unitPrice,
        BigDecimal declaredTotal,
        String eventVersion
    ) {}

    record Receipt(String receiptId, OrderEvent event) {}

    record Canonical(
        Map<String,OrderEvent> events,
        int verifiedRedeliveries
    ) {}

    record Metrics(
        long assessedN,
        long missingCustomerN,
        long invalidQuantityN,
        long amountMismatchN,
        long amountNotEvaluatedN,
        BigDecimal declaredSum,
        Set<String> eventIds
    ) {}

    record ScanResult(
        int physicalRead,
        int matchingPhysicalReceipts,
        int canonicalEventsInRead,
        int verifiedRedeliveriesInRead,
        Metrics scopedMetrics
    ) {}

    private QualityPushdownDemo() {}

    static BigDecimal amount(String s) {
        return new BigDecimal(s);
    }

    static OrderEvent order(
        String id,String day,String tenant,String orderId,
        String customer,Integer quantity,
        String price,String declared
    ) {
        return new OrderEvent(
            id,LocalDate.parse(day),tenant,orderId,customer,
            quantity,amount(price),amount(declared),"v1");
    }

    static List<Receipt> goldenReceipts() {
        List<OrderEvent> originals = List.of(
            order("E01","2026-12-08","A","O-101",
                  "C-01",2,"50","100"),
            order("E02","2026-12-08","A","O-102",
                  null,1,"80","80"),
            order("E03","2026-12-08","B","O-201",
                  "C-07",1,"20","20"),
            order("E04","2026-12-08","A","O-103",
                  "C-03",0,"90","0"),
            order("E05","2026-12-09","A","O-104",
                  "C-04",2,"50","100"),
            order("E06","2026-12-09","A","O-105",
                  null,1,"70","70"),
            order("E07","2026-12-09","A","O-106",
                  "C-06",3,"40","120"),
            order("E08","2026-12-09","B","O-202",
                  "C-08",2,"60","120"),
            order("E09","2026-12-10","A","O-107",
                  "C-07",1,"150","150"),
            order("E10","2026-12-10","A","O-108",
                  "C-08",1,"100","90"),
            order("E11","2026-12-10","B","O-203",
                  null,1,"35","35"),
            order("E12","2026-12-10","B","O-204",
                  "C-09",1,"65","65")
        );
        Map<String,OrderEvent> byId = new HashMap<>();
        List<Receipt> all = new ArrayList<>();
        for (OrderEvent e : originals) {
            byId.put(e.eventId(),e);
            all.add(new Receipt("original-"+e.eventId(),e));
        }
        for (String retryId : List.of("E05","E08")) {
            all.add(new Receipt(
                "redelivery-"+retryId,byId.get(retryId)));
        }
        return List.copyOf(all);
    }

    static Canonical canonicalize(List<Receipt> receipts) {
        Map<String,OrderEvent> result = new LinkedHashMap<>();
        Set<String> receiptIds = new HashSet<>();
        int retries = 0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!receiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            OrderEvent e = Objects.requireNonNull(receipt.event());
            Objects.requireNonNull(e.eventId());
            Objects.requireNonNull(e.eventVersion());
            Objects.requireNonNull(e.businessDay());
            Objects.requireNonNull(e.tenant());
            Objects.requireNonNull(e.unitPrice());
            Objects.requireNonNull(e.declaredTotal());
            OrderEvent prior = result.putIfAbsent(e.eventId(),e);
            if (prior!=null) {
                if (!prior.equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: " + e.eventId());
                }
                retries++;
            }
        }
        return new Canonical(Map.copyOf(result),retries);
    }

    static boolean inScope(OrderEvent e) {
        return TARGET_DAY.equals(e.businessDay())
            && TARGET_TENANT.equals(e.tenant());
    }

    static Metrics evaluate(
        Iterable<OrderEvent> events,
        boolean incorrectlyDropMissingCustomer
    ) {
        long assessed=0,missing=0,badQty=0,badAmount=0;
        long unknownAmount=0;
        BigDecimal total=BigDecimal.ZERO;
        Set<String> ids=new TreeSet<>();
        for (OrderEvent e : events) {
            if (!inScope(e)) continue;
            if (incorrectlyDropMissingCustomer
                && e.customerId()==null) continue;
            assessed++;
            if (e.customerId()==null) missing++;
            if (e.quantity()==null || e.quantity()<=0) {
                badQty++;
            }
            if (e.quantity()==null ||
                e.unitPrice()==null ||
                e.declaredTotal()==null) {
                unknownAmount++;
            } else {
                BigDecimal expected =
                    e.unitPrice().multiply(
                        BigDecimal.valueOf(e.quantity()));
                if (expected.compareTo(e.declaredTotal())!=0) {
                    badAmount++;
                }
            }
            if (e.declaredTotal()!=null) {
                total=total.add(e.declaredTotal());
            }
            ids.add(e.eventId());
        }
        return new Metrics(
            assessed,missing,badQty,badAmount,
            unknownAmount,total,Set.copyOf(ids));
    }

    static ScanResult baseline(List<Receipt> all) {
        Canonical globallyCanonical=canonicalize(all);
        long scopedPhysical=all.stream()
            .map(Receipt::event).filter(
                QualityPushdownDemo::inScope).count();
        return new ScanResult(
            all.size(),Math.toIntExact(scopedPhysical),
            globallyCanonical.events().size(),
            globallyCanonical.verifiedRedeliveries(),
            evaluate(globallyCanonical.events().values(),false));
    }

    static Map<LocalDate,List<Receipt>> byDay(
        List<Receipt> all
    ) {
        Map<LocalDate,List<Receipt>> buckets=new HashMap<>();
        for (Receipt receipt : all) {
            buckets.computeIfAbsent(
                receipt.event().businessDay(),
                ignored -> new ArrayList<>()).add(receipt);
        }
        return buckets;
    }

    static ScanResult partitionPruned(List<Receipt> all) {
        Map<LocalDate,List<Receipt>> storage=byDay(all);
        // Simulates opening only the target-day bucket: does not
        // scan receipts in other buckets to filter by tenant.
        List<Receipt> read=storage.getOrDefault(
            TARGET_DAY,List.of());
        List<Receipt> matching=new ArrayList<>();
        for (Receipt receipt : read) {
            if (inScope(receipt.event())) {
                matching.add(receipt);
            }
        }
        Canonical scope=canonicalize(matching);
        return new ScanResult(
            read.size(),matching.size(),
            scope.events().size(),
            scope.verifiedRedeliveries(),
            evaluate(scope.events().values(),false));
    }

    static void check(boolean condition,String label) {
        if (!condition) throw new IllegalStateException(label);
    }

    static void checkAmount(BigDecimal actual,String expected) {
        check(
            actual.compareTo(amount(expected))==0,
            "EXPECTED_AMOUNT_"+expected);
    }

    public static void main(String[] args) {
        List<Receipt> receipts=goldenReceipts();
        ScanResult base=baseline(receipts);
        ScanResult pushed=partitionPruned(receipts);

        check(base.physicalRead()==14,"BASELINE_READ");
        check(base.matchingPhysicalReceipts()==4,
            "BASELINE_RAW_MATCHES");
        check(base.canonicalEventsInRead()==12,
            "BASELINE_ALL_LOGICAL");
        check(base.verifiedRedeliveriesInRead()==2,
            "BASELINE_VERIFIED_RETRIES");

        check(pushed.physicalRead()==6,"PRUNED_READ");
        check(pushed.matchingPhysicalReceipts()==4,
            "PRUNED_RAW_MATCHES");
        check(pushed.canonicalEventsInRead()==3,
            "PRUNED_LOGICAL");
        check(pushed.verifiedRedeliveriesInRead()==1,
            "PRUNED_VERIFIED_RETRY");

        Metrics expected=new Metrics(
            3,1,0,0,0,amount("290"),EXPECTED_SCOPE_IDS);
        check(base.scopedMetrics().equals(expected),
            "BASELINE_ORACLE_MISMATCH");
        check(pushed.scopedMetrics().equals(expected),
            "PUSHDOWN_ORACLE_MISMATCH");
        check(base.scopedMetrics().equals(pushed.scopedMetrics()),
            "BASELINE_PUSHDOWN_DIVERGENCE");
        checkAmount(
            pushed.scopedMetrics().declaredSum(),"290");

        // Regression: filtering NULLs before scoring skews the denominator.
        Canonical canonical=canonicalize(receipts);
        Metrics wrong=evaluate(
            canonical.events().values(),true);
        check(wrong.assessedN()==2
            && wrong.missingCustomerN()==0,
            "WRONG_FILTER_DEMONSTRATION");
        check(!wrong.equals(expected),
            "NEGATIVE_TEST_SHOULD_DIFFER");

        // Retried E05=100 is added again if deduplication is skipped.
        BigDecimal wrongRawTotal=BigDecimal.ZERO;
        for (Receipt receipt : receipts) {
            if (inScope(receipt.event())) {
                wrongRawTotal=wrongRawTotal.add(
                    receipt.event().declaredTotal());
            }
        }
        checkAmount(wrongRawTotal,"390");

        System.out.println(
            "BASELINE physical_read=14 raw_matches=4"
            + " all_logical=12 retries=2");
        System.out.println(
            "PRUNED physical_read=6 raw_matches=4"
            + " scoped_logical=3 scoped_retry=1");
        System.out.println(
            "DQ assessed=3 missing=1 invalid_qty=0"
            + " bad_amount=0 declared_sum=290");
        System.out.println(
            "WRONG_FILTER assessed=2 missing=0");
        System.out.println(
            "WRONG_RAW_SUM=390");
        System.out.println(
            "PASS: exact baseline/pushdown parity, fixed manifest,"
            + " no critical rule result lost");
    }
}
```

### 7.3. Running the Demo and Expected Output

Save as `QualityPushdownDemo.java` and run with JDK 17:

```text
javac QualityPushdownDemo.java
java QualityPushdownDemo
```

Output **expected from program logic**, not confirmation of execution at writing time:

```text
BASELINE physical_read=14 raw_matches=4 all_logical=12 retries=2
PRUNED physical_read=6 raw_matches=4 scoped_logical=3 scoped_retry=1
DQ assessed=3 missing=1 invalid_qty=0 bad_amount=0 declared_sum=290
WRONG_FILTER assessed=2 missing=0
WRONG_RAW_SUM=390
PASS: exact baseline/pushdown parity, fixed manifest, no critical rule result lost
```

In this simulation, `byDay` **pre-organizes receipts into in-memory buckets**. Accounting for the **cost of building indexes/partition buckets** adds work upfront. Real benchmarks must separate:

- **Storage layout/ingestion cost** (building partitions, indexes, caches), and
- **Repeated query evaluation cost** (reading a subset per check run).

Never treat `Map.get(day)` speed as representative of a real warehouse.

### 7.4. What Does the Program Prove?

| Claim | Established on fixture? | Why |
|---|---|---|
| Same 3 scoped logical events. | **Yes.** | Oracle exact IDs `E05, E06, E07`. |
| Same null-rate numerator/denominator. | **Yes.** | Metrics are `missing=1, assessed=3`. |
| Deduplicating retries before `SUM` is mandatory. | **Yes.** | Raw SUM 390 differs from canonical 290. |
| Tenant filter automatically makes storage read 4 receipts. | **No.** | Pruned Java still reads 6 before filtering tenant. |
| Partition pruning cuts physical reads from 14 to 6. | **Yes, inside the bucket model.** | The function fetches a single bucket. |
| Real database always saves 57.14% bytes. | **No.** | Layouts, compression, indexes, caches, and planners vary. |
| Real source is complete. | **No.** | Expected IDs come from a hardcoded mock manifest in the test. |
| Source event identity is globally safe system-wide. | **Not yet.** | Fixture IDs are globally unique by setup; production needs source/tenant/version and correction handling. |

**Key takeaway:** a solid optimization pairs a **correctness oracle** on the same snapshot with **physical performance evidence** from the target runtime. One without the other is incomplete.

### 7.5. Additional Java Checks to Write

1. Shuffle receipt order: metrics must remain identical.
2. Add an exact retry of `E06`: physical reads increase while logical events and null rate remain unchanged.
3. Add a retry of `E05` changing `declaredTotal` to `999` under the same event/version: throws `IDENTITY_PAYLOAD_CONFLICT` instead of silently picking latest.
4. Remove `E06` from the Dec 09 partition while the expected manifest still requires `E06`: both plans may stay identical yet the **source presence gate must FAIL**.
5. Switch `TARGET_TENANT` to `B` on Dec 09: yields `E08`, 1 logical event, 0 missing, SUM 120; pruned physical reads remain 6.
6. Switch target day to Dec 08, tenant `A`: yields `E01, E02, E04`, 1 invalid quantity and 1 missing customer, SUM 180.
7. Switch target day to Dec 10, tenant `A`: yields `E09, E10`, 1 amount mismatch, SUM 240.
8. Add another event sharing `E05`'s ID on a different `business_day`: clarify whether IDs are global or scoped, **never letting early pruning mask a conflict**.
9. Set `quantity=null`: separate missing quantity from `amountNotEvaluatedN` instead of issuing PASS.

## 8. Inspecting Physical Plans in PostgreSQL and Columnar Stores

### 8.1. SQL Reading Fewer Logical Rows Does Not Mean Storage Pushed Down

Writing:

```sql
SELECT COUNT(*) FROM some_table
WHERE business_day=DATE '2026-12-09';
```

does not prove the planner skipped partitions. Without partitioning, indexes, or sound statistics, the engine may still **Sequential Scan** everything. With a B-tree and selective predicate, it may pick **Index Scan/Bitmap Index Scan**; on a partitioned table, it can prune other partitions. For tiny tables, a sequential scan can be the **optimal cost choice**, not a bug.

### 8.2. Sample `EXPLAIN` Pattern

Against a properly organized live table:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
  COUNT(*) AS assessed_n,
  COUNT(*) FILTER (
    WHERE customer_id IS NULL
  ) AS missing_customer_n,
  SUM(declared_total) AS declared_total_sum
FROM dq_canonical_orders
WHERE business_day=DATE '2026-12-09'
  AND tenant_id='A'
  AND canonical_snapshot_id=:snapshot_id;
```

**This is a reference query against a table not created in the fixture**; do not run it without the table and parameter. In production, `EXPLAIN ANALYZE` **actually runs** the query and generates read load; use appropriate permissions/windows and test first on staging or replicas.

Inspect these fields and signals:

- `Seq Scan`, `Index Scan`, `Index Only Scan`, `Bitmap Heap Scan`, `Append/Partitioned Append` in the physical plan.
- `Filter` vs `Index Cond`: was the predicate pushed into index lookup or checked after row fetch?
- `Subplans Removed` / pruned partitions vs active scan nodes in the tree.
- `Rows Removed by Filter`, rows returned at scan nodes and downstream operators.
- `Buffers: shared hit/read`: cache hits vs storage page reads; never extrapolate network bytes naively from buffer counts.
- `Planning Time`, `Execution Time`, actual rows/loops vs estimates; bad row estimates can pick poor plans.

**A plan emitting few output rows while reading many buffers can still be doing heavy scanning.** Never measure scan cost by the single output row returned from `SELECT COUNT(*)`.

### 8.3. Designing Storage for Scope-Grain Predicates

A PostgreSQL layout might range-partition `dq_canonical_orders` by `business_day` and add `(tenant_id, event_id)` indexes per partition as workloads demand. **Illustrative DDL**, not executed:

```sql
CREATE TABLE dq_canonical_orders (
    business_day date NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    event_version text NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    quantity integer,
    unit_price numeric(18,2),
    declared_total numeric(18,2),
    canonical_snapshot_id text NOT NULL,
    PRIMARY KEY (
      business_day,tenant_id,event_id,
      event_version,canonical_snapshot_id
    )
) PARTITION BY RANGE (business_day);

CREATE TABLE dq_canonical_orders_20261209
PARTITION OF dq_canonical_orders
FOR VALUES FROM ('2026-12-09') TO ('2026-12-10');

CREATE INDEX dq_orders_day09_tenant_event_idx
ON dq_canonical_orders_20261209(tenant_id,event_id);
```

**Note:** because the PK includes the partition key, uniqueness holds **across the declared key**, which does not by itself prevent an `event_id/version` collision across days or tenants. Check the source identity/revision contract independently. Indexes are **benchmark candidates**, not automatically optimal for every workload; excessive partitions and indexes hurt writes, planning time, storage, and maintenance.

### 8.4. Columnar File Formats and Predicate Pushdown

For columnar formats (such as Parquet), engines can leverage:

| Mechanism | Required conditions | Misconception risk |
|---|---|---|
| **Partition pruning** | Matching partition columns and query filters. | Wrong `business_day` derivation drops required days. |
| **Row-group min/max skipping** | Reliable stats, pushable predicate, selective ranges. | Row groups mixing A and B may fail to skip. |
| **Bloom/dictionary filtering** | File/connector support and compatible encoding. | Bloom false positives cause **extra reads**, never **dropped true matches** when properly built. |
| **Projection pruning** | Few columns requested and columnar reader support. | Upstream `SELECT *` forces decoding every column. |
| **Vectorized decoding** | Supported reader and column types. | Boosts CPU throughput without automatically reducing bytes read. |
| **Partial aggregation** | Associative/decomposable aggregate functions. | `AVG`, `COUNT DISTINCT`, and percentiles cannot be summed like `SUM`. |

Not every connector supports every optimization across every version. Check **environment-specific plans and counters**, especially for nested fields, UDFs, non-deterministic calls, deletes/updates, encryption, and row-level security.

### 8.5. Illustrative Cost Model

Let:

\[
T_{\text{scan}}\approx T_{\text{startup}}
+\frac{B_{\text{read}}}{\mathrm{effectiveIOBandwidth}}
+T_{\text{decode}}+T_{\text{filter}}+T_{\text{network}}.
\]

This is a qualitative model, **not a predictive equation** across engines because CPU, I/O, network, caching, and parallelism overlap. Pruning from 14 to 6 receipts at 1 KiB/receipt yields:

\[
\mathrm{ReadReduction}=1-\frac{6}{14}
=\frac{8}{14}\approx57.14\%.
\]

Never infer `LatencyReduction = 57.14%`. If startup, planning, remote calls, reference joins, or DQ ledger commits dominate latency, overall wall time drops modestly. Conversely, scattered index seeks can **increase** latency when queries touch most of a table.

### 8.6. Data Access and Tenant Isolation

In storage systems enforcing tenant isolation or row-level security:

- Filters must execute after or alongside storage **policy enforcement**; never ship unauthorized tenant B rows to the application merely to "filter them later."
- Rules needing cross-tenant aggregates require explicit authorization and restricted outputs; retain the tenant dimension in quality evidence.
- If storage delegates filtering through an untrusted connector, re-verify scope and authorization at the trust boundary.
- Projection should avoid pulling unnecessary PII into Java logs, snapshots, or alert payloads.

**Performance optimizations never override access boundaries.** A plan scanning fewer bytes while widening data exposure or leaking raw evidence is invalid.

## 9. Optimizations That Corrupt Rules When Operators Reorder Improperly

### 9.1. Reordering Operations Does Not Always Preserve Results

A query plan can be represented as:

```text
Scan → Filter(scope) → Canonicalize → Evaluate → Aggregate
```

Optimizers sometimes push `Filter(scope)` before `Scan`/`Canonicalize`. That is safe only when:

1. Scope attributes are **immutable identity fields** defined on the same source snapshot.
2. The filter does not split a **deduplication/correction equivalence class**.
3. The filter does not select on the **verdict of the rule being measured**.
4. Evaluation of NULLs, timezones, collations, numerics, and UDFs is **equivalent** across tiers.
5. Expected manifests, reference snapshots, and the identity conflict ledger remain checked independently.

Algebraically, we cannot assume:

\[
\mathrm{Evaluate}(\mathrm{FilterValid}(D))
=\mathrm{FilterValid}(\mathrm{Evaluate}(D))
\]

for rules measuring **invalid-record rates**, because `FilterValid` erases the violations themselves and alters the denominator. Decide **which operations commute** from semantics, not merely because an optimizer can push a predicate.

### 9.2. Deduplicate by Exact Identity and Revision

In the golden fixture:

```text
Physical receipts in scoped day09/tenant A:
  E05, E06, E07, E05 retry   → 4

Canonical logical evaluations:
  E05, E06, E07              → 3
```

Using `COUNT(*)` over physical receipts reports `assessed_n=4` instead of 3. Using `SUM(declared_total)` over physical receipts yields 390 instead of 290. Applying `COUNT(DISTINCT order_id)` source-wide can collapse legitimate **business updates/revisions** in CDC systems; fix the event grain first.

When a **uniqueness** rule checks duplicate business order keys, deduplicating transport retries beforehand is right, yet never collapse **two distinct logical source events sharing the same business key** — those are genuine business duplicates.

### 9.3. Per-Partition Deduplication Plus Summation Can Miscount

Suppose `order_id=O-777` has two logical events across two days due to duplicate source emission. If the business rule enforces `unique_order_id` **per tenant over 30 days**, computing `COUNT(DISTINCT order_id)` per day and **summing the daily totals** counts `O-777` twice. Window-wide uniqueness requires:

- grouping or hashing keys across all participating partitions; or
- partitioning storage by the **uniqueness key** under a contract proving partitions are disjoint; or
- maintaining a global versioned key index/state with replay semantics.

Partial aggregation is safe only for **mergeable summaries** paired with valid combiners. `SUM`/`COUNT` over **disjoint** canonical sets add cleanly; `AVG` must combine `(sum, count)`; `COUNT(DISTINCT)` needs distinct set unions or specialized algorithms. Approximate sketches carry error bounds and cannot replace exact release decisions by themselves.

### 9.4. Filters and Joins: Pushing to the Wrong Side Alters Results

Suppose we want to **keep all orders**, including those whose customer misses the reference table. Correct:

```sql
SELECT o.event_id,o.customer_id,r.customer_id AS ref_customer
FROM dq_canonical_orders AS o
LEFT JOIN dq_customer_reference AS r
  ON r.customer_id=o.customer_id
 AND r.snapshot_id=:reference_snapshot
WHERE o.business_day=DATE '2026-12-09'
  AND o.tenant_id='A';
```

Adding:

```sql
WHERE r.customer_id IS NOT NULL
```

effectively reduces it to an inner join, dropping unmatched rows needed to check referential consistency. Placing a filter inside `ON` of an outer join **is not generally equivalent** to placing it in `WHERE`. Pushing filters through outer joins must always preserve null-extended rows.

**Critical condition:** the reference dataset must satisfy uniqueness/cardinality for the scope and as-of. If two reference rows match one order, the join multiplies rows and inflates `SUM` even when date and tenant filters are right.

### 9.5. Filtering Before Knowing the Full Population

A completeness rule checking for **absent records** cannot look solely at rows already present. Given an expected manifest:

```text
expected IDs: E05,E06,E07,E13
observed canonical IDs: E05,E06,E07
```

`COUNT(*) FROM observed WHERE day09/tenantA` still returns 3 under both baseline and pushdown, while **source presence = 3/4 = 75%**. Even though observed missing-customer rate is 1/3, the data is **insufficient to grade the full expected population**. Pair expected↔observed anti-joins, cutoffs, and `NOT_EVALUATED`/`MISSING_SOURCE`, or label observed-only metrics with explicit coverage warnings.

### 9.6. Late Arrivals and Wrong Ingestion-Time Filtering

Event `E06` belongs to Dec 09 yet arrived at `00:03` on Dec 10. Pushing down:

```sql
WHERE DATE(received_at)=DATE '2026-12-09'
```

to check **`business_day=09`** drops `E06` even though it belongs to the population. Source event time, ingestion time, and business day frequently differ. Always:

- Define temporal grain using event time or contract-normalized business dates.
- Use cutoffs/watermarks to hold for or restate late arrivals.
- Align storage partitioning with workload and correction semantics.
- When an event updates its business day, guard cross-partition moves across old and new revisions.
- Reconcile expected IDs by business day rather than treating scanned rows as the manifest.

### 9.7. Non-Deterministic UDFs and Impure Transforms

A Java rule querying an external API for "current time" validity returns different outcomes if a SQL rewrite invokes it later. Likewise:

```text
value accepted if current_time < expiry_time
reference lookup using latest snapshot
random sample without fixed seed
locale-sensitive normalization using current locale
```

Pushdown is **safe** only after freezing `as_of`, reference snapshot, timezone/locale, canonicalization version, and input population. When a UDF has side effects, changing how often the optimizer calls it alters behavior; separate **pure validation** from side-effecting logic.

### 9.8. Sampling and Min/Max Cannot Replace Exact Gates

If a dataset contains one rare critical amount error outside a 1% sample, sampling runs quickly while **missing the critical defect**. Never declare "amount consistency PASS" globally from a sample when the contract requires exact per-record verification.

Appropriate pairings:

- **Fast profiling** via seeded sampling over an explicit frame.
- **Anomaly detection** using sketches and confidence bounds.
- **Full/exact validation** for critical release gates or contractually mandated scopes.

Whenever sampling, persist `sample_n, population_n, sampling_method, seed, selection_bias`, and state uncertainty. Zero defects in a sample does not mean zero defects in the population.

### 9.9. Pushdown Must Never Mutate Reason-Code Taxonomies

In DATA_QUALITY, a record outcome may carry distinct codes:

```text
MISSING_CUSTOMER
INVALID_QUANTITY
AMOUNT_MISMATCH
NOT_EVALUATED_REFERENCE_UNAVAILABLE
SOURCE_NOT_PRESENT
```

Translating Java logic to SQL by collapsing all errors into `INVALID` or turning `NOT_EVALUATED` into `PASS` breaks dashboards, routing, and release gates. Validate optimizations using **per-record reason codes and assessed/unknown counts**, not just scalar `fail_n`.

## 10. Trustworthy Data Architecture for Checks at Scale

### 10.1. Recommended Processing Flow

```mermaid
flowchart LR
    M["Independent expected manifest / version"]
    S["Canonical source snapshots"]
    P["Storage prune: date/tenant/columns"]
    D["Identity & revision verification"]
    Q["Pushdown SQL: counts, nulls, invariants"]
    J["External reference / Java domain checks"]
    R["DQ results: PASS/FAIL/NOT_EVALUATED"]
    G["Quality/release gate + audit"]
    M --> G
    M --> D
    S --> P --> D
    D --> Q --> R --> G
    D --> J --> R
```

Note that **manifests and snapshots precede release decisions**. Fast execution over a subset cannot separate "genuinely empty source" from "missing partition" without expected-population evidence.

### 10.2. Keeping Source Snapshots, Evaluations, and Rule Versions Consistent

A quality result record can store:

```text
evaluation_run_id
environment,tenant,source,dataset
business_day,window_start,window_end
source_snapshot_id,source_manifest_ref
canonicalization_version,identity_conflict_count
rule_id,rule_version,code_build_digest
reference_snapshot_id,reference_as_of
expected_n,observed_n,eligible_n,assessed_n
invalid_n,not_evaluated_n,excluded_n
reason_counts,decision_status
storage_scan_metrics_ref,query_plan_digest
evaluated_at,committed_at,owner
```

If baseline benchmarks snapshot S1 and pushdown reads S2 post-correction, differences reflect **data changes**, not optimizer gains. Query plan digests can also shift with statistics, indexes, or engine upgrades; record exact conditions for reproducibility.

### 10.3. Source Manifests Must Be Independent of Observed Queries

A source can supply:

- Expected event IDs or expected logical counts per partition/day.
- Committed producer sequence ranges or Kafka offsets at cutoffs.
- Object manifests with checksums and partition completion markers.
- Source snapshot ID and watermark policy.

Verify manifests from an authoritative source **outside `COUNT(*)` on the observed table itself**. When a partition fails to arrive, `SELECT COUNT(*)` returning 0 never proves `expected_n=0`; an expected-partition grid/manifest is required.

### 10.4. Partial Aggregation Across Shards

For a null-rate rule on shard \(i\):

\[
n_i=\mathrm{eligibleCanonicalCount}_i,\qquad
m_i=\mathrm{nullCount}_i.
\]

Only when shards are **disjoint by logical event identity/version** and coverage is complete:

\[
\mathrm{MissingRate}
=\frac{\sum_i m_i}{\sum_i n_i}.
\]

If retry `E05` appears in two shards, `n_i` double-counts it unless deduplicated **prior to** aggregation or maintained globally per canonical event. If one shard is still running, never sum completed shards and report a final population rate. When a shard reports empty, distinguish expected-zero from missing-shard.

### 10.5. Materialized Quality Metrics and Incremental Maintenance

Re-running `COUNT(*)` across billions of historical events can be expensive. Systems may persist **metrics per partition/window/run** and maintain them incrementally:

```text
(tenant,business_day,rule_version,snapshot_revision)
→ assessed_n, invalid_n, evaluated_n
→ checksum, watermark, lineage/source manifest
```

When CDC corrects or deletes an event, state must **retract the old contribution** before adding the new one or recomputing the partition — never append old and new metrics and sum both. For `COUNT DISTINCT` or quantiles, incremental maintenance demands specialized algorithms and invertible summaries rather than naive subtraction.

For example, fixing `E06` missing customer from `NULL → C-05`:

```text
Old current metrics for day09 tenant A:
  assessed=3, missing=1

New current metrics after authorized correction:
  assessed=3, missing=0

Correct adjustment:
  remove old E06 missing contribution (-1)
  insert corrected E06 nonmissing contribution (+0)
  keep assessed=3
```

Appending a second event instead of updating logical identity yields `assessed=4` and corrupts rates. Preserving `source_event_version`/`evaluation_revision` and stable identity is mandatory for incremental optimization.

### 10.6. Multi-Tenant Isolation and Resource Costs

A pushed-down query can load shared storage heavily:

- An ad-hoc full scan by Tenant A can starve Tenant B.
- A high-cardinality `GROUP BY` can spill memory or disk.
- Joining a rule against a massive reference table can trigger heavy shuffles.
- Retrying a rule 20 times multiplies load even when each run prunes well.

Production therefore enforces **resource groups/quotas, concurrency limits, cancellation, retry backoff, caching/incremental state**, and security boundaries. A plan that runs fast in isolation may miss SLAs under concurrent multi-tenant load.

### 10.7. Never Trade Audit Quality for Lower Cost

You may ship back to the application only:

```text
assessed_n=3
missing_customer_n=1
invalid_quantity_n=0
amount_mismatch_n=0
declared_sum=290
source_snapshot=SYN-S1
scoped_event_ids_digest=...
evidence_ref=restricted://dq-results/...
```

Instead of shipping full raw payloads, store **error evidence** behind strict ACLs and send authorized IDs/digests. Still guarantee **record-level traceability** for investigations; a bare count `missing=1` fails RCA if you cannot trace back to `E06` and the exact input snapshot.

## 11. Designing Benchmarks, Comparing Costs, and Ensuring Fairness

### 11.1. Both Baselines Must Solve the Identical Problem

A meaningful benchmark pins:

```text
same source + canonical snapshot
same expected manifest and cutoff
same tenant/date/rule scope
same rule/predicate/reference version
same result materialization options
same security policy / available columns
same concurrency class and resource limits
comparable cache state (cold/warm recorded)
known engine/storage versions
```

**Never compare** "a baseline streaming every raw row over the network" against "a pushdown returning one aggregate count" and credit predicate pushdown alone. Separate savings across **partition pruning, projection, aggregation, network transfer, and caching** using isolated variants.

### 11.2. Four Test Plans

| Plan | Design | What to measure |
|---|---|---|
| **P0 — full scan** | Read entire source snapshot, filter/score downstream. | All physical bytes/rows, network, CPU, latency. |
| **P1 — partition prune** | Read only eligible `business_day` partitions. | Skipped partitions, scanned bytes, full parity. |
| **P2 — prune + tenant index/row-group filter** | Add tenant predicate at storage access if supported. | Actual bytes/pages read, physical plan, parity. |
| **P3 — prune + projection + partial aggregation** | Project needed columns and compute counts/sums near data. | Network bytes, aggregate correctness, evidence reachability. |

On our fixture:

- P0 logical cost model: **14 physical receipts**.
- P1 logical partition read: **6 physical receipts**.
- P2 **can** approach **4** only if storage truly skips tenant B; otherwise physical reads stay 6 while matched output is 4.
- P3 emits **one metric row** instead of 4 physical or 3 canonical rows, yet still needs an **evidence path** to `E06`.

### 11.3. Illustrative Cost Comparison

Assuming **each physical receipt = 1 KiB** and counting scan bytes alone:

| Plan | Assumed physical bytes | Savings vs P0 |
|---|---:|---:|
| P0 | 14 KiB | 0% |
| P1 | 6 KiB | \(8/14\approx57.14\%\) |
| P2 *if index/row-group actually skips* | 4 KiB | \(10/14\approx71.43\%\) |
| P3 | Unspecified | Depends on encoding, projection, and partial aggregation. |

**Never assume P3 reads 1 KiB** merely because it outputs one metric row; storage still scans the records being aggregated. For P2, 4 KiB is a **conditional best case in a uniform model**, not a guarantee for arbitrary engines.

### 11.4. Ensure Speed Never Masks Divergence

Before picking a winner using `latency_ms` or `bytes_read`, verify:

```text
actual_event_ids == expected_event_ids
assessed_n == 3
missing_customer_n == 1
invalid_quantity_n == 0
amount_mismatch_n == 0
declared_total_sum == 290
identity_conflicts == 0
source_manifest_coverage == 100% (fixture)
NOT_EVALUATED handling == expected policy
```

If P2 runs fast while reporting `assessed=2, missing=0`, **disqualify P2 immediately**. If P3 matches summary counts yet drops error evidence needed for RCA, attach an evidence-retention gate rather than blindly crowning the fastest query.

### 11.5. Measuring Latency and Resources Under Real Load

A benchmark protocol:

1. Warm up appropriately; record physical layout, query plans, and table stats.
2. Execute multiple interleaved trials across P0..P3 on the **same snapshot** to counter cache bias.
3. Capture `p50/p95/p99` latency, CPU time, peak memory/spills, physical bytes, rows, partitions scanned, network bytes, and cache hit ratios.
4. Record concurrency, queue time, throttling, retries, and index-maintenance overhead.
5. Check the exact correctness oracle before summarizing performance numbers.
6. Include skewed workloads: large/small tenants, empty days, high-null cohorts, wide JSON payloads, sparse/cold partitions.
7. Test fault/correction/replay scenarios to confirm correctness under mutation.
8. Deploy via canary with stop criteria, rollback triggers, and live scan telemetry.

Never cite a single warm local run as proof of meeting production SLAs; shared-load `p95`/`p99` diverges sharply from quiet-cluster `p50`.

### 11.6. Scan Speedup Does Not Always Mean End-to-End Speedup

Suppose P0 spends 40 ms scanning + 200 ms calling a reference API, while P1 spends 15 ms scanning + 200 ms on the API:

```text
P0 overall latency = 240 ms
P1 overall latency = 215 ms
scan improvement = (40-15)/40 = 62.5%
overall improvement = (240-215)/240 ≈ 10.42%
```

These are **synthetic bottleneck figures**, not production benchmarks. Lesson: scan pushdown moves the needle when scanning dominates runtime. When reference APIs, network roundtrips, query planning, or output writes dominate, profile and optimize the **full pipeline**.

## 12. Runbook: Optimizing Rules While Preserving Data Quality Gates

### 12.1. When a Rule Runs Slowly and Scans Too Many Partitions

1. **Pin required scope:** source, tenant, `business_day`/window, quality dimension, rule version, input snapshot, and expected manifest.
2. **Inspect the physical plan:** partitions touched, scan nodes, `Filter`/`Index Cond`, projected columns, remote reads, actual loops, buffers.
3. **Verify the partition key:** does it reflect contractual `business_day`, or face timezone/late-event/correction hazards?
4. **Make predicates SARGable:** rewrite date filters into UTC range predicates and avoid wrapping indexed/partitioned columns in non-pushable functions.
5. **Protect identity scope:** preserve retries, canonicalization, corrections, and tenant boundaries before operator reordering.
6. **Pilot P1 partition pruning:** verify exact event IDs, counts, reason codes, aggregates, and manifest coverage match P0.
7. **Pilot P2 index/row-group filtering:** measure physical bytes rather than matched row counts.
8. **Pilot P3 projection/aggregation:** retain error evidence/audit paths without shrinking denominators.
9. **Benchmark fairly:** identical snapshot, permissions, cache/concurrency, repeated trials; check p50/p95 and I/O.
10. **Roll out with rollback:** canary checks, watchdogs, and regression tests covering late data, duplicates, NULLs, and empty partitions.

If **logical equivalence** cannot be confirmed, halt rollout regardless of p95 speedup.

### 12.2. When Queries Speed Up Yet Error Rates Drop Suspiciously

Baseline:

```text
assessed_n=3
missing_customer_n=1
missing_rate=1/3=33.33...%
```

After optimization:

```text
assessed_n=2
missing_customer_n=0
missing_rate=0/2=0%
```

Investigate immediately:

1. Did `WHERE customer_id IS NOT NULL` slip in prior to aggregation?
2. Did an inner `JOIN` or `WHERE ref...` drop unmatched rows?
3. Was `COUNT(*)` replaced with `COUNT(customer_id)`?
4. Did a broken timestamp predicate exclude a partition/day/tenant?
5. Is deduplication merging two distinct logical events?
6. Did input snapshot or rule version change between runs?
7. Did source presence or evaluation coverage shrink silently despite faster execution?

**Never** declare "data quality improved" simply because an optimized query flagged fewer failures.

### 12.3. When Filtering Tenant Does Not Lower Bytes Read

In our fixture, Dec 09 holds 6 receipts and tenant A matches 4. If storage still reads all 6:

- Tenant A and B share row groups/pages; min/max skipping cannot prune B.
- Storage is partitioned only by day, lacking tenant indexes or clustering.
- The planner prefers a sequential scan because the partition is small.
- The filter pushed to a **query-engine operator** rather than the **storage access path**.
- Stale column statistics mislead cost estimates.

Inspect `EXPLAIN` and real I/O. Consider clustering, secondary indexes, or refined partitioning **only if repeated queries justify ingestion and maintenance overhead**. Never force index scans on tiny datasets just to see "index used" in a plan.

### 12.4. When a Partition Is Missing Yet Every Rule Reports PASS

Suppose the manifest for Dec 09 tenant A expects **4 logical IDs**, yet only `E05, E06, E07` arrived:

```text
expected_n=4
observed_distinct_n=3
source_presence=3/4=75%
rule_assessed_n=3
missing_customer_n=1
rule_result=PARTIAL_OR_UNKNOWN_FOR_EXPECTED_POPULATION
```

The observed null rate stays `1/3`, yet **cannot represent the full expected population**; finality depends on contract and source cutoffs. Never report PASS merely because `COUNT(FAIL)` on surviving rows is zero.

An **independent SQL query** identifying missing IDs:

```sql
WITH
expected(event_id) AS (
    VALUES
      ('E05'::text),('E06'),('E07'),('E13')
),
observed(event_id) AS (
    VALUES
      ('E05'::text),('E06'),('E07')
),
missing AS (
    SELECT e.event_id
    FROM expected AS e
    LEFT JOIN observed AS o USING(event_id)
    WHERE o.event_id IS NULL
)
SELECT
    (SELECT COUNT(*) FROM expected) AS expected_n,
    (SELECT COUNT(*) FROM observed) AS observed_n,
    (SELECT COUNT(*) FROM missing) AS missing_n,
    (SELECT STRING_AGG(event_id,',' ORDER BY event_id)
     FROM missing) AS missing_event_ids;
-- expected=4, observed=3, missing=1, missing_event_ids=E13
```

**This is a standalone extension scenario**, not a replacement for the 12-event golden fixture. In production, fetch expected IDs from a trusted manifest and canonicalize observed events by version and scope; if the source is still open, emit `UNKNOWN_PENDING_MANIFEST` rather than immediately flagging missing data.

### 12.5. When `COUNT(DISTINCT)` Breaks Under Parallel Execution

Suppose two partitions both contain business order key `O-777` (two distinct logical events). Each partition computes distinct=1, and a naive combiner sums `1 + 1 = 2`. Yet the global union holds **one distinct business key**.

```text
partition P1 distinct(order_id)=1 {O-777}
partition P2 distinct(order_id)=1 {O-777}
sum local distinct counts=2     (WRONG)
global distinct keys={O-777}     (correct distinct count=1)
```

If the rule must detect duplicate business orders, **two logical events share that key**, so report repeat occurrences per contract rather than outputting `distinct=1` alone. Safe execution: canonical event stream → global grouping/hash partitioning by **business key** → `COUNT(*) > 1`; or physically partition by that key under a source contract guaranteeing no cross-shard duplicates.

### 12.6. When Source Corrections Break Incremental Counts

A correction updates `E06` from `customer_id=NULL` to `C-05`. If materialized DQ counters merely **append**:

```text
old: assessed=3, missing=1
append new revised E06: assessed=4, missing=1
```

that is wrong. Apply version-aware retract/replace by logical identity:

```text
remove E06/v1 contribution: assessed-1, missing-1
add E06/v2 contribution:    assessed+1, missing+0
new current: assessed=3, missing=0
```

Retain v1/v2 evaluation history for audit while ensuring materialized **current** metrics reflect only the authoritative revision. When a correction shifts `business_day` or `tenant_id`, reconcile both old and new partitions, never just the partition scanned most recently.

### 12.7. When External References Limit Pushdown

Consider an amount-accuracy rule requiring reference FX rates:

- Push **source scope filters and required columns** to storage.
- Pre-aggregate by `(currency, day)` if the formula allows.
- Join reference rates strictly by `(FX_snapshot_id, effective_time)`.
- Verify reference availability, uniqueness, and missing-rate handling.
- Execute exact arithmetic and contract rounding in Java or SQL.

If the reference snapshot is not ready, emit **`NOT_EVALUATED_REFERENCE_UNAVAILABLE`** rather than treating a null FX rate as 0 and passing. A fast query joining against the wrong as-of timestamp is never a valid optimization.

### 12.8. When an Optimization Exposes Another Tenant's Data

Scanning all tenants and filtering in application memory violates isolation even when final output prints only tenant A. When auditing plans:

1. Verify storage-layer authorization and row-level security.
2. Restrict query/user/service accounts to authorized scopes.
3. Keep cross-tenant PII and IDs out of raw evidence, logs, and `EXPLAIN` traces.
4. Isolate caches and temporary spill files across trust boundaries.
5. Audit access alongside rule and snapshot identity.

**Performance never justifies breaching tenant isolation.** Request scoped access or secure aggregate views rather than bypassing controls via an unrestricted full-scan service account.

### 12.9. When Is an Optimization Officially Successful?

An optimization succeeds when all three hold:

```text
Correctness:
  same canonical event/record set or approved equivalent scope
  same rule outcomes/invalid reasons on same snapshot
  same denominators and source coverage expectations
  same quality release/NOT_EVALUATED decisions

Performance:
  physical bytes/pages/partitions measurably reduced,
  or end-to-end latency/resource cost improved under target workload
  no unacceptable write/index/build overhead

Safety:
  no cross-tenant exposure
  no hidden missing/late/revised events
  error evidence and audit remain reproducible
  rollback and runtime monitoring in place
```

Reducing **CPU** while physical bytes stay flat is still a valid optimization (vectorization, expression pushdown), provided you report the true gain instead of claiming reduced I/O.

## 13. Practice Exercises

Every question uses the Section 4 golden fixture (12 logical events, 14 receipts, two retries E05/E08), unless an **independent variant** is stated. Do not accumulate mutations across questions. Distinguish **physical receipts, canonical events, matching population, quality metrics, and source completeness**, and never assert physical bytes read without supporting plan evidence.

### Exercise 1 — Pushdown Layers

1. Distinguish partition pruning, predicate pushdown, projection pushdown, index filtering, row-group skipping, and partial aggregation.
2. Which step can `WHERE business_day=DATE '2026-12-09'` eliminate?
3. Why does `WHERE tenant_id='A'` not prove storage read 4 instead of 6 receipts?
4. `SELECT COUNT(*)` outputs one row; does storage therefore read only one row?
5. With Parquet row groups mixing A and B, what happens to tenant min/max stats?
6. When does a sequential scan outperform an index scan?
7. Why must partial `AVG` combine both counts and sums?
8. Can an approximate distinct count replace an exact critical uniqueness gate?

### Exercise 2 — Golden Dataset and Denominators

1. Calculate total physical receipts, logical events, and verified retries in the fixture.
2. Calculate physical receipts per day.
3. For Dec 09 / tenant A, list matching receipts and canonical event IDs.
4. Calculate `assessed_n`, `missing_customer_n`, `invalid_qty_n`, `amount_mismatch_n`, and declared sum.
5. Compute the missing-customer rate with the proper denominator.
6. If `customer_id IS NOT NULL` runs beforehand, what wrong rate results?
7. If you `SUM` over the 4 raw scoped receipts before dedup, what wrong total results?
8. For Dec 09 / tenant B, how many physical/logical records exist and what is the canonical amount sum?
9. Why do 14 physical receipts not equal 14 business orders?

### Exercise 3 — SQL and Identity

1. Execute the `WITH raw_events/raw_receipts` query and verify `same_results`.
2. Explain the roles of `all_identity` and `scope_identity`.
3. Why does filtering day/tenant before canonicalization still produce the right answer on the golden fixture?
4. When could filtering tenant before identity verification hide a payload conflict?
5. Why can `COUNT(DISTINCT order_id)` not replace `canonical events` for every domain?
6. If retry `E05` carries amount 999 under identical `event_id/version`, how should the system respond?
7. Why is `COUNT(customer_id)` invalid as `assessed_n` for completeness checks?
8. When `quantity=NULL`, how do `quantity<=0` and `quantity IS NULL OR quantity<=0` differ?
9. In the SQL example, why does `same_results=true` not prove the engine read 6 rather than 14 physical rows?

### Exercise 4 — Java and Scan Counters

1. Run `QualityPushdownDemo` and explain every line of expected output.
2. Why does baseline read 14 yet assess only 3?
3. Why does pruned show `physicalRead=6`, `matchingPhysical=4`, and `canonicalEvents=3`?
4. Does this Java program prove row-group/index pushdown works in a real database?
5. Switching to Dec 08 / tenant A, what are the expected IDs, invalid reasons, and sum?
6. Switching to Dec 10 / tenant A, what are the expected amount-mismatch count and sum?
7. If receipt order is shuffled, do logical metrics change?
8. If a duplicate receipt shares ID/version with a differing payload, how does Java react?
9. Why can an in-memory `Map<LocalDate, List<Receipt>>` not replace real storage benchmarks?

### Exercise 5 — Correctness of Filter Pushdown

1. Contrast `Filter(scope)` and `Filter(valid rows)` in an error-rate rule.
2. Adding `WHERE r.customer_id IS NOT NULL` to a `LEFT JOIN` customer check does what?
3. Two partitions both hold `O-777`; does summing local distinct counts give global distinct?
4. If `quantity` is NULL while the rule demands present and positive values, which predicate catches it?
5. How can `IS DISTINCT FROM` change semantics compared to `<>`?
6. If Java applies Unicode normalization while SQL only lower-cases, are the rules guaranteed equivalent?
7. Why can pushing `DATE(received_at)` drop valid events for a target `business_day`?
8. What bug arises when a query applies the latest reference snapshot to historical records?
9. What preconditions must hold before pushing filters past deduplication or outer joins?

### Exercise 6 — Manifests, Empty Windows, and Source Coverage

1. If expected IDs are `E05, E06, E07, E13` yet observed holds only `E05, E06, E07`, what is source presence?
2. Can you claim the null rate across the full expected population is `1/3`?
3. If a query returns 0 rows without a manifest, may you conclude `expected_n=0`?
4. Once `expected_n=0` is verified, how should the `0/0` error rate be reported?
5. Can a watermark alone prove all expected IDs arrived?
6. If the Dec 09 partition never materialized, will pushed-down row filters catch it?
7. How do you design a watchdog to catch source or evaluator outages?
8. If both baseline and pushdown miss `E13` because it never arrived, does query parity prove completeness?

### Exercise 7 — Benchmarks and `EXPLAIN`

1. Summarize plans P0..P3 and how they differ.
2. Assuming 1 KiB/receipt, calculate P0 bytes, P1 bytes, and scan reduction.
3. If a tenant index truly skips tenant B, what is the minimum KiB P2 could read, and under what conditions?
4. P3 emits one metric row; can you infer it read only 1 KiB?
5. Why must `EXPLAIN ANALYZE` be used carefully on production?
6. Explain `Index Cond` vs `Filter`, `Rows Removed by Filter`, and `Buffers read/hit`.
7. If scan latency drops 62.5% yet overall latency drops only 10.42%, why?
8. Why is benchmarking two plans on different snapshots unfair?
9. Which oracle mismatches reveal that a faster query is actually wrong?

### Exercise 8 — Incremental Processing, CDC, and Corrections

1. Fixing `E06` customer `NULL → C-05`: what should current `assessed` and `missing` be?
2. If `E06/v2` appends without retracting `E06/v1`, what wrong result appears?
3. When a correction changes `business_day`, which partitions require reconciliation?
4. When a tombstone deletes a valid event, what must incremental `COUNT`/`SUM` do?
5. Why can local `COUNT(DISTINCT)` counts across shards not simply be summed?
6. If source event IDs can repeat across tenants, how must canonical identity change?
7. Why must an identity conflict not pick a winner by latest ingestion timestamp?
8. Which keys, versions, and metadata must persist for auditable replay?

### Exercise 9 — Runbook and Security

1. When `bytes_read` fails to drop despite a selective `WHERE tenant_id`, what should you inspect?
2. When invalid rate drops after pushdown, what should you audit first?
3. When a source or reference is unavailable, how should rules report `PASS/FAIL/NOT_EVALUATED`?
4. When a cross-tenant query emits aggregates solely for tenant A, what access controls must hold?
5. Propose a dashboard metric set tracking both performance and data quality together.
6. Should a canary with better p95 that drops error evidence be released?
7. If CPU drops without lower physical bytes, is the optimization a failure?
8. When Dec 09 receives late arrivals, may you close the window using `COUNT(*)` of arrived rows?

### Exercise 10 — End-to-End Production Design

A pipeline combines PostgreSQL for event metadata, columnar object storage, Java domain validators, CDC corrections, multiple tenants, and a customer reference snapshot. Design:

1. Storage/data-layout keys aligned with query workloads and source identity.
2. Pushdown queries validating completeness, validity, and amount consistency.
3. Logic that must NOT push down when the reference snapshot is unavailable.
4. Source manifests, expected-window grids, and `NOT_EVALUATED` states.
5. Canonicalization/revisions and idempotent partial aggregation.
6. An exact SQL/Java oracle comparing v1 vs v2 plans on identical snapshots.
7. A benchmark covering warm/cold caches, p50/p95, I/O, CPU, and concurrency.
8. Controls preventing cross-tenant leaks and protecting error evidence.
9. Stop/rollback criteria for a production canary.
10. At least 15 audit metadata fields for an optimized DQ evaluation.

## 14. Solutions and Answer Guide

### 14.1. Exercise 1 — Pushdown Layers

1. **Partition pruning** drops entire out-of-scope partitions pre-scan; **predicate pushdown** moves conditions to the scan/connector; **projection pushdown** narrows columns read; **index filtering** locates rows via an access path; **row-group skipping** uses min/max/dictionary/bloom/stats to bypass blocks; **partial aggregation** computes local summaries close to storage before merging.
2. `business_day=09` can skip Dec 08 and Dec 10 partitions when metadata/indexes align; in the fixture, physical scans drop from 14 to 6 receipts. Without day partitioning, however, many pages may still be touched.
3. Tenant A has 4 **matching receipts**, yet the Dec 09 partition holds 6. Without indexes, clustering, or row-group skipping, the engine still reads 6 before filtering out tenant B. Matched row count **never proves bytes read**.
4. No. `COUNT(*)` emits one **aggregate row** after scanning all necessary input records. Physical input scans can be large; metadata optimizations help only in specific cases and must be verified in execution plans.
5. When A and B interleave within a Parquet row group, min/max spanning A to B **cannot skip the group**; storage reads relevant pages. Dictionaries or Bloom filters may still prune; false positives add reads without dropping true matches.
6. Sequential scans win on small tables, high selectivity (needing most rows), high index overhead, or strong sequential I/O locality. Measure real cost/latency on target scope rather than judging by "used an index."
7. Global AVG equals `SUM(sums) / SUM(counts)`, never the unweighted average of shard AVGs unless shard counts match with identical semantics. E.g., 9/100 and 31/200 merge to 40/300, not the average of 9% and 15.5%.
8. Never substitute bounded-error approximate sketches for exact critical uniqueness gates. Sketches suit profiling/trends when bounds are disclosed and non-authoritative.

### 14.2. Exercise 2 — Golden Results

```text
all physical receipts          = 14
all canonical logical events   = 12
verified redeliveries          = 2 (E05 and E08)
identity conflicts             = 0

day08 physical receipts        = 4
day09 physical receipts        = 6
day10 physical receipts        = 4

day09 tenant A raw receipts:
  original-E05
  original-E06
  original-E07
  redelivery-E05

day09 tenant A canonical IDs:
  E05,E06,E07

assessed_n                     = 3
missing_customer_n             = 1 (E06)
invalid_quantity_n             = 0
amount_mismatch_n              = 0
declared_total_sum             = 100+70+120 = 290
```

\[
\mathrm{MissingCustomerRate}
=\frac{1}{3}=33.33\ldots\%.
\]

Filtering `customer_id IS NOT NULL` too early drops `E06`, yielding `assessed=2, missing=0` ⇒ **0/2 = 0%**, no longer measuring the population. Summing raw receipts yields `100+70+120+100 = 390` due to `E05`'s retry.

Dec 09 / tenant B contains **`E08`** (1 logical event) yet **2 physical receipts** (original and retry); canonical declared sum = **120**, missing customer = 0. Summing raw receipts gives 240 — a duplicate bug.

14 counts **storage deliveries**, not 14 business orders. Two retries add zero new orders; transport deliveries and business grain must remain separate.

### 14.3. Exercise 3 — SQL and Identity Semantics

1. `same_results=true` with `assessed=3, missing=1, badQty=0, badAmount=0, sum=290, IDs=E05,E06,E07`, and counters `allPhysical=14, dayPhysical=6, scopedPhysical=4, allCanonical=12, retrySurplus=2, conflicts=0`.
2. `all_identity` inspects payload variants across the **whole fixture** per `event_id` before choosing canonical representatives; `scope_identity` checks inside the day/tenant slice. Both agree because scope fields are invariant and conflict-free here.
3. Every retry of `E05`/`E08` preserves **identical day, tenant, version, and payload**. Filtering therefore never splits an event's equivalence class; `E05` stays tenant A / Dec 09 and `E08` stays tenant B / Dec 09 on every delivery.
4. If `E05/v1` arrived with two conflicting payloads across tenants or business days while `event_id` is promised source-wide unique, filtering tenant A early hides the conflicting tenant B delivery. Verify canonical identity globally/source-scoped or via a committed identity index. If IDs are unique only within a tenant, include tenant in the key.
5. `order_id` is a business key that can appear across updates, CDC revisions, or duplicate business events. `DISTINCT order_id` risks erasing evidence or valid revisions; canonical event identity and business uniqueness are **distinct checks**.
6. Same `E05`/version carrying amount 999 vs 100 is an **`IDENTITY_PAYLOAD_CONFLICT`**; quarantine and audit rather than picking latest ingestion timestamp. Valid corrections require authoritative revision/LSN policies.
7. `COUNT(customer_id)` counts non-nulls only (2). `assessed_n` is 3 **eligible canonical events**, requiring `COUNT(*)`; missing requires `COUNT(*) FILTER (WHERE customer_id IS NULL)`.
8. On NULL `quantity`, `quantity<=0` evaluates to UNKNOWN (excluded in `WHERE`); `quantity IS NULL OR quantity<=0` catches both missing and non-positive values. Rules may need distinct reason codes without coercing NULL to zero.
9. Over inline `VALUES` CTEs, the optimizer rewrites plans freely. `same_results` establishes **functional equivalence** on the fixture, not physical I/O savings. Real scan metrics demand stored tables plus `EXPLAIN (ANALYZE, BUFFERS)` and connector counters.

### 14.4. Exercise 4 — Java Scan Simulator

Expected console output:

```text
BASELINE physical_read=14 raw_matches=4 all_logical=12 retries=2
PRUNED physical_read=6 raw_matches=4 scoped_logical=3 scoped_retry=1
DQ assessed=3 missing=1 invalid_qty=0 bad_amount=0 declared_sum=290
WRONG_FILTER assessed=2 missing=0
WRONG_RAW_SUM=390
PASS: exact baseline/pushdown parity, fixed manifest, no critical rule result lost
```

- Baseline reads 14 receipts because `baseline` canonicalizes the entire source before filtering to Dec 09 / tenant A, scoring 3 canonical events.
- Pruned fetches only the Dec 09 bucket (6 receipts), filters tenant A down to 4 raw matches, and deduplicates `E05` retry into 3 canonical events. **`physicalRead=6`** differs from **`raw_matches=4`**.
- Java **does not** measure filesystem bytes, row groups, or database indexes; it reads from a pre-partitioned in-memory map. Storage benchmarking requires inspecting live execution plans.
- Switching to **Dec 08 / tenant A**: IDs `E01, E02, E04`, `assessed=3`, `missing=1` (`E02`), `invalidQty=1` (`E04`), `badAmount=0`, declared sum `100+80+0 = 180`.
- Switching to **Dec 10 / tenant A**: IDs `E09, E10`, `assessed=2`, `missing=0`, `invalidQty=0`, `amountMismatch=1` (`E10` expected 100 vs declared 90), declared sum `150+90 = 240`.
- Shuffling receipt order leaves metrics untouched because canonicalization groups by event identity and picks one exact-match representative. Divergent payloads under the same ID/version raise `IDENTITY_PAYLOAD_CONFLICT`.
- `Map<LocalDate, List<Receipt>>` represents **already-partitioned memory**, ignoring build cost and telling nothing about PostgreSQL/Parquet bytes or caching.

### 14.5. Exercise 5 — Filter Reordering and Semantics

1. `Filter(scope)` defines the **eligible population** (day/tenant); `Filter(valid)` filters on the condition being tested. Pushing `Filter(valid)` prior to rate computation drops failures and shrinks the denominator.
2. `LEFT JOIN` + `WHERE r.customer_id IS NOT NULL` converts the join toward inner-join semantics, silently dropping unmatched rows. Classify unmatched rows via `LEFT JOIN` + `CASE`/`IS NULL` inside metric aggregation.
3. Two partitions containing `O-777`: local distinct sums to 1 + 1 = 2, whereas global distinct union is 1. Global uniqueness must spot that two logical source events share the key rather than adding local distinct counts.
4. `quantity IS NULL OR quantity<=0` captures both missing and non-positive quantities. Emit separate reason codes via `CASE` testing `IS NULL` first, then `<= 0`.
5. `IS DISTINCT FROM` evaluates `NULL` vs non-NULL as TRUE and `NULL` vs `NULL` as FALSE, unlike `<>` returning UNKNOWN. That alters verdicts whenever DQ policy classifies missing inputs as `NOT_EVALUATED` rather than FAIL.
6. Not necessarily equivalent when Unicode normalization, locale, collation, or case folding diverge. Pin golden fixtures, canonicalization versions, and explicit business rules.
7. Late Dec 09 events can have `received_at` on Dec 10. Filtering on received date drops valid Dec 09 events; filter according to the contractual event-time / `business_day` definition.
8. Evaluating historical records against the latest reference snapshot causes false mismatches or false PASSes. Pin versioned `as_of` references alongside completeness checks.
9. Reordering is safe only when scope columns remain invariant across identity revisions, outer-join null preservation stays intact, temporal/currency/collation behavior matches, manifests/references are verified, and the exact oracle agrees.

### 14.6. Exercise 6 — Manifests and Completeness

Expected IDs `E05, E06, E07, E13`, observed `E05, E06, E07`:

\[
\mathrm{SourcePresence}
=\frac{3}{4}=75\%,\quad
\mathrm{MissingExpectedEvents}=1.
\]

Because `E13` never arrived, we **do not know** whether its customer ID is null. `1/3` measures missing customer **within observed canonical events**, not across expected population 4. Quality gates emit `PARTIAL`/`NOT_EVALUATED` per contract and raise a source-coverage incident.

Zero rows returned without a manifest never justifies `expected_n=0` — a source outage mimics an empty window. Once a manifest confirms `expected_n=0`, the `0/0` error rate is undefined and should report `N/A`/`NOT_APPLICABLE` or an approved empty status, never 0% or 100%.

Watermarks report **event-time progress**, not proof that all expected IDs arrived. When an entire partition is absent, pushed-down filters cannot see absent rows; deploy expected-partition grids/manifests, heartbeats, ingestion-lag monitors, and evaluator watchdogs.

Baseline and pushdown parity both missing `E13` still produce `same_results=true`, yet **both are incomplete**. Prove source completeness **independently of observed scan results**.

### 14.7. Exercise 7 — Benchmarks, Physical Plans, and Cost

P0 scans all data; P1 prunes by `business_day`; P2 adds tenant index/row-group skipping if storage supports it; P3 adds column projection and partial aggregation to slash decoding, network, and CPU. Verify exact result parity on all variants first.

At 1 KiB per physical receipt:

\[
B_0=14\ \mathrm{KiB},\qquad
B_1=6\ \mathrm{KiB}.
\]

\[
\mathrm{ScanReduction}
=\frac{14-6}{14}
=\frac{8}{14}\approx57.14\%.
\]

With effective tenant clustering or indexing, P2 could read **4 KiB** in this model (`10/14 ≈ 71.43%` cut); otherwise P2 still reads 6 KiB and outputs 4 matched receipts. P3 returning one summary row **never** implies it read 1 KiB.

`EXPLAIN ANALYZE` **executes the statement**, impacting production I/O, caches, and concurrency; guard permissions, environment, and load budgets. `Index Cond` runs during index lookup, `Filter` runs post-fetch, and `Rows Removed by Filter` counts tuples discarded by that operator. `Buffers shared hit` tracks cached pages, while `shared read` tracks pages pulled from storage layers (which may still involve OS page cache).

When scan falls 40 → 15 ms while the reference API takes 200 ms:

\[
\mathrm{ScanImprovement}
=\frac{40-15}{40}=62.5\%,\qquad
\mathrm{OverallImprovement}
=\frac{240-215}{240}\approx10.42\%.
\]

Comparing plans across different snapshots is invalid because counts, versions, duplicates, cache warmth, and defects vary. Oracles expose silent failures when `event ID set, assessed_n, invalid reasons, sum, source coverage, identity conflicts, or NOT_EVALUATED semantics` drift. Zero `FAIL` rows on a fast plan proves nothing alone.

### 14.8. Exercise 8 — CDC and Incremental DQ

`E06` correction `NULL → C-05`:

```text
old current: assessed=3, missing=1
new current: assessed=3, missing=0
```

Appending `E06/v2` without retracting `E06/v1` yields `assessed=4, missing=1` (25% instead of **0/3 = 0%**). Corrections update authoritative logical event state without inflating logical order counts.

When a correction changes `business_day`, **reconcile both old and new partitions** and their manifests rather than only appending to the new day. Tombstones must adjust current `COUNT`/`SUM` per retraction policy while preserving audit logs. Duplicate keys spanning shards make local distinct counts non-additive; merge key sets or partition cleanly by key.

Production canonical identity typically includes `(source_system, tenant_id, event_id, event_version)` or a verified domain key. If event IDs collide across tenants, `Map<event_id, ...>` drops valid events; add tenant scope. Identical ID/version with divergent payloads is a **conflict**, never resolved arbitrarily by "latest ingestion time" without authoritative revision semantics.

Minimum replay metadata:

```text
source_system,tenant_id,event_id,event_version
payload_digest,source_partition,source_offset_or_LSN
business_day,event_time,received_at
source_snapshot_id,manifest_ref,cutoff
canonicalization_version,rule_id,rule_version
reference_snapshot_id,code_build_digest
materialization_revision,writer_epoch,checkpoint_id
evaluation_run_id,reason_codes,assessed/evaluated counts
```

### 14.9. Exercise 9 — Runbook and Sensitive Data

1. Bytes read staying flat despite selective tenant filters: audit physical layout, partitioning, index/row-group stats, planner estimates, `Index Cond` vs `Filter`, caching, and real scan counters instead of matched row counts.
2. Unexpected drop in invalid rate: inspect `assessed_n` and `invalid_n` on identical snapshots, check for premature valid-only filters, NULL semantics, join drops, dedup keys, temporal predicates, reference versions, revisions, and source coverage.
3. Reference unavailable: emit `NOT_EVALUATED_REFERENCE_UNAVAILABLE` (or equivalent), never fake PASS or FAIL. Incomplete manifests get dedicated statuses while reference-independent rules evaluate per contract.
4. Cross-tenant queries require **storage/row-level access checks**, least-privilege service accounts, cache isolation, secured temp files/logs, and output ACLs; scanning tenant B without permission is invalid even if final reports mention only tenant A.
5. Unified dashboards pair `physical_bytes_read, partitions_scanned, query_cpu, network, p95_latency` with `expected_n, observed_n, assessed_n, invalid_n, unknown_n, identity_conflicts, rule_version, snapshot_id` to expose fast plans that silently drop records.
6. Never release a canary that loses mandatory audit/RCA error evidence; preserve restricted evidence refs, affected IDs, and reason codes with proper permissions before evaluating speedups.
7. Lower CPU without lower physical bytes can still be a valid **CPU optimization** (vectorization, codegen); document it accurately rather than claiming I/O savings.
8. Late arrivals require event-time watermarks, manifests, cutoffs, and correction policies. Observed `COUNT(*)` alone never proves source completion; hold as `PARTIAL`/`NOT_EVALUATED` per contract until closed.

### 14.10. Exercise 10 — Complete Production Design

**(1) Layout:** for frequent `(business_day, tenant_id)` queries, consider coarse day partitioning plus clustering/indexing on tenant and event identity. Never partition directly on ultra-high-cardinality keys without accounting for metadata/maintenance overhead. Separate immutable raw object manifests, canonical source snapshots, and source/version identity indexes.

**(2) Query checks:** push `business_day=... AND tenant_id=...` into storage; compute:

```sql
COUNT(*) AS assessed_n,
COUNT(*) FILTER (
  WHERE customer_id IS NULL
) AS missing_customer_n,
COUNT(*) FILTER (
  WHERE quantity IS NULL OR quantity<=0
) AS invalid_qty_n,
COUNT(*) FILTER (
  WHERE declared_total IS DISTINCT FROM
        quantity::numeric*unit_price
) AS amount_mismatch_n
```

Run over **canonical logical events in the committed snapshot**. Where missing inputs mean `NOT_EVALUATED` rather than mismatch, use versioned `CASE` policy.

**(3) Avoid blind pushdown for:** unavailable customer/FX references, semantic accuracy checks tied to authoritative external truths, fuzzy matching, side-effecting UDFs, or mismatched locale/timezone rules; push only safe scopes, projections, and preflights, keeping semantic adjudication in the rule engine/Java when needed.

**(4) Manifests and finality:** sources emit expected IDs/counts/partitions alongside snapshot IDs and cutoffs; the rule ledger tracks `expected/observed/evaluated/invalid/missing/NOT_EVALUATED`. Missing partitions or references trigger watchdogs/`HOLD`, never zero-result PASS.

**(5) Canonicalization and incremental maintenance:** key events by source/tenant/version with payload verification and CDC LSN/revisions; keep one authoritative current revision per logical event; update partial metrics via retraction/replacement or partition recomputation upon corrections/deletes. Never combine distinct/global uniqueness by summing shard-local distinct counts.

**(6) Exact parity:** align PostgreSQL and Java 17 on the golden set (`E05, E06, E07`; counts `3/1/0/0`; sum `290`; expected presence; reason codes); verify mutations catch wrong null filters, duplicate sums, date/collation/reference mismatches, and missing events.

**(7) Benchmarking:** evaluate P0..P3 on identical snapshots and policies across cold/warm caches, measuring p50/p95/p99, physical bytes/pages, partitions, network, CPU, spills, read quotas, concurrency, and write/index costs. Never assume latency drops linearly with scan bytes.

**(8) Security:** push tenant scoping inside authorized storage boundaries, prohibit unprivileged cross-tenant raw scans, isolate temps/caches, enforce column projection and restricted error evidence, and audit access per role/tenant. Never send raw PII to dashboards.

**(9) Stop/rollback criteria:** halt/`HOLD` and perform audited rollback whenever exact-oracle parity fails, coverage drops out of contract, identity conflicts hide, critical amount/uniqueness checks vanish, unauthorized tenant reads occur, quotas/SLOs breach, evidence goes missing, or new references mismatch — never quietly relax thresholds.

**(10) At least 15 audit metadata fields:**

```text
evaluation_run_id,environment,source_system,tenant_id
dataset_id,business_day,window_start,window_end
rule_id,rule_version,code_build_digest
canonical_snapshot_id,source_manifest_ref
event_identity_contract_version,source_event_version
reference_snapshot_id,reference_as_of
expected_n,observed_n,eligible_n,assessed_n
invalid_n,not_evaluated_n,identity_conflicts
reason_codes,invalid_record_evidence_ref
query_plan_digest,partitions_scanned,physical_bytes_read
cpu_ms,execution_ms,p95_latency_metric_ref
storage_connector_version,policy_version
evaluated_at,committed_at,owner_team
```

Where a field does not apply (e.g., reference snapshot for pure NULL rules), record explicit `N/A` per schema rather than fabricating a snapshot ID. Enforce role-based access and retention policies over values and metadata.

## 15. Checklist for Deploying Pushdown in DATA_QUALITY

### 15.1. Before Changing Any Query Plan

1. **Scope fixed:** dataset, source, tenant, record grain, business day/window, and exact rule/version.
2. **Source snapshot fixed:** source event/canonical versions, manifests, and cutoff confirmed.
3. **Independent expected population:** never derive expected manifests from `COUNT(*)` on observed data.
4. **Identity contract:** separate transport receipts, logical events, business keys, CDC revisions, and source scope.
5. **Deduplication semantics:** discard exact retries only after confirming event ID/version/payload equivalence.
6. **Correction semantics:** updates/tombstones apply revisions/retractions instead of appending duplicate counts.
7. **Rule and gate ownership:** explicit sign-off on semantic equivalence and rollback plan.
8. **Rule denominators:** define eligible, assessed, unknown, and excluded sets prior to tuning.
9. **Zero-denominator rules:** distinguish verified expected-empty from missing source or unavailable reference.
10. **Privacy/tenant isolation:** never over-read cross-tenant rows just for implementation convenience.

### 15.2. When Deciding Which Operators May Push Down

11. **Stable scope filters:** date/tenant/source/partition attributes cannot shift via corrections without reconciliation.
12. **Filters are not rule verdicts:** never drop `customer_id IS NULL` ahead of computing missing rates.
13. **SQL NULL logic matches Java:** separate missing, non-positive, and UNKNOWN per contract.
14. **SARGability:** write range/key predicates matching partitions/indexes; audit timezones and casts.
15. **Column projection:** read needed fields only without accidentally omitting identity keys or error evidence.
16. **Mergeable aggregates:** `SUM`/`COUNT` across disjoint canonical sets; `AVG` pools `(sum, count)`; distinct enforces global semantics.
17. **Join fidelity:** preserve `LEFT`/`INNER`, `ON` vs `WHERE` predicates, reference as-of, and cardinality.
18. **Text/numeric parity:** collations, Unicode normalization, decimal scale, and rounding survive engine shifts intact.
19. **Deterministic UDFs:** pin timestamps, references, and locales; never arbitrarily push side-effecting calls.
20. **Reliable skipping metadata:** keep stats fresh per snapshot and fall back to scanning whenever uncertain.

### 15.3. When Measuring Performance

21. **Physical plan captured:** `EXPLAIN`, scan nodes, partition pruning, pushed predicates, and post-fetch filters.
22. **Bytes/pages from real counters:** never substitute matched row counts for physical I/O.
23. **Savings attributed cleanly:** separate partition, predicate, projection, aggregation, network, and cache contributions.
24. **Same-snapshot benchmark:** evaluate P0..P3 on identical data, rules, policies, and security posture.
25. **Explicit cold/warm caching:** record run ordering, concurrency, and resource quotas.
26. **End-to-end latency:** measure p50/p95/p99, CPU, memory/spills, network, queue wait, and external reference time.
27. **Write/maintenance overhead:** account for indexes, partitions, compaction, manifests, and incremental state.
28. **Skew coverage:** test large/small tenants, empty days, spikes, mixed row groups, and high duplicate ratios.
29. **Stop criteria enforced:** faster queries drifting from the oracle, losing coverage, or breaking privacy trigger rollback.
30. **Resilience tested:** verify source restarts, late CDC, partial partitions, stale references, and retries.

### 15.4. When Accepting DATA_QUALITY Results

31. **Exact correctness oracle:** ID sets, invalid reasons, counts, denominators, and aggregates match.
32. **Verified redeliveries do not inflate logical counts:** in the fixture, 14 receipts resolve to 12 logical events.
33. **Golden scoped oracle:** Dec 09 / tenant A yields `E05, E06, E07`, `assessed=3, missing=1, sum=290`.
34. **Zero false-greens:** no filter converts `1/3 missing` into `0/2`.
35. **Zero double-sums:** retried `E05` never inflates canonical sum 290 to 390.
36. **Independent source coverage gate:** if `E13` is expected yet absent, report 75% coverage rather than PASS.
37. **`NOT_EVALUATED` preserved:** missing references, sources, or open windows never silently degrade into PASS/FAIL.
38. **Versioned historical results:** keep full traceability to candidate optimization, snapshot, and rule/engine versions.
39. **Accessible audit evidence:** maintain restricted references for `E06` rather than counts alone.
40. **Owner sign-off and canary:** validate regressions, physical savings, privacy, and SLO compliance before broad rollout.

## 16. Summary: Correctness First, Resource Speed Second

### 16.1. Four Reusable Principles

**Principle 1 — Filter by scope, never filter out failures.** `business_day` and `tenant_id` define the population to grade; applying `customer_id IS NOT NULL` early drops completeness violations.

**Principle 2 — Measure at the right grain.** Physical receipts, canonical logical events, business orders, source expected IDs, and evaluated records are **distinct counts**. Retries never create new orders, and corrections never spawn duplicate active events.

**Principle 3 — Measure real I/O, never guess from SQL output shape.** Pruning from 14 source receipts to 6 in the Dec 09 partition while tenant A matches 4 does not guarantee storage read only 4. `SELECT COUNT(*)` outputting one row never implies storage touched one row.

**Principle 4 — Both data and checks require independent evidence.** Two queries can agree completely while missing records absent from an unverified manifest. Source coverage, rule versions, as-of timestamps, identity conflicts, consumer impacts, and error evidence must all survive optimization.

### 16.2. Golden Fixture Summary Table

| Question | Result |
|---|---|
| Total physical deliveries? | **14**. |
| Total logical source events? | **12**. |
| Verified redeliveries? | **2** — `E05` and `E08`. |
| Daily partitions? | **3** — Dec 08, Dec 09, Dec 10. |
| Dec 09 physical receipts? | **6**. |
| Dec 09 / tenant A matching physical receipts? | **4**. |
| Dec 09 / tenant A canonical events? | **3** — `E05, E06, E07`. |
| Missing customers in scope? | **1/3 = 33.33…%** — `E06`. |
| Invalid quantity and amount mismatch in scope? | **0 and 0**. |
| Canonical `SUM` of declared amount? | **290**. |
| Wrong raw scoped `SUM`? | **390**. |
| Wrong rate when pre-filtering NULLs? | **0/2 = 0%**, false-green. |
| Modeled scan reduction at 1 KiB/receipt (14 → 6)? | **57.14% modeled bytes**, not measured latency. |
| Does P0/P1 parity prove full source completeness? | **No**; an expected manifest is required. |

### 16.3. Five End-of-Lesson Review Questions

**Question 1.** If an engine reads only the Dec 09 partition, does it automatically read just the 4 receipts for tenant A instead of all 6 in the partition?

**Answer:** **Not by default.** The tenant filter may execute only after scanning all 6 receipts; indexes, clustering, or row-group skipping are required to trim physical bytes further. Always check `EXPLAIN` and real I/O counters.

**Question 2.** Why is `WHERE customer_id IS NOT NULL` an unsafe optimization for computing null rates?

**Answer:** It hides **`E06`**, the very failing record under measurement, and shrinks the denominator from 3 to 2, flipping the rate from **1/3** to **0/2**. Keep the whole eligible population and count NULLs via conditional aggregation.

**Question 3.** Why is tenant A / Dec 09 raw SUM 390 whereas canonical SUM is 290?

**Answer:** Redelivery **`E05 = 100`** gets counted twice unless deduplicated by source event ID, version, and payload. The canonical set holds `E05, E06, E07` summing `100 + 70 + 120 = 290`.

**Question 4.** Both baseline and pushdown output `assessed=3, missing=1`. If the manifest expects 4 events, may you mark the dataset PASS?

**Answer:** **No.** Both paths checked only 3/4 expected events (75% coverage). Locate the missing event and check finality/cutoffs; rules requiring full coverage must hold at `PARTIAL`/`NOT_EVALUATED`/`HOLD` per policy.

**Question 5.** Does cutting modeled scans from 14 KiB to 6 KiB reduce end-to-end latency by 57.14%?

**Answer:** **No.** Startup, caches, decoding CPU, joins/reference APIs, network latency, queueing, and output writes all contribute to wall time; benchmark end-to-end under representative load.

**Takeaway:** **Pushing quality checks down to data storage shrinks what needs to be read and moved across tiers — it never means "filtering away" bad rows.** In **DATA_QUALITY**, pushdown stays valid only when preserving **identity and revisions, expected populations, denominators, NULL/temporal semantics, source completeness, reference authority, and error evidence**. In our fixture, one target day/tenant requires checking **3 logical events** out of **14 physical receipts**: partition pruning lowers modeled reads from **14 to 6**, while the rule still catches **1 missing customer ID** and computes canonical SUM **290**. Combining **PostgreSQL, Java 17, storage plans, incremental reconciliation, auditing, and oracle-backed benchmarks** scales pipelines without compromising completeness, validity, accuracy, consistency, uniqueness, or timeliness.
