# Versioning Rules and Tracing Outcome Changes

A data quality rule can change when business requirements evolve, when metric formulas are corrected, or when a pipeline fixes an implementation bug. Storing only “98% valid records” without recording **rule version, data version, and evaluation timestamp** leaves operations teams unable to tell whether actual data quality dropped or only the evaluation criteria changed.

This lesson belongs to the **Quality Rules** chapter of the **DATA_QUALITY** module. In this module, data quality is assessed across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, SQL/Java business checks, anomaly detection, defective-record quarantine, and pipeline monitoring. The focus here is designing **versioned rules** and **reproducible evaluation lineage** to answer accurately: *what changed, where did it change, and how did it affect data release decisions?*

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **rule identifier**, **logic version**, **implementation build version**, **rule-set version**, and **threshold policy version**.
2. Build a rule contract with scope, formula, `NULL` handling, severity, owner, and effective date.
3. Design audit schemas linking **source snapshot → evaluation run → rule → outcome → quality decision**.
4. Use PostgreSQL to compare two rule versions on **the same snapshot**, isolating rule-change impact from data changes.
5. Illustrate versioned evaluation logic in Java 17+, alongside edge-case test suites.
6. Organize shadow runs, approvals, releases, historical restatements, and incident handling when quality outcomes shift.

## 2. Why version rules?

Suppose a paid-orders table has `amount_vnd`. Initially, the system accepted **zero amounts** to support certain promotions. Later, the business owner confirms every row in **paid orders** must have a positive amount:

| Rule | Failure condition | Meaning |
|---|---|---|
| `PAID_AMOUNT_VALID` version `1.0.0` | `amount_vnd IS NULL OR amount_vnd < 0` | Zero amount is accepted. |
| `PAID_AMOUNT_VALID` version `2.0.0` | `amount_vnd IS NULL OR amount_vnd <= 0` | Zero amount is also rejected. |

Running both rules on the exact same 1,000 orders—**990 positive, 8 zero, and 2 negative/missing**—yields:

- Version `1.0.0`: **2/1,000 = 0.20%** failing rows.
- Version `2.0.0`: **10/1,000 = 1.00%** failing rows.
- Difference of **8 rows, or 0.80 percentage points**, caused entirely by **the rule change** on identical input.

Comparing those two rates over time without version awareness misleads operators into thinking the source system suddenly started emitting bad data. Likewise, never silently rewrite historical reports to erase old version results.

**Core principle:** every evaluation result must tell you **which rule, which version, which data, which build, which timestamp, which scope, and which decision threshold** produced it.

## 3. Which components need versioning?

Not all changes are of the same kind. Separating components pinpoints why results shifted.

| Component | Example ID | When does it change? | Comparison implication |
|---|---|---|---|
| **Rule ID** | `PAID_AMOUNT_VALID` | Stable as long as business question stays “is PAID order amount valid?” | Connects historical timeline for the same check. |
| **Rule version** | `1.0.0` → `2.0.0` | Logic `>= 0` to `> 0`, domain/key/eligible-row changes | Results across versions may **not be directly comparable**. |
| **Metric definition version** | `amount_invalid_rate/v1` | Numerator, denominator, whitespace trim, or error-row definition shifts | Verify equivalence before combining rates. |
| **Rule-set version** | `orders-rules-2026-12` | Rules added/removed or a rule version updated in a pipeline's bundle | Pinpoints which rules ran together. |
| **Policy version** | `finance-gate-v3` | Thresholds, `BLOCK/WARN` severity, release scope, or waiver rules change | Can alter release decisions even when failing row counts stay flat. |
| **Evaluator / code version** | commit SHA, image digest | SQL/Java code edits, input normalization, bug fixes | Identifies exact implementation that computed outcomes. |
| **Data snapshot ID** | `orders-2026-12-10-r1` | Source data, record set, or backfill changes | Must stay fixed when isolating rule impact. |
| **Reference data version** | `fx-rates-2026-12-10-v2` | FX rates, status dictionaries, customer catalogs, reference keys update | Can shift accuracy/consistency even if the rule didn't change. |

Semantic Versioning is not mandatory for every metadata type. If using `MAJOR.MINOR.PATCH`, publish conventions—e.g.: **MAJOR** changes meaning or evaluation scope; **MINOR** adds measurements without altering old definitions; **PATCH** fixes implementation without intentionally altering the contract. Regardless of scheme, **every run must persist the exact deployed build**.

