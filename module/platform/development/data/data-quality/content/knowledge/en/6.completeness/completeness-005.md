# Measuring Coverage Across Time, Sources, and Entity Groups

## Learning Objectives

After this lesson, you can:

1. Distinguish **source-to-target event/record coverage** from **field value completeness within received columns**.
2. Define the **expected dataset, event key, numerator, denominator, observation cutoff**, and period-closing conditions before computing coverage rates.
3. Measure coverage across **occurrence time**, **source systems**, and **entity groups**, including intersections across these dimensions.
4. Distinguish **arrived by cutoff**, **arrived on time**, and **available to consumers**; explain how late arrivals, replays, and backfills change results.
5. Reconcile against manifests using **PostgreSQL**, grouping data without dropping missing records and handling duplicate keys.
6. Use **Java 17** to aggregate results by source, group, and date; establish controls, alerts, and missing-data investigation workflows.

## 1. What Is Coverage and Why Measure It?

In the **DATA_QUALITY** module, data quality is evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Within **completeness**, two questions are easily confused:

- **Field completeness:** among existing rows, does a required field like `customer_id` have a value?
- **Dataset completeness / coverage:** among entities or events that **should exist**, how many are actually present at the target layer needed for consumption?

For example, a source system emits **10,000 distinct transaction events**, yet the target warehouse receives only **9,800 events**. If all 9,800 received rows contain `customer_id`, you have:

- `customer_id` completeness **among received rows**: **9,800/9,800 = 100%**.
- **Source–target** event coverage: **9,800/10,000 = 98%**.

The 100% figure does not negate the 200 missing events. Conversely, all 10,000 events could arrive while some rows still lack required attributes. The two metrics must be reported separately.

**Coverage is meaningful only with a reliable expected set.** Using target row count as both numerator and denominator creates a false 100% rate; records that never reached the target cannot appear in counts computed from the target alone.

### 1.1. Common Types of Coverage

| Type | Expected Unit | Illustration | What to Verify |
|---|---|---|---|
| **Source–target event** | `event_id` of source event | 990/1,000 events present in raw zone | Complete source manifest, right key, clear cutoff |
| **Business entity** | `customer_id`, `order_id`, or `payment_id` | 490/500 customers in sync scope | List of currently active entities |
| **Report/partition** | Closed date, batch, or record set | 29/30 partitions published completely | Expected schedule and partition-closing condition |
| **Attribute** | Rows required to hold a field | 970/1,000 PAID orders have `paid_at` | Applicability condition and sync deadline |
| **Entity group** | Expected IDs per channel, segment, or source | 95% of VIP customers from POS arrived | Group labeled from source so missing IDs retain their group |

In this lesson, the primary metric is **coverage of expected event IDs from source to target**, broken down by time, source, and entity group. Other forms follow the same principles, though **keys and expected sets** may differ.

## 2. Measurement Contract: Conditions for Auditable Numbers

Let:

- \(E\): set of **expected** event keys from an authoritative source within the measured scope.
- \(R_t\): set of event keys ingested at target **no later than observation time \(t\)**.
- \(E_g\): subset of \(E\) belonging to group \(g\).

When \(|E_g| > 0\):

\[
\operatorname{Coverage}(g,t)
= \frac{|E_g \cap R_t|}{|E_g|}\times100\%.
\]

Remaining missing events at time \(t\):

\[
\operatorname{Missing}(g,t)
= |E_g| - |E_g \cap R_t|.
\]

These sets contain **distinct logical keys**. An event replayed twice still contributes only one unit to the numerator; excess rows from replay must be measured under **uniqueness**.

### 2.1. Required Disclosures

| Attribute | Configuration Example | Impact if Missing |
|---|---|---|
| **Intended use** | End-of-day payment reconciliation report | Cannot judge what level of coverage is sufficient |
| **Expected source** | Finalized event manifest from payment system | Cannot detect events that failed to arrive at target |
| **Grain and key** | Pair `(source_system, event_id)` | Cross-source ID collisions cause miscounting |
| **Eligible set** | Events on Dec 09 by event time, cancellations excluded per approved contract | Denominator shifts depending on who measures |
| **Observation time** | `2026-12-10 02:00:00+07` | Hard to reconcile results across runs |
| **Target layer** | Raw zone, normalized table, or dashboard | Present in raw does not mean published to report |
| **Time axis** | `Asia/Ho_Chi_Minh` business date from `event_at` | Midnight boundary events fall into wrong period |
| **Grouping** | `source_system`, `customer_segment` from manifest | Missing events have no group for aggregation |
| **Late-arrival policy** | Open period, provisional cutoff, closed after reconciliation | Falsely labels unarrived pending data as "lost" |
| **Unit and metric version** | `coverage_pct`, rule version 1 | Cannot explain metric shifts over time |

If a manifest is still being emitted, separate **unfinalized / provisional periods** from **periods with fully confirmed expected lists**. Insufficient evidence does not equal passing at 100% or permanent failure.

### 2.2. Composite Keys to Prevent Cross-System Collisions

Never assume `event_id = '123'` is unique across all sources. Both `POS` and `WEB` can emit ID `123` for **two distinct events**. If a source defines IDs as unique only per day, the key may need `business_date`; if IDs are immutable for life within each source, `(source_system, event_id)` suffices.

