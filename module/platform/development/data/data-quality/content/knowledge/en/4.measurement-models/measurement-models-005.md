# Measuring by Snapshot, Partition, and Time Window

## Learning Objectives

After this lesson, you will be able to:

1. Explain and choose among three data quality measurement models: **snapshot**, **partition**, and **time window**.
2. Clearly specify the **counting unit, denominator, observation timestamp, grain, and data version** before publishing any metric.
3. Distinguish **event time**, **ingest time**, **processing time**, **publication time**, watermarks, and late-arrival grace periods.
4. Measure **completeness, validity, accuracy, consistency, uniqueness, and timeliness** in SQL within the proper time scope.
5. Design rules for handling **late-arriving data, replays, corrections, and duplicate events**, and explain when historical metrics must be recomputed.
6. Implement window assignment and event latency checks in **Java 17**, combined with pipeline monitoring and quality alerts.

## 1. Why Can the Same Dataset Yield Different Quality Results?

In the **DATA_QUALITY** module, data evaluation must go beyond format checks to verify whether data is **complete, valid, accurate, consistent, unique, and timely** for business needs. With continuously changing data, **how you choose the measurement scope and timing** determines the meaning of the numbers.

Consider a payment recording system:

- An event occurs at **23:58** on Dec 09 in Vietnam time.
- The service ingests the event at **00:22** on Dec 10.
- The Dec 09 reporting table is measured at **00:15**, and then measured again at **00:30**.
- Events may be **replayed** or have their **statuses updated** when reconciliation completes.

If grouped by **ingestion time**, the event belongs to Dec 10. If grouped by **event time**, it belongs to Dec 09. In the 00:15 snapshot, the event has not appeared yet; in the 00:30 snapshot, it is present. None of these conclusions is automatically wrong; errors arise when **numbers are compared or published without stating the measurement definition**.

Three questions must be kept distinct:

- **At point in time T, what is the current quality of the data?** → measure by **snapshot**.
- **What is the quality of a business period or partition P?** → measure by **partition**.
- **In each time interval W, how do quality and latency change?** → measure by **time window**.

These three models **can be combined**: a metric can measure *the Dec 09 partition, by event time, observed at the 00:30 snapshot, broken into 15-minute windows*.

## 2. Conceptual Framework: Snapshot, Partition, and Window

| Model | Primary Grouping Axis | Typical Question | Strengths | Interpretation Risks |
|---|---|---|---|---|
| **Snapshot** | Data version/state at **one observation time** | "How many duplicate keys exist in the current-state table at 01:30?" | Same version can be re-audited; fits state reporting | A late snapshot can mask errors that occurred earlier |
| **Partition** | Business date, source, region, channel, or defined partition key | "Has the Dec 09 partition received all expected events?" | Scopes fixes/replays, reconciliation, and per-batch controls | Physical partitions do not necessarily match business periods |
| **Time window** | Interval **[start, end)** of event/ingest/processing time | "In each 15 minutes, how many events missed the latency SLA?" | Detects rapid shifts, spikes, pipeline outages | Late-arriving data alters results of previously viewed windows |

**Key insight:** *snapshot* answers "when was it observed," *partition* answers "which data group/period it belongs to," and *window* answers "which time interval it belongs to." These are three viewpoints—not three quality levels or interchangeable calculation methods.

### 2.1. Distinguishing Timestamps

| Timestamp | Definition | Example |
|---|---|---|
| **event_at** | When the event actually occurred according to the source | Dec 09, 23:58 |
| **ingested_at** | When the target ingested the event | Dec 10, 00:22 |
| **processed_at** | When processing/transformation completed | Dec 10, 00:24 |
| **published_at** | When metrics/data became ready for consumers | Dec 10, 00:28 |
| **observed_at / as_of** | When data state was fixed for measurement | Dec 10, 00:30 |
| **business_date** | Business date per convention (e.g., Asia/Ho_Chi_Minh) | Dec 09 |

Corresponding measurements:

- **Ingest latency** = `ingested_at - event_at`.
- **Processing latency** = `processed_at - ingested_at`.
- **End-to-end publication latency** = `published_at - event_at` if both timestamps share meaning and reference frame.
- **Freshness** at observation time = distance to watermark/ready data version, per source-specific definition.

When comparing timestamps, establish conventions for **timezone, clock skew, resolution, and business effective time**. The SQL examples below use PostgreSQL `timestamptz`, and `business_date` is defined in **Asia/Ho_Chi_Minh**. Never infer business dates simply by casting a timestamp to `date` using the session's default timezone.

## 3. Choose the Measurement Unit Before Choosing the Grouping

A payment system may have:

- `order_id`: an order, which may have multiple payment attempts.
- `payment_id`: a logical payment transaction.
- `event_id`: a message/event sent through the pipeline.
- **Data row**: a row in a table; may hold multiple versions of the same `event_id` or `payment_id`.
- **Batch or partition**: a group of data ingested in the same run/period.

When measuring **uniqueness**, state whether "each `payment_id` in the current table appears once" or "each `event_id` in the raw log appears once." When measuring **completeness**, know whether the expected unit from the source is **transactions** or **events**. A valid order with two transactions must not be flagged as duplicate merely because two rows share `order_id`.

A **measurement specification** should include:

~~~text
metric_id: DQ-EVENT-COVERAGE-01
dimension: COMPLETENESS
dataset: order_events_raw
grain: event_id
population: source events with business_date = 2026-12-09 (Asia/Ho_Chi_Minh)
frame: trusted source manifest for the same date
grouping: business_date
observation_cutoff: 2026-12-10T00:30:00+07:00
numerator: distinct expected event_id present in target by cutoff
denominator: distinct expected event_id from finalized source manifest
late_arrival_policy: recompute until partition is marked final
owner: Data Platform Owner
~~~

Without recording **denominator, observation time, expected baseline, and finalization state**, the same 99.5% rate can be misread as missing data, data validity, or SLA compliance—even though those are completely different metrics.

## 4. Measuring by Snapshot

### 4.1. A Snapshot Must Represent a Consistent State

A snapshot is an **identifiable data version** at an observation point. Examples:

- Table `orders_state_snapshot` stores rows tagged with `snapshot_id = 'snap-20261210-0130'`.
- The system emits a manifest recording versions of related tables used for reconciliation.
- An MVCC-consistent read transaction allows checking during the read; to **reproduce later**, you still need stored snapshots/historical versions or corresponding time-travel mechanisms.

**Simply adding `ingested_at <= T` to a current-state table does not automatically reconstruct the snapshot at T.** If rows were `UPDATE`d or `DELETE`d, historical values may be gone. On an append-only table, filtering by ingest timestamp reconstructs **arrivals** up to T, but duplicates, updates/deletes, and event versions must still be handled per policy.

Per-table snapshots must align on the same **consistent data boundary** for cross-table reconciliation; snapshotting table A at 10:00 and table B at 10:05 can create false temporary discrepancies.

### 4.2. SQL Example: Measuring Quality of a Snapshot

Suppose `orders_state_snapshot` contains:

~~~text
snapshot_id, captured_at, order_id, customer_id,
amount_vnd, status, paid_at
~~~

This table is specified to contain **one current-state row per `order_id`** in each snapshot. PostgreSQL:

~~~sql
WITH scoped AS (
    SELECT *
    FROM orders_state_snapshot
    WHERE snapshot_id = 'snap-20261210-0130'
),
metrics AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(*) FILTER (
            WHERE order_id IS NULL OR BTRIM(order_id) = ''
        ) AS missing_order_id,
        COUNT(DISTINCT NULLIF(BTRIM(order_id), '')) AS distinct_order_ids,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_id,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL OR amount_vnd < 0
        ) AS invalid_or_missing_amount,
        COUNT(*) FILTER (
            WHERE status IS NULL
               OR status NOT IN ('PENDING','PAID','CANCELLED')
        ) AS invalid_status,
        COUNT(*) FILTER (
            WHERE status = 'PAID' AND paid_at IS NULL
        ) AS inconsistent_paid_at
    FROM scoped
)
SELECT
    rows_total,
    missing_order_id,
    missing_customer_id,
    invalid_or_missing_amount,
    invalid_status,
    inconsistent_paid_at,
    (rows_total - missing_order_id - distinct_order_ids)
        AS extra_rows_from_duplicate_order_ids,
    ROUND(
        100.0 * (rows_total - missing_customer_id)
        / NULLIF(rows_total, 0), 2
    ) AS customer_id_complete_pct
FROM metrics;
~~~

**Interpretation:**

- `extra_rows_from_duplicate_order_ids` counts **excess rows** over non-NULL, non-blank `order_id` keys; each `order_id` is allowed one row in **this snapshot**.
- `amount_vnd IS NULL` is a **completeness** issue; `amount_vnd < 0` is a **validity** issue under the table's assumptions. The query groups both in one column to tally non-compliant records, but in operations you should **split them into two metrics** by dimension.
- `status = 'PAID' AND paid_at IS NULL` is a **consistency** check assuming payment timestamp must be ready once an order is PAID; if the source allows a convergence window, wait past the deadline before logging a true failure.
- If `rows_total = 0`, `customer_id_complete_pct` is NULL (**no observations**) rather than 100%.
- **Accuracy** of the amount requires an independent authoritative source, not just checking numeric types inside the snapshot.

