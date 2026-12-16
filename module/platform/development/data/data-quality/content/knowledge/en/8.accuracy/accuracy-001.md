# Defining Reference Truth and the Limits of Verification

In **DATA_QUALITY**, a value that has the right type, the right format, and falls within the allowed domain can still be **wrong compared to what actually happened**. An amount of `200000` is a valid non-negative integer, yet if an independent transaction document confirms that the customer actually paid `180000` VND, storing `200000` is an **accuracy** discrepancy. Conversely, without a trustworthy supporting document, you cannot conclude that the amount is accurate merely because it passed regex, schema, or non-negativity rules.

This lesson in the **Accuracy** chapter guides you through defining an appropriate **reference truth / ground truth** for the intended purpose, evaluating evidence trustworthiness, setting verification bounds, and scoring **PASS / FAIL / UNKNOWN**. Learners practice controls with **SQL/Java**, measure both match rate and verification coverage, manage reference data over time, and handle cases where evidence sources are missing, conflicting, or not independent.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **accuracy**, **validity**, **completeness**, and **consistency** through examples with reference sources.
2. Select reference sources based on **authority, independence, coverage, effective time, revision history, and traceability**.
3. Write a **verification contract** specifying the subject, value to compare, join keys, evidence source, comparison method, and uncertainty handling.
4. Classify outcomes as **PASS / FAIL / UNKNOWN / NOT_APPLICABLE**; never conflate missing evidence with bad data.
5. Compute **accuracy on the verifiable group** and **verification coverage**, and explain the inference limits of both metrics.
6. Implement PostgreSQL queries and a Java 17 program that can reproducibly perform reconciliation by snapshot and rule version.
7. Identify discrepancies caused by **timestamp mismatches, entity mismatches, unit errors, circular sources, or biased verification samples**.

## 2. What Does Accuracy Actually Measure?

**Data accuracy** is the degree to which data reflects **the true entity, state, event, or quantity in the described world**, given the business context and defined measurement method. However, measurement systems typically **do not observe the full truth directly**: they only have documents, measuring devices, confirmations from authorized personnel, or another data source as evidence.

| DATA_QUALITY Dimension | Question | Example with Amount 200,000 VND |
|---|---|---|
| **Completeness** | Is there an amount value? | `amount_vnd` is present, not NULL |
| **Validity** | Does it conform to the domain/format? | Non-negative integer, correct VND unit |
| **Accuracy** | Does it reflect the actual amount that should be recorded? | Verified independent document shows 180,000 → mismatch |
| **Consistency** | Do two representations/systems agree according to a rule? | Both the report and the orders table record 200,000; they are consistent, yet both could be wrong |
| **Uniqueness** | Is a single transaction represented multiple times? | Two records sharing the same transaction key |
| **Timeliness** | Does data arrive on time and remain suitable for the time of use? | Evidence arrives after the reconciliation cutoff |

**Two systems recording the same value does not prove that the value is accurate.** Both may have copied it from the same faulty source. Therefore, cross-system consistency checks do not automatically replace accuracy checks.

An accuracy check must answer at a minimum:

- **What** is the real-world object to be reflected?
- **What evidence** confirms the true value, within what scope, and at what trust level?
- **When** is that value true?
- **By what unit, tolerance, and rule** is it measured and compared?
- **If no evidence exists**, what outcome does the system return?

## 3. "Reference Truth" Is Not an Absolute Label

In practice, *ground truth* is usually **the best available source of evidence under a specific verification contract**, not necessarily an infallible absolute truth. Evidence can be misrecorded, updated late, unsigned, expired, or cover only a subset of transactions.

For example, to check the **settled** amount of a transaction, you can use an independent settlement record reconciled with the payment provider. However, an **expected shopping cart** record is not substitute evidence for the actual collected amount: the two quantities differ due to discounts, fees, refunds, and processing timing.

### 3.1. Types of Reference Sources

| Evidence Source | Can Be Used For | What Must Be Verified |
|---|---|---|
| **Confirmed documents or transactions** | Settled amount, delivery date, transaction code | Authenticity, approval status, effective timestamp, and key matchability |
| **Authoritative source system** (*system of record*) | Current state or attributes managed by that domain | Ownership, sync latency, edit history, and difference between current vs. historical state |
| **Calibrated measuring devices** | Weight, temperature, distance, measurement duration | Device accuracy, measurement conditions, calibration, error margin, and units |
| **Procedural manual verification** | Information on paper documents, images, or exception cases | Reviewer, original evidence, approval, label quality, and cross-checking |
| **Cross-checking multiple independent sources** | Situations without a single authoritative system | Are the sources truly independent, at the same point in time, and using the same entity definition? |
| **Synthetic or simulated data** | Testing parsers/rules and detecting intentional faults | Does not represent production ground truth without validation design |