**Follow the source's exact key contract**—do not add or drop key components just to raise metrics. The examples below assume `(source_system, event_id)` is the stable unique key of a logical event.

## 3. Measuring Across Time: Event Time, Cutoff, and Period Progress

### 3.1. Three Distinct Questions

An event occurs at **23:58 on 2026-12-09**, arrives at target at **00:22 on 2026-12-10**, and is published to the dashboard at **00:28 on 2026-12-10**, all in Vietnam time.

| Question | Conclusion in Example |
|---|---|
| Which **business date** does the event belong to? | **Dec 09**, if date is defined by `event_at` |
| Had the event **arrived at target by 00:15**? | **No**, because `ingested_at` is 00:22 |
| Had the event **arrived at target by 00:30**? | **Yes**, if target receipt is reliable evidence |
| Did it **arrive within 15 minutes** of event time? | **No**, because ingest lag = 24 minutes |
| Was it **ready for consumers at 00:25**? | **No**, if `published_at` is 00:28 |

Therefore, separate these metrics:

- **Coverage at cutoff:** did the expected ID appear at a defined layer before \(t\)?
- **Timely delivery:** was the expected ID first received **within the SLA/SLO window**?
- **Publication coverage:** was the expected ID actually present in the consumer-facing data product before \(t\)?
- **Freshness:** up to what event timestamp/watermark does published data reflect?

Coverage measured at 00:30 may look better than at 00:15; that **does not erase the timeliness breach** that occurred.

### 3.2. Time Windows and Boundaries

Group by half-open intervals **[start, end)**, such as:

- `[09:00,09:15)`: includes exactly 09:00, excludes 09:15.
- `[09:15,09:30)`: includes 09:15.

For "coverage by occurrence hour", assign hours by source **event time**. Grouping by target `ingested_at` leaves unarrived events without an hour and outside the denominator. That yields **hourly ingestion volume**, not coverage of events occurring in that hour.

When a period crosses midnight, standardize **timezone and business date**. PostgreSQL `timestamptz` represents an absolute instant; date rendering depends on session timezone. For Vietnam business dates, use `(event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` or a source-assigned, consistency-checked `business_date` field.

### 3.3. OPEN, PROVISIONAL, and FINAL States

Hourly/daily metrics must indicate whether updates are still expected:

1. **OPEN:** source is still emitting events or expected list is incomplete. Report progress and preliminary alerts only.
2. **PROVISIONAL:** source provided a snapshot expected list, but late-arrival/reconciliation window has not closed. State `as_of` clearly.
3. **FINAL:** manifest verified, period-close cutoff passed, required checks executed. Persist results alongside snapshot and rule version.
4. **CORRECTED:** backfill or post-final correction occurred; create a new result version and keep revision history.

**A watermark is not independent proof that no events are missing.** A watermark signals event-time progress per source/framework mechanics; combine it with manifests, heartbeats, or expected counts to conclude completeness.

### 3.4. No Data: 0% or Lack of Basis?

For a group/hour whose manifest is **finalized confirming zero expected events**, the denominator is 0. Then:

- `coverage_pct` should be **NULL / NOT_APPLICABLE / NO_EXPECTED_DATA** per contract.
- If the business schedule mandates **at least one event**, having zero source IDs is a **separate heartbeat/volume control**, never report "100% coverage".
- If it is unknown whether the source emitted events, status is **UNKNOWN / SOURCE_NOT_FINAL**.

An empty cell on a time chart should not default to green or red without knowing source status.

## 4. Measuring by Source System: Catching Incidents Masked by Overall Averages

Split the expected set by source: `POS`, `WEB`, `MOBILE`, `PARTNER`. For each source \(s\):

\[
Coverage_s = \frac{\text{expected IDs from source s arrived at target}}
{\text{expected IDs from source s}}.
\]

Suppose on day D:

| Source | Expected IDs | Received | Missing | Coverage |
|---|---:|---:|---:|---:|
| POS | 9,900 | 9,890 | 10 | **99.90%** |
| PARTNER | 100 | 80 | 20 | **80.00%** |
| **Overall** | **10,000** | **9,970** | **30** | **99.70%** |

Overall hits 99.7%, yet PARTNER is missing **20%**. If PARTNER carries high-value transactions, a high overall rate hides a severe incident.

### 4.1. Volume-Weighted vs. Unweighted Average

System-wide event coverage is:

\[
Coverage_{\text{all}} =
\frac{\sum_s \text{arrived}_s}{\sum_s \text{expected}_s}
= \sum_s \frac{N_s}{N}Coverage_s.
\]

Do not average 99.90% and 80.00% directly into 89.95% and call it overall system coverage. The true event-weighted coverage is **9,970/10,000 = 99.7%**.

However, **89.95% is the equal-weighted source average** if the goal is to give both sources equal weight. That can be an intentional companion metric, but give it a distinct name and disclose the method. Operational reports should show both **per-source** and **volume-weighted global** figures.

### 4.2. Sources Changing Over Time

If a new source is added, today's denominator covers different sources than yesterday's. When comparing across days:

- Record **which sources were expected active** per period.
- Distinguish newly unintegrated sources, validly paused sources, and data-losing sources.
- Do not exclude a failing source from the denominator merely because it sent no manifest; that could be a failure of **the measurement system itself**.
- Track **source health/heartbeats** to tell whether a 0-event window is normal or an outage.
- Audit mapping versions and source names to prevent renaming from creating artificial splits.

If a source stops emitting and sends no manifest, coverage computed over received lists cannot detect the outage. You need an **expected source registry or independent operating schedule**.

## 5. Measuring by Entity Group: Cohorts, Segments, and Missing Data

Entity groups can be:

- **VIP / STANDARD** customers.
- **B2B / B2C** orders.
- **Hanoi / Da Nang / Ho Chi Minh City** regions.
- Payment methods or transaction value tiers.
- Active, newly created, or high-risk segments.

For group \(c\):

\[
Coverage_c = \frac{\text{expected IDs of group c arrived at target}}
{\text{expected IDs of group c}}.
\]

### 5.1. Group Labels Must Come From the Expected Side

Suppose a transaction never arrives at the target table. If customer segments are read only from the target's `segment` column, **there is no row to assign the missing transaction to a group**. Obtain `customer_segment` from:

1. A source manifest with reliable group labels; or
2. A reference catalog able to reconstruct **group state at event occurrence time**.

Using the **current** segment for historical data causes customers upgrading from STANDARD to VIP to shift historical coverage rates even though the pipeline did not change. This is an **effective-time (as-of join)** issue, not a change in coverage itself.

### 5.2. UNKNOWN Groups and Overlapping Groups

If the manifest has `customer_segment IS NULL`, do not drop those events to make metrics look cleaner. Display them as **UNCLASSIFIED** while measuring **segment attribute completeness** as a separate rule.

If an event can belong to both "VIP Customers" and "High-Value Transactions", those are **overlapping labels**. Summing expected counts across overlapping labels exceeds distinct events; never sum overlapping groups to get a global total. To sum cleanly, use a **mutually exclusive and collectively exhaustive** grouping dimension, or compute global totals directly from the source ID set.

### 5.3. Averages Can Shift Purely Due to Group Mix

Suppose two days actually **improve inside every group**, yet transaction volume shifts from the easy group to the harder group:

| Period | Group A (received/expected) | Group B (received/expected) | Period Coverage |
|---|---|---|---:|
| Day 1 | 891/900 = 99% | 90/100 = 90% | **981/1,000 = 98.1%** |
| Day 2 | 100/100 = 100% | 837/900 = 93% | **937/1,000 = 93.7%** |

Both groups improved, yet the overall rate dropped because Group B dominated Day 2. This is a form of **Simpson's paradox**.

Dashboards must therefore display **per-group rates, per-group expected counts, and volume-weighted global rates**, especially when new groups emerge or mix shifts sharply.

## 6. Measuring at the Time × Source × Group Intersection

Single-dimension analysis can miss bugs isolated to **one source, one group, and one specific hour**—for example, WEB dropping VIP transactions only during overnight maintenance.

Analysis workflow:

1. Pin the **same manifest version, target snapshot, cutoff, and key rule**.
2. Assign each expected event to a `business_date` or event-time window.
3. Attach `source_system` and `customer_segment` from the source side.
4. Match `event_id` against target and flag **received / unarrived**.
5. Aggregate per intersection cell; then roll up by source, group, and overall.
6. Compute `received / expected` at **each level** from raw counts, never average percentages directly.

~~~mermaid
flowchart LR
    A["Source manifest: ID + event time + source + group"] --> B["Distinct expected keys"]
    C["Target receipts: ID + arrival time"] --> D["Deduplicate by key / take first arrival"]
    B --> E["LEFT JOIN on event key"]
    D --> E
    E --> F["Flag arrived at cutoff, on time, missing"]
    F --> G["By event-time window"]
    F --> H["By source system"]
    F --> I["By entity group"]
    G --> J["Time × Source × Group intersection"]
    H --> J
    I --> J
    J --> K["Dashboard + thresholds + failed ID list"]
~~~

Each intersection cell needs at least **expected count, received count, unarrived count, coverage rate, on-time count, cutoff, and source status**. Low-volume cells should highlight **absolute counts**, because 1/2 = 50% cannot be interpreted the same way as 5,000/10,000 = 50% without scale and impact.

## 7. Manual Calculation Example

Assume a verified manifest contains **10,000 distinct event IDs** for one business date. Target holds only events present before cutoff. Source-side breakdown:

| Source | Group | Expected IDs | Received | Within 15 Minutes |
|---|---|---:|---:|---:|
| WEB | VIP | 500 | 495 | 480 |
| WEB | STANDARD | 4,500 | 4,455 | 4,400 |
| API | VIP | 1,000 | 990 | 970 |
| API | STANDARD | 4,000 | 3,900 | 3,820 |
| **Total** | | **10,000** | **9,840** | **9,670** |

### 7.1. Overall

