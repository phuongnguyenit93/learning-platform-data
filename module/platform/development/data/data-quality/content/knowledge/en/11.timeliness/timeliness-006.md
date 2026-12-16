# Detecting Late Arrivals, Missing Periods, and Stalled Streams

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **late-arriving data**, **missing periods**, and **stalled update streams**; identify the required evidence before firing alerts.
2. Distinguish **event time**, **source commit time**, **ingest time**, **available/publish time**, **business period**, **cutoff**, and **watermark** to define timeliness SLAs accurately.
3. Establish **expected schedules** by source, timezone, business days, and version, without mistaking validly empty periods for missing periods.
4. Compute **delivery latency**, **on-time rate**, **period coverage**, **overdue period count**, **data age**, and **stagnation duration** with explicitly published denominators.
5. Detect and classify failures using **PostgreSQL** and **Java 17+**, including late-but-recovered cases, not-yet-due periods, provisional-only periods, and periods awaiting source confirmation.
6. Design evidence logs, dashboards, alerts, retries/backfills, and late-data handling policies **without erasing incident history**.

**Context:** This lesson belongs to the **Timeliness** chapter of the **DATA_QUALITY** module. The module evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, rule/metric design, anomaly detection, error record handling, and pipeline monitoring in SQL/Java. Checking timestamp syntax alone is not enough: a completely valid timestamp can still be published **after users need it**, or data may **fail to appear** for a committed period.

## 1. Three Different Incident Types

Suppose a pipeline receives daily sales reports; per contract, data for **day D in Vietnam time** must be ready before **08:00 on day D+1**.

| Case | Period 09/12 Data | Inspection Time 10/12 12:00 +07 | Assessment |
| --- | --- | --- | --- |
| A | Published complete at 07:45 on 10/12 | Present and before deadline | **On time** |
| B | Published complete at 10:30 on 10/12 | Present, but 2 hours 30 minutes past deadline | **Late, recovered** |
| C | No final publication; 08:00 deadline passed | Required period data absent | **Missing period past deadline** |
| D | Provisional data exists, no `FINALIZED` proof | Provisional output cannot count as complete | **Incomplete / overdue period** |
| E | Periods 07/12, 08/12, 09/12 all missing and checkpoint stalled | Multiple consecutive periods without updates | **Suspected stall** |
| F | Business calendar has no Sunday batch | No data expected on that off-day | **Not applicable**, not a missing period |

**Late data** requires knowing the **deadline** and **actual completion time**. **Missing periods** require knowing **which periods must exist** and **whether the deadline has passed**. **Stalled updates** are typically a **prolonged symptom** of zero progress when progress **should occur**, requiring expected schedules, publication data, and operational signals. These three are related yet distinct.

### 1.1. An Alert Based Only on `MAX(updated_at)` Can Be Wrong

If a source runs only on business days, Monday morning after a long holiday may show `last_updated_at` several days old; that **does not prove the pipeline stalled**. Conversely, a pipeline emitting heartbeats every minute without updating business tables keeps `MAX(heartbeat_at)` fresh while real data has stopped.

Separate **infrastructure liveness** from **business data progression**.

## 2. Choosing the Right Clock and Defining “Arrival”

A system may record multiple timestamps for the same event:

| Field | Meaning | Usage |
| --- | --- | --- |
| `event_at` | When the event occurred in business reality | Event-time bucketing, latency from event |
| `produced_at` / `source_committed_at` | When producer emitted the event or transaction committed | Measuring source, queue, and CDC lag |
| `broker_received_at` | When broker received the message | Isolating producer → broker lag |
| `ingested_at` | When pipeline/consumer read or wrote to staging | Measuring transport into warehouse |
| `transformed_at` | When transformation job completed | Measuring transform duration |
| `available_at` / `published_at` | When dataset met downstream consumption criteria | Measuring **timeliness experienced by users** |
| `evaluated_at` | When the DQ tool ran the check | Inspection timestamp, not data publication time |

Example:

```text
event_at       = 2026-12-09T23:58:00+07:00
source_commit  = 2026-12-09T23:59:00+07:00
ingested_at    = 2026-12-10T00:02:00+07:00
available_at   = 2026-12-10T00:10:00+07:00
```

Event-to-available latency: **12 minutes**; source-commit-to-ingest latency: **3 minutes**; ingest-to-available latency: **8 minutes**. With an SLA of “data available within 15 minutes of event,” this is **on time**. Comparing only `event_at` against `ingested_at` measures the wrong segment and may report passing even while the serving layer remains unpublished.

### 2.1. Core Formulas

For event `i` with occurrence time `t_event,i` and availability time `t_available,i`:

\[
L_i=t_{\mathrm{available},i}-t_{\mathrm{event},i}.
\]

Given maximum allowed latency SLA `s_i`, when clocks are valid and the event is measurable:

\[
\operatorname{onTime}(i)=\mathbb{1}(0\le L_i\le s_i).
\]

A value **`L_i < 0`** must not be treated as “super fast”: the source may have stamped future times, clocks may be skewed, fields may have mismatched semantics, or the event may be scheduled ahead of publication. Flag `CLOCK_SKEW_OR_TIME_SEMANTICS` or a corresponding validity rule. Occasionally business domains **permit future event times**; the latency contract must then interpret them differently.

For period `p` with publication due time `due_at,p` and **complete** publication time `final_available_at,p`:

\[
\Delta_p=t_{\mathrm{final\_available},p}-t_{\mathrm{due},p}.
\]

If `Δ_p > 0`, the period **completed late**. If at cutoff `as_of` the deadline has passed without a final version, the **period is unmet**; an exact final `Δ_p` cannot be computed yet, though **overdue age** up to `as_of` can be measured.

### 2.2. Use Instants to Measure, Time Zones to Define Periods

Store `event_at`, `available_at`, and `due_at` as instants (`TIMESTAMPTZ` in PostgreSQL, `Instant` in Java), paired with an **IANA zone ID** when converting local calendars into period boundaries. A Vietnam branch business day may start at `00:00` in `Asia/Ho_Chi_Minh`; a New York branch follows its own zone rules and has DST days lasting **23 or 25 hours**.

Never assume **every business day is exactly 24 hours**, or divide epoch seconds by 86,400 to determine local dates everywhere. For schedulers whose local run time falls into a DST gap/overlap, maintain an approved resolution policy or precomputed expected schedule. Never rely on implicit SQL session timezones as an undocumented business definition.

## 3. Three Time Layers to Track Simultaneously

**Event time** answers “which period does the event belong to?” **Processing time** answers “when did the system see it?” **Assessment cutoff (`as_of`)** answers “as of evaluation time, what did we know?”

For an event belonging to 09/12 that is ingested at 10/12 09:00:

- When measuring **09/12 data**, use `event_at` or `business_date`, **not** `ingested_at` date.
- When measuring **lateness**, compare `available_at` against the 09/12 period deadline.
- When reproducing a report as of 10/12 08:00, **do not** use the 09:00 publication to claim the period was available on time.
- When re-evaluating at 12:00, the period may become **LATE_RECOVERED**, while the **MISSING_AT_DEADLINE** finding at 08:00 should remain if SLA reporting requires historical accuracy.