For versioned history tables, having the same `order_id` appear multiple times may be **valid**. In that case, identify the **version key** or filter to one effective version before measuring uniqueness.

### 4.3. Comparing Two Snapshots

Suppose at 00:30 there are 995 distinct `event_id`s, and by 01:30 there are 1,000. You can conclude **observed events increased by 5** if both snapshots share the same grain, source, business period, and definition. However, **better quality** cannot be concluded from count alone: the five new events might have arrived very late, with wrong statuses or wrong amounts.

A meaningful comparison requires:

1. Fixing the **same expected source and metric definition**.
2. Stating the **as_of** timestamp of each snapshot.
3. Separating **new events**, **updated records**, **deleted records**, and **duplicates/deduplication**.
4. Recording **rule and baseline versions** if rules or reference sources changed.
5. Never summing two snapshot results, since the same entity may exist in both.

## 5. Measuring by Partition

### 5.1. Physical Partitions Differ from Business Partitions

In a data warehouse, tables are often partitioned by `ingested_date` for convenient writes and retention cleanup. Yet reports may need measurements by `business_date`, determined from **event time**.

An event at 23:58 on Dec 09, ingested at 00:22 on Dec 10, will have:

- `business_date = '2026-12-09'` in Vietnam time.
- `ingested_date = '2026-12-10'`.
- Physical **storage location** may fall in the Dec 10 partition, while the **business period** requiring reconciliation is Dec 09.

If you query only the Dec 09 physical partition to measure completeness for Dec 09 events, late arrivals will **be missed**. Read data by business key/period or use a partition mapping that accounts for late arrivals.

### 5.2. Partition States and Period-Closing Contracts

A partition may have these states:

| State | What May Be Published | Action |
|---|---|---|
| **OPEN** | Provisional observed figures, no guarantee of full events yet | Monitor source, volume, watermark |
| **READY_FOR_RECONCILIATION** | Past normal arrival window, ready for ID/value reconciliation | Run source–target, uniqueness, consistency checks |
| **FINAL** | Meets closing criteria per contract: timestamps, manifest, mandatory checks | Persist metric version and evidence |
| **REOPENED / CORRECTED** | Post-deadline late arrivals, data fixes, or backfills occurred | Recompute affected metrics; record new version |

State names are design examples. Not every system uses these exact four names, but **closing rules must be explicit**. A watermark indicates event-time progress under a given mechanism; it **does not itself prove** the dataset has every event ID. Reconciling against a manifest or trusted source count provides evidence of completeness.

### 5.3. SQL Example: Daily Source–Target Completeness Check

Suppose there are two append-only tables:

- `source_event_manifest(event_id, business_date)`: confirmed list of expected source event IDs for the period.
- `order_events_raw(event_id, order_id, business_date, event_at, ingested_at, status, customer_id, amount_vnd, channel)`: target events actually received, possibly containing duplicates.

Measured at **00:30 on 2026-12-10** Vietnam time; all timestamps use `timestamptz`.

~~~sql
WITH expected AS (
    SELECT DISTINCT event_id, business_date
    FROM source_event_manifest
    WHERE business_date = DATE '2026-12-09'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
),
arrived AS (
    SELECT DISTINCT event_id, business_date
    FROM order_events_raw
    WHERE business_date = DATE '2026-12-09'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 00:30:00+07'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
),
coverage AS (
    SELECT
        e.business_date,
        e.event_id,
        (a.event_id IS NOT NULL) AS found_in_target
    FROM expected AS e
    LEFT JOIN arrived AS a
        ON a.event_id = e.event_id
       AND a.business_date = e.business_date
)
SELECT
    business_date,
    COUNT(*) AS expected_event_ids,
    COUNT(*) FILTER (WHERE found_in_target) AS arrived_event_ids,
    COUNT(*) FILTER (WHERE NOT found_in_target) AS missing_event_ids,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE found_in_target)
        / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM coverage
GROUP BY business_date;
~~~

**Why not use `COUNT(*)` on the target table as the denominator?** Because an `event_id` delivered twice inflates row count without increasing distinct logical events received. The query uses **distinct expected IDs** from the manifest as the denominator and checks existence in the target.

Limitations that must also be disclosed:

- If the manifest is **incomplete or wrong**, the result cannot be treated as true completeness.
- Querying an append-only table assumes `ingested_at` records the **first arrival or a separate row per arrival** without retroactive history overwrites.
- To detect duplicates, run a **separate** check on the target table (duplicates can coexist with 100% coverage).
- Events whose `business_date` was miscomputed at the source will land in another partition; add a cross-check verifying **event time ↔ business_date**.
- Before the allowed late-arrival window expires, `missing_event_ids` represents **not arrived by cutoff**, not confirmed permanent loss.

### 5.4. SQL Example: Measuring Uniqueness and Validity by Partition

~~~sql
WITH scoped AS (
    SELECT
        business_date,
        event_id,
        status,
        customer_id,
        amount_vnd
    FROM order_events_raw
    WHERE business_date = DATE '2026-12-09'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 00:30:00+07'
),
per_partition AS (
    SELECT
        business_date,
        COUNT(*) AS raw_rows,
        COUNT(*) FILTER (
            WHERE event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_id,
        COUNT(DISTINCT NULLIF(BTRIM(event_id), '')) AS distinct_event_ids,
        COUNT(*) FILTER (
            WHERE status IS NULL
               OR status NOT IN ('CREATED','PAID','CANCELLED')
        ) AS invalid_status_rows,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_rows
    FROM scoped
    GROUP BY business_date
)
SELECT *,
       (raw_rows - missing_event_id - distinct_event_ids)
           AS duplicate_extra_rows
FROM per_partition;
~~~

The query measures by **event row** within the business partition. If `status` contracts vary by event type, enforce validity rules per `event_type`. Counting NULLs in `customer_id` must also match the conditions where it is actually mandatory.

### 5.5. Completeness and Timeliness Are Two Different Things

A partition can reach **100% expected IDs** by 01:30 and still violate the SLA "every event present within 15 minutes of occurrence." Evaluating completeness at **final cutoff** and timeliness by **per-event latency** are two different measurements. Never infer per-transaction latency from partition completion.

## 6. Measuring by Time Window

### 6.1. Common Window Types

| Type | Definition | Example | Notes |
|---|---|---|---|
| **Tumbling window** | Non-overlapping, contiguous windows | 10:00–10:15, 10:15–10:30 | Each event falls in exactly one window on the same time axis |
| **Sliding / hopping window** | Window length larger than slide step, overlapping | 15 minutes long, sliding every 5 minutes | One event can appear in **multiple windows**; never sum counts across windows |
| **Session window** | Groups events by activity periods, closing after inactivity | Customer session closes after 30 minutes of idle time | Depends on key and behavior; may merge when late events arrive |

With half-open windows `[10:00, 10:15)`, an event at exactly **10:15:00** belongs to **[10:15, 10:30)**. Consistent boundary rules are required to avoid double-counting or dropping events.

### 6.2. Event-Time Windows Differ from Ingest-Time Windows

For example, event `E-002` has:

~~~text
event_at    = 2026-12-09 23:58:00+07
ingested_at = 2026-12-10 00:22:00+07
ingest_delay = 24 minutes
~~~

In 15-minute tumbling windows:

- By **event time**, it belongs to **Dec 09 23:45–Dec 10 00:00**.
- By **ingest time**, it belongs to **Dec 10 00:15–00:30**.
- If measuring Dec 09 event windows at 00:15, it **is not present yet**; at 00:30, it appears and changes the count of a past window.

Using ingest-time windows to monitor pipeline processing load can be appropriate. To measure transactions **actually occurring in 15 minutes**, event-time windows align much better with the goal. Mixing both time axes in one metric without annotation yields confusing charts.

### 6.3. Watermarks, Latency, and Closed Windows

A **watermark** is typically a signal of event-time progress: under system policy, events earlier than the watermark **are no longer expected to arrive under normal operation**. Never infer a watermark solely from `MAX(event_at)` in the target and conclude no older events remain.

Example window `[10:00, 10:15)`:

1. At 10:16 processing wall clock, the window has ended in **wall time**, yet the source may still have delayed events.
2. When the **source watermark** reaches or passes 10:15, the system can emit results per window-closing policy.
3. If the contract allows **post-watermark updates** for another 20 minutes, results may still be revised per configuration; distinguish **preliminary** from **final** status.
4. If an event arrives after the final deadline, policy may **quarantine, route to a late-data stream, recompute history, or record as missed**; never silently drop events by default.

Watermarks mean different things across frameworks and sources. They do not replace **expected ID, source count, and batch completeness** checks when set-level evidence is required.

~~~mermaid
flowchart LR
    A["Source event"] --> B["Ingest / raw log"]
    B --> C["Assign business_date"]
    B --> D["Assign event-time window"]
    C --> E["Partition reconciliation"]
    D --> F["Provisional window metrics"]
    G["Source watermark / manifest"] --> E
    G --> H["Window closing decision"]
    F --> H
    H --> I["Final / revised metrics"]
    E --> I
    I --> J["Dashboard / alerts / audit"]
~~~

### 6.4. SQL: Grouping Events into 15-Minute Windows

PostgreSQL 14+ provides `date_bin`. Assume `order_events_raw` is append-only, measured at cutoff **00:30 on Dec 10**. The metric below counts **distinct events** using the first arrival of each `event_id`.

~~~sql
WITH arrivals AS (
    SELECT
        event_id,
        event_at,
        ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY ingested_at
        ) AS arrival_rank
    FROM order_events_raw
    WHERE event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 00:30:00+07'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
      AND event_at IS NOT NULL
      AND ingested_at IS NOT NULL
),
first_arrivals AS (
    SELECT event_id, event_at, ingested_at
    FROM arrivals
    WHERE arrival_rank = 1
),
by_window AS (
    SELECT
        date_bin(
            INTERVAL '15 minutes',
            event_at,
            TIMESTAMPTZ '2000-01-01 00:00:00+00'
        ) AS window_start,
        event_id,
        event_at,
        ingested_at
    FROM first_arrivals
)
SELECT
    window_start,
    window_start + INTERVAL '15 minutes' AS window_end,
    COUNT(*) AS arrived_unique_events,
    COUNT(*) FILTER (
        WHERE ingested_at >= event_at
          AND ingested_at <= event_at + INTERVAL '15 minutes'
    ) AS arrived_on_time,
    COUNT(*) FILTER (
        WHERE ingested_at < event_at
           OR ingested_at > event_at + INTERVAL '15 minutes'
    ) AS arrived_outside_ingest_sla,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ingested_at >= event_at
              AND ingested_at <= event_at + INTERVAL '15 minutes'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_pct_among_arrived
