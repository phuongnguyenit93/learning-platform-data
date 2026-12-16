# Checking Accuracy via Manually Verified Samples

An orders table can achieve **100% non-null values**, valid data types, valid amount domains, and zero duplicate keys, yet still record the **wrong recipient**, **wrong paid amount**, or **wrong shipping address**. Such errors often cannot be proven by syntax checks or internal SQL rules alone: we must compare data against **evidence reflecting real-world facts**.

Within the **Accuracy** chapter of the **DATA_QUALITY** module, this lesson presents how to **evaluate accuracy using a procedurally human-verified sample of records**. The method combines data profiling, controlled sampling, source evidence, labeling, metric computation, uncertainty estimation, SQL/Java quality controls, and handling erroneous records. It complements the other five dimensions: **completeness, validity, consistency, uniqueness, and timeliness**.

> **Principle:** "Valid value" does not mean "accurate real-world value"; "zero errors found in a sample" also does not prove the entire dataset is error-free.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **accuracy** from **validity**, **completeness**, and **consistency**; determine sufficiently trustworthy evidence to establish a true value.
2. Define a verification contract specifying fields, grain, timestamps, reference sources, pass/fail criteria, and severity.
3. Design a **sampling frame**, draw simple random and stratified samples, and avoid false generalization from risk-targeted samples.
4. Organize a manual verification workflow: labeling guidelines, reviewers, disagreement handling, evidence, and unverifiable states.
5. Use PostgreSQL to draw reproducible samples, store verification outcomes, and count errors by group.
6. Compute **weighted estimated error rates** when sampling rates differ across strata; state the limits of statistical inference.
7. Use Java 17+ to aggregate results and carry out investigation, quarantine, remediation, re-measurement, and monitoring actions.

## 2. How Does Accuracy Differ from Validity and Consistency?

**Accuracy** is the degree to which a value or data representation reflects the true entity, event, or value **under an agreed definition and at the appropriate point in time**.

| Data | Other Checks It May Pass | Accuracy Issue |
|---|---|---|
| `customer_id = C-102` | Non-null, references an existing customer | The order actually belongs to **C-201** due to wrong account mapping. |
| `amount_vnd = 500000` | Positive integer within allowed domain | Authoritative payment document shows **450000 VND**. |
| `delivery_city = 'Đà Nẵng'` | Valid city in the catalog | Actual delivery address of the order is **Huế**. |
| `status = 'DELIVERED'` | Belongs to allowed status set | Reliable delivery log recorded **not yet delivered** at reconciliation time. |

- **Completeness:** are required fields or records present?
- **Validity:** do values conform to type, format, domain, and business rules?
- **Consistency:** do data match across systems or tables under the same definition?
- **Uniqueness:** were entities/events accidentally duplicated?
- **Timeliness:** is data fresh enough for use?
- **Accuracy:** do values **reflect the actual reality to be represented**?

If `raw_orders` and `fact_orders` both record the same wrong amount of 500,000 VND, cross-table reconciliation may **match completely**; that is evidence of internal consistency, **not** evidence of amount accuracy. Conversely, a record showing the exact paid amount yet loaded past the reporting deadline can still be **accurate yet untimely**.

**Intended use determines the scope of accuracy required.** Orders used for partner payouts may require row-level precision on amounts and transaction IDs; a trend dashboard may prioritize aggregate totals and discrepancy magnitudes by group. Never replace a critical rule with an average quality score.

## 3. When Is Manual Verification Needed?

Automated checks work when reliable reference sources and clear mappings exist. However, manual verification is valuable when:

1. The truth to verify resides in **documents**, invoices, delivery proofs, contracts, authorized audio recordings, or unstructured files.
2. Multiple systems report conflicting values, requiring domain experts to decide which source is authoritative **at that point in time**.
3. Values require business interpretation, such as classifying an event, confirming an address, or reconciling adjusted amounts.
4. You want to **independently evaluate** the accuracy of an existing automated rule or labeling model.
5. You want to discover whether real-world defects are slipping past syntax/validity checks and transformation steps.

**Manual verification is not automatically "ground truth."** Two reviewers can interpret a document differently; the document itself may be incomplete or wrong. Disclose **authoritative source, trust level, effective time, and dispute resolution rules**. When reliable evidence is absent, return **UNVERIFIABLE** rather than forcing reviewers to guess right/wrong.