For real-time event streams, also define **watermarks**, **allowed lateness/grace**, and window close boundaries. A watermark is a **processing-system assertion/estimate of event-time progress**; it **does not prove every expected event ID has arrived**. To conclude completeness, you may need manifests, sequence numbers, checksums, source commit offsets, or source–target reconciliations.

## 4. Designing the Expected Schedule Before Detecting “Missing”

To know which periods are missing, you must first know **which periods should exist**. Scanning existing partitions for date gaps risks:

- Falsely flagging **valid holidays**.
- Overlooking **the first or last day of the inspected range** if no records exist near the boundary.
- Failing to distinguish “source had zero transactions” from “pipeline failed to produce required output.”
- Missing a **completely halted** pipeline if checking `MAX(partition_date)` on the target table without knowing schedules expect subsequent runs.

An **expected periods** table generated from schedule/source contracts can contain:

```text
expected_periods(
    pipeline_id,
    period_id,             -- e.g. orders-2026-12-09
    business_date,
    period_start_at,       -- TIMESTAMPTZ
    period_end_at,         -- TIMESTAMPTZ, half-open
    due_at,                -- completion deadline per SLA
    is_required,           -- whether period is mandatory to check
    minimum_rows,          -- NULL = no minimum row constraint
    schedule_version,
    source_manifest_ref
)
```

**Defining `minimum_rows` carefully:**

- `minimum_rows=0`: a **complete, empty** publication can be valid; do not call it missing if a manifest proves the period closed cleanly.
- `minimum_rows>0`: once finalized, an empty publication fails the row-count requirement.
- `minimum_rows=NULL`: no grounds to enforce a minimum row count. You can verify **existence of a final publication**, without inferring whether 0 rows is right or wrong.
- If the source provides **expected event IDs/counts** from a finalized manifest, reconcile directly against that expected set to distinguish **period presence** from **event-level completeness**. A partition with 100 rows may still be missing 20 events and contain 20 duplicates.

### 4.1. Expected Schedules Are Not Always Continuous Calendar Days

| Source | Allowed Schedule | Example Deadline | Valid Zero-Data Cases |
| --- | --- | --- | --- |
| Daily sales | Every calendar day in business zone | 08:00 next day | Not by default; depends on `minimum_rows`/manifest |
| Settlement | Business days per financial calendar | 10:00 next processing day | Weekends/holidays may have no period |
| Sensors | Every 5 minutes while device is `ACTIVE` | 1 minute after each window | Planned device maintenance |
| CDC | Continuous while source table active | 2-minute latency SLA | No source changes; heartbeats remain valid |
| Weekly report | Weekly ending on specified weekday | Monday 09:00 business zone | No daily partitions required |

**Never auto-generate every calendar day and mark gaps `MISSING`.** Schedules have owners, zones, effective windows, and versions; holidays or maintenance windows must be verified. An interval with `is_required=false` may be `NOT_APPLICABLE`, not an incident.

### 4.2. Deadlines vs. Grace Periods

Separate:

- **Period end:** when the business data window closes.
- **Due time:** committed time when the data product must be ready.
- **Grace period:** approved buffer for technical recovery/alerting if authorized. Never silently add grace into the original SLA.
- **Evaluation cutoff:** fixed timestamp when the check executes, preserved in evidence.

For example, the 09/12 period ends `2026-12-10 00:00+07`, due at `08:00+07`, with a 15-minute alert grace. At 08:05:

- **The SLA is already overdue** if data is incomplete.
- The alerting system may still be inside **paging grace**.
- Never convert “overdue” into “on time” simply because the on-call engineer has not been paged yet.

Store both `due_at` and `alert_after_at` if grace exists, separating **SLA compliance** from **alert routing policy**.

## 5. Timeliness Detection Contract

A standard rule should specify:

| Component | Must Publish |
| --- | --- |
| `rule_id` / `rule_version` | Which rule and which definition of “timely” |
| `pipeline_id` / `source_system` | Measured source and owner |
| `grain` | One event, one period, one partition, or one job run |
| `business_window` / `time_zone` | Date, time, zone, and active calendar |
| `expected_schedule_version` | Authoritative schedule source |
| `due_at` / `max_latency` | Period deadline or per-event SLA |
| `readiness_condition` | When output counts as “published complete” |
| `source_manifest_ref` | Expected evidence from source |
| `as_of` / `snapshot_id` | Evaluation timestamp and snapshot version |
| `severity` / `owner` / `retry_policy` | Incident response behavior |

Example contract:

```yaml
rule_id: DQ.ORDERS.DAILY_PERIOD_TIMELINESS
rule_version: "1.0.0"
pipeline_id: orders-daily-vn
scope: PERIOD
business_timezone: Asia/Ho_Chi_Minh
period: calendar_day
required_schedule: all_calendar_days
deadline_local_time: "08:00:00"
deadline_relation: next_calendar_day
completeness_condition: FINALIZED_PUBLICATION
minimum_rows_policy: from_approved_source_manifest
warning_grace_minutes: 15
as_of_policy: fixed_in_each_run
```

This is an **illustrative configuration**, not a required format for a specific tool. If a settlement pipeline runs on **business days**, replace `all_calendar_days` with a versioned financial calendar and apply explicit next-business-day rules.

## 6. Classifying Detection States

To avoid turning missing data into wrong errors or false passes, define explicit states:

| `outcome` | Condition | Response |
| --- | --- | --- |
| `NOT_APPLICABLE` | Period is not on the required schedule or source is under approved pause | Do not count as failed period |
| `WINDOW_OPEN` | Period is still ongoing, before `period_end` | Observe; do not mark missing |
| `AWAITING_DEADLINE` | Period closed, before `due_at`, no final publish yet | Wait or emit predictive warning |
| `ON_TIME` | Valid `FINALIZED` version at or before `due_at` | Meets period SLA |
| `LATE_RECOVERED` | First valid `FINALIZED` version appeared after deadline | Log lateness duration and recovered incident |
| `MISSING_PERIOD` | Past deadline, required period, no final publication | Investigate source/ingest; request backfill |
| `PARTIAL_AFTER_DEADLINE` | Past deadline, only provisional/in-progress versions exist | Track progress and finalization criteria |
| `EMPTY_WHEN_DATA_EXPECTED` | Final version has 0 rows while manifest expects data | Investigate completeness; never call `ON_TIME` |
| `INSUFFICIENT_ROWS` | Final version has fewer rows than justified minimum | Reconcile source IDs/counts; do not pad |
| `REFERENCE_NOT_READY` | Schedule/manifest/source evidence missing or unfinalized | Do not blame target |
| `EVALUATION_ERROR` | Query, measurement infra, or parser failed | Report DQ system error |

A `MISSING_PERIOD` later backfilled can transition to **`LATE_RECOVERED` in a new evaluation run**. Never silently overwrite historical outcomes at the old cutoff; retain both records for SLA reporting and investigation.

### 6.1. Decision Flowchart