A code bug fix can alter outcomes because earlier runs had a bug. Keep old audit records, log the fixed build, rerun marked `RESTATEMENT` if needed, and document the delta. Never pretend past results were produced by the new logic.

### 3.1. When to issue a new rule ID

Keep the same `rule_id` while checking the same business requirement even if bounds or logic evolve. Create a new ID when the **check target or meaning fundamentally differs**—for instance, separating:

- `ORDER_AMOUNT_NON_NEGATIVE`: is the order amount non-negative?
- `PAYMENT_SETTLED_MATCH`: does paid amount match the authoritative payment ledger?

These test two different dimensions: **validity** vs. **reconciliation accuracy/consistency**. Merging them under one rule obscures root causes and change timing.

## 4. Designing an immutable rule contract

Before implementing in SQL/Java, align on the business specification. The config below is an illustrative lesson example, **not lesson metadata**:

```yaml
rule_id: PAID_AMOUNT_VALID
rule_version: "2.0.0"
dimension: validity
dataset: raw_paid_orders
grain: one_source_row_per_snapshot
scope:
  status: PAID
  snapshot_required: true
field: amount_vnd
unit: VND
predicate:
  valid_when: "amount_vnd IS NOT NULL AND amount_vnd > 0"
null_handling: invalid
metric:
  id: paid_amount_invalid_pct
  numerator: invalid_paid_order_rows
  denominator: eligible_paid_order_rows
  empty_denominator: UNKNOWN
owner: payments-data-owner
effective_from: "2026-12-10T00:00:00+07:00"
state: APPROVED
change_reason: "PAID orders must have positive amount"
implementation_ref: "git-commit-or-artifact-digest"
```

Contracts should also capture **requester, approver, approval timestamp, test suite, and business-requirement link**. Once approved, published versions should be **immutable**. To alter conditions, create the next version with a `supersedes` link; never edit `2.0.0` in place.

Never execute arbitrary `valid_when` strings from untrusted sources as dynamic SQL. In production, map `rule_id + version` to tested code/SQL or a controlled DSL, passing data parameters safely.

### 4.1. Thresholds are not the rule itself

Rules answer: **which rows violate?** Metrics answer: **how many rows violate in which population?** Policies answer: **which actions are permitted?**

For example, payment reporting policy requires `failed_rows = 0` and `BLOCK` otherwise. An exploratory dashboard might show cleaned rows within approved limits without changing `PAID_AMOUNT_VALID v2`. Changing `BLOCK` to `WARN` is a **policy version** change requiring separate approval; measured violation counts stay identical.

## 5. Result lineage from source to decision

A complete evaluation run tracks this lineage:

```text
Immutable data snapshot ───────────┐
                                   ▼
Rule set + versions ────────► Evaluation run ◄── SQL/Java build
                                   ▲
Reference snapshot / schema ───────┘
                                   │
                                   ▼
                           Per-rule outcomes
                      eligible, failed, UNKNOWN
                                   │
                                   ▼
                         Policy / gate outcome
                          PASS / WARN / BLOCK
                                   │
                                   ▼
                  Reports, quarantine, audit, replay
```

Minimum fields to record:

| Component | Fields to store | Helps answer |
|---|---|---|
| Source snapshot | `snapshot_id`, hash/manifest, time window, schema | Were inputs truly identical? |
| Run | `run_id`, `run_mode`, `evaluated_at`, pipeline build, rule-set version | Which run produced the result and with what tools? |
| Rule result | `rule_id`, `rule_version`, `eligible_count`, `failed_count`, `metric_status` | How many rows were measured and failed? |
| Violation details | `source_row_id`, `rule_id`, `reason_code`, run reference | Which exact rows flipped status and why? |
| Gate result | policy version, threshold, decision, consumer scope | Why was publishing permitted or blocked? |
| Approvals/exceptions | approver, reason, scope, expiration | Who accepted residual risk? |

Never place account numbers, emails, transaction contents, or sensitive PII in broad metric labels or logs. For failure details, use access-controlled tracking keys, mask sensitive fields, and enforce retention policies.

### 5.1. Separating three timestamps

- **`event_time`**: when the business event actually occurred.
- **`effective_from`**: when a rule/policy version takes effect for a workflow or dataset.
- **`evaluated_at`**: when the system ran the evaluation.

