# Setting Acceptance Levels Based on Risk and Purpose of Use

**Good enough for what, for whom, and at what risk?** This question must be answered before setting quality thresholds. The exact same order dataset can be good enough for observing daily sales trends, yet unsafe for closing revenue, calculating refunds, or making per-customer decisions.

In the **Evaluation Context** chapter of the **DATA_QUALITY** module, we learn how to turn data-usage needs into **measurable, verifiable acceptance levels**. Quality is examined across six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. The focus is using data profiling, SQL/Java rules, monitoring metrics, risk analysis, and error handling to decide whether data should be released.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a single overall quality percentage is insufficient to decide whether data is usable.
2. Identify purpose of use, grain, consumers, harm severity, and reversibility before setting thresholds.
3. Choose appropriate metrics and acceptance thresholds across all six quality dimensions; distinguish **blocking**, **warning**, and **monitoring** thresholds.
4. Write SQL measuring errors per processing window and comparing against thresholds; implement release decisions via clean Java logic.
5. Handle quarantined bad data, time-bound exceptions, trend monitoring, and evidence-based threshold adjustments.

## 2. "Meeting Quality" Must Be Bound to a Specific Decision

Suppose a file contains **100,000 orders**, of which 50 miss `customer_id`. Customer ID completeness is **99.95%**:

- For a total-orders report **not grouped by customer**, missing IDs may be temporarily acceptable if key metrics are unaffected.
- For computing **unique customer counts**, 50 orders without IDs can skew results; inspect impact scale and calculation rules.
- For **sending personalized notifications** or reconciling per-customer transactions, records missing `customer_id` may be barred from entering the workflow.

Conversely, **one single duplicated order** barely moves overall quality percentages, yet can cause payment or refund amounts to be double-counted. Thus, "99.95% pass" does not mean every usage is safe.

### 2.1. Distinguishing Four Concepts

| Concept | Question Answered | Example |
|---|---|---|
| **Rule** | What condition must data satisfy? | `order_id` is non-blank and unique within a period. |
| **Metric** | How many errors, at what rate? | Duplicate key count, missing customer ID rate. |
| **Acceptance threshold** | What measured level is permitted for the chosen purpose? | Duplicate keys = 0; missing customer ID rate ≤ 0.2% for summary reporting. |
| **Violation action (gate/action)** | What must the pipeline do? | Block release, quarantine failing rows, raise alert, or log only. |

A complete **acceptance criterion** should specify: target dataset, purpose, metric and formula, scope/denominator, time window, threshold and comparison operator, severity, action, owner, and effective version.

Vague example: "Customer data must be over 99% complete."

Verifiable example:

> For the daily order operations report, on `PAID` records within each `batch_id`, the missing `customer_id` rate must be **≤ 0.2%** (counted once per source row). If exceeded, flag and alert the data owner; exclude rows missing IDs from unique-customer counts. Revenue reports release only if mandatory rules on amounts and order keys all pass.

## 3. Assess Risk Before Picking Numbers

Risk is the consequence of **wrong decisions caused by bad data**, not merely the count of `NULL` values. To assess it, ask:

1. **Purpose of use:** does data feed exploration, dashboards, operational dispatch, billing, compliance, or automated decisions?
2. **Affected parties:** an internal report, specific customers, large monetary sums, or company-wide operations?
3. **Impact severity:** can discrepancies cause financial loss, user harm, wrong decisions, or obligation breaches?
4. **Likelihood and detectability:** is the error likely to happen, slip across stages, and go unnoticed before use?
5. **Reversibility:** can tomorrow's report simply be restated, or were funds already disbursed / decisions delivered to customers?
6. **Exposure scope:** how many records, monetary value, customer segments, and duration are affected?

You can use a **likelihood × impact** matrix (1–3 each) to prioritize controls. This score is a **prioritization aid**, not a calculated loss probability or the sole basis for acceptance levels.

| Impact / Likelihood | Low (1) | Medium (2) | High (3) |
|---|---:|---:|---:|
| Low (1) | 1 | 2 | 3 |
| Medium (2) | 2 | 4 | 6 |
| High (3) | 3 | 6 | 9 |

For instance, a delimiter typo in a free-text description might warrant only a warning. Wrong payment amounts, duplicated transaction keys, or mislinked customer records may require **strict blocking**, even at tiny error rates. Mandatory rules from law, contracts, safety, or security cannot have thresholds relaxed merely because violations are few.