**Trustworthiness does not depend solely on "which system is bigger."** A system considered authoritative for a **shipping address** is not necessarily authoritative for a **bank-settled amount**. Each attribute and point in time may have a different reference source.

### 3.2. Independence Is a Crucial Condition

Suppose table `order_report` is copied from `orders`. Comparing `orders.amount_vnd` with `order_report.amount_vnd` and getting a 100% match only shows that **the copy step is consistent**, not that the amount is actually true.

A good reference source must have a recorded **provenance chain**. "Independent" here means that the evidence **is not merely derived from the exact value being tested**. Another source can still share the same upstream defect; therefore, data dependency relationships must also be examined.

## 4. Structure of Verifiable Evidence

A reference record should contain more than just a single value:

| Attribute | Meaning | Example |
|---|---|---|
| `reference_id` | Evidence identifier | SETTLEMENT-20261209-101 |
| `subject_key` | Key of the entity/transaction being verified | order_id O101 |
| `attribute_name` | Attribute described by the evidence | settled_amount_vnd |
| `reference_value` | Reference value | 100000 |
| `unit` | Unit or currency | VND |
| `evidence_status` | DRAFT/PENDING/APPROVED/REVOKED | APPROVED |
| `source_system / issuer` | Source and issuing party | Payment settlement |
| `provenance / independent` | Lineage and independence from the tested data | Independent authoritative source |
| `valid_from / valid_to` | Business validity interval of the value | Effective at transaction time |
| `recorded_at / available_at` | Time when evidence was recorded/visible in the system | 2026-12-10 01:00 +07 |
| `reference_version` | Reference version | v2 |
| `verification_method / approver` | Process or confirming party | Settlement reconciliation |
| `trust_assessment` | Conclusion on whether it is trustworthy enough for measurement | Accepted under policy |

For sensitive documents, you can store **controlled references, hashes, and metadata** without writing full documents or customer information into quality-check logs.

**An unapproved or untraceable source is not solid evidence for concluding FAIL.** If it conflicts with target data, report **UNKNOWN/NEEDS_REVIEW** or a separate consistency check result, depending on policy.

## 5. Must Match the Right Point in Time and the Right Entity

### 5.1. Valid Time Differs from When Data Appears

A system may store:

- `event_at`: when the business event occurred.
- `reference_valid_from/to`: when the reference value was valid.
- `reference_available_at`: when the evidence became visible to the checking system.
- `evaluated_at`: when the accuracy result was finalized against a data snapshot.
- `corrected_at`: when the evidence or record was corrected later.

**Example:** a product price is 100,000 VND at 23:30 on Dec 9 and changes to 120,000 VND starting at 00:00 on Dec 10. An order placed at 23:30 must be checked against **the price table valid at 23:30**, rather than naively taking the latest price when running the check on Dec 10.

This is a **bitemporal** problem: *when a value was true in the business* (**valid time**) and *when the system knew about that value* (**record/transaction time**). To reproduce historical results, reference data must retain appropriate history or snapshots, not just a current-value column.

### 5.2. Matching the Right Person, Order, or Transaction

Comparing against the wrong entity can cause false FAILs or false PASSes. One customer has multiple orders; one order has multiple payments; a refund may reference the original transaction.

You should use **validated business keys**, such as `transaction_id` paired with `source_system`, and verify one-to-one or one-to-many cardinality per the contract. If there are **two approved but conflicting documents** for the same key and same timestamp, **do not pick one row arbitrarily during a JOIN**. Record `REFERENCE_CONFLICT` to investigate the source and versioning process.

For *fuzzy matching* on name/address, there must be a **match confidence level and manual review or corroborating evidence** before using it to conclude accuracy.

## 6. Verification Contract Before Computing Metrics

Suppose the goal is to evaluate the **settled amount of PAID orders on business date Dec 9, 2026**. A sample contract:

| Component | Illustrative Specification |
|---|---|
| **Metric ID** | `dq.paid_order.settled_amount_accuracy.v1` |
| **Observation unit** | One normalized PAID order row with a reliable `order_id` key |
| **Applicable population** | PAID orders, `event_at` in `[2026-12-09 00:00, 2026-12-10 00:00)` in `Asia/Ho_Chi_Minh` |
| **Snapshot** | Observe data/evidence up to `2026-12-10 02:00+07` |
| **Checked value** | `amount_vnd` declared as the **settled amount**, not the expected price |
| **Reference source** | Settlement reconciliation record that is **approved, independent, matching the transaction and business date** |
| **Comparison** | Compare exact integer **VND** values: `amount_vnd = verified_amount_vnd` |
| **PASS** | Sufficient evidence and both amounts are equal |
| **FAIL** | Sufficient evidence and the two amounts are not equal |
| **UNKNOWN** | Missing evidence, unapproved, copied source, time mismatch, or missing value |
| **NOT_APPLICABLE** | Order is not in the PAID set or lies outside the window |
| **Output** | PASS/FAIL/UNKNOWN counts, verified accuracy, coverage, reason codes, and versions |
| **Owner** | Finance/reconciliation team approving evidence semantics and rules |

