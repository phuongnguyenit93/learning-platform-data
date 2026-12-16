# Reconciling Data When Sources Update at Different Times

## Lesson Objectives

In the **DATA_QUALITY** module, **consistency** requires related values not to contradict one another within **the same business context**. A common challenge is when two systems update **asynchronously**: the CRM system has already changed a customer's status while the billing or reporting replica still holds an older version.

If you compare two tables the moment one system updates, you can falsely conclude the data conflicts. Yet if you excuse every discrepancy as "not synced yet," real defects stay hidden indefinitely. This lesson in the **Consistency** chapter focuses on **reconciling data when sources update asynchronously**, combining **data profiling, quality rules, metrics, pipeline monitoring**, and **SQL/Java** examples.

After this lesson, learners will be able to:

1. Distinguish **business effective time**, **ingestion time**, **comparison time**, and **watermark**.
2. Select the right "effective at check time" record when CDC events arrive out of order.
3. Classify discrepancies into **MATCH**, **PENDING**, **CONFLICT**, **STALE_OVERDUE**, or **MISSING_OVERDUE** instead of merely true/false.
4. Write PostgreSQL SQL to produce reproducible **as-of** reconciliations and compute coverage and consistency rates.
5. Use Java 17 to build rules with **grace periods**, quality gates, and actionable reason codes.
6. Design reconciliation, idempotent replay, and monitoring by source, version, partition, and SLA.

## 1. Why Can Comparing Two "Current" Tables Produce False Errors?

Suppose CRM is the authoritative source for customer status. Table `billing_customer` is the replica used for billing. At 09:40 UTC, CRM updates customer `C102` from `ACTIVE` to `SUSPENDED`; the replica continues showing `ACTIVE` until the sync event arrives at 10:30.

| UTC Time | CRM (source) | Billing (received replica) | Appropriate Conclusion |
| --- | --- | --- | --- |
| 09:35 | ACTIVE | ACTIVE | Both sources currently align. |
| 09:40 | SUSPENDED | ACTIVE | New version exists not yet synced. |
| 10:00 | SUSPENDED | ACTIVE | **PENDING_REPLICATION** if grace window has not expired. |
| 10:25 | SUSPENDED | ACTIVE | Reached 45-minute limit per illustrative policy. |
| 10:30 | SUSPENDED | SUSPENDED | Sync completed; current states match. |
| 10:50 | SUSPENDED | SUSPENDED | **MATCH** at comparison time 10:50. |

Being **MATCH at 10:50** does not erase the fact that the update stream **breached SLA at 10:25**. Preserve two forms of evidence: **consistency at a snapshot** and **history of lag/overdue replication**.

The opposite scenario: if two tables have disagreed for hours with no pending events in flight, treat it as a **consistency defect**, without extending the grace period arbitrarily.

### 1.1. Separating Consistency from Other Quality Dimensions

| Dimension | Question in the CRM/Billing Scenario |
| --- | --- |
| **Completeness** | Were all expected customer records/CDC events received? |
| **Validity** | Do statuses belong to domain `ACTIVE`, `SUSPENDED`, `CLOSED`? |
| **Accuracy** | Does CRM status reflect the authoritative business decision? |
| **Consistency** | Do both systems represent the same status under the agreed snapshot/sync window? |
| **Uniqueness** | Are there multiple versions sharing the same key and version number? Are there duplicate event IDs beyond valid retries? |
| **Timeliness** | How quickly does Billing receive and apply updates within SLA? |

**Two sources holding the same value does not by itself prove either source is accurate.** Likewise, two sources differing does not always prove bad data if one source is not yet past its update deadline.

## 2. Clocks in Data Systems

A CDC record should carry enough metadata to distinguish time dimensions:

| Field | Meaning | Example |
| --- | --- | --- |
| `effective_at` / `event_at` | Time the change takes effect per business or source event time. | 09:40 UTC |
| `source_committed_at` | Time transaction committed at producer; may differ from effective time. | 09:41 UTC |
| `ingested_at` | Time pipeline/replica received the event. | 10:30 UTC |
| `processed_at` | Time replica successfully applied the event. | 10:31 UTC |
| `as_of` | Fixed milestone used to reproduce check results. | 10:00 UTC |
| `source_version` / `sequence` | Change order within an entity. | v2 |
| `watermark` / `applied_offset` | Signal confirming how far source/consumer has processed. | processed offset |

**Event time is not ingestion time.** An older event can arrive after a newer event; picking `MAX(ingested_at)` to determine "latest state" can **roll data backward** to an obsolete version.

**Effective time does not always equal commit time either.** Events can be future-dated or adjusted retroactively. Real systems need conventions selecting state by `(effective_at, version)`, handling corrections, and monitoring clock skew across systems.

### 2.1. "As-Of" Has Two Dimensions

To reproduce the answer to "what did the system know at 10:00?", you need at least:

- **Effective time:** select only records with `effective_at <= 10:00`.
- **System-presence time:** select only records with `ingested_at <= 10:00` or `processed_at <= 10:00`, depending on what is being audited.