### 3.1. "Correct" Must Be Defined at the Right Grain

Suppose we audit `fact_orders`, where one row represents one order. There are at least three choices:

- **Field accuracy:** does `amount_vnd` match the contract-defined amount?
- **Record accuracy:** are all **critical fields** of an order accurate?
- **Event accuracy:** was the delivery status accurate at **the time the event occurred**?

A record can have an accurate `amount_vnd` yet a wrong `customer_id`. Therefore, **never call it "record accuracy rate" when only an amount field was checked**. If you want a "fully accurate record" metric, specify the mandatory field set and row-level aggregation rule.

### 3.2. Correct Evidence Must Match the Point in Time

An address can change after the order date. The current address in the customers table **does not automatically prove** the address at order creation time was wrong. Similarly, a ledger correction made the next day does not mean yesterday's data version was wrong under the same definition.

Each verification ticket should carry **event_time**, **snapshot_as_of**, **evidence_as_of**, and verification timestamp. Specify whether you are checking **truth at transaction time**, **current state**, or **subsequently corrected value**. If the two sides differ in timestamp, flag for investigation instead of rushing to declare an error.

## 4. Designing a Manual Verification Contract

Before drawing a sample, agree on a versioned **accuracy verification contract**:

| Component | Example |
|---|---|
| `check_id` | `PAID_ORDER_AMOUNT_ACCURACY` |
| `check_version` | `1.0.0` |
| Dataset and snapshot | `fact_orders`, `snapshot_id = S-2026-12-10` |
| Grain | One `(source_system, source_row_id)` representing one paid order |
| Scope | Only `status = 'PAID'`, finalized batches; exclude cases before settlement cutoff |
| Value checked | `amount_vnd` in target table |
| What does "correct" mean? | Matches `settled_vnd` on the final document after verifying fees/discounts/refunds |
| Evidence source | Approved payment document with ID and snapshot/version |
| Unit and tolerance | VND, per approved rounding formula; e.g., **0 VND** discrepancy |
| Verification outcomes | `CORRECT`, `WRONG`, `UNVERIFIABLE`; incomplete is `PENDING` |
| Critical error action | File incident and block affected dataset slice per policy |
| Owners | Payments operations team and data team |
| Traceability | `sample_id`, `reviewer_id`, `evidence_ref`, `adjudication_version`, timestamps |

These table names, evidence sources, and thresholds are **assumptions for learning**, not a universal policy for every system. If an order has multiple collections or refunds, define the **appropriate sum of documents**, rather than treating any single ledger line as the default truth.

### 4.1. Categorizing Errors to Be Actionable

Alongside right/wrong labels, use reason codes such as:

| `reason_code` | Meaning | Investigation Action |
|---|---|---|
| `WRONG_CUSTOMER_MAPPING` | Mapped to wrong customer | Check JOIN keys and account merge history |
| `WRONG_AMOUNT` | Amount differs from authoritative document | Trace formula, refunds, FX rate, fees, and rounding |
| `STALE_SOURCE_VALUE` | Value reflects an old version instead of target timestamp | Check CDC, effective times, and watermarks |
| `WRONG_EVENT_STATUS` | Status does not reflect actual event | Compare independent event logs and update order |
| `INSUFFICIENT_EVIDENCE` | Cannot determine right/wrong | Gather more evidence; never guess labels |

Reason codes aid trend analysis, yet **do not conflate a hypothesized cause with a proven root cause**. Attach the verified root cause only after investigation.

## 5. Drawing a Representative Sample: Whom and How Many Rows?

Large datasets may hold millions of records, impossible to verify manually in full. Hence define a **sampling frame**: the exact set of records *eligible to be selected*, under a frozen snapshot and scope.

### 5.1. Steps to Build a Sampling Frame

1. **Freeze the snapshot:** lock `snapshot_id`, cutoff time, schema, rule version, and reference sources. Never mix subsequently backfilled records into the original frame.
2. **Verify grain:** one `source_row_id` must not represent two distinct orders in the same source and snapshot. Fix duplicate keys before sampling.
3. **Define the eligible set:** e.g., `PAID` orders that completed reconciliation; log row counts excluded by each filter.
4. **Define strata requiring guaranteed observation:** source, region, product, app channel, time, transaction amount, or risk tier.
5. **Select method and sample size:** simple random or stratified sampling; use supplementary risk-targeted samples to hunt severe defects.
6. **Persist the selected list:** retain `sample_id`, key list, seed, selection algorithm, population per stratum, and dataset version evidence.