For example, re-running Dec 01 data on Dec 15 using new rule `2.0.0`: `event_time` lies in the past while `evaluated_at` is Dec 15. Label the output clearly as **re-evaluated under the new version**, never overwriting the original official Dec 01 result. Also record `published_at` if outcomes are exposed to consumers.

## 6. SQL practice: measuring rule-change impact on the same snapshot

Suppose PostgreSQL 15+ stores an immutable source table per snapshot:

```sql
-- Illustrative schema; skip creating if source already exists.
CREATE TABLE raw_paid_orders (
    snapshot_id TEXT NOT NULL,
    source_row_id TEXT NOT NULL,
    status TEXT,
    amount_vnd NUMERIC(18, 2),
    PRIMARY KEY (snapshot_id, source_row_id)
);
```

Rule target is **rows with `status = 'PAID'` in one snapshot**. Missing/out-of-domain statuses must be tracked separately by `STATUS_VALID`; never treat excluding non-`PAID` rows as proof they are valid.

### 6.1. Dual-running v1 and v2 on a fixed input set

Parameter `$1` is the locked `snapshot_id`:

```sql
WITH eligible AS (
    SELECT source_row_id, amount_vnd
    FROM raw_paid_orders
    WHERE snapshot_id = $1
      AND status = 'PAID'
),
row_comparison AS (
    SELECT
        source_row_id,
        (amount_vnd IS NULL OR amount_vnd < 0) AS bad_v1,
        (amount_vnd IS NULL OR amount_vnd <= 0) AS bad_v2
    FROM eligible
)
SELECT
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (WHERE bad_v1) AS failed_v1,
    COUNT(*) FILTER (WHERE bad_v2) AS failed_v2,
    COUNT(*) FILTER (
        WHERE NOT bad_v1 AND bad_v2
    ) AS newly_failed_in_v2,
    COUNT(*) FILTER (
        WHERE bad_v1 AND NOT bad_v2
    ) AS newly_passed_in_v2,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE bad_v1)
        / NULLIF(COUNT(*), 0), 4
    ) AS failed_v1_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE bad_v2)
        / NULLIF(COUNT(*), 0), 4
    ) AS failed_v2_pct
FROM row_comparison;
```

In the 1,000-row scenario from Section 2, expected output:

| eligible_rows | failed_v1 | failed_v2 | newly_failed_in_v2 | newly_passed_in_v2 | failed_v1_pct | failed_v2_pct |
|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 2 | 10 | 8 | 0 | 0.2000 | 1.0000 |

If `eligible_rows = 0`, rates return `NULL`; record **UNKNOWN/NOT_MEASURED** instead of 0% errors. If deltas deviate from expectations, check snapshot ID, `PAID` filter, SQL version, and whether inputs were mutated.

### 6.2. Tracing which rows flipped classification

```sql
WITH eligible AS (
    SELECT source_row_id, amount_vnd
    FROM raw_paid_orders
    WHERE snapshot_id = $1 AND status = 'PAID'
)
SELECT source_row_id, amount_vnd,
       'PASS' AS v1_result,
       'FAIL' AS v2_result
FROM eligible
WHERE amount_vnd = 0
ORDER BY source_row_id;
```

When the sole change is `>= 0` to `> 0`, exactly zero-amount rows flip from `PASS` to `FAIL`. For complex changes (expanded keys, reference JOINs, date predicates), compute **key sets for each transition category**: `PASS→FAIL`, `FAIL→PASS`, and `UNKNOWN`. Never guess causes solely from percentage deltas.

### 6.3. Do not merge metrics with mismatched denominators

If v2 also narrows eligible rows (e.g., checking only `SETTLED`), the denominator changes too. Rate deltas then reflect both **population changes** and logic changes. Report separately:

- rows present in **both eligible sets**;
- rows unique to old or new eligible sets;
- `PASS/FAIL` flips across the **intersection**;
- rates under each denominator with explanation of why they differ.

Never average percentages across batches of differing sizes. Across disjoint groups sharing the same rule definition, combined rate is **`SUM(failed_count) / SUM(eligible_count) × 100`**.

## 7. Persisting versioned runs, results, and decisions

A simple storage model uses two tables. This schema shows core columns only; production systems may add rule catalogs, violation tables, and gate decision tables.

