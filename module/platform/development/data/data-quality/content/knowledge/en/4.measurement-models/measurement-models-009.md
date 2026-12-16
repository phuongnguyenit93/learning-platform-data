# Setting Service Level Objectives (SLOs) for Data Quality

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Service Level Indicator (SLI)**, **Service Level Objective (SLO)**, **Service Level Agreement (SLA)**, and **error budget** in a data quality context.
2. Translate data consumer needs into **measurable SLOs** with the right unit, numerator, denominator, scope, authoritative source, and deadline.
3. Choose appropriate targets across the six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
4. Explain the effects of **snapshots, partitions, time windows, late-arriving data, duplicate records, and datasets with no observations** on SLO results.
5. Compute pass rates, allowed errors, consumed error budget, and error budget burn rate.
6. Implement measurements in **PostgreSQL**, evaluate targets in **Java 17**, and design alerting and remediation workflows when SLOs are at risk of breaching.

## 1. What Questions Does an SLO Answer?

In the **DATA_QUALITY** module, having a table with correct data types or passing some schema checks is not enough to conclude the table is trustworthy. Consumers need to know whether the data is **complete, valid, accurate, consistent, free of unexpected duplicates, and timely** to support a concrete decision or process.

For example, a payment system serves two groups:

- **Accounting** needs all booked transactions and exact amounts before closing the ledger.
- **Operations** needs payment events to appear on dashboards quickly to detect outages.

A metric stating "99% valid records" does not automatically answer: which column holds the 1% errors; are source transactions missing; are high-value transactions wrong; or do events reach the dashboard after 5 minutes or 5 hours?

An **SLO (Service Level Objective)** is a **quantitative, time-bound, and explicitly scoped target** for the quality of a data delivery service. In this context, an SLO expresses the quality level consumers require to rely on the data product.

Example:

> Over a rolling 30-day window, **at least 99.9% of expected event IDs from the source manifest** must appear in the serving layer **within 15 minutes of event time**, measured across events old enough to be evaluated.

This is a measurable objective if the expected source is trustworthy, event IDs and timestamps are consistently defined, and the system records first arrival times.

### Why Not Set a Single System-Wide SLO?

A table can score 99.99% on **validity** yet still lose events; it can be **complete** yet record wrong amounts, or update completely hours later and breach latency SLAs. A composite score can hide errors in critical data elements (*CDEs*).

Therefore, define **a small set of SLOs tied to usage needs** and the highest-priority risks. An overall quality score can track trends, but does not replace dedicated CDE thresholds or zero-tolerance rules for critical defects.

## 2. Distinguishing SLI, SLO, SLA, and Error Budget

| Term | Role | Example in DATA_QUALITY |
|---|---|---|
| **SLI — Service Level Indicator** | Actual measurement of one aspect of data service | Percentage of expected event IDs arriving at target within 15 minutes |
| **SLO — Service Level Objective** | Target placed on an SLI and its evaluation window | The SLI above must achieve **≥ 99.9% over 30 days** |
| **SLA — Service Level Agreement** | Binding commitment/agreement between parties, possibly specifying consequences on breach | Agreement with consumer requiring reports ready before a specific hour |
| **Error budget** | Maximum tolerable failure share under the SLO in a period | With a 99.9% SLO, at most **0.1% of eligible units** may fail |

**An SLI is the measurement; an SLO is the target threshold for that measurement.** An SLA may build on SLOs but typically includes accountability clauses, exception scopes, and breach remedies. Never call an internal SLO an SLA without a corresponding agreement.

An error budget turns "is the metric green or red?" into an operational question: **"How much fault tolerance remains in this period, how fast are errors occurring, and what should we prioritize fixing?"**

### What Properties Make a Good SLI?

An SLI should:

- **Be tied to consumers**: reflect real experience or decisions, such as data readiness before cutoff.
- **Have a clear counting definition**: event, transaction, customer key, partition, or window; each unit counted once per clear rules.
- **Have a non-hiding denominator**: when measuring completeness, the denominator must come from the **expected source**, not just arrived rows.
- **Have timestamps and windows**: event time, ingestion time, snapshot, rolling 30 days, or business date.
- **Have a verification basis**: authoritative source for accuracy, manifest for coverage, watermark policy for late arrivals.
- **Have an owner and action**: someone monitors, investigates, and decides whether to hold or publish data.

## 3. Designing SLOs Starting from Consumer Needs

Suppose an enterprise operates an ordering and payment system.

### 3.1. From Decisions to CDEs and SLIs

