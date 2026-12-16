# Distinguishing Record Error Rate and Check Failure Rate

## 1. Why Can Two Data Quality Rates Differ?

Suppose a **DATA_QUALITY** monitoring system reports that **50% of records have errors**, while the rule dashboard records a **26.09% check failure rate**. Both numbers can be completely accurate at the same time. The reason is that they use **different counting units and denominators**:

- **Record error rate:** percentage of records having **at least one** data quality violation within the set of rules under consideration.
- **Check failure rate:** percentage of **executed rule evaluations** that return a `FAIL` outcome.

A single order may simultaneously be missing `customer_id`, have a negative amount, and arrive late. If all three rules apply, that order contributes **one error record** but generates **three failed checks**. If another rule applies only to installment orders, not every order has the same number of evaluations.

In the **Measurement Models** chapter, this lesson helps learners determine the right numerator and denominator; write SQL and Java to compute both rates; distinguish `PASS`, `FAIL`, `NOT_APPLICABLE`, and `NOT_EVALUATED`; measure check coverage; avoid double-counting from retries; and use measurements to detect anomalies, quarantine bad records, and control pipeline quality.

> **Terminology scope:** a "check" here means one rule evaluating **one record** in a single run and rule-set version. If a rule evaluates the **entire dataset** and returns a single outcome, that is a *dataset-level check* with its own unit of measurement. Do not mix the two types into the same denominator.

## 2. Identify the Unit of Observation Before Computing

Suppose batch `B-101` has an input record set `R` with `N` rows. Each row has a distinct `row_key` for traceability, even when two rows carry the same business key `order_id`. The rule set may include:

| Rule ID | Quality Dimension | Check Description | Applicability |
|---|---|---|---|
| `DQ-COMP` | Completeness | Mandatory `customer_id` present. | All in-scope orders. |
| `DQ-VALID` | Validity | `amount >= 0` and supported currency. | Orders of applicable transaction types. |
| `DQ-TIME` | Timeliness | Ingestion latency at most 30 minutes. | Records with an ingestion SLA requirement. |
| `DQ-UNIQ` | Uniqueness | Business key not duplicated within snapshot. | Computed over the relevant set, then attributed to each row. |
| `DQ-CONS` | Consistency | Order total matches detail lines per agreed formula. | Orders with sufficient related information. |
| `DQ-ACC` | Accuracy | Value matches source document or trusted reconciliation source. | Rows eligible for reconciliation, with separate audit coverage. |

Thus, all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—can be tracked. However, passing a format validity check **does not prove** the value is accurate against reality; data latency is also a distinct issue from incorrect content.

### Result Statuses to Distinguish

| Status | Meaning | Included in the "Evaluated Checks" Denominator? |
|---|---|---|
| `PASS` | Rule applied, executed, and data satisfied it. | **Yes** |
| `FAIL` | Rule applied, executed, and data violated it. | **Yes** |
| `NOT_APPLICABLE` | Per contract, rule does not apply to this row. | **No** |
| `NOT_EVALUATED` | Rule should have run but produced no result, e.g., technical error. | **No**, but must count toward missing coverage |

A `NULL` field in source data **is not automatically synonymous** with `NOT_APPLICABLE`. For instance, a missing mandatory key must produce `FAIL` under a completeness rule, whereas a rule specific to installment contracts may be `NOT_APPLICABLE` on cash orders. This logic must be clearly defined in the data contract and rule-set version.

## 3. Formulas and Interpretation

### 3.1. Record Error Rate

Let `E` be the set of **distinct** records having at least one `FAIL` check within the published rule scope. Then:

\[
\text{Record Error Rate}(\%)=100\times\frac{|E|}{N}
\]

**Numerator** is the number of distinct `row_key`s with ≥ 1 failure. A row violating five rules is still counted **once**. **Denominator** is the number of records in the defined input population (batch, source, date, snapshot version), including rows that have not yet received check results. Do not exclude quarantined rows and use only the "clean" set as the denominator.

If `N = 0`, the rate is **undefined (N/A)**; also inspect manifests or batch schedules to see whether data is missing. If some rows did not run mandatory checks, you may report an **observed record error rate**, but you must not interpret rows with no detected errors as "fully passing."

### 3.2. Check Failure Rate

