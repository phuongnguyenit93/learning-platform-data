# Measuring Freshness by Table, Partition, and Data Group

> **Chapter:** Timeliness  
> **Module:** DATA_QUALITY  
> **Objective:** Measure data *freshness* at the exact **table, partition, and business-group level**, distinguishing event time, ingestion time, publication time, and source watermark; design SLA-aligned thresholds, establish expected sets, handle empty groups, and monitor pipelines with SQL/Java.

## 1. A Recently Updated Table Does Not Mean All Data Is Fresh

A revenue report aggregates three sources:

- **WEB_A:** new orders flow into the warehouse steadily.
- **POS_B:** store transactions arrive late because a sync node disconnected.
- **PARTNER_C:** partner sales arrive in an end-of-day batch.

At evaluation time **10:00 on 10/12/2026 (UTC+07:00)**, `sales.orders` has a record with `ingested_at = 09:59`. Taking only `MAX(ingested_at)`, the system might report “data updated 1 minute ago.”

Yet that measurement **does not prove**:

1. Source POS_B updated; the 09:59 records could all come from WEB_A.
2. Yesterday’s partitions are complete; the pipeline might only be loading today.
3. The corporate-orders segment arrived completely; high retail volume can mask missing corporate orders.
4. Processed events are **new events**; they could be last week’s records backfilled at 09:59.
5. Whether the source system generated new transactions at all; a group with zero transactions today may be completely normal.

Therefore, timeliness must be measured against the **target object that must update**, **meaningful timestamps**, **expected cadence**, **group scope**, and **proof of complete arrival**.

**Principle:** “The table has at least one new row” is fundamentally different from “every partition/group required to update has met its SLA.”

## 2. What Are Timeliness and Freshness?

**Timeliness** describes whether data is delivered and ready when users need it. **Freshness** generally describes how recent data is relative to a reference time or expected source progress, though you must state which timestamp is measured.

A dataset can have valid types, complete columns on received rows, and no duplicate keys, yet remain **too stale** for decision-making. For example: an accurate price table not updated since before a price change; or a 10/12 revenue dashboard still showing end-of-day 09/12 numbers.

### 2.1. Four Common Timestamps

| Field | Timestamp | Question Answered |
| --- | --- | --- |
| `event_time` / `occurred_at` | When the **business event** actually occurred. | Which business time span does the data describe? |
| `source_updated_at` | When the record was updated in the **source system**. | Are there new source changes, including edits to older events? |
| `ingested_at` | When the pipeline **received or loaded** the record. | How long ago did the row reach the staging/intermediate layer? |
| `published_at` | When data **was published and became usable** at target. | How long until consumers received the data? |

Additionally, distinguish `evaluated_at` (fixed check time), `batch_completed_at` (job end), `partition_day` (business partition key), and **source watermark** (source certification of how far events have been processed/covered under agreed semantics).

**Not interchangeable:** a recent `MAX(ingested_at)` may merely reflect a historical replay; an old `MAX(event_time)` may be normal when a source has no activity; a succeeded job does not prove the target table received new data.

### 2.2. Distinct Measurements

Let `t_eval` be the inspection mark:

```text
age_of_newest_event = t_eval - MAX(event_time)
age_of_last_ingest  = t_eval - MAX(ingested_at)
age_of_last_publish = t_eval - MAX(published_at)

event_to_ingest_latency   = ingested_at - event_time
ingest_to_publish_latency = published_at - ingested_at
end_to_end_latency        = published_at - event_time

watermark_lag = t_eval - source_watermark
```

The first three formulas are meaningful only when the group is **expected to have continuous activity** and the timestamps reflect the same kind of progress. `watermark_lag` is interpreted according to **watermark SLA and scope**: a source-wide daily or stream watermark might not let you infer every tenant was covered.

**On-time share** is a separate metric:

```text
on_time_share =
    events published before their respective deadline
    / expected events whose deadlines have concluded
```

Events that never arrived or have not published must not silently vanish from the denominator. Without knowing the expected event set, rates computed from **arrived rows** measure only observed latency, not the source-wide on-time rate.

### 2.3. Negative Values and “Future” Timestamps

If `event_time > ingested_at`, `ingested_at - event_time` is negative. Causes include clock skew, wrong timezones, future-scheduled business timestamps, or corrupted data. Do not coerce to 0 via `GREATEST(0, ...)` because that hides signals needing investigation. Instead, bucket them and apply dedicated clock/time-domain rules.

A future `MAX(event_time)` can also make `age_of_newest_event < 0`. This **does not mean data is “extra fresh”**; verify clock-skew bounds and timestamp semantics.

## 3. Three Measurement Granularities: Table, Partition, and Group

### 3.1. Table-Level Freshness

Example `sales.orders_current`: measures the latest publication or successful materialization time alongside covered source progress.

Useful indicators:

- `latest_published_at` and `time_since_last_publish`.
- `latest_source_watermark` if the table has reliable source progress.
- `active_source_count`, newly published partitions, and overdue sources.
- Row counts, distinct key counts, and manifest/job run statuses.

**Critical limitation:** table-level `MAX` reflects the **freshest group**, easily hiding stale groups. Table-level pass decisions should aggregate across **mandatory groups**, not rely solely on `MAX(timestamp)`.

### 3.2. Partition-Level Freshness

When data is partitioned by `partition_day`, `partition_month`, or tenant, each partition has **different expectations**:

- Today’s partition is still **open**, expected to update repeatedly.
- Yesterday’s partition has a **close deadline**, requiring complete data before cutoff.
- Closed historical partitions **do not need new events every hour**. Computing `NOW() - MAX(event_time)` on last year’s partition makes it look “stale” even though it finalized properly on time.
- A backfilled historical partition must verify **content and version accuracy**; a fresh ingest timestamp does not mean fresh business events.

Therefore, define **`target_watermark`** and **`deadline_at`** per partition/period rather than applying a single “within 5 minutes of now” rule to all historical dates.

### 3.3. Group/Segment-Level Freshness

Examples include grouping by `source_system`, `customer_segment`, `region`, `payment_method`, or `business_unit`. Group-level monitoring catches:

- WEB_A/RETAIL updating while WEB_A/BUSINESS stopped updating.
- POS_B missing a single store or tenant.
- One payment method losing events while all others look normal.
- One product line stopping ingestion while total revenue still rises.

**Watch cardinality:** very small groups may naturally go without events frequently. Attach activity expectations per group, consolidate into stable segments, use heartbeats or manifests, and avoid penalizing groups not expected to emit data.

### 3.4. Relationship Among Levels

| Level | Unit Checked | Pass Criterion | Failure Masked If Measuring Only Higher Levels |
| --- | --- | --- | --- |
| **Table** | One dataset / published version | All **mandatory** groups/partitions pass, not just job run | One source stops ingesting while another keeps flowing. |
| **Partition** | One day / month / partition key | Period data meets its own close deadline | Yesterday’s partition is incomplete while today receives new rows. |
| **Group** | One source / tenant / segment in a period | Progress meets SLA and expected coverage | One segment drops out while partition totals still update. |
| **Event** | One event / record with its own deadline | Arrives or publishes on time | Healthy p95 masks a few critical events delayed heavily. |