```mermaid
flowchart TD
    A["Expected period + cutoff + schedule version"] --> B{"Schedule/manifest verified?"}
    B -->|No| C["REFERENCE_NOT_READY"]
    B -->|Yes| D{"Period required?"}
    D -->|No| E["NOT_APPLICABLE"]
    D -->|Yes| F{"Window closed?"}
    F -->|No| G["WINDOW_OPEN"]
    F -->|Yes| H{"Valid FINALIZED version at as-of?"}
    H -->|Yes| I{"Row count/evidence meets criteria?"}
    I -->|No| J["EMPTY / INSUFFICIENT_ROWS"]
    I -->|Yes| K{"First valid FINALIZED <= due_at?"}
    K -->|Yes| L["ON_TIME"]
    K -->|No| M["LATE_RECOVERED"]
    H -->|No| N{"as-of past due_at?"}
    N -->|No| O["AWAITING_DEADLINE"]
    N -->|Yes| P{"PROVISIONAL version exists?"}
    P -->|Yes| Q["PARTIAL_AFTER_DEADLINE"]
    P -->|No| R["MISSING_PERIOD"]
```

**Valid `FINALIZED` criteria** go beyond a flag stamped by the target itself. If the product requires full source-ID reconciliation, a `FINALIZED` output missing events is still insufficient. Define completion per **consumer criteria** and trusted reference sources.

## 7. Companion Metrics

Let:

- `P`: count of **mandatory, due** periods in evaluation scope.
- `F`: count of periods in `P` validly finalized by `as_of`.
- `T`: count of periods in `P` completed on time.
- `L`: count of periods in `P` completed late.
- `M`: count of periods in `P` still missing/unfinished at cutoff.

When periods are mutually exclusive and there are no unverifiable references:

\[
P=T+L+M,
\qquad F=T+L.
\]

A dashboard should report:

\[
\text{Period completion coverage}=\frac{F}{P},\quad P>0.
\]

\[
\text{Period on-time rate}=\frac{T}{P},\quad P>0.
\]

\[
\text{Timeliness among completed periods}=\frac{T}{F},\quad F>0.
\]

The last two ratios **differ**: `T/F` can be high even when most periods have not arrived. Always use **on-time/expected**, or coverage paired with **on-time/completed**. Keep `REFERENCE_NOT_READY` periods in an **indeterminate** group and report `reference_coverage` separately rather than folding them into `M`.

### 7.1. Event-Level Metrics Miss Unreceived Events

Among **received and checkable** events:

\[
\text{Observed event on-time rate}=
\frac{\#(\text{delivered events with valid latency}\le SLA)}
{\#(\text{delivered events with valid latency})}.
\]

Suppose a source has **1,000 manifest-confirmed events**, the pipeline received **900**, and among those 900, **882** met the latency SLA and **18** were late:

- `observed_on_time_rate=882/900=98%`.
- `received_coverage=900/1000=90%`.
- `verified_on_time_share_of_expected=882/1000=88.2%`.

**Never** report “98% of period events were on time” while ignoring the **100 unarrived events**. If no manifest/source count exists yet, explicitly state that actual coverage is unknown rather than assuming 100% arrived.

### 7.2. Percentiles and SLAs

A small mean latency does not guarantee good tail latency. Measure `p50`, `p95`, `p99`, and breach counts with **unit, window, and sample size**. Before computing percentiles, exclude or flag:

- Missing or malformed timestamps.
- Negative latencies requiring clock-skew investigation.
- Duplicate/retry rows double-counted when the contract requires one event ID.
- Backfilled historical events carrying a different SLA.

If `p95=12 minutes` and the per-event SLA is 10 minutes, you cannot deduce the exact percentage of breaching events without inspecting the distribution and percentile definition. To report SLA compliance, directly count events with `latency > 10 minutes` across the evaluable set.

### 7.3. Freshness and Stagnation

`freshness_age(as_of) = as_of - last_available_business_update_at` measures the age of the latest business update. However:

- A source with zero legitimate activity still ages while the pipeline is healthy.
- A job rewriting the same table every minute keeps running while source data stops progressing.
- The latest heartbeat only proves a component emitted a pulse, **not** that data published.

To detect stalled streams, combine **overdue periods lacking publications**, **non-advancing cursors/offsets**, **job runs/heartbeats**, and **maintenance/source-closure calendars**. Use both **meaningful progression signals** and expected-period evidence.

## 8. PostgreSQL: Data Model for Practice

The queries below illustrate **PostgreSQL** with fixed windows and cutoffs for reproducibility. Assumed schema:

```text
event_delivery_audit(
    event_id TEXT,                 -- one deduplicated logical event
    pipeline_id TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    business_date DATE,
    source_system TEXT
)

expected_periods(
    pipeline_id TEXT,
    period_id TEXT,
    period_start_at TIMESTAMPTZ,
    period_end_at TIMESTAMPTZ,
    business_date DATE,
    due_at TIMESTAMPTZ,
    is_required BOOLEAN,
    minimum_rows BIGINT,
    schedule_version TEXT,
    source_manifest_ref TEXT
)

partition_publications(
    publication_id TEXT,
    pipeline_id TEXT,
    period_id TEXT,
    publication_version BIGINT,
    state TEXT,                    -- PROVISIONAL / FINALIZED
    row_count BIGINT,
    available_at TIMESTAMPTZ,
    source_snapshot_id TEXT,
    target_snapshot_id TEXT
)

pipeline_heartbeats(
    pipeline_id TEXT,
    component TEXT,                -- PRODUCER / CONSUMER / TRANSFORM
    observed_at TIMESTAMPTZ,
    sequence_position TEXT,
    health_state TEXT
)
```

**Assumptions and prerequisites before running:**

1. `expected_periods` is generated from an owner-approved schedule. Periods are mutually exclusive on `(pipeline_id, period_id, schedule_version)` and satisfy `period_start_at < period_end_at <= due_at` per contract.
2. `event_delivery_audit` has **one row per logical event ID** in the measured snapshot; if retries are stored, determine when the event **first became genuinely available** and avoid double-counting.
3. `partition_publications` has versions, immutable history, and evidence references. `state='FINALIZED'` must be confirmed fit for consumer use, not merely job completion.
4. Examples use a single `schedule_version='daily-v1'`. If multiple schedule versions overlap, resolve versions before measuring so duplicate “ghost” periods are not counted.
5. Example `as_of`: `2026-12-10 12:00:00+07`. Never silently call `now()` in reports requiring reproducibility.

## 9. SQL: Detecting Individual Late-Arriving Events

Suppose `payments-stream-vn` commits events to be available downstream within **15 minutes of `event_at`**, and parsed event timestamps are stored as `TIMESTAMPTZ`.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        INTERVAL '15 minutes' AS max_latency
),
scoped AS (
    SELECT a.*
    FROM event_delivery_audit AS a
    CROSS JOIN params AS p
    WHERE a.pipeline_id = 'payments-stream-vn'
      AND a.event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
      AND a.event_at <  TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND a.available_at <= p.as_of
),
evaluated AS (
    SELECT a.*,
        EXTRACT(EPOCH FROM (available_at - event_at))
            AS latency_seconds,
        CASE
            WHEN event_at IS NULL OR available_at IS NULL
                THEN 'INDETERMINATE_MISSING_TIME'
            WHEN available_at < event_at
                THEN 'CLOCK_SKEW_OR_TIME_SEMANTICS'
            WHEN available_at - event_at > p.max_latency
                THEN 'LATE'
            ELSE 'ON_TIME'
        END AS latency_outcome
    FROM scoped AS a
    CROSS JOIN params AS p
)
SELECT event_id, source_system, event_at, ingested_at,
       available_at, latency_seconds, latency_outcome
FROM evaluated
ORDER BY event_at, event_id;
```

**Intentional limitation:** The query reads events that **already have `available_at` before cutoff**. Events that **have not arrived** do not exist in this table and cannot be inferred here; use manifests/source event IDs or reconciliation to compute coverage. If `event_at` is `NULL`, `WHERE a.event_at >= ...` filters those rows out in `scoped`; a **separate completeness/timestamp-validity rule** across all inputs is needed to count rows that could not be bucketed. Thus the `event_at IS NULL` branch in `evaluated` is merely defensive and **does not replace** missing-timestamp measurement.

Similarly, a null `available_at` must not count as delivered; to track **unpublished** items, query an expected-events table or separate pending state rather than relying solely on `event_delivery_audit` with available marks. Negative latencies must also be classified before computing averages/p95.

### 9.1. Aggregating Rates and Percentiles Over Evaluable Events

Using the `params`, `scoped`, and `evaluated` CTEs above, replace the final `SELECT` with:

```sql
SELECT
    COUNT(*) AS observed_events,
    COUNT(*) FILTER (
        WHERE latency_outcome = 'ON_TIME'
    ) AS on_time_events,
    COUNT(*) FILTER (
        WHERE latency_outcome = 'LATE'
    ) AS late_events,
    COUNT(*) FILTER (
        WHERE latency_outcome NOT IN ('ON_TIME', 'LATE')
    ) AS not_evaluable_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE latency_outcome = 'ON_TIME'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE latency_outcome IN ('ON_TIME', 'LATE')
            ), 0
        ), 2
    ) AS observed_on_time_pct,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY latency_seconds
    ) FILTER (
        WHERE latency_outcome IN ('ON_TIME', 'LATE')
    ) AS p95_latency_seconds
