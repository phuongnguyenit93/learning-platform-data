# Measuring Absolute Error, Relative Error, and Tolerance

**Chapter:** Accuracy  
**Module:** `DATA_QUALITY`

An order is recorded as `1,001,200 VND` in the data warehouse, while the authoritative payment system confirms the amount is `1,000,000 VND`. Is a **1,200 VND** discrepancy large? Taken as a proportion of the true value, the error is only **0.12%**. Yet in a pipeline requiring exact unit-level payment reconciliation, that discrepancy may be unacceptable. In an aggregated sales forecast report, an equivalent deviation might fall within the approved tolerance threshold.

**Accuracy** does not merely ask whether data has a valid format, is non-null, or belongs to an allowed value domain; it asks **whether the recorded value reflects the real-world truth or a trustworthy reference source for its intended use**. Three concepts must be applied carefully:

- **Absolute error:** how large is the discrepancy in the **original unit of measurement**?
- **Relative error:** how large is the deviation **relative to the magnitude of the reference value**?
- **Tolerance:** the maximum discrepancy interval that the business **permits** in a specific process and context.

This lesson translates these three concepts into rules, metrics, and data control actions in **SQL/Java**, while handling zero reference values, negative numbers, unit mismatches, missing reconciliation sources, rounding defects, and late-arriving data.

## Learning Objectives

After this lesson, learners can:

1. Identify the **observed value**, **reference value**, grain, and reconciliation timestamp before measuring accuracy.
2. Compute **signed error, absolute error, relative error, and percentage error**, understanding denominators and units clearly.
3. Explain cases where the **reference is zero, very close to zero, or negative**, avoiding undefined or misleading percentage errors.
4. Design **fixed, relative, or combined tolerance** thresholds alongside explicit pass/block rules.
5. Use PostgreSQL and Java `BigDecimal` to evaluate discrepancies, handle non-comparable rows, compute grouped metrics, and analyze anomalies.
6. Distinguish **within-tolerance rate** from MAE, RMSE, and WAPE/MAPE, as well as actions when error exceeds thresholds.

## 1. How Does Accuracy Differ from Other Quality Dimensions?

Suppose the system records a transaction with:

~~~text
payment_id       = PAY-000172
currency         = VND
captured_amount   = 1001200
captured_at       = 2026-11-01T09:14:00+07:00
~~~

This value can be evaluated across dimensions:

| Quality Dimension | Typical Question | What Checking `captured_amount = 1001200` Can Tell Us |
| --- | --- | --- |
| **Completeness** | Does a mandatory field have a value? | A value is present, though we do not yet know if it is right. |
| **Validity** | Is it numeric and within the allowed domain? | It may be valid if it is a non-negative integer following transaction rules. |
| **Accuracy** | Does the amount match an authoritative document/system? | Must reconcile against the true amount for **that exact transaction**. |
| **Consistency** | Does it contradict other fields or systems beyond allowed sync latency? | Can spot disagreements; you still must identify which side is right to conclude accuracy. |
| **Uniqueness** | Was the same payment recorded multiple times? | Must check business keys and idempotency; one accurate row does not rule out duplicate rows. |
| **Timeliness** | Is the figure available when the business needs it? | Accurate data that arrives too late may still be unusable. |

A JOIN showing two tables hold different values only proves **there is a difference**, not which table is **wrong**. Calling it an **accuracy** defect requires an acknowledged **reference/golden source** or an independent verification process.

### 1.1. Accuracy Depends on Intended Use

For a **payment ledger**, policy may demand an exact match of currency-normalized amounts. For **inventory demand estimates**, forecast error may be measured using relative error over a time window. For **temperature sensors**, tolerance also depends on resolution, calibration, and device specifications.

Never apply a default deviation rate like **1%** across all datasets. Thresholds must be approved by data owners and consumers, accounting for the consequences when values fall inside or outside the threshold.

## 2. Establishing a Well-Founded Comparison

Before computing errors, answer: **what is compared against what, at what point in time, and by what key?**

### 2.1. Observed Value and Reference Value

Notation:

- \(o_i\): the **observed value** in the dataset under test for subject \(i\).
- \(r_i\): the **reference value** with sufficient trustworthiness and identical semantics for subject \(i\).
- \(i\): a defined business unit, such as **one logical payment transaction** rather than one API retry attempt.

Identify the **reference source**: authoritative ledger, finalized reconciliation table, calibrated measurement, confirmed document, or verified source data. Taking the **average of two disagreeing systems** as "truth" is not automatically valid.

### 2.2. Rules for Aligning Keys, Units, and Time

Example comparing `payment_amount`:

| Factor | Question to Lock Down | Possible Mistake |
| --- | --- | --- |
| **Grain** | One logical transaction, one refund, one line item, or one batch? | Comparing a batch total against one transaction. |
| **Reconciliation key** | Is `(tenant_id, payment_id)` unique on both sides? | Many-to-one or many-to-many JOIN multiplying rows. |
| **Unit** | VND, USD, cents, or base currency units? | Comparing 100,000 VND against 100,000 USD or 10,000 cents. |
| **Sign and transaction type** | Can refunds be negative? What does a minus sign mean? | Taking absolute values when signs should be reconciled. |
| **Data version** | Is the reference an end-of-day snapshot or current mutable state? | Comparing day-01 transactions against a record edited on day-03 without explanation. |
| **Timestamp** | What are event time, effective time, ingested time, and `as_of`? | False conclusions because the reference system has not synced yet. |
| **Reference quality** | Missing, duplicate, conflicting, or expired? | Treating every successful JOIN match as a unique ground truth. |

An accuracy measurement **without a trustworthy reference** should be marked **unable to reconcile**, rather than computing differences against 0 or an arbitrary value.

### 2.3. The Reference Source Also Needs Quality Control

A perfect reference is not always available. If a transaction matches **two reference records with different amounts**, do not arbitrarily pick `MAX(amount)` and declare the comparison valid. You must:

1. Check the number of matching rows per key and version.
2. Separate **missing reference**, **duplicate reference**, **missing reference amount**, and **currency mismatch**.
3. Use an `as_of` cutoff, version, or reference history so measurements are reproducible.
4. Flag **non-comparable** status while logging the corresponding reference defect.
5. Conclude numerical accuracy error only when both \(o_i\) and \(r_i\) **are present, share the same unit, and pair on the right key**.

## 3. Three Error Types: Signed, Absolute, and Relative

### 3.1. Signed Error

\[
e_i=o_i-r_i.
\]

- \(e_i>0\): observed value is **higher** than reference under the sign convention.
- \(e_i<0\): observed value is **lower** than reference.
- \(e_i=0\): exact numerical match after verifying unit and representation.

Signed error helps detect **systematic bias**. If amounts are consistently over-recorded by 500 VND, the mean signed error reveals this directional shift.

**Never rely solely on the mean signed error to judge quality**: errors of +1,000 and −1,000 average to 0, yet both transactions are wrong.

### 3.2. Absolute Error

\[
a_i=|o_i-r_i|=|e_i|.
\]

Absolute error is **non-negative** and shares the exact unit of the data (VND, °C, kg, count, etc.). Examples:

- \(o=1,001,200\), \(r=1,000,000\) VND: \(a=1,200\) VND.
- \(o=-500,600\), \(r=-500,000\) VND: \(a=600\) VND.

Absolute error states the **magnitude of discrepancy**, useful when units and business impact carry direct meaning. However, the same 1,000 VND error is tiny for a 10-million transaction yet huge for a 2,000 transaction.

### 3.3. Relative Error and Percentage Error

When **\(r_i\neq0\)**:

\[
\operatorname{RelativeError}_i
=\frac{|o_i-r_i|}{|r_i|},
\qquad
\operatorname{RelativeErrorPct}_i
=100\times\frac{|o_i-r_i|}{|r_i|}\%.
\]

Use **\(|r_i|\)** in the denominator so the ratio does not turn negative merely because the reference is negative (e.g., refunds). Relative error is **dimensionless**; percentage is simply a display format.

Example: \(o=1,001,200\), \(r=1,000,000\):

\[
a=1,200\text{ VND},
\quad \operatorname{RelativeError}=0.0012,
\quad \operatorname{RelativeErrorPct}=0.12\%.
\]

**Watch the phrasing:** "relative error of 0.0012" corresponds to "0.12%", not "0.0012%". The two expressions differ by a factor of 100.

### 3.4. When the Reference Equals Zero

For \(r=0\), division \(|o-r|/|r|\) is **undefined**. Never:

- Hardcode relative error to **0%** when \(o=r=0\).
- Hardcode relative error to **100%** when \(r=0\), \(o\neq0\).
- Plug in an arbitrary tiny denominator (*epsilon*) and call the result "standard relative error" without publishing the new definition.

In this case, report **absolute error** and apply an **absolute threshold or special policy for reference = 0**. For example, a cancelled-transaction reconciliation rule may require **exact 0**, rejecting a 50 VND discrepancy even if a general tolerance would allow it.

When \(r\) is **very close to 0**, relative error can blow up for tiny absolute deviations. For example, if \(r=0.01\) and \(o=0.02\), relative error is **100%**, yet the absolute difference is only **0.01** units. This is why both measures must be examined together.

### 3.5. When the Reference Is Negative or Signs Differ

With \(r=-500,000\) and \(o=-500,600\):

\[
e=-600,\quad a=600,\quad
\operatorname{RelativeErrorPct}=600/500,000\times100\%=0.12\%.
\]

If \(r=-500,000\) yet \(o=+500,000\), the absolute error is **1,000,000 VND** and relative error is **200%**. Taking `ABS` of both numbers **before subtracting** hides severe sign errors; the right calculation is \(|o-r|\), never \(||o|-|r||\).

## 4. Tolerance: Definition, Selection, and Boundary Control

**Tolerance** is the acceptable error margin under a data contract or business decision need. Tolerance differs from **representational precision** of a data type: a `NUMERIC(18,2)` column stores two decimal places, yet does not dictate whether data may deviate by 0.01 or 10,000 VND.

### 4.1. Absolute Tolerance

For threshold \(T_{\text{abs}}\ge0\):

\[
\operatorname{PassAbs}(i)\iff |o_i-r_i|\le T_{\text{abs}}.
\]

For instance, accepting deviations of **at most 200 VND** per order. Easy to understand, yet may be too strict for huge estimated figures or too loose for values that must equal 0.

### 4.2. Relative Tolerance

For decimal ratio \(t_{\text{rel}}\ge0\) (e.g., 0.1% = 0.001):

\[
\operatorname{PassRel}(i)
\iff |o_i-r_i|\le t_{\text{rel}}|r_i|.
\]

The corresponding absolute allowance **scales with reference magnitude**. If \(r=10,000,000\) VND and \(t_{\text{rel}}=0.001\), the allowed error is 10,000 VND under this rule.

When \(r=0\), pure relative tolerance evaluates to 0 if implemented via multiplication. Still, **relative error percentage remains undefined**; state clearly that this is a **tolerance rule**, not a valid relative error measurement at zero reference.

### 4.3. Combined Tolerance with a Floor

An **illustrative** policy often used in measurement data sets:

\[
\boxed{
T(r_i)=\max\left(T_{\text{abs}},
t_{\text{rel}}|r_i|\right)
}
\]

\[
\operatorname{WithinTolerance}(i)
\iff |o_i-r_i|\le T(r_i).
\]

In this lesson, take:

- \(T_{\text{abs}}=200\) VND.
- \(t_{\text{rel}}=0.001\), i.e., **0.1%**, not 0.1.

**Meaning:** accept if the discrepancy lies within the **larger threshold** between 200 VND and 0.1% of reference magnitude. This design establishes an **absolute floor** so errors on small transactions are not exaggerated. It is equivalent to **satisfying at least one of the two bounds** when using `≤`.

By contrast:

- `min(T_abs, t_rel*|r|)` requires satisfying **both bounds**, which is stricter and forces zero error at reference 0.
- `T_abs + t_rel*|r|` is an **additive threshold**, distinct from `max`.
- An absolute cap, e.g., `min(T_cap, max(...))`, is a **different policy** preventing tolerance from growing too large on huge reference values.