For measuring weight, temperature, or GPS position, **exact equality may be inappropriate** because measuring devices have inherent error. In those cases, agree on **tolerance, unit, resolution, and measurement method**. Never add tolerance to financial data merely to inflate match rates.

## 7. Four Outcome States and Handling Uncertainty

| Outcome | Condition | Example |
|---|---|---|
| **PASS** | Acceptable evidence exists and the value satisfies the comparison | 100,000 VND recorded matches 100,000 settled |
| **FAIL** | Acceptable evidence exists and the value fails the comparison | 200,000 VND recorded differs from 180,000 settled |
| **UNKNOWN** | Missing/untrustworthy/conflicting evidence or insufficient conditions to score | No document, PENDING document, or copied source |
| **NOT_APPLICABLE** | Rule does not apply to the subject | CANCELLED order outside the PAID order metric |

**UNKNOWN is not FAIL.** If evidence is not yet available, you can raise an alert about **reference coverage** or **verification process timeliness**, but you must not conclude that the record is wrong.

**UNKNOWN is also not PASS.** A pipeline that detects no discrepancies across 90% of rows because it lacks an evidence source cannot claim that those 90% are accurate.

You can additionally store `reason_code`: `NO_REFERENCE`, `REFERENCE_PENDING`, `REFERENCE_NOT_INDEPENDENT`, `REFERENCE_TIME_MISMATCH`, `REFERENCE_CONFLICT`, `SOURCE_VALUE_MISSING`, `VALUE_MISMATCH`. Reason codes route issues to the right remediation team and help track verification progress.

## 8. Example: Eight Orders, Only Five Verifiable

All eight rows below are **PAID orders from Dec 9, 2026**, and all have passed numeric type and non-negative domain checks. Assume every document marked **APPROVED + independent** has been verified to have **matching key, matching date, same VND unit, and visibility before as-of**.

| Row | order_id | amount_vnd in Data | Reference Amount | Evidence Status | Accuracy Verdict |
|---|---|---:|---:|---|---|
| R1 | O101 | 100,000 | 100,000 | APPROVED, independent | **PASS** |
| R2 | O102 | 200,000 | 180,000 | APPROVED, independent | **FAIL** |
| R3 | O103 | 50,000 | — | No reference | **UNKNOWN** |
| R4 | O104 | 0 | 0 | APPROVED, independent | **PASS** |
| R5 | O105 | 120,000 | 120,000 | PENDING only | **UNKNOWN** |
| R6 | O106 | 75,000 | 75,000 | Value copied from the very data under test | **UNKNOWN** |
| R7 | O107 | 99,000 | 99,000 | APPROVED, independent | **PASS** |
| R8 | O108 | 90,000 | 95,000 | APPROVED, independent | **FAIL** |

**Numerators/denominators must be clearly separated:**

- **Total applicable population:** 8 orders.
- **PASS:** 3 (R1, R4, R7).
- **FAIL:** 2 (R2, R8).
- **UNKNOWN:** 3 (R3, R5, R6).
- **Verifiable:** 3 + 2 = **5**.
- **Accuracy on verifiable group:** 3/5 = **60%**.
- **Verification coverage:** 5/8 = **62.5%**.
- **Confirmed FAIL rate across total population:** 2/8 = **25%**, which must not be called the error rate of the entire ground truth.
- **Unverifiable rate:** 3/8 = **37.5%**.

**Do not report "60% of all orders are accurate."** The 60% figure applies only to **the five orders with acceptable evidence**. If all three UNKNOWN orders are accurate, the true accuracy across all eight under the assumed evidence would be 6/8 = **75%**. If all three are wrong, the rate would be 3/8 = **37.5%**. The 37.5–75% range represents **two logical boundary scenarios**, not a statistical confidence interval, and is only meaningful when the five verified results are reliable.

### 8.1. Why Can't R5 and R6 Be PASS?

- **R5:** the two numbers happen to be equal, but the document is still PENDING; the value could still be edited upon settlement. Not enough basis to conclude.
- **R6:** the two numbers match because they share the same source; the comparison only proves **consistent copying**. There is no independent evidence of the amount actually paid.

Length, format, domain, and duplicate rules cannot compensate for this lack of evidence.