### 3.1. Three Purposes, Three Policies

| Purpose of Use | Sensitive Fields or Failures | Direction for Acceptance Levels |
|---|---|---|
| Period-end revenue / payment reconciliation | Amounts, transaction keys, ledger match | **0** orders with missing/wrong amounts, **0** duplicate keys, **0** unexplained variances; block release on breach. |
| Daily operational dashboard | Order counts, statuses, event timestamps | Order keys must be unique to avoid double-counting; non-KPI fields may carry small warning tolerances; set latency SLAs. |
| Exploratory analysis | Distributions, features, trends | Can use flagged subsets excluding bad rows under explicit rules; disclose drop rates, sample bias, and conclusion limits. |

These tiers are **design guidance**, not universal templates. Even inside a dashboard, if one KPI drives partner payouts, its risk matches financial processes. Classify by the **actual decision made**, not the tool or table name.

## 4. Mapping Six Quality Dimensions to Consequences and Metrics

| Quality Dimension | Business Question | Suggested Metric | When Is Risk High? |
|---|---|---|---|
| **Completeness** | Are rows or essential fields missing? | Missing `customer_id` rate; source orders absent from target | Missing revenue/receivables, dropped actionable events |
| **Validity** | Do values fit types, domains, and business rules? | Count of `amount_vnd ≤ 0`; share of `status` outside allowed enum | Invalid values skew decisions or crash downstream jobs |
| **Accuracy** | Do values reflect real-world truth? | Amount variances vs. authoritative payment source; label error rate on audited sample | Misbilling, misclassifying users, corrupting KPIs |
| **Consistency** | Do tables and systems agree? | Mismatched source/target rows; total amount deltas; relation violations | One system says "paid," another says "unpaid" |
| **Uniqueness** | Are entities/events duplicated? | Excess business keys; duplicate order rate | Double payout, double notification, or double reward |
| **Timeliness** | Does data arrive before decision deadlines? | `p95` latency, data age, rows exceeding SLA | Real-time decisions made on stale state |

**Completeness** does not prove **accuracy**; records 100% populated can still carry wrong amounts. Likewise, matching `YYYY-MM-DD` formatting does not prove the event date is truthful. Each dimension needs fitting rules and, wherever possible, independent verification.

Stratify checks by **field criticality** (mandatory, KPI-essential, optional), **segment** (source, region, customer, product), and **time**. A low system-wide error rate can conceal severe failure in a small slice.

## 5. Practical Scenario: A Batch of Paid Orders

Suppose there is an input table `raw_paid_orders` and a settlement ledger `payment_ledger`. Data loads in daily batches:

```text
raw_paid_orders  ──► profiling + mandatory checks ──► record classification
                                                               │
                       payment_ledger                          ▼
                             │                           valid records
                             └──► reconcile ◄──────────────────┘
                                         │
                              apply purpose-based policy
                                  /        |         \
                               PASS       WARN       BLOCK
                                │          │           │
                             release    release*    do not release
                                        + alert     + fix / rerun

* Only when policy permits, with flags and stated impact scope.
```

**Assumed data contract**:

- `raw_paid_orders(batch_id TEXT, order_id TEXT, customer_id TEXT, amount_vnd NUMERIC(18,2), status TEXT, source_updated_at TIMESTAMPTZ, ingested_at TIMESTAMPTZ)`: each row is one paid order emitted by the source in a batch. `order_id` after trimming must be non-blank and unique per batch; `status` must equal `PAID`; `amount_vnd > 0`. Customers may omit `customer_id` in certain guest flows depending on purpose.
- `payment_ledger(batch_id TEXT, order_id TEXT, settled_vnd NUMERIC(18,2))`: in this exercise, each order has **exactly one** completed settlement entry, and `settled_vnd` must equal `amount_vnd`. This is the **assumed authoritative reconciliation source**.
- `source_updated_at` is when the source updated; `ingested_at` is when the pipeline ingested it. In this exercise, the table holds a single day's batch without multi-version CDC rows.

This contract is illustrative. In real systems, orders can have multiple payments or partial captures; reconciliation must then match **sums of valid entries under the exact definition**, rather than forcing `payment_ledger` to one row. SQL examples below target **PostgreSQL 15+**; `$1` is the `batch_id` parameter supplied by the application.