| Consumer and Need | CDEs or Critical Entities | Impact When Wrong | Appropriate SLI |
|---|---|---|---|
| Accounting: confirm end-of-day settlement | `payment_id`, `settled_amount_vnd`, `currency` | Wrong payment totals, misattributed periods | Rate of transactions accurately reconciled to ledger; unresolved transaction count |
| Operations: detect outages within 15 minutes | `event_id`, `event_at`, ingestion time | Dashboards fail to reflect outages promptly | Rate of source IDs arriving at target within 15 minutes |
| Customer support: look up orders | `order_id`, `customer_id`, `status` | Wrong order status given or order not found | Rate of orders with valid keys/customer IDs; status consistency |
| Fulfillment team: process confirmed orders | `shipment_id`, `shipping_address_id` | Mis-shipments or undeliverable parcels | Rate of shipped orders with valid, verifiable shipping mappings |

Table names and thresholds in this lesson are **training examples**, not automatic policies for every organization.

### 3.2. SLO Statement Template

> For **[dataset + consumer/purpose]**, over **[evaluation window]**, at least **[target]** of **[units in denominator]** must satisfy **[pass condition]**, observed at **[version/cutoff]** and verified against **[authoritative source or rule]**.

Complete example:

> Over a rolling 30-day window, at least 99.9% of **distinct event IDs from the finalized source manifest** must have **first arrival at the target at most 15 minutes after event time**, measured on runs where source and target share the same business period.

Insufficiently defined example:

> Data must always be better than 99.9%.

The second statement omits quality dimension, measurement method, error type, denominator, time basis, eligibility timing, and verification system, making consistent implementation or auditing impossible.

## 4. Selecting SLIs and SLOs for the Six Quality Dimensions

Quality dimensions are not synonymous. Specifically, **validity does not prove accuracy**, **field completeness does not prove event completeness**, and **end-of-period presence does not prove on-time arrival**.

| Dimension | Suggested SLI | Denominator | Conditions / Risks to Specify |
|---|---|---|---|
| **Completeness** | Rate of expected event IDs arrived at target by cutoff | Expected IDs from verified source manifest | Does source have all IDs, and has cutoff passed allowed arrival time? |
| **Validity** | Rate of records complying with business rules | Records in applicability scope | Is NULL a completeness error or counted under mandatory validity errors? |
| **Accuracy** | Rate of transactions matching authoritative source values | Matched, verifiable transactions | Must separately measure missing/unverifiable transactions; authoritative source must be independent |
| **Consistency** | Rate of data pairs or records satisfying cross-constraints | Units eligible for constraint checks | Wait for sync/convergence window; align versions across systems |
| **Uniqueness** | Rate of business keys having exactly one current record | Valid distinct keys in current-state table | Clear grain; duplicates in event logs differ from duplicates in current-state tables |
| **Timeliness** | Rate of expected IDs ingested before deadline | Source IDs old enough to evaluate | Complete loss, late arrival, event time vs. ingest time must be distinguished |

### 4.1. Completeness: Denominator Must Come from Expected Source

If the source emits 1,000 `event_id`s and the target receives only 990 IDs, source–target completeness is **990/1,000 = 99%** once the manifest is finalized. Counting 990 target records and seeing all 990 have `customer_id` proves only **completeness of `customer_id` on arrived records**, not completeness of source events.

If total expected source count is not yet known because the source is still emitting, mark the result **not yet eligible to conclude** and track progress separately; never default to 100%.

### 4.2. Validity: Separate Technical and Business Rules

Checking `amount_vnd >= 0` makes sense only when a table must hold positive transactions; in a refunds table, negative values may be valid. Rule `customer_id IS NOT NULL` measures **completeness**, whereas `customer_id` existing in a valid catalog can fall under **validity** or **consistency** depending on definitions.

You can set an SLO for **rate of records passing all mandatory rules**, but must store individual rule outcomes to diagnose root causes rather than keeping only one overall score.

### 4.3. Accuracy: Authoritative Source Required

A transaction with `amount_vnd = 100000` is a valid positive integer yet may still differ from the true amount. Measuring accuracy requires an authoritative source—such as a posted ledger—comparing **currency, discounts, fees, refunds, and effective dates** accurately.

Never set a "99.99% accurate" SLO based solely on a 100-transaction sample without stating uncertainty. Conversely, if 100% of transactions can be reconciled automatically, measure all critical transactions and separate **mismatched**, **missing**, and **unreconcilable**.

### 4.4. Consistency: Document Convergence Policies

An order with `status = 'PAID'` and temporarily NULL `paid_at` may be normal within an approved synchronization window. The SLO must specify **how soon** status and payment time must align. Checking instantaneously creates false alarms, while waiting too long masks real defects.

### 4.5. Uniqueness: Define the Right Grain

In `orders_current`, an `order_id` may be required to have **one current row**. In `order_events`, the same `order_id` validly has multiple events; check uniqueness on `event_id` or an appropriate event key.