FROM evaluated;
```

**Note:** `evaluated` is a CTE from the previous query, not an existing table. PostgreSQL supports `FILTER` on ordered-set aggregates with this syntax. Never include negative latencies in percentiles simply because they pull averages down. Include counts, rule/SLA version, and source event-ID coverage.

## 10. SQL: Detecting Missing, Late, and Incomplete Periods

Period-level rules cannot `LEFT JOIN` individual data rows because **a single period may hold millions of events**. Instead, reconcile **expected periods** against versioned **partition publication history**.

The example below uses two lookups:

- **The newest latest publication visible at cutoff** to determine if current data is fit for consumption.
- **The first valid completion mark** to compute on-time/late SLA compliance.

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
expected AS (
    SELECT e.*
    FROM expected_periods AS e
    WHERE e.pipeline_id = 'orders-daily-vn'
      AND e.schedule_version = 'daily-v1'
      AND e.business_date BETWEEN DATE '2026-12-01'
                              AND DATE '2026-12-09'
),
observed AS (
    SELECT
        e.pipeline_id,
        e.period_id,
        e.business_date,
        e.period_end_at,
        e.due_at,
        e.is_required,
        e.minimum_rows,
        p.as_of,
        f.first_valid_finalized_at,
        latest.state AS latest_state,
        latest.available_at AS latest_publication_at,
        latest.row_count AS latest_row_count,
        latest.publication_id AS latest_publication_id
    FROM expected AS e
    CROSS JOIN params AS p
    LEFT JOIN LATERAL (
        SELECT MIN(x.available_at) AS first_valid_finalized_at
        FROM partition_publications AS x
        WHERE x.pipeline_id = e.pipeline_id
          AND x.period_id = e.period_id
          AND x.state = 'FINALIZED'
          AND x.available_at <= p.as_of
          AND x.row_count IS NOT NULL
          AND (
              e.minimum_rows IS NULL
              OR x.row_count >= e.minimum_rows
          )
    ) AS f ON true
    LEFT JOIN LATERAL (
        SELECT
            x.publication_id, x.state,
            x.row_count, x.available_at
        FROM partition_publications AS x
        WHERE x.pipeline_id = e.pipeline_id
          AND x.period_id = e.period_id
          AND x.available_at <= p.as_of
        ORDER BY x.available_at DESC,
                 x.publication_version DESC
        LIMIT 1
    ) AS latest ON true
),
classified AS (
    SELECT o.*,
        CASE
            WHEN is_required IS NULL
                THEN 'REFERENCE_NOT_READY'
            WHEN NOT is_required
                THEN 'NOT_APPLICABLE'
            WHEN period_end_at > as_of
                THEN 'WINDOW_OPEN'
            WHEN latest_state = 'FINALIZED'
             AND latest_row_count IS NULL
                THEN 'REFERENCE_NOT_READY'
            WHEN latest_state = 'FINALIZED'
             AND latest_row_count < minimum_rows
                THEN 'INSUFFICIENT_ROWS'
            WHEN first_valid_finalized_at IS NOT NULL
             AND latest_state = 'FINALIZED'
             AND first_valid_finalized_at <= due_at
                THEN 'ON_TIME'
            WHEN first_valid_finalized_at IS NOT NULL
             AND latest_state = 'FINALIZED'
                THEN 'LATE_RECOVERED'
            WHEN as_of <= due_at
                THEN 'AWAITING_DEADLINE'
            WHEN latest_state IS NOT NULL
                THEN 'PARTIAL_AFTER_DEADLINE'
            ELSE 'MISSING_PERIOD'
        END AS period_outcome
    FROM observed AS o
)
SELECT
    pipeline_id, period_id, business_date,
    due_at, latest_publication_at,
    first_valid_finalized_at,
    latest_row_count,
    period_outcome,
    CASE
        WHEN period_outcome = 'LATE_RECOVERED'
        THEN EXTRACT(EPOCH FROM (
            first_valid_finalized_at - due_at
        )) / 60.0
    END AS minutes_late,
    CASE
        WHEN period_outcome IN (
            'MISSING_PERIOD',
            'PARTIAL_AFTER_DEADLINE',
            'INSUFFICIENT_ROWS'
        ) AND as_of > due_at
        THEN EXTRACT(EPOCH FROM (as_of - due_at)) / 60.0
    END AS minutes_overdue_as_of
FROM classified
ORDER BY business_date, pipeline_id;
```

**Explanation and adjustments needed:**