```sql
CREATE TABLE dq_evaluation_run (
    run_id TEXT PRIMARY KEY,
    data_snapshot_id TEXT NOT NULL,
    source_manifest_hash TEXT NOT NULL,
    rule_set_version TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluator_build TEXT NOT NULL,
    pipeline_version TEXT NOT NULL,
    reference_snapshot_id TEXT,
    run_mode TEXT NOT NULL, -- ORIGINAL / SHADOW / REPLAY / RESTATEMENT
    evaluated_at TIMESTAMPTZ NOT NULL,
    run_status TEXT NOT NULL
);

CREATE TABLE dq_rule_result (
    run_id TEXT NOT NULL REFERENCES dq_evaluation_run(run_id),
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    eligible_count BIGINT,
    failed_count BIGINT,
    measurement_status TEXT NOT NULL,
    PRIMARY KEY (run_id, rule_id),
    CHECK (measurement_status IN ('MEASURED', 'UNKNOWN')),
    CHECK (
        (
            measurement_status = 'MEASURED'
            AND eligible_count > 0
            AND failed_count BETWEEN 0 AND eligible_count
        )
        OR (
            measurement_status = 'UNKNOWN'
            AND eligible_count IS NULL
            AND failed_count IS NULL
        )
    )
);
```

Zero eligible rows can be logged with `eligible_count=0` in a diagnostic table, yet **`dq_rule_result` here marks it UNKNOWN** (both count columns `NULL`). Standardize one representation rather than letting half the system treat 0 rows as `PASS` and the other half as unmeasurable.

To compare results of the same rule on identical inputs:

```sql
SELECT
    r.run_id,
    r.data_snapshot_id,
    r.rule_set_version,
    rr.rule_id,
    rr.rule_version,
    rr.eligible_count,
    rr.failed_count,
    CASE
      WHEN rr.measurement_status = 'MEASURED'
      THEN ROUND(
          100.0 * rr.failed_count / rr.eligible_count, 4
      )
      ELSE NULL
    END AS failure_pct,
    rr.measurement_status,
    r.evaluator_build,
    r.evaluated_at
FROM dq_evaluation_run AS r
JOIN dq_rule_result AS rr ON rr.run_id = r.run_id
WHERE r.data_snapshot_id = $1
  AND rr.rule_id = 'PAID_AMOUNT_VALID'
ORDER BY r.evaluated_at, rr.rule_version;
```

To confirm **“same data,”** do not trust the `data_snapshot_id` string alone: verify manifest hashes, snapshot immutability, schema versions, and reference tables. If identical data and identical rules yield different results, inspect `evaluator_build`, non-determinism, config changes, timezones, reference feeds, or bugs before claiming data quality shifted.

In production, enforce **rule-set completeness**: every run must emit outcomes for all mandatory rules in `rule_set_version`; an omitted rule must never be treated as `PASS`. Persist audit records **append-only**, tracking replacements via `supersedes_run_id`/links rather than overwriting history.

## 8. Isolating rule changes from data changes

Consider two snapshots `S0` and `S1` and two rule versions `R1` and `R2`. Run a 2×2 matrix under identical normalization:

| | Rule R1 | Rule R2 |
|---|---|---|
| **Snapshot S0** | `E(S0,R1)` | `E(S0,R2)` |
| **Snapshot S1** | `E(S1,R1)` | `E(S1,R2)` |

Interpretation:

- Compare **`E(S0,R1)` vs. `E(S0,R2)`**: impact of changing the rule on fixed input S0.
- Compare **`E(S0,R2)` vs. `E(S1,R2)`**: observed data shift under fixed logic R2, assuming comparable cohorts and windows.
- Compare **`E(S1,R1)` vs. `E(S1,R2)`**: rule-change impact on newer data.
- Diagonal comparison **`E(S0,R1)` vs. `E(S1,R2)`**: mixes **multiple factors simultaneously**; never blame the entire shift on “data quality degraded.”

When denominators differ, rule changes interact with source changes. Never assume percentage deltas add/subtract cleanly to attribute root causes. On stable key sets, inspecting the list of flipped-status rows is far more reliable than comparing aggregate averages alone.

### 8.1. Illustrative factor-attribution example

- Day A, snapshot `S0`: R1 reports **2/1,000 errors**, R2 reports **10/1,000 errors**. The **+8 row** delta stems from the rule change.
- Day B, snapshot `S1`: R2 reports **15/1,000 errors** under identical scope and cohort. The **+5 row** delta vs. `S0/R2` is an observed shift in new data—still verify whether it is normal business variance or an incident.
- If `finance-gate-v1` requires **0 errors**, all three runs can result in `BLOCK`. Switching `BLOCK` to `WARN` is a **policy version** decision, never implied by the rule change alone.