This is **bitemporal** thinking: a record may be effective from 09:40 yet only become known to the system at 10:30. Querying 10:00 history against today's updated table **without bounding ingestion time** accidentally leaks "future knowledge."

Example:

~~~text
CRM       09:40: C102 -> SUSPENDED
Billing   08:15: C102 -> ACTIVE
                          |
As-of 10:00: CRM=SUSPENDED, Billing=ACTIVE --> PENDING
                          |
Billing   10:30 receives event with effective_at=09:40
                          |
As-of 10:50: CRM=SUSPENDED, Billing=SUSPENDED --> MATCH
~~~

Do not overwrite the `as_of=10:00` result to MATCH; create a new evaluation at `as_of=10:50` to preserve the audit trail.

### 2.2. Grace Periods and Watermarks

An illustrative policy for this pipeline gives **the replica up to 45 minutes** from when a CRM change takes effect to reflect the new version. Before the deadline, discrepancies may carry `PENDING_REPLICATION`. Past the deadline, if unsynced, they must transition to `STALE_OVERDUE` or `MISSING_OVERDUE`.

In production, deadlines should reflect **contract and source readiness**:

- If a producer emits events hours after an earlier effective time, SLAs may run from **commit time** or when events became available to consumers, rather than purely `effective_at`.
- **Watermarks** or emitted source offsets versus consumer applied offsets separate "not arrived yet" from "arrived yet failed to process."
- Event times can suffer clock skew; monitor anomalous timestamps with flags.
- Grace periods are bounded and owned, never automatically extended on every replay.

In the SQL examples below, CRM times are close to ingest times, so `effective_at + 45 minutes` is used for clarity. Adjust this when deploying in production.

## 3. Operationally Meaningful Reconciliation State Model

A source/replica pair should emit **a status and reason**, not just a boolean `is_consistent`.

| Status | Illustrative Condition | Handling |
| --- | --- | --- |
| **MATCH** | Replica reflects the required update milestone and values match source. | Passes reconciliation check at `as_of`. |
| **PENDING_REPLICATION** | Replica still holds an older version within the grace window. | Monitor backlog; do not conclude value error yet. |
| **PENDING_MISSING** | Replica for a new entity not yet seen, still within grace. | Wait for event and verify source/offset. |
| **STALE_OVERDUE** | Replica has data yet fails to reflect source update past deadline. | Block per policy, investigate sync/replay. |
| **MISSING_OVERDUE** | Replica lacks entity past deadline. | Investigate lost event/key, block usage. |
| **CONFLICT** | Both sources at the proper comparison milestone hold differing values. | Reconcile authoritative source, fix business/mapping defect. |
| **UNKNOWN_EVIDENCE** | Missing source, watermark, version, unfinalized data, or untrusted source. | HOLD and gather evidence; never auto-PASS. |
| **NOT_APPLICABLE** | Entity falls outside defined reconciliation scope. | Exclude from denominator; document exclusion criteria. |

**Important caveat:** merely having a newer `effective_at` on the replica does not automatically prove it applied all events properly. The training example uses effective time as a **proxy signal**; real systems should reconcile **event IDs, source versions, applied offsets, or causal lineage** to confirm the replica received the exact source version. Lacking version evidence, consider `UNKNOWN_EVIDENCE` instead of MATCH.

One customer can simultaneously trigger two incidents: `STALE_OVERDUE` on consistency and `LATE_ARRIVAL` on timeliness. To measure affected customer rates, count **distinct customers** rather than summing violations across rules.

## 4. PostgreSQL Practice: Reconciling Across Two Points in Time

Examples use **PostgreSQL**, executed sequentially in **the same session** with temp tables. All illustrative timestamps are UTC. Assume:

- CRM is authoritative for `customer_status`.
- Billing is a replica at the same grain: **one current status per `customer_id`**.
- Each change in each system has an increasing `source_version` per customer; out-of-order arrivals are allowed while retaining full history.
- `effective_at` and `ingested_at` are trustworthy in the example; CRM emits within minutes of changes taking effect.
- Replication grace window is **45 minutes from CRM effective time** per illustrative policy.

### 4.1. CRM Change Table

~~~sql
CREATE TEMP TABLE crm_updates (
    customer_id    text NOT NULL,
    source_version int NOT NULL,
    customer_status text NOT NULL,
    effective_at   timestamptz NOT NULL,
    ingested_at    timestamptz NOT NULL,
    PRIMARY KEY (customer_id, source_version)
);

INSERT INTO crm_updates
  (customer_id, source_version, customer_status,
   effective_at, ingested_at)
VALUES
  ('C101', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C102', 1, 'ACTIVE',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C102', 2, 'SUSPENDED',
   '2026-12-10 09:40+00', '2026-12-10 09:41+00'),
  ('C103', 1, 'ACTIVE',
   '2026-12-10 07:00+00', '2026-12-10 07:01+00'),
  ('C104', 1, 'ACTIVE',
   '2026-12-10 09:50+00', '2026-12-10 09:51+00'),
  ('C105', 1, 'ACTIVE',
   '2026-12-10 07:30+00', '2026-12-10 07:31+00'),
  ('C106', 1, 'SUSPENDED',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C107', 1, 'SUSPENDED',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C107', 2, 'ACTIVE',
   '2026-12-10 09:35+00', '2026-12-10 09:36+00'),
  ('C108', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C109', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 08:01+00'),
  ('C109', 2, 'SUSPENDED',
   '2026-12-10 09:00+00', '2026-12-10 09:01+00');