### 5.1. Measuring Error Scale and Rates at Source in SQL

```sql
WITH scoped AS (
    SELECT *
    FROM raw_paid_orders
    WHERE batch_id = $1
),
metrics AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(order_id), '') IS NULL
        ) AS missing_order_id,
        COUNT(NULLIF(BTRIM(order_id), ''))
          - COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
            AS duplicate_order_id_excess,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(customer_id), '') IS NULL
        ) AS missing_customer_id,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL OR amount_vnd <= 0
        ) AS invalid_amount,
        COUNT(*) FILTER (
            WHERE status IS DISTINCT FROM 'PAID'
        ) AS invalid_status,
        COUNT(*) FILTER (
            WHERE source_updated_at IS NULL OR ingested_at IS NULL
        ) AS missing_timestamps,
        COUNT(*) FILTER (
            WHERE ingested_at < source_updated_at
        ) AS negative_latency,
        PERCENTILE_CONT(0.95) WITHIN GROUP (
            ORDER BY EXTRACT(
                EPOCH FROM (ingested_at - source_updated_at)
            ) / 60.0
        ) FILTER (
            WHERE source_updated_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND ingested_at >= source_updated_at
        ) AS p95_ingest_latency_minutes
    FROM scoped
)
SELECT
    *,
    ROUND(
        100.0 * missing_customer_id / NULLIF(total_rows, 0), 4
    ) AS missing_customer_pct,
    ROUND(
        100.0 * duplicate_order_id_excess / NULLIF(total_rows, 0), 4
    ) AS duplicate_excess_pct
FROM metrics;
```

Interpretation:

- `missing_order_id` covers both `NULL` and whitespace-only strings.
- `duplicate_order_id_excess` counts **excess rows for non-blank keys**, not the number of duplicated key groups. E.g., 3 rows sharing a key create **2** excess rows.
- One row can fail multiple rules, so never sum error-count columns and call it the count of **distinct failing records**. For a failing-record rate, compute a row-level `is_invalid` flag via logical OR.
- If `total_rows = 0`, rates return `NULL`: a **no-data** state checked separately against schedules/manifests, never treated as 100% pass.
- `p95` evaluates valid timestamps only. `missing_timestamps` and `negative_latency` must be checked separately; never ignore them to make latency metrics look cleaner.

### 5.2. Reconciling Monetary Accuracy Against Authoritative Source

Before joining, verify **both tables have unique keys within the batch**. Duplicate keys cause a JOIN to multiply rows and distort mismatch counts. After passing key and mandatory-value checks, run:

```sql
WITH source_orders AS (
    SELECT order_id, amount_vnd
    FROM raw_paid_orders
    WHERE batch_id = $1
),
ledger AS (
    SELECT order_id, settled_vnd
    FROM payment_ledger
    WHERE batch_id = $1
)
SELECT
    COUNT(*) FILTER (
        WHERE s.order_id IS NOT NULL AND l.order_id IS NULL
    ) AS source_only,
    COUNT(*) FILTER (
        WHERE l.order_id IS NOT NULL AND s.order_id IS NULL
    ) AS ledger_only,
    COUNT(*) FILTER (
        WHERE s.order_id IS NOT NULL AND l.order_id IS NOT NULL
          AND s.amount_vnd IS DISTINCT FROM l.settled_vnd
    ) AS mismatched_amount_rows
FROM source_orders AS s
FULL OUTER JOIN ledger AS l ON s.order_id = l.order_id;
```

Assuming **every input order in the batch is settled**, `source_only` and `ledger_only` must equal 0. If deferred payments or delayed ledger postings exist by design, align the *reconciliation window* and finalize only after the defined cutoff. On mismatches, persist `order_id`, source amount, ledger amount, and cause for traceability. If both tables inherit the same upstream bug, internal reconciliation can "match yet be wrong"; add independent audit checks when risk is high.

### 5.3. Context-Based Threshold Example

Suppose a batch has **10,000 rows** and checks return:

| Metric | Observed | Rate over 10,000 Rows |
|---|---:|---:|
| Missing `customer_id` | 12 | 0.12% |
| Excess duplicate `order_id` rows | 2 | 0.02% |
| Null or non-positive `amount_vnd` | 1 | 0.01% |
| Variance vs. `payment_ledger` after resolving duplicate keys and valid checks | 3 | 0.03% |
| `p95` ingestion latency | 8 minutes | Not applicable |

Two sample policies:

| Rule | Period-End Financial Report | Operational Summary Dashboard |
|---|---|---|
| Duplicate order keys | Max **0**; breach → **BLOCK** | Max **0** if counting orders; breach → **BLOCK** until deduplicated |
| Invalid amount | Max **0**; **BLOCK** | Max **0** if showing revenue; **BLOCK** |
| Reconciliation amount variance | Max **0**; **BLOCK** | Max **0** if using monetary KPIs; **BLOCK** |
| Missing customer ID | Per specific identity and calculation needs | Max **0.2%**, **WARN**; exclude missing-ID rows from unique-customer counts |
| `p95` latency | Per signed close deadline, e.g., complete by 09:00 next day | Max **10 minutes**, **WARN** if over SLA |

With those results, **the financial report must BLOCK** due to duplicate keys, invalid amounts, and reconciliation mismatches. Any dashboard displaying **revenue or order counts** must also BLOCK right now, even though missing `customer_id` and `p95` pass individually. After resolving mandatory defects and re-reconciling, the dashboard may release per policy, accompanied by customer-field warnings if still present.

**Never average metrics to offset critical failures.** A violated `BLOCK` rule must keep the `BLOCK` decision even when every other metric looks spotless.

## 6. From Thresholds to Release Decisions

A policy may define **three action tiers**:

- **BLOCK:** Do not release affected data. Applies to critical correctness breaches like duplicate payments, wrong amounts, lost required records, or empty batches.
- **WARN:** May release within approved scope; document impact level, failing metrics, owner, and remediation plan. Never use `WARN` to bypass mandatory constraints.
- **OBSERVE:** Log and monitor trends for signals not yet impacting the target decision; escalate if trends shift or cross thresholds.

### 6.1. Versioned Policy Format

An example configuration record (illustrative only, **not** lesson metadata):

```yaml
policy_id: paid-orders-operations-v1
dataset: raw_paid_orders
purpose: daily_operations_dashboard
scope: per_batch
owner: data-operations
effective_from: "2026-12-01"
rules:
  - id: ORDER_ID_DUPLICATE_EXCESS
    metric: duplicate_order_id_excess
    comparison: "<="
    limit: 0
    on_violation: BLOCK
  - id: INVALID_AMOUNT
    metric: invalid_amount
    comparison: "<="
    limit: 0
    on_violation: BLOCK
  - id: MISSING_CUSTOMER_PCT
    metric: missing_customer_pct
    comparison: "<="
    limit: 0.2
    unit: percent
    on_violation: WARN
  - id: INGEST_P95_MINUTES
    metric: p95_ingest_latency_minutes
    comparison: "<="
    limit: 10
    unit: minutes
    on_violation: WARN
```

Thresholds here are **illustrative assumptions requiring product-owner approval**. Production policies must also check minimum row counts, blank keys, timestamp defects, monetary reconciliation, and KPI-specific action logic. Never claim an illustrative rule set guarantees full pipeline quality.

To avoid disputes during incidents, persist the **policy version applied to each batch** alongside measured values, timestamps, and decisions; when changing thresholds, never silently rewrite historical pass/fail statuses under the new rules.

### 6.2. Illustrating Gate Logic in Java 17+