These measurements are **complementary**, not interchangeable. A group can be fresh yet missing keys; a partition complete yet published late; a record fresh yet wrong in amount or duplicated.

## 4. Define the Measurement Policy Before Writing SQL

A freshness specification may contain:

| Component | Must Confirm | Illustrative Example |
| --- | --- | --- |
| `dataset` / `grain` | Snapshot table, event stream, event record, or aggregate? | `sales.order_events`, one event ID per source. |
| `partition_key` | Based on event date or ingest date? Which timezone? | `partition_day` in business timezone UTC+07:00. |
| `group_dimensions` | Groups measured independently. | `source_system + customer_segment`. |
| `expected_set` | Groups, periods, and **expected keys/event counts** from independent source. | Manifest with expected event IDs/counts. |
| `expected_through` | Up to **which point** the source must cover events. | 09:50 UTC+07:00 for the latest window. |
| `deadline_at` | By when `expected_through` must be achieved. | 09:55 UTC+07:00. |
| `source_watermark` | Progress mark certified by source/connector. | Processed through 09:54 per contract. |
| `max_lag` / `grace` | Delay tolerance, schedule, close deadline, late-arrival handling. | 5 minutes or owner-approved end-of-day cutoff. |
| `no_data_policy` | Are zero events normal, and what proof confirms it? | Source emits `NO_EVENTS_CONFIRMED` for the period. |
| `severity`, `owner`, `action` | Action thresholds, owning team, response. | Alert, block publication, open ticket. |

Never derive expected counts from **received** row counts: if an entire batch goes missing, `observed=expected` becomes falsely equal. Manifests, event offsets, source key lists, or independent reconciliations provide a far better baseline.

### 4.1. Aligning Time Cutoffs with SLAs and Business Schedules

Sources follow different rhythms:

- **Streaming:** may need publication within minutes of events, per commitment.
- **Hourly batch:** the 09:00–10:00 window has a receipt deadline after the window closes.
- **End-of-day batch:** day D data may need finalization before 08:00 on day D+1.
- **Business days:** may produce no batches on weekends/holidays if specified in the contract.
- **On-demand sources:** zero new events may not be an error; require heartbeats or zero-activity confirmations.

A blanket “data must be less than 15 minutes old” threshold generates false alarms across daily batches. Conversely, waiving checks whenever a source is “low-volume” destroys the ability to detect dead pipelines.

### 4.2. Two Independent Marks: Source Progress vs. Publication Time

**The source catching up does not guarantee users have the data.** A connector’s watermark may reach 09:50 while curated tables remain unpublished due to a downstream job failure. Conversely, if the curated table republishes old data, publication time looks fresh while **the source has fallen behind**.

Two SLAs may therefore be needed:

1. **Source coverage SLA:** `source_watermark >= expected_through` before `deadline_at`.
2. **Publication SLA:** data for the period/group is materialized and queryable in target tables before `publish_deadline_at`.

Never substitute `MAX(published_at)` for watermark, or vice versa.

## 5. Example Dataset: Same Table, Different Group Freshness

Assume evaluation at **2026-12-10 10:00:00+07:00**, requiring events through **09:50** to be present before **09:55** for active groups. `expected_events` is the **count of distinct event IDs expected through 09:50**, not for the full day.

| Partition | Group | Expected IDs | Observed IDs | Source Watermark | Evidence | Verdict |
| --- | --- | ---: | ---: | --- | --- | --- |
| 2026-12-10 | WEB_A / RETAIL | 120 | 120 | 09:54 | Source confirmed ready | **`PASS`** |
| 2026-12-10 | WEB_A / BUSINESS | 50 | 41 | 09:47 | Manifest shows gaps | **`FAIL`** |
| 2026-12-10 | APP_C / RETAIL | 60 | 60 | 09:40 | Enough IDs, yet source progress has not covered 09:50 | **`FAIL`** |
| 2026-12-10 | POS_B / RETAIL | 0 | 0 | Not required by record rule | Source confirmed zero transactions for period | **`NOT_APPLICABLE`** for event freshness |
| 2026-12-10 | PARTNER_D / BUSINESS | 20 | 20 | Missing | Missing reference progress evidence | **`INSUFFICIENT_DATA`** |

WEB_A/RETAIL might contain an `ingested_at = 09:59` row that makes table-level `MAX(ingested_at)` look brand new, yet that **does not erase** the two `FAIL` groups. `PARTNER_D` has all expected observed events yet lacks watermark evidence: full freshness cannot be concluded as **passing**.

**Note:** If a group has `expected_events=0` and confirmed zero events, **event-level** freshness may be `NOT_APPLICABLE`, yet the source’s **heartbeat/manifest receipt SLA** must still be measured separately. “No events” does not automatically prove the source is alive.

### 5.1. Historical Partitions Do Not Need Freshness Against the Current Clock

Partition `2026-11-01` closed on time and has no announced amendments. Its `MAX(event_time)` is weeks older than 10/12, which **is expected**. Partition freshness must check whether it published before its deadline with period-completion evidence, not compare the last event’s age against 10/12.

When a **backfill** runs on 10/12 for partition 01/11, measure two things: (a) how long after the backfill request the patch published; (b) whether the repaired history is complete and accurate. Historical events retain their old `event_time` even though `published_at` is new.

## 6. Evaluation Outcomes: Pass, Fail, Insufficient Data, Not Applicable

To avoid confusing data incidents with telemetry failures, record results per rule:

| Outcome | Example in Freshness Checks | Action |
| --- | --- | --- |
| `PASS` | Mandatory group covered through target watermark with all expected keys before deadline. | Store evidence; continue checking other dimensions. |
| `FAIL` | Deadline passed and manifest proves missing event IDs, or source confirms watermark missed target. | Alert/trace partition, initiate backfill, assess blast radius. |
| `INSUFFICIENT_DATA` | Before deadline; missing manifest; missing watermark metadata needed to decide. | Log reason, owner, and recheck time. |
| `NOT_APPLICABLE` | Group has **0 expected events** and source explicitly confirmed inactivity. | Exclude from event-freshness denominator; monitor heartbeat/source separately. |
| `EXECUTION_ERROR` (separate) | SQL timeout, unreadable evidence table, or job did not run. | Record technical status; do not mark records `PASS`. |

**One incident can yield two outcomes:** if a watermark is missing past deadline, the **evidence-backed data-quality** rule may be `INSUFFICIENT_DATA`, while the **telemetry/heartbeat SLA** rule is `FAIL`. Record two separate rule IDs rather than bending outcome meanings to make KPIs look clean.

### 6.1. Conditional Decision Flow