To evaluate quality by **key**, a clear definition is:

\[
SLI_{\mathrm{unique}} =
\frac{\text{valid keys appearing exactly once}}
{\text{distinct valid keys observed}}
\]

NULL/blank keys are a separate completeness/validity error. A uniqueness objective measured by **keys** cannot substitute for **excess row rate**, as excess rows can differ sharply from duplicate key counts.

### 4.6. Timeliness: Present When Consumers Need It

A record may ingest 70 minutes late and still appear in the end-of-day table. It passes **end-of-day coverage** yet breaches an **arrived within 15 minutes** SLO. For reporting products, distinguish:

- **Ingest latency:** `ingested_at - event_at`.
- **Processing latency:** `processed_at - ingested_at`.
- **Publication latency:** from event time until data is actually ready for consumers.
- **Freshness:** as of observation time, up to which timestamp published data is current.

These metrics serve different purposes. Never use `MAX(ingested_at)` on the target table as proof that the source has no unarrived events.

## 5. Implementable SLO Specification

Each SLO should have a **measurement contract** so data engineering, operations, and consumers interpret the same number identically.

Illustrative specification for an ingestion timeliness and completeness SLO:

~~~yaml
slo_id: DQ-PAY-INGEST-01
name: Source-to-target timely delivery
owner: Data Platform Owner
consumer: Operations Dashboard
dimension: TIMELINESS
related_dimension: COMPLETENESS
dataset: order_events_raw
grain: [business_date, event_id]
population: finalized source manifest events for eligible days
event_time_column: source_manifest.event_at
arrival_time_column: order_events_raw.ingested_at
eligibility: event_at <= observation_cutoff - 15 minutes
window: rolling_30_days
target_ratio: 0.999
good_event: first valid arrival is between event_at and event_at + 15 minutes
denominator: distinct eligible source event IDs
numerator: eligible source IDs satisfying good_event
missing_policy: missing in target counts as not good
duplicate_policy: first arrival for timeliness; duplicates checked separately
invalid_timestamp_policy: not good; investigate clock skew
time_zone: Asia/Ho_Chi_Minh for business_date
result_states: [PROVISIONAL, FINAL, NO_DATA]
alert_owner: Data Platform On-call
~~~

**This is an illustrative configuration, not a YAML file controlling the module or replacing lesson metadata.** In implementation, add source names, manifest versions, finalization milestones, cancellation ID handling, reconciliation steps, and historical restatement policies.

### Questions to Answer Before Locking an SLO

1. **Who needs the data?** Settlement and dashboard SLOs may differ.
2. **What is counted?** Rows, event IDs, payment IDs, customers, or batches?
3. **What is the eligible set?** May errored records be excluded from the denominator? Who approves exceptions?
4. **What is the observation point?** Live open data, frozen snapshot, or finalized partition?
5. **What is the evaluation window?** 1 hour, 1 day, 7 days, or rolling 30 days?
6. **Target and exception limits?** 99.9% does not permit a payment bug causing major financial loss.
7. **What when data is insufficient to measure?** `NO_DATA`, `UNKNOWN`, or source data error?
8. **Who responds?** Are runbooks ready for investigation, quarantine scoping, reconciliation, backfill, and consumer notification?

### Empty Denominators Are Not 100%

If an hour has zero events in the manifest, `good / total` has denominator 0. Never automatically assign SLI = 100% and report everything is fine. An appropriate status may be **NO_DATA**; then verify the source's emission cadence to tell whether that hour was genuinely idle or the pipeline stalled.

A **freshness** SLO must also respect source schedules: if a source is not expected to emit overnight, an older `MAX(event_at)` is not necessarily an outage.

## 6. Evaluation Windows, Late Arrivals, and Reproducibility

### 6.1. Rolling Windows vs. Calendar Windows

- **Rolling 30 days:** continuously measures the 30 days immediately preceding observation time, ideal for operational status. As the window slides, older events drop out of the denominator.
- **Calendar month:** measures a defined calendar month, suited to formal reporting, though day counts and volumes vary.
- **Daily partition:** tracks daily incidents and data reconciliation, not automatically identical to a 30-day SLO.

An **event-based** SLO weights days by event volume. A day with 100,000 events impacts it far more than a day with 100 events. If the goal is ensuring **every single day** meets a floor, define a daily guardrail or a "rate of passing days" SLO rather than silently averaging daily rates.

### 6.2. Event Time, Ingest Time, and Cutoff

Suppose an event occurs at **23:58 on 2026-12-09 (+07:00)** and arrives at the target at **00:22 on 2026-12-10**. Latency is 24 minutes.