If the source failed to ingest completely, sampling from `fact_orders` **cannot inspect orders that never appeared**. Therefore, run independent completeness checks using a manifest or authoritative system. A representative sample of **ingested data** does not automatically represent **all events that occurred**.

### 5.2. Sampling Methods and Their Limits

| Method | Strengths | Risks / Usage |
|---|---|---|
| Simple random from frozen set | Easy to explain and estimate overall rate when every row has equal selection probability | Small, high-risk groups may miss representation in the sample |
| **Stratified random** by source/region | Guarantees enough observations per stratum; supports weighted overall estimates | Must know each stratum's population and apply **correct weights** when combining |
| Risk-targeted sampling (large amounts, anomalous changes, suspected fraud) | Effective for finding severe errors | **Never extrapolate this sample's error rate to the whole population** without known selection probabilities |
| Convenience or reviewer-chosen sampling | Fast for investigating a single case | Introduces selection bias; not representative |
| Periodic sampling over time | Easy to observe across cycles | Can miss periodicity or sync with data cadence; check seasonality |

You can run **two parallel tracks**: a probability sample to estimate overall accuracy, and a purposive sample to catch high-risk defects. Reports must **keep both tracks separate**, never pooling counts to fabricate a "system accuracy rate."

### 5.3. Sample Size and Uncertainty

For **simple random sampling**, a sufficiently large population, binary pass/fail outcomes, and approximate independence, a common planning formula is:

\[
n_0 \approx \frac{z^2 p(1-p)}{e^2}
\]

Where `z` is the standard normal quantile for the confidence level (about **1.96** at 95%), `p` is the expected error rate, and `e` is the desired absolute margin of error. When `p` is unknown, `p=0.5` yields the most conservative design: with `e=0.05`, `n_0 ≈ 385`.

**The number 385 does not guarantee "95% quality."** It is only an approximation for the sampling error of a **proportion** under design assumptions. For small populations, apply finite-population correction; for stratified or cluster designs, very low error rates, correlated data, or high unverifiable counts, adjust to match the actual design.

Finding **0 errors in 50 samples** does not mean 100% accurate data. For rare yet high-impact errors, increasing sample size alone never replaces full-dataset preventive rules. When publishing estimate reliability, compute **design-appropriate confidence intervals** (such as Wilson for simple random proportions, or weighted estimators and stratified variance), rather than displaying only a rounded percentage.

## 6. Controlled Manual Verification Workflow

An independent review process comprises:

1. **Lock sample and scoring guide:** define snapshot, record keys, `CORRECT/WRONG/UNVERIFIABLE` criteria, edge cases, and evidence authority.
2. **Prepare verification tickets:** display only needed fields and evidence; enforce permissions, mask PII, and record effective timestamps. Avoid pre-populating algorithmic conclusions if that could induce confirmation bias.
3. **First reviewer:** inspect documents and label each assigned field, with `reason_code` and `evidence_ref`. If evidence is insufficient, label `UNVERIFIABLE`.
4. **Independent check:** a second reviewer independently evaluates part or all critical samples under the same guide. Measure agreement and analyze disagreements; high agreement does not guarantee truth if both rely on the same faulty document.
5. **Adjudication:** an authorized adjudicator resolves disagreements, decides the final label or `UNVERIFIABLE`, and preserves rationale, version, and both initial assessments.
6. **Finalize labels and compute metrics:** keep **exactly one final label per `(sample, record, field)`**. Distinguish `PENDING` (unfinished) from `UNVERIFIABLE` (checked, insufficient evidence).
7. **Publish conclusions:** report error rate, population, sample size, verification coverage, unverifiable count, uncertainty, and critical defects.
8. **Remediate and calibrate:** file incidents, reconcile raw/staging/fact, fix at the authoritative source, execute idempotent replays, re-measure, and monitor recurrence.

**Never mutate data under review before capturing original evidence.** Fixing a wrong value directly in the sampled table destroys the ability to explain why the earlier audit flagged an error. Retain original value, revised value, approver, and timestamp per retention policy.

### 6.1. Reviewer Quality Control

Train reviewers on a **calibrated gold-standard example set** covering clearly right, clearly wrong, disputed, and insufficient-evidence cases. Periodically re-inject known samples to monitor consistency; if major divergence appears across reviewers or time periods, recalibrate the guidelines.