This example consumes SQL-computed metrics. Instead of collapsing into a "quality score," it **evaluates BLOCK errors first**, then warnings:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public final class QualityGate {
    public enum Decision { PASS, WARN, BLOCK }

    public record BatchMetrics(
        long totalRows,
        long missingOrderIds,
        long duplicateExcess,
        long invalidAmount,
        long ledgerDifferences,
        long missingCustomerIds,
        BigDecimal p95LatencyMinutes
    ) {}

    public record GateResult(Decision decision, List<String> reasons) {}

    public static GateResult evaluateOperations(BatchMetrics m) {
        List<String> blocks = new ArrayList<>();
        List<String> warnings = new ArrayList<>();

        if (m.totalRows() == 0)
            blocks.add("NO_DATA");
        if (m.missingOrderIds() > 0)
            blocks.add("MISSING_ORDER_ID");
        if (m.duplicateExcess() > 0)
            blocks.add("DUPLICATE_ORDER_ID");
        if (m.invalidAmount() > 0)
            blocks.add("INVALID_AMOUNT");
        if (m.ledgerDifferences() > 0)
            blocks.add("LEDGER_MISMATCH");

        // An empty denominator is a distinct failure, never a 0% error rate.
        if (m.totalRows() > 0) {
            BigDecimal missingPct = BigDecimal.valueOf(
                m.missingCustomerIds()
            ).multiply(BigDecimal.valueOf(100))
             .divide(BigDecimal.valueOf(m.totalRows()), 4,
                     java.math.RoundingMode.HALF_UP);
            if (missingPct.compareTo(new BigDecimal("0.2")) > 0)
                warnings.add("MISSING_CUSTOMER_ABOVE_0_2_PCT");
        }

        if (m.p95LatencyMinutes() == null)
            blocks.add("LATENCY_METRIC_UNAVAILABLE");
        else if (m.p95LatencyMinutes()
                     .compareTo(new BigDecimal("10")) > 0)
            warnings.add("INGEST_LATENCY_ABOVE_10_MIN");

        if (!blocks.isEmpty()) return new GateResult(
            Decision.BLOCK, List.copyOf(blocks)
        );
        if (!warnings.isEmpty()) return new GateResult(
            Decision.WARN, List.copyOf(warnings)
        );
        return new GateResult(Decision.PASS, List.of());
    }
}
```

This Java example assumes `invalid_status`, timestamps, and ledger readiness were already checked at separate gates prior to calling the gate. In production, missing or broken mandatory metrics should return **BLOCK/UNKNOWN** per policy rather than defaulting to `PASS`. Never rely on a single illustrative gate function as the sole control mechanism.

## 7. When Data Breaches Thresholds: Handling at the Right Scope

Not every incident requires deleting the entire batch, yet you must never silently drop bad data and report 100% quality. Three response paths exist depending on impact and recoverability:

| Situation | Handling | Verification Condition |
|---|---|---|
| Some rows miss a field non-essential for summary reports | Quarantine or flag rows; report drop rate and affected segments | Remaining KPIs are not materially skewed; consumers know limitations |
| Duplicate transaction keys or mismatched amounts | Block affected slice; trace source, fix bug, perform idempotent reload | Keys and amounts reconcile cleanly; reruns create no duplicates |
| Processing delay while data remains accurate | Alert / postpone publication per business deadlines | Verify decision timing, watermark, and data gaps |
| Schema change drops mandatory columns | Halt pipeline or affected consumer version | Data contract and consumers are compatible with new schema |

Each failing record should carry `batch_id`, `record_id`, `rule_id`, `observed_value` (masked if sensitive), timestamp, source, logic version, and remediation status. When errors originate upstream, send evidence to the source owner; when caused by JOINs, mappings, or normalization, fix in transformation logic and re-verify outputs.

**Controlled exceptions** require: business rationale, impact and residual risk, authorized approver, scope of rows/batches/consumers, compensating controls, expiration date, and closure conditions. Exceptions must never silently rewrite measurement history; reports must state **threshold breached, approved for conditional use**.

## 8. Monitoring and Tuning Thresholds Over Time

Initial thresholds must derive from usage consequences, **then** be validated with profiling and historical data:

1. **Establish baselines:** record at minimum error rates, latency percentiles, row counts per day/batch, source groups, and seasonality. Distinguish period-close batches, holidays, backfills, and real-time streams.
2. **Test sensitivity:** if setting a 0.2% threshold for missing customer IDs, analyze actual row counts, KPI impacts, and customer segments. 0.2% of 100 rows vs. 10 million rows carries vastly different blast radii.
3. **Shadow / observe mode:** before blocking broadly, observe how many true/false alerts the proposed threshold triggers and check operational capacity.
4. **Stratify:** evaluate quality by source system, product group, and batch. Never let overall averages hide risk in low-volume segments.
5. **Approve changes:** record proposal, supporting numbers, consumer impact, effective date, rollback plan, and approver. Thresholds creeping upward because data degrades are a trigger to investigate, not a reason to loosen limits.

Monitor **static thresholds** (mandatory rules, SLAs) alongside **anomaly detection** (error spikes, row-count drops, distribution shifts). For instance, a 0.15% missing customer ID rate sits under 0.2%, yet if baseline was always 0.01%, a 15x jump warrants alerting. Statistical anomalies do not prove business errors automatically, and low-volume slices require cautious interpretation.

Monitoring signals should have clear recipients and runbooks:

- **Rule-level:** violation rate, affected row count, monetary value at risk, severity.
- **Pipeline-level:** completion time, freshness/watermark, run failures, retry counts.
- **Consumer-level:** blocked tables/KPIs, active versions, affected decisions.
- **Incident-level:** time to detect and remediate, root causes, recurrence rate, fix effectiveness.

## 9. Common Mistakes When Setting Acceptance Levels

| Mistake | Why It Is Dangerous | Corrective Action |
|---|---|---|
| "All data must hit 99%" | Keys and amounts carry different consequences from descriptive fields | Set thresholds by **rule × purpose** |
| Averaging the six quality dimensions | High scores conceal a single fatal defect | Enforce independent blocking gates for high risk |
| Tracking percentages without row counts and amounts | A tiny percentage can still represent thousands of users or huge sums | Track **counts, rates, impacted value**, and segments |
| Treating empty batches as zero errors | Stalled pipelines still pass checks | Check row counts, arrival expectations, heartbeats, and `NULL` metrics |
| Checking format validity only | "Pretty" amounts can still be factually wrong | Reconcile against independent vouchers/sources and business logic |
| Loosening thresholds when alerts get noisy | Masks deteriorating data quality | Investigate root causes; change via formal approval |
| Dropping bad rows silently | Reports suffer hidden bias unknown to users | Track quarantine, drop counts, impact, and lineage |

## 10. Practice Exercise

A data team serves three products from the same **50,000-row** orders batch:

1. **Partner payout revenue report.**
2. **Hourly total-orders dashboard.**
3. **Exploratory analysis table for customer repeat-purchase rate.**

Profiling finds: **4** duplicate `order_id` rows (excess count), **0** invalid `status` rows, **0** missing `amount_vnd` rows, **60** missing `customer_id` rows, and `p95` latency of **7 minutes**. Ledger reconciliation shows **2** orders with mismatched amounts. The dashboard requires `p95 ≤ 10 minutes`; exploratory analysis permits missing `customer_id ≤ 0.2%`, provided missing-group distributions are disclosed.

Tasks:

1. Compute duplicate-key excess rate and missing customer ID rate.
2. Identify which rules must `BLOCK` the revenue report and the total-orders dashboard.
3. Propose conditional usage for the exploratory analysis table, and state one risk of filtering out failing rows.
4. Propose at least two extra metadata fields to persist with gate decisions for auditability.

### Reference Answers

- **Excess duplicate key rate** = `4 / 50,000 × 100 = 0.008%`; missing `customer_id` rate = `60 / 50,000 × 100 = 0.12%`. Both are well-defined metrics with clear denominators, not a generic quality score.
- **The revenue report must BLOCK** due to duplicate keys and two amount mismatches; monetary and key rules in payouts require strict verification. **The total-orders dashboard must also BLOCK** (or read from a deduplicated dataset), because duplicate keys risk double-counting orders; a passing `p95` of 7 minutes does not offset counting errors.
- **Exploratory analysis** may use the deduplicated subset with the **60** missing-ID rows excluded or flagged; 0.12% sits below the illustrative 0.2% cap. However, disclose dropped counts, duplicate survivorship logic, and missingness across segments. If low-activity customers omit IDs more often, repeat-purchase estimates can suffer **selection bias** despite a low overall missing rate. Exclude amount-mismatched orders from monetary metrics until fixed.
- Persist at least: **`batch_id`**, **policy version**, metric names and values, approver, timestamp, consumer scope, exception rationale (if any), quarantine/error records, and pipeline run links.

## 11. Summary Checklist

Data quality acceptance levels form a **contract between risk and purpose of use**, expressed as measurable rules and metrics. The full lifecycle is: **identify supported decision → analyze failure consequences → select dimensions and metrics → set thresholds, denominators, and scope → evaluate PASS/WARN/BLOCK → remediate, monitor, and re-evaluate**. A "good" percentage is useful only when consumers know what it measures, which errors it ignores, and what residual risk remains.