~~~

CRM has **12 history rows** representing **9 active customers** at 10:00. Counting 12 as the denominator for customer consistency rate is wrong; select **the latest effective version per customer at the check timestamp**.

### 4.2. Billing Change Table

~~~sql
CREATE TEMP TABLE billing_updates (
    customer_id     text NOT NULL,
    source_version  int NOT NULL,
    customer_status text NOT NULL,
    effective_at    timestamptz NOT NULL,
    ingested_at     timestamptz NOT NULL,
    PRIMARY KEY (customer_id, source_version)
);

INSERT INTO billing_updates
  (customer_id, source_version, customer_status,
   effective_at, ingested_at)
VALUES
  ('C101', 1, 'ACTIVE',
   '2026-12-10 08:05+00', '2026-12-10 08:06+00'),
  ('C102', 1, 'ACTIVE',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C102', 2, 'SUSPENDED',
   '2026-12-10 09:40+00', '2026-12-10 10:30+00'),
  ('C103', 1, 'SUSPENDED',
   '2026-12-10 07:15+00', '2026-12-10 07:16+00'),
  ('C105', 1, 'ACTIVE',
   '2026-12-10 07:32+00', '2026-12-10 07:33+00'),
  ('C106', 1, 'ACTIVE',
   '2026-12-10 08:02+00', '2026-12-10 08:03+00'),
  ('C107', 1, 'SUSPENDED',
   '2026-12-10 08:15+00', '2026-12-10 08:16+00'),
  ('C108', 1, 'ACTIVE',
   '2026-12-10 08:08+00', '2026-12-10 10:20+00'),
  ('C109', 2, 'SUSPENDED',
   '2026-12-10 09:00+00', '2026-12-10 09:04+00'),
  ('C109', 1, 'ACTIVE',
   '2026-12-10 08:00+00', '2026-12-10 09:55+00');
~~~

Notice `C109` has an older event `v1 ACTIVE` arriving at Billing at **09:55**, **after** the newer `v2 SUSPENDED` arrived at **09:04**. Picking state by `MAX(ingested_at)` wrongly yields ACTIVE. Select state by effective time and source-defined version order.

`C108` had an event effective at 08:08 yet only ingested by Billing at 10:20. Thus at 10:00 Billing has no C108 record; at 10:50 it does.

### 4.3. Creating Two Checkpoints and As-Of Snapshots

We use two fixed timestamps: **10:00** and **10:50** on 2026-12-10 UTC. Queries avoid `NOW()` so reruns are reproducible.

~~~sql
CREATE TEMP VIEW consistency_asof AS
WITH checkpoints(as_of) AS (
    VALUES
      (TIMESTAMPTZ '2026-12-10 10:00:00+00'),
      (TIMESTAMPTZ '2026-12-10 10:50:00+00')
),
crm_ranked AS (
    SELECT
        p.as_of,
        c.customer_id,
        c.source_version,
        c.customer_status,
        c.effective_at,
        c.ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY p.as_of, c.customer_id
            ORDER BY c.effective_at DESC, c.source_version DESC
        ) AS rn
    FROM checkpoints p
    JOIN crm_updates c
      ON c.effective_at <= p.as_of
     AND c.ingested_at <= p.as_of
),
billing_ranked AS (
    SELECT
        p.as_of,
        b.customer_id,
        b.source_version,
        b.customer_status,
        b.effective_at,
        b.ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY p.as_of, b.customer_id
            ORDER BY b.effective_at DESC, b.source_version DESC
        ) AS rn
    FROM checkpoints p
    JOIN billing_updates b
      ON b.effective_at <= p.as_of
     AND b.ingested_at <= p.as_of
),
pair_state AS (
    SELECT
        c.as_of,
        c.customer_id,
        c.customer_status AS crm_status,
        c.source_version AS crm_version,
        c.effective_at AS crm_effective_at,
        b.customer_status AS billing_status,
        b.source_version AS billing_version,
        b.effective_at AS billing_effective_at,
        c.effective_at + INTERVAL '45 minutes'
            AS replication_deadline
    FROM crm_ranked c
    LEFT JOIN billing_ranked b
      ON b.as_of = c.as_of
     AND b.customer_id = c.customer_id
     AND b.rn = 1
    WHERE c.rn = 1
)
SELECT
    *,
    CASE
        WHEN billing_status IS NULL
          AND as_of < replication_deadline
            THEN 'PENDING_MISSING'
        WHEN billing_status IS NULL
            THEN 'MISSING_OVERDUE'
        WHEN billing_effective_at < crm_effective_at
          AND as_of < replication_deadline
            THEN 'PENDING_REPLICATION'
        WHEN billing_effective_at < crm_effective_at
            THEN 'STALE_OVERDUE'
        WHEN crm_status IS DISTINCT FROM billing_status
            THEN 'CONFLICT'
        ELSE 'MATCH'
    END AS consistency_status
