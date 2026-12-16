# Distinguishing Latency, Freshness, and Update Frequency

An orders dashboard reports “pipeline processes in 7 minutes,” yet when a user opens the report, the newest event is already **23 minutes** old and the source has **missed a 15-minute update slot**. The pipeline’s latency measurement is not necessarily wrong: these three statements measure **three different dimensions of timeliness**.

This lesson belongs to the **Timeliness** chapter of the **DATA_QUALITY** module. Within the module, learners assess data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, using data profiling, SQL/Java, rules and metrics, anomaly detection, error record management, and pipeline monitoring. This topic focuses on how to **define, compute, and combine latency, freshness, and update frequency/cadence** without conflating them.

> **Principle:** Latency tells **how long a record takes to reach the destination**; freshness tells **how old the newest data currently visible to users is relative to evaluation time**; update frequency tells **at what rhythm updates occur and whether any slot was missed**. To conclude that data is ready for use, all three must be evaluated against the business contract alongside checks that data arrived **completely and accurately**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event time, source updated/published time, ingestion time, processing time, availability time, and evaluation time**.
2. Write formulas and specify the numerator, denominator, units, and scope for **ingestion latency, processing latency, end-to-end latency, freshness/age, and update cadence**.
3. Explain why **low p95 latency does not prove current data is fresh**, and why regular job runs do not prove new or complete data exists.
4. Measure all three dimensions in PostgreSQL while handling `NULL`s, reversed timestamps, empty sources, lagging partitions, backfills, and differing time references.
5. Design consumer-driven SLAs/SLOs: latency thresholds, freshness requirements, update schedules, and record conservation checks.
6. Use Java 17+ with `Instant` and `Duration` to classify events as on time, missing timestamps, or invalid.
7. Build metrics, alerts, and investigation workflows to distinguish source failures, slow pipelines, and broken update cadences.

## 2. Defining the Three Core Metrics

| Concept | Unit of Observation | Question | Example |
|---|---|---|---|
| **Latency** | One event, one ingestion, or one batch | From a starting mark to an ending mark, how long did the data take to travel? | Source published at 09:45, queryable at target at 09:52 → **7 minutes**. |
| **Freshness** | State of a dataset/partition at observation time | What point in time does the newest ready data reflect? | At 10:07, the newest published event occurred at 09:44 → **23 minutes old**. |
| **Update frequency/cadence** | Sequence of scheduled windows or publications | How often does an update happen? Was a scheduled run missed or late? | Contract publishes every **15 minutes**; the 10:00 slot is still missing past its grace period. |

All three values can be true simultaneously. They are **not three names for the same metric**.

### 2.1. Latency: A Journey with Multiple Stages

For a new order record:

```text
event_at ──► source_published_at ──► ingested_at ──► transformed_at ──► available_at
occurred      source published        ingested        processed        usable by consumer
                      │<────────── ingestion ─────────►│
                      │<──────────────── end-to-end ───────────────────────►│

as_of / evaluated_at: the moment the monitor asks "how fresh is the data right now?"
```

Depending on the contract:

- **Source publication delay** = `source_published_at - event_at`: how long the source takes from event occurrence until it is ready to emit to the pipeline.
- **Ingestion latency** = `ingested_at - source_published_at`: time from source publication to system ingestion.
- **Processing latency** = `available_at - ingested_at`: interval from ingestion until data is ready at the target, potentially including queue wait, validation, transformation, and publishing.
- **Source-to-consumer latency** = `available_at - source_published_at`: end-to-end latency measured from source emission.
- **Event-to-consumer latency** = `available_at - event_at`: time from the business event until users see the data.

The last two formulas are **not equivalent** when the source buffers events before publishing. Choose timestamps based on responsibility and purpose: a pipeline may meet its SLA measured from source emission even if the source emitted late relative to event occurrence.

If `available_at < ingested_at` or `ingested_at < source_published_at`, do not treat it as “better-than-normal negative latency”: it indicates **inconsistent timestamps, clock skew, or unaligned timestamp definitions** and must be investigated.

### 2.2. Freshness: Information Age at Evaluation Time

One definition for an event-based data product:

```text
latest_visible_event_at
    = MAX(event_at of records already ready for consumers)

event_freshness_age(as_of)
    = as_of - latest_visible_event_at
```

Another definition suited for incrementally updated state tables:

```text
latest_visible_source_update_at
    = MAX(source_updated_at of published data)

state_freshness_age(as_of)
    = as_of - latest_visible_source_update_at
```

**Do not mix the two definitions:** an old event edited today has an old `event_at` but a new `source_updated_at`. If the report must reflect **the latest changes**, tracking source update time may be more appropriate; if it needs **the latest activity**, track event time.

There is another metric often mislabeled:

```text
publication_recency(as_of)
    = as_of - MAX(available_at of successful publications)
```

**Publication recency** measures when a data release last became ready, which does not by itself prove the content is fresh. A job can run and republish old data every minute, keeping `publication_recency` tiny while actual **data freshness remains poor**.

In contracts using a **finalized watermark**, watermark age may be measured instead of `MAX(event_at)`: the watermark must explicitly represent “up to where the source confirms data has been processed” with sufficient completion evidence. `MAX(timestamp)` across a few scattered records does not prove all earlier events arrived **completely**.