- **Coverage at cutoff:** \(9{,}840/10{,}000 = \mathbf{98.4\%}\).
- **Unarrived events:** \(10{,}000 - 9{,}840 = \mathbf{160}\) IDs.
- **Received but past 15-min SLA:** \(9{,}840 - 9{,}670 = \mathbf{170}\) IDs.
- **On-time rate over expected IDs:** \(9{,}670/10{,}000 = \mathbf{96.7\%}\).

Both the 160 missing IDs and 170 late IDs **miss the "within 15 minutes" target** once all source IDs have aged past deadline. Yet they represent two distinct problems when measuring **coverage at cutoff**.

### 7.2. By Source

| Source | Expected | Received | Coverage | On-Time Over Expected |
|---|---:|---:|---:|---:|
| WEB | 5,000 | 4,950 | **99.0%** | 4,880/5,000 = **97.6%** |
| API | 5,000 | 4,890 | **97.8%** | 4,790/5,000 = **95.8%** |

API trails WEB on both coverage and timeliness; isolate by group and hour to pinpoint the affected pipeline segment.

### 7.3. By Entity Group

| Group | Expected | Received | Coverage |
|---|---:|---:|---:|
| VIP | 1,500 | 1,485 | **99.0%** |
| STANDARD | 8,500 | 8,355 | **98.29%** |

From this alone, you cannot conclude the failure sits only in API or only in STANDARD. Inspect the **intersection** to check counts and rates per source × group. A low-coverage intersection may deserve top priority if it represents critical financial data despite small row counts.

### 7.4. What If Missing Events Arrive After Cutoff?

Suppose all 160 missing IDs arrive after cutoff, **all past the 15-minute deadline**:

- Coverage at a new cutoff rises to **100%**.
- On-time events remain **9,670**, so on-time SLI over source IDs stays **96.7%**.
- Store **both metric versions by observation time** and log reconciliation actions for the earlier missing window.

Never use a new metric version to erase incident history or claim a missed SLA later passed.

## 8. PostgreSQL Practice: Measuring Coverage with Source Denominators

Assume PostgreSQL 14+ and two tables:

~~~text
source_event_manifest(
    source_system TEXT,
    event_id TEXT,
    event_at TIMESTAMPTZ,
    business_date DATE,
    customer_segment TEXT
)

pipeline_receipts(
    source_system TEXT,
    event_id TEXT,
    ingested_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ
)
~~~

Example contract:

- Source manifest is finalized for the measured date, and **each `(source_system, event_id)` pair is unique** across the tracked scope.
- `business_date` is derived from event time in timezone **Asia/Ho_Chi_Minh**.
- `customer_segment` on the manifest is the label **at event time**, may be NULL, and missing labels must be tracked separately.
- `pipeline_receipts` is append-only, one row per receipt attempt; multiple receipts may exist for the same key.
- Cutoff is **`2026-12-10 02:00:00+07`**; ingest SLA is **15 minutes** from `event_at`. All Dec 09 events have aged enough to evaluate at cutoff.

### 8.1. Preflight: Verify Manifest and Grain

Before computing coverage, check missing keys, duplicate IDs, and business-date assignment:

~~~sql
-- Source rows missing keys or event timestamp:
SELECT
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR event_id IS NULL OR BTRIM(event_id) = ''
    ) AS missing_source_key,
    COUNT(*) FILTER (
        WHERE event_at IS NULL
    ) AS missing_event_time,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL
          AND business_date IS DISTINCT FROM
              (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
    ) AS incorrect_business_date
FROM source_event_manifest
WHERE business_date = DATE '2026-12-09';

-- Check if manifest duplicates a logical event:
SELECT source_system, event_id, COUNT(*) AS copies
FROM source_event_manifest
WHERE business_date = DATE '2026-12-09'
  AND source_system IS NOT NULL
  AND event_id IS NOT NULL
GROUP BY source_system, event_id
HAVING COUNT(*) > 1;
~~~

If missing/duplicate source keys are found, **do not silently apply `DISTINCT` to make the denominator look valid**. Establish the true expected set, log an incident on the quality of **the manifest itself**, and only then issue official conclusions. Note the date check above only inspects rows already assigned `business_date = Dec 09`; to catch events belonging to Dec 09 that were misassigned to another date, scan **the full corresponding event-time range** or the entire manifest.

Sources that have not sent a manifest at all produce **zero rows** in this preflight query. Add an expected-source registry/heartbeat to check **manifest existence per source/date**.

### 8.2. Source-to-Target Reconciliation by Key and Cutoff