Never swap these formulas without approval. In real payment pipelines, the Data Owner may require an **exact match** after amount normalization; the 200 VND + 0.1% example serves only for learning measurement and threshold design, not as a default recommendation to accept monetary discrepancies.

### 4.4. Tolerance by Group and Unit

A policy can be defined per category:

| Scope | Example Threshold | Basis to Verify |
| --- | --- | --- |
| Official payment amount discrepancy | May require **0 minor units** after reconciliation and contract rounding. | Accounting/reconciliation rules; never use illustrative tolerances when cash must match exactly. |
| **Estimated** revenue figures | Fixed/relative tolerance by currency and stage. | Impact of report drift and intended use. |
| Sensor measurements | E.g., ±0.2 °C within calibrated range. | Device specs, ambient conditions, and calibration standards. |
| Expected inventory quantities | E.g., max discrepancy per SKU/unit/warehouse. | Stock scale, stockout risk, and shrinkage handling. |

If currencies differ, never compare raw numbers directly. Reconcile in the **same unit**, or apply a conversion policy with an approved **FX rate source, rate timestamp, and rounding rule**. Conversion discrepancies must also be explained separately.

## 5. End-to-End Calculation Example

Assume we are checking the amount of **one unique logical transaction per row**, all in VND. The numbers below are purely educational; references are assumed trustworthy, all transactions share the same scope, and the combined tolerance rule is `max(200 VND, 0.1% × |reference|)`.

| ID | Reference \(r\) (VND) | Observed \(o\) (VND) | Absolute Error (VND) | Relative Error | Tolerance \(T(r)\) (VND) | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| P1 | 1,000,000 | 1,001,200 | **1,200** | **0.12%** | 1,000 | **FAIL** |
| P2 | 100,000 | 100,150 | **150** | **0.15%** | 200 | **PASS** |
| P3 | 10,000,000 | 10,008,000 | **8,000** | **0.08%** | 10,000 | **PASS** |
| P4 | 0 | 50 | **50** | **Undefined** | 200 | **PASS** under illustrative policy |
| P5 | −500,000 | −500,600 | **600** | **0.12%** | 500 | **FAIL** |
| P6 | 200,000 | 200,200 | **200** | **0.10%** | 200 | **PASS** at boundary |
| P7 | Missing reference | 400,000 | **Not computed** | **Not computed** | Not computed | **NO_REFERENCE** |

### Analysis of Key Cases

- **P1:** 1,200 VND deviation exceeds 1,000 VND threshold ⇒ FAIL.
- **P2:** relative error 0.15% **exceeds 0.1%**, yet absolute error 150 VND **is within the 200 VND floor** ⇒ PASS strictly per `max`, not a formula bug.
- **P3:** absolute delta 8,000 VND exceeds 200 VND, yet is below the 10,000 VND relative threshold ⇒ PASS.
- **P4:** relative error percentage does not exist; PASS occurs solely due to the **200 VND absolute floor** of the general policy. If business rules require zero balance to match exactly, P4 must FAIL under a **specific rule**.
- **P5:** negative reference does not make relative error negative. Use \(600/500,000=0.12\%\); threshold 500 ⇒ FAIL.
- **P6:** deviation **equals** threshold; `≤` yields PASS. If the contract uses `<`, boundary outcomes differ; state it explicitly.
- **P7:** **missing reference** is neither 0 VND nor PASS. Requires source reconciliation investigation.

### Metrics on the Example Set

Out of **7** observed IDs, **6** IDs are comparable, comprising **4 PASS** and **2 FAIL**:

\[
\text{Within-tolerance rate on comparable set}
=\frac{4}{6}\times100\%\approx66.67\%.
\]

\[
\text{Comparison coverage}
=\frac{6}{7}\times100\%\approx85.71\%.
\]

Dropping P7 from all reports and publishing only 66.67% hides from consumers that **part of the data remains unverified**. Report both metrics alongside the missing-reference count.

Sum of absolute errors across the six comparable IDs:

\[
1,200+150+8,000+50+600+200=10,200\text{ VND}.
\]

MAE for this set equals \(10,200/6=1,700\) VND per transaction. **MAE is not a tolerance**: it only summarizes average error; P1 and P5 still FAIL even when overall MAE looks small.

## 6. From Record-Level Errors to Dataset-Level Metrics

A dashboard should separate **reconcilability** from **error outcomes among comparable records**.

Let \(C\) be the set of records matched **one-to-one** in the same unit, with \(N=|C|>0\):

| Metric | Formula | Meaning and Limitations |
| --- | --- | --- |
| **MAE** (*mean absolute error*) | \(\frac{1}{N}\sum_{i\in C}|o_i-r_i|\) | Average absolute error, same unit. |
| **ME / bias** (*mean signed error*) | \(\frac{1}{N}\sum_{i\in C}(o_i-r_i)\) | Directional shift; opposing errors can cancel out. |
| **RMSE** (*root mean square error*) | \(\sqrt{\frac{1}{N}\sum_{i\in C}(o_i-r_i)^2}\) | More sensitive to very large errors; same unit after square root. |
| **MAPE** (*mean absolute percentage error*) | \(\frac{100}{N_+}\sum_{i:r_i\neq0}|o_i-r_i|/|r_i|\) | Average % over **non-zero** references; can blow up when \(r_i\) nears 0. Report \(N_+\). |
| **WAPE** (*weighted absolute percentage error*) | \(100\frac{\sum_{i\in C}|o_i-r_i|}{\sum_{i\in C}|r_i|}\) | Compares total error to total reference scale; undefined if total denominator is 0. |
| **Within-tolerance rate** | Records with \(|o-r|\le T(r)\) / comparable records | Answers pass rate against approved rule; **never replace with MAE**. |
| **Comparison coverage** | Comparable records / records requiring reconciliation | Reveals missing, duplicate, or unit-mismatched references. |

**Note:** MAPE definitions vary across texts/libraries, especially regarding zero references. Explicitly document the eligible set and zero-value policy; never rely on an "automatic" MAPE without reading its definition.

In the P1–P6 example, total \(|r|\) is **11,800,000 VND**, so:

\[
\operatorname{WAPE}
=100\times\frac{10,200}{11,800,000}
\approx0.0864\%.
\]

Dataset WAPE looks tiny even though **2 out of 6 transactions exceeded tolerance**. This is not a contradiction: P3 has a huge reference value with low relative error, dominating the WAPE denominator. Thus **WAPE does not replace record-level checks**, especially for critical transactions or small segments with high error rates.

### 6.1. Metrics Can Look Artificially Good When Summing Wrong or Dropping Error Groups

- **Signed errors** can cancel in net discrepancy sums, whereas absolute errors do not.
- **Retried/replayed transactions** can inflate denominators and alter MAE if counted per physical ingestion rather than logical transaction.
- **Missing references** must never be treated as 0 error; still report `NO_REFERENCE`.
- **Wrong currency** must never be "compared numerically first and checked for currency later"; status must be `CURRENCY_MISMATCH`.
- **Duplicate references** must never be JOINed into multiple rows and used to compute rates on multiplied sets.
- **Mixing sources and units** can combine VND and USD MAEs into a meaningless number.
- **FX conversions or scale changes** must be versioned; never use one universal tolerance before aligning units between reference and observed values.

## 7. Illustrative SQL: Computing Errors and Thresholds

The following runs on PostgreSQL and uses **`NUMERIC`**, avoiding binary floating-point types for money. The 0.1% rate is written as `0.001::numeric`.

~~~sql
WITH samples(payment_id, reference_amount, observed_amount) AS (
    VALUES
        ('P1',  1000000::numeric,  1001200::numeric),
        ('P2',   100000::numeric,   100150::numeric),
        ('P3', 10000000::numeric, 10008000::numeric),
        ('P4',        0::numeric,       50::numeric),
        ('P5',  -500000::numeric,  -500600::numeric),
        ('P6',   200000::numeric,   200200::numeric),
        ('P7', NULL::numeric,       400000::numeric)
),
measured AS (
    SELECT
        payment_id,
        reference_amount,
        observed_amount,
        observed_amount - reference_amount AS signed_error,
        ABS(observed_amount - reference_amount) AS absolute_error,
        GREATEST(
            200::numeric,
            0.001::numeric * ABS(reference_amount)
        ) AS tolerance_amount
    FROM samples
)
SELECT
    payment_id,
    reference_amount,
    observed_amount,
    signed_error,
    absolute_error,
    CASE
        WHEN reference_amount IS NULL OR reference_amount = 0
            THEN NULL
        ELSE ROUND(
            100::numeric * absolute_error
            / NULLIF(ABS(reference_amount), 0), 4
        )
    END AS relative_error_pct,
    tolerance_amount,
    CASE
        WHEN reference_amount IS NULL THEN 'NO_REFERENCE'
        WHEN observed_amount IS NULL THEN 'MISSING_OBSERVED'
        WHEN absolute_error <= tolerance_amount
            THEN 'WITHIN_TOLERANCE'
        ELSE 'OUT_OF_TOLERANCE'
    END AS result
FROM measured
ORDER BY payment_id;
~~~

**Key points to read carefully:**

1. `ABS(observed_amount - reference_amount)` preserves sign errors; never subtract two separately `ABS`-ed values.
2. `NULLIF(ABS(reference_amount),0)` avoids division by zero; `relative_error_pct` is **NULL when undefined**, not 0%.
3. `GREATEST(200, 0.001*ABS(reference_amount))` is a **specific combined tolerance policy**; never swap it for another formula just because the SQL looks simpler.
4. `ROUND` is applied only to the **displayed percentage**. PASS/FAIL decisions compare the **unrounded `absolute_error`** against the unrounded threshold.
5. P7 is `NO_REFERENCE` and excluded from the **comparable denominator**, yet must remain in **comparison coverage** and investigation lists.
6. This query assumes identical currency, identical grain, and an authoritative reference. Real systems must verify those prerequisites **before computing**.

## 8. PostgreSQL: Reconciling Against Reference Data in a Pipeline

### 8.1. Illustrative Schema and Measurement Contract

Suppose the system has a normalized table `payment_observations`:

~~~text
payment_observations(
    tenant_id TEXT,
    source_system TEXT,
    payment_id TEXT,
    currency TEXT,
    observed_amount NUMERIC(18,2),
    ingested_at TIMESTAMPTZ
)

payment_truth_snapshot(
    snapshot_at TIMESTAMPTZ,
    tenant_id TEXT,
    payment_id TEXT,
    currency TEXT,
    reference_amount NUMERIC(18,2)
)
~~~

**Important assumptions:**

- `payment_observations` has **one row per logical transaction** within the verified window, with no duplicate replay rows. If unverified, detect duplicate events and payload conflicts before treating row count as transaction count.
- The reference key is `(tenant_id, payment_id)` within **one snapshot**. If payment IDs are unique only per source, include `source_system` in **both tables and the JOIN condition**.
- The reference snapshot at `2026-11-02 06:00:00+07` is treated as the finalized authoritative edition; snapshots must be **immutable** or retain history for reproducibility.
- The evaluation window covers records with `ingested_at` on **2026-11-01 in UTC+07**. This is an **ingestion period**, not business event time; adjust if reports require `event_at`.
- Compare only when currencies match; the **200 units + 0.1%** threshold in this query applies **exclusively to VND**. Evaluating USD requires its own unit-appropriate policy, never substituting 200 USD for 200 VND.
- Missing references, duplicate keys, missing amounts, or currency mismatches stay as **distinct states**, never converted into numeric accuracy PASS/FAIL.

### 8.2. Query Classifying Each Transaction with Safe Reference Lookup

