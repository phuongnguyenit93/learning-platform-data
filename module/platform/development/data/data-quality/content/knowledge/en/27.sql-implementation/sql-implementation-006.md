# Total Reconciliation Between Detail and Summary Tables

## Learning Objectives

In the **SQL Implementation** chapter of the **DATA_QUALITY** module, a financial report can display the correct total revenue and **still misallocate revenue across days, channels, customers, or products**. The root cause is usually that aggregation is only checked with a single grand total, while per-group discrepancies cancel each other out. A summary table can also miss groups, create out-of-scope groups, duplicate business keys, filter the wrong status, apply the wrong timezone, or use an unfinalized source version.

The **DATA_QUALITY** service evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than stopping at data-type checks. This lesson practices **total reconciliation** using SQL and Java: locking down the eligible record population, aggregating the detail table at the **exact grain**, comparing the **numerator, denominator, amounts, and key sets**, and then recording evidence to decide whether release is allowed.

After this lesson, learners can:

1. Distinguish **raw row, business event, detail record, summary row, business grain, snapshot, and reconciliation scope**.
2. Build a metric contract for **SUM, COUNT, COUNT DISTINCT, and conditional SUM**, including eligible population, currency/unit, event-time window, and timezone.
3. Avoid **wrong status filtering, join fanout, duplicate delivery, null keys, monetary type issues, rounding, NULL/empty conflation, and period misalignment** before comparing totals.
4. Explain why **matching global SUM is insufficient**: reconciliation must check every group, every day, and both completeness and uniqueness of groups.
5. Use **FULL OUTER JOIN**, presence flags, and NULL-safe comparisons to detect **MISSING_GROUP, EXTRA_GROUP, AMOUNT_MISMATCH, COUNT_MISMATCH, and DUPLICATE_SUMMARY_KEY**.
6. Run a fixture with **12 POSTED orders + 1 CANCELLED order**, an eligible total of **720.00 USD**, and six valid groups across two days and three channels.
7. Detect a faulty summary table A1 whose **global sum is still 720.00**, yet four groups are wrong and one group has two summary rows.
8. Create a corrected summary table A2, verify against an **independent oracle**, check cutoff/FINAL status, and preserve the history of A1.
9. Write structured PostgreSQL and a Java 17 program using **BigDecimal/LocalDate/Instant**, assertions, and golden fixtures.
10. Design monitoring, mutation tests, quarantine/correction, idempotent replay, and a **release gate** to protect consumers.

> **Principle:** **Proper reconciliation is not just comparing the SUM of two tables.** You must guarantee **the same dataset, the same definitions, the same grain, the same version, and the same period**, then compare all keys, COUNTs, and SUMs completely; offsetting discrepancies must never be treated as PASS.

## 1. What Is Total Reconciliation Really?

### 1.1. Detail Tables and Summary Tables

- **Detail table:** stores business records at the lowest chosen grain, for example **one logical order_id**.
- **Summary table:** stores the results of calculations over a set of detail records, for example **one (event_date_utc, sales_channel)**.
- **Reconciliation:** verifies that the summary table accurately reflects the detail table within **the same scope and computation contract**, not merely schema compatibility.
- **Evidence:** includes source snapshot, expected key set, aggregate snapshot, rule version, value pairs, deltas, affected keys, and evaluation timestamp.

A summary table with the right grand total that attributes STORE revenue to KIOSK is still **inaccurate/inconsistent across analytical dimensions**, impacting dashboards, quotas, commission allocation, and management decisions.

### 1.2. Grain Is the First Contract

Example specification:

~~~text
detail_grain            one logical order_id
detail_source_snapshot  ORDERS-S1
summary_grain           (event_date_utc, sales_channel)
summary_snapshot        AGG-A1 or AGG-A2
eligible_status         POSTED
excluded_status         CANCELLED
currency                USD
measure                 amount_usd, NUMERIC(12,2)
count_measure           COUNT of eligible order IDs
date_definition         (event_at AT TIME ZONE 'UTC')::date
aggregation_rule        sum(amount_usd), count(*)
expected_group_keys     2 dates x 3 channels = 6 groups
~~~

You must answer **what one summary row represents** before comparing. If the physical summary table actually includes `region` but the query only joins on date/channel, the join can multiply rows and produce wrong results.

### 1.3. Prerequisites for Reconciliation

An evaluation is only meaningful when:

1. The source and summary tables belong to the **same batch/snapshot lineage**.
2. The **manifest or list of valid periods/groups** is locked independently.
3. The source has reached its maturity cutoff/FINAL, or the result is marked **PENDING/UNKNOWN**.
4. Date/time, timezone, eligible status, unit, currency, and rounding are aligned.
5. The **expected uniqueness** of `order_id` and the summary business key is known.
6. There are no unhandled duplicate attempts or join fanout.
7. Evaluation runs against the same **rule_version, as_of, and source/reference versions**.
8. Comparison outputs are retained with key-level mismatches and an evidence run ID.

If the summary table is not yet complete, a missing group **is not enough to prove data loss**. Use **UNKNOWN_NOT_FINAL** before cutoff; only once FINAL and past the maturity window can you conclude MISSING_GROUP.

## 2. Global SUM Can Be Right While Results Are Still Wrong

### 2.1. Types of Discrepancies

| Phenomenon | Example | Why can a table-wide SUM miss it? |
|---|---|---|
| **Misallocation across groups** | APP +5, WEB −5 | The two deltas cancel out |
| **Missing group** | Missing STORE on the 20th | Another group like KIOSK may hold an excess of the same amount |
| **Out-of-scope group** | KIOSK is not in expected dimensions | A grand total does not verify group identity |
| **Duplicate summary key** | Two WEB rows on the same day | Grouping by key after `GROUP BY` can still yield the right COUNT/SUM |
| **Wrong count but right sum** | One order of 100 instead of two orders 40+60 | SUM does not measure completeness by IDs |
| **Wrong unit** | cents vs. USD | SUM may compensate due to casting or wrong division |
| **Wrong period/day** | An event at 23:50 UTC is recorded on the local date | Monthly total is right, but daily totals are wrong |
| **Wrong status** | CANCELLED is still included | The total may be offset by other missing orders |
| **Join fanout** | Duplicate dimension key creates two matches | COUNT/SUM increases even though source order IDs are unchanged |
| **Missing vs. true zero** | Group has no row vs. row with `amount=0` | Reckless `COALESCE` hides missing groups |

**Do not use `COALESCE(missing_amount,0)` and conclude a match just because the amount equals 0.** You must distinguish an *absent* group from a *present group with a sum of 0* using presence flags.

### 2.2. Three Levels of Checks

1. **Global:** SUM amount, COUNT rows/IDs, currency mix.
2. **Period / dimension:** SUM and COUNT by `event_date_utc`, channel, region, tenant, or defined groups.
3. **Key-level and lineage:** `FULL OUTER JOIN` of grouped keys, presence/duplicates, affected IDs, reference snapshot; discrepancies require drill-down to orders.

Global detection provides fast alerting, but **it is not sufficient for release** when the contract requires accuracy across every dimension. A hash/digest of ordered group results can be used to detect changes, but keys and canonicalization must be reconciled before using the digest as evidence.

### 2.3. Same Number, Different Meaning

Two sets:

~~~text
DETAIL:
  Order O001 = 40 USD
  Order O002 = 60 USD
  COUNT = 2; SUM = 100

SUMMARY:
  order_count = 1
  amount_sum = 100
~~~

The total amount is right, but the **order denominator is wrong**. Therefore, every summary group should compare both **order_count** and **amount_sum**. If there is a distinct customer count, that is a **separate measure**: you must not sum per-group distinct counts across overlapping groups to get an overall distinct count.

## 3. Fixture: 12 Eligible Orders, One Excluded Order

### 3.1. Source and Snapshots Description

~~~text
batch_id                    ORDERS-RECON-20261120-21
source_snapshot_id          ORDERS-S1
source_final                true
expected_eligible_ids       O101..O112 (12 orders)
raw_order_count             13
eligible_status             POSTED
excluded                    O113 CANCELLED
source_currency             USD
source_amount_type          NUMERIC(12,2)
summary_snapshot_initial    AGG-A1
summary_snapshot_corrected  AGG-A2
expected_aggregation_grain  (event_date_utc, sales_channel)
expected_channels           WEB, APP, STORE
comparison_timezone         UTC
reconciliation_run_1        RUN-R1
reconciliation_run_2        RUN-R2
~~~

This is a synthetic teaching fixture; dates and values are fixed. The batch covers two days: **Nov 20, 2026** and **Nov 21, 2026**. Order status is part of the eligibility rule: only `POSTED` orders are aggregated into demo revenue.

### 3.2. Source Detail Table

| order_id | UTC Date | Channel | Amount (USD) | Status | Included in Total? |
|---|---|---|---:|---|---|
| O101 | 2026-11-20 | WEB | 100.00 | POSTED | Yes |
| O102 | 2026-11-20 | WEB | 50.00 | POSTED | Yes |
| O103 | 2026-11-20 | APP | 80.00 | POSTED | Yes |
| O104 | 2026-11-20 | APP | 20.00 | POSTED | Yes |
| O105 | 2026-11-20 | STORE | 60.00 | POSTED | Yes |
| O106 | 2026-11-20 | STORE | 40.00 | POSTED | Yes |
| O107 | 2026-11-21 | WEB | 120.00 | POSTED | Yes |
| O108 | 2026-11-21 | WEB | 30.00 | POSTED | Yes |
| O109 | 2026-11-21 | APP | 70.00 | POSTED | Yes |
| O110 | 2026-11-21 | APP | 50.00 | POSTED | Yes |
| O111 | 2026-11-21 | STORE | 90.00 | POSTED | Yes |
| O112 | 2026-11-21 | STORE | 10.00 | POSTED | Yes |
| **O113** | 2026-11-20 | WEB | **999.00** | **CANCELLED** | **No** |

The raw amount total including `CANCELLED` is **1,719.00 USD** (720 + 999); the *eligible* total under the contract is only **720.00 USD** across **12 orders**. Taking a `SUM` without `WHERE status='POSTED'` makes both the denominator and the total wrong.

### 3.3. Correct Aggregation Oracle from Detail

| event_date_utc | channel | order_count | amount_sum (USD) |
|---|---|---:|---:|
| 2026-11-20 | WEB | 2 | 150.00 |
| 2026-11-20 | APP | 2 | 100.00 |
| 2026-11-20 | STORE | 2 | 100.00 |
| 2026-11-21 | WEB | 2 | 150.00 |
| 2026-11-21 | APP | 2 | 120.00 |
| 2026-11-21 | STORE | 2 | 100.00 |
| **Full batch** | **6 groups** | **12** | **720.00** |

By day:

\[
\operatorname{detail}_{20/11}=150+100+100=\mathbf{350},
\quad
\operatorname{detail}_{21/11}=150+120+100=\mathbf{370}.
\]

### 3.4. Intentionally Faulty Summary Table AGG-A1

| physical summary row | UTC Date | Channel | order_count | amount_sum |
|---|---|---|---:|---:|
| A1-01 | 2026-11-20 | WEB | 2 | 150.00 |
| **A1-02** | 2026-11-20 | APP | 2 | **105.00** |
| **A1-03** | 2026-11-20 | KIOSK | 2 | **100.00** |
| **A1-04** | 2026-11-21 | WEB | 1 | **100.00** |
| **A1-05** | 2026-11-21 | WEB | 1 | **45.00** |
| A1-06 | 2026-11-21 | APP | 2 | 120.00 |
| A1-07 | 2026-11-21 | STORE | 2 | 100.00 |

**Four discrepancies when comparing by business group:**

- **2026-11-20 APP** has an amount delta of **+5.00** (105 instead of 100).
- **2026-11-20 STORE** is completely missing as a group (source has 2 orders totaling 100).
- **2026-11-20 KIOSK** is an out-of-scope group (summary reports 2 orders totaling 100).
- **2026-11-21 WEB** has an amount of **145.00** instead of 150.00 (delta **−5.00**) and **two physical rows duplicating the business key**.

When aggregating A1 by `(date, channel)`, there are **6 distinct summary groups**, but it is the **wrong key set**; specifically, 2026-11-21 WEB has **2 physical summary rows** even though the contract requires strictly **1 row per business group**.

The total amount of A1 is still:

\[
150+105+100+100+45+120+100=\mathbf{720},
\]

and A1's total `order_count` is still **12**. Thus **both global SUM and global COUNT match the source, yet A1 is invalid**.

### 3.5. Day-Level Discrepancies Can Also Cancel Out

| UTC Date | Detail | AGG-A1 | Delta (A1 − detail) |
|---|---:|---:|---:|
| 2026-11-20 | 350.00 | 355.00 | +5.00 |
| 2026-11-21 | 370.00 | 365.00 | −5.00 |
| **Full batch** | **720.00** | **720.00** | **0.00** |

Day-level reconciliation detects the two-way delta; group-level reconciliation additionally detects **missing STORE, unexpected KIOSK, and duplicate WEB**. A dashboard looking only at the total of 720 will miss everything.

### 3.6. Corrected Snapshot AGG-A2 and History

AGG-A2 is created as a **new aggregate snapshot**, containing the exact six groups/values in Section 3.3, without modifying A1 in place. A2 is built from **the same ORDERS-S1 and the same rule version**; RUN-R2 re-verifies everything completely. Keep A1/R1 to explain why it was previously BLOCKED, and A2/R2 to prove the new version can PASS.

Illustrative timeline:

| UTC 2026-11-22 | Artifact | Details |
|---|---|---|
| 06:00 | ORDERS-S1 FINAL | 13 raw; 12 POSTED; expected manifest 12 IDs |
| 06:10 | AGG-A1 FINAL | 7 summary rows, wrong groups |
| 06:20 | RUN-R1 | **BLOCKED_RECONCILIATION** |
| 07:00 | AGG-A2 FINAL | 6 summary rows, matching source snapshot |
| 07:10 | RUN-R2 | **PASS_RECONCILIATION** if other checks pass |

A **PASS_RECONCILIATION** result only confirms that the summary equals the detail under the contract. It **does not by itself prove that source amounts match an independent ledger**, that all DQ dimensions PASS, or that publication actually succeeded.


## 4. Preparing Reconciliation: Data Contract and Evidence

### 4.1. Locking the Eligible Population Before GROUP BY

In the fixture, an order is eligible when:

- It belongs to **source snapshot ORDERS-S1** which is FINAL.
- It has **order_status = POSTED**.
- It has **currency = USD** and the amount is interpreted in USD.
- Its `event_at` falls within **[2026-11-20T00:00Z, 2026-11-22T00:00Z)**.
- Its logical `order_id` is in the independently finalized **manifest M1**.
- It is counted **exactly once per logical order_id**, not per delivery attempt or join row.

**O113 CANCELLED is excluded by business contract**, not missing data. If O105 POSTED disappears, you must not automatically lower the expected denominator from 12 to 11.

### 4.2. Units and Exact Decimals

For USD with two decimal places, PostgreSQL uses **NUMERIC(12,2)**, not FLOAT/DOUBLE, to verify exact monetary equality. With multiple currencies, do not sum USD/EUR/VND directly; split by currency or use an FX rate contract with source/time/version.

For each group \(g\):

\[
\Delta_g=
\operatorname{summaryAmount}_g
-\operatorname{detailAmount}_g.
\]

The fixture requires **absolute delta = 0.00**. If rounding, taxes, or FX apply, any tolerance must be versioned and approved. Never use an arbitrarily large tolerance to mask real discrepancies.

### 4.3. Reconciling Key Sets, Not Just Group Counts

Let:

- \(D\) be the business key set after `GROUP BY` on eligible detail.
- \(A\) be the key set in the summary.
- \(E\) be the expected key set from `calendar × allowed channel`.

You must verify \(D=E\), \(A=E\), **exactly one physical summary row per business key**, and matching **COUNT/SUM** for every key. If the business contract allows groups with `amount=0` to be omitted from the summary, that must be explicitly defined in the rule version; this fixture requires all six groups to be present.

A1 is missing STORE/20 but has KIOSK/20: \(|A|=|E|=6\) does not mean \(A=E\).

### 4.4. NULL Is Not Automatically Zero

In a `FULL OUTER JOIN`:

- Key only in detail: **MISSING_GROUP_IN_SUMMARY**.
- Key only in summary: **EXTRA_GROUP_IN_SUMMARY**.
- Both present, different amount: **AMOUNT_MISMATCH**.
- Both present, different `order_count`: **COUNT_MISMATCH**.
- Key has two physical summary rows: **DUPLICATE_SUMMARY_KEY**, even if the two rows sum to the right value.
- Source or summary not yet FINAL: **PENDING/UNKNOWN**, do not conclude missing yet.

Check **presence first**, then compare numbers. **COALESCE** should only be used to compute a diagnostic delta after presence flags are recorded, never to turn an absent group into a valid group with `amount=0`.

### 4.5. Net Delta Equals 0 While Absolute Discrepancy Is Large

Both totals equal 720, yet when computing per-group deltas (with missing values mapped to zero **strictly for diagnostic calculation**):

\[
\operatorname{netDelta}=+5-100+100-5=\mathbf{0}.
\]

\[
\operatorname{grossAbsoluteDelta}
=|5|+|{-100}|+|100|+|{-5}|
=\mathbf{210.00\ USD}.
\]

This is the magnitude of **per-group** discrepancies; it does not mean a net loss of 210 USD. It helps uncover self-canceling errors even when global SUM does not change.

### 4.6. Evidence by Scope and Lineage

~~~text
reconciliation_run_id / batch_id / source_snapshot_id
source_final / aggregate_snapshot_id / aggregate_final
built_from_source_id / rule_version / checker_build
expected_manifest_id / expected_group_keys
currency / comparison_timezone / window_start / window_end
eligible_count / source_group_count / physical_summary_rows
distinct_summary_keys / numerator / denominator
detail_amount / aggregate_amount / net_delta / gross_abs_delta
group_status / count_delta / amount_delta / affected_group_key
missing_groups / extra_groups / duplicate_summary_keys
execution_status / as_of / evidence_ref / artifact_digest
decision / owner / correction_snapshot_id / approval
~~~

Separate the **quality result** from the **governance decision/publication**. A1 has reconciliation FAIL even though global SUM equals 720; never flip FAIL to PASS just because a dashboard sees one matching grand total.


## 5. PostgreSQL: Setting Up Source, Manifest, and Snapshots

All SQL from here on uses **PostgreSQL 15+**, with **TEMP** tables and views within the same session. Run the subsections in order. The statements use only synthetic data and **must not be run on production**. Timestamps are kept in UTC; one faulty summary version A1 is intentionally included to test detection capability.

### 5.1. Declaring Contract, Manifest, and Expected Groups

~~~sql
CREATE TEMP TABLE dq_recon_contract (
    batch_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    source_final boolean NOT NULL,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    expected_eligible_orders integer NOT NULL,
    currency text NOT NULL,
    rule_version text NOT NULL,
    CHECK (window_end > window_start),
    CHECK (expected_eligible_orders > 0)
);

INSERT INTO dq_recon_contract VALUES (
    'ORDERS-RECON-20261120-21',
    'ORDERS-S1',
    true,
    '2026-11-20 00:00:00+00',
    '2026-11-22 00:00:00+00',
    12,
    'USD',
    'order-daily-channel-v1'
);

CREATE TEMP TABLE dq_recon_expected_orders (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (batch_id,order_id)
);

-- Fixture manifest independent of actual detail rows.
INSERT INTO dq_recon_expected_orders
SELECT 'ORDERS-RECON-20261120-21',
       'O' || n::text
FROM generate_series(101,112) AS n;

CREATE TEMP TABLE dq_recon_allowed_days (
    event_date_utc date PRIMARY KEY
);

INSERT INTO dq_recon_allowed_days VALUES
('2026-11-20'),('2026-11-21');

CREATE TEMP TABLE dq_recon_allowed_channels (
    sales_channel text PRIMARY KEY
);

INSERT INTO dq_recon_allowed_channels VALUES
('WEB'),('APP'),('STORE');

CREATE TEMP VIEW dq_recon_expected_groups AS
SELECT d.event_date_utc, c.sales_channel, 'USD'::text AS currency
FROM dq_recon_allowed_days AS d
CROSS JOIN dq_recon_allowed_channels AS c;
~~~

The expected key inventory is defined **prior to and independently of the current summaries**. In production, required groups may come from a contract or business calendar; if a group may legitimately be absent when `count=0`, policy must clearly specify how empty groups are handled.

### 5.2. Storing the Detail Table at the Right Grain

~~~sql
CREATE TEMP TABLE dq_recon_detail (
    source_snapshot_id text NOT NULL,
    row_no integer NOT NULL,
    order_id text NOT NULL,
    event_at timestamptz NOT NULL,
    sales_channel text NOT NULL,
    currency text NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    order_status text NOT NULL CHECK (
        order_status IN ('POSTED','CANCELLED')
    ),
    PRIMARY KEY (source_snapshot_id,row_no)
);

INSERT INTO dq_recon_detail VALUES
('ORDERS-S1',1,'O101','2026-11-20 10:01:00+00','WEB','USD',100.00,'POSTED'),
('ORDERS-S1',2,'O102','2026-11-20 10:02:00+00','WEB','USD',50.00,'POSTED'),
('ORDERS-S1',3,'O103','2026-11-20 10:03:00+00','APP','USD',80.00,'POSTED'),
('ORDERS-S1',4,'O104','2026-11-20 10:04:00+00','APP','USD',20.00,'POSTED'),
('ORDERS-S1',5,'O105','2026-11-20 10:05:00+00','STORE','USD',60.00,'POSTED'),
('ORDERS-S1',6,'O106','2026-11-20 10:06:00+00','STORE','USD',40.00,'POSTED'),
('ORDERS-S1',7,'O107','2026-11-21 10:01:00+00','WEB','USD',120.00,'POSTED'),
('ORDERS-S1',8,'O108','2026-11-21 10:02:00+00','WEB','USD',30.00,'POSTED'),
('ORDERS-S1',9,'O109','2026-11-21 10:03:00+00','APP','USD',70.00,'POSTED'),
('ORDERS-S1',10,'O110','2026-11-21 10:04:00+00','APP','USD',50.00,'POSTED'),
('ORDERS-S1',11,'O111','2026-11-21 10:05:00+00','STORE','USD',90.00,'POSTED'),
('ORDERS-S1',12,'O112','2026-11-21 10:06:00+00','STORE','USD',10.00,'POSTED'),
('ORDERS-S1',13,'O113','2026-11-20 11:00:00+00','WEB','USD',999.00,'CANCELLED');
~~~

The `PRIMARY KEY` is **(source_snapshot_id,row_no)** so duplicate logical order IDs can be detected through profiling. Placing a unique constraint directly on `order_id` in the raw table blocks duplicates at ingest, but can **hide how many delivery attempts occurred**; keep raw attempts separate and maintain accepted logical orders with a managed unique key.

### 5.3. Declaring Two Aggregate Snapshots

~~~sql
CREATE TEMP TABLE dq_recon_agg_snapshots (
    aggregate_snapshot_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    aggregate_final boolean NOT NULL,
    rule_version text NOT NULL,
    built_at timestamptz NOT NULL,
    supersedes_aggregate_snapshot_id text
);

INSERT INTO dq_recon_agg_snapshots VALUES
(
 'AGG-A1','ORDERS-S1',true,'order-daily-channel-v1',
 '2026-11-22 06:10:00+00',NULL
),
(
 'AGG-A2','ORDERS-S1',true,'order-daily-channel-v1',
 '2026-11-22 07:00:00+00','AGG-A1'
);

CREATE TEMP TABLE dq_recon_summary_rows (
    aggregate_snapshot_id text NOT NULL,
    physical_row_id text NOT NULL,
    event_date_utc date NOT NULL,
    sales_channel text NOT NULL,
    currency text NOT NULL,
    order_count integer NOT NULL CHECK (order_count >= 0),
    amount_sum numeric(12,2) NOT NULL,
    PRIMARY KEY (aggregate_snapshot_id,physical_row_id)
);
~~~

We do not put `UNIQUE(aggregate_snapshot_id,date,channel,currency)` **in the raw fixture** because we intentionally introduce a duplicate group in A1 to teach how to detect it. In real published summary tables, **unique business grain** should be enforced at the staging gate/constraint so faults cannot slip through.

### 5.4. Faulty AGG-A1 Where the Batch Total Still Matches

~~~sql
INSERT INTO dq_recon_summary_rows VALUES
('AGG-A1','A1-01','2026-11-20','WEB','USD',2,150.00),
('AGG-A1','A1-02','2026-11-20','APP','USD',2,105.00),
('AGG-A1','A1-03','2026-11-20','KIOSK','USD',2,100.00),
('AGG-A1','A1-04','2026-11-21','WEB','USD',1,100.00),
('AGG-A1','A1-05','2026-11-21','WEB','USD',1,45.00),
('AGG-A1','A1-06','2026-11-21','APP','USD',2,120.00),
('AGG-A1','A1-07','2026-11-21','STORE','USD',2,100.00);
~~~

### 5.5. Corrected AGG-A2 Following the Contract

~~~sql
INSERT INTO dq_recon_summary_rows VALUES
('AGG-A2','A2-01','2026-11-20','WEB','USD',2,150.00),
('AGG-A2','A2-02','2026-11-20','APP','USD',2,100.00),
('AGG-A2','A2-03','2026-11-20','STORE','USD',2,100.00),
('AGG-A2','A2-04','2026-11-21','WEB','USD',2,150.00),
('AGG-A2','A2-05','2026-11-21','APP','USD',2,120.00),
('AGG-A2','A2-06','2026-11-21','STORE','USD',2,100.00);
~~~

A1 and A2 have **different identities and lineage**. Do not `UPDATE` A1 into A2, because doing so destroys evidence of a failed reconciliation and makes past decisions irreproducible.

### 5.6. Profiling Row Counts, Raw Totals, and Eligibility

~~~sql
SELECT
    count(*) AS raw_rows,
    count(*) FILTER (
        WHERE order_status='POSTED'
    ) AS posted_rows,
    count(*) FILTER (
        WHERE order_status='CANCELLED'
    ) AS cancelled_rows,
    sum(amount_usd) AS raw_amount,
    sum(amount_usd) FILTER (
        WHERE order_status='POSTED'
    ) AS eligible_amount
FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1';
~~~

Expected:

~~~text
raw_rows = 13
posted_rows = 12
cancelled_rows = 1
raw_amount = 1719.00
eligible_amount = 720.00
~~~

### 5.7. Eligible Detail View with Unified Timezone

~~~sql
CREATE TEMP VIEW dq_recon_eligible_detail AS
SELECT
    d.source_snapshot_id,
    d.order_id,
    (d.event_at AT TIME ZONE 'UTC')::date
        AS event_date_utc,
    d.event_at,
    d.sales_channel,
    d.currency,
    d.amount_usd
FROM dq_recon_detail AS d
JOIN dq_recon_contract AS c
  ON c.source_snapshot_id=d.source_snapshot_id
WHERE d.order_status='POSTED'
  AND d.event_at >= c.window_start
  AND d.event_at < c.window_end;
~~~

**Do not filter `currency=USD` in this view**, so that a `POSTED` order sent with the wrong currency can be detected rather than silently dropped from the denominator. Gates in the following sections verify that all eligible orders have currency `USD`, belong to allowed channels, and have a source ID set matching the manifest.

### 5.8. Eligibility, Manifest, and Source Identity Check View

~~~sql
CREATE TEMP VIEW dq_recon_source_integrity AS
SELECT
    c.batch_id,
    c.source_snapshot_id,
    c.source_final,
    c.expected_eligible_orders,
    (SELECT count(*)
     FROM dq_recon_expected_orders AS x
     WHERE x.batch_id=c.batch_id) AS manifest_ids,
    (SELECT count(*)
     FROM dq_recon_eligible_detail) AS eligible_rows,
    (SELECT count(DISTINCT order_id)
     FROM dq_recon_eligible_detail) AS distinct_eligible_ids,
    (SELECT count(*)
     FROM dq_recon_expected_orders AS x
     WHERE x.batch_id=c.batch_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_recon_eligible_detail AS d
           WHERE d.order_id=x.order_id
       )) AS missing_expected_orders,
    (SELECT count(DISTINCT d.order_id)
     FROM dq_recon_eligible_detail AS d
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_recon_expected_orders AS x
         WHERE x.batch_id=c.batch_id
           AND x.order_id=d.order_id
     )) AS unexpected_eligible_orders,
    (SELECT count(*)
     FROM dq_recon_eligible_detail AS d
     WHERE d.currency IS DISTINCT FROM c.currency)
       AS bad_currency_rows,
    (SELECT count(*)
     FROM dq_recon_eligible_detail AS d
     WHERE NOT EXISTS (
         SELECT 1 FROM dq_recon_allowed_channels AS a
         WHERE a.sales_channel=d.sales_channel
     )) AS unknown_channel_rows
FROM dq_recon_contract AS c;
~~~

~~~sql
SELECT * FROM dq_recon_source_integrity;
~~~

Expected:

~~~text
expected_eligible_orders=12
manifest_ids=12
eligible_rows=12
distinct_eligible_ids=12
missing_expected_orders=0
unexpected_eligible_orders=0
bad_currency_rows=0
unknown_channel_rows=0
source_final=true
~~~

**`COUNT(DISTINCT order_id)=12`** combined with **`eligible_rows=12`** ensures there are no duplicate accepted order IDs in the fixture, but you must also check expected/extra IDs; if one ID is lost and another ID is added, the count can still equal 12.


## 6. PostgreSQL: Grain-Level Reconciliation Using FULL OUTER JOIN

### 6.1. Re-aggregating the Detail Table into a Group-Level Oracle

~~~sql
CREATE TEMP VIEW dq_recon_detail_groups AS
SELECT
    source_snapshot_id,
    event_date_utc,
    sales_channel,
    currency,
    count(*)::bigint AS detail_order_count,
    count(DISTINCT order_id)::bigint
        AS distinct_detail_orders,
    sum(amount_usd) AS detail_amount_sum
FROM dq_recon_eligible_detail
GROUP BY
    source_snapshot_id,
    event_date_utc,
    sales_channel,
    currency;
~~~

~~~sql
SELECT
    event_date_utc,sales_channel,currency,
    detail_order_count,detail_amount_sum
FROM dq_recon_detail_groups
ORDER BY event_date_utc,sales_channel;
~~~

Expected: six groups exactly matching Table 3.3; **total `detail_count=12`**, **`SUM(detail_amount_sum)=720.00`**.

### 6.2. Grouping Summary Rows to Detect Duplicate Physical Keys

~~~sql
CREATE TEMP VIEW dq_recon_summary_groups AS
SELECT
    aggregate_snapshot_id,
    event_date_utc,
    sales_channel,
    currency,
    count(*)::integer AS physical_summary_rows,
    sum(order_count)::bigint AS summary_order_count,
    sum(amount_sum) AS summary_amount_sum
FROM dq_recon_summary_rows
GROUP BY
    aggregate_snapshot_id,
    event_date_utc,
    sales_channel,
    currency;
~~~

~~~sql
SELECT
    aggregate_snapshot_id,
    event_date_utc,
    sales_channel,
    physical_summary_rows,
    summary_order_count,
    summary_amount_sum
FROM dq_recon_summary_groups
ORDER BY aggregate_snapshot_id,event_date_utc,sales_channel;
~~~

For **AGG-A1 on Nov 21 WEB**, the `GROUP BY` output is **`physical_summary_rows=2, summary_order_count=2, summary_amount_sum=145.00`**. Because `GROUP BY` collapses duplicate keys out of the output row count, it is essential to retain **`physical_summary_rows`** to flag uniqueness violations under the contract.

### 6.3. Comparing Each Group While Preserving Two Separate Presence Flags