- It belongs to **business date 2026-12-09** if business dates follow event time.
- It fails the "arrive within 15 minutes" condition.
- If it has not arrived by 00:10, it is **not yet 15 minutes old** to declare a breach. If still missing at 00:20, the deadline has passed and it counts as failing per policy.
- Arriving at 00:22 or via a later replay **does not erase the timeliness violation that already occurred**.

Distinguish two metrics: **present at cutoff** and **present on time**. Late-arriving data can raise coverage, but cannot raise the count of events that arrived on time in the past.

### 6.3. Provisional, Final, and Corrected

| Status | Meaning | Usage |
|---|---|---|
| **PROVISIONAL** | Some units are not yet old enough to evaluate or source manifest is not finalized | Used for early monitoring, explicitly labeled non-final |
| **FINAL** | Period ended, manifest versioned, and eligibility checks complete | Suitable for formal contractual reporting |
| **CORRECTED** | Source fix, backfill, or rule change occurred after finalization | Record version, reason, timestamp, and recomputation |
| **NO_DATA / UNKNOWN** | Lacking measurement basis or authoritative source | Investigate and publish status to prevent false green |

When using snapshots, store `snapshot_id` or a restorable version. Filtering a current-state table with `ingested_at <= cutoff` **does not always reconstruct historical snapshots**, as rows may have been UPDATED or DELETED.

## 7. Error Budget: Calculation and Usage Limits

Given a ratio SLO \(T\) (e.g., \(T=0.999\)), eligible units \(N\), good units \(G\), and bad units \(B=N-G\):

\[
SLI = \frac{G}{N}, \qquad \text{error rate} = \frac{B}{N}
\]

\[
\text{error budget rate}=1-T,\qquad
\text{allowed failures}=\lfloor N(1-T)\rfloor
\]

\[
\text{remaining budget}=\lfloor N(1-T)\rfloor-B
\]

With a **99.9%** SLO and a 30-day window having **500,000 eligible event IDs**:

- Error budget rate = **0.1%**.
- Allowed failed IDs = \(\lfloor 500,000\times0.001\rfloor=500\).
- Suppose **220 IDs arrived late** and **80 IDs were missing at cutoff**, totaling **300 failed IDs**; these groups are mutually exclusive.
- Good = **499,700**, SLI = **99.94%**.
- Consumed budget = **300/500 = 60%**; **200 units** remain in the observation window.

| Metric | Value in Example | Interpretation |
|---|---:|---|
| SLI | **99.94%** | Out of 500,000 expected IDs, 499,700 satisfied the condition |
| SLO | **99.9%** | Minimum target for the 30-day window |
| Allowed error budget | **500 IDs** | Maximum failed IDs when eligible count is 500,000 |
| Budget consumed | **300 IDs (60%)** | 60% of the window's error budget consumed |
| Remaining budget | **200 IDs** | Remaining fault tolerance as of cutoff |

This is a **volume-based event budget**, not downtime duration. As rolling windows slide or eligible counts change, **denominator and budget change**. Never sum daily budgets with a 30-day budget without controlling for the same events appearing across windows.

### 7.1. 100% SLOs and Zero-Tolerance Rules

Some business functions have critical rules **tolerating zero errors**, such as never issuing a payout for an unverified `merchant_id`. When the target is 100%, the error budget is 0; **burn rate divided by allowed error rate** no longer has a positive denominator.

Never infer from a 99.9% SLO that 0.1% of **any kind of error** is acceptable. You can combine:

- A ratio-based SLO for dashboard timeliness.
- A **hard gate / zero-tolerance rule** for transactions risking erroneous payouts.
- A quarantine policy for unverifiable data; these units must still be measured and reported, not silently dropped from scope to beautify the SLI.

### 7.2. Error Budget Burn Rate

For SLOs below 100% with valid observations:

\[
\text{burn rate}
= \frac{\text{actual error rate in short observation window}}
{1-T}
\]

If the SLO is 99.9% (0.1% allowed error rate) yet the error rate **in the past 1 hour** is 0.5%:

\[
\text{burn rate} = \frac{0.5\%}{0.1\%}=5.
\]

This is an error rate **5× the SLO's allocated rate** over the short window, though it does not by itself prove the 30-day budget is exhausted. High burn rate combined with sufficient sample size is an investigation signal. With 10 units and 1 failure, a 10% rate is noisy; combine with **absolute error counts, impact, and traffic**.

### 7.3. Avoiding Misconceptions About Error Budgets

- **Not a "quota to ship bad data."** Error budgets are tools for risk management and prioritizing remediation.
- **Does not mean severe incidents are ignored.** A single transaction with a wrong payout account may require halting publication even if the overall SLO still passes.
- **No double counting.** An event ID that is both late and malformed may fail **two separate SLIs**, yet within one "on-time" SLI it counts as failing only once.
- **Do not average daily rates** for event-based SLOs. Total good / total eligible is the volume-weighted measurement.
- **Do not mask missing-data errors.** If the source has not finalized manifests or sample size is tiny, publish an inconclusive state rather than a false PASS.