### 2.3. Update Frequency: Expected Cadence vs. Observed Cadence

Separate:

- **Expected cadence:** scheduled interval per contract, e.g., one batch every 15 minutes, or daily at **02:00 Vietnam time**.
- **Observed cadence:** observed gap between successful updates/publications, e.g., `success_at(n) - success_at(n-1)`.
- **Schedule adherence:** whether a scheduled slot completed **on time**.
- **Data change frequency:** how often the underlying data itself changes, **not** how often the job runs.

If every 15 minutes a batch says “no new orders,” the source schedule may still pass and the pipeline may run properly. Meanwhile **last-event age** will grow; that can be normal during quiet periods. A contract is needed to distinguish **no new events occurring** from **failing to receive data or heartbeats**.

## 3. An Example Yielding Three Different Conclusions

Consider an order source publishing every 15 minutes; all timestamps below are in **Vietnam time (UTC+07)**, normalized to instants when stored:

| Timestamp | Time | Meaning |
|---|---|---|
| `event_at` | 09:44 | Newest observable order occurred |
| `source_published_at` | 09:45 | Source published that order |
| `ingested_at` | 09:47 | Pipeline ingested the order |
| `available_at` | 09:52 | Order became ready for consumers |
| `as_of` | 10:07 | Evaluation time |
| Previous completed slots | 09:30, 09:45 | Two consecutive scheduled periods |
| Next expected slot | 10:00 | No completion yet; allowed lateness grace **5 minutes** |

Calculations:

```text
Source publication delay = 09:45 - 09:44 =  1 minute
Ingestion latency        = 09:47 - 09:45 =  2 minutes
Processing latency       = 09:52 - 09:47 =  5 minutes
Source-to-consumer       = 09:52 - 09:45 =  7 minutes
Event-to-consumer        = 09:52 - 09:44 =  8 minutes

Event freshness age      = 10:07 - 09:44 = 23 minutes
Publication recency      = 10:07 - 09:52 = 15 minutes
Observed interval between last two successful slots
                         = 09:45 - 09:30 = 15 minutes

Slot 10:00: deadline 10:05, as_of 10:07
=> incomplete, 2 minutes overdue.
```

Thus, a processing batch can have **7-minute latency** while the dataset is **23 minutes old** and **missed the 10:00 slot**. You cannot judge the timeliness of the entire pipeline from 7 minutes alone.

This metric also depends on **completeness**: if 99 events arrive on time but one critical event is completely lost, `p95` latency over the 99 events still looks great. Quality gates therefore must also verify **expected vs. received event counts, ready event counts, and time gaps**.

## 4. Measurement Contract: Exact Naming and Scope

To put metrics on a dashboard, each metric must have a contract:

| Metric Field | Illustrative Value |
|---|---|
| `metric_id` | `orders.source_to_consumer_p95_minutes` |
| Dataset and grain | One order event keyed by `(source_system, event_id)` |
| Scope | One finalized `batch_id`, source `WEB` |
| Start timestamp | `source_published_at` |
| End timestamp | First `available_at` when consumers can query it |
| Denominator | Eligible events in the finalized batch |
| Latency measurement set | Events with both timestamps present and in valid order |
| Unit | Minutes; `PERCENTILE_CONT(0.95)` over valid latencies |
| Unmeasurable cases | Missing timestamps, zero events, missing target records |
| Threshold/policy | e.g., p95 ≤ 10 minutes, no critical records lost; policy version |
| Lineage | `run_id`, `batch_id`, source, rule version, pipeline version, `as_of` |

For freshness, the contract must specify the exact **timestamp representing newest information**, whether the source is active, how heartbeat/zero-event batches are handled, and the `as_of` point. For cadence, specify **expected slots**, schedule timezone, allowed grace window, and how retries are recorded.

**Metrics should be computed on the same snapshot or finalized state.** Comparing a timestamp from an in-flight raw ingestion against a timestamp from a finalized fact table can trigger false alerts. When comparing across periods, keep the rule version constant and only aggregate groups with compatible denominators and definitions.

## 5. Time in Distributed Systems: Common Pitfalls

### 5.1. Timestamps Must Be Trustworthy Instants

In PostgreSQL, use `TIMESTAMPTZ` for instant values such as `event_at`, `source_published_at`, `ingested_at`, and `available_at`. This type stores points in time comparable across time zones; it **does not preserve the original source zone name**. When calculating a business date, specify the timezone explicitly:

```sql
SELECT
    '2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'UTC' AS utc_display,
    ('2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date_vn;
```

This order occurred at **17:30 UTC on 09/12**, yet its Vietnam business date is **10/12**. Do not use `UTC::date` when the SLA follows Vietnam dates. When scheduling in a region with **DST**, use IANA timezones and schedules that handle repeated/non-existent hours; never arbitrarily add or subtract a fixed offset.

### 5.2. Clock Skew and Multi-Host Timestamps

`source_published_at` is stamped by the source, `ingested_at` by the ingestion cluster, and `available_at` by the target system. Differing clocks or parser bugs can invert chronological order.

