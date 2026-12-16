# Evaluating Data Modified After the Reporting Period Closes

In a **DATA_QUALITY** system, a daily revenue report for 09/12 was locked at **08:00 on 10/12**, yet at 09:15 the system receives a correction changing a transaction’s amount from **200,000** to **180,000 VND**. If the report dynamically queries live data every time it is opened, yesterday’s published numbers can silently change. If the system ignores the correction, the report stays unchanged yet fails to reflect the latest accurate figures. Both approaches carry risk without a **period-close and restatement policy**.

This lesson in the **Timeliness** chapter addresses: **how must data created, received, modified, or deleted after a reporting period closes be detected, quantified for impact, and governed?** Learners will separate late arrivals from post-close corrections; understand snapshots, change histories, and effective times; compute both **net variance** and **gross absolute movement**; practice with **PostgreSQL and Java 17**; and design alerting, approvals, backfills, and versioned reporting.

This topic connects all six data quality dimensions: **completeness** when period records were missing, **validity** when corrections follow contracts, **accuracy** when edits carry evidence, **consistency** across published versions, **uniqueness** when backfills avoid duplicates, and **timeliness** when data or edits arrive past handover cutoffs.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **event time, ingestion time, commit/recorded time, effective time, close time, and evaluation time**.
2. Identify **late-arriving inserts**, **post-close value corrections**, **post-close deletions**, **technical metadata edits with no report impact**, and **pre-close revisions**.
3. Design a **report-close contract** specifying period boundaries, timezone, snapshots, materiality thresholds, approvers, and restatement rules.
4. Compare the **snapshot at close** with the **snapshot at evaluation time**, while also reading **change logs** so edit-and-revert cycles are not missed.
5. Use PostgreSQL and Java 17 to compute affected entity counts, total monetary deltas, late-change rates, and revision counts.
6. Separate **data state** from **report state**: underlying data may now be accurate while **the published report must remain preserved and explained if restated**.
7. Design pipeline monitoring and auditable, safe exception handling.

## 2. What Does a Closed Reporting Period Mean?

A **reporting period** is a defined business time span, such as 09/12/2026 in Vietnam time. **Closing the period (close)** is the business event confirming data and calculations are fit for release at a designated time—**not merely flipping a calendar day flag**.

A report can have three distinct milestones:

| Milestone | Example (UTC+07) | Meaning |
|---|---|---|
| **Period end** `period_end` | 10/12/2026 00:00 | **Event-time** boundary: events from this point onward belong to the next period; events before this point arriving late may still belong to this period |
| **Period close** `closed_at` | 10/12/2026 08:00 | Locks data/snapshot to compute one report edition |
| **Re-evaluation** `evaluated_at` | 11/12/2026 12:00 | Identifies changes known **after the close timestamp** |

If the report is **published** at 08:30, also persist `published_at` and `report_version`; it need not match `closed_at`.

The **period interval** is defined as half-open:

\[
[\text{period\_start}, \text{period\_end})
\]

For instance, from **09/12 00:00+07** up to **10/12 00:00+07**. A record at exactly 10/12 00:00 belongs to the **next period**. Enforce this boundary uniformly across SQL, Java, dashboards, and business docs rather than writing ad-hoc date filters everywhere.

### 2.1. “Closed” Does Not Mean “Data Can Never Change Again”

Some systems hard-lock source edits after close. Others allow **append-only correction events**, updating current effective data through views. What matters is **never silently rewriting an already-published report**.

Three artifacts can be separated:

1. **Source/raw data or revision history:** retains all events and evidence, including post-close edits.
2. **Close snapshot:** pins the exact records, values, and rules used for publication.
3. **New report version:** may be issued as **RESTATED** once edits are verified and approved.

A **FINAL** report is the official edition computed from the close snapshot; it does not mean real-world facts of that period are immutable forever.

## 3. Six Clocks to Distinguish

| Field | Definition | Usage |
|---|---|---|
| `event_at` | When the business event occurred | Determines which reporting period the record belongs to |
| `effective_at` / `valid_from` | When a value is considered valid in business terms | Explains retroactive adjustments or time-bounded validity |
| `ingested_at` | When the pipeline received the data | Measures ingestion lag and late arrivals |
| `committed_at` / `recorded_at` | When the data version was persisted and visible in system history | Determines whether change appeared before or after close |
| `closed_at` | Lock point for the report snapshot | Cuts history to build the published edition |
| `evaluated_at` | Observation mark used to detect changes | Prevents using “future” data |

**Example:** a transaction occurred at **09/12 16:00** yet was ingested at **10/12 10:00**, after the 08:00 close. That is a **late arrival**. Another transaction was already in the close snapshot at 200,000, then amended at **10/12 09:15** to 180,000: that is a **post-close correction**. Both alter the period’s figures, yet have different root causes and investigation paths.

Never rely on `updated_at` if its semantics are ambiguous. It may change merely due to metadata refreshes, re-syncs, or migrations. Concluding a **post-close change** requires versioned data and a **reliable commit mark** or historical snapshot.

### 3.1. Business Truth vs. When the System Learned the Truth

A correction may assert **validity prior to close** even though it was only **recorded after close**. This is **bitemporal** data:

- **Valid time:** interval when a value is true in the business domain.
- **System/transaction time:** interval when that version was known and stored by the system.

Reconstructing results **as of close** requires system time/snapshot at close, whereas computing an **amended** report uses corrected business values for the period upon receiving new evidence. If current values overwrite in place without history, you generally **cannot reliably reconstruct** the snapshot at close.

**Technical note:** `committed_at` in the examples represents the **source-confirmed commit/visibility time**. A timestamp stamped at transaction start cannot substitute for commit order. Under concurrency, prefer snapshot IDs, transaction log/CDC positions, or system-managed commit LSNs rather than relying solely on application clocks.

## 4. Classifying Changes: Do Not Lump All Post-Close Edits Into One Error