When computing **Cohen's kappa** or agreement statistics, remember they measure **inter-rater agreement**, not direct accuracy against reality. Never use an agreement score as a substitute for adjudicating conflicting evidence.

## 7. PostgreSQL Practice: Reproducible Sampling

Suppose table `raw_orders` has columns:

```text
raw_orders(
    snapshot_id TEXT,
    source_system TEXT,   -- WEB or PARTNER
    source_row_id TEXT,
    status TEXT,          -- PAID...
    amount_vnd NUMERIC(18,2),
    event_ts TIMESTAMPTZ
)
```

Each `(snapshot_id, source_system, source_row_id)` must be unique; `source_system` and `source_row_id` non-empty. Before sampling, verify uniqueness, `PAID` scope, snapshot completeness, and reference stability.

### 7.1. Counting Rows per Stratum

```sql
-- PostgreSQL 15+. $1 is the frozen snapshot_id.
SELECT
    source_system,
    COUNT(*) AS population_rows
FROM raw_orders
WHERE snapshot_id = $1
  AND status = 'PAID'
GROUP BY source_system
ORDER BY source_system NULLS FIRST;
```

If an expected source **is absent**, `GROUP BY` produces no row for it. Reconcile against the source catalog/manifest; never treat an absent source as a zero-error group.

### 7.2. Selecting 50 Rows per Source Using Stable Hash Ordering

A stratified sample can sort by hash using a stored seed. `$2` is the row count per **each source**; `$3` is the sampling seed string:

```sql
WITH ranked AS (
    SELECT
        snapshot_id,
        source_system,
        source_row_id,
        amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY source_system
            ORDER BY MD5(
                $3::text || '|' || snapshot_id || '|' ||
                source_system || '|' || source_row_id
            ), source_row_id
        ) AS sample_rank,
        COUNT(*) OVER (
            PARTITION BY source_system
        ) AS population_in_source
    FROM raw_orders
    WHERE snapshot_id = $1
      AND status = 'PAID'
)
SELECT
    snapshot_id, source_system, source_row_id,
    amount_vnd, sample_rank, population_in_source
FROM ranked
WHERE sample_rank <= $2
ORDER BY source_system, sample_rank;
```

**Conditions for valid sample interpretation:**

- Keep **immutable snapshot**, seed, hash algorithm, filters, sorting logic, and unique keys; identical inputs and seed must reproduce the exact list. This is *reproducible pseudorandom* selection, not automatically suitable for legal or cryptographic randomness audits.
- Verify every stratum has positive population; if a stratum has fewer than 50 rows, all rows are taken, and the exact selection probability must be recorded.
- Picking 50 rows from WEB and 50 from PARTNER when WEB has a much larger population is **disproportionate sampling**. Never treat the 100 sampled rows as a simple random sample of the entire population.
- Never perform a one-to-many `JOIN` before `ROW_NUMBER`; doing so gives one order multiple chances of selection.
- Persist the sampled key list in a versioned store; never re-draw a new sample after seeing the error rate just to get nicer numbers.

For large tables, hash-sorting the entire population can be expensive. Production systems can use stratified reservoir sampling or reproducible distributed sampling algorithms, provided they **prove selection probabilities and trace to the same snapshot**.

## 8. Storing Verification Labels and Measuring Results in SQL

The illustrative design separates the **selected record list** from the **final adjudicated label**. Sensitive document contents need not live in metric tables.

```sql
CREATE TABLE dq_accuracy_sample (
    sample_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_row_id TEXT NOT NULL,
    sample_rank BIGINT NOT NULL,
    PRIMARY KEY (sample_id, source_system, source_row_id),
    UNIQUE (sample_id, source_system, sample_rank)
);

CREATE TABLE dq_accuracy_adjudication (
    sample_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_row_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    verdict TEXT NOT NULL
        CHECK (verdict IN ('CORRECT', 'WRONG', 'UNVERIFIABLE')),
    reason_code TEXT,
    evidence_ref TEXT,
    adjudication_version TEXT NOT NULL,
    adjudicated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        sample_id, source_system, source_row_id, field_name
    ),
    FOREIGN KEY (sample_id, source_system, source_row_id)
        REFERENCES dq_accuracy_sample (
            sample_id, source_system, source_row_id
        )
);
```