~~~sql
WITH scoped AS (
    SELECT
        tenant_id, source_system, payment_id,
        currency, observed_amount, ingested_at
    FROM payment_observations
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
truth_rows AS (
    SELECT
        tenant_id, payment_id, currency, reference_amount
    FROM payment_truth_snapshot
    WHERE snapshot_at =
          TIMESTAMPTZ '2026-11-02 06:00:00+07'
),
truth_per_key AS (
    SELECT
        tenant_id, payment_id,
        COUNT(*) AS reference_matches,
        MAX(currency) AS reference_currency,
        MAX(reference_amount) AS reference_amount
    FROM truth_rows
    GROUP BY tenant_id, payment_id
),
joined AS (
    SELECT
        o.*,
        t.reference_matches,
        t.reference_currency,
        t.reference_amount,
        CASE
            WHEN o.tenant_id IS NULL OR BTRIM(o.tenant_id) = ''
              OR o.payment_id IS NULL OR BTRIM(o.payment_id) = ''
                THEN 'MISSING_KEY'
            WHEN o.observed_amount IS NULL
                THEN 'MISSING_OBSERVED'
            WHEN o.currency IS NULL OR BTRIM(o.currency) = ''
                THEN 'MISSING_CURRENCY'
            WHEN o.currency <> 'VND'
                THEN 'OUTSIDE_VND_POLICY'
            WHEN t.reference_matches IS NULL
                THEN 'NO_REFERENCE'
            WHEN t.reference_matches <> 1
                THEN 'MULTIPLE_REFERENCE'
            WHEN t.reference_amount IS NULL
                THEN 'MISSING_REFERENCE_AMOUNT'
            WHEN t.reference_currency IS NULL
              OR BTRIM(t.reference_currency) = ''
                THEN 'MISSING_REFERENCE_CURRENCY'
            WHEN o.currency <> t.reference_currency
                THEN 'CURRENCY_MISMATCH'
            ELSE 'COMPARABLE'
        END AS comparison_state
    FROM scoped AS o
    LEFT JOIN truth_per_key AS t
      ON t.tenant_id = o.tenant_id
     AND t.payment_id = o.payment_id
),
measured AS (
    SELECT
        j.*,
        CASE WHEN comparison_state = 'COMPARABLE'
             THEN observed_amount - reference_amount
             ELSE NULL
        END AS signed_error,
        CASE WHEN comparison_state = 'COMPARABLE'
             THEN GREATEST(
                200::numeric,
                0.001::numeric * ABS(reference_amount)
             )
             ELSE NULL
        END AS tolerance_amount
    FROM joined AS j
),
results AS (
    SELECT
        m.*,
        CASE
            WHEN comparison_state <> 'COMPARABLE'
                THEN comparison_state
            WHEN ABS(signed_error) <= tolerance_amount
                THEN 'WITHIN_TOLERANCE'
            ELSE 'OUT_OF_TOLERANCE'
        END AS result
    FROM measured AS m
)
SELECT
    tenant_id,
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    payment_id, currency,
    observed_amount, reference_amount,
    result,
    signed_error,
    ABS(signed_error) AS absolute_error,
    CASE
        WHEN result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
         AND reference_amount <> 0
        THEN ROUND(
            100::numeric * ABS(signed_error)
            / NULLIF(ABS(reference_amount), 0), 4
        )
        ELSE NULL
    END AS relative_error_pct,
    tolerance_amount
FROM results
ORDER BY source_group, payment_id;
~~~

**Why is CTE `truth_per_key` needed?** It detects duplicate references per key, preventing the JOIN from multiplying transactions before computing rates. `MAX(reference_amount)` here is **not a method for picking truth** when duplicates occur: values are used only in the `COMPARABLE` state where **exactly one** reference row exists. When multiple rows exist, the state is `MULTIPLE_REFERENCE` and no error is computed.

**Example limitations:**

- The query enforces one policy for **VND**. Non-VND currencies become `OUTSIDE_VND_POLICY`, not errors. Per-currency policies can be driven by an approved rule registry table.
- Events **that never reached the target** are absent from `scoped`; measuring record completeness requires reconciling against a source manifest. Records missing `ingested_at` are also omitted by the filter; check them at ingestion.
- If a transaction has multiple versions over time, align the observed version as of `as_of` with the corresponding reference version; the sample uses only a **finalized snapshot**.
- When evaluating payment sources/documents, verify business status: a **refunded** payment should not naively be compared against pre-refund captured amount. Lock down exact subject and amount semantics before calling two differing values an accuracy defect.
- Differences affected by **FX rates, taxes, fees, rounding, or minor units** must be standardized per contract rather than letting wide tolerances mask a faulty transformation.

### 8.3. Aggregating Rates by Source and Preserving Non-Comparable States

Keep CTEs `scoped`, `truth_rows`, `truth_per_key`, `joined`, `measured`, and `results` from the previous query. **Replace the final `SELECT`** with:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS input_payments,
    COUNT(*) FILTER (
        WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
    ) AS comparable_payments,
    COUNT(*) FILTER (
        WHERE result = 'WITHIN_TOLERANCE'
    ) AS passed_payments,
    COUNT(*) FILTER (
        WHERE result = 'OUT_OF_TOLERANCE'
    ) AS failed_payments,
    COUNT(*) FILTER (WHERE result = 'NO_REFERENCE')
        AS missing_reference_count,
    COUNT(*) FILTER (WHERE result = 'MULTIPLE_REFERENCE')
        AS duplicate_reference_count,
    COUNT(*) FILTER (
        WHERE result NOT IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
    ) AS non_comparable_payments,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS comparison_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result = 'WITHIN_TOLERANCE'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
            ), 0
        ), 2
    ) AS within_tolerance_pct,
    ROUND(
        AVG(ABS(signed_error)) FILTER (
            WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
        ), 2
    ) AS mae_vnd,
    ROUND(
        100.0 * SUM(ABS(signed_error)) FILTER (
            WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
        ) / NULLIF(
            SUM(ABS(reference_amount)) FILTER (
                WHERE result IN ('WITHIN_TOLERANCE', 'OUT_OF_TOLERANCE')
            ), 0
        ), 4
    ) AS wape_pct
FROM results
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY input_payments DESC;
~~~

When `comparable_payments = 0`, `within_tolerance_pct` is **NULL**, not 100%. When `SUM(ABS(reference_amount)) = 0`, `wape_pct` is also **NULL**. To slice errors by tenant, source, transaction type, amount tier, or hour, group by **business-meaningful dimensions** alongside numerators, denominators, and non-comparable counts.

**Watch WAPE across sources:** reports may sum monetary amounts only for the **same currency and same unit**. Multi-currency systems must group by currency or apply justified conversions before summing amounts.