```mermaid
flowchart TD
    A["Manifest and policy per dataset/partition/group"] --> B{"Expected/target/deadline inputs valid?"}
    B -->|No| C["INSUFFICIENT_DATA: missing preconditions"]
    B -->|Yes| D{"Expected events = 0?"}
    D -->|Yes, no-events confirmed| E["NOT_APPLICABLE for event freshness"]
    D -->|Yes, unverified| C
    D -->|No| F{"Enough event IDs and progress >= target?"}
    F -->|Yes and evidence ready| G["PASS"]
    F -->|Not yet| H{"Deadline passed?"}
    H -->|No| C
    H -->|Yes, proven gaps / behind watermark| I["FAIL"]
    H -->|Yes, but lacking decisive evidence| C
    C --> J["Recheck, telemetry alert, and owner"]
```

This is an **illustrative flow**; precedence among key errors, missing rows, missing watermarks, and overdue conditions must be explicitly specified so SQL and Java implementations return identical verdicts.

### 6.2. When Can `FAIL` Be Concluded From Counts Alone?

If a trusted manifest says **50 distinct event IDs** are required, yet past deadline the consumer sees only 41 IDs, that is proof of **at least 9 missing events in the finalized scope**. You may mark period completeness/timeliness `FAIL`, even if the watermark is unavailable.

Conversely, if 50 is merely a historical daily average estimate, it must not be used like a firm manifest to mark individual events `FAIL`. Issue a volume **anomaly alert** or pending-verification status rather than treating a statistical baseline as ground truth.

## 7. Multi-Level Freshness Metrics and Denominators

### 7.1. Table- and Group-Level Metrics

| Metric | Definition | Denominator / Caveats |
| --- | --- | --- |
| `latest_event_at` | Maximum event time among received rows in group. | Blind to unarrived events; observational only. |
| `latest_ingested_at` | Maximum ingestion timestamp. | Can rise during replays/backfills. |
| `latest_published_at` | Maximum publication timestamp. | Could reflect republishing stale data. |
| `source_watermark` | Verified source progress milestone. | Must understand watermark semantics and scope. |
| `watermark_gap` | `expected_through - source_watermark`. | Progress gap vs. **period/group target**, not current wall-clock age. |
| `deadline_delay` | `evaluated_at - deadline_at` when overdue and unmet. | Do not report late if met before deadline. |
| `arrival_coverage` | `observed_distinct_event_ids / expected_event_ids`. | Valid only when manifest IDs/counts are trustworthy and same-scope. |
| `decision_coverage` | `(P+F)/(P+F+U)`. | Computed over **mandatory candidate groups**, excluding N/A. |
| `group_pass_share_decided` | `P/(P+F)`. | Do not count U as PASS or extrapolate across whole dataset. |
| `event_on_time_share` | Events published before deadline / decided expected events. | Must include lost/overdue events. |

**Note on “enough rows”:** *delivery* count does not equal *event* count. 100 deliveries may represent only 70 event IDs due to retries; and 100 event IDs do not prove the exact 100 expected IDs if substituted by others. If the manifest lists IDs, compare **key sets** rather than just `COUNT(DISTINCT)`; counting is a screening step, not absolute proof of completeness.

### 7.2. Aggregating From Groups Up to Partitions and Tables

Let `P`, `F`, `U`, `A` be the counts of **expected groups** with each respective outcome:

```text
required_candidates = P + F + U
decided_groups = P + F
decision_coverage = decided_groups / required_candidates
pass_share_on_decided = P / decided_groups
```

If `required_candidates = 0`, report the rate as **indeterminate or not applicable** per policy; never default to 100%.

**Zero-tolerance** rollup policy:

```text
if any required group = FAIL: overall = FAIL
else if any required group = INSUFFICIENT_DATA: overall = INSUFFICIENT_DATA
else if all required groups = PASS: overall = PASS
else if only N/A groups and evidence sound: overall = NOT_APPLICABLE
```

Another system might use severity weights or pass-rate thresholds, provided it publishes them explicitly. **Never replace group statuses with a single `MIN`/`MAX` timestamp** without knowing which group failed and which consumers are impacted.

### 7.3. Lower and Upper Bounds When Some Groups Are Unassessed

For candidate groups `N=P+F+U` with equal weights, bounds on the group failure share are:

```text
confirmed_failure_lower_bound = F / N
possible_failure_upper_bound = (F + U) / N
```

These are **scenario bounds over the evaluated groups**, not statistical confidence intervals. If some `U` groups later prove not to require updates, the denominator shifts; do not cite these bounds as enterprise-wide data percentages without verifying source coverage.

## 8. PostgreSQL: Profiling Timestamps by Table, Partition, and Group

Consider illustrative storage tables:

```text
order_event_deliveries(
    batch_id text,
    dataset_name text,
    partition_day date,
    source_system text,
    customer_segment text,
    event_id text,
    event_time timestamptz,
    ingested_at timestamptz,
    published_at timestamptz
)
```

One row represents **one event delivery**; retries may occur. `partition_day` is the agreed business date in UTC+07:00, **not** defaulted to `DATE(ingested_at)`. Ensure `dataset_name, partition_day, source_system, customer_segment` are non-null and normalized per contract; missing group keys belong to a separate completeness rule.

### 8.1. Latest Timestamps by Table

```sql
SELECT
    dataset_name,
    COUNT(*) AS delivery_rows,
    COUNT(DISTINCT event_id) AS distinct_known_event_ids,
    COUNT(*) FILTER (WHERE event_id IS NULL) AS missing_event_id_rows,
    MAX(event_time) AS newest_observed_event_at,
    MAX(ingested_at) AS latest_ingest_at,
    MAX(published_at) AS latest_publish_at
FROM order_event_deliveries
WHERE batch_id = :batch_id
GROUP BY dataset_name;
```

`COUNT(DISTINCT event_id)` ignores `NULL`, and `MAX` ignores `NULL` timestamps. Parameters like `:batch_id` and `:...` below are application/driver bind parameters, **not** auto-generated PostgreSQL variables.

If the table is empty, `GROUP BY dataset_name` returns zero rows. **Never** interpret zero result rows as “zero violations”; join from the **expected** dataset/partition manifest to detect tables that stopped updating.

### 8.2. Timestamps by Partition

```sql
SELECT
    dataset_name,
    partition_day,
    COUNT(*) AS deliveries,
    COUNT(DISTINCT (source_system, event_id))
        AS distinct_known_source_events,
    MAX(event_time) AS newest_event_at,
    MAX(ingested_at) AS latest_ingest_at,
    MAX(published_at) AS latest_publish_at
FROM order_event_deliveries
WHERE batch_id = :batch_id
GROUP BY dataset_name, partition_day
ORDER BY dataset_name, partition_day;
```

In PostgreSQL, `COUNT(DISTINCT (source_system, event_id))` counts distinct composite pairs; pairs with missing component keys should be checked **separately** rather than silently treated as valid events. In multi-tenant data, include `tenant_id` in the key if required by contract.

**Do not use** `latest_ingest_at` on an old partition to infer all historical events are fresh: backfills also advance ingest timestamps.

