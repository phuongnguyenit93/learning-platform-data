# Segmenting Metrics to Avoid Masking Localized Defects

**Chapter:** Measurement Models  
**Module:** `DATA_QUALITY`

A pipeline processes 10,000 order events in a day and reports **98.21% of events ready within 5 minutes**. If the overall target is 98%, the dashboard may turn green. However, when broken down by source, the `WEB` stream achieves 99% while the `POS` stream achieves only **20%**. The high volume of WEB events masked a severe outage at POS.

In data quality evaluation, an aggregate number is only **one perspective**. Metrics must be segmented across **business-meaningful data groups** (*segmentation*, *stratification*) to locate where defects concentrate, assess impact, and avoid bad decisions. This approach applies not only to **timeliness**, but also to **completeness, validity, accuracy, consistency, and uniqueness**.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a global pass rate can hide low-quality data segments.
2. Choose meaningful segmentation dimensions by **source, tenant, channel, version, time, transaction type**, and factors affecting business decisions.
3. Compute **numerators, denominators, and rates per segment**, then aggregate with proper weights; distinguish macro averages, weighted averages, and quantiles.
4. Recognize how shifts in data composition can create **Simpson's paradox** when comparing periods.
5. Write SQL and Java to measure, isolate, alert on, and handle failing segments, including small or empty segments.
6. Design reporting and monitoring rules combining overall metrics with critical business segments.

## 1. Why Can Global Metrics Be Misleading?

Consider an illustrative dataset of **normalized, deduplicated logical events**. An event passes if data is ready for the decision system **within 5 minutes** of occurrence; missing or inverted timestamps count as **failing**.

| Source | Total Eligible Events | Within 5 Minutes | Failed | Pass Rate |
| --- | ---: | ---: | ---: | ---: |
| WEB | 9,900 | 9,801 | 99 | **99.00%** |
| POS | 100 | 20 | 80 | **20.00%** |
| **Overall** | **10,000** | **9,821** | **179** | **98.21%** |

The overall rate is computed by event counts, not by taking a simple average of group percentages:

\[
\text{Overall pass rate}
=\frac{9\,801+20}{9\,900+100}\times100\%
=98.21\%.
\]

If a preliminary pipeline-wide requirement is **at least 98%**, the global figure **passes**. Yet out of **100 POS events**, **80 events failed**. If POS serves in-store checkout decisions, reporting "pipeline is at 98%" is insufficient to declare the system safe for that use case.

### Three Different Conclusions from the Same Data

- **Global level:** 98.21% of events pass under the current definition; if the 98% overall threshold is approved, the global metric passes.
- **Segment level:** POS is at 20%, far below WEB at 99%; assess whether POS shares the same SLA as WEB or has an approved exception.
- **Impact level:** failed events are 99 in WEB and 80 in POS. WEB has **more absolute failures**, whereas POS has a **much higher failure rate**; both views matter when prioritizing remediation.

A high global metric **does not allow concluding every segment passes**. Nor do segment metrics alone prove root cause: POS delays could stem from devices, network links, sync schedules, timestamp configuration, or a different processing path.

## 2. Choosing Segmentation Dimensions Based on Purpose

A **segment** is a subset defined by one or more attributes relevant to the data quality question. Segmentation should reflect **how data is produced, transformed, consumed, and impacted when defective**.

| Segmentation Axis | Question to Answer | Example Issue Exposed |
| --- | --- | --- |
| `source_system` | Which source system concentrates the errors? | POS is delayed while WEB is stable. |
| `tenant_id` / enterprise client | Does one tenant have issues while the rest do not? | One partner frequently sends missing IDs. |
| `channel` / ingestion method | How do API, batch, and streaming differ? | Batch sends accurate data, but too late for near-real-time needs. |
| `event_type` / transaction type | Do rules depend on business type? | Refund transactions are allowed negative amounts. |
| Schema / app / connector version | After which version did errors begin? | New currency code not yet mapped. |
| Region / operating unit | Do errors occur only at specific stores or regions? | Devices at one store lost connectivity. |
| Hour / day / operational shift | When do errors spike; do they align with jobs? | Lag spikes during end-of-day batch runs. |
| Lifecycle state | Do creates, updates, cancellations, or refunds differ? | Payment status inconsistent during updates. |
| Age and transaction value | Do errors concentrate in high-risk buckets? | High-value orders have high reconciliation mismatch rates. |