Let `A` be the set of evaluations returning `PASS` or `FAIL`, and `F` be the evaluations in `A` returning `FAIL`. Then:

\[
\text{Check Failure Rate}(\%)=100\times\frac{|F|}{|A|}
\]

**Numerator** is the count of `FAIL` outcomes at the `(row_key, rule_id)` pair grain. **Denominator** is the count of checks executed and classified as `PASS` or `FAIL`. Exclude `NOT_APPLICABLE` and `NOT_EVALUATED` from this denominator. If `|A| = 0`, return `N/A`.

Only when `K` rules all apply and execute **exactly once finally** for every row does `|A| = N × K` hold. With conditional rules, missed checks, empty batches, or job errors, never substitute `N × K` for the count of actual evaluated outcomes.

### 3.3. Related Metrics That Are Not Equivalent

| Metric | Numerator | Denominator | Question Answered |
|---|---|---|---|
| **Record error rate** | Rows with at least one `FAIL` | In-scope input rows | How many rows are affected? |
| **Check failure rate** | `FAIL` checks | `PASS` + `FAIL` checks | How many evaluations failed? |
| **Rule-specific failure rate** | `FAIL` checks for rule `q` | Evaluated checks for rule `q` | Which rule causes the most failures? |
| **Check coverage** | Mandatory checks with `PASS`/`FAIL` | Checks **expected to run** | Has the pipeline measured enough? |
| **Batch presence/volume** | Received batches/rows | Scheduled/manifest expected batches/rows | Is source data missing? |
| **Technical execution failure rate** | Check runs with technical error | Expected check runs | Is the monitoring tool operating properly? |

A timed-out SQL job is a **technical execution error**; the timeout itself does not prove data violated the rule. Separating measurement failures from data failures is necessary for quality reporting to remain meaningful.

## 4. Worked Calculation Example with Eight Records

A batch has **8 records**, applying three row-level rules: `C` (completeness), `V` (validity), and `T` (timeliness). Rule `T` is **not applicable** to `r7`; all remaining evaluations ran to completion.

| Record | C: Completeness | V: Validity | T: Timeliness | Error Row? | FAIL Checks |
|---|---|---|---|---|---:|
| `r1` | PASS | PASS | PASS | No | 0 |
| `r2` | **FAIL** | **FAIL** | PASS | Yes | 2 |
| `r3` | PASS | **FAIL** | **FAIL** | Yes | 2 |
| `r4` | PASS | PASS | PASS | No | 0 |
| `r5` | **FAIL** | PASS | PASS | Yes | 1 |
| `r6` | PASS | PASS | **FAIL** | Yes | 1 |
| `r7` | PASS | PASS | NOT_APPLICABLE | No, for applicable rules | 0 |
| `r8` | PASS | PASS | PASS | No | 0 |
| **Total** | **2 FAIL / 8 checks** | **2 FAIL / 8 checks** | **2 FAIL / 7 checks** | **4 error rows / 8 rows** | **6 FAIL / 23 checks** |

**Record error rate:** `4 / 8 × 100 = 50%`. Four rows `r2, r3, r5, r6` are affected; `r2` and `r3` are not counted twice even though each violates two rules.

**Check failure rate:** `(2 + 2 + 2) / (8 + 8 + 7) × 100 = 6/23 × 100 ≈ 26.09%`. Out of 24 potential record–rule pairs, **23** were evaluated and **one** was `NOT_APPLICABLE`. There are `23 − 6 = 17` `PASS` checks.

Individual rule failure rates: `C = 2/8 = 25%`, `V = 2/8 = 25%`, `T = 2/7 ≈ 28.57%`. The arithmetic mean of the three rates is about **26.19%**, which does not equal the overall rate **26.09%**: each rule has a different denominator. To aggregate properly, **sum numerators and denominators before dividing**.

### Can Check Failure Rate Be Higher Than Record Error Rate?

**Yes.** Suppose 10 records are received, but a specialized rule applies to only 1 record; that single evaluation fails. Then the record error rate on the 10-row set is **1/10 = 10%**, whereas the check failure rate for that rule is **1/1 = 100%**. Therefore, **there is no rule that one rate is always higher than the other**; they differ in unit and applicability scope.

A rule-set change can also shift the check rate without any change in source quality: adding 20 easy-to-pass rules greatly increases the denominator, lowering the check failure rate while the error-row count stays unchanged. Trend reports must store `rule_set_version`.