| Finding Type | Minimum Evidence | Example | Initial Assessment |
|---|---|---|---|
| **PRE_CLOSE_CORRECTION** | Edit committed and visible in snapshot at or before close | Edited 50,000 to 55,000 at 07:30, close 08:00 | Already in baseline; not a post-close change |
| **POST_CLOSE_LATE_INSERT** | Row whose event time belongs to period appeared for the first time after close | 09/12 order O104 arrived at 10/12 10:00 | Missing from original snapshot; relates to completeness and timeliness |
| **POST_CLOSE_MATERIAL_UPDATE** | Record exists in both snapshots yet report-relevant fields changed after close | 200,000 → 180,000 | Impacts report figures; needs evidence and restatement decision |
| **POST_CLOSE_DELETE** | Row in close snapshot no longer belongs to report set at evaluation | Record voided/soft-deleted | May require adjusting totals and investigating cause |
| **POST_CLOSE_TECHNICAL_UPDATE** | Only metadata unused by report metrics changed | Trace label `old` → `new` | Needs audit yet does not necessarily affect report outputs |
| **NO_CHANGE** | Business values and period membership unchanged | Row O101 unchanged | No snapshot drift detected |
| **UNKNOWN** | Missing snapshot, commit position, lineage, or field semantics | Live table overwritten with no history | Never conclude “no edits occurred” |

One row can undergo **multiple edits**; e.g., 80,000 → 85,000 → 82,000 after close. Comparing only **start and end snapshots** shows **net change +2,000**, hiding that **two edits** occurred with **8,000** gross absolute movement. Thus **both snapshot comparison and change-log inspection** are necessary.

If a record’s `business_date` changes from 09/12 to 10/12, that record **leaves one period and enters another**. Never search solely for rows whose current `business_date` is 09/12; inspect **both old and new period scopes** using trustworthy entity keys and versions.

### 4.1. Do Not Assume Post-Close Edits Are Wrong

A post-close edit may be accurate and legitimate—for example, a bank issuing a settlement adjustment after reconciliation. It remains a question of **timeliness of published truth**, **report stability**, and **governance**, rather than automatically an accuracy FAIL.

Conversely, an edit committed before close can still be wrong in business terms. Timeliness and accuracy must be **evaluated independently**.

## 5. Close and Restatement Contract

Illustrative contract for the 09/12 revenue report check:

| Attribute | Illustrative Content |
|---|---|
| `metric_id / rule_version` | `dq.sales.post_close_change.v1` |
| Dataset/grain | One recorded transaction, one `record_id` key within the period |
| `period_start / end` | [09/12 00:00+07, 10/12 00:00+07) |
| Business timezone | `Asia/Ho_Chi_Minh` |
| `closed_at` | 10/12 08:00+07 |
| `evaluated_at` | 11/12 12:00+07 |
| `close_snapshot_id` | Version identifier of dataset used to issue report |
| `current_snapshot_id` | Snapshot as of `evaluated_at` |
| Report-impacting fields | `amount_vnd`, period membership, included transaction type |
| Technical fields | `display_label` (illustrative only; does not affect monetary totals) |
| Comparison | Stable keys + exact integer VND; sum over finalized sets |
| Edit evidence source | Approval memo, adjustment code, or change event with lineage |
| Reporting policy | Log all changes; decide RESTATE by materiality and reporting obligations |
| Output | Counts, amount deltas, change types, evidence, owner, review status |
| Versioning | `report_version`, `rule_version`, `result_version`, `supersedes_report_id` |

**Materiality** has no single universal threshold. Policies may combine an absolute monetary limit, a percentage of report total, or **mandatory review of every change** for regulatory reports. Even a tiny monetary tweak paired with changing a beneficiary account or identifier carries high risk.

### 5.1. Four Decisions to Separate

A post-close finding should produce at least four independent answers:

1. **Did a post-close change occur?** (technical observation)
2. **Does it impact metrics or the business narrative?** (materiality)
3. **Does the edit carry valid evidence and authority?** (accuracy, provenance)
4. **Must an amended report be restated/published?** (governance decision)

Never run `UPDATE report SET total = new_total` and assume all four questions are resolved.

## 6. Sample Dataset: Eight Transactions with Change History

Reporting period **09/12/2026**, closed **10/12/2026 08:00+07**, evaluated **11/12/2026 12:00+07**. All transactions belong to the same business period and sum into the report under sample assumptions. **`amount_vnd`** uses integer VND. Each edit carries `record_id`, `version`, and commit time.

| ID | Close Snapshot (VND) | Evaluation Snapshot (VND) | Notable History | Classification |
|---|---:|---:|---|---|
| **O101** | 100,000 | 100,000 | Unchanged | NO_CHANGE |
| **O102** | 200,000 | 180,000 | Edited at 10/12 09:15 | POST_CLOSE_MATERIAL_UPDATE |
| **O103** | 55,000 | 55,000 | 50,000 → 55,000 at 10/12 **07:30** | NO_CHANGE post-close |
| **O104** | — | 75,000 | 09/12 order arrived at 10/12 10:00 | POST_CLOSE_LATE_INSERT |
| **O105** | 90,000 | 90,000 | Only `display_label` edited at 10/12 11:00 | POST_CLOSE_TECHNICAL_UPDATE |
| **O106** | 125,000 | 130,000 | 120,000 → 125,000 pre-close; → 130,000 at 11:30 | POST_CLOSE_MATERIAL_UPDATE |
| **O107** | 65,000 | — | Soft-deleted at 10/12 13:00 | POST_CLOSE_DELETE |
| **O108** | 80,000 | 82,000 | → 85,000 at 09:00; → 82,000 at 15:00 | POST_CLOSE_MATERIAL_UPDATE |

**Do not treat O103’s original 50,000 as its close value:** the pre-08:00 edit was already committed, making its close baseline **55,000**. Likewise, O106’s baseline is **125,000**, not 120,000.

### 6.1. Reconciling Monetary Totals Across Both Snapshots

Total at close:

\[
100000+200000+55000+90000+125000+65000+80000
=\boxed{715000\text{ VND}}
\]

Total at evaluation:

\[
100000+180000+55000+75000+90000+130000+82000
=\boxed{712000\text{ VND}}
\]

**Net** report variance:

\[
\Delta_{\text{net}}=712000-715000
=\boxed{-3000\text{ VND}}
\]

Contribution table:

| Entity | Delta VND = Eval Value − Close Value |
|---|---:|
| O102 | −20,000 |
| O104 (inserted) | +75,000 |
| O106 | +5,000 |
| O107 (removed from report) | −65,000 |
| O108 | +2,000 |
| **Net total** | **−3,000** |

Looking only at **−3,000 VND**, one might think the period barely moved. Yet the sum of absolute **per-entity** net deltas is:

\[
|\!-20000|+|75000|+|5000|+|\!-65000|+|2000|
=\boxed{167000\text{ VND}}
\]

Meanwhile, the gross absolute movement **across individual post-close edit events** is **173,000 VND**: O108 changed +5,000 then −3,000 (8,000 gross), rather than just +2,000 net. **A small net delta does not prove low risk.**

### 6.2. Change Coverage Metrics

There are **8 entities** in the union of both snapshots: 7 present at close, 7 present at evaluation, O104 only post-close, and O107 only at close.

- **5/8 = 62.50%** of entities experienced **material content or membership changes**: O102, O104, O106, O107, O108.
- **1/8 = 12.50%** had only technical changes not affecting metrics: O105.
- **2/8 = 25.00%** remained unchanged: O101, O103.
- **7 post-close revision events** were recorded across O102, O104, O105, O106, O107, and O108’s two edits; **6** altered amounts/presence and **1** was technical.
- **5** materially affected entities differ from **6** material edit events. Never use event count as the denominator for entity count.

**62.50%** is the share over the **union of both snapshots** defined here, not a universal late-edit rate across all systems. Using `affected / rows at close` yields **5/7 ≈ 71.43%**, yet that denominator **excludes newly arrived transactions**, so it must be named separately and never substituted silently.

## 7. PostgreSQL: Creating a Reproducible Revision Ledger

This example uses **PostgreSQL temporary tables** without altering production tables. Each `record_id` has versions ordered by commit time. `UPSERT` here represents a **full post-edit image of the entity** (not a SQL UPSERT statement); `DELETE` is a **tombstone**, preserving history.

~~~sql
CREATE TEMP TABLE dq_report_revisions (
    record_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    version_no INTEGER NOT NULL CHECK (version_no > 0),
    operation TEXT NOT NULL CHECK (operation IN ('UPSERT', 'DELETE')),
    amount_vnd BIGINT,
    display_label TEXT,
    committed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (record_id, version_no),
    CHECK (
        (operation = 'UPSERT' AND amount_vnd IS NOT NULL)
        OR (operation = 'DELETE' AND amount_vnd IS NULL)
    )
);

INSERT INTO dq_report_revisions
(record_id, business_date, version_no, operation, amount_vnd,
 display_label, committed_at)
VALUES
('O101','2026-12-09',1,'UPSERT',100000,'a',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O102','2026-12-09',1,'UPSERT',200000,'b',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O102','2026-12-09',2,'UPSERT',180000,'b',
 TIMESTAMPTZ '2026-12-10 09:15+07'),

('O103','2026-12-09',1,'UPSERT',50000,'c',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O103','2026-12-09',2,'UPSERT',55000,'c',
 TIMESTAMPTZ '2026-12-10 07:30+07'),

('O104','2026-12-09',1,'UPSERT',75000,'d',
 TIMESTAMPTZ '2026-12-10 10:00+07'),

('O105','2026-12-09',1,'UPSERT',90000,'old',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O105','2026-12-09',2,'UPSERT',90000,'new',
 TIMESTAMPTZ '2026-12-10 11:00+07'),

('O106','2026-12-09',1,'UPSERT',120000,'e',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O106','2026-12-09',2,'UPSERT',125000,'e',
 TIMESTAMPTZ '2026-12-10 07:40+07'),
('O106','2026-12-09',3,'UPSERT',130000,'e',
 TIMESTAMPTZ '2026-12-10 11:30+07'),

('O107','2026-12-09',1,'UPSERT',65000,'f',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O107','2026-12-09',2,'DELETE',NULL,'f',
 TIMESTAMPTZ '2026-12-10 13:00+07'),

('O108','2026-12-09',1,'UPSERT',80000,'g',
 TIMESTAMPTZ '2026-12-09 18:00+07'),
('O108','2026-12-09',2,'UPSERT',85000,'g',
 TIMESTAMPTZ '2026-12-10 09:00+07'),
('O108','2026-12-09',3,'UPSERT',82000,'g',
 TIMESTAMPTZ '2026-12-10 15:00+07');
~~~

**Sample model limitations:** `committed_at` assumes confirmed visibility time, not transaction start time. In real systems, records can update multiple times within one transaction, come from multiple sources, or change `business_date`; those require **transaction/version lineage, event time, source producer, effective time, approval status, and snapshot IDs** to finalize accurately.

### 7.1. Building the Close Snapshot and Evaluation Snapshot

This query picks the **latest version committed at or before each cutoff** per `record_id`, then filters out tombstones from the **active** snapshots.

~~~sql
WITH params AS (
    SELECT
        DATE '2026-12-09' AS report_date,
        TIMESTAMPTZ '2026-12-10 08:00+07' AS closed_at,
        TIMESTAMPTZ '2026-12-11 12:00+07' AS evaluated_at
),
close_ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY r.record_id
               ORDER BY r.committed_at DESC, r.version_no DESC
           ) AS rn
    FROM dq_report_revisions AS r
    CROSS JOIN params AS p
    WHERE r.business_date = p.report_date
      AND r.committed_at <= p.closed_at
),
close_snapshot AS (
    SELECT record_id, amount_vnd, display_label
    FROM close_ranked
    WHERE rn = 1 AND operation = 'UPSERT'
),
eval_ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY r.record_id
               ORDER BY r.committed_at DESC, r.version_no DESC
           ) AS rn
    FROM dq_report_revisions AS r
    CROSS JOIN params AS p
    WHERE r.business_date = p.report_date
      AND r.committed_at <= p.evaluated_at
),
eval_snapshot AS (
    SELECT record_id, amount_vnd, display_label
    FROM eval_ranked
    WHERE rn = 1 AND operation = 'UPSERT'
),
compared AS (
    SELECT
        COALESCE(c.record_id, e.record_id) AS record_id,
        (c.record_id IS NOT NULL) AS at_close,
        (e.record_id IS NOT NULL) AS at_eval,
        c.amount_vnd AS close_amount,
        e.amount_vnd AS eval_amount,
        c.display_label AS close_label,
        e.display_label AS eval_label,
        COALESCE(e.amount_vnd, 0)
            - COALESCE(c.amount_vnd, 0) AS amount_delta
    FROM close_snapshot AS c
    FULL OUTER JOIN eval_snapshot AS e USING (record_id)
),
classified AS (
    SELECT *,
        CASE
            WHEN NOT at_close THEN 'POST_CLOSE_LATE_INSERT'
            WHEN NOT at_eval THEN 'POST_CLOSE_DELETE'
            WHEN close_amount IS DISTINCT FROM eval_amount
                THEN 'POST_CLOSE_MATERIAL_UPDATE'
            WHEN close_label IS DISTINCT FROM eval_label
                THEN 'POST_CLOSE_TECHNICAL_UPDATE'
            ELSE 'NO_CHANGE'
        END AS change_type
    FROM compared
)
SELECT
    record_id, close_amount, eval_amount,
    amount_delta, change_type