Select segments by three criteria: **meaningful for intended use**, **likely to guide concrete action**, and **measured on reliable columns**. Avoid slicing by every available column just to hunt for a standout number; too many segments trigger random false alerts and obscure ownership.

### 2.1. Segmentation Must Match the Right Grain and Key

Suppose `order_events` holds one row per **logical event**; `orders_current` holds one row per **current order**; `order_lines` holds one row per **product line**.

- Timely event rate uses **eligible logical events** as denominator.
- Snapshot duplicate order rate uses the **order** business key, such as `(tenant_id, source_system, order_id)`.
- Duplicate line-item rate must use the **line-item** key, likely including `line_id`.
- When evaluating re-sent source events, separate **physical ingestion attempts** from **logical events** after verifying `event_id`.

If one entity appears across multiple segments due to multi-row data or overlapping classifications, **do not sum distinct entity counts across segments**. For example, unique customers per channel cannot be summed to obtain system-wide unique customers if a customer buys on both WEB and POS.

### 2.2. Keep Missing-Metadata Segments Separate

If `source_system` is blank, do not drop those rows from the denominator and report that every source passes. Create an **UNKNOWN_SOURCE** group, track attribute completeness separately, and investigate which upstream sent missing metadata.

If a segment has **zero records** in the period, its rate is **undefined** (`NO_DATA`), never 100%. A source that completely stops sending events can make the remaining sources look healthier while the system suffers severe data loss.

## 3. Formulas for Segmented Metrics

For segment \(g\), let:

- \(N_g\): total **eligible entities** of the segment in the measurement period.
- \(P_g\): entities in the segment **passing** the defined rule.
- \(F_g=N_g-P_g\): entities **failing**, if the rule has exactly two outcomes (pass/fail).
- \(r_g=P_g/N_g\) for \(N_g>0\): segment pass rate.

When segments are **disjoint**, cover the full scope, and all use the **same pass definition**:

\[
r_{\text{overall}}
=\frac{\sum_g P_g}{\sum_g N_g}
=\frac{\sum_g N_g r_g}{\sum_g N_g}.
\]

This is a **denominator-weighted average**, not an unweighted mean of segment rates. In our example:

\[
\text{Simple average}=(99\%+20\%)/2=59.5\%
\]

which differs from **98.21%** because the two segments differ in size.

| Summary Statistic | How It Is Computed | When to Use |
| --- | --- | --- |
| **Overall entity-weighted rate** | Total passing / total eligible. | Measuring the status of a **randomly chosen event** in the observed population. |
| **Macro-average across segments** | Mean of segment rates, when giving **equal weight to each segment** makes sense. | Monitoring fairness across sources/partners; must label explicitly as *macro average*. |
| **Worst rate among critical segments** | Minimum rate across designated segments, with denominator. | When no critical source is allowed severe degradation. |
| **Absolute error count** | \(F_g\) and \(\sum_gF_g\) if segments are disjoint. | Capacity planning for fixing errored records/customer impact. |
| **Latency quantiles p95/p99** | Computed from **latency values of all eligible records**. | Detecting distribution tails; **never average segment p95s** for system-wide p95. |

**Important condition:** if segments use different thresholds for different needs (e.g., 24h batch vs. 5m realtime), define the combined metric clearly as "meets the SLA applicable to the record," and also report each SLA separately. Never compare a "within 5 minutes" rate against a "within 24 hours" rate as if measuring the same timeliness standard.