~~~sql
WITH expected AS (
    SELECT
        source_system,
        event_id,
        event_at,
        business_date,
        COALESCE(customer_segment, 'UNCLASSIFIED')
            AS customer_segment
    FROM source_event_manifest
    WHERE business_date = DATE '2026-12-09'
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
      AND event_at IS NOT NULL
),
first_receipt AS (
    SELECT
        source_system,
        event_id,
        MIN(ingested_at) AS first_ingested_at,
        MIN(published_at) AS first_published_at,
        COUNT(*) AS raw_receipt_rows
    FROM pipeline_receipts
    WHERE ingested_at <= TIMESTAMPTZ '2026-12-10 02:00:00+07'
      AND source_system IS NOT NULL
      AND BTRIM(source_system) <> ''
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
    GROUP BY source_system, event_id
),
evaluated AS (
    SELECT
        e.business_date,
        e.source_system,
        e.customer_segment,
        e.event_id,
        e.event_at,
        r.first_ingested_at,
        CASE WHEN r.first_published_at <=
                  TIMESTAMPTZ '2026-12-10 02:00:00+07'
             THEN r.first_published_at
        END AS first_published_at,
        COALESCE(r.raw_receipt_rows, 0) AS raw_receipt_rows,
        CASE
            WHEN r.first_ingested_at >= e.event_at
             AND r.first_ingested_at <=
                   e.event_at + INTERVAL '15 minutes'
            THEN TRUE ELSE FALSE
        END AS arrived_on_time
    FROM expected AS e
    LEFT JOIN first_receipt AS r
        ON r.source_system = e.source_system
       AND r.event_id = e.event_id
)
SELECT
    business_date,
    source_system,
    customer_segment,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
    ) AS received_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NULL
    ) AS missing_at_cutoff,
    COUNT(*) FILTER (
        WHERE first_published_at IS NOT NULL
    ) AS published_events,
    COUNT(*) FILTER (
        WHERE arrived_on_time
    ) AS timely_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE first_ingested_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE arrived_on_time
        ) / NULLIF(COUNT(*), 0), 2
    ) AS timely_pct_of_expected
FROM evaluated
GROUP BY business_date, source_system, customer_segment
ORDER BY business_date, source_system, customer_segment;
~~~

**Why `LEFT JOIN` from the source?** An unarrived ID stays in `expected` with `first_ingested_at = NULL`, so it stays in the denominator and increments `missing_at_cutoff`. An `INNER JOIN` drops missing IDs from the output and falsely inflates coverage.

**Why `MIN(ingested_at)`?** To identify the first arrival so replays cannot count one event as multiple received IDs. `raw_receipt_rows` can still monitor duplicate/replay volume. If a replayed record shares the same ID yet has different content, run separate **consistency/accuracy** checks; do not blindly assume the earliest arrival is the accurate one.

**Note on `published_at`:** `MIN(published_at)` captures the earliest publication time across receipts ingested before cutoff. If publication marks live in a separate table or `published_at` is overwritten in place, use an appropriate history-aware publication source. In production, enforce `published_at >= ingested_at` per processing attempt or per timing contract, and check for clock skew.

**Limitations:** this query assumes a verified manifest, valid keys, and trustworthy `ingested_at`. Otherwise report measurement validity as unverified. Receipts for IDs absent from the manifest must also be reconciled in reverse as **unexpected / unreferenced**, never added to the coverage numerator.

### 8.3. Aggregating by Event-Time Hour to Spot Data Gaps

Reuse CTEs `expected`, `first_receipt`, `evaluated` from Section 8.2, replacing the final `SELECT` with:

~~~sql
SELECT
    date_bin(
        INTERVAL '1 hour',
        event_at,
        TIMESTAMPTZ '2000-01-01 00:00:00+00'
    ) AS event_hour_start,
    source_system,
    customer_segment,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
    ) AS received_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NULL
    ) AS missing_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE first_ingested_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM evaluated
GROUP BY event_hour_start, source_system, customer_segment
ORDER BY event_hour_start, source_system, customer_segment;
~~~

`date_bin` assigns hours by **event occurrence instant**; `event_hour_start` is `timestamptz`, so convert to your desired timezone when rendering. For 15-minute windows, change `INTERVAL '1 hour'` to `INTERVAL '15 minutes'`.

Note that cells with **zero expected IDs** will not appear automatically. If monitoring requires every combination of hour × active source × standard group, build a **calendar × active source registry × cohort registry** matrix and `LEFT JOIN` metrics onto it. When the denominator is 0, keep status `NO_EXPECTED_DATA` or `UNKNOWN_SOURCE` per contract rather than assigning 100%.

### 8.4. Weighted Roll-Ups Across Source, Group, and Total

Using `evaluated` from Section 8.2:

~~~sql
SELECT
    CASE WHEN GROUPING(source_system) = 1
         THEN 'ALL_SOURCES'
         ELSE source_system
    END AS source_scope,
    CASE WHEN GROUPING(customer_segment) = 1
         THEN 'ALL_SEGMENTS'
         ELSE customer_segment
    END AS segment_scope,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
    ) AS received_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE first_ingested_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM evaluated
GROUP BY GROUPING SETS (
    (source_system, customer_segment),
    (source_system),
    (customer_segment),
    ()
)
ORDER BY source_scope, segment_scope;
~~~

At totals, SQL computes from **expected and received ID counts**, never averaging segment percentages. This roll-up is safe only when every event belongs to **exactly one source and one segment** at the agreed grain, including `UNCLASSIFIED`.

### 8.5. Separately Checking Attribute Completeness on Received Data

Suppose the target has `payments_current(payment_id, customer_id, business_date)` with **one current row per transaction**. This is a **different measurement from source–target coverage**:

~~~sql
SELECT
    business_date,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
           OR BTRIM(customer_id) = ''
    ) AS missing_customer_id,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL
              AND BTRIM(customer_id) <> ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS customer_id_complete_pct