FROM classified
ORDER BY record_id;
~~~

Results:

| record_id | close_amount | eval_amount | amount_delta | change_type |
|---|---:|---:|---:|---|
| O101 | 100000 | 100000 | 0 | NO_CHANGE |
| O102 | 200000 | 180000 | −20000 | POST_CLOSE_MATERIAL_UPDATE |
| O103 | 55000 | 55000 | 0 | NO_CHANGE |
| O104 | NULL | 75000 | +75000 | POST_CLOSE_LATE_INSERT |
| O105 | 90000 | 90000 | 0 | POST_CLOSE_TECHNICAL_UPDATE |
| O106 | 125000 | 130000 | +5000 | POST_CLOSE_MATERIAL_UPDATE |
| O107 | 65000 | NULL | −65000 | POST_CLOSE_DELETE |
| O108 | 80000 | 82000 | +2000 | POST_CLOSE_MATERIAL_UPDATE |

**Why `FULL OUTER JOIN`?** An `INNER JOIN` misses **inserted O104** and **deleted O107**. Scanning only the live table loses O107 completely, leaving no trace of its report impact.

**Why `IS DISTINCT FROM`?** It compares values deterministically **with NULL awareness**. Even though snapshots distinguish presence via flags, comparing nullable columns safely avoids subtle UNKNOWN outcomes inside CASE expressions.

**Note:** the query assumes `business_date` is immutable per `record_id` in this dataset. If a correction moves an entity from period A to period B, construct snapshots **across the full set of related keys**, fetch each version's `business_date` as of each cutoff, and evaluate period membership separately. Filtering `business_date` before picking versions can yield wrong conclusions.

### 7.2. Aggregating Variances and Affected Record Rates

Keep CTEs `params` through `classified` from Query 7.1, replacing the final `SELECT` with:

~~~sql
SELECT
    COUNT(*) AS union_records,
    COUNT(*) FILTER (WHERE at_close) AS close_records,
    COUNT(*) FILTER (WHERE at_eval) AS eval_records,
    COUNT(*) FILTER (
        WHERE change_type IN (
            'POST_CLOSE_LATE_INSERT',
            'POST_CLOSE_MATERIAL_UPDATE',
            'POST_CLOSE_DELETE'
        )
    ) AS material_changed_records,
    COUNT(*) FILTER (
        WHERE change_type = 'POST_CLOSE_TECHNICAL_UPDATE'
    ) AS technical_only_records,
    SUM(COALESCE(close_amount, 0)) AS close_total_vnd,
    SUM(COALESCE(eval_amount, 0)) AS eval_total_vnd,
    SUM(amount_delta) AS net_delta_vnd,
    SUM(ABS(amount_delta)) AS absolute_snapshot_delta_vnd,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE change_type IN (
                'POST_CLOSE_LATE_INSERT',
                'POST_CLOSE_MATERIAL_UPDATE',
                'POST_CLOSE_DELETE'
            )
        ) / NULLIF(COUNT(*), 0), 2
    ) AS material_changed_pct
FROM classified;
~~~

Expected output:

| union_records | close_records | eval_records | material_changed_records | technical_only_records | close_total_vnd | eval_total_vnd | net_delta_vnd | absolute_snapshot_delta_vnd | material_changed_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 7 | 7 | 5 | 1 | 715000 | 712000 | −3000 | 167000 | 62.50 |

**Important:** `absolute_snapshot_delta_vnd` sums **end-of-period absolute differences per entity**, not the magnitude of each individual revision event. To catch edit-and-revert cycles, analyze the revision log.

### 7.3. Counting Revision Events and Gross Event Movement

This query uses `LAG` partitioned by **entity key** and ordered by commit time and version to get the value **immediately preceding each new version**. A first version appearing after close is treated as a **late insert**.

~~~sql
WITH params AS (
    SELECT
        DATE '2026-12-09' AS report_date,
        TIMESTAMPTZ '2026-12-10 08:00+07' AS closed_at,
        TIMESTAMPTZ '2026-12-11 12:00+07' AS evaluated_at
),
history AS (
    SELECT r.*,
        LAG(amount_vnd) OVER (
            PARTITION BY record_id
            ORDER BY committed_at, version_no
        ) AS previous_amount
    FROM dq_report_revisions AS r
    CROSS JOIN params AS p
    WHERE business_date = p.report_date
      AND committed_at <= p.evaluated_at
),
post_close AS (
    SELECT h.*,
        CASE
            WHEN operation = 'DELETE'
                THEN -COALESCE(previous_amount, 0)
            ELSE amount_vnd - COALESCE(previous_amount, 0)
        END AS event_amount_delta
    FROM history AS h
    CROSS JOIN params AS p
    WHERE h.committed_at > p.closed_at
)
SELECT
    COUNT(*) AS post_close_events,
    COUNT(DISTINCT record_id) AS touched_records,
    COUNT(*) FILTER (
        WHERE event_amount_delta <> 0
    ) AS material_events,
    SUM(event_amount_delta) AS net_event_delta_vnd,
    SUM(ABS(event_amount_delta)) AS gross_event_delta_vnd
FROM post_close;
~~~

Results: **post_close_events = 7**, **touched_records = 6**, **material_events = 6**, **net_event_delta_vnd = −3000**, **gross_event_delta_vnd = 173000**.

**Interpretation:** O108 had two edits of **+5,000** and **−3,000**, contributing **8,000** to gross event delta while only **+2,000** to snapshot delta. The sample contains no **complete edit-and-revert** case; where one exists, start and end snapshots match while the change log reveals substantial churn. Never replace change-log monitoring with a two-snapshot diff alone.