## 9. Java 17+: Exact Arithmetic with BigDecimal, Never double for Money

In Java, `BigDecimal` represents decimal values exactly as supplied. When comparing money:

- Use `new BigDecimal("0.001")` or `BigDecimal.valueOf(...)` with well-understood inputs; **never use `new BigDecimal(0.1)`** to avoid pulling in binary floating-point representation artifacts.
- Use `subtract`, `abs`, and `compareTo`; never compare `BigDecimal` using `==`.
- **Never round errors or thresholds before deciding PASS/FAIL.** Round percentages only when formatting reports.
- Identical currency, identical unit, and a unique reference are mandatory prerequisites.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

enum AccuracyState {
    WITHIN_TOLERANCE,
    OUT_OF_TOLERANCE,
    MISSING_KEY,
    MISSING_OBSERVED,
    MISSING_CURRENCY,
    NO_REFERENCE,
    MULTIPLE_REFERENCE,
    MISSING_REFERENCE_AMOUNT,
    MISSING_REFERENCE_CURRENCY,
    CURRENCY_MISMATCH
}

record PaymentInput(
        String tenantId,
        String paymentId,
        String currency,
        BigDecimal observed,
        boolean referenceFound,
        boolean referenceUnique,
        String referenceCurrency,
        BigDecimal reference) {}

record AccuracyAssessment(
        AccuracyState state,
        BigDecimal signedError,
        BigDecimal absoluteError,
        BigDecimal relativeErrorPct,
        BigDecimal allowedError) {}

final class AccuracyRule {
    private static final BigDecimal HUNDRED =
            new BigDecimal("100");

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static AccuracyAssessment evaluate(
            PaymentInput p,
            BigDecimal absoluteTolerance,
            BigDecimal relativeToleranceRate) {

        if (absoluteTolerance == null || relativeToleranceRate == null
                || absoluteTolerance.signum() < 0
                || relativeToleranceRate.signum() < 0) {
            throw new IllegalArgumentException(
                    "Tolerance configuration must be nonnegative");
        }
        if (p == null || blank(p.tenantId()) || blank(p.paymentId())) {
            return empty(AccuracyState.MISSING_KEY);
        }
        if (p.observed() == null) {
            return empty(AccuracyState.MISSING_OBSERVED);
        }
        if (blank(p.currency())) {
            return empty(AccuracyState.MISSING_CURRENCY);
        }
        if (!p.referenceFound()) {
            return empty(AccuracyState.NO_REFERENCE);
        }
        if (!p.referenceUnique()) {
            return empty(AccuracyState.MULTIPLE_REFERENCE);
        }
        if (p.reference() == null) {
            return empty(AccuracyState.MISSING_REFERENCE_AMOUNT);
        }
        if (blank(p.referenceCurrency())) {
            return empty(AccuracyState.MISSING_REFERENCE_CURRENCY);
        }
        if (!p.currency().equals(p.referenceCurrency())) {
            return empty(AccuracyState.CURRENCY_MISMATCH);
        }

        BigDecimal signed = p.observed().subtract(p.reference());
        BigDecimal absolute = signed.abs();
        BigDecimal allowed = absoluteTolerance.max(
                p.reference().abs().multiply(relativeToleranceRate));

        // Compute % only for non-zero reference; threshold comparison
        // does not use this rounded display value.
        BigDecimal relativePct = p.reference().signum() == 0
                ? null
                : absolute.multiply(HUNDRED).divide(
                        p.reference().abs(),
                        4,
                        RoundingMode.HALF_UP);

        AccuracyState state = absolute.compareTo(allowed) <= 0
                ? AccuracyState.WITHIN_TOLERANCE
                : AccuracyState.OUT_OF_TOLERANCE;

        return new AccuracyAssessment(
                state, signed, absolute, relativePct, allowed);
    }

    private static AccuracyAssessment empty(AccuracyState state) {
        return new AccuracyAssessment(state, null, null, null, null);
    }
}
~~~

**Illustrative call:**

~~~java
BigDecimal absTol = new BigDecimal("200");
BigDecimal relTol = new BigDecimal("0.001"); // 0.1%

PaymentInput p2 = new PaymentInput(
        "A", "P2", "VND",
        new BigDecimal("100150"),
        true, true, "VND", new BigDecimal("100000"));

AccuracyAssessment result =
        AccuracyRule.evaluate(p2, absTol, relTol);

// state = WITHIN_TOLERANCE
// absoluteError = 150; relativeErrorPct = 0.1500
// allowedError = 200
~~~

**Intentional code boundaries:** records are assumed to reach `evaluate` only after checks for **VND policy eligibility**, **one observed record per `payment_id`**, and **reference fetched from the exact snapshot**. The code checks only that **both sides share the same currency**, without verifying on its own whether VND/USD may share a 200 threshold. In real applications, look up **approved tolerance configuration per currency/source/transaction type**, returning an appropriate control status if none exists rather than applying an invalid unit threshold.

### 9.1. Minimum Java/SQL Test Suite

| Case | Reference | Observed | Illustrative Threshold | Expected Outcome |
| --- | ---: | ---: | ---: | --- |
| T1 | 1,000,000 | 1,001,200 | 1,000 | `OUT_OF_TOLERANCE` |
| T2 | 100,000 | 100,150 | 200 | `WITHIN_TOLERANCE` |
| T3 | 10,000,000 | 10,008,000 | 10,000 | `WITHIN_TOLERANCE` |
| T4 | 0 | 50 | 200 | `WITHIN_TOLERANCE`; `relativePct = null` |
| T5 | −500,000 | −500,600 | 500 | `OUT_OF_TOLERANCE` |
| T6 | 200,000 | 200,200 | 200 | `WITHIN_TOLERANCE` at `≤` |
| T7 | Missing reference | 400,000 | Not computed | `NO_REFERENCE` |
| T8 | Two references for same key | 400,000 | Not computed | `MULTIPLE_REFERENCE` |
| T9 | 1,000 VND | 1,000 USD | Not computed | `CURRENCY_MISMATCH` |
| T10 | 0 | 0 | 200 | PASS per illustrative rule; relative % **undefined** |
| T11 | Value near 0 | Tiny deviation | Per policy | Very high relative ratio; compare against **unrounded absolute value** |
| T12 | Negative reference, positive observed | Sign flip | Per policy | Error must be \(|o-r|\), not \(||o|-|r||\) |