## 8. SQL Practice: Timely Delivery SLI Against Source Manifest

Assume **PostgreSQL** with two append-only tables:

- `source_event_manifest(business_date, event_id, event_at)`: authoritative source containing **one row per (business_date, event_id)**. Verified complete for selected days; `event_at` is non-NULL `timestamptz`.
- `order_events_raw(business_date, event_id, ingested_at, status, amount_vnd)`: target table that may receive the same `event_id` multiple times due to replays; each arrival writes one row.
- `business_date` is derived from event time in **Asia/Ho_Chi_Minh** and mapped consistently across both systems.

We measure 30 business days from **2026-11-10 (inclusive)** to **2026-12-10 (exclusive)**, as of cutoff **2026-12-10 02:00 +07:00**. Given all Dec 09 event times end at least 15 minutes before cutoff, every event in the range is old enough for SLO evaluation.

### 8.1. Counting On-Time, Late, and Unarrived Events

~~~sql
WITH expected AS (
    SELECT business_date, event_id, event_at
    FROM source_event_manifest
    WHERE business_date >= DATE '2026-11-10'
      AND business_date <  DATE '2026-12-10'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
      AND event_at IS NOT NULL
),
arrivals AS (
    SELECT
        business_date,
        event_id,
        MIN(ingested_at) AS first_ingested_at,
        COUNT(*) AS received_rows
    FROM order_events_raw
    WHERE business_date >= DATE '2026-11-10'
      AND business_date <  DATE '2026-12-10'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 02:00:00+07'
      AND event_id IS NOT NULL
      AND BTRIM(event_id) <> ''
    GROUP BY business_date, event_id
),
measured AS (
    SELECT
        e.business_date,
        e.event_id,
        e.event_at,
        a.first_ingested_at,
        COALESCE(a.received_rows, 0) AS received_rows,
        CASE WHEN a.first_ingested_at >= e.event_at
                  AND a.first_ingested_at <= e.event_at
                                               + INTERVAL '15 minutes'
             THEN 1 ELSE 0 END AS timely
    FROM expected AS e
    LEFT JOIN arrivals AS a
           ON a.business_date = e.business_date
          AND a.event_id = e.event_id
)
SELECT
    COUNT(*) AS expected_events,
    COALESCE(SUM(timely), 0) AS timely_events,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NULL
    ) AS missing_at_cutoff,
    COUNT(*) FILTER (
        WHERE first_ingested_at IS NOT NULL
          AND timely = 0
    ) AS arrived_but_not_timely,
    COUNT(*) FILTER (
        WHERE received_rows > 1
    ) AS expected_ids_with_duplicate_arrivals,
    ROUND(
        100.0 * COALESCE(SUM(timely), 0)
        / NULLIF(COUNT(*), 0), 4
    ) AS timely_sli_pct
FROM measured;
~~~

**How to read it:**

- **Denominator** is the verified expected ID list, not target row count. IDs unarrived by cutoff **remain in the denominator**.
- `MIN(ingested_at)` represents the ID's **first arrival**; replays do not inflate passing units.
- Events arriving past the 15-minute limit are present yet **fail the timely SLI**.
- `ingested_at < event_at` is not counted as on time and requires investigating clock skew or wrong source timestamps.
- `expected_ids_with_duplicate_arrivals` indicates only how many source IDs had multiple target arrivals; a separate **uniqueness** SLI is needed to evaluate excess rows at the agreed grain.
- When denominator is 0, `timely_sli_pct` returns **NULL**; display `NO_DATA` instead of 100%.

**Limitations to control:** the query is accurate only if the manifest is truly complete, source IDs/business dates are accurate, and the raw table preserves ingestion history. An ID appearing in the target with a **wrong `business_date`** fails to join, appears missing in the source period, and requires date-mapping investigation. Records lacking `ingested_at` cannot count as valid arrivals; track timestamp errors separately. Nor does this measure **publication latency** to dashboards without `published_at`.

### 8.2. Daily Breakdown to Locate Failing Periods

Using the same CTEs `expected`, `arrivals`, and `measured`, replace the final `SELECT` with:

~~~sql
SELECT
    business_date,
    COUNT(*) AS expected_events,
    SUM(timely) AS timely_events,
    COUNT(*) - SUM(timely) AS failed_events,
    ROUND(
        100.0 * SUM(timely) / NULLIF(COUNT(*), 0), 4
    ) AS timely_sli_pct
FROM measured
GROUP BY business_date
ORDER BY business_date;
~~~