In production, if multiple events share equal `committed_at`, use a deterministic **version/commit position** tie-breaker; if corrections alter `business_date`, model all impacted periods fully.

## 8. Java 17: Building Two Snapshots and Versioned Reconciliation

The Java 17 program below models equivalent data using an **append-only revision list**. Each `record_id` has versions with `committedAt` and `version`. `snapshotAt` selects the latest version **visible at the given mark**, removing tombstones, thus separating the close publication from the evaluation view.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.Locale;

public final class PostCloseChangeReview {
    record Revision(
        String id, int version, Instant committedAt,
        Long amount, String label, boolean deleted
    ) {}

    record RecordValue(long amount, String label) {}

    enum ChangeType {
        NO_CHANGE, POST_CLOSE_LATE_INSERT,
        POST_CLOSE_MATERIAL_UPDATE, POST_CLOSE_DELETE,
        POST_CLOSE_TECHNICAL_UPDATE
    }

    static Instant at(String value) {
        return Instant.parse(value);
    }

    static Revision upsert(
        String id, int ver, String instant,
        long amount, String label
    ) {
        return new Revision(
            id, ver, at(instant), amount, label, false);
    }

    static Revision delete(String id, int ver, String instant) {
        return new Revision(
            id, ver, at(instant), null, null, true);
    }

    // Consider only revisions with committedAt <= asOf.
    // Use version as tie-breaker within the same entity.
    static Map<String, RecordValue> snapshotAt(
        List<Revision> revisions, Instant asOf
    ) {
        List<Revision> sorted = new ArrayList<>(revisions);
        sorted.sort(
            Comparator.comparing(Revision::committedAt)
                .thenComparingInt(Revision::version)
        );
        Map<String, RecordValue> state = new LinkedHashMap<>();
        for (Revision revision : sorted) {
            if (revision.committedAt().isAfter(asOf)) {
                break;
            }
            if (revision.deleted()) {
                state.remove(revision.id());
            } else {
                state.put(
                    revision.id(),
                    new RecordValue(
                        revision.amount(), revision.label()));
            }
        }
        return state;
    }

    static ChangeType classify(
        RecordValue close, RecordValue evaluated
    ) {
        if (close == null && evaluated != null) {
            return ChangeType.POST_CLOSE_LATE_INSERT;
        }
        if (close != null && evaluated == null) {
            return ChangeType.POST_CLOSE_DELETE;
        }
        if (close == null) {
            return ChangeType.NO_CHANGE;
        }
        if (close.amount() != evaluated.amount()) {
            return ChangeType.POST_CLOSE_MATERIAL_UPDATE;
        }
        if (!java.util.Objects.equals(
                close.label(), evaluated.label())) {
            return ChangeType.POST_CLOSE_TECHNICAL_UPDATE;
        }
        return ChangeType.NO_CHANGE;
    }

    static long amount(RecordValue value) {
        return value == null ? 0L : value.amount();
    }

    public static void main(String[] args) {
        // close: 2026-12-10 08:00 UTC+07 = 01:00Z.
        // evaluation: 2026-12-11 12:00 UTC+07 = 05:00Z.
        Instant closeAt = at("2026-12-10T01:00:00Z");
        Instant evaluatedAt = at("2026-12-11T05:00:00Z");

        String original = "2026-12-09T11:00:00Z";
        List<Revision> revisions = List.of(
            upsert("O101",1,original,100000,"a"),
            upsert("O102",1,original,200000,"b"),
            upsert("O102",2,"2026-12-10T02:15:00Z",180000,"b"),
            upsert("O103",1,original,50000,"c"),
            upsert("O103",2,"2026-12-10T00:30:00Z",55000,"c"),
            upsert("O104",1,"2026-12-10T03:00:00Z",75000,"d"),
            upsert("O105",1,original,90000,"old"),
            upsert("O105",2,"2026-12-10T04:00:00Z",90000,"new"),
            upsert("O106",1,original,120000,"e"),
            upsert("O106",2,"2026-12-10T00:40:00Z",125000,"e"),
            upsert("O106",3,"2026-12-10T04:30:00Z",130000,"e"),
            upsert("O107",1,original,65000,"f"),
            delete("O107",2,"2026-12-10T06:00:00Z"),
            upsert("O108",1,original,80000,"g"),
            upsert("O108",2,"2026-12-10T02:00:00Z",85000,"g"),
            upsert("O108",3,"2026-12-10T08:00:00Z",82000,"g")
        );

        Map<String, RecordValue> atClose =
            snapshotAt(revisions, closeAt);
        Map<String, RecordValue> atEval =
            snapshotAt(revisions, evaluatedAt);

        Set<String> ids = new TreeSet<>(atClose.keySet());
        ids.addAll(atEval.keySet());

        long closeTotal = 0, evaluatedTotal = 0;
        long absoluteSnapshotDelta = 0;
        int materialRecords = 0, technicalRecords = 0;

        for (String id : ids) {
            RecordValue before = atClose.get(id);
            RecordValue after = atEval.get(id);
            ChangeType change = classify(before, after);
            long delta = amount(after) - amount(before);

            closeTotal += amount(before);
            evaluatedTotal += amount(after);
            absoluteSnapshotDelta += Math.abs(delta);

            if (change == ChangeType.POST_CLOSE_LATE_INSERT
                    || change == ChangeType.POST_CLOSE_MATERIAL_UPDATE
                    || change == ChangeType.POST_CLOSE_DELETE) {
                materialRecords++;
            }
            if (change == ChangeType.POST_CLOSE_TECHNICAL_UPDATE) {
                technicalRecords++;
            }
            System.out.printf(
                "%s close=%d eval=%d delta=%d %s%n",
                id, amount(before), amount(after), delta, change);
        }

        // Compute movement across revision events, not just two snapshots.
        Map<String, List<Revision>> byId = new LinkedHashMap<>();
        revisions.stream()
            .filter(r -> !r.committedAt().isAfter(evaluatedAt))
            .forEach(r -> byId.computeIfAbsent(
                r.id(), ignored -> new ArrayList<>()).add(r));

        long grossEventDelta = 0;
        int postCloseEvents = 0, materialEvents = 0;

        for (List<Revision> history : byId.values()) {
            history.sort(
                Comparator.comparing(Revision::committedAt)
                    .thenComparingInt(Revision::version));
            long previous = 0;
            for (Revision revision : history) {
                long current = revision.deleted()
                    ? 0 : revision.amount();
                long delta = current - previous;
                if (revision.committedAt().isAfter(closeAt)) {
                    postCloseEvents++;
                    grossEventDelta += Math.abs(delta);
                    if (delta != 0) materialEvents++;
                }
                previous = current;
            }
        }

        System.out.printf(Locale.ROOT,
            "union=%d close_rows=%d eval_rows=%d "
            + "material_records=%d technical_only=%d%n",
            ids.size(), atClose.size(), atEval.size(),
            materialRecords, technicalRecords);
        System.out.printf(Locale.ROOT,
            "close_total=%d eval_total=%d net=%d "
            + "absolute_snapshot_delta=%d%n",
            closeTotal, evaluatedTotal,
            evaluatedTotal - closeTotal, absoluteSnapshotDelta);
        System.out.printf(Locale.ROOT,
            "post_close_events=%d material_events=%d "
            + "gross_event_delta=%d%n",
            postCloseEvents, materialEvents, grossEventDelta);
    }
}
~~~

