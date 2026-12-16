# Defining Evaluation Windows and Point-in-Time Cutoffs

In **DATA_QUALITY**, the statement "99% of orders are complete" is meaningful only when you can answer: **99% of which orders, over what time window, and as of what point in time?** Within the same pipeline, quality figures shift depending on whether dates are grouped by event creation time, ingestion time, or check execution time. A single late-arriving record can also alter yesterday's report.

This lesson in the **Evaluation Context** chapter focuses on setting **evaluation windows** and **evaluation / as-of times** before profiling, defining rules and metrics, detecting anomalies, or handling bad records in SQL/Java. This is the prerequisite for accurately comparing periods across completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **event time**, **ingestion time**, **processing time**, and **reference effective time**.
2. Design evaluation windows by hour, business day, or pipeline run cycle; specify boundaries, timezones, and late-arrival rules.
3. Select the exact record population as the denominator for quality metrics and distinguish **provisional results** from **finalized results**.
4. Write SQL queries and Java logic capable of reproducing the exact same dataset at a recorded evaluation time.
5. Recognize when a period must be reopened, metrics recomputed, and result versions managed.

## 2. Why Define Temporal Context?

Consider the requirement: "Calculate the share of orders with a customer ID on 2026-12-09."

Without specifying temporal context, at least four interpretations arise:

- Orders **placed** on 2026-12-09, even if ingested the next day.
- Orders **ingested by the system** on 2026-12-09, even if placed the prior day.
- Orders present in the table **at the moment the check runs** on 2026-12-10.
- Orders for 2026-12-09 observed **up to 01:30 on 2026-12-10** and locked as period-end numbers.

All four can serve valid purposes. However, they yield **different numerators, denominators, and late-data handling**. Thus they must never be conflated into one unlabeled metric.

## 3. Distinguishing Timestamps in Data

| Timestamp | Meaning | Questions to Clarify |
|---|---|---|
| **Event time** (`event_at`) | When the business event occurred | When was the order placed? Which business day does it belong to? |
| **Ingestion time** (`ingested_at`) | When the system received/persisted the record | When did the record appear in the data platform? |
| **Processing time** (`processed_at`) | When a job processed the record | When did the pipeline run the transform or check? |
| **Evaluation time** (`evaluated_at`) | Observation cutoff used to conclude an evaluation period | At this cutoff, which records were visible? |
| **Reference effective time** (`valid_from` / `valid_to`) | Time span during which a rule or reference value applies | Which price table, status map, or contract version applies? |

Example: an order placed at **23:55 on Dec 09** arrives in the warehouse at **00:15 on Dec 10**. Grouped by event time, it belongs to Dec 09; grouped by ingestion time, it belongs to Dec 10. If a check runs at 00:05 on Dec 10, the order is not visible yet.

**Event time** suits evaluating business quality by occurrence date. **Ingestion time** suits monitoring what the pipeline received, measuring latency, and checking ingestion SLAs. **Processing time** aids operational observability but changes on job reruns; never default to it as business occurrence time.

## 4. Two Concepts That Must Be Defined Independently

### 4.1. Evaluation Window: *Which Group of Records Is Evaluated?*

A window is typically denoted as:

**W = [start_at, end_at)**

This is a **half-open interval (inclusive start, exclusive end)**. Records at exact `start_at` are included; records at exact `end_at` belong to the next window.

For example, in Vietnam time, business day **2026-12-09** is:

- `start_at` = **2026-12-09 00:00:00 +07:00**
- `end_at` = **2026-12-10 00:00:00 +07:00**
- Filter predicate: **event_at >= start_at AND event_at < end_at**

This avoids double-counting records on day boundaries and does not depend on millisecond or microsecond timestamp precision. Never try to express end-of-day as "23:59:59.999."

Three common window types exist:

| Type | Definition | When to Use |
|---|---|---|
| **Tumbling** (non-overlapping) | Each event belongs to exactly one contiguous window, e.g., daily | Daily reporting, per-batch quality summaries |
| **Sliding** (overlapping) | E.g., trailing 24 hours, updated hourly | Tracking error-rate or latency trends |
| **Session / business period** | By transaction session, shift, reconciliation cycle, or ledger close | Metrics tied to business cycles rather than calendar boundaries |

In sliding windows, the same record appears in multiple evaluations. That is intentional; never sum across sliding windows as if counting distinct records.

### 4.2. Evaluation Time: *What Did We Know at That Moment?*