FROM pair_state;
~~~

This is an **illustrative rule for normalized data**. Real systems must add checks: valid domain statuses, no ambiguous versions, valid timestamps, authoritative sources, trusted watermarks, and source event ID reconciliation. When such evidence is missing, return `UNKNOWN_EVIDENCE` and HOLD.

The query uses `LEFT JOIN` from the CRM snapshot to retain **all source customers**; `INNER JOIN` would drop customers absent from Billing and artificially inflate match rates.

### 4.4. Results at Both Points in Time

~~~sql
SELECT
    as_of,
    customer_id,
    crm_status,
    billing_status,
    crm_effective_at,
    billing_effective_at,
    consistency_status
FROM consistency_asof
ORDER BY as_of, customer_id;
~~~

Expected statuses:

| Customer | 10:00 UTC | 10:50 UTC | Cause |
| --- | --- | --- | --- |
| C101 | MATCH | MATCH | Both ACTIVE, Billing reflects compared milestone. |
| C102 | PENDING_REPLICATION | MATCH | CRM SUSPENDED at 09:40, Billing applied at 10:30. |
| C103 | CONFLICT | CONFLICT | CRM ACTIVE, Billing SUSPENDED; grace window passed. |
| C104 | PENDING_MISSING | MISSING_OVERDUE | CRM created at 09:50, Billing has no record. |
| C105 | MATCH | MATCH | Both ACTIVE. |
| C106 | CONFLICT | CONFLICT | CRM SUSPENDED, Billing ACTIVE even though effective time passed. |
| C107 | PENDING_REPLICATION | STALE_OVERDUE | CRM became ACTIVE at 09:35, Billing stuck on 08:15 event. |
| C108 | MISSING_OVERDUE | MATCH | Billing received too late (10:20) vs 08:45 deadline. |
| C109 | MATCH | MATCH | Version selected by effective time/version, not latest ingestion. |

Looking solely at 10:00:

- **3 MATCH:** C101, C105, C109.
- **2 CONFLICT:** C103, C106.
- **3 PENDING:** C102, C104, C107.
- **1 MISSING_OVERDUE:** C108.

At 10:50:

- **5 MATCH:** C101, C102, C105, C108, C109.
- **2 CONFLICT:** C103, C106.
- **1 STALE_OVERDUE:** C107.
- **1 MISSING_OVERDUE:** C104.

C108's status moved from **overdue** to **matched at the later snapshot**, yet **historical deadline-breach records must not be deleted**. Thus current consistency and historical timeliness must be reported separately.

### 4.5. Metric Groups and Proper Denominators

~~~sql
SELECT
    as_of,
    consistency_status,
    COUNT(*) AS customers
FROM consistency_asof
GROUP BY as_of, consistency_status
ORDER BY as_of, consistency_status;

WITH metrics AS (
    SELECT
        as_of,
        COUNT(*) AS eligible_customers,
        COUNT(*) FILTER (
            WHERE consistency_status = 'MATCH'
        ) AS matched_customers,
        COUNT(*) FILTER (
            WHERE consistency_status = 'CONFLICT'
        ) AS confirmed_conflicts,
        COUNT(*) FILTER (
            WHERE consistency_status IN (
                'PENDING_REPLICATION', 'PENDING_MISSING'
            )
        ) AS pending_customers,
        COUNT(*) FILTER (
            WHERE consistency_status IN (
                'STALE_OVERDUE', 'MISSING_OVERDUE'
            )
        ) AS overdue_customers
    FROM consistency_asof
    GROUP BY as_of
)
SELECT
    *,
    ROUND(
        100.0 * matched_customers
              / NULLIF(matched_customers + confirmed_conflicts, 0),
        2
    ) AS comparable_consistency_pct,
    ROUND(
        100.0 * matched_customers
              / NULLIF(eligible_customers, 0), 2
    ) AS confirmed_match_coverage_pct,
    ROUND(
        100.0 * pending_customers
              / NULLIF(eligible_customers, 0), 2
    ) AS pending_pct,
    ROUND(
        100.0 * overdue_customers
              / NULLIF(eligible_customers, 0), 2
    ) AS overdue_pct
FROM metrics
ORDER BY as_of;
~~~

| Metric | 10:00 | 10:50 |
| --- | ---: | ---: |
| `eligible_customers` | 9 | 9 |
| `matched_customers` | 3 | 5 |
| `confirmed_conflicts` | 2 | 2 |
| `pending_customers` | 3 | 0 |
| `overdue_customers` | 1 | 2 |
| `comparable_consistency_pct` | 3/5 = **60%** | 5/7 ≈ **71.43%** |
| `confirmed_match_coverage_pct` | 3/9 = **33.33%** | 5/9 ≈ **55.56%** |
| `pending_pct` | 3/9 = **33.33%** | 0% |
| `overdue_pct` | 1/9 = **11.11%** | 2/9 ≈ **22.22%** |