Expected summary output:

~~~text
union=8 close_rows=7 eval_rows=7 material_records=5 technical_only=1
close_total=715000 eval_total=712000 net=-3000 absolute_snapshot_delta=167000
post_close_events=7 material_events=6 gross_event_delta=173000
~~~

**Limitations:** this is an **in-memory** exercise model using `long` VND and assuming each version is a committed full image. Real systems must enforce commit ordering (e.g., via CDC transaction metadata and durable snapshots) and store `event_at`, `business_date`, `source_version`, and approval evidence. For fractional currencies, use `BigDecimal` with agreed rounding/unit policies.

**Never reconstruct historical snapshots by filtering a live table on `updated_at`.** When a table keeps only the latest value, overwritten or deleted states cannot be recovered with a simple timestamp filter.

## 9. Post-Close Evaluation Rules: PASS, FAIL, UNKNOWN, REVIEW

Do not treat every post-close edit as a timeliness `FAIL` without consulting the contract. Define **two separate measurements**:

### 9.1. “Report Stability” Measurement (Post-Close Stability)

- **PASS:** entity has both snapshots and **no changes impacting report results**.
- **FAIL:** material post-close change occurred when the contract forbids edits or requires flagging a breach.
- **REVIEW:** material change occurred under a policy allowing approved post-close corrections; restatement decision needed.
- **UNKNOWN:** missing snapshot, commit position, business fields, or evidence to score.
- **NOT_APPLICABLE:** entity does not belong to the period or report type.

### 9.2. “Data/Correction Timeliness” Measurement

\[
\text{lateness} =
t_{\text{first\_available}} - t_{\text{due}}
\]

where `due` is the **contractual handover deadline**, not necessarily `closed_at`. If a correction carries its **own SLA**, measure against the correction due time. You can also record:

\[
\text{post-close delay} =
t_{\text{committed}} - t_{\text{closed}}
\]

This measures **delay relative to close**, which is not automatically an **SLA breach** if late adjustments are allowed by workflow.

**Example:** O102 was edited at 09:15 after an 08:00 close, so `post-close delay = 75 minutes`. Yet if the contract allows approved corrections before 12:00, it **need not breach the correction SLA**. The report must still record impact and decide whether to restate.

**A period can both publish on time and require restatement later.** Never replace `report_published_on_time` with `report_never_changed`.

## 10. Choosing Impact Thresholds and Avoiding Offsetting Blind Spots

An illustrative policy may combine:

1. **Absolute threshold:** a single record adjustment with \(|\Delta| \ge 10{,}000\) VND requires review.
2. **Relative threshold:** \(|\Delta_{\text{net}}| / |\text{close total}|\) exceeding 1% prioritizes report review.
3. **Total movement threshold:** \(\sum |\Delta_i|\) above a limit requires review even if edits cancel out.
4. **Non-monetary critical conditions:** deleting a settled transaction, altering a payout account, or changing legal status requires review even when net delta is near 0.
5. **Record-count threshold:** too many edited entities relative to period volume, or one source repeatedly submitting post-close edits.

In the example:

\[
\frac{3000}{715000}\times 100
\approx 0.42\%
\]

Looking only at the **0.42% net variance** could overlook a major wave of revisions. Meanwhile:

\[
\frac{167000}{715000}\times100
\approx 23.36\%
\]

Absolute per-entity variance relative to the close total is **23.36%**, showing substantial churn. These are **two distinct metrics**: 0.42% is net change magnitude ratio, while 23.36% is absolute snapshot change magnitude ratio—never lump them under one vague “error rate.”

**Do not treat these thresholds as default accounting rules.** Report governance must approve thresholds and may require reporting every change regardless of size.

## 11. Restating Without Rewriting History

A report catalog should store:

| Field | Example | Purpose |
|---|---|---|
| `report_id` | SALES-2026-12-09 | Identifies reporting period and type |
| `report_version` | v1, v2 | Distinguishes released editions |
| `status` | FINAL / RESTATED / SUPERSEDED | Publication status |
| `period_start/end` | 09/12 +07 window | Data scope |
| `closed_at`, `published_at` | Original close/publish timestamps | Proves on-time publication |
| `snapshot_id`, `commit_position` | Data source for each version | Reproduces the published edition |
| `metric_rule_version` | Calculation methodology | Avoids comparing numbers across differing definitions |
| `total_vnd`, `record_count` | 715,000/7 in v1 | Records published aggregates |
| `supersedes_report_version` | v2 replaces v1 | Traces replacement lineage |
| `change_summary` / `evidence_refs` | O102/O104/O106/O107/O108 | Explains deltas |
| `approved_by`, `approval_at` | Report owner | Proves authorization |

**Example:**

- `v1`: FINAL, closed 08:00 on 10/12, total **715,000 VND**, 7 records.
- `v2`: RESTATED approved after reconciliation, total **712,000 VND**, 7 records, delta **−3,000 VND**.
- `v1` is marked **SUPERSEDED in the publication catalog**, while **`v1` contents remain immutable**.

Asking “what did the report published at 08:30 on 10/12 say?” must return **v1**. Asking “what is the latest approved figure?” may return **v2**. Dashboards must clearly indicate **which version users are viewing** instead of silently updating a total cell without notice.

### 11.1. When a Post-Close Correction Is Still Unverified