## 5. Data Design for Accurate Counting and Traceability

A minimal model separates the record set, expected checks, and actual results:

| Logical Table | Unit of One Row (Grain) | Key Fields |
|---|---|---|
| `dq_run_rows` | One input record per `run_id` | `run_id`, `row_key`, `batch_id`, `source_system`. |
| `dq_expected_checks` | One expected row–rule pair for a rule set | `run_id`, `row_key`, `rule_id`, `rule_set_version`, `applicable`. |
| `dq_check_results` | **Final** outcome of a row–rule pair | `run_id`, `row_key`, `rule_id`, `rule_set_version`, `outcome`, `checked_at`, `reason_code`. |
| `dq_run_metrics` | Aggregated per run / dataset / scope | Row count, error row count, evaluated checks, FAIL checks, coverage. |

`row_key` must distinguish **each received row**; do not use `order_id` as the technical key if duplicate rows for the same order also need detection. For multi-version CDC streams, the grain must specify snapshot/event/version before computing uniqueness.

Place a **unique constraint** on `(run_id, row_key, rule_id, rule_set_version)` for final results. When a job retries the same check three times, store attempt history separately and select one final result under a clear policy; never turn three retries into three data errors.

```mermaid
flowchart TD
    A["Input row: unique row_key"] --> B["Expected rules + applicability"]
    B --> C["Execute rule and write final outcome"]
    C --> D["PASS / FAIL / N/A / NOT_EVALUATED"]
    D --> E["Group by row_key with >= 1 FAIL"]
    D --> F["Count all PASS and FAIL checks"]
    E --> G["Record error rate"]
    F --> H["Check failure rate"]
    B --> I["Expected checks set"]
    D --> J["Actual evaluated checks"]
    I --> K["Check coverage"]
    J --> K
    G --> L["Quality gate, dashboard, investigation, and replay"]
    H --> L
    K --> L
```

**Important:** if an input row is completely skipped due to a pipeline error, counting only inside `dq_check_results` causes that row to disappear from the denominator. Take the population from `dq_run_rows` and measure coverage separately.

## 6. PostgreSQL: Computing Both Rates with Sample Data

The SQL below runs standalone in PostgreSQL and faithfully reproduces the table in section 4. CTE `checks` unpivots the three rule columns into check-result rows; `EXISTS` counts error records **exactly once**:

```sql
WITH sample_rows(row_key, comp, valid, timely) AS (
    VALUES
        ('r1', 'PASS', 'PASS', 'PASS'),
        ('r2', 'FAIL', 'FAIL', 'PASS'),
        ('r3', 'PASS', 'FAIL', 'FAIL'),
        ('r4', 'PASS', 'PASS', 'PASS'),
        ('r5', 'FAIL', 'PASS', 'PASS'),
        ('r6', 'PASS', 'PASS', 'FAIL'),
        ('r7', 'PASS', 'PASS', 'NOT_APPLICABLE'),
        ('r8', 'PASS', 'PASS', 'PASS')
),
checks AS (
    SELECT s.row_key, x.rule_id, x.outcome
    FROM sample_rows AS s
    CROSS JOIN LATERAL (
        VALUES ('C', s.comp), ('V', s.valid), ('T', s.timely)
    ) AS x(rule_id, outcome)
),
totals AS (
    SELECT
        (SELECT COUNT(*) FROM sample_rows) AS input_rows,
        (SELECT COUNT(*)
         FROM sample_rows AS s
         WHERE EXISTS (
             SELECT 1 FROM checks AS c
             WHERE c.row_key = s.row_key AND c.outcome = 'FAIL'
         )) AS error_rows,
        COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL'))
            AS evaluated_checks,
        COUNT(*) FILTER (WHERE outcome = 'FAIL')
            AS failed_checks,
        COUNT(*) FILTER (WHERE outcome = 'NOT_APPLICABLE')
            AS not_applicable_checks
    FROM checks
)
SELECT
    input_rows, error_rows, evaluated_checks, failed_checks,
    not_applicable_checks,
    ROUND(100.0 * error_rows / NULLIF(input_rows, 0), 2)
        AS record_error_rate_pct,
    ROUND(100.0 * failed_checks / NULLIF(evaluated_checks, 0), 2)
        AS check_failure_rate_pct
FROM totals;
```