**evaluated_at** is the "as-of" cutoff when inspecting a window. Data counts as observed only if ingested **no later than that cutoff**. For example:

- Check at **00:05**: an order arriving at 00:15 cannot yet be included.
- Re-check at **00:30**: that order is now present and evaluated.
- Period close at **01:30**: requires a consistent rule for orders arriving after 01:30.

You can run multiple evaluations on **the same W** with different `evaluated_at` times. Outputs can differ without any calculation bug: source data changed or late records arrived.

When a period requires fixed reporting, persist **window, cutoff time, and result version**; actual job completion time does not automatically substitute for `evaluated_at`.

## 5. Timezones, Business Calendars, and Day Boundaries

Database timestamps may be stored in **UTC**, while business days follow **Asia/Ho_Chi_Minh (UTC+07:00)**. Dec 09, 2026 in Vietnam maps to UTC interval:

**[2026-12-08 17:00:00Z, 2026-12-09 17:00:00Z)**.

Recommended practice:

1. Have the data owner define the **business timezone** and day/shift start hour, e.g., 00:00 or 06:00.
2. Convert local boundaries into **absolute instants (Instant/UTC)** for querying.
3. Persist **business_date**, **timezone**, **start_at**, and **end_at** together in evaluation config.
4. Use a consistent timezone standard when reconciling sources; never compare timezone-naive datetime strings.

**Note:** timezones observing Daylight Saving Time (DST) have days lasting **23 or 25 hours**. For local-date business logic, compute consecutive day starts in the **timezone** rather than blindly adding 24 hours. `Asia/Ho_Chi_Minh` does not currently observe DST, yet codebases often serve multi-country systems.

## 6. Late-Arriving Data, Grace Periods, and Finalization Status

Late-arriving data consists of records whose **event time falls in a past window** while ingestion time occurs after an expected deadline. Distinguish three parameters:

- **end_at:** end of the event interval under evaluation.
- **allowed_lateness / grace period:** extra wait duration to accept records belonging to that period.
- **finalize_at = end_at + allowed_lateness:** timestamp when the system may finalize results under the chosen policy.

For the 2026-12-09 window in Vietnam with a **90-minute** grace period:

| Milestone | Vietnam Time | Role |
|---|---|---|
| Window start | Dec 09 00:00 | Open event window |
| Window end | Dec 10 00:00 | Stop accepting events **occurring in the period** |
| Scheduled period lock | Dec 10 01:30 | Grace period for late records expires |
| Final evaluation run | Dec 10 02:00 | Compute metrics on locked snapshot |

Evaluations before `finalize_at` should be labeled **PROVISIONAL**. Afterward, mark **FINAL** only once sources meet defined completion conditions (e.g., watermark, end-of-batch signal, or reconciliation sign-off). A grace period is a **system wait policy**, not an absolute guarantee that no later records will ever arrive.

For **FINAL**, two policies are common:

- **Freeze results:** records ingested after `finalize_at` do not automatically alter published rates. They are routed to a late-arrival flow and may trigger reconciliation.
- **Versioned restatement:** when late data is material, recompute the period and publish a new version with clear rationale, timestamp, and delta.

Never exclude late arrivals from a finalized report while silently folding them into the denominator of a rerun under the same version ID.

**Distinction:** a 90-minute late-arrival window does **not** mean every event is allowed 90 minutes of ingestion lag. Per-record latency SLAs are typically measured separately as **ingested_at − event_at**, whereas the grace period governs **closing the whole period**.

## 7. Real-World Scenario: Daily Order Evaluation

A store wants to measure on **2026-12-09**:

- **Completeness:** share of orders having a `customer_id`.
- **Validity:** count of orders with amount **less than 0** (violating `amount_vnd >= 0`).
- **Timeliness:** count of orders occurring in the period yet ingested **after the cutoff**.

Policy: window by **event_at**, 90-minute grace period, lock at 01:30 on Dec 10, evaluate with **evaluated_at = 02:00 on Dec 10**, all in Vietnam time.

| Order | `event_at` | `ingested_at` | `customer_id` | `amount_vnd` | Handling |
|---|---|---|---|---:|---|
| O101 | Dec 09 09:00 | Dec 09 09:02 | C01 | 120,000 | In window, on time |
| O102 | Dec 09 23:55 | Dec 10 00:15 | NULL | 50,000 | In window, on time, **missing customer_id** |
| O103 | Dec 09 22:30 | Dec 10 01:50 | C03 | 80,000 | In window, **arrived after cutoff** |
| O104 | Dec 09 23:50 | Dec 09 23:55 | C04 | -100 | In window, on time, **invalid amount** |
| O105 | Dec 10 00:05 | Dec 10 00:06 | C05 | 90,000 | Belongs to next window |