### 8.3. Timestamps by Both Partition and Group

```sql
SELECT
    dataset_name,
    partition_day,
    source_system,
    customer_segment,
    COUNT(*) AS delivery_rows,
    COUNT(DISTINCT event_id) AS distinct_event_ids,
    COUNT(*) FILTER (
        WHERE event_id IS NULL OR BTRIM(event_id) = ''
    ) AS missing_event_id_rows,
    MAX(event_time) AS newest_observed_event_at,
    MAX(ingested_at) AS latest_ingest_at,
    MAX(published_at) AS latest_publish_at
FROM order_event_deliveries
WHERE batch_id = :batch_id
GROUP BY dataset_name, partition_day, source_system, customer_segment
ORDER BY dataset_name, partition_day, source_system, customer_segment;
```

This is an **observational profiling** step, not yet a full freshness check because it **cannot surface completely absent groups**. To confirm `POS_B/RETAIL` failed to load when expected, `LEFT JOIN` from the **expected manifest**.

## 9. PostgreSQL: Evaluating Freshness with Manifests and Watermarks

Suppose the system maintains three **governed** metadata tables:

```text
dq_run_context(
    run_id text PRIMARY KEY,
    evaluated_at timestamptz NOT NULL
)

dq_expected_groups(
    run_id text,
    dataset_name text,
    partition_day date,
    source_system text,
    customer_segment text,
    expected_distinct_events bigint,
    expected_through timestamptz,
    deadline_at timestamptz,
    no_events_confirmed boolean
)

dq_source_progress(
    run_id text,
    dataset_name text,
    partition_day date,
    source_system text,
    customer_segment text,
    watermark_at timestamptz,
    reference_ready boolean
)
```

**Critical data contracts:**

1. `dq_expected_groups` has **one row** per `(run_id, dataset_name, partition_day, source_system, customer_segment)`; `dq_source_progress` has at most one matching row.
2. `expected_distinct_events` is the count of **distinct event IDs expected through `expected_through`** in the group, sourced from an independent manifest. Never use delivery count or the target table itself as expected.
3. `deadline_at` is when the window’s data must be complete, not necessarily equal to `expected_through`.
4. `watermark_at` means **coverage through that timestamp** specifically for that **source, group, and partition**. If only a source-wide watermark exists and the contract does not guarantee coverage across all groups, **do not** infer individual groups are complete.
5. `reference_ready` must carry evidence of watermark trustworthiness, not just a non-`NULL` check.
6. Records missing `event_id` or with unresolved group/partition keys must be reported separately; the example below counts known event IDs.

### 9.1. Generating Outcomes Including Empty Groups

```sql
WITH actual AS (
    SELECT
        dataset_name,
        partition_day,
        source_system,
        customer_segment,
        COUNT(*) AS delivery_rows,
        COUNT(DISTINCT event_id) FILTER (
            WHERE event_id IS NOT NULL AND BTRIM(event_id) <> ''
        ) AS distinct_event_ids,
        COUNT(*) FILTER (
            WHERE event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_id_rows,
        MAX(event_time) AS newest_event_at,
        MAX(ingested_at) AS latest_ingest_at,
        MAX(published_at) AS latest_publish_at
    FROM order_event_deliveries
    WHERE batch_id = :batch_id
    GROUP BY dataset_name, partition_day, source_system, customer_segment
),
assessed AS (
    SELECT
        m.run_id,
        m.dataset_name,
        m.partition_day,
        m.source_system,
        m.customer_segment,
        c.evaluated_at,
        m.expected_distinct_events,
        m.expected_through,
        m.deadline_at,
        COALESCE(a.delivery_rows, 0) AS delivery_rows,
        COALESCE(a.distinct_event_ids, 0) AS observed_distinct_events,
        COALESCE(a.missing_event_id_rows, 0) AS missing_event_id_rows,
        a.newest_event_at,
        a.latest_ingest_at,
        a.latest_publish_at,
        p.watermark_at,
        p.reference_ready,
        CASE
            WHEN m.expected_distinct_events IS NULL
              OR m.expected_distinct_events < 0
              OR m.expected_through IS NULL
              OR m.deadline_at IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN m.expected_distinct_events = 0
             AND m.no_events_confirmed IS TRUE
             AND COALESCE(a.delivery_rows, 0) = 0
                THEN 'NOT_APPLICABLE'
            WHEN m.expected_distinct_events = 0
             AND m.no_events_confirmed IS TRUE
             AND COALESCE(a.delivery_rows, 0) > 0
                THEN 'FAIL'
            WHEN m.expected_distinct_events = 0
                THEN 'INSUFFICIENT_DATA'
            WHEN COALESCE(a.distinct_event_ids, 0) >=
                 m.expected_distinct_events
             AND COALESCE(a.missing_event_id_rows, 0) = 0
             AND p.reference_ready IS TRUE
             AND p.watermark_at >= m.expected_through
                THEN 'PASS'
            WHEN c.evaluated_at < m.deadline_at
                THEN 'INSUFFICIENT_DATA'
            WHEN COALESCE(a.distinct_event_ids, 0) <
                 m.expected_distinct_events
                THEN 'FAIL'
            WHEN p.reference_ready IS TRUE
             AND p.watermark_at < m.expected_through
                THEN 'FAIL'
            ELSE 'INSUFFICIENT_DATA'
        END AS freshness_outcome
    FROM dq_expected_groups AS m
    JOIN dq_run_context AS c ON c.run_id = m.run_id
    LEFT JOIN actual AS a
      ON a.dataset_name = m.dataset_name
     AND a.partition_day = m.partition_day
     AND a.source_system = m.source_system
     AND a.customer_segment = m.customer_segment
    LEFT JOIN dq_source_progress AS p
      ON p.run_id = m.run_id
     AND p.dataset_name = m.dataset_name
     AND p.partition_day = m.partition_day
     AND p.source_system = m.source_system
     AND p.customer_segment = m.customer_segment
    WHERE m.run_id = :run_id
)
SELECT
    *,
    CASE
        WHEN watermark_at IS NULL OR expected_through IS NULL
            THEN NULL
        ELSE EXTRACT(EPOCH FROM (expected_through - watermark_at))
    END AS watermark_gap_seconds,
    CASE
        WHEN freshness_outcome = 'FAIL'
         AND evaluated_at >= deadline_at
            THEN EXTRACT(EPOCH FROM (evaluated_at - deadline_at))
        ELSE NULL
    END AS overdue_seconds_if_failed
FROM assessed
ORDER BY dataset_name, partition_day, source_system, customer_segment;
```

**Interpretation and limitations:**