Expected output:

| input_rows | error_rows | evaluated_checks | failed_checks | not_applicable_checks | record_error_rate_pct | check_failure_rate_pct |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 4 | 23 | 6 | 1 | 50.00 | 26.09 |

## 7. PostgreSQL: Computing on Real Pipeline Data

Assumptions:

- `dq_run_rows` has a unique row per `(run_id, row_key)`;
- `dq_check_results` has one final outcome per `(run_id, row_key, rule_id, rule_set_version)` and `outcome` belongs to the four defined statuses;
- parameters `:run_id` and `:rule_set_version` are passed by the scheduler/job;
- all check results reference valid input rows.

```sql
WITH population AS (
    SELECT row_key
    FROM dq_run_rows
    WHERE run_id = :run_id
),
results AS (
    SELECT row_key, rule_id, outcome
    FROM dq_check_results
    WHERE run_id = :run_id
      AND rule_set_version = :rule_set_version
),
by_row AS (
    SELECT
        p.row_key,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome IN ('PASS', 'FAIL')
        ) AS evaluated_checks,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'FAIL'
        ) AS failed_checks,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_checks,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'NOT_EVALUATED'
        ) AS not_evaluated_checks
    FROM population AS p
    LEFT JOIN results AS r ON r.row_key = p.row_key
    GROUP BY p.row_key
)
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (WHERE failed_checks > 0) AS error_rows,
    COALESCE(SUM(evaluated_checks), 0) AS evaluated_checks,
    COALESCE(SUM(failed_checks), 0) AS failed_checks,
    COALESCE(SUM(not_applicable_checks), 0) AS not_applicable_checks,
    COALESCE(SUM(not_evaluated_checks), 0) AS not_evaluated_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE failed_checks > 0)
        / NULLIF(COUNT(*), 0), 2
    ) AS record_error_rate_pct,
    ROUND(
        100.0 * SUM(failed_checks)
        / NULLIF(SUM(evaluated_checks), 0), 2
    ) AS check_failure_rate_pct
FROM by_row;
```

**Points to verify during integration:**

1. `LEFT JOIN` from population keeps rows **without rule results yet** in the record error rate denominator. Querying only the results table would corrupt the batch rate.
2. If duplicate results exist due to retries, `FAIL` counts will be inflated. Enforce a uniqueness constraint or select a single final outcome table.
3. `NOT_EVALUATED` is counted in this query **only if result rows exist with that status**. Expected checks lacking any result row must be caught in the coverage step.
4. An empty batch yields `input_rows = 0` and `record_error_rate_pct = NULL`; zero evaluated checks yields `check_failure_rate_pct = NULL`. Never turn `NULL` into `0` or `100`.
5. If a record has multiple errors, `COUNT(*) FILTER (WHERE failed_checks > 0)` increments only once. The `FAIL` check count remains intact for rule-level drill-down.

### 7.1. Coverage of Mandatory Checks

Suppose `dq_expected_checks` holds one row–rule pair per `run_id` and `rule_set_version`; `applicable = TRUE` marks checks **required to be evaluated**. Compare this list against final outcomes:

```sql
WITH expected AS (
    SELECT row_key, rule_id
    FROM dq_expected_checks
    WHERE run_id = :run_id
      AND rule_set_version = :rule_set_version
      AND applicable = TRUE
),
actual AS (
    SELECT row_key, rule_id, outcome
    FROM dq_check_results
    WHERE run_id = :run_id
      AND rule_set_version = :rule_set_version
)
SELECT
    COUNT(*) AS expected_applicable_checks,
    COUNT(*) FILTER (
        WHERE a.outcome IN ('PASS', 'FAIL')
    ) AS evaluated_checks,
    COUNT(*) FILTER (
        WHERE a.outcome IS NULL
           OR a.outcome NOT IN ('PASS', 'FAIL')
    ) AS missing_or_unevaluated_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE a.outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS check_coverage_pct
FROM expected AS e
LEFT JOIN actual AS a
  ON a.row_key = e.row_key
 AND a.rule_id = e.rule_id;
```

The query assumes **unique keys** in both `expected` and `actual`. If results appear outside the expected list, alert on **orphan results**; do not fold them into coverage. When there are zero expected checks, coverage is `N/A`, not 100%.