## 9. PostgreSQL Practice: Scoring PASS/FAIL/UNKNOWN As-Of

The PostgreSQL query below constructs sample data. Each `order_id` has at most **one candidate document** per the lesson's assumption; amounts are of type `numeric`. This lesson assumes the reconciliation team has already validated `independent_source`, `evidence_status`, and the document's business date.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 02:00:00+07' AS evaluated_at,
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at
),
source_orders (row_id, order_id, event_at, amount_vnd, status) AS (
    VALUES
        ('R1', 'O101', TIMESTAMPTZ '2026-12-09 09:00+07', 100000::numeric, 'PAID'),
        ('R2', 'O102', TIMESTAMPTZ '2026-12-09 09:10+07', 200000::numeric, 'PAID'),
        ('R3', 'O103', TIMESTAMPTZ '2026-12-09 09:20+07',  50000::numeric, 'PAID'),
        ('R4', 'O104', TIMESTAMPTZ '2026-12-09 09:30+07',      0::numeric, 'PAID'),
        ('R5', 'O105', TIMESTAMPTZ '2026-12-09 09:40+07', 120000::numeric, 'PAID'),
        ('R6', 'O106', TIMESTAMPTZ '2026-12-09 09:50+07',  75000::numeric, 'PAID'),
        ('R7', 'O107', TIMESTAMPTZ '2026-12-09 10:00+07',  99000::numeric, 'PAID'),
        ('R8', 'O108', TIMESTAMPTZ '2026-12-09 10:10+07',  90000::numeric, 'PAID')
),
reference_evidence (
    order_id, verified_amount_vnd, reference_day,
    evidence_status, independent_source, available_at
) AS (
    VALUES
        ('O101', 100000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O102', 180000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O104',      0::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O105', 120000::numeric, DATE '2026-12-09',
         'PENDING',  TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O106',  75000::numeric, DATE '2026-12-09',
         'APPROVED', FALSE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O107',  99000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O108',  95000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07')
),
eligible AS (
    SELECT o.*
    FROM source_orders AS o
    CROSS JOIN params AS p
    WHERE o.status = 'PAID'
      AND o.event_at >= p.start_at
      AND o.event_at < p.end_at
),
classified AS (
    SELECT
        o.row_id, o.order_id, o.amount_vnd,
        r.verified_amount_vnd,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN r.order_id IS NULL THEN 'UNKNOWN'
            WHEN r.evidence_status IS DISTINCT FROM 'APPROVED'
                 THEN 'UNKNOWN'
            WHEN r.independent_source IS NOT TRUE THEN 'UNKNOWN'
            WHEN r.reference_day IS DISTINCT FROM
                 (o.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                 THEN 'UNKNOWN'
            WHEN r.available_at IS NULL
                 OR r.available_at > p.evaluated_at THEN 'UNKNOWN'
            WHEN r.verified_amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN o.amount_vnd = r.verified_amount_vnd THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'SOURCE_VALUE_MISSING'
            WHEN r.order_id IS NULL THEN 'NO_REFERENCE'
            WHEN r.evidence_status IS DISTINCT FROM 'APPROVED'
                 THEN 'REFERENCE_PENDING'
            WHEN r.independent_source IS NOT TRUE THEN 'NOT_INDEPENDENT'
            WHEN r.reference_day IS DISTINCT FROM
                 (o.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                 THEN 'REFERENCE_TIME_MISMATCH'
            WHEN r.available_at IS NULL
                 OR r.available_at > p.evaluated_at
                 THEN 'REFERENCE_NOT_YET_VISIBLE'
            WHEN r.verified_amount_vnd IS NULL THEN 'REFERENCE_VALUE_MISSING'
            WHEN o.amount_vnd = r.verified_amount_vnd THEN 'MATCH'
            ELSE 'VALUE_MISMATCH'
        END AS reason_code
    FROM eligible AS o
    LEFT JOIN reference_evidence AS r ON r.order_id = o.order_id
    CROSS JOIN params AS p
)
SELECT row_id, order_id, amount_vnd, verified_amount_vnd,
       outcome, reason_code
FROM classified
ORDER BY row_id;
~~~

Expected output:

| row_id | outcome | reason_code |
|---|---|---|
| R1 | PASS | MATCH |
| R2 | FAIL | VALUE_MISMATCH |
| R3 | UNKNOWN | NO_REFERENCE |
| R4 | PASS | MATCH |
| R5 | UNKNOWN | REFERENCE_PENDING |
| R6 | UNKNOWN | NOT_INDEPENDENT |
| R7 | PASS | MATCH |
| R8 | FAIL | VALUE_MISMATCH |

**Note:** the example reference table has **one row per `order_id`**. In real data, if multiple documents exist, do not join directly and inflate the row count and denominator. You must define a policy to select **approved and valid** evidence, check for conflicts, or produce a `REFERENCE_CONFLICT` status before scoring. The `reference_day` field in the example only represents a same-day acceptance rule; quantities that change intraday must be joined **by effective timestamp**, not just by date.

### 9.1. Computing Accuracy and Coverage Without Hiding UNKNOWN

Keep the CTEs up to `classified` above and replace the final SELECT with:

~~~sql
SELECT
    COUNT(*) AS applicable_rows,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE outcome IN ('PASS', 'FAIL')
    ) AS verifiable,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS verified_accuracy_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS verification_coverage_pct
FROM classified;
~~~

Expected output:

| applicable_rows | passed | failed | unknown | verifiable | verified_accuracy_pct | verification_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 3 | 2 | 3 | 5 | 60.00 | 62.50 |

When there are no eligible rows, `verified_accuracy_pct` is **NULL/N/A**, not 100%. If all rows are UNKNOWN, accuracy is also N/A and coverage = 0%. To assess result reliability, also report sample size, time range, source group, and evidence selection method.

## 10. Java 17 Practice: Three-State Scoring and Coverage Reporting

Java should use explicit states, `BigDecimal` for exact integer/decimal VND amounts, and `Instant` to check whether evidence was visible before **as-of**. The example data shares the same business day so `LocalDate` suffices to illustrate matching; in production, use the exact effective time specified by the contract.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class AccuracyVerificationExample {
    enum ReviewState { APPROVED, PENDING }
    enum Outcome { PASS, FAIL, UNKNOWN }

    record Order(
        String rowId, String orderId,
        BigDecimal amountVnd, LocalDate businessDate
    ) {}

    record Evidence(
        String orderId, BigDecimal verifiedAmountVnd,
        LocalDate referenceDate, ReviewState state,
        boolean independent, Instant availableAt
    ) {}

    record Result(Outcome outcome, String reason) {}

    static Result verify(
            Order order, Evidence evidence, Instant evaluatedAt) {
        if (order.amountVnd() == null) {
            return new Result(Outcome.UNKNOWN, "SOURCE_VALUE_MISSING");
        }
        if (evidence == null) {
            return new Result(Outcome.UNKNOWN, "NO_REFERENCE");
        }
        if (evidence.state() != ReviewState.APPROVED) {
            return new Result(Outcome.UNKNOWN, "REFERENCE_PENDING");
        }
        if (!evidence.independent()) {
            return new Result(Outcome.UNKNOWN, "NOT_INDEPENDENT");
        }
        if (!order.businessDate().equals(evidence.referenceDate())) {
            return new Result(Outcome.UNKNOWN, "REFERENCE_TIME_MISMATCH");
        }
        if (evidence.availableAt() == null
                || evidence.availableAt().isAfter(evaluatedAt)
                || evidence.verifiedAmountVnd() == null) {
            return new Result(Outcome.UNKNOWN, "REFERENCE_UNAVAILABLE");
        }
        return order.amountVnd().compareTo(
            evidence.verifiedAmountVnd()) == 0
            ? new Result(Outcome.PASS, "MATCH")
            : new Result(Outcome.FAIL, "VALUE_MISMATCH");
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 12, 9);
        // 2026-12-10 02:00 +07
        Instant asOf = Instant.parse("2026-12-09T19:00:00Z");
        // 2026-12-10 01:00 +07
        Instant knownAt = Instant.parse("2026-12-09T18:00:00Z");

        List<Order> orders = List.of(
            new Order("R1", "O101", money("100000"), day),
            new Order("R2", "O102", money("200000"), day),
            new Order("R3", "O103", money("50000"), day),
            new Order("R4", "O104", money("0"), day),
            new Order("R5", "O105", money("120000"), day),
            new Order("R6", "O106", money("75000"), day),
            new Order("R7", "O107", money("99000"), day),
            new Order("R8", "O108", money("90000"), day)
        );
        Map<String, Evidence> references = Map.of(
            "O101", new Evidence("O101", money("100000"), day,
                ReviewState.APPROVED, true, knownAt),
            "O102", new Evidence("O102", money("180000"), day,
                ReviewState.APPROVED, true, knownAt),
            "O104", new Evidence("O104", money("0"), day,
                ReviewState.APPROVED, true, knownAt),
            "O105", new Evidence("O105", money("120000"), day,
                ReviewState.PENDING, true, knownAt),
            "O106", new Evidence("O106", money("75000"), day,
                ReviewState.APPROVED, false, knownAt),
            "O107", new Evidence("O107", money("99000"), day,
                ReviewState.APPROVED, true, knownAt),
            "O108", new Evidence("O108", money("95000"), day,
                ReviewState.APPROVED, true, knownAt)
        );

        long passed = 0;
        long failed = 0;
        long unknown = 0;

        for (Order order : orders) {
            Result result = verify(
                order, references.get(order.orderId()), asOf);
            System.out.printf(
                "%s %s %s%n",
                order.rowId(), result.outcome(), result.reason());
            switch (result.outcome()) {
                case PASS -> passed++;
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
            }
        }

        long verifiable = passed + failed;
        String accuracy = verifiable == 0
            ? "N/A"
            : String.format(Locale.ROOT,
                "%.2f%%", 100.0 * passed / verifiable);
        String coverage = orders.isEmpty()
            ? "N/A"
            : String.format(Locale.ROOT,
                "%.2f%%", 100.0 * verifiable / orders.size());

        System.out.printf(Locale.ROOT,
            "passed=%d failed=%d unknown=%d " +
            "verified_accuracy=%s coverage=%s%n",
            passed, failed, unknown, accuracy, coverage);
    }
}
~~~

Expected summary output:

~~~text
passed=3 failed=2 unknown=3 verified_accuracy=60.00% coverage=62.50%
~~~

This program uses **one candidate `Evidence` per key**. If the source returns multiple pieces of evidence, never use a `Map` that silently overwrites to pick the last row: a step checking effective history, versions, and source conflicts is required before calling `verify`. Likewise, do not trust a self-reported `independent` flag from a source without a provenance verification process.

## 11. Comparisons Must Match the Quantity Type

"Match" does not always mean **two identical byte sequences**:

| Data Type | Potentially Suitable Comparison | Warning |
|---|---|---|
| **VND settled amount** | Exact numeric comparison after unit normalization per contract | Do not arbitrarily allow discrepancies of a few thousand dong |
| **Weight measured by scale** | `abs(measured - reference) <= tolerance` with justified tolerance | Must record resolution, calibration, and error margin of both devices |
| **Delivery timestamp** | Compare absolute timestamps and agreed timestamp tolerance | Different timezones or second-level precision can produce false FAILs |
| **Identifiers** | Compare contract-normalized codes with reliable entity resolution | Do not replace IDs with fuzzy matching if it risks confusing people |
| **Addresses** | Parse into components, check authoritative source and address semantics | Different formatting is not necessarily wrong; geocoding also has error |
| **Manual classification** | Compare against validated labels, possibly using multiple labelers | Annotator disagreement, label definitions, and coverage must be disclosed |

For measurements with tolerance, state the formula explicitly. For example:

\[
\Delta = |x_{\text{observed}}-x_{\text{reference}}|,\quad
\text{PASS if } \Delta \le \epsilon
\]

Where \(\epsilon\) is the **business-owner-approved tolerance**, in the same unit as `x`. For numbers near 0, relative error \(\Delta/|x_{\text{reference}}|\) can be undefined or blow up; specify how to handle `x_ref = 0`, rather than dividing blindly.

**Important:** before computing differences, quantities must share the same **business definition, unit, exchange rate (if any), effective time, and transaction state**. Comparing order placement amount against settled amount after fees/refunds without adjustment will generate many false errors.

## 12. Coverage, Sampling Bias, and Inference Limits

Even when a reference source is high quality, **not every record can be verified**. A source may lack documents, a user may decline verification, a transaction may still be in flight, or evidence may arrive too late.

### 12.1. Report Accuracy Rate Alongside Coverage

With three outcomes PASS/FAIL/UNKNOWN:

\[
\text{Verified accuracy} =
\frac{N_{\text{PASS}}}{N_{\text{PASS}} + N_{\text{FAIL}}}
\quad \text{if denominator > 0}
\]

\[
\text{Verification coverage} =
\frac{N_{\text{PASS}}+N_{\text{FAIL}}}
{N_{\text{PASS}}+N_{\text{FAIL}}+N_{\text{UNKNOWN}}}
\quad \text{if denominator > 0}
\]

NOT_APPLICABLE is excluded from both denominators. If the reference source is missing for most records, **scored accuracy may appear high while coverage is low**. Dashboards should display **both rates simultaneously, absolute counts, scope, and evaluation time**.

### 12.2. Non-Random Verification Samples

Suppose 100 transactions were selected for reconciliation because complaints were filed, while 10,000 complaint-free transactions were never verified. If 40/100 rows match, we know **the accuracy of the checked subset = 40%**, but we have no right to infer that **40% of all 10,100 transactions** are accurate.

Reason: the sampling prioritized transactions showing signs of anomaly. In overall audits, you must specify the **sampling design**, stratification by source/risk group, sample size, and generalization method (if any). A statistical confidence interval does not automatically fix systematic selection bias.

### 12.3. Ground Truth Itself Has Error

When labels are confirmed by humans, two people may disagree. When a measuring device is the reference, it also has tolerance and requires calibration. When checking satellite imagery or geographic coordinates, capture time may not align with the evaluation time.

Therefore, you can store `reference_quality_score`, `method`, `confidence`, or an approved verification tier, but do not treat these scores as true accuracy probabilities without calibration evidence. You can classify:

- **CONFIRMED**: meets the agreed evidence standard.
- **PROVISIONAL**: interim evidence, insufficient for official metrics.
- **DISPUTED**: multiple pieces of evidence conflict and require investigation.
- **UNVERIFIABLE**: evidence cannot be collected with current sources.

These states are **evidence metadata**; in official accuracy scoring, the last three typically map to UNKNOWN or a review queue per policy.

## 13. Why a Reconciliation Check Can Produce Wrong Conclusions

| Mistake | Consequence | Prevention |
|---|---|---|
| Using data copied from the very source under test | Artificial match, circular self-verification | Check lineage and reference independence |
| Taking the latest reference value for a historical event | False flags when an attribute changed legitimately | Match by valid time and as-of snapshot |
| Matching by fuzzy name when multiple people share names | False FAIL or PASS on the wrong entity | Standard keys, entity resolution, or match review |
| Concluding FAIL when no document exists | Conflates missing evidence with bad data | Return UNKNOWN, track coverage |
| Scoring PENDING with matching value as PASS | Unfinalized evidence may still change | Only use evidence in approved status |
| Trusting two matching systems as high accuracy | Both may share a faulty upstream | Distinguish consistency from accuracy |
| Comparing values with different units/states | E.g., pre-discount price vs. net collected cash | Normalize and align to business semantics |
| JOINing multiple documents per order then COUNTing rows | Multiplies the denominator, skewing rates | Identify one valid evidence record or flag REFERENCE_CONFLICT |
| Omitting UNKNOWN when publishing overall rates | Users misinterpret accuracy across the entire dataset | Report coverage, PASS/FAIL/UNKNOWN, and denominators |
| Quietly choosing tolerance to hit KPIs | Masks real discrepancies | Define error margins before looking at results |
| Not storing reference versions | Cannot reproduce conclusions when sources are edited | Snapshot, valid time, evidence version, and result version |
| Auto-fixing data from an unverified reference source | May introduce errors into source data | Investigate, approve, and retain before/after snapshots |

## 14. Integrating Accuracy Verification into the Pipeline

A control pipeline can consist of:

~~~mermaid
flowchart TD
    A["Target data + snapshot and business time"] --> B["Check structure, representation, keys, and completeness"]
    C["Reference source + provenance + version"] --> D["Assess trustworthiness, approval, and valid time"]
    B --> E{"Matched right entity and point in time?"}
    D --> E
    E -- "Insufficient or conflicting" --> U["UNKNOWN / NEEDS_REVIEW"]
    E -- "Yes" --> F{"Meets independent evidence standard?"}
    F -- "No" --> U
    F -- "Yes" --> G["Compare using agreed unit/tolerance"]
    G --> H["PASS or FAIL + discrepancy + evidence"]
    U --> I["Store reason_code, owner, and coverage"]
    H --> I
    I --> J["Aggregate metrics by period / group / rule_version"]
    J --> K["Investigate, remediate, backfill, and versioned reporting"]
~~~

Practical steps to apply:

1. **Define the objective:** what should the attribute reflect? Is "the true value" at ordering, payment, or settlement stage?
2. **Evaluate the evidence source:** is the source authoritative for the attribute, independent, within scope, and properly versioned?
3. **Lock the checked set:** record `event_at`, business window, `evaluated_at`, and the target dataset snapshot.
4. **Match and verify:** verify the exact transaction key, valid time, and approval status.
5. **Score the outcome:** PASS/FAIL/UNKNOWN; keep `reason_code` and measure discrepancies with units.
6. **Categorize remediation:** fix mapping/units, request missing documents, investigate disputed cases, or correct data upon approval.
7. **Recompute with versions:** preserve traces of old results, new evidence, and reasons for republication.

Some accuracy errors may require **quarantine** to prevent wrong figures from entering financial reports. However, an UNKNOWN row does not necessarily need to be deleted or treated as bad: blocking/alerting policies must depend on business risk and verification deadlines. Even so, for sensitive operations, UNKNOWNs may need to be **held back from processing** until sufficiently trustworthy evidence arrives.

### 14.1. Metadata Worth Retaining

A `dq_accuracy_check` result can store:

| Group | Illustrative Fields |
|---|---|
| Record | `run_id`, `record_id`, `subject_key`, `source_system` |
| Time | `event_at`, `evaluated_at`, `reference_valid_from/to`, `reference_available_at` |
| Evidence | `reference_id`, `reference_version`, `reference_source`, `evidence_status`, `provenance_ref` |
| Rule | `rule_id/version`, `unit`, `comparison_method`, `tolerance` |
| Result | `outcome`, `reason_code`, `difference`, `verification_scope` |
| Governance | `owner`, `remediation_status`, `result_version` |

Avoid writing verbatim personal or financial values into unprotected logs. Identifiers and evidence references are enough for authorized personnel to trace back to access-controlled systems.

## 15. Applied Exercise

A parcel weight tracking system has `warehouse_weight_kg` and `carrier_weight_kg`. The data owner approved an **absolute tolerance of 0.05 kg**, accepting carrier scale results only when the device is calibrated and the record shares the same `shipment_id` and handover timestamp.

| Parcel | Warehouse Scale (kg) | Reference Scale (kg) | Evidence Status | Same Handover Session? |
|---|---:|---:|---|---|
| S1 | 1.20 | 1.22 | APPROVED, calibrated | Yes |
| S2 | 2.00 | 2.10 | APPROVED, calibrated | Yes |
| S3 | 3.50 | — | No evidence yet | — |
| S4 | 0.80 | 0.79 | PENDING | Yes |
| S5 | 5.00 | 5.00 | Copied from warehouse table | Yes |
| S6 | 1.00 | 1.04 | APPROVED, calibrated | **No** |

**Questions**

1. For each parcel, score **PASS / FAIL / UNKNOWN**, recording `reason_code` and difference where evidence is sufficient.
2. Compute **verified accuracy** and **verification coverage** across all six parcels.
3. If someone says "all weights are positive so accuracy = 100%", point out the quality dimension confusion.
4. If there are two APPROVED reports for S2 at the same time, one recording 2.10 and the other 2.00, should you pick the one closer to the warehouse scale to PASS?
5. If S3's document only appears after the dashboard has been finalized, what should be done so you do not lose the ability to reproduce the old report?
6. Name at least **six attributes** required for weight evidence to be usable as a reference.

### Suggested Answers

1. **S1 PASS** because \(|1.20 - 1.22| = 0.02 \le 0.05\); **S2 FAIL** because \(|2.00 - 2.10| = 0.10 > 0.05\); **S3 UNKNOWN** (NO_REFERENCE); **S4 UNKNOWN** (PENDING); **S5 UNKNOWN** (NOT_INDEPENDENT); **S6 UNKNOWN** (REFERENCE_TIME_MISMATCH or WRONG_SESSION), despite the 0.04 difference.
2. There are **2** parcels with sufficient evidence: S1 PASS, S2 FAIL. **Verified accuracy = 1/2 = 50%**; **coverage = 2/6 ≈ 33.33%**. Do not infer that 50% of all six are accurate.
3. Positive weights only indicate **domain validity**; they do not prove agreement with the true physical measurement.
4. **No.** The reference source is conflicting; flag `REFERENCE_CONFLICT` and require resolution via provenance/version/trustworthy device, rather than cherry-picking to make KPIs look good.
5. Save `evaluated_at`, evidence snapshot/version, and old results; once verified, you can **issue a RESTATED** result with a new version and reason, without silently altering history.
6. Examples: `reference_id`, `shipment_id`, `weight_kg`, unit/resolution, approval status, device ID, calibration record, weighing/effective timestamp, evidence appearance timestamp, issuing source, provenance, version, and approver.

## 16. Key Takeaways

- **Accuracy** is the relationship between data and the described reality, **not merely valid formatting or matching a copy**.
- **Ground truth** must be defined by **entity, attribute, effective time, evidence source, and trust level**; it also has its own limitations.
- Only conclude **PASS/FAIL** when qualifying evidence exists. Missing, PENDING, non-independent, or conflicting cases must be handled explicitly as **UNKNOWN/REVIEW**.
- Report **verified accuracy**, **verification coverage**, **PASS/FAIL/UNKNOWN** counts, and sample size together; do not arbitrarily generalize from the verified subset to the entire dataset.
- Before fixing data, match the exact **entity key, unit, effective time, version, and comparison method**.
- SQL/Java help execute and trace checks, but they do not replace **evaluating evidence trustworthiness and obtaining business owner approval**.

In **DATA_QUALITY**, a good accuracy check asks not only "are the two values equal?", but also **"where did the reference value come from, why is it trustworthy, which event does it apply to, at what point in time, and what remains unknown?"**. Transparency about evidence and verification limits prevents false claims, protects data-driven decisions, and builds a quality pipeline that is explainable, improvable, and reproducible.