### Three Values to Always Pair with Percentages

1. **Denominator and failure count:** 1/2 failing is 50%, which has a very different impact from 5,000/10,000 failing.
2. **Ineligible / unmeasurable record count:** invalid timestamps or missing references must never be silently dropped.
3. **Cutoff time and scope:** late arrivals, backfills, or filter changes can alter metrics without source quality changing.

## 4. When Overall Quality Improves While Every Segment Worsens: Simpson's Paradox

This issue does not occur only across sources in **a single period**. When segment mix shifts over time, the overall rate can move in the opposite direction of every individual segment—a phenomenon known as **Simpson's paradox**.

Suppose two sources have the following on-time rates across two days:

| Period | Source | Total Events | On Time | Rate |
| --- | --- | ---: | ---: | ---: |
| Day 1 | WEB | 100 | 98 | **98%** |
| Day 1 | POS | 900 | 810 | **90%** |
| **Day 1** | **All** | **1,000** | **908** | **90.8%** |
| Day 2 | WEB | 900 | 873 | **97%** |
| Day 2 | POS | 100 | 89 | **89%** |
| **Day 2** | **All** | **1,000** | **962** | **96.2%** |

From Day 1 to Day 2:

- WEB **dropped 98% → 97%**.
- POS **dropped 90% → 89%**.
- Overall system **rose 90.8% → 96.2%** because volume shifted from POS to WEB, which has a higher baseline pass rate.

Looking only at the overall rate, operations might announce "quality improved by 5.4 percentage points," while **both sources actually degraded by 1 percentage point**.

### 4.1. Fixed-Mix (Standardized) Comparison

A useful complement is normalizing to **fixed reference weights** chosen for the analysis purpose, such as 50% WEB and 50% POS:

| Metric | Day 1 | Day 2 | Change |
| --- | ---: | ---: | ---: |
| Overall rate under actual mix | 90.8% | 96.2% | **+5.4 pp** |
| Standardized rate: 0.5 × WEB + 0.5 × POS | **94%** | **93%** | **−1 pp** |

**50/50 weights are illustrative only.** In practice, choose a sensible reference mix (e.g., base period, planned volume, business risk exposure) and keep it stable across comparisons. The standardized rate answers a **different** question from the actual observed rate; display both with an explanation of each.

**Lesson:** whenever a dashboard shows a major shift, inspect **per-segment rates**, **segment volumes**, and **overall mix** together. Never infer root cause solely from an overall rate chart.

## 5. Reproducible Segmentation Analysis Workflow

~~~mermaid
flowchart TD
    A[Business purpose and risks] --> B[Lock grain, key, scope, cutoff time]
    B --> C[Define numerator, denominator, and pass condition]
    C --> D[Measure global + per-segment + missing-label group]
    D --> E[Check sample size, mix shares, and mix shifts]
    E --> F{Any risky or anomalous segment?}
    F -->|Yes| G[Isolate source, version, time, business type]
    F -->|No| H[Monitor and compare next period]
    G --> I[Reconcile source, logs, rules, and root cause]
    I --> J[Prioritize fix, quarantine/source fix/backfill]
    J --> H
~~~

An analysis run should follow this order:

1. **Lock the question:** e.g., "Do all sources feeding fraud detection meet the 5-minute threshold?"
2. **Lock grain and entity:** one distinct logical event; duplicate deliveries handled per rules, never confused with raw ingestion attempts.
3. **Lock pass condition:** ready time minus event time between 0 and 5 minutes; missing or inverted timestamps tagged as separate errors.
4. **Lock denominator:** all logical events in scope that **should have been evaluated**, while also publishing unobserved/untraceable counts.
5. **Segment:** start with source and time, then expand to tenant, event_type, and version when a segment shows degradation.
6. **Verify comparability:** identical exclusions, timezone, interval, source contract, rule version, and cutoff time.
7. **Record evidence and decisions:** metrics, denominators, affected segments, approved thresholds, owner, verification steps, and post-fix monitoring.