### 7.2. Per-Rule Statistics

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL'))
        AS evaluated_checks,
    COUNT(*) FILTER (WHERE outcome = 'FAIL')
        AS failed_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS failure_rate_pct
FROM dq_check_results
WHERE run_id = :run_id
  AND rule_set_version = :rule_set_version
GROUP BY rule_id
ORDER BY failed_checks DESC, rule_id;
```

Dashboards should display **evaluated check counts** alongside the rate. A rule with 1/2 failed checks (50%) has a very different impact from a rule with 10,000/100,000 failed checks (10%). Rule-specific metrics also need quality dimension, severity, and owner attached.

## 8. Java 17: Both Rates from Row Set and Final Results

The function below accepts **all input row keys** and final rule results, counts errored records with a `Set`, counts failed checks, and excludes unevaluated statuses from the check denominator. It also rejects duplicate row–rule pairs to prevent retry double-counting bugs.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

public final class QualityRateCalculator {
    public enum Outcome {
        PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED
    }

    public record Check(
        String rowKey, String ruleId, Outcome outcome
    ) {}

    private record CheckKey(String rowKey, String ruleId) {}

    public record Metrics(
        long inputRows,
        long errorRows,
        long evaluatedChecks,
        long failedChecks,
        long notApplicableChecks,
        long notEvaluatedChecks,
        OptionalDouble recordErrorRatePct,
        OptionalDouble checkFailureRatePct
    ) {}

    private static OptionalDouble percent(long numerator, long denominator) {
        return denominator == 0
            ? OptionalDouble.empty()
            : OptionalDouble.of(100.0 * numerator / denominator);
    }

    public static Metrics calculate(
        Set<String> inputRowKeys,
        List<Check> finalChecks
    ) {
        Objects.requireNonNull(inputRowKeys);
        Objects.requireNonNull(finalChecks);

        Set<CheckKey> uniqueChecks = new HashSet<>();
        Set<String> errorRows = new HashSet<>();
        long evaluated = 0;
        long failed = 0;
        long notApplicable = 0;
        long notEvaluated = 0;

        for (Check check : finalChecks) {
            Objects.requireNonNull(check);
            Objects.requireNonNull(check.rowKey());
            Objects.requireNonNull(check.ruleId());
            Objects.requireNonNull(check.outcome());

            if (!inputRowKeys.contains(check.rowKey())) {
                throw new IllegalArgumentException(
                    "Result outside input population: " + check.rowKey());
            }
            if (!uniqueChecks.add(
                    new CheckKey(check.rowKey(), check.ruleId()))) {
                throw new IllegalArgumentException(
                    "Duplicate final check for row/rule");
            }

            switch (check.outcome()) {
                case PASS -> evaluated++;
                case FAIL -> {
                    evaluated++;
                    failed++;
                    errorRows.add(check.rowKey());
                }
                case NOT_APPLICABLE -> notApplicable++;
                case NOT_EVALUATED -> notEvaluated++;
            }
        }

        return new Metrics(
            inputRowKeys.size(),
            errorRows.size(),
            evaluated,
            failed,
            notApplicable,
            notEvaluated,
            percent(errorRows.size(), inputRowKeys.size()),
            percent(failed, evaluated)
        );
    }
}
```

For the table in section 4, inputs of eight `rowKey`s and 24 row–rule results produce: `inputRows = 8`, `errorRows = 4`, `evaluatedChecks = 23`, `failedChecks = 6`, `notApplicableChecks = 1`. `OptionalDouble.empty()` represents a zero denominator; when rendering reports, convert it to `NULL` or `N/A` per interface contract.

**Limitations of the example:** the function only aggregates **checks that have result records**, so it does not detect mandatory rules **completely missing result rows**. To compute coverage, pass the expected checks list or reconcile via SQL as in section 7.1. In practice, filter by `run_id` and `rule_set_version` before calling the function; for large datasets, prefer aggregating in SQL or a stream processor rather than holding all history in RAM.

## 9. Interpreting by Source, Product, Region, and Time

When segmenting evaluations, overall rates can hide a severely broken source. Example:

| Source | Input Rows | Error Rows | Record Error Rate | Evaluated Checks | FAIL Checks | Check Failure Rate |
|---|---:|---:|---:|---:|---:|---:|
| `WEB` | 8,000 | 1,600 | 20.00% | 24,000 | 2,000 | 8.33% |
| `POS` | 2,000 | 100 | 5.00% | 4,000 | 150 | 3.75% |
| **Total** | **10,000** | **1,700** | **17.00%** | **28,000** | **2,150** | **7.68%** |

**Do not** average `20%` and `5%` to get the overall record error rate; calculate `(1,600+100)/(8,000+2,000) = 17%`. Likewise, do not take a simple average of the two check failure rates; use `2,150/28,000 ≈ 7.68%`.

The number of applicable rules per source can differ. If `POS` runs only two dimensions while `WEB` runs three, a lower check failure rate may reflect **lower coverage**, not genuinely higher quality. When breaking down by product or region, define the **grain**: an order containing multiple product lines will be double-counted if the entire order is attributed to each item. To aggregate non-overlapping groups, consider the **order-line** grain or define an explicit attribution rule.

### Tracking Fluctuations When Rule Sets Change

Suppose three rules ran yesterday, and ten rules—mostly easy to pass—are added today. The check failure rate can drop simply because the **denominator grew**, even if zero records were fixed. Conversely, adding a rule that catches previously missed defects can raise the record error rate even when source data did not change.

To compare across time, always store `dataset_id`, `run_id`, `batch_id`, `rule_set_version`, active rule list, applicability conditions, input row count, numerator/denominator, coverage, and execution timestamp. Compare within the same source type, seasonality, time slot, or product when source characteristics differ.

## 10. Using Both Rates in Monitoring and Quality Gates

Both metrics should be used **together**, alongside error counts, severity, data freshness, and coverage. Illustrative policy examples:

| Condition | Meaning | Possible Response |
|---|---|---|
| Any row missing transaction key or having unresolved duplicate key | Critical error regardless of low rate. | Quarantine/block publishing the affected subset, investigate source. |
| Overall record error rate exceeds 2% | Significant share of rows affected. | Alert owner and drill down by source/segment. |
| Check failure rate of a critical rule exceeds 5% | That specific rule has issues on evaluated checks. | Investigate root cause by `rule_id`. |
| Mandatory check coverage below 100% | Insufficient quality evidence. | Do not mark batch "fully evaluated"; check job health. |
| Scheduled batch has no data | Missing data, even with zero `FAIL` checks. | Alert on volume/freshness, check ingestion and manifest. |

The thresholds above are for practice only; tune them to SLAs, data criticality, error costs, and remediation capacity. One bad row in a high-value transaction may be far more severe than many rows missing an optional description.

**Response workflow:**

1. Verify population, rule version, batch presence, and coverage; rule out infrastructure errors causing missed checks.
2. Use **record error rate** to quantify affected rows; use **per-rule check failure rate** to pinpoint dominant failure patterns.
3. Trace `row_key`, `rule_id`, `reason_code`, batch, and source system; protect sensitive data and avoid dumping personal payloads into public logs.
4. Classify as source error, mapping error, calculation error, or monitoring bug; assign the appropriate owner.
5. Remediate under control, run an **idempotent** replay, reconcile row and check counts, and avoid creating duplicates during reprocessing.
6. Re-verify published outputs, late arrivals, coverage, and per-dimension rates before closing the incident.

A secondary metric helps assess **violation overlap**:

\[
\text{Failures per affected record}
=\frac{\text{FAIL check count}}{\text{records with at least one FAIL}}
\]

In the eight-row example: `6/4 = 1.5` FAIL checks per error row. This metric does not directly indicate severity because it depends on rule count and granularity; if there are no error rows, the division is undefined.

## 11. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| `COUNT(FAIL)/COUNT(rows)` called record error rate | A row failing multiple rules can push the result over 100%. | Count distinct rows with ≥ 1 `FAIL`. |
| Using results table row count as population | Unchecked rows disappear. | Use input records table and `LEFT JOIN`. |
| Counting each retry as a data error | Same failure is counted repeatedly. | Select single final result per run/row/rule/version. |
| Treating `NOT_APPLICABLE` as `PASS` | Inflates evaluated check denominator, artificially lowering `FAIL` rate. | Exclude from evaluated checks; track applicability separately. |
| Treating `NOT_EVALUATED` as `PASS` | Masks missing coverage. | Reconcile expected checks and alert on incomplete runs. |
| Summing failure rates of multiple rules for row error rate | Multi-error rows are counted multiple times. | Compute by `row_key` over the rule set in scope. |
| Averaging source rates without denominator weighting | Misrepresents actual scale. | Total numerator / total denominator at the same grain. |
| Mixing dataset-level rules with row-level rules | No consistent denominator or unit. | Separate `rule_scope` and measure independently. |
| Seeing `0` errors on an empty batch and reporting pass | No data to conclude from. | Return `N/A`, check batch presence and volume. |
| Reporting only percentages without counts or severity | Can misjudge real impact. | Show numerator, denominator, coverage, rule, and owner. |