Symptoms to investigate:

- `ingested_at < source_published_at`; input timestamps lying in the future;
- offsets of roughly **7 hours**, **1 hour**, or exactly one day;
- p95 latency suddenly turning negative for one source;
- events with `event_at > as_of` beyond the allowed clock-skew bound.

The proper fix is to synchronize clocks, verify timezones/offsets, and exclude untrusted timestamps from latency calculations **with a dedicated metric**; never simply apply `ABS(latency)` or `GREATEST(latency,0)` to make numbers look pretty.

### 5.3. Timestamp Names Must Reflect When Things Actually Happen

`job_started_at`, `job_finished_at`, and `available_at` are not always identical. A finished job may have written files before the table committed, the catalog updated, or user caches refreshed. If the SLA promises “users can query the data,” the end timestamp must be the **true availability time**, not merely `job_finished_at`. Keep definitions consistent across runs.

## 6. PostgreSQL: Measuring Event Latency

Suppose an orders pipeline has two tables with managed grain:

```text
raw_order_events(
    batch_id TEXT,
    source_system TEXT,
    event_id TEXT,
    event_at TIMESTAMPTZ,
    source_updated_at TIMESTAMPTZ,
    source_published_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)

published_order_events(
    batch_id TEXT,
    source_system TEXT,
    event_id TEXT,
    available_at TIMESTAMPTZ
)
```

**Lesson assumption:** each `(batch_id, source_system, event_id)` tuple is unique in both tables; a finalized source event must appear once at the target, unless rejected under explicit evidence/rules. To compute latency on the same record, both tables must share the **same namespace, batch, and ID**. Verify uniqueness and reconcile keys before using the JOIN below; otherwise, a one-to-many JOIN will distort p95.

### 6.1. Separating Ingestion, Publication, and Missing Target Records

```sql
-- PostgreSQL 15+. $1 = finalized batch_id.
WITH scoped AS (
    SELECT
        r.source_system, r.event_id,
        r.event_at, r.source_published_at,
        r.ingested_at, p.available_at,
        EXTRACT(EPOCH FROM (
            r.ingested_at - r.source_published_at
        )) / 60.0 AS ingestion_minutes,
        EXTRACT(EPOCH FROM (
            p.available_at - r.ingested_at
        )) / 60.0 AS processing_minutes,
        EXTRACT(EPOCH FROM (
            p.available_at - r.source_published_at
        )) / 60.0 AS end_to_end_minutes
    FROM raw_order_events AS r
    LEFT JOIN published_order_events AS p
      ON p.batch_id = r.batch_id
     AND p.source_system = r.source_system
     AND p.event_id = r.event_id
    WHERE r.batch_id = $1
)
SELECT
    source_system,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE available_at IS NULL
    ) AS not_available_rows,
    COUNT(*) FILTER (
        WHERE source_published_at IS NULL
           OR ingested_at IS NULL
           OR available_at IS NULL
    ) AS not_fully_measurable_rows,
    COUNT(*) FILTER (
        WHERE ingestion_minutes < 0
           OR processing_minutes < 0
    ) AS invalid_order_timestamps,
    COUNT(*) FILTER (
        WHERE ingestion_minutes >= 0
          AND processing_minutes >= 0
          AND end_to_end_minutes <= 10
    ) AS on_time_rows_with_valid_times,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ingestion_minutes >= 0
              AND processing_minutes >= 0
              AND end_to_end_minutes <= 10
        ) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_coverage_pct_of_source_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY end_to_end_minutes
    ) FILTER (
        WHERE ingestion_minutes >= 0
          AND processing_minutes >= 0
          AND end_to_end_minutes >= 0
    ) AS p95_end_to_end_minutes
FROM scoped
GROUP BY source_system
ORDER BY source_system;
```

Interpretation:

- `p95_end_to_end_minutes` uses **records with complete, properly ordered timestamps**. It cannot measure events not yet at the target; always publish `not_available_rows` and `not_fully_measurable_rows` alongside p95.
- `on_time_coverage_pct_of_source_rows` has **all source events in the batch as its denominator**. Rows whose timing cannot be determined are not counted as on time; this is the **rate with proof of timely arrival**, not automatically the “SLA breach rate” if `UNKNOWN` rows remain. For unfinalized batches, wait until conditions allow concluding an SLA miss.
- `invalid_order_timestamps` counts out-of-order cases; they must be surfaced as a separate error. Never drop them from all metrics and pass silently.
- If there are zero source events, p95 is `NULL`. A **valid empty batch** must be proven via manifest/heartbeat; do not treat `NULL` as `p95 = 0`.

The **10-minute** threshold is illustrative only. In production, store thresholds and policy versions in a config table. If a source has its own SLA, compute per source rather than mixing latencies across differing commitment levels.

### 6.2. Late Rate Among Measurable Events

To analyze root causes without conflating them with coverage:

```sql
WITH timings AS (
    SELECT
        r.source_system,
        r.source_published_at,
        r.ingested_at,
        p.available_at
    FROM raw_order_events AS r
    LEFT JOIN published_order_events AS p
      ON p.batch_id = r.batch_id
     AND p.source_system = r.source_system
     AND p.event_id = r.event_id
    WHERE r.batch_id = $1
)
SELECT
    source_system,
    COUNT(*) FILTER (
        WHERE source_published_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND available_at IS NOT NULL
          AND source_published_at <= ingested_at
          AND ingested_at <= available_at
    ) AS assessable_rows,
    COUNT(*) FILTER (
        WHERE source_published_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND available_at IS NOT NULL
          AND source_published_at <= ingested_at
          AND ingested_at <= available_at
          AND available_at - source_published_at
              > INTERVAL '10 minutes'
    ) AS late_assessable_rows
FROM timings
GROUP BY source_system;
```

You can compute `100 × late_assessable_rows / assessable_rows` after confirming `assessable_rows > 0`, but that metric describes only **the measurable subset**. If 500 records are still missing from the fact table, the late rate of published records **does not represent all expected data**.

### 6.3. Checking for Completely Lost Data, Not Just Delays

```sql
-- Events in raw that have no target record:
SELECT
    r.source_system,
    COUNT(*) AS missing_published_events
FROM raw_order_events AS r
LEFT JOIN published_order_events AS p
  ON p.batch_id = r.batch_id
 AND p.source_system = r.source_system
 AND p.event_id = r.event_id
WHERE r.batch_id = $1
  AND p.event_id IS NULL
GROUP BY r.source_system;
```

This query checks the **raw → target** direction. If data was lost **before raw**, also reconcile against the source manifest/event count; if target rows exist without raw counterparts, run a **target → raw** anti-join. If the pipeline intentionally quarantines records, clearly separate accepted/rejected sets and enforce publication invariants only on the accepted set per contract.

## 7. PostgreSQL: Computing Freshness at a Fixed Point in Time

For a dashboard, avoid calling `NOW()` across different queries when building a single reconciled report. Pass the same `as_of` parameter to every measurement, e.g., `$1::TIMESTAMPTZ`, and persist that timestamp alongside the metric.

Assume `source_contract(source_system, freshness_sla, expected_cadence)` lists **every mandatory source**. If you simply `GROUP BY` on received data tables, a source that **completely vanished** will disappear from the dashboard.

```sql
-- $1 = as_of, fixed evaluation timestamp.
WITH visible AS (
    SELECT
        r.source_system,
        MAX(r.event_at) AS latest_visible_event_at,
        MAX(r.source_updated_at) AS latest_visible_update_at,
        MAX(p.available_at) AS last_available_at
    FROM published_order_events AS p
    JOIN raw_order_events AS r
      ON r.batch_id = p.batch_id
     AND r.source_system = p.source_system
     AND r.event_id = p.event_id
    WHERE p.available_at <= $1::TIMESTAMPTZ
    GROUP BY r.source_system
)
SELECT
    c.source_system,
    v.latest_visible_event_at,
    v.latest_visible_update_at,
    v.last_available_at,
    EXTRACT(EPOCH FROM (
        $1::TIMESTAMPTZ - v.latest_visible_event_at
    )) / 60.0 AS event_freshness_minutes,
    EXTRACT(EPOCH FROM (
        $1::TIMESTAMPTZ - v.latest_visible_update_at
    )) / 60.0 AS state_freshness_minutes,
    EXTRACT(EPOCH FROM (
        $1::TIMESTAMPTZ - v.last_available_at
    )) / 60.0 AS publication_recency_minutes,
    c.freshness_sla,
    c.expected_cadence
FROM source_contract AS c
LEFT JOIN visible AS v
  ON v.source_system = c.source_system
ORDER BY c.source_system;
```

Keep in mind:

1. `MAX(event_at)` and `MAX(source_updated_at)` are **two different measurements**. A newly occurred event and a newly edited old record serve two different consumption needs.
2. `last_available_at` reflects the newest target data time among existing rows. To verify **valid empty batches**, also consult the run schedule ledger or heartbeats; this query alone cannot see a successful run that produced no new events.
3. If no visible data exists yet from a source, the freshness values are **`NULL`**. Label this `NO_VISIBLE_DATA/UNKNOWN`, never 0 minutes.
4. If source timestamps lie in the future relative to `as_of`, `freshness_minutes` can be negative. Investigate clock skew/parsing instead of applying `ABS` or clamping to 0.
5. For a snapshot **known to be complete up to watermark W**, watermark age (`as_of - W`) may provide a stronger guarantee than `MAX(event_at)`; however, prove that the watermark is a completion milestone rather than a merely observed maximum timestamp.

**Key question:** does the dataset update even when no new events occur? For example, a balance table updated after adjusting an old transaction has a new `source_updated_at`, while the transaction’s `event_at` remains old. Users need to know whether to evaluate by “newest event” or “balance state reflecting latest update.”

## 8. PostgreSQL: Measuring Cadence and Missed Slots

### 8.1. Schedules Must Include Slots That Have Not Yet Succeeded

To detect missed runs, we need the **expected** list, not only succeeded runs. Suppose:

```text
expected_source_slots(
    source_system TEXT,
    scheduled_for TIMESTAMPTZ,
    PRIMARY KEY (source_system, scheduled_for)
)

source_delivery_attempts(
    run_id TEXT,
    source_system TEXT,
    scheduled_for TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    status TEXT              -- SUCCESS / FAILED / ...
)
```