FROM by_window
GROUP BY window_start
ORDER BY window_start;
~~~

**Limitations that must be stated when using this query:**

- `on_time_pct_among_arrived` uses **events arrived by cutoff** as its denominator. Events that **have not arrived** cannot be latency-evaluated by this query, so this metric is **not** the SLA rate across all expected events.
- `ROW_NUMBER` picks the **earliest arrival** per ID within the filtered scope. This is accurate when all duplicates of the same ID share **the same event time and meaning**. If duplicates conflict, log a separate **consistency/accuracy** error before selecting a valid version.
- Filtering on `event_at` skips rows missing an occurrence timestamp. Measure **event_at completeness** on a **broader frame** and never let NULL rows vanish from error reports.
- Negative latency (`ingested_at < event_at`) may indicate clock skew; it is flagged outside SLA for investigation.
- A window appears only when rows have arrived; to alert on windows **with zero events when the source expected activity**, generate a window spine or reconcile against the source manifest.
- If data arrives late after 00:30, rerunning can change results. For reproducibility, persist the table **snapshot/cutoff**, version selection rules, and measurement outputs.

### 6.5. Sliding Windows and Cross-Window Double Counting

If a window is 15 minutes long and slides every 5 minutes, an event at 10:12 contributes to `[10:00,10:15)`, `[10:05,10:20)`, and `[10:10,10:25)`. Those three numbers are **three overlapping observations**; summing their `COUNT(*)` values **counts that event three times**. To get total daily events, count distinct event IDs for the day or use **non-overlapping** windows.

### 6.6. Latency Percentiles and Alerting

Average latency can mask severely delayed events. Monitor:

- **p50 / p95 / p99** of `ingested_at - event_at`.
- Count and rate of SLA breaches per window.
- Watermark lag and count of unfinalized batches/partitions.
- **Late-arrival correction rate**: how many events updated previously emitted windows.
- **Publication latency** to dashboards or consumers, kept separate from ingest latency.

PostgreSQL example, in minutes:

~~~sql
SELECT
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS ingest_delay_p50_min,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS ingest_delay_p95_min,
    percentile_cont(0.99) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
    ) AS ingest_delay_p99_min
FROM order_events_raw
WHERE business_date = DATE '2026-12-09'
  AND event_at IS NOT NULL
  AND ingested_at IS NOT NULL
  AND ingested_at >= event_at;
~~~

This query illustrates **percentiles over qualifying rows**; if duplicate copies of the same event exist, they are counted multiple times and can skew percentiles. To measure percentiles per **logical event**, deduplicate by `event_id` first as in the window query above. Negative latencies are excluded from percentile calculations but must be **counted and alerted** separately. To freeze figures "as of cutoff," add the cutoff filter and ensure history is not overwritten.

## 7. Hand Calculation Example: Changes by Observation Time