When converting from `DECIMAL` to minor integer units or passing through JSON APIs, also test **rounding boundary values**, unusual fractional parts, and very large numbers; integer overflow or wrong unit normalization are also data/implementation defects to catch.

## 10. Integrating Tolerance into Pipeline Monitoring and Remediation

### 10.1. A Record Can Yield Multiple Control Outcomes

Avoid forcing every situation into `PASS`/`FAIL`:

| Status | Interpretation | Recommended Action |
| --- | --- | --- |
| `WITHIN_TOLERANCE` | Unique reference, matching unit; deviation does not exceed threshold. | Log pass and continue other rules. |
| `OUT_OF_TOLERANCE` | Comparable and deviation exceeds threshold. | Quarantine or block high-risk consumption, save evidence, and open investigation. |
| `NO_REFERENCE` | No authoritative value found. | Check reference completeness/timeliness and missing ID list. |
| `MULTIPLE_REFERENCE` | One key matches multiple reference rows. | Investigate uniqueness/versioning; never pick one row arbitrarily. |
| `CURRENCY_MISMATCH` | Units differ. | Check mapping, source contract, or approved FX conversion; never compare raw numbers. |
| `MISSING_OBSERVED` | Observed value absent. | Completeness rule on amount; cannot conclude error magnitude yet. |
| `UNKNOWN_CONTEXT` or `CHECK_ERROR` | Policy unresolvable or comparison engine failed. | Keep unverified status, bounded retry, or halt publication per risk level. |

Never use `COALESCE(observed_amount,0)` or `COALESCE(reference_amount,0)` to compute errors unless **the business contract explicitly specifies** 0 as a substitute. Doing so turns records lacking a reference into huge errors or makes wrong values appear valid.

### 10.2. Control Workflow

~~~mermaid
flowchart TD
    A[Ingest data and preserve raw record] --> B[Check keys, units, context]
    B --> C[Reconcile with authoritative source as-of]
    C --> D{Exactly one valid reference?}
    D -->|No| E[NO_REFERENCE / MULTIPLE_REFERENCE / CHECK_ERROR]
    D -->|Yes| F[Compute signed and absolute error]
    F --> G[Select tolerance per rule, currency, subject]
    G --> H{Error <= tolerance?}
    H -->|Yes| I[WITHIN_TOLERANCE]
    H -->|No| J[OUT_OF_TOLERANCE: alert/quarantine]
    E --> K[Investigate source and metadata]
    J --> K
    K --> L[Fix root cause, idempotent backfill, re-reconcile]
    L --> M[Re-measure by group and at new as-of]
    I --> N[Monitor pass rate, MAE, WAPE, and coverage]
    M --> N
~~~

A comparable event that **arrives past decision time** may pass accuracy yet fail **timeliness**. After backfill, keep the **historical as-of outcome** and track recovery state separately; never overwrite and erase original defect evidence.

### 10.3. Group-Level and Magnitude-Aware Alerting

To prevent local bugs from being masked, dashboards should include:

| Metric Group | Contents | Why Needed |
| --- | --- | --- |
| **Comparison coverage** | Input, comparable, missing reference, duplicate reference, unit mismatch, check errors. | PASS rate does not reflect unverified records. |
| **Tolerance outcomes** | PASS/FAIL counts and rates by source, tenant, transaction type, currency, hour. | A small source can fail badly even when overall rates look high. |
| **Error magnitude & direction** | MAE, p95 absolute error, RMSE, signed bias, max error. | Spots large anomalies and systematic shifts. |
| **Scale-normalized metrics** | WAPE or suitable relative metric, alongside reference scale. | Distinguishes small vs. large deviations relative to reference value. |
| **Policy exceptions** | Records using custom tolerances, zero-reference transactions, quarantined/exempted rows. | Detects threshold abuse and masked defects. |
| **Recovery status** | Backfills, retries, idempotency keys, post-fix reconciliation, backlog. | Ensures defects are resolved rather than hidden downstream. |

Illustrative alert thresholds:

- Alert immediately on any **critical** breach in a vital payment stream.
- Alert when **out-of-tolerance rate** spikes in a source or high-value tier.
- Alert when **comparison coverage** drops due to missing or duplicate references.
- Alert when **signed bias** persists in one direction after an ETL upgrade or unit-conversion change.
- Monitor **max absolute error** simultaneously so aggregate WAPE/MAE never hides a severely wrong transaction.

Exact alert thresholds and deadlines must be **approved by data owners and data consumers**, rather than derived from a single day's numbers.

### 10.4. Handling Out-of-Tolerance Records

1. **Preserve original evidence:** keys, source, observed value, reference value, currency, snapshot, rule version, cutoff time, signed error, and absolute error.
2. **Verify the exact comparison pair:** confirm unique keys, matching transaction, identical business status, and no omitted refunds/cancellations/taxes/fees.
3. **Inspect transformations:** mapping, rounding, scaling, FX rates, minor units, and retry events can introduce discrepancies.
4. **Assess severity:** a tiny percentage difference is not necessarily low risk in payments; conversely, do not halt the entire system over a non-critical error if quarantine is possible.
5. **Fix at the faulty source or transformation step**, never arbitrarily raising tolerance so every record passes.
6. **Idempotent reload**, measuring before/after with identical rules and reconciling remaining counts/discrepancies.
7. **Close incident with evidence:** source confirmation, owner sign-off, reproducible SQL/Java results, and ongoing tracking of affected groups.