At the FINAL snapshot under the freeze policy:

- Completeness denominator for this period includes **O101, O102, and O104**: 3 orders.
- With `customer_id` are **O101 and O104**: 2 orders. **Completeness = 2 / 3 = 66.67%**.
- **1** order has an invalid `amount_vnd` within the locked scope: **O104**.
- **1** in-window order is visible at 02:00 yet arrived after 01:30: **O103**. Place on the late-arrival list for review without silently altering the FINAL denominator.
- **O105** does not belong to Dec 09 because `event_at` falls outside the window, even though ingested before evaluation.

If evaluated provisionally at **00:10**, O102 and O103 are not visible yet, yielding a different denominator and result. Comparing provisional 00:10 figures with FINAL 02:00 figures without recording period status causes false alerts.

## 8. PostgreSQL Practice: Selecting Records by Window and As-Of Time

The query below reproduces the scenario above. Timestamps specify **+07:00** using **timestamptz**. Mock rows are treated as immutable events; real sources must retain sufficient ingestion/version history to reproduce as-of states.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-10 02:00:00+07' AS evaluated_at,
        INTERVAL '90 minutes' AS allowed_lateness
),
orders (order_id, event_at, ingested_at, customer_id, amount_vnd) AS (
    VALUES
        ('O101', TIMESTAMPTZ '2026-12-09 09:00:00+07',
                 TIMESTAMPTZ '2026-12-09 09:02:00+07', 'C01', 120000),
        ('O102', TIMESTAMPTZ '2026-12-09 23:55:00+07',
                 TIMESTAMPTZ '2026-12-10 00:15:00+07', NULL::text, 50000),
        ('O103', TIMESTAMPTZ '2026-12-09 22:30:00+07',
                 TIMESTAMPTZ '2026-12-10 01:50:00+07', 'C03', 80000),
        ('O104', TIMESTAMPTZ '2026-12-09 23:50:00+07',
                 TIMESTAMPTZ '2026-12-09 23:55:00+07', 'C04', -100),
        ('O105', TIMESTAMPTZ '2026-12-10 00:05:00+07',
                 TIMESTAMPTZ '2026-12-10 00:06:00+07', 'C05', 90000)
),
classified AS (
    SELECT
        o.*,
        (o.event_at >= p.start_at
            AND o.event_at < p.end_at) AS in_window,
        (o.ingested_at <= p.evaluated_at) AS visible_as_of,
        (o.ingested_at <= p.end_at + p.allowed_lateness) AS within_grace,
        (o.event_at >= p.start_at
            AND o.event_at < p.end_at
            AND o.ingested_at <= p.evaluated_at
            AND o.ingested_at <= p.end_at + p.allowed_lateness)
            AS included_in_final
    FROM orders AS o
    CROSS JOIN params AS p
)
SELECT
    COUNT(*) FILTER (WHERE included_in_final) AS evaluated_orders,
    COUNT(*) FILTER (
        WHERE included_in_final
          AND NULLIF(BTRIM(customer_id), '') IS NOT NULL
    ) AS complete_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE included_in_final
              AND NULLIF(BTRIM(customer_id), '') IS NOT NULL
        ) / NULLIF(
            COUNT(*) FILTER (WHERE included_in_final), 0
        ), 2
    ) AS completeness_pct,
    COUNT(*) FILTER (
        WHERE included_in_final AND amount_vnd < 0
    ) AS invalid_amount_orders,
    COUNT(*) FILTER (
        WHERE in_window AND visible_as_of AND NOT within_grace
    ) AS late_orders_visible_as_of,
    COUNT(*) FILTER (WHERE NOT in_window) AS outside_window_orders
FROM classified;
~~~

Expected result:

| evaluated_orders | complete_orders | completeness_pct | invalid_amount_orders | late_orders_visible_as_of | outside_window_orders |
|---:|---:|---:|---:|---:|---:|
| 3 | 2 | 66.67 | 1 | 1 | 1 |

Key points when bringing this query into a pipeline:

1. **in_window** answers whether the record belongs to the business day.
2. **visible_as_of** prevents evaluating data that did not exist at the observation instant.
3. **within_grace** enforces the policy locking the finalized period's denominator.
4. **included_in_final** defines the population used for quality rates in the FINAL report.
5. Records missing **event_at** or **ingested_at** must be flagged as timestamp/unclassifiable errors; never let them silently vanish from total received counts.
6. If the source table overwrites or deletes rows, filtering by `ingested_at` **is insufficient to reproduce historical snapshots**. You need snapshots, event logs, CDC, versioned tables, or equivalent history mechanisms.