~~~sql
CREATE TEMP VIEW dq_recon_group_comparison AS
SELECT
    a.aggregate_snapshot_id,
    a.source_snapshot_id,
    q.event_date_utc,
    q.sales_channel,
    q.currency,
    q.detail_present,
    q.summary_present,
    q.detail_order_count,
    q.summary_order_count,
    q.detail_amount_sum,
    q.summary_amount_sum,
    q.physical_summary_rows,
    CASE
        WHEN q.detail_present AND q.summary_present
          THEN q.summary_order_count - q.detail_order_count
        ELSE NULL
    END AS matched_count_delta,
    CASE
        WHEN q.detail_present AND q.summary_present
          THEN q.summary_amount_sum - q.detail_amount_sum
        ELSE NULL
    END AS matched_amount_delta,
    -- Use zero only in diagnostic delta, do not fake presence.
    coalesce(q.summary_amount_sum,0)
      - coalesce(q.detail_amount_sum,0)
        AS diagnostic_amount_delta,
    coalesce(q.physical_summary_rows,0) > 1
        AS duplicated_summary_key,
    CASE
        WHEN NOT q.detail_present
            THEN 'EXTRA_GROUP_IN_SUMMARY'
        WHEN NOT q.summary_present
            THEN 'MISSING_GROUP_IN_SUMMARY'
        WHEN q.summary_order_count
                IS DISTINCT FROM q.detail_order_count
         AND q.summary_amount_sum
                IS DISTINCT FROM q.detail_amount_sum
            THEN 'COUNT_AND_AMOUNT_MISMATCH'
        WHEN q.summary_order_count
                IS DISTINCT FROM q.detail_order_count
            THEN 'COUNT_MISMATCH'
        WHEN q.summary_amount_sum
                IS DISTINCT FROM q.detail_amount_sum
            THEN 'AMOUNT_MISMATCH'
        WHEN q.physical_summary_rows > 1
            THEN 'DUPLICATE_SUMMARY_KEY'
        ELSE 'PASS'
    END AS primary_verdict
FROM dq_recon_agg_snapshots AS a
CROSS JOIN LATERAL (
    SELECT
        coalesce(d.event_date_utc,s.event_date_utc)
            AS event_date_utc,
        coalesce(d.sales_channel,s.sales_channel)
            AS sales_channel,
        coalesce(d.currency,s.currency)
            AS currency,
        (d.event_date_utc IS NOT NULL)
            AS detail_present,
        (s.event_date_utc IS NOT NULL)
            AS summary_present,
        d.detail_order_count,
        s.summary_order_count,
        d.detail_amount_sum,
        s.summary_amount_sum,
        s.physical_summary_rows
    FROM (
        SELECT *
        FROM dq_recon_detail_groups
        WHERE source_snapshot_id=a.source_snapshot_id
    ) AS d
    FULL OUTER JOIN (
        SELECT *
        FROM dq_recon_summary_groups
        WHERE aggregate_snapshot_id=a.aggregate_snapshot_id
    ) AS s
      ON s.event_date_utc=d.event_date_utc
     AND s.sales_channel=d.sales_channel
     AND s.currency=d.currency
) AS q;
~~~

The advantage of **`CROSS JOIN LATERAL`** is that for each snapshot A1/A2, the `FULL JOIN` pulls only the **detail for the matching source snapshot** and the **summary for the matching aggregate snapshot**. It will not accidentally compare A2 rows against A1.

**The `duplicated_summary_key` flag is kept independent** of `primary_verdict`. For A1 WEB/21, `primary_verdict` is **AMOUNT_MISMATCH**, yet the duplicate flag is also `true`. A real incident can have multiple reason codes, and you should not force choosing only a single error.

### 6.4. Listing Mismatched Groups Directly

~~~sql
SELECT
    event_date_utc,sales_channel,
    detail_present,summary_present,
    detail_order_count,summary_order_count,
    detail_amount_sum,summary_amount_sum,
    matched_amount_delta,
    diagnostic_amount_delta,
    duplicated_summary_key,
    primary_verdict
FROM dq_recon_group_comparison
WHERE aggregate_snapshot_id='AGG-A1'
  AND (
      primary_verdict <> 'PASS'
      OR duplicated_summary_key
  )
ORDER BY event_date_utc,sales_channel;
~~~

Expected **four rows**:

| Date | Channel | Discrepancy Type | Diagnostic Delta |
|---|---|---|---:|
| Nov 20 | APP | AMOUNT_MISMATCH | +5.00 |
| Nov 20 | KIOSK | EXTRA_GROUP_IN_SUMMARY | +100.00 |
| Nov 20 | STORE | MISSING_GROUP_IN_SUMMARY | −100.00 |
| Nov 21 | WEB | AMOUNT_MISMATCH; duplicate flag=true | −5.00 |

The sum of group deltas is **0**, while the sum of absolute deltas is **210.00**. A1 has three PASS groups: Nov 20 WEB, Nov 21 APP, and Nov 21 STORE.

### 6.5. Independent Required Group Inventory Check

A dangerous failure mode: both the detail table **and** the summary table are missing the same group; a two-sided `FULL JOIN` will not emit a row for a group absent on both sides. You need an independent inventory **E**:

~~~sql
CREATE TEMP VIEW dq_recon_group_inventory_guard AS
SELECT
    a.aggregate_snapshot_id,
    (SELECT count(*)
     FROM dq_recon_expected_groups AS x
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_recon_detail_groups AS d
         WHERE d.source_snapshot_id=a.source_snapshot_id
           AND d.event_date_utc=x.event_date_utc
           AND d.sales_channel=x.sales_channel
           AND d.currency=x.currency
     )) AS missing_expected_detail_groups,
    (SELECT count(*)
     FROM dq_recon_expected_groups AS x
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_recon_summary_groups AS s
         WHERE s.aggregate_snapshot_id=a.aggregate_snapshot_id
           AND s.event_date_utc=x.event_date_utc
           AND s.sales_channel=x.sales_channel
           AND s.currency=x.currency
     )) AS missing_expected_summary_groups,
    (SELECT count(*)
     FROM dq_recon_detail_groups AS d
     WHERE d.source_snapshot_id=a.source_snapshot_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_recon_expected_groups AS x
           WHERE x.event_date_utc=d.event_date_utc
             AND x.sales_channel=d.sales_channel
             AND x.currency=d.currency
       )) AS unexpected_detail_groups,
    (SELECT count(*)
     FROM dq_recon_summary_groups AS s
     WHERE s.aggregate_snapshot_id=a.aggregate_snapshot_id
       AND NOT EXISTS (
           SELECT 1
           FROM dq_recon_expected_groups AS x
           WHERE x.event_date_utc=s.event_date_utc
             AND x.sales_channel=s.sales_channel
             AND x.currency=s.currency
       )) AS unexpected_summary_groups
FROM dq_recon_agg_snapshots AS a;
~~~

~~~sql
SELECT * FROM dq_recon_group_inventory_guard
ORDER BY aggregate_snapshot_id;
~~~

Expected:

~~~text
snapshot  missing_detail  missing_summary  unexpected_detail  unexpected_summary
AGG-A1         0                 1                0                  1
AGG-A2         0                 0                0                  0
~~~

A1 is missing STORE/20 and has extra KIOSK/20. A2 matches the entire expected key inventory. In real systems, the expected group set may differ from a Cartesian product; what matters is that it is **defined by a contract independent of actual summaries**.

### 6.6. Comparing Global COUNT and SUM Without Using Them as the Sole Gate

~~~sql
SELECT
    aggregate_snapshot_id,
    count(*)::bigint AS physical_summary_rows,
    count(DISTINCT (
        event_date_utc,sales_channel,currency
    ))::bigint AS distinct_summary_keys,
    sum(order_count) AS reported_order_count,
    sum(amount_sum) AS reported_amount
FROM dq_recon_summary_rows
GROUP BY aggregate_snapshot_id
ORDER BY aggregate_snapshot_id;
~~~

~~~text
aggregate  physical_rows  distinct_keys  reported_orders  reported_amount
AGG-A1           7              6              12             720.00
AGG-A2           6              6              12             720.00
~~~

Both A1 and A2 match the source on global values. Only A2 has the right **physical grain cardinality and key-level parity**.

### 6.7. Daily Delta Analysis and Gross Discrepancy Metric

~~~sql
SELECT
    aggregate_snapshot_id,
    event_date_utc,
    sum(coalesce(detail_amount_sum,0))
        AS detail_amount,
    sum(coalesce(summary_amount_sum,0))
        AS summary_amount,
    sum(diagnostic_amount_delta) AS net_delta,
    sum(abs(diagnostic_amount_delta)) AS gross_abs_delta,
    count(*) FILTER (
        WHERE primary_verdict <> 'PASS'
    ) AS mismatched_keys,
    count(*) FILTER (
        WHERE duplicated_summary_key
    ) AS duplicate_summary_keys
FROM dq_recon_group_comparison
GROUP BY aggregate_snapshot_id,event_date_utc
ORDER BY aggregate_snapshot_id,event_date_utc;
~~~

Expected:

| Snapshot | Date | Detail | Summary | Net delta | Gross abs delta |
|---|---|---:|---:|---:|---:|
| A1 | Nov 20 | 350 | 355 | +5 | **205** |
| A1 | Nov 21 | 370 | 365 | −5 | **5** |
| A2 | Nov 20 | 350 | 350 | 0 | 0 |
| A2 | Nov 21 | 370 | 370 | 0 | 0 |

Notice Nov 20 gross absolute discrepancy = \(|+5|+|+100|+|-100|=205\), even though net delta is only +5. Nov 21 has gross = 5. Total gross across A1 = 210.

### 6.8. Half-Open Check on the Event-Time Window

An event at **2026-11-21T23:59:59Z** belongs to Nov 21; an event at exactly **2026-11-22T00:00:00Z** falls outside the batch. Use **`event_at >= window_start AND event_at < window_end`** to avoid double-counting at period boundaries. Do not compare up to `23:59:59` when timestamps have fractional seconds.

If the business wants dates in **Asia/Ho_Chi_Minh** instead of UTC, you must update **both the detail and summary contracts** to a versioned local business day. Never change the timezone on just one side and call the resulting delta a data error.


## 7. PostgreSQL: Aggregating Verdicts and the Release Gate

### 7.1. Per-Version Reconciliation Metrics

~~~sql
CREATE TEMP VIEW dq_recon_aggregate_checks AS
SELECT
    aggregate_snapshot_id,
    count(*)::integer AS compared_group_keys,
    count(*) FILTER (
        WHERE primary_verdict <> 'PASS'
    )::integer AS mismatched_group_keys,
    count(*) FILTER (
        WHERE duplicated_summary_key
    )::integer AS duplicated_summary_keys,
    count(*) FILTER (
        WHERE NOT detail_present
    )::integer AS extra_summary_keys,
    count(*) FILTER (
        WHERE NOT summary_present
    )::integer AS missing_summary_keys,
    sum(diagnostic_amount_delta) AS net_amount_delta,
    sum(abs(diagnostic_amount_delta)) AS gross_abs_delta
FROM dq_recon_group_comparison
GROUP BY aggregate_snapshot_id;
~~~

~~~sql
SELECT *
FROM dq_recon_aggregate_checks
ORDER BY aggregate_snapshot_id;
~~~

Expected:

~~~text
snapshot compared mismatched duplicate extra missing net_delta gross_abs_delta
AGG-A1       7         4        1      1       1       0.00          210.00
AGG-A2       6         0        0      0       0       0.00            0.00
~~~

A1's **mismatched group key count = 4** does not mean four faulty orders; a single group can contain many orders. Do not treat a group-level mismatch rate as an event-level failure rate. Identifying individual affected orders requires comparing detail against a source/reference audit at the proper grain.

### 7.2. Composite Gate Checking Completeness, Lineage, and All Groups

~~~sql
CREATE TEMP VIEW dq_recon_release_gate AS
SELECT
    a.aggregate_snapshot_id,
    a.source_snapshot_id,
    c.batch_id,
    a.aggregate_final,
    c.source_final,
    a.rule_version,
    s.expected_eligible_orders,
    s.manifest_ids,
    s.eligible_rows,
    s.distinct_eligible_ids,
    s.missing_expected_orders,
    s.unexpected_eligible_orders,
    s.bad_currency_rows,
    s.unknown_channel_rows,
    g.missing_expected_detail_groups,
    g.missing_expected_summary_groups,
    g.unexpected_detail_groups,
    g.unexpected_summary_groups,
    k.compared_group_keys,
    k.mismatched_group_keys,
    k.duplicated_summary_keys,
    k.net_amount_delta,
    k.gross_abs_delta,
    CASE
        WHEN NOT c.source_final OR NOT a.aggregate_final
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN a.source_snapshot_id
                IS DISTINCT FROM c.source_snapshot_id
          OR a.rule_version
                IS DISTINCT FROM c.rule_version
            THEN 'BLOCKED_LINEAGE'
        WHEN s.manifest_ids <> c.expected_eligible_orders
          OR s.eligible_rows <> c.expected_eligible_orders
          OR s.distinct_eligible_ids
                <> c.expected_eligible_orders
          OR s.missing_expected_orders > 0
          OR s.unexpected_eligible_orders > 0
          OR s.bad_currency_rows > 0
          OR s.unknown_channel_rows > 0
            THEN 'BLOCKED_SOURCE_POPULATION'
        WHEN g.missing_expected_detail_groups > 0
          OR g.missing_expected_summary_groups > 0
          OR g.unexpected_detail_groups > 0
          OR g.unexpected_summary_groups > 0
          OR k.mismatched_group_keys > 0
          OR k.duplicated_summary_keys > 0
          OR k.net_amount_delta <> 0
          OR k.gross_abs_delta <> 0
            THEN 'BLOCKED_RECONCILIATION'
        ELSE 'PASS_RECONCILIATION'
    END AS reconciliation_state
FROM dq_recon_agg_snapshots AS a
CROSS JOIN dq_recon_contract AS c
CROSS JOIN dq_recon_source_integrity AS s
JOIN dq_recon_group_inventory_guard AS g
  ON g.aggregate_snapshot_id=a.aggregate_snapshot_id
JOIN dq_recon_aggregate_checks AS k
  ON k.aggregate_snapshot_id=a.aggregate_snapshot_id;
~~~

~~~sql
SELECT
    aggregate_snapshot_id,
    eligible_rows,
    compared_group_keys,
    mismatched_group_keys,
    duplicated_summary_keys,
    gross_abs_delta,
    reconciliation_state
FROM dq_recon_release_gate
ORDER BY aggregate_snapshot_id;
~~~

Expected:

~~~text
AGG-A1  eligible=12  keys=7  mismatched=4  duplicate=1  gross=210.00
        reconciliation_state=BLOCKED_RECONCILIATION

AGG-A2  eligible=12  keys=6  mismatched=0  duplicate=0  gross=0.00
        reconciliation_state=PASS_RECONCILIATION
~~~

**PASS_RECONCILIATION is a strictly scoped result**: A2's data matches the ORDERS-S1 detail table under the contract. It does not by itself prove that source ORDERS-S1 is accurate against an external ledger, nor does it mean a publisher has delivered A2 to consumers.

### 7.3. Precedence Rules for Insufficient-Evidence Verdicts

The evaluation gate should not report **MISSING_GROUP** when the source or summary is **not yet FINAL**: in that case, the right status is **UNKNOWN_NOT_FINAL**. Likewise, an aggregate built against a different `source_snapshot` or `rule_version` must be **BLOCKED_LINEAGE**, never allowed to PASS even if the SUMs happen to match.

Illustrative precedence order:

~~~text
UNKNOWN_NOT_FINAL
  > BLOCKED_LINEAGE
  > BLOCKED_SOURCE_POPULATION
  > BLOCKED_RECONCILIATION
  > PASS_RECONCILIATION
~~~

The symbols above indicate the **evaluation order of the `CASE` branches**, not a universal severity ranking across all systems. For multi-error real data, record all reason codes alongside the primary status.

### 7.4. Why Does the Gate Need to Check Both Aggregate Snapshot and Rule Version?

If A2 were built from a different source S2 instead of ORDERS-S1 and its total still equaled 720, comparing that summary against S1 detail **does not share the same snapshot** and is invalid as reconciliation evidence. If new aggregation logic excludes chargebacks differently from rule v1, arithmetic equality cannot be used to conclude the two measures are compatible.

Therefore, beyond the data itself, you must record **lineage**: batch, source snapshot, summary snapshot, rule version, timezone, currency, eligible status, watermark, source final flag, and evaluator build.

## 8. Independent Oracle, Mutation Tests, and Regression

### 8.1. Declaring Golden Results per Business Key

A test should never take **actual `group_comparison` as expected** and compare it only against itself. Below is a literal oracle declared independently from the fixture.