- Starting with `LEFT JOIN` from the manifest ensures **groups with zero rows** still appear. This is superior to `GROUP BY` on the event table alone.
- `PASS` requires sufficient **known IDs**, zero missing event keys in the group, and a certified watermark ≥ target. If observed rows lack event keys, a separate completeness rule is required.
- Past deadline, having fewer event IDs than the manifest states gives `FAIL` even without a watermark, because the **independent manifest** proves the shortfall. If counts match yet the watermark is missing, return `INSUFFICIENT_DATA` and trigger a separate **telemetry SLA rule** for the overdue watermark.
- If `reference_ready IS TRUE` and watermark < target past deadline, mark freshness `FAIL`; before deadline, keep `INSUFFICIENT_DATA` instead of alerting early.
- When expected = 0 with reliable “no events” proof, `NOT_APPLICABLE` applies only to **event freshness**. If events appear despite a zero-event manifest, there is a manifest–source contradiction requiring investigation (`FAIL` in the example policy).
- The query uses `COUNT(DISTINCT event_id)` as a **count check**. If the manifest provides an **explicit event ID list**, compare membership via anti-join: matching count does not prove matching IDs. Extra/duplicate events or events misrouted to the wrong partition/date require separate rules.
- A watermark may exceed target due to misconfigured semantics or event gaps; verify watermark policy, event sequences, and checksums/manifests. Never pull readiness flags from target table rows themselves.
- Join keys must be **non-`NULL`** with enforced uniqueness per contract. If metadata contains duplicate keys, `LEFT JOIN` multiplies rows and corrupts KPIs; verify uniqueness before running.
- This is a **group-level coverage and timeliness verdict**; it does not certify accuracy, validity, or publication to consumer tables. Publication SLAs need an independent rule when `latest_publish_at` cannot prove all IDs published.

### 9.2. Rolling Up by Partition and Then by Table

Persist Section 9.1 results into `dq_group_freshness_results(run_id, dataset_name, partition_day, source_system, customer_segment, freshness_outcome)` with a unique key. Then:

```sql
WITH per_partition AS (
    SELECT
        run_id,
        dataset_name,
        partition_day,
        COUNT(*) FILTER (WHERE freshness_outcome = 'PASS') AS p,
        COUNT(*) FILTER (WHERE freshness_outcome = 'FAIL') AS f,
        COUNT(*) FILTER (
            WHERE freshness_outcome = 'INSUFFICIENT_DATA'
        ) AS u,
        COUNT(*) FILTER (
            WHERE freshness_outcome = 'NOT_APPLICABLE'
        ) AS a
    FROM dq_group_freshness_results
    WHERE run_id = :run_id
    GROUP BY run_id, dataset_name, partition_day
)
SELECT
    *,
    ROUND(p::numeric / NULLIF(p + f, 0), 4) AS pass_share_decided,
    ROUND((p + f)::numeric / NULLIF(p + f + u, 0), 4)
        AS decision_coverage,
    CASE
        WHEN f > 0 THEN 'FAIL'
        WHEN u > 0 THEN 'INSUFFICIENT_DATA'
        WHEN p > 0 THEN 'PASS'
        WHEN a > 0 THEN 'NOT_APPLICABLE'
        ELSE 'INSUFFICIENT_DATA'
    END AS partition_outcome
FROM per_partition
ORDER BY dataset_name, partition_day;
```

Tables can then be rolled up using the same **zero-tolerance** policy over **expected** partitions. Never group solely over partitions that produced results: if a partition **was never created in the manifest**, it will vanish from reports. Verify completeness of **the manifest itself** against expected partition schedules.

**Important rollup policy:** one `FAIL` partition may block publishing a critical report, whereas an ancillary historical partition with `INSUFFICIENT_DATA` might warn instead of halting the pipeline; distinctions must be owner-approved via severity, never by quietly altering the denominator.

### 9.3. Detecting Groups with Zero Records and Missing Partitions

A question an event table alone cannot answer is “which groups did not appear?” Run an anti-join from `dq_expected_groups`:

```sql
SELECT
    m.run_id,
    m.dataset_name,
    m.partition_day,
    m.source_system,
    m.customer_segment,
    m.expected_distinct_events,
    m.deadline_at
FROM dq_expected_groups AS m
WHERE m.run_id = :run_id
  AND m.expected_distinct_events > 0
  AND NOT EXISTS (
      SELECT 1
      FROM order_event_deliveries AS e
      WHERE e.batch_id = :batch_id
        AND e.dataset_name = m.dataset_name
        AND e.partition_day = m.partition_day
        AND e.source_system = m.source_system
        AND e.customer_segment = m.customer_segment
  )
ORDER BY m.dataset_name, m.partition_day, m.source_system, m.customer_segment;
```

The output lists **groups with positive expectations that are completely absent from the inspected batch**; compare `deadline_at` with `evaluated_at` to distinguish *not yet due* from *overdue*. If a group spans multiple batches for the same period, replace `batch_id = :batch_id` with **the actual SLA data window** to avoid false missing alerts from filtering a single batch.

## 10. Latency Distributions and Unpublished Records

An on-time `MAX(published_at)` is not enough to know **all events** arrived on time. Compute per-record latency (over arrived records) while comparing against the manifest to surface missing records.

### 10.1. Latency Queries on Known Records

```sql
WITH delays AS (
    SELECT
        source_system,
        customer_segment,
        event_id,
        event_time,
        ingested_at,
        published_at,
        EXTRACT(EPOCH FROM (ingested_at - event_time))
            AS event_to_ingest_seconds,
        EXTRACT(EPOCH FROM (published_at - ingested_at))
            AS ingest_to_publish_seconds,
        EXTRACT(EPOCH FROM (published_at - event_time))
            AS end_to_end_seconds
    FROM order_event_deliveries
    WHERE batch_id = :batch_id
)
SELECT
    source_system,
    customer_segment,
    COUNT(*) AS received_deliveries,
    COUNT(*) FILTER (
        WHERE published_at IS NULL
    ) AS not_yet_published_deliveries,
    COUNT(*) FILTER (
        WHERE end_to_end_seconds < 0
    ) AS negative_latency_deliveries,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY end_to_end_seconds
    ) AS p50_end_to_end_seconds,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY end_to_end_seconds
    ) AS p95_end_to_end_seconds,
    MAX(end_to_end_seconds) AS max_end_to_end_seconds
FROM delays
GROUP BY source_system, customer_segment
ORDER BY source_system, customer_segment;
```

`PERCENTILE_CONT` ignores uncomputable (`NULL`) values. The p95/p50 values here measure only **deliveries that already have `published_at`**, where replays might count one event multiple times. To measure latency per **unique event ID**, select the canonical valid publish per event per contract (e.g., first successful publish) before computing distributions. If **events have not arrived**, neither `p95` nor `max` from this table captures the missing set.

Furthermore, `published_at` might record per-event publication or batch publication; confirm its semantics. `ingest_to_publish_seconds` and `event_to_ingest_seconds` can be analyzed separately to locate upstream vs. downstream bottlenecks.

### 10.2. On-Time Rate Requires Per-Event Deadlines

Suppose `dq_expected_events(source_system, event_id, deadline_at, partition_day)` is the **event-ID** manifest, and `dq_canonical_publications` holds at most one confirmed first publication time per event:

```sql
SELECT
    m.source_system,
    m.partition_day,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE p.first_published_at <= m.deadline_at
    ) AS on_time_events,
    COUNT(*) FILTER (
        WHERE p.first_published_at > m.deadline_at
    ) AS late_published_events,
    COUNT(*) FILTER (
        WHERE p.first_published_at IS NULL
    ) AS not_yet_published_events,
    ROUND(
        COUNT(*) FILTER (
            WHERE p.first_published_at <= m.deadline_at
        )::numeric / NULLIF(COUNT(*), 0), 4
    ) AS on_time_share_of_expected
FROM dq_expected_events AS m
LEFT JOIN dq_canonical_publications AS p
  ON p.source_system = m.source_system
 AND p.event_id = m.event_id
GROUP BY m.source_system, m.partition_day;
```

**Limitation:** if run before deadlines, unpublished events are **not yet late**; `on_time_share_of_expected` is interim progress, not the finalized SLA rate. Compare `evaluated_at` against each event’s deadline to separate `PENDING` from `MISSED_DEADLINE`. The manifest must contain exact expected events with unique keys; `dq_canonical_publications` must reflect valid first publications without replay inflation.

## 11. Java 17: Evaluating Freshness by Group

This Java 17 example accepts **partition/group policy** and **verified observed evidence** from the pipeline. Pass `now` (`evaluated_at`) as a fixed parameter so reruns on the same snapshot are reproducible, instead of calling `Instant.now()` per record.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;

public final class GroupFreshnessEvaluator {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Policy(
        String dataset,
        LocalDate partitionDay,
        String sourceSystem,
        String customerSegment,
        Long expectedDistinctEvents,
        Instant expectedThrough,
        Instant deadlineAt,
        boolean noEventsConfirmed
    ) {}

    public record Evidence(
        long observedDistinctEvents,
        long deliveryRows,
        long missingEventIdRows,
        Instant sourceWatermark,
        Boolean referenceReady
    ) {}

    public record Result(
        Outcome outcome,
        String reasonCode,
        long observedDistinctEvents,
        Long expectedDistinctEvents
    ) {}

    public static Result evaluate(
        Policy policy, Evidence evidence, Instant evaluatedAt
    ) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(evidence, "evidence");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        if (evidence.observedDistinctEvents() < 0
                || evidence.deliveryRows() < 0
                || evidence.missingEventIdRows() < 0
                || evidence.observedDistinctEvents() >
                   evidence.deliveryRows()
                || evidence.missingEventIdRows() >
                   evidence.deliveryRows()) {
            throw new IllegalArgumentException(
                "Invalid aggregated evidence counters");
        }

        Long expected = policy.expectedDistinctEvents();
        if (expected == null || expected < 0
                || policy.expectedThrough() == null
                || policy.deadlineAt() == null) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "EXPECTED_MANIFEST_OR_DEADLINE_MISSING",
                evidence, expected);
        }

        if (expected == 0L) {
            if (policy.noEventsConfirmed()
                    && evidence.deliveryRows() == 0L) {
                return result(
                    Outcome.NOT_APPLICABLE,
                    "CONFIRMED_NO_EVENTS_EXPECTED", evidence, expected);
            }
            if (policy.noEventsConfirmed()
                    && evidence.deliveryRows() > 0L) {
                return result(
                    Outcome.FAIL,
                    "OBSERVED_EVENTS_CONTRADICT_ZERO_MANIFEST",
                    evidence, expected);
            }
            return result(
                Outcome.INSUFFICIENT_DATA,
                "ZERO_EVENT_EXPECTATION_UNCONFIRMED",
                evidence, expected);
        }

        boolean watermarkReady =
            Boolean.TRUE.equals(evidence.referenceReady())
            && evidence.sourceWatermark() != null;
        boolean enoughEventIds =
            evidence.observedDistinctEvents() >= expected;

        if (enoughEventIds
                && evidence.missingEventIdRows() == 0L
                && watermarkReady
                && !evidence.sourceWatermark()
                    .isBefore(policy.expectedThrough())) {
            return result(
                Outcome.PASS,
                "EVENTS_AND_WATERMARK_REACHED_TARGET",
                evidence, expected);
        }

        if (evaluatedAt.isBefore(policy.deadlineAt())) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "WAITING_BEFORE_DEADLINE", evidence, expected);
        }
        if (!enoughEventIds) {
            return result(
                Outcome.FAIL,
                "EXPECTED_EVENT_IDS_MISSING_AFTER_DEADLINE",
                evidence, expected);
        }
        if (watermarkReady
                && evidence.sourceWatermark()
                    .isBefore(policy.expectedThrough())) {
            return result(
                Outcome.FAIL,
                "WATERMARK_BEHIND_AFTER_DEADLINE",
                evidence, expected);
        }
        return result(
            Outcome.INSUFFICIENT_DATA,
            "KEY_OR_REFERENCE_EVIDENCE_UNRESOLVED",
            evidence, expected);
    }

    private static Result result(
        Outcome outcome, String reason,
        Evidence e, Long expected
    ) {
        return new Result(
            outcome, reason, e.observedDistinctEvents(), expected);
    }
}
```

### 11.1. Expectations and Limitations

- `Policy` and `Evidence` must share the exact **dataset, partition, source, group, and evaluation timestamp**. This concise demo omits full keys from `Evidence`; the data-access layer must join and validate keys and uniqueness constraints.
- `expectedDistinctEvents` must come from a **verified independent manifest**. If using estimates, do not automatically mark missing rows as certain `FAIL`.
- `sourceWatermark` is trustworthy only when `referenceReady=true` has evidence and watermark semantics cover **the same group**.
- `observedDistinctEvents >= expected` is a **count** check. If the manifest enumerates specific event IDs, verify key-set membership; matching counts do not prove matching events.
- `missingEventIdRows > 0` should produce **`FAIL` on a separate ID-completeness rule** if event IDs are mandatory. The freshness rule keeps `INSUFFICIENT_DATA` when received rows cannot be fully identified.
- `Result` does not represent technical failures like query timeouts; record those in the run’s `execution_status` rather than marking records `FAIL`.
- Older policies may have changed when source schedules changed; persist `rule_version`, `policy_version`, `manifest_version`, `dataset_version`, and `evaluated_at` for consistent reruns.

### 11.2. Boundary Tests

| Case | Expected Result | Reason |
| --- | --- | --- |
| Expected=120, observed=120, watermark met, ready=true | `PASS` | Meets progress and event count per example. |
| Expected=50, observed=41, past deadline | `FAIL` | Manifest confirms missing events. |
| Expected=50, observed=41, before deadline | `INSUFFICIENT_DATA` | Cannot conclude late yet; still waiting. |
| Expected=60, observed=60, watermark past deadline still behind target | `FAIL` | Progress target not reached. |
| Expected=20, observed=20, watermark missing | `INSUFFICIENT_DATA` | Cannot prove coverage; track telemetry SLA separately. |
| Expected=0, observed=0, `noEventsConfirmed=true` | `NOT_APPLICABLE` | Source confirmed inactivity. |
| Expected=0, observed=5, `noEventsConfirmed=true` | `FAIL` | Observations contradict zero-event manifest. |
| Expected=0 without `noEventsConfirmed` proof | `INSUFFICIENT_DATA` | Do not assume a silent source is normal. |
| Expected unknown or deadline missing | `INSUFFICIENT_DATA` | Missing check specification. |
| Event IDs missing despite many deliveries | Freshness `INSUFFICIENT_DATA`, separate ID rule `FAIL` | Cannot verify uniqueness/coverage. |

## 12. Recognizing Situations Causing False Alerts or Blind Spots

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only table-level `MAX(ingested_at)`. | **Misses** a stale source/partition because another source ingested recently. | Measure by manifest, mandatory partition, and group. |
| Comparing historical partitions to `NOW() - 5 minutes`. | **Falsely alerts** on validly closed partitions. | Define `expected_through` and `deadline_at` per period. |
| Treating `MAX(event_time)` as proof of source completeness. | Misses dropped earlier events or ID gaps. | Use manifests, offsets/sequences, or contracted watermarks. |
| Treating empty groups as `PASS`. | Misses dropped batches or dead source groups. | Compare against expected groups; verify “no events” via heartbeat. |
| Counting deliveries instead of event IDs. | Replays inflate coverage falsely. | `COUNT(DISTINCT event_id)`, check missing keys and event sets. |
| Checking latency only on published rows. | Blind to unarrived/unpublished events. | Add expected IDs and pending/missed statuses. |
| Using fresh backfill ingest timestamps as proof of new events. | Table looks fresh even though events are old. | Retain `event_time`, `ingested_at`, watermark, versions. |
| Mixing timezone clocks or clock skew. | Negative/wrong latencies and false alerts. | Use `timestamptz`, meaningful UTC/offsets, sync clocks. |
| One threshold for all groups. | False alerts on batch sources, misses streaming lags. | Policy by source, segment, business calendar, and severity. |
| Assuming missing watermark always means data is certainly late. | Confuses observability failures with data failures. | `INSUFFICIENT_DATA` for evidence-based rules; separate telemetry rule. |

### 12.1. Anomaly Detection Does Not Equal Confirmed Lateness

If a group’s volume drops 90% compared to last week, that is an **anomaly signal**. It could reflect a holiday, an ended campaign, or real data loss. Before an expected manifest exists for the current period, raise an investigation alert rather than **fabricating missing event counts** from a historical average.

Conversely, when a source manifest confirms 100 expected events and only 70 arrive past deadline, you already have proof of **30 missing events** without waiting for an ML detector.

### 12.2. Freshness Differs from Completeness and Accuracy

- A group receives all **100 event IDs** 2 hours past deadline: completeness may pass, **timeliness FAILS**.
- A group receives on time yet misses **20 event IDs**: both consumer-readiness timeliness and period completeness may fail; keep **two separate rule outcomes**.
- A group’s watermark reaches target yet monetary values are wrong: freshness may `PASS`, **accuracy FAILS** upon reconciliation.
- A group has heavy replays: `MAX(ingested_at)` is recent, yet **delivery uniqueness** differs from event uniqueness and real events may still be missing.
- A group has disallowed status codes: **validity** fails even if events arrive on time.

Never substitute a single freshness percentage for all six quality dimensions.

## 13. Implementing Pipeline Monitoring and Incident Handling

```mermaid
flowchart LR
    A["Source schedule + group/partition manifest"] --> B["Ingest raw with event ID, event_time, ingested_at"]
    B --> C["Profiling + schema/uniqueness checks"]
    C --> D["Read watermark, expected_through, deadline"]
    D --> E["Evaluate freshness per group/partition"]
    E --> F{"PASS / FAIL / U / N/A"}
    F -->|PASS| G["Track publication SLA and other quality dimensions"]
    F -->|FAIL| H["Ticket / quarantine / replay / backfill"]
    F -->|U| I["Supplement evidence / owner / recheck"]
    F -->|N/A| J["Monitor heartbeat/no-events SLA"]
    H --> K["Fix source, verify idempotency, and re-evaluate"]
    I --> K
    K --> E
    G --> L["Dashboard + trends + per-group alerts"]
    J --> L