Each slot may retry multiple times. The query picks the **first `SUCCESS`** per slot and considers only successes that **occurred before or at `as_of`**:

```sql
-- $1 = as_of, comparison timestamp.
WITH successes AS (
    SELECT
        source_system,
        scheduled_for,
        MIN(completed_at) AS first_success_at
    FROM source_delivery_attempts
    WHERE status = 'SUCCESS'
      AND completed_at IS NOT NULL
      AND completed_at <= $1::TIMESTAMPTZ
    GROUP BY source_system, scheduled_for
)
SELECT
    s.source_system,
    s.scheduled_for,
    a.first_success_at,
    CASE
        WHEN a.first_success_at IS NOT NULL
         AND a.first_success_at
             <= s.scheduled_for + INTERVAL '5 minutes'
            THEN 'ON_TIME'
        WHEN a.first_success_at IS NOT NULL
            THEN 'LATE'
        WHEN $1::TIMESTAMPTZ
             < s.scheduled_for + INTERVAL '5 minutes'
            THEN 'PENDING'
        ELSE 'MISSED'
    END AS slot_status
FROM expected_source_slots AS s
LEFT JOIN successes AS a
  ON a.source_system = s.source_system
 AND a.scheduled_for = s.scheduled_for
WHERE s.scheduled_for <= $1::TIMESTAMPTZ
ORDER BY s.source_system, s.scheduled_for;
```

**Distinguishing statuses:**

- `ON_TIME`: slot has a success no later than `scheduled_for + grace`.
- `LATE`: slot succeeded, but past the allowed threshold.
- `PENDING`: no success yet, but **still within the allowed grace window**.
- `MISSED`: no success yet and **overdue** at `as_of`.

With as-of **10:07**, slot **10:00**, grace **5 minutes**, and no SUCCESS: the status is **MISSED**. At as-of **10:03**, the status is **PENDING**. If the slot subsequently succeeds at **10:09**, newer reports move it to **LATE**; **do not erase the evidence** that at 10:07 it was in breach of expectations.

Completeness of `expected_source_slots` itself must also be checked: if the 10:00 slot was never generated, the missing SUCCESS will go undetected. Store schedule versions, holidays, maintenance windows, and schedule time zones.

### 8.2. Intervals Between Successful Updates

```sql
WITH first_success_per_slot AS (
    SELECT
        source_system,
        scheduled_for,
        MIN(completed_at) AS success_at
    FROM source_delivery_attempts
    WHERE status = 'SUCCESS'
      AND completed_at IS NOT NULL
      AND completed_at <= $1::TIMESTAMPTZ
    GROUP BY source_system, scheduled_for
),
observed AS (
    SELECT
        source_system, scheduled_for, success_at,
        LAG(success_at) OVER (
            PARTITION BY source_system
            ORDER BY success_at, scheduled_for
        ) AS previous_success_at
    FROM first_success_per_slot
)
SELECT
    source_system, scheduled_for, success_at,
    EXTRACT(EPOCH FROM (
        success_at - previous_success_at
    )) / 60.0 AS minutes_since_previous_success
FROM observed
ORDER BY source_system, success_at;
```

The interval between two successes may differ from **expected cadence** due to delays, retries, backfills, or catch-up runs across multiple slots. Observing `15 minutes` between two successes **does not prove no slot was skipped**; combine this with the expected slot list in Section 8.1.

For a schedule running at **02:00 daily in an IANA zone with DST**, not every interval between runs is exactly 24 UTC hours. Verify **slots against the approved local schedule** rather than comparing every `Duration` against a fixed 24 hours.

### 8.3. Frequency, Technical Success, and Fresh Content

`status = SUCCESS` may only mean the scheduler or ETL job exited; you must still verify that **outputs were actually published**, checkpoints advanced, and manifests closed. A `SUCCESS` run with 0 events may be valid if the source has proof that **no transactions occurred**; it could also be a swallowed connection error falsely reporting success.

Therefore, never equate:

```text
job_success_count
  ≠ completed_publication_count
  ≠ number_of_batches_with_new_business_events
  ≠ amount_of_business_data_updated
```

A cadence metric should track `scheduled_slots`, `on_time_slots`, `late_slots`, `missed_slots`, `pending_slots`, and `unknown_slots` when evidence is missing. Do not count `PENDING` slots as missed. If a source batch is validly empty, require a manifest/heartbeat with `is_closed` or equivalent proof.

## 9. A Complete Quality Gate for Timeliness

Every data consumer needs a **purpose of use** and corresponding release criteria. A quality gate might evaluate:

| Condition | Illustrative Metric | Why Needed |
|---|---|---|
| Pipeline runs timely from source to consumer | `p95_source_to_consumer_minutes ≤ 10` | Bounds latency of records reaching target |
| Data is fresh enough at consumption time | `event_freshness_minutes ≤ 15` | Supports near-real-time decisions |
| Publication rhythm is maintained | No `MISSED` slots during required hours | Prevents silent pipelines |
| Data has sufficient evidence | `not_fully_measurable_rows = 0` | Prevents hiding `NULL` timestamps/time errors |
| Record conservation | Every accepted event has exactly one target record | Prevents good latency from masking lost orders |
| Keys and values are correct | Unique key/amount reconciliation passes | Prevents reporting “timely” when output is duplicated/wrong |
| Backfills are tagged separately | Versioned `run_mode`, window, watermark | Prevents mixing historical data into new-order SLAs |