~~~sql
CREATE TEMP TABLE dq_recon_golden_groups (
    aggregate_snapshot_id text NOT NULL,
    event_date_utc date NOT NULL,
    sales_channel text NOT NULL,
    expected_verdict text NOT NULL,
    expected_delta numeric(12,2) NOT NULL,
    expected_duplicate boolean NOT NULL,
    PRIMARY KEY (
        aggregate_snapshot_id,event_date_utc,sales_channel
    )
);

INSERT INTO dq_recon_golden_groups VALUES
('AGG-A1','2026-11-20','WEB','PASS',0.00,false),
('AGG-A1','2026-11-20','APP','AMOUNT_MISMATCH',5.00,false),
('AGG-A1','2026-11-20','STORE','MISSING_GROUP_IN_SUMMARY',-100.00,false),
('AGG-A1','2026-11-20','KIOSK','EXTRA_GROUP_IN_SUMMARY',100.00,false),
('AGG-A1','2026-11-21','WEB','AMOUNT_MISMATCH',-5.00,true),
('AGG-A1','2026-11-21','APP','PASS',0.00,false),
('AGG-A1','2026-11-21','STORE','PASS',0.00,false),
('AGG-A2','2026-11-20','WEB','PASS',0.00,false),
('AGG-A2','2026-11-20','APP','PASS',0.00,false),
('AGG-A2','2026-11-20','STORE','PASS',0.00,false),
('AGG-A2','2026-11-21','WEB','PASS',0.00,false),
('AGG-A2','2026-11-21','APP','PASS',0.00,false),
('AGG-A2','2026-11-21','STORE','PASS',0.00,false);
~~~

### 8.2. FULL JOIN Between Golden and Actual

~~~sql
CREATE TEMP VIEW dq_recon_golden_mismatches AS
SELECT
    coalesce(e.aggregate_snapshot_id,a.aggregate_snapshot_id)
        AS aggregate_snapshot_id,
    coalesce(e.event_date_utc,a.event_date_utc)
        AS event_date_utc,
    coalesce(e.sales_channel,a.sales_channel)
        AS sales_channel,
    e.expected_verdict,
    a.primary_verdict AS actual_verdict,
    e.expected_delta,
    a.diagnostic_amount_delta AS actual_delta,
    e.expected_duplicate,
    a.duplicated_summary_key AS actual_duplicate
FROM dq_recon_golden_groups AS e
FULL JOIN dq_recon_group_comparison AS a
  ON a.aggregate_snapshot_id=e.aggregate_snapshot_id
 AND a.event_date_utc=e.event_date_utc
 AND a.sales_channel=e.sales_channel
 AND a.currency='USD'
WHERE e.expected_verdict
        IS DISTINCT FROM a.primary_verdict
   OR e.expected_delta
        IS DISTINCT FROM a.diagnostic_amount_delta
   OR e.expected_duplicate
        IS DISTINCT FROM a.duplicated_summary_key;
~~~

~~~sql
SELECT * FROM dq_recon_golden_mismatches
ORDER BY aggregate_snapshot_id,event_date_utc,sales_channel;
~~~

Expected **0 rows**. Note that if actual contains a group with a currency other than USD, the `FULL JOIN` condition will not match and that row becomes an **extra actual row**, detected because the expected fields are `NULL`.

### 8.3. Oracle for the Two Release States

~~~sql
CREATE TEMP TABLE dq_recon_golden_runs (
    aggregate_snapshot_id text PRIMARY KEY,
    expected_reconciliation_state text NOT NULL,
    expected_mismatched_keys integer NOT NULL,
    expected_duplicate_keys integer NOT NULL,
    expected_gross_abs_delta numeric(12,2) NOT NULL
);

INSERT INTO dq_recon_golden_runs VALUES
('AGG-A1','BLOCKED_RECONCILIATION',4,1,210.00),
('AGG-A2','PASS_RECONCILIATION',0,0,0.00);

SELECT
    e.aggregate_snapshot_id,
    e.expected_reconciliation_state,
    a.reconciliation_state AS actual_state,
    e.expected_mismatched_keys,
    a.mismatched_group_keys,
    e.expected_duplicate_keys,
    a.duplicated_summary_keys,
    e.expected_gross_abs_delta,
    a.gross_abs_delta
FROM dq_recon_golden_runs AS e
FULL JOIN dq_recon_release_gate AS a
  ON a.aggregate_snapshot_id=e.aggregate_snapshot_id
WHERE e.expected_reconciliation_state
        IS DISTINCT FROM a.reconciliation_state
   OR e.expected_mismatched_keys
        IS DISTINCT FROM a.mismatched_group_keys
   OR e.expected_duplicate_keys
        IS DISTINCT FROM a.duplicated_summary_keys
   OR e.expected_gross_abs_delta
        IS DISTINCT FROM a.gross_abs_delta;
~~~

Expected **0 rows**. Do not loosen or tighten thresholds to "legitimize" A1: the oracle intentionally requires A1 to be BLOCKED and A2 to PASS.

### 8.4. End-of-Run Fixture Assertions

~~~sql
DO $$
BEGIN
    IF (SELECT count(*) FROM dq_recon_golden_groups) <> 13
       OR (SELECT count(*) FROM dq_recon_golden_mismatches) <> 0
    THEN
        RAISE EXCEPTION 'Golden group oracle mismatch';
    END IF;

    IF (SELECT reconciliation_state
        FROM dq_recon_release_gate
        WHERE aggregate_snapshot_id='AGG-A1')
        <> 'BLOCKED_RECONCILIATION'
    THEN
        RAISE EXCEPTION 'A1 must be blocked';
    END IF;

    IF (SELECT reconciliation_state
        FROM dq_recon_release_gate
        WHERE aggregate_snapshot_id='AGG-A2')
        <> 'PASS_RECONCILIATION'
    THEN
        RAISE EXCEPTION 'A2 should reconcile';
    END IF;
END $$;
~~~

The `DO` block is a regression test for the fixture, **not a permanent production rule policy**. For new datasets, the expected oracle must be reviewed and aligned with the new source and contract.


### 8.5. Mutation — Global Total Still Matches While Two A2 Groups Are Wrong

Inside a transaction, try changing **A2 Nov 20 APP by +5** and **A2 Nov 21 WEB by −5**:

~~~sql
BEGIN;

UPDATE dq_recon_summary_rows
SET amount_sum = 105.00
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-20'
  AND sales_channel='APP';

UPDATE dq_recon_summary_rows
SET amount_sum = 145.00
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-21'
  AND sales_channel='WEB';

SELECT
    sum(amount_sum) AS still_global_720
FROM dq_recon_summary_rows
WHERE aggregate_snapshot_id='AGG-A2';

SELECT
    mismatched_group_keys,
    net_amount_delta,
    gross_abs_delta,
    reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Expected: **global SUM is still 720**, yet **2 mismatched groups, net delta=0, gross_abs_delta=10**, and **BLOCKED_RECONCILIATION**. After `ROLLBACK`, A2 returns to PASS.

### 8.6. Mutation — Adding a Physical Summary Row with amount=0

~~~sql
BEGIN;

INSERT INTO dq_recon_summary_rows VALUES
(
 'AGG-A2','A2-07',
 '2026-11-20','WEB','USD',0,0.00
);

SELECT
    event_date_utc,sales_channel,
    physical_summary_rows,
    primary_verdict,
    duplicated_summary_key
FROM dq_recon_group_comparison
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-20'
  AND sales_channel='WEB';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

The sum and count for WEB/20 are still 150 and 2, but there are **two physical rows for the same business key**. Expected: **`primary_verdict=DUPLICATE_SUMMARY_KEY`**, duplicate flag `true`, and **BLOCKED_RECONCILIATION**. This proves you cannot grant PASS based only on COUNT/SUM after `GROUP BY`.

### 8.7. Mutation — Dropping One Group from A2

~~~sql
BEGIN;

DELETE FROM dq_recon_summary_rows
WHERE aggregate_snapshot_id='AGG-A2'
  AND event_date_utc='2026-11-20'
  AND sales_channel='STORE';

SELECT
    missing_expected_summary_groups
FROM dq_recon_group_inventory_guard
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Expected: **`missing_expected_summary_groups=1`**, verdict **BLOCKED_RECONCILIATION**, even if a dashboard only displays the remaining five groups and there are no data-type errors.

### 8.8. Mutation — Source Loses One Order While Summary Stays Unchanged

~~~sql
BEGIN;

DELETE FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1'
  AND order_id='O105';

SELECT
    eligible_rows,
    missing_expected_orders,
    distinct_eligible_ids
FROM dq_recon_source_integrity;

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Expected: **`eligible_rows=11, missing_expected_orders=1`**, gate **BLOCKED_SOURCE_POPULATION**. Never shrink the denominator from 12 to 11 and claim the data is complete.

### 8.9. Mutation — Summary Not Yet Finalized

~~~sql
BEGIN;

UPDATE dq_recon_agg_snapshots
SET aggregate_final=false
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Expected: **UNKNOWN_NOT_FINAL** even though all numeric values match. An unfinalized result is only provisional; wait for the watermark/manifest and completion timestamp before confirming PASS_FINAL.

### 8.10. Mutation — Mismatched Source Lineage

~~~sql
BEGIN;

UPDATE dq_recon_agg_snapshots
SET source_snapshot_id='ORDERS-S2'
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Expected: **BLOCKED_LINEAGE**. Do not assume source S2 is valid just because that snapshot might be produced in a backfill; the source must be recorded with the exact matching identity/lineage.

### 8.11. Mutation — Adding an Out-of-Scope Group with amount=0

~~~sql
BEGIN;

INSERT INTO dq_recon_summary_rows VALUES
(
 'AGG-A2','A2-08',
 '2026-11-20','KIOSK','USD',0,0.00
);

SELECT unexpected_summary_groups
FROM dq_recon_group_inventory_guard
WHERE aggregate_snapshot_id='AGG-A2';

SELECT reconciliation_state
FROM dq_recon_release_gate
WHERE aggregate_snapshot_id='AGG-A2';

ROLLBACK;
~~~

Expected: **`unexpected_summary_groups=1`** and **BLOCKED_RECONCILIATION**, even though the total is still 720. A new key with a zero sum still does not belong to the expected group universe.

### 8.12. Delivery Attempts Differ from Logical Orders

A repeatedly delivered event does not mean the business order should be accounted for twice. The accepted detail table in the fixture is assumed to guarantee logical identity; to test retries, create a temporary attempts table and **do not modify the finalized source table**:

~~~sql
BEGIN;

CREATE TEMP TABLE dq_recon_delivery_attempts
ON COMMIT DROP
AS
SELECT order_id,order_status,amount_usd
FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1';

INSERT INTO dq_recon_delivery_attempts
SELECT order_id,order_status,amount_usd
FROM dq_recon_detail
WHERE source_snapshot_id='ORDERS-S1'
  AND order_id='O103';

SELECT
    count(*) AS attempts_all,
    count(DISTINCT order_id) AS logical_order_ids,
    count(*) FILTER (WHERE order_status='POSTED')
        AS posted_attempts,
    count(DISTINCT order_id) FILTER (
        WHERE order_status='POSTED'
    ) AS posted_logical_orders
FROM dq_recon_delivery_attempts;

ROLLBACK;
~~~

Expected: **14 attempts, 13 distinct logical orders, 13 POSTED attempts, and 12 distinct POSTED logical orders**. Never run `SUM(amount_usd)` directly over raw attempts when the revenue metric requires **one effect per logical order**. Deduplicate by source namespace + stable order ID + correction/version semantics, while still preserving retry evidence.

### 8.13. Mandatory Test Assertions

The regression suite must verify:

- Source ORDERS-S1 is **FINAL**, with exactly **13 raw, 12 POSTED, and 1 CANCELLED**.
- Expected order manifest has **12 IDs O101..O112**, with no missing, extra, or duplicate accepted IDs.
- Detail SUM is **720.00**; raw SUM including O113 is **1,719.00**.
- Expected groups are six keys with totals **150/100/100 and 150/120/100**.
- A1 has **7 physical summary rows**, **6 distinct keys**, global count 12 / sum 720, yet **4 mismatched groups and 1 duplicate group**.
- A1 daily deltas are **+5 and −5**, net delta 0, `gross_abs_delta` 210.
- A1 gate is **BLOCKED_RECONCILIATION**.
- A2 has exact six physical groups, **0 mismatches, 0 duplicates, 0 missing/extra**, and gate **PASS_RECONCILIATION**.
- Golden group oracle has **13 expected rows** and **0 oracle mismatches**.
- Mutations introducing wrong/net-zero totals, zero-amount duplicates, missing rows, not-final flags, and wrong lineage all cause the gate to block or return UNKNOWN.
- Test results **must not replace** verification of upstream ledger accuracy and consumer publication.

## 9. Investigating Discrepancies for Root Cause

### 9.1. From Group Mismatch Back to Order IDs

A group delta of **+5** does not identify which order is wrong: one order's amount could be inflated, one order could be double-counted while another is dropped, or rounding could differ. From `(date, channel)`, drill down:

1. List the expected order IDs belonging to that group from the source snapshot.
2. Trace aggregate provenance/lineage back to source event IDs or execution stages.
3. Compare event-time window, eligible status, currency, amount, and rule version.
4. Check ingest attempts/deduplication, transform joins, and group-by dimensions.
5. Check source channel → summary channel mapping, especially STORE→KIOSK.
6. Distinguish a confirmed boundary from a suspected mechanism; do not blindly blame SQL `GROUP BY` just because the summary table is wrong.

A reconciliation mismatch only confirms that **two artifacts do not match under the contract**. Pinpointing the underlying mechanism requires evidence from pipeline transformations, code/config, reference versions, and replay.

### 9.2. Channel Mis-mapping While Total Matches

In A1, group STORE/20 disappears and KIOSK/20 appears with the same amount and count. This is a strong **channel mapping** signal worth investigating. However, do not jump to concluding the code contains `STORE→KIOSK`: the dimension lookup source could be wrong, the rule/contract version could differ, or a job could have written to the wrong table. Inspect transform lineage, mapping table effective dates, and the corresponding source records.

### 9.3. WEB/21 Has Two Summary Rows

Possible causes include:

- Incremental aggregation **appended two partials** without merging.
- A backfill overlapped a previous run using `INSERT` instead of versioned atomic replace/upsert.
- A retry wrote twice due to a missing idempotency key.
- Aggregation split by an extra dimension that was later dropped from the output schema.
- Duplicate publication or batch overlap.

Even when the two rows sum to the right count and amount, the contract of **one physical row per business key** is still violated. If the system intentionally stores partial rows, use a **separate partial-schema layer** and a separate final-table schema—never mix the two grains.

### 9.4. Offsetting Discrepancies Require Viewing Both Gross and Net

A1 has net delta 0 and gross absolute delta 210. Report all of the following together:
- **Net discrepancy:** summary total − detail total.
- **Gross discrepancy:** sum of `|delta|` per key (with missing/extra clearly noted).
- **Mismatched group count:** number of faulty business groups.
- **Missing/extra key sets:** sets of completely absent or unexpected groups.
- **Duplicated summary key count:** uniqueness violations in the summary table.
- **Affected source IDs:** whenever traceable via lineage.

Do not call gross discrepancy = 210 a net monetary loss, and do not report only net delta = 0 while ignoring the underlying faults.


## 10. Java 17: Business-Key Reconciliation with BigDecimal

The following Java example **simulates the fixture in a single process**, without connecting to a database or actually publishing. It checks both aggregate snapshots, relies on an expected IDs manifest independent of observed records, excludes `CANCELLED` status from the eligible population, and treats group key/date/currency as non-droppable dimensions.

When copying into **`DetailAggregateReconciliationInspector.java`**, concatenate **the two Java snippets in Sections 10.1 and 10.2 directly**: the first snippet opens the class, and the second snippet continues the `main` method and closes the class. Java 17 requires no external dependencies.