## 11. Common Design Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using mean signed error as the sole accuracy metric. | Positive/negative errors cancel out. | Track MAE, RMSE, out-of-tolerance rate, and signed bias separately. |
| Dividing error by observed instead of reference without disclosure. | Percentage changes depending on denominator choice. | Document exact formula and authoritative reference source. |
| Dividing by zero reference, or hardcoding 0%. | Meaningless numbers or runtime failures. | Mark relative error undefined; use dedicated absolute rule. |
| Using \((|o|-|r|)\) instead of \(|o-r|\). | Hides sign-flip errors. | Subtract **signed** values first, then take absolute value. |
| Writing 0.1 instead of 0.001 for 0.1%. | Tolerance becomes **100×** wider. | Store decimal rates as `0.001` = 0.1%. |
| Mixing VND with USD or dong with cents. | Unit error; meaningless arithmetic error. | Standardize/reconcile units per contract before measuring. |
| Using current reference values for historical transactions. | False mismatches due to later source adjustments. | Use snapshots, valid-time/as-of, and reference history. |
| JOINing multiple references per ID and counting joined rows. | Multiplies transactions, corrupting denominators and metrics. | Count matching rows; keep `MULTIPLE_REFERENCE` separate. |
| Treating missing reference as 0. | Fabricated errors or false PASSes. | Use `NO_REFERENCE` state and reconcile sources. |
| Comparing money with `double` and rounding before comparing. | Representation drift and wrong boundary verdicts. | Use `NUMERIC`/`BigDecimal`; round only after verdict. |
| Widening tolerance when errors rise without approval. | Masks systemic bugs, faking quality gains. | Investigate root cause, version rules, and run regression tests. |
| Reporting low MAE/WAPE and concluding all transactions pass. | Large or high-risk transactions can still FAIL. | Keep transaction-level exception tables, materiality thresholds, and absolute errors. |
| Measuring only arrived data that has references. | Misses completeness issues, silent sources, and unreconciled gaps. | Report comparison coverage, expected counts, and quarantine metrics. |

## 12. Practice Exercise

A system tracks VND amounts of normalized transactions. An illustrative contract allows deviations up to:

\[
T(r)=\max(200\text{ VND},\ 0.001|r|).
\]

The dataset has **7** transactions:

| ID | Reference (VND) | Observed (VND) |
| --- | ---: | ---: |
| A | 2,000,000 | 2,001,500 |
| B | 80,000 | 80,190 |
| C | 4,000,000 | 3,997,000 |
| D | 0 | 120 |
| E | −300,000 | −299,500 |
| F | 200,000 | 200,200 |
| G | Missing | 450,000 |

**Questions**

1. Compute **signed error**, **absolute error**, **relative error** (when defined), tolerance, and verdict for A–F.
2. Compute **within-tolerance rate** over comparable transactions and **comparison coverage** across all 7 transactions.
3. Compute **MAE** across A–F; explain why MAE cannot answer whether any transaction exceeded the threshold.
4. Should G be flagged with a 450,000 VND error by replacing the missing reference with 0? Why?
5. If business policy requires "zero balances must match exactly 0", how must D's verdict change?
6. If E's reference is negative yet E's observed is positive 299,500, how must absolute error be computed?
7. Name three extra test cases for SQL/Java and two dashboard signals to separate **data defects** from **reconciliation source defects**.

### Suggested Answers

| ID | Signed Error | Absolute Error | Relative Error | \(T(r)\) | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| A | +1,500 | 1,500 | 0.075% | 2,000 | **PASS** |
| B | +190 | 190 | 0.2375% | 200 | **PASS** by floor |
| C | −3,000 | 3,000 | 0.075% | 4,000 | **PASS** |
| D | +120 | 120 | Undefined | 200 | **PASS** per example, unless exact-zero rule applies |
| E | +500 | 500 | ≈0.1667% | 300 | **FAIL** |
| F | +200 | 200 | 0.1% | 200 | **PASS** at boundary |
| G | Not computed | Not computed | Not computed | Not computed | **NO_REFERENCE** |

1. The table shows **5/6** comparable transactions fall within tolerance; only E deviates by 500 VND against a 300 VND threshold and FAILs. B's relative error exceeds 0.1%, yet it PASSes because 190 VND lies within the 200 VND floor.
2. **Within-tolerance rate** = \(5/6\approx83.33\%\); **comparison coverage** = \(6/7\approx85.71\%\). Two different denominators answer two different questions.
3. Sum of absolute errors A–F = \(1,500+190+3,000+120+500+200=5,510\) VND; **MAE** = \(5,510/6\approx918.33\) VND/transaction. MAE is an average and does not enforce row-level rules; E still FAILs.
4. **No.** Missing reference means **not yet reconciled**. Substituting 0 for NULL fabricates a "ground truth" and corrupts both accuracy and comparison coverage.
5. D must **FAIL** under the specific rule `r=0 → o must equal 0`, even though the general tolerance rule allows PASS. Policy precedence must be versioned and approved.
6. The absolute error when reference is −300,000 and observed is +299,500 is \(|299,500-(-300,000)|=599,500\) VND, **not 500 VND**.
7. Test cases: zero reference; opposite signs; deviation exactly equal to threshold; currency mismatch; duplicate reference keys; `NUMERIC` values with decimals. Dashboards should include **out-of-tolerance rate by source** and **comparison coverage / `NO_REFERENCE` / `MULTIPLE_REFERENCE` counts by source**, alongside signed bias and MAE.

## Key Takeaways

- **Signed error** \(o-r\) shows direction; **absolute error** \(|o-r|\) shows magnitude; **relative error** \(|o-r|/|r|\) is defined only when reference is non-zero.
- **Tolerance** is an **approved business rule**, not an inherent data property or numeric column width. Absolute, relative, `max`, `min`, and additive thresholds yield **different verdicts**.
- Well-founded accuracy measurement is impossible without a **trustworthy reference source, matching unit, matching grain, right key, and aligned temporal snapshot**.
- Always report **within-tolerance rate**, **comparison coverage**, **`NO_REFERENCE`/`MULTIPLE_REFERENCE` counts**, absolute errors, and aggregate metrics together; never let WAPE/MAE hide local failures.
- For money, prefer **`NUMERIC` in SQL** and **`BigDecimal` in Java**; never round before threshold comparison and never turn `NULL` into 0.
- In `DATA_QUALITY`, measuring error is part of managing all six quality dimensions: combining data profiling, rules and metrics, anomaly detection, error-record quarantine/backfill, per-source monitoring, and protecting intended data use.