One row in `dq_accuracy_sample` represents **one selected event**; one field holds **one current adjudicated label**. If you need to store both review rounds and adjudication history, maintain a separate **append-only** history table; this example stores only the final state. Never use a final-state table to erase evidence of disagreements.

### 8.1. Counting Correct/Wrong/Unverifiable by Source

Assume the sample is identified by `$1` and we are verifying `amount_vnd`. Rows lacking a final label are treated as **PENDING**, not **UNVERIFIABLE**:

```sql
WITH labels AS (
    SELECT
        s.source_system,
        s.source_row_id,
        COALESCE(a.verdict, 'PENDING') AS verdict
    FROM dq_accuracy_sample AS s
    LEFT JOIN dq_accuracy_adjudication AS a
      ON a.sample_id = s.sample_id
     AND a.source_system = s.source_system
     AND a.source_row_id = s.source_row_id
     AND a.field_name = 'amount_vnd'
    WHERE s.sample_id = $1
)
SELECT
    source_system,
    COUNT(*) AS sampled_rows,
    COUNT(*) FILTER (WHERE verdict = 'CORRECT')
        AS verified_correct,
    COUNT(*) FILTER (WHERE verdict = 'WRONG')
        AS verified_wrong,
    COUNT(*) FILTER (WHERE verdict = 'UNVERIFIABLE')
        AS unverifiable,
    COUNT(*) FILTER (WHERE verdict = 'PENDING')
        AS pending,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE verdict = 'WRONG')
        / NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('CORRECT', 'WRONG')
            ), 0
        ),
        2
    ) AS wrong_pct_among_verifiable
FROM labels
GROUP BY source_system
ORDER BY source_system;
```

**Watch the denominator:** `wrong_pct_among_verifiable` counts only `CORRECT/WRONG` rows; it is not the guaranteed error rate of the **entire sample**, especially when the mechanism behind missing evidence correlates with bad data. Always publish **`unverifiable` and `pending` separately**.

Once verification is complete, a cautious disclosure reports the **pure deterministic bounds due to undetermined labels** (not a sampling confidence interval):

```text
error_lower_bound = verified_wrong / sampled_rows
error_upper_bound = (verified_wrong + unverifiable) / sampled_rows
```

While `PENDING` rows remain, do not publish final evaluation conclusions; report progress instead of treating unfinished rows as valid. The bounds above assume every sample was reviewed and `UNVERIFIABLE` rows could be either right or wrong; they **do not reflect sampling error**.

### 8.2. Verifying Stratum Representativeness

Before combining the full sample, store each source's population from the exact snapshot. For `amount_vnd`, a useful report includes:

| Source | Population `N_h` | Sample `n_h` | Wrong `e_h` | Sample Error Rate |
|---|---:|---:|---:|---:|
| WEB | 8,000 | 50 | 2 | 4% |
| PARTNER | 2,000 | 50 | 10 | 20% |
| **Sample Total** | **10,000** | **100** | **12** | **12% unweighted** |

If **each stratum was drawn via equal-probability random sampling**, all rows are completely verified, and zero `UNVERIFIABLE` rows exist, the population error rate estimator is:

\[
\hat p_{\mathrm{error}}
  = \sum_h \frac{N_h}{N} \cdot \frac{e_h}{n_h}
\]

Example:

```text
WEB weight     = 8,000 / 10,000 = 0.80
PARTNER weight = 2,000 / 10,000 = 0.20

Overall error estimate:
  0.80 × (2 / 50) + 0.20 × (10 / 50)
= 0.80 × 4%       + 0.20 × 20%
= 7.20%

Estimated accuracy of amount_vnd:
  100% - 7.20% = 92.80%
```

**12%** is the error rate within the **equally sized sample across two sources**, whereas **7.20%** is the estimated error rate **of the 10,000-row population** under the stated stratified design. Do not multiply 7.20% to claim "there are definitely 720 erroneous rows": it is an estimate with sampling uncertainty. When strata are uninspected, samples are risk-targeted, or evidence is missing, **never apply this formula as if all assumptions held**.

### 8.3. Retrieving Population and Sample Counts from SQL

Assume `$1` is `sample_id` and `$2` is `snapshot_id`. Before running the query, verify every row in `sample_id` has **the exact `snapshot_id = $2`** and no duplicate samples exist; this validates sample consistency:

```sql
WITH population AS (
    SELECT source_system, COUNT(*) AS population_rows
    FROM raw_orders
    WHERE snapshot_id = $2
      AND status = 'PAID'
    GROUP BY source_system
),
sample_counts AS (
    SELECT
        s.source_system,
        COUNT(*) AS sampled_rows,
        COUNT(*) FILTER (
            WHERE a.verdict = 'WRONG'
        ) AS wrong_rows,
        COUNT(*) FILTER (
            WHERE a.verdict = 'CORRECT'
        ) AS correct_rows,
        COUNT(*) FILTER (
            WHERE a.verdict = 'UNVERIFIABLE'
        ) AS unverifiable_rows,
        COUNT(*) FILTER (
            WHERE a.verdict IS NULL
        ) AS pending_rows
    FROM dq_accuracy_sample AS s
    LEFT JOIN dq_accuracy_adjudication AS a
      ON a.sample_id = s.sample_id
     AND a.source_system = s.source_system
     AND a.source_row_id = s.source_row_id
     AND a.field_name = 'amount_vnd'
    WHERE s.sample_id = $1
      AND s.snapshot_id = $2
    GROUP BY s.source_system
)
SELECT
    p.source_system,
    p.population_rows,
    COALESCE(sc.sampled_rows, 0) AS sampled_rows,
    COALESCE(sc.wrong_rows, 0) AS wrong_rows,
    COALESCE(sc.correct_rows, 0) AS correct_rows,
    COALESCE(sc.unverifiable_rows, 0) AS unverifiable_rows,
    COALESCE(sc.pending_rows, 0) AS pending_rows,
    ROUND(
        100.0 * p.population_rows
        / NULLIF(SUM(p.population_rows) OVER (), 0),
        2
    ) AS population_weight_pct
FROM population AS p
LEFT JOIN sample_counts AS sc USING (source_system)
ORDER BY p.source_system;
```

This query **refuses to fabricate an overall estimate when a stratum is missing**. Operators compute the weighted result only after confirming: duplicate sample keys = 0; every source in the frame has selected rows; all rows are adjudicated; zero or explicitly handled unverifiable rows; and selection probabilities within each stratum match assumptions. `population_weight_pct` is the **population** weight, not the sample share.

## 9. Java 17+: Aggregating Stratified Estimates

The Java snippet below accepts fully verified results across strata from the same snapshot. To illustrate the calculation, the method **refuses to compute an overall estimate** if any stratum lacks samples or still has unverifiable/pending rows. In real applications, you can also emit lower/upper bounds, confidence intervals, or an `UNKNOWN` status per policy.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

public final class ManualAccuracyEstimate {
    public record Stratum(
        String source,
        long population,
        long sampled,
        long wrong,
        long unverifiable,
        long pending
    ) {}

    public static BigDecimal weightedErrorPercent(
            List<Stratum> strata) {
        if (strata == null || strata.isEmpty())
            throw new IllegalArgumentException("No strata");

        long populationTotal = 0;
        for (Stratum s : strata) {
            if (s == null || s.source() == null
                    || s.population() <= 0
                    || s.sampled() <= 0
                    || s.sampled() > s.population()
                    || s.wrong() < 0
                    || s.unverifiable() < 0
                    || s.pending() < 0
                    || s.wrong() + s.unverifiable()
                       + s.pending() > s.sampled()) {
                throw new IllegalArgumentException(
                    "Invalid stratum counts"
                );
            }
            if (s.unverifiable() > 0 || s.pending() > 0)
                throw new IllegalArgumentException(
                    "Accuracy not fully verifiable"
                );
            populationTotal = Math.addExact(
                populationTotal, s.population()
            );
        }

        BigDecimal total = BigDecimal.valueOf(populationTotal);
        BigDecimal estimatedError = BigDecimal.ZERO;

        for (Stratum s : strata) {
            BigDecimal weight = BigDecimal.valueOf(s.population())
                .divide(total, 12, RoundingMode.HALF_EVEN);
            BigDecimal errorInStratum = BigDecimal.valueOf(s.wrong())
                .divide(BigDecimal.valueOf(s.sampled()), 12,
                        RoundingMode.HALF_EVEN);
            estimatedError = estimatedError.add(
                weight.multiply(errorInStratum)
            );
        }

        return estimatedError.multiply(BigDecimal.valueOf(100))
            .setScale(2, RoundingMode.HALF_UP);
    }