### 10.1. Model, Source, and Comparison Logic

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class DetailAggregateReconciliationInspector {

    record Order(
        String id,
        Instant eventAt,
        String channel,
        String currency,
        BigDecimal amount,
        String status
    ) {
        LocalDate eventDateUtc() {
            return eventAt.atZone(
                ZoneOffset.UTC).toLocalDate();
        }
    }

    record Key(
        LocalDate day,
        String channel,
        String currency
    ) {}

    record Totals(
        long orders,
        BigDecimal amount
    ) {
        Totals merge(Totals other) {
            return new Totals(
                orders + other.orders,
                amount.add(other.amount));
        }
    }

    record SummaryRow(
        String physicalId,
        String snapshotId,
        Key key,
        long orderCount,
        BigDecimal amount
    ) {}

    record GroupedSummary(
        long physicalRows,
        long orderCount,
        BigDecimal amount
    ) {
        GroupedSummary merge(GroupedSummary other) {
            return new GroupedSummary(
                physicalRows + other.physicalRows,
                orderCount + other.orderCount,
                amount.add(other.amount));
        }
    }

    record Compared(
        Key key,
        boolean detailPresent,
        boolean summaryPresent,
        String verdict,
        boolean duplicateSummaryKey,
        BigDecimal diagnosticDelta,
        long detailCount,
        long summaryCount,
        BigDecimal detailAmount,
        BigDecimal summaryAmount
    ) {}

    record Report(
        String snapshotId,
        String state,
        Map<Key,Compared> groups,
        int mismatchedKeys,
        int duplicateKeys,
        BigDecimal netDelta,
        BigDecimal grossAbsDelta
    ) {}

    record Expected(
        String verdict,
        BigDecimal delta,
        boolean duplicate
    ) {}

    static final String SOURCE_SNAPSHOT = "ORDERS-S1";

    static final Instant WINDOW_START =
        Instant.parse("2026-11-20T00:00:00Z");
    static final Instant WINDOW_END =
        Instant.parse("2026-11-22T00:00:00Z");

    static void check(boolean ok, String description) {
        if (!ok) {
            throw new AssertionError(description);
        }
    }

    static BigDecimal usd(String value) {
        return new BigDecimal(value);
    }

    static void checkMoney(
            BigDecimal value,
            String expected,
            String label) {
        check(
            value.compareTo(usd(expected)) == 0,
            label + ": value=" + value
                + ", expected=" + expected);
    }

    static Key key(String date, String channel) {
        return new Key(
            LocalDate.parse(date),channel,"USD");
    }

    static Order order(
            String id,
            String date,
            String channel,
            String amount,
            String status) {
        return new Order(
            id,
            Instant.parse(date + "T10:00:00Z"),
            channel,
            "USD",
            usd(amount),
            status);
    }

    static List<Order> detailFixture() {
        return List.of(
            order("O101","2026-11-20","WEB","100.00","POSTED"),
            order("O102","2026-11-20","WEB","50.00","POSTED"),
            order("O103","2026-11-20","APP","80.00","POSTED"),
            order("O104","2026-11-20","APP","20.00","POSTED"),
            order("O105","2026-11-20","STORE","60.00","POSTED"),
            order("O106","2026-11-20","STORE","40.00","POSTED"),
            order("O107","2026-11-21","WEB","120.00","POSTED"),
            order("O108","2026-11-21","WEB","30.00","POSTED"),
            order("O109","2026-11-21","APP","70.00","POSTED"),
            order("O110","2026-11-21","APP","50.00","POSTED"),
            order("O111","2026-11-21","STORE","90.00","POSTED"),
            order("O112","2026-11-21","STORE","10.00","POSTED"),
            order("O113","2026-11-20","WEB","999.00","CANCELLED")
        );
    }

    static Set<String> expectedOrderIds() {
        // Fixture manifest independent of detailFixture().
        Set<String> ids = new HashSet<>();
        for (int i=101;i<=112;i++) {
            ids.add("O" + i);
        }
        return Set.copyOf(ids);
    }

    static Set<Key> requiredGroups() {
        Set<Key> result = new HashSet<>();
        for (String date : List.of(
                "2026-11-20","2026-11-21")) {
            for (String channel :
                    List.of("WEB","APP","STORE")) {
                result.add(key(date,channel));
            }
        }
        return Set.copyOf(result);
    }

    static List<Order> eligible(
            List<Order> source) {
        return source.stream()
            .filter(row -> row.status().equals("POSTED"))
            .filter(row ->
                !row.eventAt().isBefore(WINDOW_START)
                && row.eventAt().isBefore(WINDOW_END))
            .toList();
    }

    static boolean sourcePopulationValid(
            List<Order> source,
            Set<String> expected) {
        List<Order> accepted = eligible(source);
        Set<String> observed = new HashSet<>();
        for (Order row : accepted) {
            if (!observed.add(row.id())) {
                return false;
            }
            if (!"USD".equals(row.currency())) {
                return false;
            }
        }
        return accepted.size() == expected.size()
            && observed.equals(expected);
    }

    static Map<Key,Totals> groupDetail(
            List<Order> source) {
        Map<Key,Totals> result = new HashMap<>();
        for (Order row : eligible(source)) {
            Key businessKey = new Key(
                row.eventDateUtc(),
                row.channel(),
                row.currency());
            result.merge(
                businessKey,
                new Totals(1,row.amount()),
                Totals::merge);
        }
        return Map.copyOf(result);
    }

    static SummaryRow summary(
            String snapshot,
            String id,
            String date,
            String channel,
            int orderCount,
            String amount) {
        return new SummaryRow(
            id,snapshot,key(date,channel),
            orderCount,usd(amount));
    }

    static List<SummaryRow> aggregateA1() {
        return List.of(
            summary("AGG-A1","A1-01",
                "2026-11-20","WEB",2,"150.00"),
            summary("AGG-A1","A1-02",
                "2026-11-20","APP",2,"105.00"),
            summary("AGG-A1","A1-03",
                "2026-11-20","KIOSK",2,"100.00"),
            summary("AGG-A1","A1-04",
                "2026-11-21","WEB",1,"100.00"),
            summary("AGG-A1","A1-05",
                "2026-11-21","WEB",1,"45.00"),
            summary("AGG-A1","A1-06",
                "2026-11-21","APP",2,"120.00"),
            summary("AGG-A1","A1-07",
                "2026-11-21","STORE",2,"100.00")
        );
    }

    static List<SummaryRow> aggregateA2() {
        return List.of(
            summary("AGG-A2","A2-01",
                "2026-11-20","WEB",2,"150.00"),
            summary("AGG-A2","A2-02",
                "2026-11-20","APP",2,"100.00"),
            summary("AGG-A2","A2-03",
                "2026-11-20","STORE",2,"100.00"),
            summary("AGG-A2","A2-04",
                "2026-11-21","WEB",2,"150.00"),
            summary("AGG-A2","A2-05",
                "2026-11-21","APP",2,"120.00"),
            summary("AGG-A2","A2-06",
                "2026-11-21","STORE",2,"100.00")
        );
    }

    static Map<Key,GroupedSummary> groupSummary(
            List<SummaryRow> rows) {
        Map<Key,GroupedSummary> result =
            new HashMap<>();
        for (SummaryRow row : rows) {
            result.merge(
                row.key(),
                new GroupedSummary(
                    1,row.orderCount(),row.amount()),
                GroupedSummary::merge);
        }
        return Map.copyOf(result);
    }

    static String verdict(
            Totals detail,
            GroupedSummary summary) {
        if (detail == null) {
            return "EXTRA_GROUP_IN_SUMMARY";
        }
        if (summary == null) {
            return "MISSING_GROUP_IN_SUMMARY";
        }

        boolean countMismatch =
            detail.orders() != summary.orderCount();

        boolean amountMismatch =
            detail.amount().compareTo(
                summary.amount()) != 0;

        if (countMismatch && amountMismatch) {
            return "COUNT_AND_AMOUNT_MISMATCH";
        }
        if (countMismatch) {
            return "COUNT_MISMATCH";
        }
        if (amountMismatch) {
            return "AMOUNT_MISMATCH";
        }
        if (summary.physicalRows() > 1) {
            return "DUPLICATE_SUMMARY_KEY";
        }
        return "PASS";
    }

    static Report reconcile(
            String aggregateSnapshotId,
            List<Order> source,
            List<SummaryRow> summaryRows,
            boolean sourceFinal,
            boolean aggregateFinal,
            String builtFromSourceSnapshot,
            Set<String> expectedIds) {

        Map<Key,Totals> detail = groupDetail(source);
        Map<Key,GroupedSummary> summary =
            groupSummary(summaryRows);
        boolean summaryRowLineageValid =
            summaryRows.stream().allMatch(
                row -> row.snapshotId().equals(
                    aggregateSnapshotId));

        Set<Key> all = new HashSet<>(detail.keySet());
        all.addAll(summary.keySet());

        Map<Key,Compared> compared = new LinkedHashMap<>();
        int mismatches = 0;
        int duplicateKeys = 0;
        BigDecimal net = BigDecimal.ZERO;
        BigDecimal gross = BigDecimal.ZERO;

        for (Key groupKey : all) {
            Totals d = detail.get(groupKey);
            GroupedSummary a = summary.get(groupKey);

            String status = verdict(d,a);
            boolean duplicated =
                a != null && a.physicalRows() > 1;

            BigDecimal sourceAmount =
                d == null ? BigDecimal.ZERO : d.amount();
            BigDecimal aggregateAmount =
                a == null ? BigDecimal.ZERO : a.amount();
            BigDecimal delta =
                aggregateAmount.subtract(sourceAmount);

            Compared row = new Compared(
                groupKey,d!=null,a!=null,status,duplicated,
                delta,
                d==null ? 0 : d.orders(),
                a==null ? 0 : a.orderCount(),
                sourceAmount,aggregateAmount
            );
            compared.put(groupKey,row);

            if (!"PASS".equals(status)) {
                mismatches++;
            }
            if (duplicated) {
                duplicateKeys++;
            }
            net = net.add(delta);
            gross = gross.add(delta.abs());
        }

        String state;
        if (!sourceFinal || !aggregateFinal) {
            state = "UNKNOWN_NOT_FINAL";
        } else if (!SOURCE_SNAPSHOT.equals(
                builtFromSourceSnapshot)
                || !summaryRowLineageValid) {
            state = "BLOCKED_LINEAGE";
        } else if (!sourcePopulationValid(
                source,expectedIds)) {
            state = "BLOCKED_SOURCE_POPULATION";
        } else if (!detail.keySet().equals(
                requiredGroups())
                || !summary.keySet().equals(
                    requiredGroups())
                || mismatches != 0 || duplicateKeys != 0) {
            state = "BLOCKED_RECONCILIATION";
        } else {
            state = "PASS_RECONCILIATION";
        }

        return new Report(
            aggregateSnapshotId,
            state,
            Map.copyOf(compared),
            mismatches,
            duplicateKeys,
            net,gross);
    }
~~~

The next section contains the literal oracle, mutations, and the `main` method. **Do not close the class here**: append the next Java snippet right after the `reconcile` method.


### 10.2. Golden Oracle, Mutations, and the `main` Program

~~~java
    // Golden expected is not derived from reconcile() output.
    static Map<Key,Expected> goldenA1() {
        return Map.ofEntries(
            Map.entry(
                key("2026-11-20","WEB"),
                new Expected("PASS",usd("0.00"),false)),
            Map.entry(
                key("2026-11-20","APP"),
                new Expected(
                    "AMOUNT_MISMATCH",usd("5.00"),false)),
            Map.entry(
                key("2026-11-20","STORE"),
                new Expected(
                    "MISSING_GROUP_IN_SUMMARY",
                    usd("-100.00"),false)),
            Map.entry(
                key("2026-11-20","KIOSK"),
                new Expected(
                    "EXTRA_GROUP_IN_SUMMARY",
                    usd("100.00"),false)),
            Map.entry(
                key("2026-11-21","WEB"),
                new Expected(
                    "AMOUNT_MISMATCH",
                    usd("-5.00"),true)),
            Map.entry(
                key("2026-11-21","APP"),
                new Expected("PASS",usd("0.00"),false)),
            Map.entry(
                key("2026-11-21","STORE"),
                new Expected("PASS",usd("0.00"),false))
        );
    }

    static Map<Key,Expected> goldenA2() {
        Map<Key,Expected> expected = new HashMap<>();
        for (Key group : requiredGroups()) {
            expected.put(
                group,
                new Expected(
                    "PASS",usd("0.00"),false));
        }
        return Map.copyOf(expected);
    }

    static void verifyOracle(
            Report report,
            Map<Key,Expected> oracle) {

        check(
            report.groups().keySet().equals(
                oracle.keySet()),
            report.snapshotId() + " group key set differs");

        for (Map.Entry<Key,Expected> entry
                : oracle.entrySet()) {
            Compared actual =
                report.groups().get(entry.getKey());
            Expected expected = entry.getValue();

            check(
                actual != null
                    && actual.verdict().equals(
                        expected.verdict())
                    && actual.duplicateSummaryKey()
                        == expected.duplicate()
                    && actual.diagnosticDelta().compareTo(
                        expected.delta()) == 0,
                "Oracle mismatch at " + report.snapshotId()
                    + " / " + entry.getKey());
        }
    }

    static BigDecimal sumRaw(
            List<Order> rows) {
        BigDecimal total = BigDecimal.ZERO;
        for (Order item : rows) {
            total = total.add(item.amount());
        }
        return total;
    }

    static BigDecimal sumSummary(
            List<SummaryRow> rows) {
        BigDecimal total = BigDecimal.ZERO;
        for (SummaryRow item : rows) {
            total = total.add(item.amount());
        }
        return total;
    }

    static long countSummaryOrders(
            List<SummaryRow> rows) {
        long count = 0;
        for (SummaryRow item : rows) {
            count += item.orderCount();
        }
        return count;
    }

    static BigDecimal deltaForDay(
            Report report,
            String date) {
        LocalDate day = LocalDate.parse(date);
        BigDecimal sum = BigDecimal.ZERO;
        for (Compared value
                : report.groups().values()) {
            if (value.key().day().equals(day)) {
                sum = sum.add(
                    value.diagnosticDelta());
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        List<Order> source = detailFixture();
        Set<String> expectedIds = expectedOrderIds();

        check(source.size() == 13,
            "Thirteen source rows including cancellation");
        check(eligible(source).size() == 12,
            "Twelve POSTED orders");
        check(sourcePopulationValid(source,expectedIds),
            "Source eligible identity must match manifest");

        checkMoney(
            sumRaw(source),"1719.00",
            "Raw source amount includes O113");
        checkMoney(
            sumRaw(eligible(source)),"720.00",
            "Only eligible POSTED amount");

        Map<Key,Totals> sourceGroups =
            groupDetail(source);
        check(
            sourceGroups.keySet().equals(
                requiredGroups()),
            "Six expected detail groups");
        checkMoney(
            sourceGroups.get(key("2026-11-20","WEB"))
                .amount(),"150.00","Detail WEB Nov20");
        checkMoney(
            sourceGroups.get(key("2026-11-20","APP"))
                .amount(),"100.00","Detail APP Nov20");
        checkMoney(
            sourceGroups.get(key("2026-11-20","STORE"))
                .amount(),"100.00","Detail STORE Nov20");
        checkMoney(
            sourceGroups.get(key("2026-11-21","WEB"))
                .amount(),"150.00","Detail WEB Nov21");
        checkMoney(
            sourceGroups.get(key("2026-11-21","APP"))
                .amount(),"120.00","Detail APP Nov21");
        checkMoney(
            sourceGroups.get(key("2026-11-21","STORE"))
                .amount(),"100.00","Detail STORE Nov21");

        List<SummaryRow> a1 = aggregateA1();
        List<SummaryRow> a2 = aggregateA2();

        check(
            a1.size() == 7
                && groupSummary(a1).size() == 6,
            "A1 seven physical rows, six distinct groups");
        check(
            a2.size() == 6
                && groupSummary(a2).size() == 6,
            "A2 six physical rows/groups");
        check(
            countSummaryOrders(a1) == 12
                && countSummaryOrders(a2) == 12,
            "Both aggregate counts globally 12");
        checkMoney(
            sumSummary(a1),"720.00",
            "A1 globally matches source amount");
        checkMoney(
            sumSummary(a2),"720.00",
            "A2 globally matches source amount");

        Report r1 = reconcile(
            "AGG-A1",source,a1,
            true,true,SOURCE_SNAPSHOT,expectedIds);
        Report r2 = reconcile(
            "AGG-A2",source,a2,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        verifyOracle(r1,goldenA1());
        verifyOracle(r2,goldenA2());

        check(
            "BLOCKED_RECONCILIATION".equals(r1.state())
                && r1.groups().size() == 7
                && r1.mismatchedKeys() == 4
                && r1.duplicateKeys() == 1,
            "A1 should have 4 mismatch keys + duplicate");
        checkMoney(
            r1.netDelta(),"0.00",
            "A1 net delta hides compensated errors");
        checkMoney(
            r1.grossAbsDelta(),"210.00",
            "A1 gross absolute discrepancy");
        checkMoney(
            deltaForDay(r1,"2026-11-20"),"5.00",
            "A1 day20 delta");
        checkMoney(
            deltaForDay(r1,"2026-11-21"),"-5.00",
            "A1 day21 delta");

        check(
            "PASS_RECONCILIATION".equals(r2.state())
                && r2.groups().size() == 6
                && r2.mismatchedKeys() == 0
                && r2.duplicateKeys() == 0,
            "A2 should reconcile exactly");
        checkMoney(
            r2.netDelta(),"0.00",
            "A2 net delta");
        checkMoney(
            r2.grossAbsDelta(),"0.00",
            "A2 gross delta");

        // Mutation: +5 at APP/20 and -5 at WEB/21.
        // Global SUM is still 720, yet two groups are wrong.
        List<SummaryRow> balancedErrors =
            new ArrayList<>();
        for (SummaryRow item : a2) {
            if (item.key().equals(
                    key("2026-11-20","APP"))) {
                balancedErrors.add(
                    new SummaryRow(
                        item.physicalId(),
                        item.snapshotId(),item.key(),
                        item.orderCount(),usd("105.00")));
            } else if (item.key().equals(
                    key("2026-11-21","WEB"))) {
                balancedErrors.add(
                    new SummaryRow(
                        item.physicalId(),
                        item.snapshotId(),item.key(),
                        item.orderCount(),usd("145.00")));
            } else {
                balancedErrors.add(item);
            }
        }
        checkMoney(
            sumSummary(balancedErrors),"720.00",
            "Mutated global total still matches");

        Report compensated = reconcile(
            "AGG-A2",source,balancedErrors,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        check(
            compensated.mismatchedKeys() == 2
            && compensated.state().equals(
                "BLOCKED_RECONCILIATION"),
            "Compensated amount errors must fail");
        checkMoney(
            compensated.netDelta(),"0.00",
            "Compensated net");
        checkMoney(
            compensated.grossAbsDelta(),"10.00",
            "Compensated gross");

        // Mutation: a zero row with the same business key breaks
        // uniqueness even though SUM/COUNT remain unchanged.
        List<SummaryRow> zeroDuplicate =
            new ArrayList<>(a2);
        zeroDuplicate.add(new SummaryRow(
            "A2-ZERO","AGG-A2",
            key("2026-11-20","WEB"),
            0,usd("0.00")));

        Report duplicated = reconcile(
            "AGG-A2",source,zeroDuplicate,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        check(
            duplicated.duplicateKeys() == 1
                && duplicated.mismatchedKeys() == 1
                && duplicated.state().equals(
                    "BLOCKED_RECONCILIATION"),
            "Zero-amount duplicate must still be flagged");
        check(
            duplicated.groups().get(
                key("2026-11-20","WEB"))
                .verdict().equals(
                    "DUPLICATE_SUMMARY_KEY"),
            "Correct duplicate verdict");

        // Mutation: losing O105 triggers manifest block,
        // without shrinking the expected denominator.
        List<Order> missingSource =
            source.stream()
                .filter(o -> !o.id().equals("O105"))
                .toList();

        Report missingOrder = reconcile(
            "AGG-A2",missingSource,a2,
            true,true,SOURCE_SNAPSHOT,expectedIds);

        check(
            "BLOCKED_SOURCE_POPULATION".equals(
                missingOrder.state()),
            "Manifest detects lost order O105");

        Report pending = reconcile(
            "AGG-A2",source,a2,
            true,false,SOURCE_SNAPSHOT,expectedIds);
        check(
            "UNKNOWN_NOT_FINAL".equals(pending.state()),
            "A2 not final cannot be declared PASS");

        Report wrongLineage = reconcile(
            "AGG-A2",source,a2,
            true,true,"ORDERS-S2",expectedIds);
        check(
            "BLOCKED_LINEAGE".equals(wrongLineage.state()),
            "Different source snapshot must be rejected");

        // Delivery attempts differ from accepted logical orders.
        List<Order> attempts = new ArrayList<>(source);
        attempts.add(source.get(2)); // Duplicate O103.
        long postedAttempts = attempts.stream()
            .filter(o -> o.status().equals("POSTED"))
            .count();
        long distinctPosted = attempts.stream()
            .filter(o -> o.status().equals("POSTED"))
            .map(Order::id)
            .distinct()
            .count();

        check(
            attempts.size() == 14
                && postedAttempts == 13
                && distinctPosted == 12,
            "14 delivery attempts, 12 POSTED logical IDs");

        System.out.println(
            "SOURCE=13_RAW_12_POSTED_1_CANCELLED");
        System.out.println("DETAIL_AMOUNT=720.00_USD");
        System.out.println("RAW_AMOUNT=1719.00_USD");
        System.out.println(
            "A1=7_ROWS_6_DISTINCT_GROUPS_720.00_USD");
        System.out.println(
            "A1=4_MISMATCH_KEYS_1_DUPLICATE_KEY");
        System.out.println(
            "A1=NET_DELTA_0_GROSS_ABS_210.00");
        System.out.println(
            "R1=BLOCKED_RECONCILIATION");
        System.out.println(
            "A2=6_ROWS_6_GROUPS_720.00_USD");
        System.out.println(
            "R2=PASS_RECONCILIATION");
        System.out.println(
            "MUTATION_COMPENSATED_ERRORS=BLOCKED");
        System.out.println(
            "MUTATION_ZERO_DUPLICATE=BLOCKED");
        System.out.println(
            "MUTATION_MISSING_ORDER=BLOCKED");
        System.out.println(
            "MUTATION_AGG_NOT_FINAL=UNKNOWN");
        System.out.println(
            "MUTATION_WRONG_LINEAGE=BLOCKED");
    }
}
~~~

### 10.3. Expected Illustrative Output

~~~text
SOURCE=13_RAW_12_POSTED_1_CANCELLED
DETAIL_AMOUNT=720.00_USD
RAW_AMOUNT=1719.00_USD
A1=7_ROWS_6_DISTINCT_GROUPS_720.00_USD
A1=4_MISMATCH_KEYS_1_DUPLICATE_KEY
A1=NET_DELTA_0_GROSS_ABS_210.00
R1=BLOCKED_RECONCILIATION
A2=6_ROWS_6_GROUPS_720.00_USD
R2=PASS_RECONCILIATION
MUTATION_COMPENSATED_ERRORS=BLOCKED
MUTATION_ZERO_DUPLICATE=BLOCKED
MUTATION_MISSING_ORDER=BLOCKED
MUTATION_AGG_NOT_FINAL=UNKNOWN
MUTATION_WRONG_LINEAGE=BLOCKED
~~~

**This is the expected output on the fixture, not an actual execution result.** The code uses `BigDecimal` instead of floating-point to compare amounts, uses `Instant` and UTC to determine the event date, and compares each business group after merging physical summary rows.

### 10.4. Compared with SQL: What Java Illustrates and Its Limitations

- **Same business grain:** `(UTC day, channel, currency)`.
- **Same eligibility logic:** status `POSTED`, event time inside the half-open window.
- **Same manifest:** `O101…O112`; expected is never generated from observed.
- **Same two snapshots:** A1 has 4 faulty groups and a duplicate; A2 is valid.
- **Same verdict separation:** quality reconciliation ≠ ledger accuracy ≠ publication.
- **Same immutability:** A1 is not edited into A2; a new versioned artifact is created.
- **The program runs in memory:** it does not test distributed transactions, signed evidence, SQL optimizer behavior, DB isolation, or checkpoint/warehouse publication. Real deployment requires integration tests and controlled reconciliation over production-like data.

If a system returns amounts in cents while the source uses USD, you must **normalize units according to a versioned contract** before comparing; never coerce `BigDecimal` from negative values or mix currencies just to force a PASS.


## 11. Reconciling at Large Scale Without Corrupting Results

### 11.1. Choosing the Aggregation Layer Before JOIN

For detail tables with millions of rows, do not `FULL OUTER JOIN` **individual orders** directly with **summary groups**, as their grains differ and this easily creates fanout. Safe workflow:

~~~mermaid
flowchart TD
    A["Manifest and FINAL source snapshot"] --> B["Filter exact eligible population"]
    B --> C["GROUP BY event_date, channel, currency"]
    D["FINAL summary snapshot"] --> E["GROUP BY key + count physical rows"]
    F["Expected group inventory"] --> G["FULL OUTER JOIN per business key"]
    C --> G
    E --> G
    G --> H["Presence, count/amount delta, duplicates"]
    H --> I{"Evidence + lineage + all gates PASS?"}
    I -->|No| J["BLOCK/UNKNOWN + mismatch details"]
    I -->|Yes| K["PASS_RECONCILIATION + independent release policy"]
~~~

**Preaggregating at the exact grain** reduces the comparison to group cardinality, while still preserving **group key identity and exception evidence** for drill-down. If a data product requires order-by-order verification, that is an additional rule rather than a replacement for group-level comparison.

### 11.2. Reference Partition Pruning and Indexes

For physical production tables, consider:

~~~sql
-- Illustrative DDL on a production schema,
-- DO NOT execute on fixture TEMP tables:
-- CREATE INDEX ... ON orders_detail
--     (source_snapshot_id, order_status, event_at);
-- CREATE INDEX ... ON published_daily_channel
--     (aggregate_snapshot_id, event_date_utc, sales_channel, currency);
~~~

Indexes, partition keys, and sort clustering depend on the engine and cardinality. PostgreSQL may choose hash aggregate or sort aggregate, sequential scan or index scan; **adding an index is not always faster**. In columnar data warehouses, partition pruning, clustering, and predicate pushdown often matter more than OLTP-style indexes.

Use **`EXPLAIN (ANALYZE, BUFFERS)`** in an authorized environment on non-sensitive datasets to inspect actual rows, loops, memory/spill, and timing. Never present a hypothetical plan as an actual benchmark result.

### 11.3. Parallel Aggregation and Exactness

`SUM` and `COUNT` can be combined from partial states:

\[
\operatorname{globalSum}=\sum_i \operatorname{partialSum}_i,\quad
\operatorname{globalCount}=\sum_i \operatorname{partialCount}_i.
\]

Conditions: partitions have **no missing or repeated slices**, exact grain/window, uniform currency, and idempotent/versioned partial results. If a shard is replayed and appends its partial again, `SUM` can double. Require **`run_id`, `source_partition/offset`, `input snapshot`, and atomic upsert/replace**.

Do not add local `COUNT(DISTINCT order_id)` values when the same ID can appear across multiple partitions. For exact distinct counts, use a global dedup key or mergeable exact state / ID-set union; use approximate sketches only when the contract permits error bounds.

### 11.4. Materialized Views and Incremental Refresh

A materialized view can reduce the cost of recomputing all details, but carries risks:

- A dashboard reads an incomplete refresh mid-flight.
- Incremental updates only add new rows without subtracting cancellations or corrections.
- A backfill overwrites or stacks onto an already-computed partition.
- Source and summary windows drift out of sync.
- A transaction commits the summary before the manifest/cutoff.
- A retry updates the same order twice.
- Late-arriving data changes the date or channel after the source snapshot was finalized.

Solution: **stage a new summary version**, run the gate against a consistent snapshot, and only perform an **atomic publish/swap** once required checks pass. If source corrections can modify historical orders, implement **compensating deltas/retractions or rebuilds** per policy—not just blind incremental `SUM`s.

### 11.5. Isolated Snapshots and Transaction Boundaries

Reconciling while source and summary tables are mutating can read two different points in time. Use immutable `source_snapshot_id`/`summary_snapshot_id`; in PostgreSQL, when appropriate, run under **`REPEATABLE READ`** or snapshot transaction consistency, though **isolation does not replace a versioned data contract**. Two tables can be consistent within the same transaction while both hold wrong business data.

To reproduce RUN-R1 and RUN-R2:

~~~text
RUN-R1:
  source_snapshot=ORDERS-S1 (FINAL)
  aggregate_snapshot=AGG-A1 (FINAL)
  rule_version=order-daily-channel-v1
  as_of=2026-11-22T06:20:00Z
  reconciliation_state=BLOCKED_RECONCILIATION

RUN-R2:
  source_snapshot=ORDERS-S1 (FINAL)
  aggregate_snapshot=AGG-A2 (FINAL)
  rule_version=order-daily-channel-v1
  as_of=2026-11-22T07:10:00Z
  reconciliation_state=PASS_RECONCILIATION
~~~

Do not `UPDATE` RUN-R1 from `BLOCKED` to `PASS` when A2 is created. Store decision/evidence history as append-only or versioned according to organizational policy.

### 11.6. Checking Join Fanout Before Aggregating

If the channel mapping table has two active rows for `WEB`, joining against the 12 `POSTED` orders creates **4 extra rows**, because the source has **4 WEB orders** across the two days; the joined amount total becomes **1,020.00 USD** (720 + 300) even though the source only has 12 orders.

Standalone example in the fixture:

~~~sql
CREATE TEMP TABLE dq_recon_channel_mapping_demo (
    sales_channel text NOT NULL,
    mapping_version text NOT NULL
);

INSERT INTO dq_recon_channel_mapping_demo VALUES
('WEB','dup-v1'),
('WEB','dup-v2'),
('APP','v1'),
('STORE','v1');

SELECT
    count(*) AS joined_rows,
    count(DISTINCT d.order_id)
        AS distinct_orders,
    sum(d.amount_usd) AS joined_amount
FROM dq_recon_eligible_detail AS d
JOIN dq_recon_channel_mapping_demo AS m
  ON m.sales_channel=d.sales_channel;
~~~

Expected: **16 joined rows, 12 distinct orders, 1,020.00 USD**. This **intentionally uses a duplicate dimension key to demonstrate the fault**. Do not blindly use full-row `DISTINCT` to "fix" the join; define the mapping effective-time and cardinality contract and enforce dimension uniqueness on the applied key.

### 11.7. Conditions for Pushing Predicates Down to Source

Filtering `status='POSTED'` early reduces row count (13→12), but you must preserve:
- Evidence that `O113 CANCELLED` actually existed and was excluded **according to contract**.
- An expected manifest covering only `POSTED` orders.
- No silent dropping of records with `NULL`/`UNKNOWN` status without a reason code and metric validity impact.
- Consistent timezone, currency, and source snapshot.

An optimizer filter that drops an invalid record can speed up runtime while producing falsely clean numerators/denominators. **Filter pushdown must preserve semantic eligibility.**

### 11.8. Comparing Multiple Levels Without Double-Counting

If you aggregate by date × channel and then want daily totals, you can **SUM the non-overlapping groups**. However, if the dataset stores both day-level rows and day×channel rows in the same table, summing everything double-counts. Store **`aggregation_level/grain_id`** or separate physical tables; when computing multiple levels transparently with `GROUPING SETS`, check the `GROUPING()` bitmask so subtotals are never added into detail totals.

### 11.9. When Is Tolerance Allowed?

Do not automatically round every row before summing if the contract requires summing first and rounding at the end, because rounding does not commute with addition. For money:

- Lock down **precision, scale, currency, and tax/refund semantics**.
- Store **`amount_before_rounding / amount_after_rounding`** when auditability requires it.
- Use an approved absolute or relative tolerance per measure.
- Handle relative deltas carefully for groups with `amount = 0` to avoid division by zero.
- Tolerance on amounts **never replaces** checks for missing/extra groups, count mismatches, and duplicate keys.

When checking amounts with a tolerance, keep the **raw numeric delta** alongside the status. Never let a tolerance mask source identity errors.

## 12. Pipeline Monitoring and Evidence Governance

### 12.1. Six Quality Dimensions in a Reconciliation Workflow

| Dimension | What is checked? | Example in the fixture |
|---|---|---|
| **Completeness** | Expected order IDs, expected group keys, missing partitions | A1 is missing STORE/20 |
| **Validity** | Status/currency/domain/range/amount type | O113 CANCELLED must be excluded; currency USD |
| **Accuracy** | Totals against an independent ledger/reference | Reconciliation only verifies source→summary, not ledger accuracy |
| **Consistency** | Per-group COUNT/SUM and lineage | APP +5, WEB −5, STORE/KIOSK mapping |
| **Uniqueness** | Logical `order_id` and physical summary business key | A1 WEB/21 has two physical rows |
| **Timeliness** | Source/aggregate FINAL, freshness, watermark, SLA | AGG-A1/A2 have fixed `built_at` and run `as_of` |

A passing reconciliation only proves **one consistency relationship** between artifacts. To evaluate overall data product quality, the rule inventory must include additional checks for the remaining dimensions.

### 12.2. Dashboard Metric Contract

| Metric | Numerator/denominator or value | A1 | A2 |
|---|---|---:|---:|
| **SOURCE_ELIGIBLE_COVERAGE** | observed expected IDs / manifest IDs | 12/12 | 12/12 |
| **GLOBAL_AMOUNT_DELTA** | summary SUM − detail SUM | 0.00 | 0.00 |
| **NET_DAY_DELTA_20** | Day 20 summary − detail | +5.00 | 0.00 |
| **NET_DAY_DELTA_21** | Day 21 summary − detail | −5.00 | 0.00 |
| **GROSS_ABS_GROUP_DELTA** | SUM ABS(delta) over compared keys | **210.00** | 0.00 |
| **MISMATCHED_GROUP_RATE** | mismatched compared keys / union keys | **4/7** | 0/6 |
| **MISSING_EXPECTED_GROUPS** | expected groups absent in summary | 1 | 0 |
| **UNEXPECTED_SUMMARY_GROUPS** | summary groups outside expected key set | 1 | 0 |
| **DUPLICATE_SUMMARY_GROUPS** | keys with physical summary rows >1 | 1 | 0 |
| **SUMMARY_PHYSICAL_ROW_COUNT** | Count of summary rows | 7 | 6 |
| **SOURCE_AND_AGG_FINAL** | Both versions FINAL? | true | true |
| **RECONCILIATION_GATE** | Result of all checks | BLOCKED | PASS |

**4/7 is the ratio of mismatched compared groups over the union key set, not 4/12 faulty orders.** If an affected-order rate is needed, you must obtain evidence identifying individual orders rather than inferring order counts from group counts.

### 12.3. Drill-Down Capable Dashboard

~~~text
PRODUCT   daily_channel_orders
BATCH     ORDERS-RECON-20261120-21
SOURCE    ORDERS-S1, FINAL, eligible=12, amount=720 USD

RUN-R1 / AGG-A1
  GLOBAL_AMOUNT: 720 vs 720 (net=0)
  GLOBAL_COUNT:  12 vs 12
  GROUP_KEYS:    compared=7, mismatch=4
  DUPLICATE:     1 group
  GROUP_GROSS:   210 USD
  DAY_DELTAS:    Nov 20 +5; Nov 21 -5
  GATE:          BLOCKED_RECONCILIATION

RUN-R2 / AGG-A2
  GLOBAL_AMOUNT: 720 vs 720
  GLOBAL_COUNT:  12 vs 12
  GROUP_KEYS:    compared=6, mismatch=0
  DUPLICATE:     0
  GROUP_GROSS:   0 USD
  GATE:          PASS_RECONCILIATION
~~~

Provide drill-down to group keys, source order IDs, mapping/version, and rule evidence. On dashboards, never show a "Reconciled" badge based solely on global amount 720: A1 would falsely display green.

### 12.4. Audit Record and Publication

A reconciliation run records:

~~~text
run_id / batch_id / source_snapshot_id / aggregate_snapshot_id
expected_manifest_id / source_final / aggregate_final
rule_version / evaluator_build / comparison_timezone
window_start / window_end / evaluation_as_of
source_count / summary_reported_count / amount / currency
missing_ids / extra_ids / duplicate_source_ids
expected_groups / compared_groups / group_mismatches
missing_groups / extra_groups / duplicate_summary_keys
net_delta / gross_absolute_delta / affected_group_keys
group_evidence_ref / input_digest / output_digest
decision_id / approved_by / publication_id / consumer_ack
supersedes_run_id / opened_at / resolved_at / incident_id
~~~

**Audit evidence is distinct from the release decision.** R2 `PASS_RECONCILIATION` is only one gate; an unfinalized ledger source or a failed accuracy rule can still keep the final data product `BLOCKED`.

### 12.5. High-Priority Alerts

- Global SUM matches, yet **group gross discrepancy > 0**.
- **Missing/extra group** or aggregate physical duplicate key detected.
- Missing IDs from the expected detail ID set, or duplicate logical IDs in raw data.
- Source and aggregate have a **rule/timezone/snapshot version mismatch**.
- Aggregate is not yet FINAL past the publish deadline.
- Summary table contains `COUNT = 0` while a business group still appears contrary to contract.
- Wrong currency or unexpected channel/period.
- Accumulated delta grows across successive refreshes/backfills.
- Published snapshot does not match the aggregate snapshot just evaluated.
- Reconciliation check errored or did not run: **ERROR/NOT_RUN**, never keep the last PASS indefinitely.

Measure **time to detect and time to remediate** alongside faulty data volume; a fast pipeline that publishes misallocated summaries fails DATA_QUALITY objectives.


## 13. Runbook When Reconciliation Mismatches

### 13.1. Confirm Scope and Evidence

1. Lock down **batch, source snapshot, aggregate snapshot, rule version, timezone, and currency**.
2. Check **source_final, aggregate_final, and cutoff** to separate unfinalized UNKNOWN from confirmed FAIL.
3. Verify the expected order manifest and expected group inventory **independently of actuals**.
4. Categorize errors by **missing, extra, duplicate, count, amount, and lineage**.
5. Read **gross absolute discrepancy and affected group keys**, not just net delta.
6. Assess consumer impact, dashboard scope, severity, and owner.
7. Freeze evidence/run lineage; never edit published snapshots in place to erase traces.

### 13.2. Investigating A1 Symptoms

| Evidence | Hypothesis | Must Verify |
|---|---|---|
| APP/20 +5 | Wrong amount/fee/rounding | O103/O104, transform output, units |
| STORE/20 missing, KIOSK/20 extra | Channel mis-mapping | Mapping version, effective time, source lineage |
| WEB/21 has two physical rows | Appended partials/backfill/retry | Run IDs, upsert key, write mode |
| WEB/21 −5 | One partial amount short by 5 | Order IDs, rounding, transform version |
| Day deltas +5/−5 | Misallocation across periods | UTC dates, group keys, and source timeline |
| Global SUM/COUNT match | Insufficient reconciliation proof | `FULL JOIN`, required keys, duplicate flags |

**A hypothesis is not a confirmed root cause.** Concluding which code or mapping caused the fault requires `raw→transform→summary` lineage, config/version details, execution trace, and a reproducible replay.

### 13.3. Fix at the Right Layer and Preserve History

- Source detail is wrong → create a **correction / new source snapshot**, verify business rules, then rebuild downstream.
- Summary is wrong → create **AGG-A2** or a new immutable snapshot; do not `UPDATE` A1 in place.
- Duplicate summary row → separate partial/final grain, fix idempotency/upsert, and enforce a unique staging key.
- Channel mis-mapping → fix reference version/effective time and rebuild affected groups.
- Late-arriving events → check event-time cutoff, source maturity, and correction/revision policy.
- JOIN fanout → verify dimension uniqueness and cardinality contract.
- Source/summary period misalignment → standardize timezone/window under an approved rule version.

### 13.4. Idempotent Replay

1. Lock down the source snapshot and expected manifest.
2. Lock down rule version, eligibility, and time window.
3. Record `replay_run_id` and affected partitions/groups.
4. Rebuild the summary in isolated staging; do not overwrite the published snapshot in place.
5. Verify source ID set, required group keys, physical uniqueness, and per-key COUNT/SUM.
6. Run the golden oracle, and verify ledger/reference if the contract requires accuracy.
7. Record evidence and approval; perform atomic publish/swap only after required gates PASS.
8. Reconcile consumer acknowledgments/destination versions; keep A1/R1 and link A2/R2.

Use an idempotency key per `batch+snapshot+decision` on retries. An idempotent API alone does not guarantee exactly-once downstream business effects; maintain an effect ledger/dedup at the consumer where appropriate.

### 13.5. Hold UNKNOWN When Evidence Is Insufficient

Source manifest is not FINAL; aggregate refresh is still running; ledger/FX reference is not locked; partition has not passed watermark; checker is `ERROR/NOT_RUN`; or timezone/rule version is ambiguous. **UNKNOWN does not mean PASS, nor is it automatically a quality FAIL.** For full-coverage products, UNKNOWN must hold publication at HOLD/BLOCK until evidence is sufficient.

### 13.6. Illustrative Incident Report

~~~text
INCIDENT_ID: RECON-20261122-A1
PRODUCT: daily_channel_orders
BATCH: ORDERS-RECON-20261120-21
SOURCE: ORDERS-S1 FINAL (13 raw, 12 POSTED)
AGGREGATE: AGG-A1 FINAL (7 physical rows)
RULE: order-daily-channel-v1
WINDOW: [2026-11-20, 2026-11-22) UTC
DETAIL: 12 orders, 720.00 USD
SUMMARY: order_count 12, amount 720.00 USD
EXPECTED_KEYS: 6
COMPARED_KEYS: 7
MISMATCHED_GROUP_KEYS: 4
DUPLICATE_GROUP_KEYS: 1
MISSING_KEY: 2026-11-20/STORE
EXTRA_KEY: 2026-11-20/KIOSK
AMOUNT_DELTAS: APP/20 +5; WEB/21 -5
NET_DELTA: 0.00
GROSS_ABS_DELTA: 210.00
QUALITY_RESULT: FAIL
GATE: BLOCKED_RECONCILIATION
MECHANISM_CONFIDENCE: UNCONFIRMED
OWNER: summary_pipeline
CORRECTION: AGG-A2 new immutable version
RECHECK: RUN-R2 PASS_RECONCILIATION
NEXT: ledger accuracy, remaining quality gates, approval
~~~

Do not assign SQL as the root cause simply because the mismatch was detected via SQL; verify the exact stage where the defect was introduced.

## 14. SQL Anti-Patterns to Avoid

### 14.1. INNER JOIN Only Captures Co-occurring Groups

Using only `INNER JOIN` on summary and detail groups causes STORE/20 (detail-only) and KIOSK/20 (summary-only) to vanish from the report. Use **`FULL OUTER JOIN` + presence flags**, or two anti-joins, and check the expected inventory independently.

### 14.2. COALESCE Zero Masking Missing Groups

~~~sql
-- WRONG if using the following condition as sufficient evidence:
-- coalesce(a.amount_sum,0) =
-- coalesce(d.amount_sum,0)
-- Missing groups and true-zero groups are conflated.
~~~

Keep **`detail_present`** and **`summary_present`** before computing diagnostic deltas.

### 14.3. COUNT(*) Differs from COUNT(column) and COUNT(DISTINCT)

`COUNT(*)` counts rows; `COUNT(customer_id)` skips `NULL`s; `COUNT(DISTINCT order_id)` counts distinct logical IDs. The metric contract must specify **numerator/denominator and eligible grain**. Never substitute distinct customers for order counts.

### 14.4. Inconsistent CANCELLED Filtering

If detail includes only `POSTED` while summary includes `CANCELLED` O113, the summary amount can become 1,719 instead of 720. Fix the eligibility/rule; never blindly subtract 999 from the summary without auditing.

### 14.5. JOINing Detail with Summary at the Wrong Grain

Joining individual orders by date while omitting channel multiplies matches. Aggregate detail to the **exact business grain** before comparing, or guarantee joins satisfy allowed cardinality. Check row counts before and after joins.

### 14.6. FLOAT, Rounding, and Arbitrary Tolerances

`FLOAT` suffers from representation error; use `NUMERIC`/`BigDecimal` for money. When FX or taxes apply, define precision, rounding, and tolerance in the rule version. Never set a 100 USD tolerance so a delta of 5 passes as correct.

### 14.7. Generating Expected Groups from the Summary Table

If expected keys are derived directly from the summary table, STORE/20 disappears from both expected and actual, making completeness falsely PASS. Expected keys must come from an independent calendar/dimension/contract.

### 14.8. Comparing Only COUNT(DISTINCT group key)

A1 has six distinct summary keys and detail also has six, yet their **key sets differ**. You must check **set equality**, not just cardinality.

### 14.9. Updating A1 and Destroying RUN-R1 History

Modifying A1 in place makes the prior reconciliation run irreproducible. Persist A2 with a new version, immutable evidence, and a `supersedes` link.

### 14.10. UTC Day Differing from Local Business Day

Events near midnight can fall on a different UTC date than `Asia/Ho_Chi_Minh` local date. Pick one business timezone, specify a **half-open time window**, and version it. Never change the date rule on one side alone and ignore the resulting mismatches.

### 14.11. Failing to Distinguish Checker ERROR from Zero Mismatches

A query that failed or never ran can return an empty dashboard, which is not a PASS. Record **run execution status, rule inventory, as-of timestamp, and expected output size**; never reuse the last-known PASS indefinitely.

### 14.12. Shrinking the Denominator When the Source Loses Rows

If O105 is lost, do not call `11/11 = 100%` completeness. The denominator must come from the **manifest's expected 12 IDs**; if the business genuinely changes eligibility, issue a versioned source/manifest correction with approval.


## 15. Practice Exercises

### Exercise 1 — Identify Grain

The detail table has one `order_id` per row; the summary table uses UTC date and channel. Do the two tables share the same grain? Which side must be transformed before a reconciliation `JOIN`?

### Exercise 2 — Count Source Populations

The fixture has `O101..O112` `POSTED` and `O113` `CANCELLED`. How many raw rows, eligible orders, and excluded orders are there?

### Exercise 3 — Raw Amount Inflated by CANCELLED

Compute the raw amount sum if `O113 CANCELLED` has `amount=999` and `POSTED` has `total=720`. Why must the raw total not be used for demo revenue?

### Exercise 4 — Daily Detail Totals

Compute the detail amounts for Nov 20 and Nov 21 from the six groups `150/100/100` and `150/120/100`.

### Exercise 5 — Global Sum of A1

Compute the `SUM` of the seven physical summary rows in A1: `150, 105, 100, 100, 45, 120, 100`. Is this result enough to conclude A1 is valid?

### Exercise 6 — Global order_count of A1

Sum `order_count`: `2, 2, 2, 1, 1, 2, 2`. Why does a total of 12 still fail to prove the summary is correct?

### Exercise 7 — Physical Rows vs. Distinct Keys

A1 has two WEB rows on Nov 21. Compute A1's physical summary row count and distinct summary business key count.

### Exercise 8 — A1 Key Set Differs from Source

List the expected keys on Nov 20, the actual keys of A1 on that day, and what keys anti-joins will return.

### Exercise 9 — Amount for WEB on Nov 21

The two physical rows for WEB/21 are 100 and 45, while the source group total is 150. Compute the delta and verdict, and describe the duplicate flag.

### Exercise 10 — APP on Nov 20

Source APP/20 = `80 + 20`, while A1 reports 105. Compute the delta and verdict; can you conclude with certainty that order `O103` was overcounted by 5?

### Exercise 11 — Missing STORE/20

Detail STORE/20 has count 2 and amount 100; summary A1 has no row for that group. What is the verdict if both source and summary are FINAL? What if the summary is not yet FINAL?

### Exercise 12 — Extra KIOSK/20

A1 has KIOSK with count 2 / amount 100, yet expected channels are only `WEB/APP/STORE`. Why does `amount=100` matching STORE fail to prove mis-mapping is the confirmed root cause?

### Exercise 13 — Daily Net Delta

Compute A1's deltas for Nov 20 and Nov 21, and the net delta for the entire batch.

### Exercise 14 — Gross Absolute Discrepancy

Compute the sum of absolute deltas across the four mismatched keys. Explain its meaning and why it is not called a net monetary loss.

### Exercise 15 — Mismatch Rate

A1 has seven compared keys and four mismatched keys. Compute the mismatch rate. Can this be called the faulty-order rate?

### Exercise 16 — Three PASS Groups in A1

Identify the PASS groups in A1 and explain why three PASS groups cannot allow the batch to PASS.

### Exercise 17 — How Does A2 Differ from A1?

A2 has six rows at the exact business grain, `SUM 720`, and global `order_count 12`. State the conditions required for A2's gate to be `PASS_RECONCILIATION`.

### Exercise 18 — COUNT(*) vs. COUNT(customer_id)

A table has 12 rows, one of which has `customer_id=NULL`. What are `COUNT(*)` and `COUNT(customer_id)`? How does this relate to completeness?

### Exercise 19 — Missing Group Is Not Amount Zero

The source has group `G` with `amount=0` and the summary has no row for `G`. Using `COALESCE(NULL,0)`, the amounts appear equal. What is the right status if the contract requires group `G` to be present?

### Exercise 20 — Both Sides Missing a Group

If neither detail nor summary contains STORE/20, will a two-sided `FULL JOIN` produce a mismatch row for STORE? What other expected source is needed?

### Exercise 21 — Source Loses O105

If `O105 POSTED` is lost while the manifest still expects `O101..O112`, what does the eligible count become? Which gate must block before comparing amounts?

### Exercise 22 — Moving One Order to Another Channel

In a new snapshot, `O105 POSTED` is reassigned from `STORE` to `WEB` in the source with the same amount. Does the global `SUM` change? What checks can detect faulty business grouping?

### Exercise 23 — Adding a Summary Row with Amount Zero

Add a row to A2 for WEB/20 with `order_count 0, amount_sum 0`. The group's `SUM` and `COUNT` remain right. Why must the gate block?

### Exercise 24 — Two Offsetting Adjustments on A2

Increase APP/20 amount from `100→105` and decrease WEB/21 from `150→145`. Compute global `SUM`, net delta, gross absolute delta, mismatched groups, and gate state.

### Exercise 25 — Source and Aggregate Not FINAL

If `AGG-A2` has been partially processed and is not yet FINAL, can you emit `MISSING_GROUP_IN_SUMMARY` and `PASS_FINAL`? What should the overall verdict be?

### Exercise 26 — Wrong Source Snapshot Lineage

A2 has amounts matching `ORDERS-S1` detail, yet metadata records `built_from=ORDERS-S2`. Can it PASS? Why?

### Exercise 27 — Time Boundary

An event has `event_at=2026-11-22T00:00:00Z`, and the window is `[Nov 20 00:00Z, Nov 22 00:00Z)`. Does this event belong to the batch?

### Exercise 28 — UTC vs. Local Date

An order at `2026-11-20T23:30:00Z` belongs to which UTC date and which date in the `Asia/Ho_Chi_Minh` timezone? If the two sides use different definitions, what must be done?

### Exercise 29 — Join Fanout

There are 12 `POSTED` orders, of which four `WEB` orders total 300 USD. The dimension has two active rows for `WEB`. How many rows and what total amount does the `JOIN` produce in the Section 11.6 example?

### Exercise 30 — Duplicate Delivery Attempt

`O103` is redelivered, making raw attempts 14 while accepted raw logical orders remain 13 (12 `POSTED`, 1 `CANCELLED`). How many distinct `POSTED` IDs are there, and why must you not account for 13 `POSTED` attempts?

### Exercise 31 — R1 and R2 Do Not Erase Each Other

`RUN-R1` was `BLOCKED` on A1, and `RUN-R2` is `PASS` on A2. Why should you not `UPDATE` R1's status to `PASS`? What is needed for `as-of` queries?

### Exercise 32 — Reconciliation Differs from Accuracy

A2 matches `ORDERS-S1` on all `COUNT/SUM` metrics. Can you conclude source amounts match the bank ledger? Name the additional evidence needed.

### Exercise 33 — Decimal and Tolerance

Why should you avoid `FLOAT` and arbitrarily large tolerances for USD amounts? When FX is involved, which versions must be persisted?

### Exercise 34 — Performance at Scale

When detail has one billion rows and summary has 1,000 groups, why should you not `JOIN` all detail rows directly into the summary? What is the right grain/performance approach?

### Exercise 35 — Partial Aggregation and Replay

A job splits data into four partitions, computes partial `COUNT/SUM`, and sums them. If partition P2 retries and appends its partial results twice, how can the total go wrong? What controls are required?

### Exercise 36 — Empty Result Does Not Prove PASS

A mismatch query returns 0 rows because the checker did not run on the right snapshot or the source was incomplete. What metadata and checks are required before accepting a PASS result?

### Exercise 37 — Tolerance Does Not Mask Structural Mismatch

A rule allows an amount tolerance of 0.01 USD. The summary contains an out-of-scope group `KIOSK` with `amount=0.00`. Can it PASS?

### Exercise 38 — Tracing the STORE→KIOSK Defect

A1 is missing STORE/20 and adds KIOSK/20 with equal count/amount. What steps are needed before concluding the root cause is a faulty mapping rule?

### Exercise 39 — Multi-Dimensional Data Quality

List at least one check belonging to each dimension—completeness, validity, accuracy, consistency, uniqueness, and timeliness—for the `daily_channel_orders` pipeline.

### Exercise 40 — Designing a Production Reconciliation Workflow

Design a reconciliation pipeline for 20 million orders/day, multiple currencies, late events, status updates, and backfills. Describe the manifest, grain, sums/counts, SQL execution, source/aggregate snapshots, oracle, monitoring, gate, privacy, correction, and rollback.


### Answers and Guidance

1. **Not the same grain.** Detail is one logical `order_id`; summary is one `UTC date × channel × currency`. You must `GROUP BY` detail to the exact grain while maintaining the expected key inventory and physical summary uniqueness.
2. **13 raw, 12 POSTED eligible, 1 CANCELLED excluded.** The demo revenue denominator is 12, not 13.
3. **Raw SUM = 720 + 999 = 1,719 USD**; `CANCELLED O113` does not have an eligible status and must not be counted toward revenue under the fixture's rule.
4. Nov 20: **150 + 100 + 100 = 350**; Nov 21: **150 + 120 + 100 = 370**; total **720**.
5. **720 USD**, matching detail. **Insufficient**, because per-group keys/COUNTs and duplicate summary key checks still fail.
6. **12.** Global count does not verify per-group allocation, missing/extra keys, or physical summary uniqueness.
7. **7 physical summary rows**, **6 distinct summary keys**. WEB/21 appears as two physical rows even though the business grain requires one.
8. Expected on Nov 20: **WEB, APP, STORE**. A1 has **WEB, APP, KIOSK**. Detail→summary anti-join returns **STORE**; the reverse returns **KIOSK**.
9. A1 WEB/21 sums to **100 + 45 = 145**, detail is 150, delta **−5**. Verdict is **AMOUNT_MISMATCH** and **`duplicated_summary_key=true`**.
10. APP/20 detail is 100, summary is 105, **delta +5**. You cannot confirm `O103` is wrong without per-order transform/provenance; it could be `O104`, fees, rounding, or partial computation.
11. If both are FINAL, **MISSING_GROUP_IN_SUMMARY**. If the summary is not yet FINAL, hold **UNKNOWN/PENDING** rather than asserting permanent group loss.
12. **EXTRA_GROUP_IN_SUMMARY**. Suspect a `STORE→KIOSK` mapping defect, but transform lineage, mapping reference version, and replay are needed to confirm the mechanism.
13. Day 20 **+5**, day 21 **−5**, batch net **0**. This illustrates offsetting discrepancies.
14. \(|+5|+|{-100}|+|100|+|{-5}|=210\) USD. This is the per-group gross discrepancy, **not a net monetary loss**.
15. **4/7 ≈ 57.14%** of compared keys mismatched. This is a **group-level rate**, not the faulty-order rate.
16. **WEB/20, APP/21, STORE/21.** The whole batch still FAILS due to APP/20, STORE/20, KIOSK/20, WEB/21, and the duplicate summary key.
17. **6 physical rows**, exact six expected business keys, 12 orders / 720 USD, 0 group mismatches, 0 duplicates, FINAL source and aggregate, and matching lineage/rule/currency/window.
18. **`COUNT(*)=12`**, **`COUNT(customer_id)=11`**. Customer completeness requires a non-null/non-blank numerator over the eligible denominator of 12.
19. **MISSING_GROUP_IN_SUMMARY**, not PASS. Presence is an independent condition and must not be replaced by numeric zero.
20. **No.** A `FULL JOIN` of two sets both missing STORE cannot emit that row. You need an independent expected group inventory from contract/calendar/dimensions.
21. **11 eligible, missing expected O105**, so **BLOCKED_SOURCE_POPULATION**. Do not shrink the manifest denominator of 12.
22. Global `SUM` **does not change**, but Nov 20 WEB/STORE groups/counts/amounts shift; an independent source reference, allowed mapping, per-key oracle, and prior snapshot/reconciliation history are needed to catch it.
23. **DUPLICATE_SUMMARY_KEY**, even though group `SUM/COUNT` remain unchanged. The contract requires **one physical summary row per business key**.
24. Global `SUM` is still **720**, net delta **0**, gross abs **10**, **2 mismatched groups**, gate **BLOCKED_RECONCILIATION**.
25. Cannot be `PASS_FINAL`. A missing group could be due to an unfinished refresh; the primary gate is **UNKNOWN_NOT_FINAL**, keeping publication pending.
26. **Cannot PASS**; wrong source snapshot identity → **BLOCKED_LINEAGE**. Arithmetic equality does not prove the same version or eligible population.
27. **Does not belong to the batch** because the end boundary is exclusive: `event_at` must be **strictly less than** `2026-11-22T00:00:00Z`.
28. UTC date is **2026-11-20**; `Asia/Ho_Chi_Minh` (UTC+07) is **2026-11-21 at 06:30**. Both sides must standardize on one business timezone/rule version and re-evaluate.
29. **16 joined rows**, **12 distinct orders**, **1,020 USD** because the 4 WEB orders (300 USD) are multiplied once more.
30. **12 distinct POSTED logical IDs**, despite 13 `POSTED` attempts. Deduplication / an event-effect ledger must prevent double-accounting an order; raw attempts are kept for audit.
31. `RUN-R1` observed **faulty A1** at 06:20 and does not turn into `PASS` just because A2 was fixed later. Maintain **versioned snapshots, `run_id`, `evaluation_as_of`, `recorded_at`, and `supersedes`**.
32. **No.** Source→summary consistency can PASS even when both are wrong together. You need an independent FINAL ledger/bank settlement reference matched by `order_id`/time/currency.
33. `FLOAT` has representation error, while overly large tolerances hide a 5 USD error. FX requires storing **currency, rate source, rate value, effective time, conversion rule version, rounding/precision**, and an independent reference.
34. A direct join at mismatched grain causes fanout. **Filter eligible rows properly, preaggregate detail by date/channel/currency**, profile physical summary keys, `FULL JOIN` per business key, inspect `EXPLAIN` on realistic data, and enforce snapshot isolation.
35. Appending P2's partial twice **falsely inflates COUNT/SUM** even though the source did not change. Require stable run/source-partition identity, deduplication / idempotent upsert/replace, staging snapshots, and final reconciliation.
36. Verify **execution succeeded, source+aggregate FINAL, manifest coverage, expected group inventory, rule/snapshot lineage, currency/timezone, and check inventory**; only then does 0 mismatches meaningfully signify PASS.
37. **No.** An extra group is a structural mismatch independent of amount tolerance; `numeric=0` does not legitimize the `KIOSK` key.
38. Gather affected IDs/keys, source channels, transform/lookup tables by effective time, code/config versions, partial aggregation logs, and replay. Record only **suspected mapping** until root-cause evidence is confirmed.
39. **Completeness:** expected `O101..O112` / group keys; **Validity:** status/currency/domain; **Accuracy:** match independent ledger; **Consistency:** per-key `COUNT/SUM` parity; **Uniqueness:** logical `order_id` and physical summary key; **Timeliness:** source/aggregate FINAL, watermark/SLA, and late-event correction.
40. Require an **independent expected ID manifest**, FINAL source snapshots by tenant/window/currency, eligible status / financial event contracts, exact decimal/multi-currency rules, stable event IDs/dedup; partition pruning and preaggregation at business grain; `FULL JOIN`/group inventory, physical key uniqueness, and expected oracles; verify `COUNT/SUM`/affected key sets, source+aggregate cutoff/watermark, and late-data revisions; persist run lineage/approvals/privacy access controls; run canary/CI mutation tests, SLA/alert monitoring, atomic publish, consumer acknowledgments, rollback, and idempotent backfill.

## 16. Detail–Summary Reconciliation Implementation Checklist

- [ ] Defined **data product, consumers, business purpose, and risk class**.
- [ ] Documented **detail grain** and **summary business grain**.
- [ ] Have an **expected order ID manifest independent** of actual detail rows.
- [ ] Have an **expected group key inventory** independent of the summary table.
- [ ] Source/aggregate snapshots carry identity, lineage, and **FINAL** status.
- [ ] Use the same **batch/window/cutoff/as-of**, without mixing data timestamps.
- [ ] Timezone/`event_date` rule is declared and applied uniformly on both sides.
- [ ] Eligible status is clear: `POSTED` is included, `CANCELLED` is excluded with reason.
- [ ] Currency/amount unit, precision, rounding, and FX are versioned.
- [ ] Track counts of **raw rows, eligible rows, and excluded rows** separately.
- [ ] Retain **numerator and denominator**, not just rounded percentages.
- [ ] Count **distinct logical `order_id`**, checking for missing and unexpected IDs.
- [ ] Do not sum raw delivery attempts as business effects.
- [ ] Verify source key uniqueness and expected source population.
- [ ] Verify validity of status/channel/currency/amount and reference maturity.
- [ ] Use **`NUMERIC`/`BigDecimal`** for money per contract.
- [ ] Aggregate detail to exact `(UTC date, channel, currency)` before comparing.
- [ ] Summary tracks **physical row count** and expected unique key.
- [ ] Use **`FULL OUTER JOIN`** or anti-joins to find missing/extra groups.
- [ ] Preserve presence flags; do not equate missing with zero amount.
- [ ] Verify key set equality, not just equal `COUNT(DISTINCT)` on both sides.
- [ ] Compare **`order_count` and `amount_sum`** for every group.
- [ ] Record duplicate summary keys even when numeric values match.
- [ ] Compute **net delta and gross absolute delta** at group/day/batch levels.
- [ ] Retain lists of affected group keys, source order IDs, and reason codes.
- [ ] Distinguish **group-level mismatch rate** from event-level failure rate.
- [ ] Maintain **golden fixtures independent** of actual query output.
- [ ] Have mutation tests for offsetting `+5/−5`, missing/extra groups, and zero-amount duplicates.
- [ ] Have tests for missing source IDs and groups absent on both sides.
- [ ] Have tests for non-FINAL source/aggregate and wrong snapshot/rule versions.
- [ ] Have tests for join fanout and raw duplicate deliveries.
- [ ] When the checker errors or did not run, return **ERROR/NOT_RUN**, never PASS.
- [ ] Have a **release gate** prioritizing maturity, lineage, population, and per-key parity.
- [ ] When A1 fails, **do not `UPDATE` history**; create A2/new revision.
- [ ] Rebuild/backfill uses staging, idempotency, and atomic publish.
- [ ] Have monitoring by batch/day/channel/tenant and source partitions.
- [ ] Have alerts for net zero with gross discrepancy > 0.
- [ ] When partial/incremental, track watermarks and corrections/retractions.
- [ ] Have a performance plan: preaggregation, partition pruning, memory/spill, plan inspection.
- [ ] Record audit run IDs, rule versions, source/aggregate snapshots, and evidence references.
- [ ] Record owner, incident severity, RCA evidence, and remediation sign-off.
- [ ] Do not expose sensitive PII/financial payloads in broad logs; control access/retention.
- [ ] `PASS_RECONCILIATION` does not automatically equal **PASS across all six DQ dimensions**.
- [ ] `PASS_RECONCILIATION` also does not automatically prove consumer publication succeeded.

**Conclusion:** **Total reconciliation between detail and summary tables** must preserve **eligible population, business grain, expected keys, COUNT, SUM, snapshot lineage, and data cutoff timestamps**. The fixture demonstrates that **AGG-A1 has the same 720 USD total and 12 total `order_count` as the source, yet still fails on four groups, has a missing/extra group, and duplicates a business key**; a net delta of 0 is merely an artifact of offsetting discrepancies, while the gross absolute discrepancy is **210 USD**. **AGG-A2** is only considered reconciled when all groups and keys match on the exact same snapshot and rule. By combining **`FULL OUTER JOIN`, expected manifests, decimal arithmetic, independent oracles, SQL/Java assertions, audit trails, and release gates**, DATA_QUALITY catches defects that single-number grand total checks completely miss.