Example: if Day A has 100,000 events at 99.95% on time and Day B has 100 events at 90%, the **simple average** of 99.95% and 90% is 94.975%, which does not represent the event-level rate across both days. Use:

\[
\frac{99,950+90}{100,000+100}\approx 99.94\%.
\]

Still, Day B severely failed proportionally and could signal an issue on a small channel. Display **both the event-weighted global SLI and per-day/channel SLIs**, with absolute counts and appropriate guardrails.

### 8.3. Checking Validity and Consistency on a Snapshot

Suppose `orders_state_snapshot(snapshot_id, order_id, customer_id, amount_vnd, status, paid_at)` has grain **one current row per `order_id`** in a snapshot. This query separates metrics so one combined rate cannot hide defects:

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
            WHERE customer_id IS NOT NULL
              AND BTRIM(customer_id) <> ''
        ) AS customer_present,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NOT NULL
        ) AS amount_present,
        COUNT(*) FILTER (
            WHERE amount_vnd >= 0
        ) AS amount_nonnegative,
        COUNT(*) FILTER (
            WHERE status = 'PAID'
        ) AS paid_rows,
        COUNT(*) FILTER (
            WHERE status = 'PAID' AND paid_at IS NOT NULL
        ) AS paid_rows_with_paid_at
    FROM scoped
)
SELECT
    rows_total,
    ROUND(
        100.0 * customer_present / NULLIF(rows_total, 0), 2
    ) AS customer_completeness_pct,
    ROUND(
        100.0 * amount_nonnegative / NULLIF(amount_present, 0), 2
    ) AS amount_validity_among_present_pct,
    ROUND(
        100.0 * paid_rows_with_paid_at / NULLIF(paid_rows, 0), 2
    ) AS paid_consistency_pct
FROM metrics;
~~~

**Denominators must match the rule:**

- `customer_id` completeness: all eligible snapshot rows.
- `amount_vnd` validity: only **present** values, while also reporting `amount_present` so NULL errors are not hidden.
- PAID → `paid_at` consistency: only **PAID** rows, after accounting for allowed sync-lag policies.
- Zero PAID rows → `paid_consistency_pct = NULL`, meaning no applicable entities; not 100%.

To measure **amount accuracy**, run a separate reconciliation query against a verified ledger/source matching `order_id/payment_id`, currency, grain, and effective period. Using **only matched rows** as the denominator can artificially beautify accuracy if unreconciled rows are ignored; report match coverage alongside match accuracy.

### 8.4. Measuring Key Uniqueness Without Wrong Grain

~~~sql
WITH per_key AS (
    SELECT order_id, COUNT(*) AS copies
    FROM orders_state_snapshot
    WHERE snapshot_id = 'snap-20261210-0130'
      AND order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
    GROUP BY order_id
)
SELECT
    COUNT(*) AS distinct_valid_order_ids,
    COUNT(*) FILTER (WHERE copies = 1) AS keys_with_one_row,
    COUNT(*) FILTER (WHERE copies > 1) AS duplicate_keys,
    COALESCE(SUM(copies - 1), 0) AS extra_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE copies = 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS unique_keys_pct
FROM per_key;
~~~

**unique_keys_pct** uses non-NULL/non-blank keys as its denominator. It **does not measure** events missing from the table, detect NULL keys, or fit tables intentionally storing version history. Measure missing keys separately, and confirm `order_id` is truly the unique key of the current-state table.

## 9. Evaluating SLOs in Java 17

In a pipeline, Java can receive **verified numerator/denominator counts from SQL or a metric store** to evaluate targets. The example below computes on event counts without rounding percentages before concluding PASS/FAIL.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class DataQualitySlo {
    public record Definition(
            String sloId,
            BigDecimal targetRatio,
            long eligible,
            long good
    ) {
        public Definition {
            if (sloId == null || sloId.isBlank()) {
                throw new IllegalArgumentException("Missing sloId");
            }
            Objects.requireNonNull(targetRatio, "targetRatio");
            if (targetRatio.signum() <= 0
                    || targetRatio.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException(
                        "targetRatio must be > 0 and <= 1");
            }
            if (eligible < 0 || good < 0 || good > eligible) {
                throw new IllegalArgumentException("Invalid counters");
            }
        }

        public Evaluation evaluate() {
            if (eligible == 0) {
                return new Evaluation(
                        "NO_DATA", 0, 0, null, null);
            }

            long bad = eligible - good;
            BigDecimal allowedRate =
                    BigDecimal.ONE.subtract(targetRatio);
            long allowedBad = BigDecimal.valueOf(eligible)
                    .multiply(allowedRate)
                    .setScale(0, RoundingMode.FLOOR)
                    .longValueExact();

            BigDecimal achievedPct = BigDecimal.valueOf(good)
                    .multiply(new BigDecimal("100"))
                    .divide(BigDecimal.valueOf(eligible),
                            3, RoundingMode.HALF_UP);

            BigDecimal observedErrorRate = BigDecimal.valueOf(bad)
                    .divide(BigDecimal.valueOf(eligible),
                            10, RoundingMode.HALF_UP);

            BigDecimal burnRate = allowedRate.signum() == 0
                    ? null
                    : observedErrorRate.divide(allowedRate,
                            3, RoundingMode.HALF_UP);

            return new Evaluation(
                    bad <= allowedBad ? "PASS" : "FAIL",
                    bad, allowedBad, achievedPct, burnRate);
        }
    }

    public record Evaluation(
            String status,
            long failed,
            long allowedFailures,
            BigDecimal achievedPercent,
            BigDecimal burnRate
    ) {}

    public static void main(String[] args) {
        Definition slo = new Definition(
                "DQ-PAY-INGEST-01",
                new BigDecimal("0.999"),
                500_000L,
                499_700L
        );
        Evaluation result = slo.evaluate();
        System.out.println(result);
    }
}
~~~