1. `expected_periods` is the **expected schedule** source, not inferred from existing partitions. A period with zero publications still appears so its absence is caught.
2. `first_valid_finalized_at` selects only `FINALIZED` versions meeting the declared **minimum row threshold**. It **does not yet prove all event IDs are complete**; if the product requires manifest/completeness reconciliation, substitute stronger completion criteria.
3. `latest_state` is kept to detect when the current version is `PROVISIONAL`. If a valid final version was once published and later rolled back to provisional, maintain an explicit **REVOKED/SUPERSEDED** policy; the illustrative query will not mistake a new provisional version for `ON_TIME`.
4. With `minimum_rows = 0` or `NULL`, a `FINALIZED` version with `row_count=0` can be valid. If the business wants to distinguish **confirmed empty periods**, add an `FINALIZED_EMPTY_EXPECTED` outcome instead of defaulting to `MISSING_PERIOD`.
5. `expected_periods` must enforce uniqueness on `(pipeline_id, period_id, schedule_version)`. Duplicate or overlapping schedule versions corrupt counts and rates.
6. The query assumes `available_at` of `FINALIZED` reflects true readiness. If finalized early yet published to users later, **the SLA must use product availability time**, not merely metadata write time.
7. Updates occurring after cutoff **must not be visible** in historical as-of outputs. The system must preserve snapshots/history so filtering by `available_at` is meaningful.

**Production improvement:** Separate `FINALIZED` status from **ID/count/source-document sufficiency** into two versioned, evidence-backed checks. Prevent marking a version `FINALIZED` before checking the source manifest. For `REFERENCE_NOT_READY` caused by manifests, avoid scoring the target as complete.

### 10.1. Aggregating Period Outcomes and Denominators

Suppose query 10’s output is stored in `dq_period_timeliness_results` with `run_id`, `rule_id`, `rule_version`, `pipeline_id`, `period_id`, `period_outcome`. After confirming a single effective outcome per period:

```sql
SELECT
    pipeline_id,
    COUNT(*) FILTER (
        WHERE period_outcome IN (
            'ON_TIME', 'LATE_RECOVERED', 'MISSING_PERIOD',
            'PARTIAL_AFTER_DEADLINE', 'INSUFFICIENT_ROWS'
        )
    ) AS due_required_periods,
    COUNT(*) FILTER (
        WHERE period_outcome = 'ON_TIME'
    ) AS on_time_periods,
    COUNT(*) FILTER (
        WHERE period_outcome = 'LATE_RECOVERED'
    ) AS late_recovered_periods,
    COUNT(*) FILTER (
        WHERE period_outcome IN (
            'MISSING_PERIOD', 'PARTIAL_AFTER_DEADLINE',
            'INSUFFICIENT_ROWS'
        )
    ) AS overdue_or_incomplete_periods,
    COUNT(*) FILTER (
        WHERE period_outcome = 'REFERENCE_NOT_READY'
    ) AS reference_not_ready_periods,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE period_outcome = 'ON_TIME'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE period_outcome IN (
                    'ON_TIME', 'LATE_RECOVERED',
                    'MISSING_PERIOD', 'PARTIAL_AFTER_DEADLINE',
                    'INSUFFICIENT_ROWS'
                )
            ), 0
        ), 2
    ) AS period_on_time_pct
FROM dq_period_timeliness_results
WHERE run_id = 'dq-run-20261210-1200'
  AND rule_id = 'DQ.ORDERS.DAILY_PERIOD_TIMELINESS'
GROUP BY pipeline_id;
```

This aggregates across **periods eligible for classification**. `REFERENCE_NOT_READY` is reported separately; if it makes up a large share, `period_on_time_pct` does not represent the entire expected schedule. Open or not-yet-due periods also stay out of the **due required periods** denominator.

## 11. SQL: Detecting Stalled Updates Across Consecutive Due Periods

A pipeline can keep emitting heartbeats even after output progression stops. Example policy: **three consecutive due mandatory periods without a `FINALIZED` publication** ⇒ flag `SUSPECTED_STALL`. This is an **illustrative threshold**, not a universal standard; tune to source risk.

The query selects the three **most recent due periods** per pipeline and checks whether any final publication existed by cutoff:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
due AS (
    SELECT
        e.pipeline_id, e.period_id, e.due_at,
        ROW_NUMBER() OVER (
            PARTITION BY e.pipeline_id
            ORDER BY e.due_at DESC, e.period_id DESC
        ) AS recent_rank,
        EXISTS (
            SELECT 1
            FROM partition_publications AS p
            CROSS JOIN params AS v
            WHERE p.pipeline_id = e.pipeline_id
              AND p.period_id = e.period_id
              AND p.state = 'FINALIZED'
              AND p.available_at <= v.as_of
        ) AS has_finalized
    FROM expected_periods AS e
    CROSS JOIN params AS v
    WHERE e.is_required = true
      AND e.due_at < v.as_of
      AND e.schedule_version = 'daily-v1'
),
last_three AS (
    SELECT *
    FROM due
    WHERE recent_rank <= 3
)
SELECT
    pipeline_id,
    COUNT(*) AS recent_due_periods_count,
    COUNT(*) FILTER (
        WHERE NOT has_finalized
    ) AS recent_unfinished_periods,
    CASE
        WHEN COUNT(*) < 3
            THEN 'INSUFFICIENT_HISTORY'
        WHEN COUNT(*) FILTER (WHERE has_finalized) = 0
            THEN 'SUSPECTED_STALL'
        ELSE 'SOME_PROGRESS'
    END AS stall_signal
FROM last_three
GROUP BY pipeline_id
ORDER BY pipeline_id;
```

**Limitation:** `has_finalized` here checks only whether a `FINALIZED` version exists, **without verifying row count/source completeness**. For stricter checks, apply the same validity criteria as query 10. If a pipeline has an **approved pause**, `is_required` in the schedule must reflect that pause; otherwise all three periods will falsely trigger alerts.

A pipeline missing the two newest periods while the third completed yields `SOME_PROGRESS`, which **does not** mean all periods were on time. Individual `MISSING_PERIOD` outcomes must still be recorded. **`SUSPECTED_STALL` is a suspicion alert**, not proof the job died; the source might have stopped emitting, credentials been revoked, or the pipeline applied a broken filter.

### 11.1. Using Heartbeats to Localize, Not Replace Expectations

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
)
SELECT
    h.pipeline_id,
    h.component,
    MAX(h.observed_at) AS last_heartbeat_at,
    EXTRACT(EPOCH FROM (
        MAX(p.as_of) - MAX(h.observed_at)
    )) / 60.0 AS heartbeat_age_minutes
FROM pipeline_heartbeats AS h
CROSS JOIN params AS p
WHERE h.observed_at <= p.as_of
GROUP BY h.pipeline_id, h.component
ORDER BY h.pipeline_id, h.component;
```

If heartbeats are stale while periods still publish on time, the **heartbeat monitor itself may be broken**, not the data. If heartbeats are fresh while `SUSPECTED_STALL` holds true, processes are running yet **failing to process meaningful data** (stuck cursor, bad filter, empty source, or publish error). To separate these, record cursors/sequences and measure **cursor progression** across heartbeats—noting that an unchanged cursor can still be valid when the source truly has no changes and the schedule does not require new data.

**Note on `heartbeat_age_minutes`:** The query lists only components that have sent at least one heartbeat. If a pipeline has never emitted a heartbeat, it **will not appear**; dashboards must `LEFT JOIN` from an **expected component registry** to surface `NO_HEARTBEAT_HISTORY` rather than mistaking missing rows for healthy status.