This query illustrates a **freeze** policy. For versioned restatement, explicitly define how cutoffs are unlocked, how event versions are chosen, and how new results are published.

## 9. Java 17 Practice: Building Windows in a Business Timezone

Java provides **Instant** for comparing absolute points in time and **LocalDate + ZoneId** for constructing windows by business date.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class EvaluationWindowExample {
    record Window(
        Instant startInclusive,
        Instant endExclusive,
        Instant finalizeAt,
        Instant evaluatedAt
    ) {}

    static Window forBusinessDay(
            LocalDate day,
            ZoneId businessZone,
            Duration allowedLateness,
            Instant evaluatedAt) {

        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException(
                "allowedLateness must be >= 0");
        }

        // Compute consecutive local day starts; works across DST timezones too.
        Instant start = day.atStartOfDay(businessZone).toInstant();
        Instant end = day.plusDays(1)
                         .atStartOfDay(businessZone).toInstant();

        return new Window(
            start, end, end.plus(allowedLateness), evaluatedAt);
    }

    static boolean canPublishFinal(Window w) {
        return !w.evaluatedAt().isBefore(w.finalizeAt());
    }

    static boolean includedInFinal(
            Window w, Instant eventAt, Instant ingestedAt) {
        return !eventAt.isBefore(w.startInclusive())
            && eventAt.isBefore(w.endExclusive())
            && !ingestedAt.isAfter(w.evaluatedAt())
            && !ingestedAt.isAfter(w.finalizeAt());
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant evaluatedAt = ZonedDateTime.of(
            2026, 12, 10, 2, 0, 0, 0, zone).toInstant();

        Window w = forBusinessDay(
            LocalDate.of(2026, 12, 9),
            zone,
            Duration.ofMinutes(90),
            evaluatedAt
        );

        Instant eventAt = ZonedDateTime.of(
            2026, 12, 9, 23, 55, 0, 0, zone).toInstant();
        Instant ingestedAt = ZonedDateTime.of(
            2026, 12, 10, 0, 15, 0, 0, zone).toInstant();

        System.out.println(canPublishFinal(w)); // true
        System.out.println(includedInFinal(w, eventAt, ingestedAt)); // true
    }
}
~~~

This snippet assumes `eventAt` and `ingestedAt` are always present. Production code must handle nulls, untrusted timestamps, clock skew across sources, and versioned reference data. Before publishing FINAL, **canPublishFinal** only confirms the wait period elapsed; the pipeline must still verify business-level data-completeness conditions.

## 10. Impact on Each Quality Dimension

| Dimension | Impact of Evaluation Windows and Cutoffs |
|---|---|
| **Completeness** | Closing too early misclassifies not-yet-arrived records as missing. Field completeness differs from **total expected event** completeness; the latter requires an external source count. |
| **Validity** | Rules can evolve over time. State whether rule versions apply as of **event_at** or **evaluated_at**. |
| **Accuracy** | Price tables, contracts, and customer statuses have effective intervals; reconcile against references **at the right business instant**. |
| **Consistency** | Two systems have different sync lags; checking right after an update can expose transient discrepancies. Lock equivalent snapshots. |
| **Uniqueness** | Daily uniqueness differs from **global historical uniqueness**. If order IDs must be globally unique, never check each daily window in isolation only. |
| **Timeliness** | Compare event-to-ingestion latency against SLAs; monitor source age, late events, and source stall durations. |

Accuracy example: a product's price at **23:30 on Dec 09** must be reconciled against the price table effective at **23:30 on Dec 09**, instead of defaulting to a new price table effective at **00:00 on Dec 10**. Using the new table can mark valid historical data as wrong.

Uniqueness example: if **order_id** must be globally unique, the same ID appearing on Dec 08 and Dec 09 is still a violation even if checking each daily window separately shows every ID once per day.

## 11. Designing a Reproducible Evaluation Policy

Before running profiling or setting alert thresholds, document an **evaluation context** containing:

| Attribute | Example | Role |
|---|---|---|
| **dataset / entity** | orders | Target dataset and entity evaluated |
| **time_basis** | event_at | Column defining the window |
| **business_timezone** | Asia/Ho_Chi_Minh | How business dates are interpreted |
| **window_start / window_end** | Dec 09 00:00 → Dec 10 00:00 +07 | Event interval `[start, end)` |
| **evaluated_at** | Dec 10 02:00 +07 | Observation cutoff for results |
| **allowed_lateness** | 90 minutes | Late-event acceptance rule |
| **finalize_at** | Dec 10 01:30 +07 | Policy lock milestone |
| **status** | PROVISIONAL / FINAL / RESTATED | Provisional, finalized, or republished result |
| **source_snapshot / watermark** | Snapshot ID or watermark instant | Evidence of how far the source progressed |
| **rule_version / reference_version** | Version 3 / price list 2026-12-09 | Reproduces rules and reconciliations |
| **run_id / result_version** | Run ID / metric version | Traceability, comparison, recovery |

A **watermark** in event streams usually estimates progress of processed event time; it is not a guarantee that an even later event will never arrive. FINAL decisions should combine watermarks with lateness policies and source commitments.

When tracking daily, compare **matching definitions and period statuses**: compare yesterday's FINAL against the prior day's FINAL; never compare FINAL against PROVISIONAL and conclude quality dropped. A dashboard should display the **denominator**, late-record rate, unevaluable count, and finalization timestamp.

If a **backfill**, historical fix, or rule change occurs, publish **RESTATED** results with a new version and preserve comparison trails. That lets operations tell real data quality swings apart from evaluation-scope changes.

## 12. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Using ingestion date to judge business-day quality | Assigns late events to the wrong business day | Choose `time_basis` per business question |
| Using closed intervals on both ends | Events at exact 00:00 get counted on two days | Use `[start_at, end_at)` |
| Storing local times as timezone-naive strings | Day shifts when merging sources | Store timezone and convert to Instant/UTC |
| Running at 00:05 and immediately marking FINAL | Misses late arrivals; unstable metrics | Use grace/watermarks and separate PROVISIONAL |
| Rerunning old reports on current live tables | Numbers shift without knowing what changed upstream | Use snapshots/CDC, `rule_version`, and `result_version` |
| Assuming period lock prevents late data forever | Drops events and misses fixes | Maintain post-checks, backfills, and restatement flows |
| Checking uniqueness within a single day only | Misses cross-day duplicates | Define global or business-scoped uniqueness properly |
| Using latest references to audit all historical events | Wrong accuracy conclusions on past data | Reconcile by effective time and version |

## 13. Applied Exercise

Suppose a Vietnam business has window **[2026-12-11 00:00, 2026-12-12 00:00)**, allows **60 minutes** of lateness, and evaluates at **2026-12-12 01:30**. Policy: use event time and freeze results after `finalize_at`.

1. Transaction A occurs **Dec 11 23:58**, arrives in warehouse **Dec 12 00:45**. Is it in the FINAL denominator?
2. Transaction B occurs **Dec 11 23:58**, arrives in warehouse **Dec 12 01:10**. How should it be handled?
3. Transaction C occurs at exact **Dec 12 00:00**, arrives in warehouse **Dec 12 00:02**. Does it belong to Dec 11?
4. If evaluated at **Dec 12 00:30**, should status be set to FINAL immediately?
5. One day had a 98% valid rate at close, yet 99% when recomputed from the live table two days later. What details must be checked before blaming a SQL bug?

**Reference Answers**

1. **Yes.** A occurred in window, arrived before `finalize_at` = Dec 12 01:00, and was present at evaluation time.
2. **Exclude from FINAL denominator under freeze policy.** B arrived after 01:00; log to late-arrivals list and consider a RESTATED version if report adjustment is needed.
3. **No.** C sits on `end_at` and belongs to Dec 12 thanks to `[start, end)`.
4. **Not yet.** Still within the grace period until 01:00; status should be **PROVISIONAL**.
5. Check **time_basis**, **window_start/end**, **timezone**, **evaluated_at**, **finalize_at**, late-arriving data, **snapshot/CDC**, rule versions, reference versions, and **result_version**. Same window with different observed data or rules yields different rates.

## 14. Key Takeaways

**Evaluation window** decides which events belong to the target set. **Evaluation time** decides which data had arrived to be observed. **Cutoff / finalization time** decides how results transition from provisional to stable under late-arrival policies.

A data quality measurement is explainable and reproducible only when **entity, time_basis, boundaries [start, end), timezone, evaluated_at, finalization condition, denominator, data version, and rule version** are explicit. These decisions form the shared context for every quality dimension and for SQL/Java pipeline monitoring.