```

### 13.1. Storing Evidence per Result

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.order_events"
dataset_version: "snapshot-20261210-0958"
partition_day: "2026-12-10"
source_system: "WEB_A"
customer_segment: "BUSINESS"
rule_id: "GROUP_FRESHNESS"
rule_version: "1.0"
policy_version: "hourly-202612"
manifest_version: "source-web-a-20261210-0950"
expected_distinct_events: 50
observed_distinct_events: 41
expected_through: "2026-12-10T09:50:00+07:00"
deadline_at: "2026-12-10T09:55:00+07:00"
source_watermark: "2026-12-10T09:47:00+07:00"
evaluated_at: "2026-12-10T10:00:00+07:00"
outcome: "FAIL"
reason_code: "EXPECTED_EVENTS_MISSING_AFTER_DEADLINE"
execution_status: "SUCCEEDED"
owner: "web-a-order-ingestion"
recheck_at: "2026-12-10T10:10:00+07:00"
```

This is an **illustrative format**, not a mandatory schema. It preserves lineage explaining why a group was marked late, preventing results from shifting merely because the wall clock advances. Source evidence must be re-verifiable, versioned, and appropriately access-controlled.

### 13.2. Actions by Severity

| Situation | Recommended Response | Responsibility |
| --- | --- | --- |
| Critical streaming source lags beyond SLA | Alert immediately per threshold; inspect connector and source offsets. | Data platform + source owner. |
| Financial partition incomplete before report cutoff | **Block publish** or label preliminary per policy. | Report owner + data team. |
| Low-activity group with zero events | Verify heartbeat/manifest; do not auto-fail solely on stale `MAX(event_time)`. | Source owner + monitoring. |
| Source watermark current, downstream unpublished | Inspect publication job, target table, `published_at`, and read permissions. | Data pipeline/serving. |
| Late arrivals / backfills | Idempotent replay; update proper partitions, refresh aggregates, preserve measurement history. | Pipeline + downstream consumers. |
| Missing manifest or lost telemetry | Mark `INSUFFICIENT_DATA`, raise governance alert, verify with source team. | Source/observability owner. |

**Never overwrite timestamps** with the current time to “pass freshness”; doing so destroys occurrence truth and hides delays. When backfilling, preserve original event times and record new ingest/publish timestamps along with the reason.

### 13.3. What Should Dashboards Show?

- Counts of **expected, observed, and unverified datasets/partitions/groups**.
- Counts of `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` groups; display **numerators/denominators** and rollup policy.
- `watermark_gap` and deadline delays broken down by **source + partition + segment**, not just table-wide averages.
- On-time arrival/publication rates, count of **unarrived events** per manifest, and received-but-unpublished counts.
- Rates of negative/future timestamps, missing event IDs, replays, and duplicate keys.
- P50/P95/P99 latencies across sufficiently sampled groups, affected record counts, and time to recovery.
- Per-group trends across pipeline/schema changes, batch schedules, holidays, or campaigns.