## 12. Java 17+: Evaluating Late, Missing, or Incomplete Periods

The code below uses **`Instant`** to prevent timezone skew and separates **periods not yet due**, **on-time completions**, **late completions**, **provisional overdue runs**, and **missing periods past deadline**. Minimum row policies come from **source-confirmed expectations**, not guesses from prior runs.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public class TimelinessPeriodChecks {
    enum Outcome {
        NOT_APPLICABLE,
        WINDOW_OPEN,
        AWAITING_DEADLINE,
        ON_TIME,
        LATE_RECOVERED,
        MISSING_PERIOD,
        PARTIAL_AFTER_DEADLINE,
        INSUFFICIENT_ROWS,
        REFERENCE_NOT_READY
    }

    record ExpectedPeriod(
        String pipelineId,
        String periodId,
        Instant start,
        Instant endExclusive,
        Instant dueAt,
        Boolean required,
        Long minimumRows
    ) {}

    record Publication(
        String publicationId,
        Instant availableAt,
        boolean finalized,
        Long rowCount,
        long version
    ) {}

    record Check(
        String periodId,
        Outcome outcome,
        Instant firstValidFinalizedAt,
        Duration overdueOrDelay,
        String evidencePublicationId
    ) {}

    static Check evaluate(
        ExpectedPeriod period,
        List<Publication> publications,
        Instant asOf
    ) {
        Objects.requireNonNull(period);
        Objects.requireNonNull(publications);
        Objects.requireNonNull(asOf);
        String key = period.periodId();

        if (period.required() == null
                || period.start() == null
                || period.endExclusive() == null
                || period.dueAt() == null
                || !period.start().isBefore(period.endExclusive())
                || period.endExclusive().isAfter(period.dueAt())) {
            return new Check(
                key, Outcome.REFERENCE_NOT_READY, null, null, null
            );
        }
        if (!period.required()) {
            return new Check(
                key, Outcome.NOT_APPLICABLE, null, null, null
            );
        }
        if (asOf.isBefore(period.endExclusive())) {
            return new Check(
                key, Outcome.WINDOW_OPEN, null, null, null
            );
        }

        List<Publication> visible = publications.stream()
            .filter(Objects::nonNull)
            .filter(p -> p.availableAt() != null
                && !p.availableAt().isAfter(asOf))
            .toList();

        Optional<Publication> latest = visible.stream()
            .max(Comparator.comparing(Publication::availableAt)
                .thenComparingLong(Publication::version));
        Optional<Publication> firstValidFinal = visible.stream()
            .filter(Publication::finalized)
            .filter(p -> p.rowCount() != null
                && (period.minimumRows() == null
                    || p.rowCount() >= period.minimumRows()))
            .min(Comparator.comparing(Publication::availableAt)
                .thenComparingLong(Publication::version));

        if (latest.isPresent() && latest.get().finalized()
                && latest.get().rowCount() == null) {
            return new Check(
                key, Outcome.REFERENCE_NOT_READY, null, null,
                latest.get().publicationId()
            );
        }
        if (latest.isPresent() && latest.get().finalized()
                && period.minimumRows() != null
                && latest.get().rowCount() != null
                && latest.get().rowCount() < period.minimumRows()) {
            return new Check(
                key, Outcome.INSUFFICIENT_ROWS,
                null, Duration.between(period.dueAt(), asOf),
                latest.get().publicationId()
            );
        }
        if (latest.isPresent() && latest.get().finalized()
                && firstValidFinal.isPresent()) {
            Publication first = firstValidFinal.get();
            Outcome outcome =
                first.availableAt().isAfter(period.dueAt())
                    ? Outcome.LATE_RECOVERED : Outcome.ON_TIME;
            return new Check(
                key, outcome, first.availableAt(),
                outcome == Outcome.LATE_RECOVERED
                    ? Duration.between(period.dueAt(), first.availableAt())
                    : Duration.ZERO,
                first.publicationId()
            );
        }
        if (!asOf.isAfter(period.dueAt())) {
            return new Check(
                key, Outcome.AWAITING_DEADLINE,
                null, null, null
            );
        }
        Outcome outcome = latest.isPresent()
            ? Outcome.PARTIAL_AFTER_DEADLINE
            : Outcome.MISSING_PERIOD;
        return new Check(
            key, outcome, null,
            Duration.between(period.dueAt(), asOf),
            latest.map(Publication::publicationId).orElse(null)
        );
    }

    public static void main(String[] args) {
        ExpectedPeriod day = new ExpectedPeriod(
            "orders-daily-vn", "orders-2026-12-09",
            Instant.parse("2026-12-08T17:00:00Z"),
            Instant.parse("2026-12-09T17:00:00Z"),
            Instant.parse("2026-12-10T01:00:00Z"), // 08:00 +07
            true, 1L
        );
        Instant asOf = Instant.parse("2026-12-10T05:00:00Z");

        Publication late = new Publication(
            "pub-v1", Instant.parse("2026-12-10T03:30:00Z"),
            true, 120L, 1L
        );
        Check recovered = evaluate(day, List.of(late), asOf);
        System.out.println(recovered.outcome()); // LATE_RECOVERED
        System.out.println(recovered.overdueOrDelay().toMinutes()); // 150

        Check missing = evaluate(day, List.of(), asOf);
        System.out.println(missing.outcome()); // MISSING_PERIOD
        System.out.println(missing.overdueOrDelay().toMinutes()); // 240
    }
}
```

**Explanation:**

- Deadline `2026-12-10T01:00:00Z` corresponds to 08:00 +07. Final publish at 03:30Z (10:30 +07) → **150 minutes late**. At 05:00Z (12:00 +07), nothing has arrived → **240 minutes overdue**.
- `Duration` can be negative before deadline, though the code avoids assigning an error in that branch. Never flip the sign of `Duration.between(asOf, dueAt)` arbitrarily when reporting.
- The code assumes publications are **already filtered to the right `period_id`**; in production, enforce `(pipeline_id, period_id)` keys and source/target snapshot alignment so publications from another period are never mixed in.
- The example uses `Boolean required` so `null` represents missing schedule metadata. Production systems should also represent `SCHEDULE_NOT_READY`, manifests, and permission errors.
- A snapshot with `row_count >= minimumRows` may still lack specific events or contain duplicates; require source manifests/completeness and uniqueness reconciliations if mandated.
- The code returns `INSUFFICIENT_ROWS` when the current `FINALIZED` version falls below minimum; treat this as **period completion criteria unmet**, rather than calling it `LATE_RECOVERED` just because an earlier version existed.
- When new publications alter historical data, results for earlier cutoffs must be stored in separate runs. This pure function only **evaluates at `asOf`** without mutating source data.

### 12.1. Detecting Stalled Updates in Java

Suppose we have a list of **overdue mandatory periods**, sorted descending by `dueAt`. If the **three newest periods all lack valid completion**, raise an alert:

```java
import java.time.Instant;
import java.util.List;

public class StalledPipelineSignal {
    record DuePeriod(String id, Instant dueAt, boolean finalizedValid) {}