Suppose the source manifest confirms **1,000 distinct event IDs** emitted for business date Dec 09. The target is append-only; **one event was re-sent once**, so raw rows exceed distinct IDs by one.

| Observation Time (VN Time) | Distinct IDs Received | Raw Rows | Source–Target Coverage | Excess Rows from Duplicate IDs |
|---|---:|---:|---:|---:|
| Dec 10, 00:30 | 995 | 996 | 995/1,000 = **99.5%** | 1 |
| Dec 10, 01:30 | 1,000 | 1,001 | 1,000/1,000 = **100%** | 1 |

At 00:30:

- **Denominator 1,000** comes from the source, not raw target row count.
- **5 IDs have not arrived at cutoff**; do not conclude permanent loss while the late-arrival window remains open.
- Uniqueness if measured by **valid keys in target** is 995 IDs / 996 rows ≈ **99.90%**; note the single duplicate row.
- If 25 of the 995 distinct events arrived **more than 15 minutes late**, the on-time rate **among arrived events** is `(995 - 25) / 995 ≈ 97.49%`. This is **not yet** the SLA rate over all 1,000 source events.

At 01:30, if all 5 newly arrived events breached the SLA, there are **30/1,000** late events, making the full-period on-time rate once complete **970/1,000 = 97%**. Thus **coverage rose** from 99.5% to 100%, yet **timeliness did not become 100%**.

If 10 events have out-of-domain statuses and 6 events lack `customer_id`, those errors may **overlap**. Never add 10 + 6 and claim 16 distinct faulty events. Report **status validity** and **customer_id completeness** against their respective denominators.

### Differences Across the Three Models in the Same Example

| Question | Valid Model and Scope |
|---|---|
| "How many IDs are in the target at 00:30?" | Snapshot/as-of 00:30, counting distinct `event_id`s |
| "Is Dec 09 complete compared to source?" | Partition `business_date = Dec 09`, manifest reconciliation, stating cutoff |
| "Which 15 minutes of the day had rising ingest latency?" | 15-minute event-time tumbling windows, explicitly stating received vs. expected denominator |
| "Are amounts in the 01:30 report accurate?" | Snapshot at 01:30 **combined with authoritative source reconciliation**; a snapshot alone does not prove accuracy |

## 8. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Right Approach |
|---|---|---|
| Measuring business dates using the `ingested_date` partition | Late-day events arriving after midnight shift to the next day | Derive `business_date` from source per timezone/business contract; reconcile late events |
| Comparing snapshots with different rule versions or sources | Reports "quality rose/fell" when only definitions changed | Store `metric_version`, source, denominator, and snapshot |
| Treating `COUNT(*)` as unique events | Replays inflate counts and can mask missing events | Define grain; count `DISTINCT event_id` and measure duplicates separately |
| Closing windows as soon as wall clock passes window_end | Late arrivals cause data loss or silent revisions | Publish preliminary status, watermark, grace period, and correction policy |
| Measuring only on arrived rows | Fails to detect completely lost events | Reconcile source manifest, heartbeat, and expected counts |
| Treating every **empty** window as "pipeline failure" | False alarms during periods when source emits nothing | Check heartbeat and source emission schedule; compare against per-window baseline |
| Summing sliding windows for a daily total | Double-counts single events across multiple windows | Use distinct event IDs or non-overlapping windows |
| Calling domain checks "accuracy" | Misses valid-format values that differ from reality | Reconcile against a trusted authoritative source with aligned semantics |
| Modifying FINAL period data without versioning | Prior reports cannot be reproduced, missing audit trail | Version results, log backfill reason, keep before/after snapshots |

### Mind Operational Cost

Scanning everything too often can be expensive. You can combine:

- **Profiling samples** to discover new distributions and set rules.
- **Per-partition checks** to control per-period ingestion.
- **Incremental per-window checks** for fast incident detection.
- **Full reconciliation on CDEs** (critical data elements) before publishing financial results or executing critical actions.
- **Targeted recomputation** of partitions/windows impacted by backfills, based on lineage and effective dates.

Clearly distinguish metrics that are **sample estimates** from **full measurements**. Good numbers on a small sample do not prove a partition is fully complete or globally unique.

## 9. Java Practice: Window Assignment and Latency Classification

Java can assist with windowing in pipelines or event-validation services. The example below uses **Java 17** and `Instant`, making window assignment consistent on the UTC axis.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.Objects;