## 6. SQL: Computing Global and Per-Source Rates with One Rule

Using PostgreSQL, table `order_events_dedup` has **one row per logical event** with columns:

~~~text
tenant_id TEXT
source_system TEXT
event_id TEXT
channel TEXT
event_type TEXT
event_at TIMESTAMPTZ
ready_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
order_id TEXT
customer_id TEXT
currency TEXT
total_amount NUMERIC(14,2)
~~~

**Assumptions:** key `(tenant_id, source_system, event_id)` is verified and deduplicated; `event_at` is guaranteed by the source in this normalized table; `ready_at` is when data is **actually ready for the target consumer**. If `event_at` can be missing, measure **`event_at` missing rate at ingestion before filtering**. Events lacking `ready_at` at cutoff count as **failing**. The date range is Vietnam time, upper bound **exclusive**.

### 6.1. Query for Per-Source Rates with Total Row

~~~sql
WITH scoped AS (
    SELECT
        COALESCE(
            NULLIF(BTRIM(source_system), ''),
            '__MISSING_SOURCE__'
        ) AS source_group,
        event_at,
        ready_at
    FROM order_events_dedup
    WHERE event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), flagged AS (
    SELECT
        source_group,
        CASE
            WHEN ready_at IS NULL OR ready_at < event_at THEN 0
            WHEN ready_at <= event_at + INTERVAL '5 minutes' THEN 1
            ELSE 0
        END AS on_time,
        CASE
            WHEN ready_at IS NULL OR ready_at < event_at THEN 1
            ELSE 0
        END AS invalid_or_missing_ready_at
    FROM scoped
)
SELECT
    CASE WHEN GROUPING(source_group) = 1
         THEN '__TOTAL__' ELSE source_group END AS group_name,
    COUNT(*) AS eligible_events,
    COALESCE(SUM(on_time), 0) AS on_time_events,
    COUNT(*) - COALESCE(SUM(on_time), 0) AS failed_events,
    COALESCE(SUM(invalid_or_missing_ready_at), 0)
        AS invalid_or_missing_ready_at_events,
    ROUND(
        100.0 * SUM(on_time) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_pct
FROM flagged
GROUP BY ROLLUP(source_group)
ORDER BY GROUPING(source_group), source_group;
~~~

**Key points to read correctly:**

- `ROLLUP(source_group)` emits **each source plus the total row** from the exact same `flagged` set and **exact same pass condition**; the total row is labeled `__TOTAL__`.
- Each event contributes **once to one source group**. Under disjoint groups, the sum of `eligible_events` across segments equals the total row's denominator.
- `__MISSING_SOURCE__` is kept as its own group. Never silently drop rows missing source to inflate pass rates.
- `invalid_or_missing_ready_at_events` reveals how many events could not have latency verified due to missing or inverted timestamps; they are counted in `failed_events` to prevent false passes. You can further split "missing" and "inverted" into separate rules.
- With a 1-day window and 06:00 next-day cutoff, note that events **not yet present in the dedup table** are absent from this denominator; to evaluate record completeness, reconcile against a source manifest or list.
- **Metrics are measured by occurrence time**; events arriving very late after cutoff can alter the period's results upon rerun. Record `as_of` and backfill/closing policies.

**Threshold note:** the 5-minute threshold is illustrative. If WEB and POS have different SLA contracts, define metrics against each SLA and state that clearly before computing a total row.

### 6.2. Two-Dimensional Drill-Down: Source × Channel

After identifying POS as a segment needing attention, slice further by channel to isolate the impacted area. Never treat very small segments as conclusive proof of root cause.

~~~sql
WITH scoped AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__MISSING_SOURCE__') AS source_group,
        COALESCE(NULLIF(BTRIM(channel), ''),
                 '__MISSING_CHANNEL__') AS channel_group,
        event_at, ready_at
    FROM order_events_dedup
    WHERE event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
)
SELECT
    source_group,
    channel_group,
    COUNT(*) AS n,
    COUNT(*) FILTER (
        WHERE ready_at IS NOT NULL
          AND ready_at >= event_at
          AND ready_at <= event_at + INTERVAL '5 minutes'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE ready_at IS NULL OR ready_at < event_at
    ) AS bad_timestamp,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ready_at IS NOT NULL
              AND ready_at >= event_at
              AND ready_at <= event_at + INTERVAL '5 minutes'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS pass_pct,
    CASE WHEN COUNT(*) < 50 THEN 'REVIEW_SMALL_SAMPLE'
         ELSE 'SUFFICIENT_VOLUME_FOR_SCREENING'
    END AS volume_note