## 12. Hands-On Practice

### Exercise 1 — One Row with Multiple Errors

A batch has **10 rows** and **4 rules**, with all rules running completely on all rows. Three rows have errors: `a` violates 3 rules; `b` violates 2 rules; `c` violates 1 rule. The remaining seven rows all `PASS`.

**Tasks:** compute record error rate, check failure rate, average `FAIL` checks per affected row; explain why `6/10` is not the record error rate.

### Exercise 2 — Missing Checks

A batch has **100 rows**, each required to run **2 mandatory rules**. The pipeline obtained `PASS`/`FAIL` outcomes for only **150** of the **200** expected checks; there are **15** `FAIL` checks across **12** distinct records.

**Tasks:** compute both observed rates and coverage; explain why the remaining 88 rows cannot be certified completely clean.

### Exercise 3 — Writing SQL/Java

1. Using the `dq_run_rows` and `dq_check_results` model, write SQL returning `input_rows`, `error_rows`, `evaluated_checks`, `failed_checks`, record error rate, and check failure rate per `run_id`.
2. Write a query finding rows with **at least two** `FAIL` rules, attaching source ID and rule IDs for investigation.
3. Upgrade `QualityRateCalculator` to accept the expected checks set; return `OptionalDouble.empty()` for coverage if zero checks are expected.
4. An accuracy rule runs only when source reconciliation documents exist: describe how to determine `applicable` and why reconciliation coverage must also be published.
5. A batch has `input_rows = 0` and zero `FAIL`s: what status must the monitoring process report?

### Reference Answers

**Exercise 1:** total evaluated checks `10 × 4 = 40`; total `FAIL = 3+2+1 = 6`. Record error rate `3/10 = 30%`; check failure rate `6/40 = 15%`; FAIL checks per affected row `6/3 = 2`. `6/10 = 60%` represents **FAIL checks per 100 rows** (scaled to 10 rows), a different unit, not the error-row rate.

**Exercise 2:** check failure rate `15/150 = 10%`; observed record error rate `12/100 = 12%`; coverage `150/200 = 75%`. There are **50** mandatory checks without results yet; rows with no observed errors may still be insufficiently checked. Only when coverage meets requirements or an approved exception exists is there a basis to certify the data under policy.

**Exercise 3:** find multi-error rows with `GROUP BY row_key HAVING COUNT(*) FILTER (WHERE outcome='FAIL') >= 2`, filtering `run_id` and `rule_set_version` first. For accuracy, the evaluated-checks denominator is the count of **audited** rows; audit coverage uses verified rows / total rows in the expected reconciliation set. An empty batch requires a volume/batch-presence alert and `N/A` for rates lacking a denominator.

## 13. Production Readiness Checklist

1. **Define the grain**: source row, business row, event, or dataset; never mix retry attempts with rule evaluations.
2. **Preserve the population**: store input row count before filtering failures and quarantine results.
3. **Version the rule set**: store `run_id`, `rule_id`, `rule_set_version`, and applicability conditions.
4. **Distinguish outcomes**: `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`, timeouts, and infrastructure errors.
5. **Measure coverage**: compare actual outcomes against expected mandatory checks, including completely missing checks.
6. **Store numerators and denominators**: aggregate with proper weights, drill down by source/product/region and severity.
7. **Connect to pipeline monitoring**: track volume, freshness, error rates, job status, error record handling, and idempotent replay.

**Key takeaway:** **Record error rate** answers *"How many rows were affected at least once?"*; **check failure rate** answers *"How many executed evaluations returned FAIL?"*. Publish both alongside **coverage, absolute counts, rule set, and measurement scope** to make reliable data quality decisions.