    static boolean suspectedStall(
        List<DuePeriod> recentDuePeriods,
        int consecutiveMissingThreshold
    ) {
        if (consecutiveMissingThreshold <= 0
                || recentDuePeriods.size() < consecutiveMissingThreshold) {
            return false; // Insufficient history to conclude for this threshold.
        }
        // Input pre-sorted: most recent overdue period first.
        return recentDuePeriods.stream()
            .limit(consecutiveMissingThreshold)
            .noneMatch(DuePeriod::finalizedValid);
    }
}
```

This is a **suspicion signal**, not a root-cause diagnosis. If a source has off-days, approved pauses, or emits nothing when there are zero transactions, non-mandatory periods must already be filtered out of the input. In production, validate sorting and uniqueness of the period list, and combine **heartbeats, cursor/offset progress, source status, and job runs** to distinguish emission stops, consumption stops, transform stops, and publish stops.

## 13. Incident Evidence and Response Playbook

A period check result should persist at least:

```json
{
  "run_id": "dq-timeliness-20261210-1200",
  "rule_id": "DQ.ORDERS.DAILY_PERIOD_TIMELINESS",
  "rule_version": "1.0.0",
  "dimension": "TIMELINESS",
  "scope_type": "PERIOD",
  "scope_key": {
    "pipeline_id": "orders-daily-vn",
    "business_date": "2026-12-09",
    "period_id": "orders-2026-12-09"
  },
  "schedule_version": "daily-v1",
  "source_manifest_ref": "source-orders-20261209-v1",
  "due_at": "2026-12-10T01:00:00Z",
  "first_valid_finalized_at": "2026-12-10T03:30:00Z",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "LATE_RECOVERED",
  "reason_code": "FINAL_PUBLICATION_AFTER_DEADLINE",
  "minutes_late": 150,
  "publication_id": "orders-20261209-pub-v1",
  "source_snapshot_id": "src-orders-20261209-final",
  "target_snapshot_id": "dwh-orders-20261209-final",
  "owner": "orders-data-platform",
  "remediation_state": "INVESTIGATING"
}
```

These are **illustrative figures**, not real transactions. For `MISSING_PERIOD`, `first_valid_finalized_at` should be `null`, storing `due_at`, `as_of`, manifest/partition lookup trails, and **`overdue_minutes_as_of`**; never fabricate a completion time using `now()`.

### 13.1. Actionable Reason Codes

| Reason Code | Suggested Evidence | Likely Owning Teams |
| --- | --- | --- |
| `FINAL_PUBLICATION_AFTER_DEADLINE` | Due time, first finalized time, period version | Pipeline/SLA owner |
| `EXPECTED_PERIOD_NOT_PUBLISHED` | Overdue mandatory period, source manifest, target | Ingest / scheduler / publishing |
| `ONLY_PROVISIONAL_PUBLICATIONS` | Provisional version, checkpoint, last attempt time | Transform/validation |
| `SOURCE_MANIFEST_NOT_READY` | Manifest unfinalized or missing | Source owner |
| `EMPTY_FINAL_WITH_EXPECTED_ROWS` | Source expected count, target count 0 | Ingest/completeness reconciliation |
| `STALLED_CONSUMER_CURSOR` | Cursor static while source continues emitting | Consumer/queue |
| `NO_HEARTBEAT_HISTORY` | Expected component has 0 heartbeats at cutoff | Monitoring/agent |
| `NEGATIVE_EVENT_LATENCY` | Event time after availability; zone/clock provenance | Source timestamp owner |
| `SCHEDULE_VERSION_CONFLICT` | Two active schedules or missing approved version | Data schedule owner |

Avoid blaming a single team from the rule name alone. Late arrivals can stem from **slow producers**, **broker backlog**, **consumer lag**, **slow transforms**, **quality-gate quarantines**, or **blocked publishing**. Measure across multiple segments to isolate causes rather than altering timestamps to hide delays.

### 13.2. Tiered Alerting

- **Early signal:** delay risk forecast when source has not published ahead of deadline, queue lag rises, or jobs run long. Do not assign `MISSING_PERIOD` before deadline.
- **SLA breach:** required period past `due_at` without qualifying data. Record incident and result row, applying grace **only for paging if approved**.
- **Persistent incident:** consecutive late/missing periods or stagnant cursors; escalate severity and page appropriate on-call.
- **Remediation:** verify source, trigger idempotent reruns/replays, prevent duplicates, protect original data, and re-evaluate with a new snapshot/run.
- **Postmortem:** analyze root cause, time to detect, time to recover, before/after on-time rates, and downstream risk.

Never update `status=ON_TIME` for a period simply because it **eventually received data**. If it arrived at 10:30 after an 08:00 deadline, historical status must reflect **LATE_RECOVERED**.

### 13.3. When to Quarantine or Block?

A late period impacting **financial/settlement reporting** may require blocking incomplete reports or labeling them `PROVISIONAL`. A non-critical telemetry dashboard may display stale data with `last_updated_at` and staleness warnings. Policy depends on consumers and risk levels; no single threshold fits every pipeline.

When late data is backfilled:

1. Attach `source_event_id`/`idempotency_key` to prevent duplicates on replay.
2. Preserve original `event_at` and actual `available_at`; never rewrite `event_at` to ingestion date.
3. Update partitions matching the **business period**, not just ingest date.
4. Record a new run/snapshot/version, preserving prior SLA results and change metadata.
5. Notify downstream consumers if finalized report figures require restatement.

## 14. Common Pitfalls When Detecting Late Data

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using `ingested_at` as event date | Late-night events shift into next day | Separate event time and processing time |
| Using `received_at` instead of `available_at` | Reports on time even though downstream cannot read | Lock “usable” boundary in contract |
| Looking only at `MAX(updated_at)` | Off-days flagged as stalled, or heartbeats hide stalls | Expected schedule + data progression + health |
| Lacking an expected-periods table | Misses boundary gaps or completely halted streams | Generate expected periods from approved calendar |
| Treating every calendar day as mandatory | False alerts on holidays/maintenance | Source calendar, active status, and versions |
| Conflating `due_at` with grace | Hides SLA breaches or pages too early | Persist deadline and alert policy separately |
| Computing on-time rate only on arrived events | Ignores unarrived events | Source manifest/coverage; disclose denominators |
| `COUNT(*)` equals source count ⇒ complete | Missing events and duplicates cancel out | Reconcile IDs and check uniqueness |
| Treating watermarks as absolute proof | Misses late events/misjudges completeness | Combine manifests, offsets, late-data policy |
| Treating `PROVISIONAL` as complete | Reports `ON_TIME` before data is ready | Evidence-backed `FINALIZED` criteria |
| Assuming an empty source always means lost data | Valid empty periods flagged `FAIL` | Manifests, `minimumRows`, expected-empty rules |
| Treating negative latency as good | Masks clock/zone/contract errors | Classify and inspect timestamps |
| Adding fixed 24h for every business day | Breaks in DST zones | Use IANA zones and approved calendars |
| Using `now()` without saving cutoff | Results cannot be reproduced | Fix `as_of` and snapshot |
| Treating fresh heartbeats as healthy pipeline | Job alive while cursor/data stalled | Observe progression and due periods |
| Treating zero error rows as `PASS` | Unrun/timed-out rules also show zero errors | Persist `run_status` and coverage |
| Erasing alert history after backfill | Loses evidence of SLA breaches | Immutable runs/revisions, `LATE_RECOVERED` outcome |
| Dropping quarantined rows from denominator | Falsely inflates timeliness rates | Report raw expected vs. available-for-use separately |

## 15. Practice Exercises

A unit operates `sales-daily-vn`, business time in `Asia/Ho_Chi_Minh`, requiring a `FINALIZED` version every calendar day before **08:00 AM the next day**, with `minimum_rows=1`. Evaluated at `2026-12-10 12:00+07`.

| Data Period | Publication State | Row Count | Classification Needed |
| --- | --- | ---: | --- |
| 05/12 | FINALIZED at 06/12 07:55 | 100 | ? |
| 06/12 | FINALIZED at 07/12 09:10 | 120 | ? |
| 07/12 | No publication | — | ? |
| 08/12 | PROVISIONAL at 09/12 07:30 | 90 | ? |
| 09/12 | FINALIZED at 10/12 07:50 | 0 | ? |
| 10/12 | Daily window still open | — | ? |

**Tasks:**

1. Classify the 6 periods into `ON_TIME`, `LATE_RECOVERED`, `MISSING_PERIOD`, `PARTIAL_AFTER_DEADLINE`, `INSUFFICIENT_ROWS`, and `WINDOW_OPEN`. Explain the difference between **FINALIZED below minimum rows** and **no period**.
2. Compute how late period 06/12 was relative to 07/12 08:00. Why is it not marked `ON_TIME` even though data exists by 12:00 on 10/12?
3. Among due periods 05–09/12, how many achieved `ON_TIME`? How many completed **validly**? Compute rates over due periods and explain the denominator.
4. A stream has 1,000 manifest-finalized event IDs; of the 900 arrived, 882 were on time and 18 were late. Compute `observed_on_time_rate`, `received_coverage`, and `verified_on_time_share_of_expected`.
5. A CDC stream emits no new events for 2 hours, yet heartbeats/offsets are healthy and the source table did not change. Can you report `STALLED`? What evidence is needed to know whether events should have occurred?
6. Today’s `FINALIZED` job has 0 rows; the source schedule has `minimum_rows=NULL` and no expected event list. Can you conclude the period failed because of 0 rows? Which status and limitation must be recorded?
7. An event has `event_at` 09:00 and `available_at` 08:58. Should −2 minutes latency count as “faster than SLA”? List at least three causes to investigate.
8. At 08:05 a period is unfinished, and paging grace is 15 minutes. Distinguish **SLA breach** from **urgent alert emission time**, and identify metadata to store.
9. Design evidence JSON for missing period 07/12: rule/version, period, due time, as-of, source/target statuses, manifest refs, owner, reason code, and proof of no publication.
10. After backfilling 07/12 on 11/12, how should the 10/12 cutoff result be handled? Propose a new run and how to publish an amended report.

### Reference Answers

- **05/12:** `ON_TIME` (07:55 before 08:00).
- **06/12:** `LATE_RECOVERED` (09:10 is **70 minutes** after 08:00).
- **07/12:** `MISSING_PERIOD` because deadline passed with no publication.
- **08/12:** `PARTIAL_AFTER_DEADLINE` because only a provisional version exists.
- **09/12:** `INSUFFICIENT_ROWS` because `minimum_rows=1` while `FINALIZED` has 0 rows; even though 07:50 was before deadline, **valid** completion criteria failed.
- **10/12:** `WINDOW_OPEN` at 12:00 because 10/12 has not closed; excluded from due-periods denominator.
- Across the 5 due periods, **1 is ON_TIME**, **1 is LATE_RECOVERED**, and **3 are not validly completed**. `on_time_rate_over_due=1/5=20%`; `valid_completion_coverage=2/5=40%`. Numbers hold under the lesson’s assumptions and rule version.
- On the 1,000-event stream: `882/900=98%` on time over received; `900/1000=90%` coverage; `882/1000=88.2%` verified on time over expected.
- The 15-minute grace affects only **paging decisions**, not the 08:00 `due_at`. Negative latency requires inspecting source clocks, zones, mismatched timestamp definitions, or future-scheduled events.
- Upon backfill, create a **subsequent evaluation** with `LATE_RECOVERED` linked to the original incident; **do not erase** `MISSING_PERIOD` from the earlier cutoff run.

## Pre-Deployment Checklist

- [ ] Clearly defined event time, source commit, ingest time, available time, business date, and as-of evaluation.
- [ ] Used instants for time comparisons; used versioned zones/calendars to generate business-period boundaries.
- [ ] Confirmed period/event grain, keys, manifests, expected ID sets, and finalized source/target states.
- [ ] Built an **expected periods** table from an authoritative calendar, including holidays/maintenance/non-mandatory periods.
- [ ] Separated `period_end_at`, `due_at`, `alert_after_at`, and cutoff without conflating grace with SLA.
- [ ] Applied `FINALIZED` only when consumption criteria pass; checked `minimumRows`/source coverage if required.
- [ ] Distinguished `WINDOW_OPEN`, `AWAITING_DEADLINE`, `NOT_APPLICABLE`, `ON_TIME`, `LATE_RECOVERED`, `MISSING_PERIOD`, `PARTIAL_AFTER_DEADLINE`, and `REFERENCE_NOT_READY`.
- [ ] Used `[start,end)` to avoid double-counting boundaries and avoided assuming every day is 24 hours.
- [ ] Separated mandatory, due, completed, and on-time period counts; published denominators.
- [ ] Measured event-level latency only over justified subsets; published manifest coverage to avoid survivorship bias.
- [ ] Monitored cursor progression, heartbeats, last successful publish, and consecutive missing periods.
- [ ] Avoided inferring failure solely from data age when sources follow off-day schedules or event-driven activity.
- [ ] Persisted evidence with rule/version, period, due time, first finalized time, as-of, manifest/snapshot, reason, owner, and severity.
- [ ] Managed idempotent retries/backfills, prevented replay duplicates, and preserved original event times.
- [ ] Preserved historical results upon recovery; published new snapshots/runs/revisions if finalized reports changed.
- [ ] Tested empty batches, valid silent sources, DST transitions, clock skew, exact-deadline boundaries, 1-second delays, post-cutoff arrivals, and heartbeat-less pipelines.

## Takeaways

**Detecting late arrivals, missing periods, and stalled updates** must start from **expected schedules and time contracts**, never from an isolated `MAX(updated_at)` or `COUNT(*)`. Data is **late** when a complete output appears **past deadline**; a **period is missing** when a mandatory period passes its deadline without a valid publication; **stalled updates** are repeated lack-of-progress signals requiring cross-checks with heartbeats, cursors, and source status. Within **DATA_QUALITY**, SQL and Java are trustworthy only when **cutoff, event time, availability time, source readiness, and denominators** are transparently published. Retain both initial breach evidence and post-backfill recovery so timeliness governance protects business decisions instead of hiding past delays.