    public static void main(String[] args) {
        List<Stratum> bySource = List.of(
            new Stratum("WEB",     8000, 50,  2, 0, 0),
            new Stratum("PARTNER", 2000, 50, 10, 0, 0)
        );
        System.out.println(weightedErrorPercent(bySource));
        // 7.20
    }
}
```

The illustrative function computes a **point estimate**, does not compute confidence intervals, does not prove the sample was drawn randomly, and does not know the true/false status of unverifiable rows. Small sample counts leave substantial uncertainty. When comparing two periods, compare at the same grain and rule/evidence versions, using confidence intervals or proper hypothesis tests; never conclude quality improved from a fluctuation of a few percentage points.

## 10. From Verification Results to Quality Decisions

A practical metric suite should maintain **multiple independent measures**:

| Metric | Denominator / Scope | Meaning |
|---|---|---|
| `verified_wrong_count` | Rows adjudicated as `CORRECT/WRONG` | **Verified** error count in sample |
| `wrong_pct_among_verifiable` | `WRONG / (CORRECT + WRONG)` | Error rate among **sufficiently evidenced** rows; does not automatically represent the population |
| `unverifiable_pct` | `UNVERIFIABLE / sampled_rows` | Degree of missing evidence preventing conclusions |
| `review_completion_pct` | `(CORRECT + WRONG + UNVERIFIABLE) / sampled_rows` | Sample review completion progress, distinct from accuracy |
| `weighted_error_estimate` | Stratum population weights | Population estimate **if design permits** |
| `critical_verified_errors` | Verified errors with severe impact | Gate blocker independent of sample rate |
| `reviewer_disagreement_pct` | Tickets reviewed by two reviewers | Verification process quality; **not** a substitute for accuracy |

For example, a single wrong customer mapping found in 1/100 samples may require **BLOCK** for personalized decisions or payouts. Never let a high overall accuracy rate offset a critical defect. **Action thresholds must be approved by data owners and consumers**, versioned, and state clearly when to halt, conditionally release, or investigate further.

### 10.1. Cases Where You Must Never Auto-Mark PASS

- Sample still has **PENDING** rows or too many `UNVERIFIABLE` rows to support an estimate.
- Sampling frame omitted a major source or the snapshot was not closed.
- Sample was drawn solely from "suspected faulty" records yet extrapolated to all records.
- Evidence is not independent or changed after review without version traces.
- A mandatory business rule already has a verified critical defect.
- A table looks valid after transformation, yet document reconciliation reveals both source system and target table share the same error.

When reliable estimation is impossible, return **INSUFFICIENT_EVIDENCE/UNKNOWN**, stating what is missing and next actions. Never turn "no errors observed" into "proven accurate."

## 11. Investigation, Quarantine, and Post-Verification Monitoring

Once a `WRONG` label is found, operators must distinguish **detection** from **root cause**:

1. **Scope impact:** identify affected fields, orders, customers, sources, timeframes, monetary exposure, and dependent consumers. Search for similar records outside the sample using automated rules if available.
2. **Trace lineage:** compare authoritative payload/documents across raw → staging → fact. Determine whether the defect originated at the source, during mapping/JOIN, or from stale reference data.
3. **Controlled quarantine:** route risky records into quarantine or block impacted reports; never manually alter amounts or customer mappings before verification.
4. **Fix at the right source:** authorized owners confirm the new value, retaining before/after versions, rationale, timestamp, evidence, and rollback path.
5. **Idempotent replay:** verify row counts, key sets, reconciliation outcomes, and timeliness. A replay must never duplicate transactions.
6. **Expand verification:** if errors cluster in PARTNER or one app version, draw supplementary samples to **isolate the incident**, while keeping investigative samples separate from overall rate-estimation samples.
7. **Prevent recurrence:** add suitable SQL/Java rules, schedule periodic sampling, monitor reviewer disagreement, and review threshold policies.

To track over time, record `dataset`, `snapshot_id`, `sample_id`, `rule_version`, `evidence_version`, `population_N`, `sample_n`, correct/wrong/unverifiable counts, source groups, estimates, uncertainty, approvers, and gate decisions. Never put sensitive document images inside metric dashboards; use `evidence_ref` pointing to an access-controlled, encrypted store with proper retention.

### 11.1. An "Accuracy" Defect Can Be Masked by Other Checks

| Scenario | Metrics That May Still Look Good | Additional Checks Needed |
|---|---|---|
| Both raw and fact record the same wrong amount | Validity, internal consistency | Reconcile against independent documents |
| Customer table has valid FK yet maps to wrong person | Completeness, referential integrity | Verify identity against events and evidence |
| Delivery status is a valid enum yet wrong at cutoff | Validity | Check event timestamps and logistics logs |
| Bad orders dropped from target before sampling | Accuracy of remaining rows looks high | Report quarantine rate and pipeline-wide completeness |
| Sampling only orders with easy-to-find documents | Sample error rate looks low | Report `UNVERIFIABLE` and selection bias |

Therefore, accuracy assessment must work alongside **source profiling**, **mandatory rules**, **end-to-end reconciliation**, **anomaly monitoring**, and auditable manual verification.

## 12. Practice Exercise: Stratified Sampling of Paid Orders

A snapshot `S-01` has exactly **10,000 PAID orders**, comprising:

| Source | Population | Randomly Selected Rows in Stratum | Amount Verification Result |
|---|---:|---:|---|
| WEB | 8,000 | 50 | 48 CORRECT, 2 WRONG |
| PARTNER | 2,000 | 50 | 40 CORRECT, 10 WRONG |

The sample is finalized with zero `UNVERIFIABLE/PENDING` rows; each stratum was drawn with equal probability within the stratum. One of the two wrong-amount rows in WEB is a defect that could trigger an erroneous customer refund. A separate investigative sample picked 20 additional suspected anomalous PARTNER orders and found 8 wrong orders.

**Questions:**

1. Compute the **within-sample error rate for each source**, the unweighted error rate across the 100 samples, and the estimated error rate for the 10,000 orders.
2. Compute the estimated accuracy rate of the **amount field** and explain why you cannot conclude an exact 92.80% accuracy.
3. May you add the 8 defects from the 20 supplementary investigative orders to the 12 defects of the probability sample and divide by 120 to report the population error rate?
4. If 5 PARTNER samples turn into `UNVERIFIABLE` after adjudication, why can't you simply drop those 5 rows and treat the remaining rate as representative?
5. For data used to drive refund decisions, what must operations do regarding the verified critical defect?
6. List at least six fields that must be stored so another person can reproduce the evaluation.

### Reference Answers

1. WEB: `2/50 = 4%`; PARTNER: `10/50 = 20%`. Error rate on the **100-row sample** is `12/100 = 12%`, which **does not directly represent the population rate** because equal 50-row samples were drawn from differently sized sources. Weights are 0.8 and 0.2, so estimated error rate = `0.8×4% + 0.2×20% = 7.20%`.
2. Estimated accuracy of **`amount_vnd`** = `100% - 7.20% = 92.80%`. This is a sample-based estimate, not a known count of accurate records. Report sample size, stratification design, and sampling uncertainty.
3. **No.** The 20 extra rows were selected on suspicion of error, not under the original probability design; pooling them biases the reported rate. Use them to investigate, expand defect-detection rules, or report separately.
4. Rows lacking evidence may be hard to verify **for a reason correlated with bad data**. Dropping them changes the denominator and can introduce bias; report `UNVERIFIABLE` and its impact on conclusions, seek additional evidence, or publish lower/upper bounds with explicit assumptions.
5. File an incident, determine impact scope, block or quarantine per refund policy, fix at the authoritative source, inspect related orders, replay, and reconcile. Never wait for a high sample error rate before addressing critical errors.
6. Examples: `snapshot_id`, hash/manifest, `sample_id`, seed and sampling algorithm, list of selected keys, `source_system`, population `N_h` and sample `n_h`, `rule_id/version`, `evidence_ref/as_of`, `reviewer_id`, `adjudication_version`, final label, timestamps, metrics, and gate decision.

## 13. Key Takeaways

**Checking accuracy via manually verified samples** is a repeatable workflow: **define the truth to verify → freeze data and sampling frame → draw sample with known probabilities → verify against evidence → adjudicate and store labels → compute rates per sampling design → disclose uncertainty → remediate defects and monitor recurrence**. Distinguish **sample test results** from **population estimates**, **probability samples** from **risk-targeted investigative samples**, and **no errors found** from **no errors in reality**. High accuracy is meaningful only when you know what was verified, which evidence was used, and what limits remain.