FROM scoped
GROUP BY source_group, channel_group
ORDER BY n DESC, source_group, channel_group;
~~~

The **50-record** cutoff is a **suggested screening convention**, not a universally valid statistical threshold. Small groups must still be displayed and may require immediate investigation if involving monetary errors, fraud, or critical partners. For small segments, use multi-day pooled windows, confidence intervals, targeted sample audits, and qualitative evidence rather than declaring fluctuating rates a confirmed improvement or degradation.

### 6.3. Segmenting Other Quality Dimensions

The methodology is the same, while **pass definition, grain, and denominator differ**:

| Dimension | Suggested Rule | Segments to Compare | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Completeness** | Orders requiring customer contact have `customer_id` per rule. | Source × customer type, channel, tenant. | Guest checkout NULL is automatically an error. |
| **Validity** | `currency` in supported catalog; amount matches transaction type. | Source × event_type × schema_version. | Positive amount means accurate amount. |
| **Accuracy** | Collected amount matches reconciled transaction within approved tolerance. | Source × currency × payment method. | Unreconciled means accurate by default. |
| **Consistency** | Order status and payment status do not conflict past allowed sync lag. | Source × lifecycle × update age. | Two systems differing at an arbitrary instant are definitely wrong. |
| **Uniqueness** | One business key in snapshot has one row; event replay causes no duplicate processing. | Tenant × source_system × batch/hour. | One order with multiple line items is a duplicate order. |
| **Timeliness** | Event ready within the segment's SLA. | Source × stream type × hour/version. | Fast ingestion means ready for consumers. |

For accuracy and record completeness, source and target reconciliation groups **must align on key, scope, and cutoff time**. Without a source expected-event list, the target table alone cannot prove "100% of events arrived."

## 7. Java: Aggregating Segment Rates and Recording Missing Segments

When controlling quality inside a Java pipeline, aggregate counts per source after records receive consistent **pass/fail** results from a rule. Example in Java 17+:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

record Observation(String source, boolean passed) {}

final class QualityBySource {
    static final class Counter {
        long total;
        long passed;
        void add(boolean ok) {
            total++;
            if (ok) passed++;
        }
        Double rate() {
            return total == 0 ? null : (100.0 * passed / total);
        }
    }

    static Map<String, Counter> summarize(List<Observation> events) {
        Map<String, Counter> groups = new TreeMap<>();

        // List of sources contractually expected to emit data.
        groups.put("WEB", new Counter());
        groups.put("POS", new Counter());

        for (Observation e : events) {
            String group = (e.source() == null || e.source().isBlank())
                    ? "__MISSING_SOURCE__" : e.source();
            groups.computeIfAbsent(group, ignored -> new Counter())
                  .add(e.passed());
        }
        return groups;
    }

    static String decision(Counter c, double targetPct) {
        if (c.total == 0) return "NO_DATA";
        if (c.total < 50) return "REVIEW_SMALL_SAMPLE";
        return c.rate() >= targetPct ? "PASS" : "FAIL";
    }
}
~~~