**Comparable consistency** computes only over customers eligible for direct value comparison. `PENDING` and `OVERDUE` must not be silently counted as MATCH, nor should every unsynced case be labeled a **confirmed value defect**.

The comparable match rate rose from 60% to ~71.43%, yet the overdue rate also climbed from 11.11% to ~22.22%. Hence dashboards must display **multiple metrics simultaneously**, never interpreting a single percentage as "overall quality improved."

### 4.6. Detecting "Extra-to-Source" Records in the Reverse Direction

Checking from CRM to Billing only catches **source customers missing in Billing**. If Billing contains IDs absent from the CRM snapshot, they will not appear in the view above. Check **the reverse direction**:

~~~sql
WITH billing_latest AS (
    SELECT
        customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, source_version DESC
        ) AS rn
    FROM billing_updates
    WHERE ingested_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
      AND effective_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
),
crm_ids AS (
    SELECT DISTINCT customer_id
    FROM crm_updates
    WHERE ingested_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
      AND effective_at <=
        TIMESTAMPTZ '2026-12-10 10:00:00+00'
)
SELECT b.customer_id AS billing_only_customer
FROM billing_latest b
LEFT JOIN crm_ids c
  ON c.customer_id = b.customer_id
WHERE b.rn = 1
  AND c.customer_id IS NULL;
~~~

In the sample, the query returns zero rows. In real systems, a key in Billing missing from CRM could be **a newly created event not yet reverse-synced**, scope-filtering mismatch, unhandled soft-delete, or rogue records. Define via contract whether this is `PENDING`, `ORPHAN`, or `CONFLICT`, rather than concluding solely from key absence.

**Limitation:** the entire analysis uses customers present in the **CRM snapshot** as the denominator; if CRM itself drops customers due to a lost partition, you need a manifest or expected entity list to check **completeness** independently.

## 5. Distinguishing Transient Drift from True Inconsistency

Check three questions in order:

1. **Are both systems comparing the same key and business version?**
2. **Is there evidence a change has not yet been applied, and is the sync window still valid?**
3. **Once both sides reach the required milestone, do values still contradict?**

A discrepancy can have many causes:

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Replica shows old value minutes after CRM change | Normal CDC lag | Compare event/version, watermark, and deadline. |
| Replica shows old value after 2 hours | Backlog, dead-letter, dropped event | Inspect offsets, jobs, DLQ, retries; check past-SLA status. |
| Replica is newer yet differs in status | Wrong mapping logic or sources follow different business rules | Check status contract, event IDs, snapshots, authoritative source. |
| Two versions share the same effective time | Update conflict or ambiguous source ordering | Use version/sequence; report `UNKNOWN_EVIDENCE` if unresolvable. |
| Record missing from reference side | Dropped event, queued, scope/key mismatch | Anti-join, manifest, watermark, grace deadline. |
| Old record arrives after newer record | Out-of-order CDC | Sort by effective time + version; log late event for investigation. |
| Amounts differ alongside differing currency or gross/net | Values not yet comparable | Normalize/reconcile exact unit and business logic. |

**Do not label CONFLICT before the reference updates**, yet **never leave PENDING unbounded**. Past the deadline, emit an actionable status: overdue `STALE_OVERDUE`, `MISSING_OVERDUE`, or `UNKNOWN_EVIDENCE`.

### 5.1. Watermarks Are More Reliable Than Fixed Wait Times

A wait timer is a simple policy, yet does not prove a specific event reached Billing. With CDC metadata:

~~~text
CRM event C102 v2: source_offset = 4315
Producer committed_at = 09:41
Billing applied_offset = 4314 at 10:00
Billing applied_offset = 4315 at 10:30
~~~

At 10:00, there is proof `v2` **has not been applied yet**. At 10:30, the offset reached 4315, yet concluding status requires confirming **successful apply** and contract-compliant key/record state. If the offset passed while status is wrong, that strongly indicates a transformation/consistency bug.

With multi-partition data or parallel consumers, **never compare global offsets when offsets only have per-partition meaning**. Store `(topic, partition, offset)` or corresponding source LSNs, and know commit/ack semantics.

### 5.2. When Change Order Cannot Be Inferred

If `effective_at` is misrecorded, `source_version` is missing, or multiple events tie on both timestamp and version, picking "last by ingest" can corrupt data. Flag `AMBIGUOUS_VERSION` or `UNKNOWN_EVIDENCE` and require the source to fix the contract. Never silently pick one value via `MAX(status)`.

Also account for **cancellations, restorations, soft deletes**, and retroactive updates: a customer absent in Billing may have been validly deleted; completeness and consistency must share the definition of "currently active entity."

## 6. Grace-Aware Quality Gates

A financial report or payment-blocking system may require Billing customer statuses to match CRM before publishing. Yet when pipelines have grace periods, gates should distinguish:

| Situation | Data State | Illustrative Gate Decision |
| --- | --- | --- |
| All customers MATCH, evidence/snapshot complete | Sync meets requirements | **PASS** |
| Discrepancies exist yet within grace period | `PENDING_*` | **HOLD** the subset/window needing verification |
| Confirmed CONFLICT after comparing aligned milestone | `CONFLICT` | **BLOCK** per policy |
| Missing/stale replica past deadline | `MISSING_OVERDUE / STALE_OVERDUE` | **BLOCK** |
| Missing source, manifest, watermark, or ambiguous version | `UNKNOWN_EVIDENCE` | **HOLD**, escalate/block if past SLA |
| Only historical lag alerts already resolved, now fully matched | `MATCH` with late-event finding | May **WARN** if consumers permit |

In the 10:00 and 10:50 examples, because verified **CONFLICT**s exist in both, the batch evaluates to **BLOCK** even though several customers MATCH. In systems supporting partial publish, passing customers may be published under approved policy while retaining scope/coverage metadata so downstream never assumes the full set is consistent.

### 6.1. Aggregations Must Not Hide UNKNOWN States

If counts show 3 MATCH, 2 CONFLICT, 3 PENDING, and 1 MISSING_OVERDUE, you cannot report "6/9 wrong" in terms of **comparable values**. Separate:

- `confirmed_conflicts = 2`: records with differing values when comparable conditions are met.
- `pending_customers = 3`: not yet conclusively determined.
- `overdue_customers = 1`: breached sync/coverage deadline.
- `matched_customers = 3`: proven matching within comparison scope.

The gate may BLOCK on **CONFLICT or OVERDUE**, while dashboards preserve the breakdown to route investigations to the right system.

## 7. Java 17+: As-Of State Evaluation and Grace Periods