With this example, the output corresponds to:

~~~text
status = PASS
failed = 300
allowedFailures = 500
achievedPercent = 99.940
burnRate = 0.600
~~~

**Note:** burn rate here reflects the error rate across the **entire input window** relative to the allowed rate. In alerting systems, also compute burn rates for **short windows** (e.g., 5 minutes, 1 hour) from separate data—never infer current burn rate from a 30-day figure. With a 100% target, the code returns `burnRate = null` because the rate budget is 0; every error is a breach. When `eligible = 0`, the result is `NO_DATA`, requiring source monitoring.

Production SLO engines must preserve **rule version**, denominator, watermark, data maturity, affected IDs, and audit status; exact division cannot fix an incomplete source manifest or wrong grain definition.

## 10. Alerting and Responding When an SLO Is at Risk of Breaching

An SLO is useful only if metrics lead to **concrete action**. A control loop can be built as:

~~~mermaid
flowchart LR
    A["Consumer needs and CDEs"] --> B["SLI: rule & denominator"]
    B --> C["SQL / Java periodic measurement"]
    C --> D["SLO, error budget & burn rate"]
    D --> E{"Breach or fast budget burn?"}
    E -->|No| F["Monitor trend"]
    E -->|Yes| G["Alert owner, assess impact scope"]
    G --> H["Quarantine / reconcile / fix source"]
    H --> I["Replay, verify, recompute"]
    I --> C
~~~

### 10.1. Two Complementary Alerting Tiers

**Tier 1 — Long-window SLO alerts:**

- 30-day SLI falls below target or remaining error budget is very low.
- Error count and top contributing sources/channels/partitions.
- Whether data is provisional or final, and how many units are not yet eligible.

**Tier 2 — Short-window early-incident alerts:**

- Burn rate spikes far above allowed levels, with sufficient sample size.
- One channel has a high error rate even while the system-wide metric still passes.
- Stalled watermark, rising p95 latency, unusual manifest-vs-target count gap.
- Any **zero-tolerance** defect in CDEs used for payments, settlement, or shipping routing.

Do not alert only after the 30-day SLO has already breached: by then, bad data may have already propagated to data products and consumers.

### 10.2. Remediation Workflow

1. **Verify the measurement:** check expected source, scope, grain, rule version, snapshot, and cutoff; rule out metric-system bugs.
2. **Determine impact scope:** break down by source, date, channel, partition, customer, or merchant; count affected IDs, not just percentages.
3. **Assess severity:** distinguish delayed dashboard display from potentially wrong monetary amounts or erroneous payout instructions.
4. **Apply appropriate action:** alert, mark provisional, hold settlement publication, quarantine records, or fall back per policy.
5. **Investigate root cause:** inspect schema changes, mappers, batches, queues, replayed events, clock skew, and reference sources.
6. **Fix and replay under control:** preserve IDs, execute idempotently, monitor affected windows/partitions and published reports.
7. **Reconcile and close incident:** verify against authoritative sources, update SLI/SLO with version if needed, store evidence, and notify data consumers per process.

### 10.3. Two Mistakes When Using Error Budgets

- **Blocking all errored data** can raise the validity rate among ingested rows, yet hurt **completeness/timeliness** at the target. If quarantining, still track missing records in related SLIs and maintain a remediation workflow.
- **Auto-filling default placeholders** such as `customer_id = 'UNKNOWN'` can stop a NULL rule from failing without improving accuracy. Rules must distinguish NULL, empty strings, placeholders, not-applicable values, and verified values.

## 11. Practice Exercise

**Context:** A system publishes two data products:

- **Operations dashboard:** timely ingestion SLO is **99.9% of expected event IDs over 30 days**.
- **Settlement report:** must never publish transactions whose amounts do not match the ledger; this is a **business blocking rule**, tracked separately from the dashboard SLO.

Over 30 days, the verified manifest contains 500,000 eligible event IDs. By cutoff, 499,920 IDs are present; 220 of them arrived past the 15-minute limit. Assume the remaining arrived IDs have valid timestamps and none arrived earlier than event time. Additionally, there are 40 replay rows for already-present IDs. Reconciliation reveals one booked transaction carrying an amount differing from the authoritative source.

**Questions:**

1. How many event IDs **had not arrived** at cutoff? What is the coverage rate at cutoff?
2. How many IDs were **on time**? Compute the timely ingestion SLI.
3. What is the maximum error budget in IDs under the 99.9% target? How much budget is consumed and remaining?
4. Should the 40 replay rows be added to the denominator to raise the coverage rate?
5. If the remaining 80 events arrive by end of day, can coverage reach 100%? Can the on-time SLI increase because of these events?
6. If the dashboard SLO still passes, may the settlement report containing the single amount-mismatch transaction be published?
7. When running the measurement for a window with zero expected event IDs, should it record 100% or `NO_DATA`?

### Reference Answers

1. Unarrived: **500,000 − 499,920 = 80 IDs**. Coverage at cutoff: **499,920 / 500,000 = 99.984%**.
2. On time: **499,920 − 220 = 499,700 IDs**. Timely ingestion SLI = **499,700/500,000 = 99.94%**.
3. Allowed budget = **0.1% × 500,000 = 500 IDs**. Failed = **220 late + 80 missing = 300 IDs**. Consumed **60%**, remaining **200 IDs** at cutoff. SLO **passes**.
4. **No.** The grain is distinct event IDs. Replays create extra physical rows without creating logical events; they need a separate **uniqueness** metric.
5. If all 80 missing IDs arrive, **coverage can reach 100%**, yet because they exceeded the 15-minute deadline, the **on-time SLI remains 99.94%** (holding the same source and mature evaluation cutoff). Never use later arrival to erase past timeliness breaches.
6. **No**, under the stated settlement policy. Dashboard SLOs do not override rules blocking erroneous monetary transactions.
7. Record **`NO_DATA`** and inspect source emission schedules/heartbeats; never divide by zero or auto-mark passing.

### Extension

Suppose the past 1 hour had **2,000 eligible IDs**, with **10 failing IDs**. Short-term failure rate is **10/2,000 = 0.5%**, giving a burn rate vs. the 99.9% SLO of **5**. This justifies promptly checking the system even though the 30-day SLO currently still passes.

If one small channel is failing heavily, examine the SLI **by channel** and absolute counts. A passing global state does not remove the need to fix a critical segment.

## 12. Data Quality SLO Setup Checklist

- [ ] Consumer needs and **critical CDEs** form the basis for choosing SLOs.
- [ ] Clearly distinguish **measured SLI, target SLO, and contractual SLA**.
- [ ] Every metric specifies **quality dimension, grain, numerator, denominator, and counting rules**.
- [ ] Choose the right **expected or authoritative source** for completeness and accuracy.
- [ ] Define **event time, ingest time, business date, cutoff, and evaluation window**.
- [ ] Establish policies for **late arrivals, watermarks, snapshots, final, and corrected** states.
- [ ] Deduplicate by proper ID and measure duplicates via a **separate metric**.
- [ ] Never mix present-value denominators with all-record denominators without explanation.
- [ ] Handle **NO_DATA/UNKNOWN** separately; never auto-mark green.
- [ ] Compute error budgets from **total eligible units** of the same window.
- [ ] Have short-window alerts, burn rate, risky-segment alerts, and **hard gates** for critical errors.
- [ ] Maintain owner, runbook, audit evidence, fix procedures, and idempotent replays.
- [ ] Report impact interpretation, absolute error counts, and consumer impact.

## Key Takeaways

- An **SLI** tells where data currently stands; an **SLO** defines the required level for a consumer and time period; an **SLA** is a binding commitment between parties if applicable.
- Data quality SLOs must anchor on **intended use, the six quality dimensions, authoritative sources, grain, and denominators**, rather than a single generic validity rate.
- **Error budgets** help manage data product reliability, but do not permit ignoring critical errors requiring immediate blocking.
- Data that **arrives completely** after cutoff may still have **arrived late**; replayed events inflate row counts without increasing distinct IDs. Dimensions must be measured separately and their interactions explained.
- SQL and Java measure and evaluate SLOs; trustworthy operations additionally require **snapshots, source manifests, watermarks, owners, alerting, reconciliation, and correction audit trails**.