Key design takeaways:

- `Counter` keeps **numerator and denominator**, because storing percentages alone prevents proper aggregation.
- Expected sources (WEB/POS) are initialized with denominator 0; an absent source is flagged **NO_DATA** rather than passing at 100%.
- The 50-record threshold and `targetPct` must be configured per business decision; small segments require human review rather than automatic pass. For critical risks, even one bad record can trigger an alert.
- The function assumes **each observation is a unique eligible entity**. If ingestion replays events, enforce idempotency before aggregating. In distributed systems, multiple partitions require counter merging or consistent state storage; this sample illustrates single-process logic.
- Completeness of every source is not verified merely by seeding `WEB`/`POS`: compare counts and delivery deadlines against manifests or source contracts when checking completeness.

## 8. Designing Dashboards and Alerts to Prevent Masking Local Defects

Dashboards should place **overall and critical segments side by side** while displaying sample sizes. Suggested layout:

| Panel | Required Content | Question Answered |
| --- | --- | --- |
| Overview | Overall pass/fail, denominator, period, threshold, and count of no-data segments. | Where does the whole system stand? |
| Segment table | Each source/tenant: total, passed, failed, rate, status, trend. | Which segment is failing and how much is impacted? |
| Critical segments | Segments required to meet individual thresholds regardless of overall rate. | Is there a hotspot needing publication block or immediate investigation? |
| Time-series charts | Event volume and error rate by hour, segment, version. | Did errors start after a deployment or during a specific shift? |
| Measurement quality | UNKNOWN group, missing timestamps, NO_DATA groups, quarantined records. | Are "good" metrics caused by dropped data? |
| Traceability | rule_id, as_of, query_version, owner, issue_id, and reference source. | Can this be reproduced and fixed? |

### Multi-Condition Alerting

You can define the following alert types; all numbers in the examples are **thresholds requiring approval**, not automatic standards:

1. **Global threshold:** overall pass rate below 98% in a 15-minute window.
2. **Per-segment threshold:** a **critical** source drops below its own threshold.
3. **Absolute error count:** critical errors exceed allowed limit, even if the overall percentage stays high.
4. **Segment data loss:** an expected source emits no events in a period, or volume falls below commitment.
5. **Baseline anomaly:** a segment sees a jump in error rate, p95/p99 latency, or unusual distribution shift post-release.

Prevent alert fatigue using **sustained breach durations**, **owner routing**, alert deduplication, and seasonality awareness. Conversely, never hide high-impact defects behind a rigid minimum sample-size filter.

### Prioritizing Remediation Where Errors Originate

Suppose overall is 98.21%, WEB is 99%, and POS is 20%:

- Investigate the **POS source** first to verify sync mechanisms and actual readiness time; this segment shows severe degradation.
- Simultaneously analyze the **99 failed WEB events**, since WEB has a higher absolute error count than POS. That could be a separate connectivity blip.
- When late or critically errored records are found, store reference key, source, timestamp, rule version, and **quarantine/retry/backfill** state; fix the pipeline without silently deleting raw data.
- After remediation, re-measure with the **same definition**, by segment and overall; report changes in volume, mix, thresholds, and denominators.

## 9. Pitfalls When Analyzing Segmented Data