**Thresholds above are illustrative** and must be approved by data owners and consumers. A payment system may require low latency and zero loss of critical records; a daily analytics report may tolerate hours of delay but require complete data for the previous day.

### 9.1. PASS, WARN, BLOCK, and UNKNOWN

- **PASS:** all mandatory conditions pass, metrics are verifiable, and the snapshot/batch is finalized.
- **WARN:** abnormal slowdown or cadence dip not yet exceeding blocking thresholds; allowed to proceed with a quality tag per policy.
- **BLOCK:** mandatory SLA breached, critical records missing, data too stale, or missed slots impacting decisions per contract.
- **UNKNOWN/NOT_MEASURED:** missing time source, missing manifest, unexpectedly empty dataset, or cutoff not yet reached. Never turn `UNKNOWN` into `PASS`.

With a dashboard freshness threshold of `≤15 minutes`, the example in Section 3 is **23 minutes old**, thus **failing freshness** despite a 7-minute source→consumer latency. If the schedule requires the 10:00 slot to finish before 10:05, that slot is also **MISSED** at 10:07.

**Important point:** a single composite number like “quality score 98%” does not tell you whether the remaining 2% is late updates, monetary errors, negative timestamps, or a missing day of data. Keep each gate independent and state the reason.

## 10. Java 17+: Distinguishing Event Timing, Freshness, and Slots

The following Java snippet uses `java.time` to check a record, a visible watermark, and a slot. Never call `System.currentTimeMillis()` in multiple places; pass **a single fixed `Instant asOf`** so evaluations are reproducible:

```java
import java.time.Duration;
import java.time.Instant;

public final class TimelinessRules {
    public enum State {
        PASS, LATE, PENDING, MISSED, INVALID_TIME, UNKNOWN
    }

    public record EventTimes(
        Instant eventAt,
        Instant sourcePublishedAt,
        Instant ingestedAt,
        Instant availableAt
    ) {}

    public record LatencyResult(
        State state,
        Duration ingestionLatency,
        Duration processingLatency,
        Duration endToEndLatency
    ) {}

    public static LatencyResult evaluateLatency(
            EventTimes t, Duration maxEndToEnd) {

        if (t == null || maxEndToEnd == null
                || maxEndToEnd.isNegative())
            throw new IllegalArgumentException("Invalid contract");

        if (t.sourcePublishedAt() == null
                || t.ingestedAt() == null
                || t.availableAt() == null) {
            return new LatencyResult(
                State.UNKNOWN, null, null, null
            );
        }
        if (t.ingestedAt().isBefore(t.sourcePublishedAt())
                || t.availableAt().isBefore(t.ingestedAt())) {
            return new LatencyResult(
                State.INVALID_TIME, null, null, null
            );
        }

        Duration ingestion = Duration.between(
            t.sourcePublishedAt(), t.ingestedAt()
        );
        Duration processing = Duration.between(
            t.ingestedAt(), t.availableAt()
        );
        Duration endToEnd = Duration.between(
            t.sourcePublishedAt(), t.availableAt()
        );
        return new LatencyResult(
            endToEnd.compareTo(maxEndToEnd) <= 0
                ? State.PASS : State.LATE,
            ingestion, processing, endToEnd
        );
    }

    // Age of the newest visible BUSINESS event, not job recency.
    public static Duration eventAge(
            Instant latestVisibleEventAt, Instant asOf) {

        if (asOf == null)
            throw new IllegalArgumentException("Missing asOf");
        if (latestVisibleEventAt == null)
            return null; // UNKNOWN/NO_VISIBLE_DATA
        if (latestVisibleEventAt.isAfter(asOf))
            throw new IllegalArgumentException("Future event time");
        return Duration.between(latestVisibleEventAt, asOf);
    }

    // One expected delivery slot with allowed grace.
    public static State evaluateSlot(
            Instant scheduledFor,
            Instant firstSuccessfulCompletion,
            Instant asOf,
            Duration grace) {

        if (scheduledFor == null || asOf == null
                || grace == null || grace.isNegative())
            throw new IllegalArgumentException("Invalid schedule");

        Instant deadline = scheduledFor.plus(grace);
        if (firstSuccessfulCompletion != null
                && !firstSuccessfulCompletion.isAfter(asOf)) {
            return firstSuccessfulCompletion.isAfter(deadline)
                ? State.LATE : State.PASS;
        }
        return asOf.isBefore(deadline)
            ? State.PENDING : State.MISSED;
    }

    public static void main(String[] args) {
        // Define timestamps in ISO-8601, converted to UTC.
        Instant event = Instant.parse("2026-12-10T02:44:00Z");
        Instant sourcePublish =
            Instant.parse("2026-12-10T02:45:00Z");
        Instant ingest =
            Instant.parse("2026-12-10T02:47:00Z");
        Instant available =
            Instant.parse("2026-12-10T02:52:00Z");
        Instant asOf =
            Instant.parse("2026-12-10T03:07:00Z");

        System.out.println(evaluateLatency(
            new EventTimes(event, sourcePublish, ingest, available),
            Duration.ofMinutes(10)
        ).endToEndLatency()); // PT7M

        System.out.println(eventAge(event, asOf)); // PT23M

        Instant slot1000 =
            Instant.parse("2026-12-10T03:00:00Z");
        System.out.println(evaluateSlot(
            slot1000, null, asOf, Duration.ofMinutes(5)
        )); // MISSED
    }
}
```