FROM payments_current
WHERE business_date = DATE '2026-12-09'
GROUP BY business_date;
~~~

Do not call `customer_id_complete_pct` source coverage. If 200 transactions never reached `payments_current`, they **are absent from this query's denominator**. Report **both metrics** so consumers understand both missing records and missing values.

## 9. Java 17: Aggregating Coverage by Date, Source, and Group

The example below consumes events from a **finalized manifest** and **receipt history**. It selects the earliest ingestion per key up to cutoff, then groups by business date, source, and customer segment. This illustrates a bounded data window; for very large datasets, aggregate in SQL or checkpointed streaming state.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CompletenessCoverage {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");
    private static final Duration SLA = Duration.ofMinutes(15);

    record Key(String source, String eventId) {}

    record Expected(
            String source, String eventId,
            Instant eventAt, String segment
    ) {
        Expected {
            if (source == null || source.isBlank()
                    || eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing source key");
            }
            Objects.requireNonNull(eventAt, "eventAt");
        }

        Key key() {
            return new Key(source, eventId);
        }
    }

    record Receipt(String source, String eventId, Instant ingestedAt) {
        Key key() {
            return new Key(source, eventId);
        }
    }

    record Group(LocalDate day, String source, String segment) {}

    static final class Counts {
        long expected;
        long received;
        long onTime;

        String coveragePercent() {
            if (expected == 0L) return "NO_EXPECTED_DATA";
            return String.format(java.util.Locale.ROOT, "%.2f%%",
                    100.0 * received / expected);
        }
    }

    static Map<Group, Counts> measure(
            List<Expected> manifest,
            List<Receipt> receipts,
            Instant cutoff
    ) {
        Objects.requireNonNull(cutoff, "cutoff");

        // Validate manifest keys: do not inflate the denominator.
        Map<Key, Expected> expectedByKey = new HashMap<>();
        for (Expected event : manifest) {
            if (expectedByKey.putIfAbsent(event.key(), event) != null) {
                throw new IllegalArgumentException(
                        "Duplicate expected key: " + event.key());
            }
        }

        // Use the first receipt up to the same observation cutoff.
        Map<Key, Instant> firstArrival = new HashMap<>();
        for (Receipt receipt : receipts) {
            if (receipt.ingestedAt() == null
                    || receipt.ingestedAt().isAfter(cutoff)) {
                continue; // Track malformed receipts separately.
            }
            firstArrival.merge(
                    receipt.key(), receipt.ingestedAt(),
                    (a, b) -> a.isBefore(b) ? a : b
            );
        }

        Map<Group, Counts> totals = new HashMap<>();
        for (Expected event : expectedByKey.values()) {
            LocalDate day = LocalDate.ofInstant(
                    event.eventAt(), BUSINESS_ZONE);
            String segment = event.segment() == null
                    ? "UNCLASSIFIED" : event.segment();
            Group group = new Group(day, event.source(), segment);
            Counts count = totals.computeIfAbsent(
                    group, ignored -> new Counts());
            count.expected++;

            Instant arrival = firstArrival.get(event.key());
            if (arrival != null) {
                count.received++;
                Duration delay = Duration.between(
                        event.eventAt(), arrival);
                if (!delay.isNegative() && delay.compareTo(SLA) <= 0) {
                    count.onTime++;
                }
            }
        }
        return totals;
    }

    public static void main(String[] args) {
        Instant cutoff = Instant.parse("2026-12-09T19:00:00Z");
        List<Expected> manifest = List.of(
            new Expected("WEB", "E-1",
                    Instant.parse("2026-12-09T08:00:00Z"), "VIP"),
            new Expected("WEB", "E-2",
                    Instant.parse("2026-12-09T08:01:00Z"), "VIP"),
            new Expected("API", "E-1",
                    Instant.parse("2026-12-09T08:02:00Z"), "STANDARD")
        );
        List<Receipt> receipts = List.of(
            new Receipt("WEB", "E-1",
                    Instant.parse("2026-12-09T08:05:00Z")),
            new Receipt("WEB", "E-1",
                    Instant.parse("2026-12-09T08:06:00Z")),
            new Receipt("API", "E-1",
                    Instant.parse("2026-12-09T08:40:00Z"))
        );
        measure(manifest, receipts, cutoff).forEach(
            (group, count) -> System.out.printf(
                "%s | expected=%d | received=%d | onTime=%d | %s%n",
                group, count.expected, count.received,
                count.onTime, count.coveragePercent()));
    }
}
~~~

Explaining the output:

- **WEB/VIP** has two expected IDs; `E-1` arrived twice yet counts **once**, `E-2` has not arrived → coverage **1/2 = 50%**, on time **1**.
- **API/STANDARD** also has `event_id` `E-1`, yet it is a distinct key due to a different source → coverage **1/1 = 100%**, on time **0** because it arrived 38 minutes late.
- Inspecting only rows already at target would miss `WEB/E-2` and misreport.
- The program **does not verify that the manifest is finalized**, cannot detect a source that emitted no manifest at all, and does not implement contracts for canceled/skipped event IDs; that belongs to source governance.

In production, use integer counters, store snapshots/cutoffs, keys, and source versions; guard against overflow, missing timestamps, and manifest readiness. If multiple sources validly emit identical IDs, **never deduplicate on `event_id` alone**.