An edit might originate from an unauthoritative source, a PENDING document, or conflicting values across two sources. In that case:

- Record **DETECTED / NEEDS_REVIEW**, store evidence, and evaluate coverage.
- **Do not automatically treat** the new amount as ground truth.
- Optionally isolate the edit from **officially published reports** per policy.
- Assign the **responsible source** and resolution deadline.
- Issue `RESTATED` or record **`NO_RESTATEMENT`** with rationale only after approval.

Never let an on-time target push the system to **hide corrections** instead of resolving their root causes.

## 12. Pipeline Monitoring and Anomaly Detection

A control flow can be organized as follows:

~~~mermaid
flowchart TD
    A["Reporting period + timezone + closed_at"] --> C["Snapshot/commit position at close"]
    B["Revision log / CDC / event log"] --> D["Snapshot as-of evaluated_at"]
    C --> E["Reconcile on same grain, key, effective time"]
    D --> E
    E --> F["Classify insert/update/delete/technical/unknown"]
    F --> G["Compare net delta, gross delta, entity count, event count"]
    G --> H{"Impacts report / sufficient evidence?"}
    H -- "No" --> I["UNKNOWN / needs reference, owner"]
    H -- "Yes" --> J["Review materiality + restatement policy"]
    J --> K{"Approved for restatement?"}
    K -- "Yes" --> L["Create new report_version, keep v1"]
    K -- "No" --> M["Keep v1, store decision + finding"]
    I --> N["Monitor SLA, coverage, audit"]
    L --> N
    M --> N
~~~

Monitoring metrics:

| Metric | Formula / Unit | Interpretation Caveats |
|---|---|---|
| **Post-close materially changed rate** | Report-impacting entities / entities in union of both snapshots | Includes inserts/deletes; publish denominator |
| **Post-close change event count** | Revisions recorded after close | One entity can revise multiple times |
| **Late insert count** | Period keys first appearing after close | Requires trusted event times/keys |
| **Post-close delete count** | Entities dropped from snapshot via tombstone/cancellation | Separate technical cleanup from business voiding |
| **Net delta** | New total − close total | Can mask offsetting changes |
| **Absolute snapshot delta** | Sum of \(|\text{new\_value} - \text{close\_value}|\) per key; inserts/deletes diffed against 0 | Excludes intermediate oscillations |
| **Gross event delta** | Sum of \(|\text{delta}|\) per post-close revision | Catches edit-and-revert churn |
| **Restatement count / age** | Restated periods; time from detection to approval | Measures governance responsiveness |
| **Evidence coverage** | Post-close entities with authoritative evidence / entities requiring verification | No evidence ≠ no errors |
| **Close-to-correction delay** | `committed_at - closed_at` | Delay after close only; not automatically an SLA breach |

For instance, if **gross event delta** surges while **net delta** stays flat, the system may be suffering **update flapping, faulty retries, or edit-then-revert loops** rather than shifting business totals. If a historical partition receives a wave of post-close INSERTs, inspect **missing partitions, pipeline backlogs, backfills, or late source handovers**.

### 12.1. Controlled Dynamic Thresholds

You can monitor post-close corrections by **day of week, source, and report type** using multi-period finalized baselines to trigger anomaly alerts. Exclude major backfill periods or policy transitions from baselines; otherwise dynamic thresholds adapt to incidents and mask future delays.

Statistical alert thresholds generate **investigation candidates** only; they never override mandatory restatement obligations or business risk thresholds.

## 13. Handling Post-Close Findings: Actions by Root Cause

| Finding | Possible Cause | Remediation |
|---|---|---|
| Old transaction appeared after close | Slow producer, pipeline backlog, missing partition | Check manifest, source SLA, event time, and period completeness |
| Amount edited after close | New reconciliation, input error, approved adjustment | Gather evidence, measure impact, owner approves restatement |
| Transaction dropped from period output | Order cancelled, erroneous delete, reclassification | Locate tombstone and approval; preserve raw evidence |
| Technical field updated late | Reindex, re-ingestion, tracing metadata change | Log audit; separate from material-change metrics |
| Entity modified repeatedly | Non-idempotent retries/updates, competing sources | Inspect event IDs, versions, idempotency, source authority |
| Close state cannot be reproduced | Snapshots not saved, live table overwritten, missing CDC | Tag UNKNOWN; improve versioning and retention |
| Two “FINAL” reports for one period | Missing `report_version` or supersession state | Establish immutable report catalog and publication rules |
| Edit shifted business date | Timezone/`event_at`/`business_date` corrected | Reconcile both old and new periods; prevent gaps/double-counting |
| Event has `ingested_at` before `event_at` | Clock skew, wrong timezone, wrong timestamp meaning | Verify clocks before measuring lateness |
| Currency or aggregation rule changed | Currency/metric logic version changed | Separate **data restatement** from **methodology restatement** |

**Never edit or delete raw events to “revert the report to the old number.”** If an edit was genuinely erroneous, issue an **approved compensating correction/reversal with provenance**, keep every revision, and compute results from governed inputs.

## 14. Auditable Check Result Template

A detailed finding record might contain:

~~~text
finding_id: DQ-POST-CLOSE-O102-20261211
report_id: SALES-2026-12-09
report_version_at_close: v1
rule_id: dq.sales.post_close_change.v1
record_id: O102
business_date: 2026-12-09
closed_at: 2026-12-10T08:00:00+07:00
evaluated_at: 2026-12-11T12:00:00+07:00
close_snapshot_ref: close-snapshot-20261210-0800
eval_snapshot_ref: eval-snapshot-20261211-1200
change_type: POST_CLOSE_MATERIAL_UPDATE
close_amount_vnd: 200000
eval_amount_vnd: 180000
amount_delta_vnd: -20000
first_post_close_commit_at: 2026-12-10T09:15:00+07:00
evidence_status: PENDING_REVIEW
resolution_status: OPEN
owner: Finance-DQ
~~~

This is an **illustrative metadata template**, not a YAML file to commit into a repository. It captures everything needed for another engineer to reproduce the diff, locate the edit, and reconcile against the prior report. For sensitive data, store **access-controlled references** rather than verbatim PII or source documents in logs.

A `RESTATED` release should add `approved_by`, `approved_at`, `new_report_version`, `supersedes_report_id`, `reason_code`, and **the list of closed findings**.

## 15. Common Mistakes