| Pitfall | Consequence | How to Avoid |
| --- | --- | --- |
| Monitoring only global average rates. | Small but badly broken sources are masked. | Monitor critical segments and hotspots regardless of global numbers. |
| Taking simple mean of segment rates as dataset rate. | Wrong when segment sizes differ. | Sum **numerators/denominators** or weight by denominator. |
| Summing unique users across overlapping segments. | Double-counts users active in multiple segments. | Aggregate distinct entities from raw grain or proper set union. |
| Comparing two periods without checking mix shifts. | Apparent overall improvement while every segment worsens. | Compare per segment and compute fixed-mix reference metrics. |
| Averaging p95/p99 across segments for system p95/p99. | Distorts true latency distribution. | Recompute quantiles on raw data or use mergeable sketch algorithms. |
| Dropping rows missing `source_system`/timestamp. | Artificially inflates pass rates; hides defects. | Report UNKNOWN segment and ineligible counts. |
| Defaulting empty segments to 100% pass. | Misses sources that stopped sending data. | Use NO_DATA status and expected-volume reconciliation. |
| Over-slicing down to 1–2 rows and drawing conclusions. | Rates swing randomly. | Show counts, confidence intervals, or pool periods; check business risk. |
| Treating every statistical outlier as a business error. | False alerts, dropping valid data. | Verify against contracts and authoritative sources. |
| Treating 100% pass on arrived rows as complete data. | Fails to notice events lost at source. | Reconcile manifests, sequences, and backfills. |
| Using one threshold for both realtime and batch. | Misjudges suitability for use. | Assign SLAs by stream type, needed delivery time, and risk level. |

## 10. Practice Exercise

A system has three event sources on a given day. Illustrative rule: a logical event passes timeliness if data is ready within at most **5 minutes**; all sources serve the same task and share the same threshold.

| Source | Total Events | On Time |
| --- | ---: | ---: |
| WEB | 8,000 | 7,920 |
| POS | 150 | 75 |
| PARTNER | 850 | 816 |

**Questions**

1. Compute the pass rate for each source and the whole system, and the failed event count per source.
2. Suppose the global threshold is **97%** and each critical source must also meet **97%**. Do the global and per-source conclusions agree?
3. If PARTNER suddenly sends zero events while the other two sources perform well, can we conclude the pipeline is healthy because the overall pass rate is high? What else must be measured?
4. Choose two further segmentation dimensions to isolate POS issues. Explain why those dimensions enable concrete action.
5. When comparing rates across two days where the WEB/POS volume mix shifts sharply, explain how to avoid misinterpretation.
6. Explain why summing `COUNT(DISTINCT customer_id)` per source may not equal unique customers across the entire system.

### Suggested Answers

1. WEB: 7,920/8,000 = **99%**, **80** failed. POS: 75/150 = **50%**, **75** failed. PARTNER: 816/850 = **96%**, **34** failed. Whole system: **9,000** total events, **8,811** on time, rate **97.90%**, **189** failed.
2. **Global threshold passes** since 97.90% ≥ 97%; segment thresholds fail at **POS** (50%) and **PARTNER** (96%). A passing global result does not override critical segment requirements.
3. **No.** You must know which sources **are expected to emit data**, expected event count/manifest from PARTNER, delivery deadlines, connection status, and quarantined counts. Zero data is not 100% pass.
4. Slice by **event hour** to see which shift POS lags during, and by **connector version / store ID** to find newly deployed or offline stores. Include denominator and cutoff time for each slice.
5. Compare rates **within each source**, source volumes, and mix shares across both days; compute a **fixed-weight standardized metric** if the goal is isolating structural mix effects.
6. Because a single customer can appear across multiple sources; per-source customer sets **overlap**, so summing separate `DISTINCT` counts counts multi-channel customers multiple times.

## Key Takeaways

- A **globally passing** metric does not prove **every important business segment passes**.
- Always report **numerator, denominator, rate, absolute error count, scope, cutoff time, and missing-data groups** together.
- The overall rate must be computed from **total passing / total eligible** across disjoint segments; never average segment percentages arbitrarily.
- **Shifts in segment mix** can raise the overall rate even when **every segment declines**; inspect segment rates and reference-mix metrics too.
- Latency quantiles must be computed on the **raw distribution**, while record completeness, accuracy, and consistency require **contracts and source reconciliation data**.
- In `DATA_QUALITY`, segmentation supports anomaly detection, prioritizing broken sources, validating rules in **SQL/Java**, managing defective records, and monitoring pipelines aligned with **intended use**.