## 10. Interpreting Anomalies and Avoiding False Conclusions

| Symptom | What Might It Be? | What to Check |
|---|---|---|
| Coverage drops sharply in one hour | Source stopped emitting, ingest failed, batch incomplete | Manifest, heartbeat, queue lag, watermark, cutoff |
| One source has low coverage while others look normal | Connector/mapping or network issue for that source | Expected/received counts by source, schema errors, ingest logs |
| VIP segment is low while global looks high | Critical small-group data dropped | Segment source, missing IDs, at-risk value, per-group thresholds |
| Coverage rises after backfill | Previously missing events arrived | Arrival timestamps, SLO history, before/after metric versions |
| Target row count rises while coverage stays flat | Replays or physical row inflation | `COUNT(DISTINCT key)`, uniqueness, idempotency |
| Source has zero expected IDs | Source idle or manifest lost | Expected emission schedule, registry, independent heartbeat |
| Two days differ even though source did not degrade | Source/cohort mix shifted | Weights, group sizes, group definitions |
| A segment "vanishes" from output | Segment NULL or label changed | Mapping keys, UNCLASSIFIED group, as-of join |
| Coverage hits 100% yet reports are still wrong | Data may be invalid, inaccurate, duplicate, or late | Other quality dimensions, authoritative sources, SLA |

### 10.1. Coverage Does Not Substitute for Other Quality Dimensions

- **Validity:** an ID arrived yet negative `amount_vnd` violates rules and may require quarantine.
- **Accuracy:** an amount is validly formatted yet differs from the ledger.
- **Consistency:** payment state and update timestamp contradict each other.
- **Uniqueness:** an ID arriving twice adds only one to coverage yet creates duplicate/replay errors to control.
- **Timeliness:** an ID present by period end yet past deadline still misses on-time SLAs.
- **Field completeness:** `customer_id` on an arrived ID can still be NULL.

When quarantining validity failures, clarify whether the target being measured is the **raw zone** or the **clean/serving table**. An ID may achieve coverage in raw yet **not be published**, leaving serving-layer coverage incomplete. Never switch measurement layers selectively to improve numbers.

### 10.2. Do Not Ignore Critical Data Because of Low Error Rates

Suppose a source has 100,000 events and misses only 5 events; coverage is 99.995%. If those 5 IDs belong to high-value payments, the impact can outweigh thousands of internal events. Beyond percentages, report **missing IDs, source group, risk level, potentially impacted value, and backlog age**. An "at-risk" transaction value is **not automatically** a realized loss.

## 11. Thresholding and Monitoring Across Grouping Dimensions

A monitoring configuration can include:

| Scope | Metric / Guardrail | Illustrative Action |
|---|---|---|
| **Full pipeline** | Daily source-ID coverage ≥ 99.9% at agreed cutoff | Alert and assess scope on breach |
| **Per source** | No critical source below owner-approved threshold | Investigate source connector and batches |
| **High-risk segment** | Hold settlement figures for segments with unreconciled missing IDs | Hold segment output, reconcile before publishing |
| **15-minute window** | Track overdue IDs, p95 lag, and heartbeat | Catch bottlenecks early instead of waiting until day end |
| **Serving layer** | Published IDs / expected IDs | Verify publication status and data contract |
| **Manifest quality** | Expected source/date has final manifest, valid keys | If evidence is missing, report `UNKNOWN` instead of PASS |

These are **illustrative thresholds**; each organization sets SLOs based on intended use, scale, source characteristics, and error costs. Coverage over time can be measured at **multiple cutoffs** to track progress, while the SLO must specify the exact cutoff/completion condition used for formal compliance.

### 11.1. Missing-Data Remediation Workflow

1. **Verify the measurement:** confirm manifest version, keys, business date, cutoff, source, and final status.
2. **Extract missing IDs:** anti-join expected against received; record ID, source, group, event time, and error age.
3. **Isolate:** group by occurrence hour, source, cohort, batch/partition, and traversed transformation stages.
4. **Investigate root cause:** verify source actually emitted, check queues, dead-letter queues, schema rejections, mapping bugs, skipped partitions, and watermarks.
5. **Remediate with lineage:** backfill idempotently, fix mappings, or restore batches; never fabricate events to boost coverage.
6. **Re-measure:** run the exact same rule set at the new cutoff, save a **correction version**, and verify downstream, uniqueness, accuracy, and timeliness.
7. **Close incident:** verify reconciliation, assess impacted reports/customers, store evidence, and update runbooks.

**Mark an incident resolved only once missing IDs or entities reach the target serving layer and pass required checks.** An ID replayed into raw while stuck in quarantine has not yet fulfilled data consumers' needs.

## 12. Practice Exercises

**Context:** A source finalized a manifest with 10,000 distinct event IDs for 2026-12-09. Target has 9,840 received IDs at 02:00 next day plus 25 replay rows, making physical target rows **9,865**. Among the 9,840 received IDs, 9,670 arrived within 15 minutes and 170 arrived late. Breakdown by source and group:

| Source | Group | Expected IDs | Received | On Time |
|---|---|---:|---:|---:|
| WEB | VIP | 500 | 495 | 480 |
| WEB | STANDARD | 4,500 | 4,455 | 4,400 |
| API | VIP | 1,000 | 990 | 970 |
| API | STANDARD | 4,000 | 3,900 | 3,820 |

**Tasks:**

1. Compute source–target coverage at cutoff. Why not use 9,865 as the numerator?
2. How many IDs are missing? What is the on-time rate over **all aged source IDs**?
3. What is coverage for **API/STANDARD**? Compare with **WEB/VIP**.
4. Compute coverage by source (WEB, API) and by group (VIP, STANDARD).
5. If the 160 missing IDs arrive after cutoff and all miss the SLA, how do final coverage and on-time rate change?
6. If entity groups exist only in the target table, can you accurately break down the 160 missing IDs by group?
7. If **API fails to send a manifest for the new day**, can the report declare API "100% coverage because there are zero expected IDs"?
8. Propose one **field completeness** metric and one **accuracy** metric to run alongside coverage.

### Reference Answers

1. \(9{,}840/10{,}000 = \mathbf{98.4\%}\). There are **25 replay rows**, making raw count 9,865 larger than logical IDs; coverage counts each expected ID once.
2. Missing \(10{,}000-9{,}840=\mathbf{160}\) IDs. On-time rate \(9{,}670/10{,}000=\mathbf{96.7\%}\), assuming all IDs have aged past SLA and clocks are synchronized.
3. **API/STANDARD:** \(3{,}900/4{,}000=\mathbf{97.5\%}\). **WEB/VIP:** \(495/500=\mathbf{99\%}\).
4. **WEB:** \(4{,}950/5{,}000=\mathbf{99\%}\). **API:** \(4{,}890/5{,}000=\mathbf{97.8\%}\). **VIP:** \(1{,}485/1{,}500=\mathbf{99\%}\). **STANDARD:** \(8{,}355/8{,}500\approx\mathbf{98.29\%}\).
5. Coverage can reach **100%** once all arrive; late IDs **do not** raise the 96.7% on-time rate.
6. **No**, because missing IDs have no target row to carry a group. Labels must come from the manifest or occurrence-time reference data.
7. **No**. A missing manifest from an expected-active source is a source-monitoring issue requiring **UNKNOWN/SOURCE_NOT_FINAL** and heartbeat/registry checks; denominator 0 does not mean passing.
8. Example: **share of in-scope orders with `customer_id` present**, and **share of amounts matching verified ledger by `payment_id`**. Both require dedicated denominators and reconciliation sources.

### Extension Exercise

A dashboard computes the global rate by taking the arithmetic mean of 99% (WEB) and 97.8% (API), yielding 98.4%. Here the result **coincidentally matches the true rate** only because both sources have the same denominator of 5,000. If WEB had 9,900 events and API had 100 events, averaging the two percentages would no longer represent the event-level rate; you must use **total arrived / total expected**.

Add an `event_hour` column from the manifest and find **the top three `(hour, source, group)` intersections with the most missing IDs**, then inspect pipeline logs before proposing backfill.

## 13. Production Implementation Checklist

- [ ] Expected set has an authoritative source, **unique logical key**, final/version status, and effective time.
- [ ] Explicitly specify the **target layer** measured: raw, transformed, mart, or published product.
- [ ] Define **numerator, denominator, cutoff, timezone, grain, and rule version**.
- [ ] Assign timestamps by **event time** when measuring coverage of events occurring within a window.
- [ ] Use **LEFT JOIN from the expected set** and deduplicate receipts; never use raw row counts as ID counts.
- [ ] Group sources/cohorts from **expected-side evidence**, not solely from arrived rows.
- [ ] Establish explicit handling for **sources without manifests**, `UNCLASSIFIED`, and overlapping groups.
- [ ] Compute global coverage as **sum of numerators / sum of denominators**, not unweighted averages of percentages.
- [ ] Separate **coverage at cutoff, on-time rate, and published coverage**.
- [ ] On zero/uncertain denominators, return **NO_EXPECTED_DATA/UNKNOWN**, never default to 100%.
- [ ] Support tracing **missing ID lists**, partitions, sources, groups, and backlog age.
- [ ] Late arrivals/backfills emit **versioned results** without erasing incident history.
- [ ] Reconcile and monitor **validity, accuracy, consistency, uniqueness, and timeliness** concurrently.
- [ ] Critical sources and groups have SLOs/guardrails with clear owners and remediation actions.

## Takeaways

- **Coverage** measures the share of **expected events or entities actually present at target**; it is not the non-NULL rate on arrived rows.
- **Denominators must come from a reliable expected source** with clear grain, cutoff, and closing rules; absent records cannot be detected by querying only the target.
- Measuring by **time, source, and entity group** exposes localized defects masked by global rates; all roll-ups must aggregate **ID counts**, never arbitrarily average percentages.
- **Replays do not increase covered IDs**; late data can raise coverage at a later cutoff yet cannot undo a missed timeliness SLO.
- SQL/Java support reconciliation and monitoring; proving data is genuinely trustworthy also requires authoritative sources, controls across all other quality dimensions, ownership metadata, and remediation history.