| Mistake | Consequence | Best Practice |
|---|---|---|
| “Period ends at midnight so 00:01 is post-close” | Confuses `period_end` with `closed_at` | Define exact close time and timezone |
| Diffing live table against report without snapshots | Cannot explain versions or when changes occurred | Store snapshots, CDC/commit positions |
| Using generic `updated_at` as proof of monetary edits | Metadata refreshes trigger false alerts | Compare exact report-impacting fields |
| Ignoring inserts/deletes by matching only common keys | Misses late additions and tombstones | Use `FULL OUTER JOIN` or set difference |
| Checking only net delta | Offsetting changes hide churn | Check absolute snapshot and gross event deltas |
| Comparing only two snapshots | Misses complete edit-then-revert loops | Read append-only change logs |
| Concluding every late edit is wrong data | Late edits can be accurate and valid | Separate timeliness, accuracy, and evidence |
| Auto-updating FINAL numbers when source changes | Loses trace of published edition | Versioned reports + restatement approval |
| Using documents appearing after `as_of` when reproducing old periods | Look-ahead bias | Pin snapshot/commit position at exact `as_of` |
| Rolling everything into one “late rate” | Mixes entity, event, and monetary denominators | Define each KPI explicitly |
| Failing to track `business_date` shifts | An entity may leave one period for another | Compare membership in both snapshots |
| Deriving dynamic baselines from backfill periods | Baselines learn anomalies | Exclude unusual events and govern baselines |
| Deleting raw data to avoid restating | Destroys accuracy/provenance | Issue approved correction events |
| Failing to separate late arrivals from post-close edits | Misassigns root-cause ownership | Classify `LATE_INSERT`/`UPDATE`/`DELETE` |

## 16. Practice Exercises

An inventory valuation report in **VND** for 09/12/2026 closed at **10/12/2026 08:00+07** and was re-evaluated at **11/12 12:00+07**. The period has four entities in the **union of both snapshots**, with changes:

| Code | Value at Close | Value at Evaluation | Post-Close History |
|---|---:|---:|---|
| **A** | 100 | 110 | 100 → 130 at 09:00; 130 → 110 at 11:00 |
| **B** | 200 | — | Voided at 10:00 |
| **C** | — | 150 | Added 09/12 transaction at 10:30 |
| **D** | 300 | 300 | Only `display_label` edited at 12:00 |

Amounts are small **VND integers** for practice calculation; production values are typically larger. Assume all revisions committed after close and were visible before `evaluated_at`.

**Questions**

1. Classify A, B, C, and D by post-close change type.
2. Compute **total at close**, **total at evaluation**, and **net delta**.
3. Compute **absolute snapshot delta** across entities.
4. Compute post-close **gross event delta**. Why does it differ from Question 3?
5. How many entities had material changes, how many material edit events occurred, and how many technical edits occurred? Compute the **materially changed entity rate** over the union of snapshots.
6. If policy requires review when \(|\Delta|\ge 100\) VND for an entity, which entities require review? What risk would a rule checking only report-wide net delta miss?
7. If evidence for deleting B is still PENDING, should B be removed immediately from the **published FINAL report**?
8. If C was ingested on 10/12 while its `event_at` is 09/12, which report period does it belong to and which two timestamps must be stored?
9. List at least **eight fields** for `report_version` and findings to reproduce results after backfill.

### Suggested Answers

1. **A = POST_CLOSE_MATERIAL_UPDATE**; **B = POST_CLOSE_DELETE**; **C = POST_CLOSE_LATE_INSERT**; **D = POST_CLOSE_TECHNICAL_UPDATE**.
2. **Close total = 100+200+300 = 600**; **eval total = 110+150+300 = 560**; **net delta = 560−600 = −40 VND**.
3. **Absolute snapshot delta = |+10| + |−200| + |+150| + |0| = 360 VND**.
4. A changed **+30 then −20**, so A’s gross movement is **50** instead of **10**. Gross event delta = **50 + 200 + 150 = 400 VND**. Comparing only two snapshots misses intermediate swings.
5. **3/4 entities = 75%** had material changes (A, B, C); **4 material edit events** occurred (two on A, one each on B and C); **1 technical edit** (D).
6. B has \(|-200|\ge100\) and C has \(|+150|\ge100\), triggering review under the illustrative rule. A had +10 net across two edits; checking only **period-wide net delta = −40** would miss offsetting swings and sensitive entities.
7. **No.** Keep v1 FINAL; record a PENDING/NEEDS_REVIEW finding and verify evidence and authority. Issue a RESTATED/amended version only once approved.
8. Because its **event time is 09/12**, it belongs to the **09/12 period per contract** even though ingested on 10/12; store at least `event_at` and `ingested_at/committed_at`, plus close time and `as_of` to show late arrival.
9. Example: `report_id`, `report_version`, `period_start/end`, `timezone`, `closed_at`, `evaluated_at`, `published_at`, `snapshot_id`, `commit_position`, `rule_version`, `record_id`, `version_no`, `old_value`, `new_value`, `change_type`, `amount_delta`, `evidence_ref`, `approval_status`, `supersedes_report_id`, `owner`.

## 17. Takeaways

- Report **period end**, **close**, and **re-evaluation** are three distinct milestones; persist timezone, window bounds, and snapshots.
- **Late inserts**, **corrections**, **deletes**, and **technical updates** must be classified separately rather than lumped into one generic error.
- Compare **two snapshots** to measure **net impact and changed entity count**; read **change logs** to observe **edit count and intermediate churn**.
- **A small net delta does not mean low risk**: always inspect absolute snapshot delta, gross event delta, and critical non-monetary edits.
- **Post-close changes do not automatically mean accuracy FAIL**; evaluate evidence, business rules, deadlines, and approval workflows.
- **FINAL reports must be immutable versions**; restatements create traced new versions without silently altering previously published numbers.
- SQL/Java automate detection and alerting effectively only when grounded in **explicit close contracts, versioned history, and trustworthy `as_of` marks**.

In **DATA_QUALITY**, evaluating post-close modifications balances two seemingly opposing demands: **preserving what was published** and **incorporating newly proven truths**. By distinguishing change types, quantifying full impact, persisting snapshots/versions, and governing restatements, pipelines improve timeliness without sacrificing completeness, validity, accuracy, consistency, uniqueness, or auditability.