**Implementation notes:**

- `evaluateLatency` checks order among source publish, ingest, and availability; `eventAt` is retained to measure **event-to-consumer** separately when required by a timestamp contract.
- `eventAge` throws an error when the watermark lies in the future; in production systems you may return an `INVALID_TIME` status instead of an exception and log the reason.
- `evaluateSlot` evaluates only the slot and its first SUCCESS; you must **select the right completion for the same slot** from retry history, matching snapshot and run mode. If a source changes its schedule, apply the versioned, effective schedule.
- Do not use Java `LocalDateTime` to infer an instant without an offset/zone; for schedules in DST zones, clarify gaps/folds. Example timestamps intentionally use `Instant`.
- Evaluating latency on a single record **does not replace** p95 statistics, dataset-wide freshness, manifests, or record conservation gates.

## 11. Distinguishing Timeliness of New Data vs. Backfills

An event created a year ago might be reloaded today to repair historical data. Using `available_at - event_at` yields nearly **one year** of lag, yet that is **not automatically an operational failure** if the run is a planned `BACKFILL`.

Maintain separate contracts:

| Run Mode | Appropriate Start Timestamp | What Is Measured? |
|---|---|---|
| `NORMAL` new-order stream | `event_at` or `source_published_at` per SLA | Do new orders reach consumers in time? |
| `CDC` state updates | `source_updated_at` / change publication time | How long does a new update take to reach target? |
| `BACKFILL` | `backfill_requested_at`, `source_extract_ready_at`, or `run_started_at` | Did the historical reload finish within the approved window? |
| `REPLAY` after incident | Replay timestamp and target stabilization time | Timely data recovery; original incident still preserved |
| Periodic snapshot | `scheduled_for`/`source_cutoff_at` and `available_at` | Is the snapshot complete and published on schedule? |

Do not mix `NORMAL` and `BACKFILL` latencies directly into the same p95: a few historical records can skew metrics badly even when the pipeline is healthy; conversely, excluding backfills entirely from reports without stating scope can hide slow historical recovery.

**Late-arriving events** must also be distinguished from historical backfills: an event that occurred earlier but was only sent by the source today may be late from a business perspective even if ingestion latency is just a few seconds. Store both **event-to-consumer** and **source-to-consumer** latencies, with clear policies on allowed lateness and watermarks.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `NOW() - last_job_run_at` data freshness | A job can reprocess old data while the metric stays green | Measure latest visible event/source update or finalized watermark |
| Computing latency only on events that reached target | Lost records never appear in p95 | Publish unmeasurable counts, manifest and source→target reconciliations |
| Using `event_at` for old backfills | p95 spikes massively even when the run is on schedule | Separate run modes and time contracts |
| Manually adding/subtracting 7 hours for all time zones | DST, local schedules, and zone changes break timestamps | Use `TIMESTAMPTZ`, `Instant`, IANA timezones |
| Using `ABS` on negative latency | Hides clock, timezone, or step-order bugs | Tag `INVALID_TIME` and investigate |
| Treating a 0-row batch as error-free | Could be total source loss or a valid empty batch | Check manifest/heartbeat and finalized state |
| Relying on success logs without expected slots | A skipped schedule run becomes invisible | Build expected schedule, evaluate `PENDING/LATE/MISSED` |
| Comparing sources with different SLAs in one p95 | Masks high-risk sources or creates false alerts | Group by source, consumer, SLA version, and run mode |
| Computing cadence from event rows | Burst/high-volume sources distort “update cadence” | Measure from finalized publications/slots, not row counts |
| Treating job completion time as data usability time | Caches, transactions/catalogs may not be ready yet | Measure `available_at` per the consumer contract |

## 13. Monitoring and Resolving Timeliness Incidents

An operational dashboard should store a **fixed evaluation time `as_of`** and metrics broken down by `source_system`, dataset, date/partition, `run_mode`, `rule_version`, and `pipeline_version`:

- `ingestion_latency_p50/p95`, `processing_latency_p95`, `source_to_consumer_latency_p95`;
- `latest_visible_event_at`, `latest_visible_update_at`, `event_freshness_age`, `state_freshness_age`, `publication_recency`;
- `expected_slots`, `on_time_slots`, `late_slots`, `missed_slots`, and `pending_slots`;
- `not_available_rows`, `missing_timestamp_rows`, `invalid_order_timestamps`, `source_to_target_key_mismatch`;
- last successful checkpoint time, watermark, `source_manifest_status`, and quarantined row count;
- threshold policy and `PASS/WARN/BLOCK/UNKNOWN` decision.