public final class EventQualityWindow {
    private static final long WINDOW_SECONDS = 15 * 60L;
    private static final Duration SLA = Duration.ofMinutes(15);
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    public record Event(
            String eventId,
            Instant eventAt,
            Instant ingestedAt
    ) {
        public Event {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }
            Objects.requireNonNull(eventAt, "eventAt");
            Objects.requireNonNull(ingestedAt, "ingestedAt");
        }
    }

    public record Result(
            String eventId,
            Instant windowStart,
            Instant windowEnd,
            String businessDate,
            Duration ingestDelay,
            boolean meetsIngestSla,
            boolean olderThanWatermark
    ) {}

    public static Result classify(Event event, Instant watermark) {
        Objects.requireNonNull(watermark, "watermark");

        long epochSeconds = event.eventAt().getEpochSecond();
        long start = Math.floorDiv(epochSeconds, WINDOW_SECONDS)
                * WINDOW_SECONDS;
        Instant windowStart = Instant.ofEpochSecond(start);
        Instant windowEnd = windowStart.plusSeconds(WINDOW_SECONDS);

        Duration delay =
                Duration.between(event.eventAt(), event.ingestedAt());
        boolean meetsSla =
                !delay.isNegative() && delay.compareTo(SLA) <= 0;

        ZonedDateTime local =
                event.eventAt().atZone(BUSINESS_ZONE);
        return new Result(
                event.eventId(),
                windowStart,
                windowEnd,
                local.toLocalDate().toString(),
                delay,
                meetsSla,
                event.eventAt().isBefore(watermark)
        );
    }

    public static void main(String[] args) {
        Event event = new Event(
                "E-002",
                Instant.parse("2026-12-09T16:58:00Z"),
                Instant.parse("2026-12-09T17:22:00Z")
        );
        Result result = classify(
                event, Instant.parse("2026-12-09T17:00:00Z"));
        System.out.println(result);
    }
}
~~~

Result for `E-002`:

- **businessDate:** `2026-12-09` in Asia/Ho_Chi_Minh.
- **windowStart:** `2026-12-09T16:45:00Z`, which is 23:45 Vietnam time.
- **windowEnd:** `2026-12-09T17:00:00Z`, which is 00:00 Vietnam time the next day.
- **ingestDelay:** 24 minutes; **meetsIngestSla = false**.
- **olderThanWatermark = true** when the source watermark is 00:00 Vietnam time on Dec 10.

An event older than the watermark **does not mean it should be dropped**. It may need routing to a late-arrival stream, updating window results, or flagging per contract.

This Java snippet **does not generate a reliable watermark on its own**, nor does it prove completeness, uniqueness, or accuracy of the entire dataset. Those dimensions require shared state, manifests, or reference sources. In multi-worker environments, maintain watermarks and window state per **partition/shard under explicit policies**, accounting for the slowest or paused sources so windows do not close prematurely.

## 10. Designing a Quality Metric Table and Monitoring Workflow

A metric record should carry enough context to prevent invalid comparisons:

| Field | Purpose |
|---|---|
| `metric_id`, `rule_version`, `dimension` | Identify what is measured and under which rule |
| `dataset`, `grain`, `source_version` | Specify counting unit and source data version |
| `snapshot_id`, `observed_at` | Reproduce the observation point |
| `business_date`, `partition_key` | Identify the data period/group |
| `window_start`, `window_end`, `time_basis` | Specify window and event/ingest time basis |
| `source_watermark`, `is_final` | Distinguish provisional from closed data |
| `numerator`, `denominator`, `metric_value` | Allow re-checking formula and denominator |
| `error_count`, `affected_keys`, `severity` | Understand impact scale and severity |
| `owner`, `measured_at`, `correction_version` | Investigation, response, and change audit |

### 10.1. Recommended Operational Flow

1. **Register rules:** define dimension, grain, authoritative source, denominator, time basis, SLA, and owner.
2. **Ingest events:** retain event ID, event time, ingestion time, and source metadata; validate basic schema/value domains.
3. **Measure in near-real-time windows:** detect latency, volume anomalies, invalid statuses; results may be marked **provisional**.
4. **Measure by partition:** reconcile source–target counts and IDs when period is ready; check duplicates, values, and cross-table relations.
5. **Fix snapshots before critical publication:** persist table versions and reconciliation status; emit reproducible metrics.
6. **Handle corrections/late arrivals:** identify impacted windows and partitions; run idempotent backfills or fix at source, recompute metrics, preserve history.
7. **Continuous monitoring:** track source heartbeats, lag, watermarks, SLAs, drift, new errors, partition reopen rate, and time to remediate.

### 10.2. When to Alert?

- **Snapshot:** duplicate keys in settlement tables, amounts diverging from authoritative source, critical constraint failures at publication time.
- **Partition:** closing deadline passed yet manifest coverage is incomplete; missing source, failed batch, partition needing backfill.
- **Window:** p95 latency breaching SLA, sudden volume drop vs. baseline, stalled watermark, rising late-arrival rate.