To prove whether defects originated at the source or inside the pipeline, trace raw → staging → target data alongside logs, manifests, quarantined rows, and backfills. Versioning **explains discrepancies**; it does not automatically diagnose the business root cause of every defect.

## 9. Rolling out new rules safely in pipelines

A clear change process:

1. **Proposal:** document old/new predicates, intended use, target fields, grain, risks, owner, and valid/invalid examples.
2. **Review:** align on `NULL`, zero/negative values, late arrivals, multi-version CDC, source scopes, thresholds, and per-consumer actions.
3. **Testing:** cover `PASS`, `FAIL`, `UNKNOWN`; test boundaries, blank strings, duplicate keys, missing references, bad timezones, and empty datasets.
4. **Shadow / dual-run:** freeze a snapshot and execute both old and new rules; inspect flipped keys, rates, and financial/operational impact.
5. **Approval and release:** data/business owner approves; assign version, effective window, rule-set/policy versions, and verifiable build artifact.
6. **Post-cutover monitoring:** watch metrics, quarantine volume, gate outcomes, and alerts by segment; link incidents to versions.
7. **Rollback or rerun:** if the new version has a bug, revert consumers to the prior approved version via workflow; retain error-run history while documenting rationale and scope.

**Shadow runs** evaluate candidate logic on production snapshots without affecting production releases; flag them `run_mode = SHADOW` so dashboards and gates never mistake shadow data for live gates. When restating history under a new rule, create a `RESTATEMENT` run explicitly marked as an adjusted report rather than silently replacing published figures.

### 9.1. Failure modes and responses

| Situation | Response |
|---|---|
| Missing mandatory rule version or unknown build | Block/mark `UNKNOWN` per policy; supply config evidence. |
| Source snapshot overwritten under the same ID | Raise immutability violation; verify hashes/manifests, mint a new snapshot ID, and rerun. |
| Reference data missing or updated | Log reference version, quarantine/reconcile affected rows; never infer `PASS`. |
| `NULL` rate due to zero eligible rows | Report `NOT_MEASURED/UNKNOWN`; inspect data expectations and denominators. |
| New rule spikes error rate | Compare R1/R2 on identical snapshot; inspect `PASS→FAIL` keys and verify business requirements. |
| Same rule, code, and snapshot ID produce different results | Investigate non-deterministic code, config, timezone, schema, external queries, environment, and reference data. |
| Certain records granted temporary allowance | Log approver, scope, expiry, compensating risk, and conditional gate outcome. |

## 10. Java 17+ example: evaluating two rule versions