Dashboards should allow drill-down: **Table → partition → group → event ID/run ID**. Retain policy versions and source watermarks per run so historical comparisons remain fair.

## 14. Practice Exercises

### Exercise 1 — Detecting Faulty Table-Level Measurement

Table `sales.orders` has `MAX(ingested_at) = 09:59` at 10:00, yet all rows from the past 10 minutes belong to WEB_A. POS_B’s manifest requires transactions through 09:50 before 09:55, and POS_B’s watermark is still 09:30.

**Question:** Can the table be reported “globally fresh”? What is the conclusion for POS_B past deadline?

**Answer:** No. Table-wide `MAX(ingested_at)` proves only that at least one ingestion happened recently. Assuming POS_B’s watermark is trusted and the contract requires coverage through 09:50 before 09:55, POS_B **FAILs** freshness past deadline. Report per-source status independently, then roll up the table under the approved policy.

### Exercise 2 — Distinguishing Event Time, Ingest Time, and Publish Time

An event has:

```text
event_time     = 2026-12-10 09:00:00 +07:00
ingested_at    = 2026-12-10 09:07:00 +07:00
published_at   = 2026-12-10 09:12:00 +07:00
evaluated_at   = 2026-12-10 09:15:00 +07:00
```

Compute `event_to_ingest`, `ingest_to_publish`, `end_to_end`, and age from `event_time` to `evaluated_at`.

**Answer:** `7 minutes`, `5 minutes`, `12 minutes`, `15 minutes`. With a 10-minute end-to-end SLA under the same contract, the event **published 2 minutes late** even though the table received rows at 09:12.

### Exercise 3 — Historical Partitions

Partition `2026-11-01` closed on time, all period event IDs were confirmed by the manifest, and no new backfill was requested. On 10/12, its `MAX(event_time)` is over a month old.

**Question:** Should it `FAIL` because `age_of_newest_event > 15 minutes`?

**Answer:** No. A “new event within 15 minutes” rule does not apply to closed historical partitions. Check period close, publish deadline, and backfill status per dedicated policy; never measure historical event age against the current wall clock.

### Exercise 4 — Computing Group Coverage and Denominators

An evaluation run covers 12 groups: `PASS = 7`, `FAIL = 2`, `INSUFFICIENT_DATA = 2`, `NOT_APPLICABLE = 1`.

**Task:** Compute `required_candidates`, `decision_coverage`, `pass_share_on_decided`, and lower/upper bounds on the candidate failure share.

**Answer:**

```text
N = P + F + U = 7 + 2 + 2 = 11
D = P + F     = 7 + 2 = 9
decision_coverage = 9 / 11 ≈ 81.82%
pass_share_on_decided = 7 / 9 ≈ 77.78%
lower_confirmed_failure_share = 2 / 11 ≈ 18.18%
upper_possible_failure_share = (2 + 2) / 11 ≈ 36.36%
```

Under a **zero-tolerance** policy, the overall run outcome is `FAIL` because two groups have confirmed breaches. The two insufficient-data groups must continue being tracked and must never be counted as `PASS`.

### Exercise 5 — Are Zero Events Normal or an Error?

Three groups all have 0 received events:

1. Source sends a manifest with **0 expected events**, verified inactive.
2. Manifest specifies **100 expected events**, currently before deadline.
3. Manifest specifies **100 expected events**, deadline has passed, 0 events arrived.

**Answer:** (1) `NOT_APPLICABLE` for **event-level** freshness, with separate heartbeat monitoring; (2) `INSUFFICIENT_DATA`/awaiting deadline; (3) `FAIL` when the manifest is trusted. Never give all three `PASS` merely because zero rows were seen.

### Exercise 6 — SQL/Java Practice

1. Write a query finding groups **present in the manifest yet completely absent** from the event table, marking `FAIL` only past deadline.
2. Add `tenant_id` to the group key; enforce via constraint that manifest metadata has no **duplicate keys within a run**.
3. Simulate a source missing `reference_ready` despite having enough events; verify SQL and Java both return `INSUFFICIENT_DATA` for freshness while a separate telemetry SLA rule flags overdue.
4. Simulate 100 deliveries containing 80 event IDs due to 20 replays; demonstrate why `COUNT(*)` inflates expected coverage falsely.
5. Write a publication SLA rule from `dq_expected_events` to `dq_canonical_publications`, distinguishing pre- and post-deadline, and checking missing target rows.
6. Simulate backfilling an old partition at 10:00 today; verify `latest_ingest_at` changes without falsely claiming `event_time` became fresh.
7. Add tests for negative timestamp differences and timezones; emit a `reason_code` instead of clamping negative latency to 0.

### Exercise 7 — Evaluating Statements

| Statement | True/False | Explanation |
| --- | --- | --- |
| “A recent `MAX(ingested_at)` means every group is up to date.” | **False** | It reflects at least one recent row, which could even be a replay. |
| “Last month’s partition having no events in 5 minutes is an error.” | **False** | Closed historical partitions have different expectations than open ones. |
| “Source watermark and publication timestamp mean the same thing.” | **False** | One is source coverage progress; the other is target data availability. |
| “No new rows is always `NOT_APPLICABLE`.” | **False** | Must verify an inactive period and source liveness. |
| “If a manifest expects 50 IDs and only 40 exist past deadline, missing data is proven.” | **True**, when manifest is verified | Independent expected sources detect missing events. |
| “P95 latency of published rows proves every event arrived on time.” | **False** | Unarrived/unpublished events are absent from that sample. |
| “Repeated replays can make delivery count exceed event count.” | **True** | Event keys/idempotency are required, not just row counts. |
| “A table can look fresh overall while being stale in a critical group.” | **True** | Must measure by group/partition and aggregate per policy. |
| “A lost watermark may be an observability issue, not necessarily late source data.” | **True** | Separate telemetry rules from evidence-backed freshness rules. |

## 15. Takeaways

- **Freshness requires an explicit target object and expected time:** table, partition, group, event type; `event_time`, `ingested_at`, `published_at`, and `source_watermark` are not interchangeable.
- **A table with new rows does not prove every partition/segment is fresh.** Measure from expected-group manifests against deadlines, watermarks, and event IDs rather than just `MAX(timestamp)` of received data.
- **Open partitions and closed historical partitions** follow different policies. Inactive groups may be valid, provided `NO_EVENTS_CONFIRMED` or heartbeat proof exists per contract.
- Keep `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, **execution status**, unassessed group counts, source coverage, and publication SLAs separate. Never force unproven cases into passes or confirmed failures.
- Combine **data profiling, PostgreSQL/Java rules and metrics, clock-skew checks, retry/backfill handling, watermark and pipeline monitoring**; continue checking completeness, validity, accuracy, consistency, and uniqueness on the same dataset.