Java can consume CDC/snapshot outputs to classify states. The following uses **Java 17+** standard library. `compare` assumes CRM and Billing statuses have already been selected at the right version for `asOf`, and sources carry trustworthy timestamps.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public class TemporalConsistencyGate {
    enum State {
        MATCH,
        PENDING_REPLICATION,
        PENDING_MISSING,
        STALE_OVERDUE,
        MISSING_OVERDUE,
        CONFLICT,
        UNKNOWN_EVIDENCE
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Pair(
        String customerId,
        String crmStatus,
        Instant crmEffectiveAt,
        String billingStatus,
        Instant billingEffectiveAt,
        Instant asOf,
        boolean snapshotVerified
    ) {}

    record Evaluation(Gate gate, List<String> reasons) {}

    static State compare(Pair pair) {
        if (pair == null || !pair.snapshotVerified()
                || pair.crmStatus() == null
                || pair.crmEffectiveAt() == null
                || pair.asOf() == null
                || pair.crmEffectiveAt().isAfter(pair.asOf())
                || (pair.billingEffectiveAt() != null
                    && pair.billingEffectiveAt().isAfter(pair.asOf()))) {
            return State.UNKNOWN_EVIDENCE;
        }

        Duration grace = Duration.ofMinutes(45);
        Instant deadline = pair.crmEffectiveAt().plus(grace);
        boolean beforeDeadline = pair.asOf().isBefore(deadline);

        if (pair.billingStatus() == null
                || pair.billingEffectiveAt() == null) {
            return beforeDeadline
                ? State.PENDING_MISSING
                : State.MISSING_OVERDUE;
        }

        if (pair.billingEffectiveAt().isBefore(pair.crmEffectiveAt())) {
            return beforeDeadline
                ? State.PENDING_REPLICATION
                : State.STALE_OVERDUE;
        }

        return pair.crmStatus().equals(pair.billingStatus())
            ? State.MATCH : State.CONFLICT;
    }

    static Evaluation gate(List<State> states, boolean requiredChecksDone) {
        if (states == null || states.isEmpty() || !requiredChecksDone) {
            return new Evaluation(Gate.HOLD,
                List.of("INSUFFICIENT_EVIDENCE"));
        }

        List<String> reasons = new ArrayList<>();
        boolean block = false;
        boolean hold = false;

        for (State state : states) {
            if (state == null || state == State.UNKNOWN_EVIDENCE) {
                hold = true;
                reasons.add("UNKNOWN_EVIDENCE");
            } else if (state == State.CONFLICT
                    || state == State.STALE_OVERDUE
                    || state == State.MISSING_OVERDUE) {
                block = true;
                reasons.add(state.name());
            } else if (state == State.PENDING_REPLICATION
                    || state == State.PENDING_MISSING) {
                hold = true;
                reasons.add(state.name());
            }
        }

        // Known BLOCK is not masked by parts still PENDING.
        Gate decision = block ? Gate.BLOCK : hold ? Gate.HOLD : Gate.PASS;
        return new Evaluation(decision, List.copyOf(reasons));
    }

    public static void main(String[] args) {
        Instant t1 = Instant.parse("2026-12-10T10:00:00Z");
        Instant t2 = Instant.parse("2026-12-10T10:50:00Z");
        Instant changed = Instant.parse("2026-12-10T09:40:00Z");
        Instant older = Instant.parse("2026-12-10T08:15:00Z");

        Pair at1000 = new Pair(
            "C102", "SUSPENDED", changed,
            "ACTIVE", older, t1, true
        );
        Pair at1050 = new Pair(
            "C102", "SUSPENDED", changed,
            "SUSPENDED", changed, t2, true
        );

        System.out.println(compare(at1000)); // PENDING_REPLICATION
        System.out.println(compare(at1050)); // MATCH

        List<State> batch = List.of(
            State.MATCH, State.PENDING_REPLICATION,
            State.CONFLICT, State.PENDING_MISSING,
            State.MATCH, State.CONFLICT,
            State.PENDING_REPLICATION,
            State.MISSING_OVERDUE, State.MATCH
        );
        System.out.println(gate(batch, true).gate()); // BLOCK
    }
}
~~~

**Intentional limitations:** Java does not fetch as-of records from the CDC store; record selection must follow the same temporal logic as SQL. Equivalence tests must validate SQL/Java rules on identical test suites. In production, `snapshotVerified` must never be `true` when manifests, source versions, watermarks, or source check results are missing.

If a `WARN` state is needed for matched records with **historical SLA violations**, compute and store a separate timeliness metric; never alter value-reconciliation logic to erase breach records.

## 8. Pipeline Monitoring and Anomaly Detection

Metrics should break down by **source, partition, batch, business group, rule version, as-of, and close time**:

| Metric | Calculation / Grain | Purpose |
| --- | --- | --- |
| `eligible_entities` | CRM entities in locked snapshot | Clear denominator. |
| `matched_entities` | MATCH entity count | Counts evidenced alignments. |
| `confirmed_conflicts` | CONFLICT entity count | Tracks verified contradictions. |
| `pending_entities` | `PENDING_MISSING + PENDING_REPLICATION` count | Measures due-pending backlog. |
| `overdue_entities` | `STALE_OVERDUE + MISSING_OVERDUE` count | Overdue incidents needing action. |
| `reference_coverage_pct` | Entities with Billing record / eligible CRM entities | Detects dropped/slow initial records. |
| `comparable_consistency_pct` | `MATCH / (MATCH + CONFLICT)` | Match rate strictly on comparable set. |
| `lag_minutes_p95` | 95th percentile CDC apply lag from event/commit to `processed_at` | Detects choked streams; never average batch p95s. |
| `watermark_lag` | Gap between source and consumer watermarks in **same partition/unit** | Identifies CDC backlog. |
| `reconciliation_coverage_pct` | Entities classified into concrete status / expected entities | Detects incomplete rule runs or missing snapshots. |
| `gate_status` | PASS/HOLD/BLOCK decision per batch/run | Controls publication. |

**Never take simple averages of rates across unequally sized groups.** To aggregate consistency rates, sum `matched_entities` and `comparable_entities` across **non-overlapping** groups first, then divide. If one customer belongs to multiple sources, deduplicate or define grain as `(customer, source)`.

### 8.1. Example of an Actionable Alert

A useful alert:

~~~text
DATA_QUALITY / CONSISTENCY
rule=REPLICA_STALE_OVERDUE
dataset=billing_customers
as_of=2026-12-10T10:50:00Z
source=CRM
affected_customer=C107   (stored only in access-controlled incident store)
crm_effective_at=2026-12-10T09:35:00Z
replica_effective_at=2026-12-10T08:15:00Z
deadline=2026-12-10T10:20:00Z
status=STALE_OVERDUE
action=check_cdc_offset_and_replay
~~~

In public metric systems, **never** put `customer_id`, account numbers, or sensitive payloads in time-series labels. Keep only `rule_code`, dataset, source, partition, severity, group, and run; specific keys stay inside an access-controlled evidence store.

### 8.2. A Standard Monitoring Pipeline

~~~mermaid
flowchart TD
    C["CRM CDC: event + version + effective_at"] --> R["Raw history + ingest timestamp"]
    B["Billing CDC: event + version + effective_at"] --> R
    R --> S["Lock as-of snapshot per source"]
    S --> V["Check validity, uniqueness, completeness"]
    V --> J["Temporal as-of reconciliation"]
    J --> G{"Quality gate"}
    G -->|PASS| P["Publish trusted snapshot"]
    G -->|HOLD| H["Wait for watermark / evidence"]
    G -->|BLOCK| Q["Quarantine / incident / replay"]
    J --> M["Metric store, dashboard, alert"]
    Q --> R
~~~

This sequence avoids two common errors: comparing a mid-update table against a locked table, and concluding "zero errors" when the reconciliation job has not finished.

## 9. Handling Discrepancies and Controlled Replay

When `STALE_OVERDUE`, `MISSING_OVERDUE`, or `CONFLICT` is detected:

1. **Isolate:** log `run_id`, `as_of`, source, customer/group, partition, and the first stage showing divergence.
2. **Preserve immutable evidence:** store source events, `event_id`, `source_version`, timestamps, applied offsets, raw records, and comparison snapshots.
3. **Classify root cause:** CDC lag, lost data, schema/mapping bug, out-of-order, retry duplication, timezone bug, unlocked snapshot, or genuine business conflict.
4. **Check timeliness and completeness:** did source commit? Did consumer read? Is event in DLQ? Were partitions or offsets lost?
5. **Fix at the right place:** fix producer/mapping/CDC consumer or verify business status; never manually `UPDATE` Billing to match CRM without evidence.
6. **Idempotent replay:** re-apply keyed by `(customer_id, source_version)` or `event_id`; prevent older events from overwriting newer versions. Log reprocessing and preserve lineage.
7. **Re-reconcile:** rerun both **old as-of** and **current snapshot**. Old snapshots record historical defects; current snapshots verify remediation.
8. **Quality gate:** lift publish blocks only when policy and related quality dimensions pass; if exempted, record approver, expiration, scope, and downstream impact.
9. **Prevent recurrence:** monitor source/consumer offsets, watermark lag, schema changes, overdue customers, and replay rates.

For C109, replaying older `v1` must **never** alter active `v2`. If target `UPSERT` ignores versions, a late old event can overwrite newer state; this is a **consistency and idempotency** defect, not that "the old event was inherently wrong."

### 9.1. Example of a Safe UPSERT Condition

Implementation idea: apply a version only when `source_version` is **greater than** the existing version for the same customer (or apply contract-compliant temporal/sequence rules), for example:

~~~sql
CREATE TEMP TABLE billing_current (
    customer_id text PRIMARY KEY,
    source_version int NOT NULL,
    customer_status text NOT NULL
);

INSERT INTO billing_current VALUES
    ('C109', 2, 'SUSPENDED');

-- Late older event v1: must not overwrite v2.
INSERT INTO billing_current
    (customer_id, source_version, customer_status)
VALUES ('C109', 1, 'ACTIVE')
ON CONFLICT (customer_id) DO UPDATE
SET
    source_version = EXCLUDED.source_version,
    customer_status = EXCLUDED.customer_status
WHERE EXCLUDED.source_version > billing_current.source_version;

SELECT * FROM billing_current WHERE customer_id = 'C109';
-- Result remains v2 / SUSPENDED.
~~~

In models with retroactive effective-time changes or multi-writer entities, checking strictly greater version may be insufficient; define explicit contracts for effective time, transaction ordering, and conflict resolution.

## 10. Practice Exercises

Using the lesson's `crm_updates`, `billing_updates` tables and `consistency_asof` view:

1. **Identifying lag:** explain why C102 is `PENDING_REPLICATION` at 10:00 yet `MATCH` at 10:50. Did C102 breach the 45-minute replication SLA?
2. **Distinguishing missing vs stale:** compare C104's `PENDING_MISSING` at 10:00 with `MISSING_OVERDUE` at 10:50; contrast with C107's `STALE_OVERDUE`.
3. **Out-of-order events:** query both Billing records for C109. If you pick the row with `MAX(ingested_at)`, what status results? Why is that wrong?
4. **Reading rates:** compute `comparable_consistency_pct` and `confirmed_match_coverage_pct` at both timestamps. Can you conclude overall quality improved solely from the comparable rate?
5. **Changing grace:** increase the wait window from 45 to 90 minutes. Which statuses change at 10:00 and 10:50? Can policy changes be applied retroactively at will?
6. **Lost records:** insert a customer present only in Billing and absent from CRM at the same timestamp. Write the reverse-direction anti-join and propose classification.
7. **Publishing:** design a gate for a serving table blocking payments when customers are `SUSPENDED`. When must you BLOCK instead of partially publishing?
8. **Watermarks:** if Billing reports applying up to the offset containing C107's update yet still displays `SUSPENDED`, what should be investigated? How does that differ from the offset not arriving yet?
9. **Java:** run `TemporalConsistencyGate`, verifying C102's status at both timestamps. Add tests for missing `snapshotVerified` and missing Billing record.
10. **Safe replay:** run the C109 UPSERT example; explain why checking ingest time alone cannot protect current state.

### Quick Verification Results

- At **10:00 UTC**, among **9 CRM customers**, there are **3 MATCH**, **2 CONFLICT**, **3 PENDING**, and **1 MISSING_OVERDUE**; match rate on comparable set is **3/5 = 60%**.
- At **10:50 UTC**, there are **5 MATCH**, **2 CONFLICT**, **1 STALE_OVERDUE**, **1 MISSING_OVERDUE**; match rate on comparable set is **5/7 ≈ 71.43%**.
- `C102` updated CRM at 09:40, Billing received at 10:30: **50 minutes** lag from effective time, **exceeding 45 minutes** per illustrative SLA, even though it reached MATCH by 10:50.
- `C109` had event v1 arrive at 09:55, later than v2 (09:04): **ingestion** order does not determine current business version.
- `C108` was already overdue with no replica at 10:00; appeared at 10:20 and matched at 10:50 yet historical SLA breach records must still be kept.

## Key Takeaways

**Reconciling data when sources update at different times** must rely on **grain, keys, versions, effective time, ingestion/processing time, as-of, and watermarks**, rather than merely comparing two current tables. Distinguish pre-deadline **PENDING** from post-deadline **STALE/MISSING_OVERDUE** and **CONFLICT** when evidence suffices to establish contradiction. Measure rates against clear denominators, save every snapshot for reproducibility, handle out-of-order CDC with version rules, replay idempotently, and control publication via quality gates. That turns consistency checks into an explainable, sustainably operable data control mechanism.