This standalone snippet illustrates mapping `RuleVersion` to check logic, keeping inputs unchanged and returning failing `source_row_id`s per version. `BigDecimal` avoids binary floating-point rounding errors on monetary checks:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class PaidAmountRuleDemo {
    enum RuleVersion {
        V1("1.0.0"),
        V2("2.0.0");

        final String code;
        RuleVersion(String code) { this.code = code; }
    }

    record PaidOrder(String sourceRowId, BigDecimal amountVnd) {}
    record Result(String ruleId, String ruleVersion,
                  long checked, long failed, List<String> failedRowIds) {}

    static Result evaluate(List<PaidOrder> rows, RuleVersion version) {
        Objects.requireNonNull(rows);
        Objects.requireNonNull(version);

        List<String> failedIds = new ArrayList<>();

        for (PaidOrder row : rows) {
            if (row == null || row.sourceRowId() == null)
                throw new IllegalArgumentException("Missing source row ID");

            BigDecimal amount = row.amountVnd();
            boolean invalid = amount == null
                || amount.compareTo(BigDecimal.ZERO) < 0
                || (version == RuleVersion.V2
                    && amount.compareTo(BigDecimal.ZERO) == 0);

            if (invalid) failedIds.add(row.sourceRowId());
        }

        return new Result("PAID_AMOUNT_VALID", version.code,
                          rows.size(), failedIds.size(),
                          List.copyOf(failedIds));
    }

    public static void main(String[] args) {
        // Identical snapshot, changing only rule version.
        List<PaidOrder> snapshot = List.of(
            new PaidOrder("r1", new BigDecimal("100.00")),
            new PaidOrder("r2", BigDecimal.ZERO),
            new PaidOrder("r3", null)
        );

        System.out.println(evaluate(snapshot, RuleVersion.V1));
        System.out.println(evaluate(snapshot, RuleVersion.V2));
    }
}
```

How to read the output: `r3` fails under both versions; `r2` passes v1 yet fails v2; `r1` always passes. Thus v1 has **1/3** failing rows and v2 has **2/3**. Altering inputs or applying different filters between runs invalidates the comparison.

This function demonstrates a single isolated rule and **does not replace** a production rule engine. Production needs snapshot IDs/manifests, `run_id` persistence, duplicate-key checks, `UNKNOWN` status when zero rows are eligible, threshold policies, and reconciliation sources for accuracy/consistency.

## 11. Test matrix for rule version changes

| Case | v1 (`>= 0`) | v2 (`> 0`) | Conclusion |
|---|---|---|---|
| `amount_vnd = 100000` | PASS | PASS | Positive amount valid. |
| `amount_vnd = 0` | PASS | FAIL | Intentional behavior change requested by business owner. |
| `amount_vnd = -1` | FAIL | FAIL | Negative amount always invalid. |
| `amount_vnd = NULL` | FAIL | FAIL | Never silently ignore missing values. |
| Zero eligible `PAID` rows | UNKNOWN | UNKNOWN | Never auto-report 0% error rate. |
| `CANCELLED` rows outside `raw_paid_orders` target | Not measured by this rule | Not measured by this rule | Use separate rule if required by business. |

Beyond orders, changing **uniqueness** rules requires testing composite keys, case normalization, CDC, and multi-system sources; changing **timeliness** rules requires testing timezones, watermarks, and backfills; changing **accuracy** rules requires freezing reference snapshots and cutoffs. Store test suites alongside rules and run them before publishing any version.

## 12. Practice exercise

You have snapshot `S-001` with **5,000** `PAID` rows: **4,970** positive, **18** zero, and **12** negative or `NULL`. The data team updates rule `PAID_AMOUNT_VALID` from `v1: amount >= 0` to `v2: amount > 0` (both require non-`NULL`).

Next day, snapshot `S-002` also has 5,000 rows in the same cohort evaluated under `v2`, yielding **42** violations. Active policy requires **0 defective rows** for payment-serving data.

Answer:

1. What are the error rates of v1 and v2 on **the same snapshot S-001**? How many rows flipped from PASS to FAIL?
2. Which delta measures the rule-change impact, and which reflects data shifts under fixed v2?
3. If someone sees only “error rate rose from 0.24% to 0.84%” across two days without knowing the rule version changed, what wrong conclusion will they draw?
4. Name at least six metadata fields needed to prove results are reproducible.
5. If finance wants to continue using the data despite v2 violations, how should this be handled without hiding risk?

### Reference answers

1. `S-001/R1`: `12/5,000 × 100 = 0.24%`. `S-001/R2`: `(12+18)/5,000 × 100 = 0.60%`. **18 rows flipped PASS→FAIL**, or **+0.36 percentage points**, caused by the rule change on identical input.
2. `S-001/R1` vs. `S-001/R2` measures rule impact. `S-001/R2` vs. `S-002/R2`: `42/5,000 × 100 = 0.84%`, up **12 rows / 0.24 percentage points** under identical logic; confirming whether that is an incident still requires checking sources, seasonality, and cohort parity.
3. Wrong to conclude **the entire 0.60 percentage-point increase was caused by worsening source data**. Part of the jump came from the rule version update.
4. Examples: `snapshot_id`, hash/manifest, `run_id`, `rule_id`, `rule_version`, `rule_set_version`, `evaluator_build`, `reference_snapshot_id`, `evaluated_at`, `eligible_count`, `failed_count`, `policy_version`, and gate decision.
5. **Never lower failure counts or rewrite history** to force a PASS report. Fix/quarantine failing rows and rerun, or submit an authorized waiver if policy permits—specifying scope, expiry, approver, compensating controls, and residual risk. Mandatory financial rules may still disallow waivers entirely.

## 13. Key takeaways

Rule versioning **preserves the meaning and evidence** of every evaluation: a rule keeps a stable ID, versioned logic and scope, traceable implementation and references, locked snapshots, and immutable evaluation outcomes and gate decisions. When quality metrics move, compare **two rules on identical data**, **identical rules across two datasets**, then inspect code, reference, and policy versions. That enables operations teams to separate business changes, implementation bugs, and genuine data defects rather than reacting blindly to decontextualized numbers.