Prioritize **business impact**. A window with 0 events may be normal if the source emits nothing; a partition with 99.99% coverage may still be blocked from closing if the missing 0.01% consists of high-value transactions. Typical actions are **alerting, holding provisional results, quarantining faulty scopes, reconciling, backfilling, and verifying**, rather than blindly blocking all data.

## 11. Scenario Exercise

**Context:** A source emits 1,000 distinct `event_id`s for business date Dec 09. The manifest has been verified. Target data shows:

- 00:30 on Dec 10: 996 raw rows, 995 distinct IDs, 5 IDs not yet arrived.
- Among the 995 received IDs, 25 IDs have ingest latency over 15 minutes; assume the rest have valid timestamps and meet SLA.
- 01:30 on Dec 10: 1,001 raw rows, 1,000 distinct IDs. All five newly arrived IDs breached SLA.
- Operational dashboard updates every 15 minutes; end-of-day report finalizes only after 01:30 and must reconcile amounts.

**Questions:**

1. At 00:30, compute the partition coverage rate and excess rows from duplicate IDs.
2. At 00:30, what percentage of **received** events met the ingest SLA?
3. At 01:30, what is coverage? What is the ingest SLA rate over **all 1,000 expected IDs**, once all have arrived?
4. Can the 00:30 dashboard treat Dec 09 figures as **final**? What additional conditions are needed?
5. If a record has `event_at = Dec 09 23:58+07` and `ingested_at = Dec 10 00:22+07`, which business partition and event-time window does it belong to?
6. If the system physically partitions storage by `ingested_date` and scans only the Dec 09 partition, what happens?
7. Why, even when coverage reaches 100% at 01:30, can **amount accuracy** not yet be confirmed?

### Reference Answers

1. `995 / 1,000 = 99.5%` coverage; `996 - 995 = 1` excess row from duplicate event ID, assuming no missing keys.
2. `(995 - 25) / 995 = 970/995 ≈ 97.49%`, computed over IDs arrived by cutoff.
3. Coverage `1,000/1,000 = 100%`. Total late IDs = `25 + 5 = 30`, so on-time rate = `970/1,000 = 97%`.
4. Passing midnight is not enough to finalize. You need **watermark/closing contracts**, manifest reconciliation, deduplication rules, and mandatory checks; the dashboard can display provisional status. At 00:30, 5 IDs are still missing.
5. Business partition **Dec 09** in Asia/Ho_Chi_Minh; 15-minute event-time tumbling window `[Dec 09 23:45, Dec 10 00:00)`. Latency = 24 minutes.
6. Events arriving after midnight in the **Dec 10** physical partition will be missed when scanning only the **Dec 09** partition; counts will underreport and reports will be skewed.
7. Coverage verifies only **presence of IDs**. Confirming amount accuracy requires a **trusted authoritative source**, consistent currency/fee/period definitions, and reconciliation checks.

## 12. Implementation Checklist

- [ ] Every metric clearly defines **dimension, grain, consumer, and denominator**.
- [ ] Distinguish **snapshot time, business date, and event/ingest time**.
- [ ] Snapshots have **ID/version** and are reproducible when publishing critical figures.
- [ ] Partitions are defined by **business semantics**, not inferred solely from physical storage layout.
- [ ] Windows use **[start, end)** boundaries and an explicit time basis.
- [ ] Strategies exist for **watermark, allowed lateness, correction, and finalization**.
- [ ] Check for **missing IDs** from source, not just target rows.
- [ ] Separate **duplicate rows** from **distinct business/event IDs**.
- [ ] **Accuracy** checks use an authoritative source; validity is never substituted for accuracy.
- [ ] **Provisional vs. final** figures are distinguished in displays and alerts.
- [ ] During replays, it is clear which partitions/windows and snapshots/metrics must be recomputed.
- [ ] Metrics have complete metadata, owner, and audit trail to explain changes over time.

## Key Takeaways

- **Snapshots** freeze state for observation; **partitions** bound business groups/periods; **windows** track behavior across time intervals. All three are often used **together**.
- **Event time** and **ingest time** yield different groupings, especially around midnight and with late-arriving events.
- A quality result is meaningful only when you know the **grain, denominator, data version, observation time, window, and period-closing rules**.
- **100% coverage** does not prove data was on time, free of duplicate records, or accurate in monetary amounts.
- To control data with **SQL/Java**, combine fast window monitoring, per-partition reconciliation, and reproducible snapshots; openly publish result states and trace every correction or replay.