An investigation workflow might look like:

1. **Confirm the exact metric:** latency from which mark? Event freshness or source-update freshness? Cadence for which slot? At what `as_of`?
2. **Locate the delay source:** source not yet emitted, network/queue backlog, slow ingestion, expensive transform, delayed publish/catalog/cache, or missing scheduler slot?
3. **Check evidence:** manifest, source row count, lineage keys, retry state, watermark, timezone/offset, and clock sync.
4. **Scope affected consumers:** which data is stale, which reports or decisions depend on it, and the risk of continuing publication.
5. **Act per policy:** block overly stale outputs, alert consumers, quarantine untrusted timestamps, fix source/scheduler, or run idempotent replay.
6. **Reconcile after fix:** verify key sets, row counts, monetary/status accuracy, new readiness time, recovered slots, and data age at the new evaluation time.
7. **Prevent recurrence:** add missing-slot monitoring, per-source SLAs, p95/freshness/cadence anomaly alerts, and incident runbooks.

**Never delete alert history** after a retry succeeds. A slot missed at 10:07 that recovers at 10:09 must record both events: the deadline breach at inspection time and the recovery time. This is essential for assessing real service reliability.

## 14. Practice Exercise with Answers

An order system must update on a schedule **every 15 minutes**. At **10:07 on 10/12/2026 (Vietnam time)**, the system has a newest visible record with:

| Timestamp | Time (UTC+07) |
|---|---|
| `event_at` | 09:44 |
| `source_published_at` | 09:45 |
| `ingested_at` | 09:47 |
| `available_at` | 09:52 |
| `as_of` | 10:07 |

The two most recent completed slots are **09:30** and **09:45**; the **10:00** slot has no SUCCESS yet. The contract allows slots to finish within **5 minutes** after their scheduled time. The dashboard requires **event freshness of at most 15 minutes** and **p95 source-to-consumer latency of at most 10 minutes**. Assume enough data exists to measure latency for this record, but batch-wide p95 is not yet available.

**Questions:**

1. Compute source publication delay, ingestion latency, processing latency, source-to-consumer latency, and event-to-consumer latency for this record.
2. Compute event freshness age and publication recency at 10:07. Why do the two numbers differ?
3. What is the status of the 10:00 slot at 10:03 and at 10:07 if there is still no SUCCESS?
4. Is a 7-minute source-to-consumer latency sufficient to prove **batch p95 meets 10 minutes**? Is it sufficient to prove freshness meets 15 minutes?
5. A batch has 100 source events, only 95 of which appear at the target. All 95 arrive within 5 minutes. What rate should be reported alongside p95 so missing records are not masked?
6. If the source has no new orders but provides a finalized manifest and timely heartbeat every 15 minutes, how should high event age and cadence be interpreted?
7. An order from 2024 is reloaded in a `BACKFILL` job in December 2026. Which metrics should evaluate this job, and why should event-to-consumer latency from the new-order SLA not be used?

### Reference Answers

1. `source_published_at - event_at = 1 minute`; `ingested_at - source_published_at = 2 minutes`; `available_at - ingested_at = 5 minutes`; `available_at - source_published_at = 7 minutes`; `available_at - event_at = 8 minutes`.
2. Event freshness = `10:07 - 09:44 = 23 minutes`. Publication recency = `10:07 - 09:52 = 15 minutes`. One measures the age of the newest event; the other measures time since publication and does not prove content is fresh.
3. At **10:03**, before the 10:05 deadline, it is `PENDING`. At **10:07**, 2 minutes past deadline, it is `MISSED`. If it succeeds at 10:09, the status at the new as-of is `LATE`; the alert emitted at 10:07 remains historical evidence.
4. **No.** One record taking 7 minutes does not prove batch p95. And event freshness is **23 minutes > 15 minutes**, failing the freshness threshold in the example.
5. Report **95/100 = 95% of source events present at target**, or **5 events not yet published**; also reconcile keys, quarantine, and finalization state. The p95 latency of the 95 arrived events reveals nothing about the 5 lost or delayed events.
6. **Heartbeat/batch completion cadence** may still be on track, while an old `latest event_at` is expected if the source genuinely generated no new orders. A manifest and consumer definition are needed to distinguish *no events* from *no updates received*; never mark freshness PASS automatically.
7. Evaluate by **backfill request time, extract readiness time, completion, and publication**, plus completeness/accuracy checks on historical records. Event-to-consumer latency measured from 2024 will be huge without indicating that the backfill job ran slowly in December 2026.

## 15. Takeaways

**Latency** measures travel time across defined pipeline stages; **freshness** measures the age of information users have at a given `as_of`; **update frequency** measures publication schedule/rhythm and missed slots. To control **timeliness** effectively, declare exact timestamps, timezones, grain, batch, and consumer; separate **new events** from **successful runs**, **arrived records** from **missing records**, and **NORMAL** from **BACKFILL**; and monitor **latency + freshness + cadence + completeness** with SQL/Java and versioned quality gates. Only when measurements have clear provenance and scope do they help detect and fix incidents rather than creating a false sense of security.
