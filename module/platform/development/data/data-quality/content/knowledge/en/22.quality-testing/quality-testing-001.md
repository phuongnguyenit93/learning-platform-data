# Distinguishing Rule Testing from Actual Data Quality Evaluation

## Lesson Objectives

In the **DATA_QUALITY** module, two questions are frequently confused:

1. **Are the validation rules designed and executed correctly?** For example, for a `PAID/VND` order with quantity `0`, does the program properly return `FAIL/INVALID_DOMAIN`? When the price is missing, does it return `UNKNOWN` instead of silently letting it pass?
2. **What is the actual quality level of the data we have?** In an operational snapshot, how many orders are valid, have amount mismatches, lack evidence, or have duplicate keys; and are those alerts accurate according to business evidence?

The first question belongs to **rule testing**. The second belongs to **data quality evaluation**. Both are necessary to build a reliable pipeline, yet **neither can replace the other**.

This lesson sits in the **Quality Testing** chapter, on the topic **“Distinguishing Rule Testing from Actual Data Quality Evaluation.”** It combines analyzing rule definitions and limitations, designing test cases with independent expected results, boundary/NULL/applicability-scope testing, observing production quality, checking false positives and false negatives, monitoring data drift, and hands-on practice with **PostgreSQL and Java 17**.

After completing this lesson, you will be able to:

- Author a **rule contract** specifying scope, inputs, version, `PASS/FAIL/UNKNOWN/NOT_APPLICABLE` statuses, and decision thresholds.
- Distinguish between a **test case**, **golden oracle**, **mutation/property test**, **production snapshot**, and **expert-adjudicated labels**.
- Explain why **20/20 passing test cases** does not mean **20/20 production records meet quality standards**.
- Explain why the `PASS` rate on production data is **not** the test suite pass rate.
- Calculate rates using **appropriate denominators**; never turn `UNKNOWN` or `NOT_APPLICABLE` into `PASS`.
- Practice on two synthetic datasets: **20 golden cases** and **20 operational rows** with **11 PASS, 4 FAIL, 2 UNKNOWN, 3 NOT_APPLICABLE**.
- Identify **a business key appearing twice**, even when both individual rows pass the amount rule.
- Reconcile rule verdicts against independent business evidence to detect **false alarms** and the need for policy changes.
- Design **quality gates, CI/CD rule testing, production monitoring, quarantine, and auditable remediation workflows**.

**Scope note:** All data, orders, reviewer labels, and numbers in this lesson are **synthetic** for learning purposes. The formula `quantity × unit_price` only applies to simple contracts **without taxes/discounts/fees**. In real business workflows, you must verify how the total amount is calculated before calling any discrepancy an “error.”

---

## 1. Two Activities, Two Different Proof Questions

| Aspect | Rule Testing | Actual Data Quality Evaluation |
| --- | --- | --- |
| **Purpose** | Prove that the validation logic executes **exactly what was specified**. | Measure how well the **existing data** meets rules and business needs. |
| **Inputs** | Purposeful test cases: valid, invalid, NULL, boundary, exception cases. | Observed data from source/warehouse/stream at a given snapshot. |
| **Expected source** | Golden oracle from specifications and domain experts, never copied from code output. | Manifest/authoritative source/reference/verified labels or approved rules. |
| **Representativeness** | Primarily **behavioral coverage**, not simulating real-world frequencies. | Must **accurately represent population, period, tenant, source** with explicit sampling bias. |
| **Success** | Engine's actual decision matches the expected decision across cases. | Acceptable error/missing/insufficient-evidence counts; data passes the consumer gate. |
| **Example metrics** | 20/20 golden cases matched; mutation score. | 4/15 evaluable records FAIL; 2/17 applicable missing evidence. |
| **Limitations** | Test suite may miss scenarios; rule contract may misrepresent business reality. | A dataset might happen to have zero errors; code could still be buggy at unseen boundaries. |
| **Common pitfalls** | Testing only happy paths, deriving oracle from implementation, skipping N/A tests. | Arbitrarily computing `COUNT(PASS)/COUNT(raw)`, folding UNKNOWN into PASS, missing lineage. |

**Contrasting example:**

- A test suite intentionally creates **7 FAIL cases**. If the rule engine returns FAIL for all 7, that is a **passing test**, not “poor data quality.”
- In actual data, there are **4 FAILs**. This tells us **4 rows were flagged by the rule**, not automatically that all 4 are invalid in business reality; we must inspect **evidence, contracts, exceptions, and authoritative sources**.

### 1.1. Two Different Forms of “Correctness”

**Conformance correctness:** The engine returns the exact decision required by the specification. For example, when `quantity=0`, rule v1 must return `INVALID_DOMAIN`.

**Business truth:** Does the rule contract accurately reflect real-world business cases? For example, a total amount after applying a discount **cannot** always be compared against `quantity × list_price` to conclude that every difference is bad data.

A 100% passing test suite can still prove that an implementation conforms to **a flawed or incomplete specification**. Therefore, rule testing also requires **reviewing the specification with the data owner**, not just unit-testing code.

### 1.2. Two Separate Quality Axes

\[
\text{Rule implementation confidence}
\ne
\text{Observed data quality}.
\]

They must be measured, monitored, and owned separately. A dashboard might report:

- **Rule tests:** 20/20 cases passed, version `R-AMOUNT-001:v1`.
- **Actual data:** 11 PASS, 4 FAIL, 2 UNKNOWN, 3 NOT_APPLICABLE across 20 rows.
- **Business review:** 3/4 flagged rows genuinely require remediation; one alert is a valid discount exception.

These three lines do not contradict each other. They describe **code**, **data population**, and **alignment with business reality**.

## 2. Writing Testable Rule Specifications

Before writing tests, represent the rule as a versioned contract.

| Contract Field | Value in This Lesson |
| --- | --- |
| `rule_id` | `R-AMOUNT-001` |
| `rule_version` | `v1` |
| **Purpose** | Validate domain and arithmetic consistency of a simple total amount calculation. |
| **Input grain** | One **row occurrence** received from source; do not assume unique business orders. |
| **Status scope** | `PAID` only; `PENDING` and `CANCELLED` are not applicable. |
| **Currency scope** | `VND` only; `USD` is not applicable to this rule. |
| **Quantity domain** | Integer from **1 to 10**, inclusive. |
| **Price domain** | `unit_price > 0`. |
| **Amount domain** | `reported_amount >= 0`; exact decimal comparison for monetary values. |
| **Formula** | `reported_amount = quantity * unit_price`, with no tax/fee/discount. |
| **Missing status/currency making scope unclear** | `UNKNOWN / UNKNOWN_SCOPE`. |
| **Missing quantity/price/amount once in scope** | `UNKNOWN / MISSING_EVIDENCE` for this rule. |
| **Outside verified domain** | `FAIL / INVALID_DOMAIN`. |
| **Formula mismatch with sufficient evidence** | `FAIL / AMOUNT_MISMATCH`. |
| **Fully valid within scope** | `PASS / PASS_RULE`. |
| **Outside status/currency policy** | `NOT_APPLICABLE`, **never** treated as PASS. |
| **Evaluation output** | Verdict, reason code, rule version, source row ID, snapshot, as-of. |

**Important limitation:** This is a **validity and arithmetic consistency check**, not proof of absolute accuracy. An order with an incorrect unit price in the source where `quantity × unit_price` still matches will PASS this rule. To evaluate **accuracy**, you must reconcile against a price list, receipt, contract, or independent authoritative source.

### 2.1. Do Not Equate Missing Input with Rule FAIL

Two design approaches can both be valid:

- A dedicated rule `R-CUSTOMER-REQUIRED` checks for the presence of `customer_id`; if missing, it returns **FAIL** because that is a known violation.
- Rule `R-AMOUNT-001` requires `quantity`, `unit_price`, and `reported_amount` to verify the formula. If one component is missing, the verdict for the **formula** is **UNKNOWN**, while a separate **completeness** rule will FAIL the missing component.

Do not use `COALESCE(unit_price,0)` to turn an “unknown price” into `0` and arbitrarily score PASS/FAIL. **UNKNOWN must not be counted as PASS**, and requires a separate missing-evidence handling workflow.

### 2.2. Distinguishing UNKNOWN_SCOPE and NOT_APPLICABLE

- `status=NULL`: unknown whether it is PAID ⇒ **UNKNOWN_SCOPE**.
- `status='PAI D'`: not in the approved status catalog ⇒ **UNKNOWN_SCOPE** and requires a dedicated domain rule.
- `status='CANCELLED'`: confirmed that this amount rule does not apply ⇒ **NOT_APPLICABLE**.
- `status='PAID', currency='USD'`: the rule applies only to VND ⇒ **NOT_APPLICABLE** for **R-AMOUNT-001**, though a **separate rule for USD** is needed.
- `status='PAID', currency=NULL`: unknown whether the VND rule applies ⇒ **UNKNOWN_SCOPE**.

A test suite that only checks `PASS` and `FAIL` cannot verify these critical distinctions.

### 2.3. Decision Order Matters

Order in this example:

1. Check whether `status` is in the approved catalog.
2. If status is not PAID ⇒ `OUT_OF_SCOPE_STATUS`.
3. For PAID, check that currency is in the approved catalog.
4. If currency is not VND ⇒ `OUT_OF_SCOPE_CURRENCY`.
5. For PAID/VND, check the three required inputs; if any are missing ⇒ `MISSING_EVIDENCE`.
6. With complete inputs, check quantity/price/amount domains; if invalid ⇒ `INVALID_DOMAIN`.
7. If domains are valid, compare the amount formula; if mismatched ⇒ `AMOUNT_MISMATCH`.
8. Otherwise ⇒ `PASS_RULE`.

This yields **one primary verdict**, which does not mean a node/record can only have one error. In a production pipeline, **multi-rule findings** can be recorded—such as missing customer and mismatched amount simultaneously. Ordering simply avoids evaluating a comparison when its preconditions are invalid.

## 3. Rule Testing Must Use an Independent Oracle

### 3.1. What Is a Golden Case?

A **golden case** includes:

- Case name and rationale for inclusion in the test suite.
- Controlled input data.
- `expected_verdict` and `expected_reason`.
- Source of expectation: specification clause, data owner decision, contract, or approved example.
- Rule version, effective date, and reviewer.
- Severity/criticality if the case fails.

**Do not:** run the current code, take its output as expected, and write a test asserting “output still equals output.” That locks in existing bugs and produces no independent evidence.

### 3.2. Suite of 20 Test Scenarios for R-AMOUNT-001:v1

| Case | Distinguishing Input | Expected Verdict / Reason |
| --- | --- | --- |
| T01 | PAID/VND, qty=1, 100.000×1=100.000 | PASS / PASS_RULE |
| T02 | PAID/VND, qty=10, 25.000×10=250.000 | PASS / PASS_RULE |
| T03 | qty=11, arithmetic amount matches | FAIL / INVALID_DOMAIN |
| T04 | qty=0, amount=0 | FAIL / INVALID_DOMAIN |
| T05 | qty=2, 100.000×2, amount=199.999 | FAIL / AMOUNT_MISMATCH |
| T06 | qty=2, 100.000×2, amount=200.001 | FAIL / AMOUNT_MISMATCH |
| T07 | Missing unit_price | UNKNOWN / MISSING_EVIDENCE |
| T08 | Missing quantity | UNKNOWN / MISSING_EVIDENCE |
| T09 | Missing reported_amount | UNKNOWN / MISSING_EVIDENCE |
| T10 | CANCELLED with mismatched amount | NOT_APPLICABLE / OUT_OF_SCOPE_STATUS |
| T11 | PENDING with matching amount | NOT_APPLICABLE / OUT_OF_SCOPE_STATUS |
| T12 | PAID/USD, amount=100 | NOT_APPLICABLE / OUT_OF_SCOPE_CURRENCY |
| T13 | PAID but currency NULL | UNKNOWN / UNKNOWN_SCOPE |
| T14 | Status NULL | UNKNOWN / UNKNOWN_SCOPE |
| T15 | Price equals 0, quantity=1 | FAIL / INVALID_DOMAIN |
| T16 | Negative amount -1 | FAIL / INVALID_DOMAIN |
| T17 | qty=3, price 70.000, amount=210.000 | PASS / PASS_RULE |
| T18 | qty=3, price 70.000, amount=210.001 | FAIL / AMOUNT_MISMATCH |
| T19 | Status `PAI D` not in catalog | UNKNOWN / UNKNOWN_SCOPE |
| T20 | Currency `VN D` not in catalog | UNKNOWN / UNKNOWN_SCOPE |

The distribution of expected verdicts **intentionally does not mirror production**:

| Expected Verdict | Golden Cases |
| --- | ---: |
| PASS | **3** |
| FAIL | **7** |
| UNKNOWN | **7** |
| NOT_APPLICABLE | **3** |
| **Total** | **20** |

If the implementation returns the expected verdict/reason for **20/20** cases, the test suite **PASSES 100%** even though only **3 cases have a PASS verdict**. Conversely, if the code returns PASS for all 20 cases, that is a **critical testing failure**, not clean data.

### 3.3. Testing Layers to Combine

**Specification review:** Does the rule contract match domain needs, scope, timezone, currency, grain, authority, and UNKNOWN handling?

**Unit tests:** Verify operators and branch paths with minimal data—for example, quantity bounds 1/10 and out-of-bounds 0/11.

**Negative tests:** Verify known invalid inputs: ±1 amount discrepancy, non-positive price, missing input.

**Contract tests:** Do producers/consumers transmit the right schema, status/currency domains, and rule version?

**Integration tests:** Test with the SQL engine, JDBC/Java, NULL semantics, precision, joins/references, and sink transactions.

**Metamorphic/property tests:** Verify invariant relationships across generated data: scaling qty and total proportionally still PASSES within domain; shifting a valid total by +1 must FAIL.

**Mutation tests:** Intentionally alter a key condition in the code to an incorrect one; does the test suite catch it?

**Regression tests:** After changing a rule/pipeline, do v1 expected verdicts still hold, or have expectations been explicitly approved and updated for v2?

**Shadow/canary:** Run the new rule version in parallel against a production snapshot, measuring outcome shifts and false alarms before rollout.

**Production monitoring:** Measure on real data; never treat test fixtures as real data.

## 4. PostgreSQL: Two Separate Populations Under One Rule Set

This PostgreSQL 14+ example uses temporary tables. Run statements **sequentially within the same session**. To avoid diverging implementations, both golden cases and observed data run through **a single classification view**, while **expected verdicts** are stored independently in a separate table.

There are two populations:

- `TEST`: **designed** test cases with expectations stored in `golden_rule_cases`.
- `OBSERVED`: records observed from a synthetic source, **with no default record-level expectations**.

Always filter by `population` when computing rates; never mix test cases into operational data.

### 4.1. Create Tables for Both Populations

~~~sql
CREATE TEMP TABLE rule_inputs (
    population text NOT NULL
        CHECK (population IN ('TEST','OBSERVED')),
    row_id text NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    order_status text,
    currency text,
    quantity integer,
    unit_price numeric(18,0),
    reported_amount numeric(18,0),
    received_at timestamptz,
    PRIMARY KEY (population,row_id)
);

CREATE TEMP TABLE golden_rule_cases (
    case_id text PRIMARY KEY,
    expected_verdict text NOT NULL CHECK (
        expected_verdict IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    expected_reason text NOT NULL,
    specification_version text NOT NULL
);
~~~

Do not place `CHECK(quantity>0)` or `NOT NULL` on the three data fields under test because the test suite **intentionally contains quantity=0, 11, NULL, price NULL, and negative amounts**. In production, raw-layer constraints should not discard error evidence before the DQ pipeline records it; constraints on the curated target may differ.

### 4.2. Insert 20 Test Inputs

~~~sql
WITH cases(
    case_id, order_status, currency,
    quantity, unit_price, reported_amount
) AS (
    VALUES
    ('T01','PAID','VND', 1,100000,100000),
    ('T02','PAID','VND',10, 25000,250000),
    ('T03','PAID','VND',11, 10000,110000),
    ('T04','PAID','VND', 0,100000,     0),
    ('T05','PAID','VND', 2,100000,199999),
    ('T06','PAID','VND', 2,100000,200001),
    ('T07','PAID','VND', 2,  NULL,200000),
    ('T08','PAID','VND',NULL,100000,200000),
    ('T09','PAID','VND', 2,100000,  NULL),
    ('T10','CANCELLED','VND',2,100000,199999),
    ('T11','PENDING','VND',2,100000,200000),
    ('T12','PAID','USD',2,50,100),
    ('T13','PAID',NULL,2,100000,200000),
    ('T14',NULL,'VND',2,100000,200000),
    ('T15','PAID','VND',1,0,0),
    ('T16','PAID','VND',1,100000,-1),
    ('T17','PAID','VND',3,70000,210000),
    ('T18','PAID','VND',3,70000,210001),
    ('T19','PAI D','VND',2,100000,200000),
    ('T20','PAID','VN D',2,100000,200000)
)
INSERT INTO rule_inputs (
    population,row_id,tenant_id,order_id,
    order_status,currency,quantity,unit_price,reported_amount
)
SELECT
    'TEST',case_id,'A',case_id,
    order_status,currency,quantity,unit_price,reported_amount
FROM cases;
~~~

### 4.3. Insert Approved Expected Oracle Results

~~~sql
INSERT INTO golden_rule_cases (
    case_id,expected_verdict,expected_reason,
    specification_version
)
VALUES
    ('T01','PASS','PASS_RULE','R-AMOUNT-001:v1'),
    ('T02','PASS','PASS_RULE','R-AMOUNT-001:v1'),
    ('T03','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T04','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T05','FAIL','AMOUNT_MISMATCH','R-AMOUNT-001:v1'),
    ('T06','FAIL','AMOUNT_MISMATCH','R-AMOUNT-001:v1'),
    ('T07','UNKNOWN','MISSING_EVIDENCE','R-AMOUNT-001:v1'),
    ('T08','UNKNOWN','MISSING_EVIDENCE','R-AMOUNT-001:v1'),
    ('T09','UNKNOWN','MISSING_EVIDENCE','R-AMOUNT-001:v1'),
    ('T10','NOT_APPLICABLE','OUT_OF_SCOPE_STATUS','R-AMOUNT-001:v1'),
    ('T11','NOT_APPLICABLE','OUT_OF_SCOPE_STATUS','R-AMOUNT-001:v1'),
    ('T12','NOT_APPLICABLE','OUT_OF_SCOPE_CURRENCY','R-AMOUNT-001:v1'),
    ('T13','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1'),
    ('T14','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1'),
    ('T15','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T16','FAIL','INVALID_DOMAIN','R-AMOUNT-001:v1'),
    ('T17','PASS','PASS_RULE','R-AMOUNT-001:v1'),
    ('T18','FAIL','AMOUNT_MISMATCH','R-AMOUNT-001:v1'),
    ('T19','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1'),
    ('T20','UNKNOWN','UNKNOWN_SCOPE','R-AMOUNT-001:v1');
~~~

This is **golden data** for code testing. In real deployments, expectations should be reviewed **before** comparing against the implementation, capturing the approver, rationale, policy version, cases derived from past incidents, and change history. Never regenerate all expectations using the very `CASE` expression under test.

### 4.4. Single Implementation for Both TEST and OBSERVED

~~~sql
CREATE TEMP VIEW rule_evaluation AS
WITH classified AS (
    SELECT
        i.*,
        'R-AMOUNT-001:v1'::text AS rule_version,
        CASE
            WHEN order_status IS NULL
              OR order_status NOT IN (
                  'PAID','PENDING','CANCELLED'
              )
                THEN 'UNKNOWN_SCOPE'
            WHEN order_status <> 'PAID'
                THEN 'OUT_OF_SCOPE_STATUS'
            WHEN currency IS NULL
              OR currency NOT IN ('VND','USD')
                THEN 'UNKNOWN_SCOPE'
            WHEN currency <> 'VND'
                THEN 'OUT_OF_SCOPE_CURRENCY'
            WHEN quantity IS NULL
              OR unit_price IS NULL
              OR reported_amount IS NULL
                THEN 'MISSING_EVIDENCE'
            WHEN quantity < 1 OR quantity > 10
              OR unit_price <= 0
              OR reported_amount < 0
                THEN 'INVALID_DOMAIN'
            WHEN reported_amount
                 <> quantity * unit_price
                THEN 'AMOUNT_MISMATCH'
            ELSE 'PASS_RULE'
        END AS reason_code
    FROM rule_inputs i
)
SELECT
    *,
    CASE
        WHEN reason_code = 'PASS_RULE'
            THEN 'PASS'
        WHEN reason_code IN (
            'INVALID_DOMAIN','AMOUNT_MISMATCH'
        )
            THEN 'FAIL'
        WHEN reason_code IN (
            'UNKNOWN_SCOPE','MISSING_EVIDENCE'
        )
            THEN 'UNKNOWN'
        ELSE 'NOT_APPLICABLE'
    END AS verdict
FROM classified;
~~~

**Three-valued SQL note:** A `NULL` in `quantity` must not be coerced to `0` and evaluated for arithmetic matching; the `MISSING_EVIDENCE` branch runs before the mismatch check. **Do not** use `COALESCE(reported_amount,quantity*unit_price)`, as it turns a record with missing evidence into PASS.

**Scope note:** Status and currency values in this fixture are standardized enums. Values like `"paid"` or `"VN D"` are not automatically accepted; a versioned normalization step may run upstream, but it must have its own tests.

## 5. Running Rule Tests: Right Decision and Right Reason

### 5.1. Comparing Expected vs. Actual

~~~sql
WITH compared AS (
    SELECT
        g.case_id,
        g.expected_verdict,
        g.expected_reason,
        r.verdict AS actual_verdict,
        r.reason_code AS actual_reason,
        (
            g.expected_verdict IS NOT DISTINCT FROM r.verdict
            AND g.expected_reason
                IS NOT DISTINCT FROM r.reason_code
        ) AS matched
    FROM golden_rule_cases g
    LEFT JOIN rule_evaluation r
      ON r.population = 'TEST'
     AND r.row_id = g.case_id
)
SELECT
    COUNT(*) AS total_golden_cases,
    COUNT(*) FILTER (WHERE matched) AS matched_cases,
    COUNT(*) FILTER (WHERE NOT matched) AS failed_cases,
    ROUND(
        100.0 * (COUNT(*) FILTER (WHERE matched))
            / NULLIF(COUNT(*),0),2
    ) AS test_match_percent
FROM compared;
~~~

**Expected result:** **20 total, 20 matched, 0 failed, 100.00%**. This is the **rate of test cases matching the oracle**, **not** production data quality.

Inspect discrepancies for debugging:

~~~sql
SELECT
    g.case_id,
    g.expected_verdict,
    r.verdict AS actual_verdict,
    g.expected_reason,
    r.reason_code AS actual_reason
FROM golden_rule_cases g
LEFT JOIN rule_evaluation r
  ON r.population = 'TEST'
 AND r.row_id = g.case_id
WHERE g.expected_verdict IS DISTINCT FROM r.verdict
   OR g.expected_reason IS DISTINCT FROM r.reason_code
ORDER BY g.case_id;

-- Disallow adding test inputs without a golden expectation.
SELECT r.row_id AS unexpected_test_input
FROM rule_evaluation r
LEFT JOIN golden_rule_cases g
  ON g.case_id = r.row_id
WHERE r.population = 'TEST'
  AND g.case_id IS NULL
ORDER BY r.row_id;
~~~

Both queries expect **0 rows**. Additionally, production CI should verify the **required casebook count and ID list** so no one can delete a failing test from both inputs and golden expectations and still claim “100%.”

### 5.2. Do Not Confuse Case Verdict with Test Pass/Fail

~~~sql
SELECT
    verdict,
    COUNT(*) AS cases_returning_this_verdict
FROM rule_evaluation
WHERE population = 'TEST'
GROUP BY verdict
ORDER BY verdict;
~~~

The result is **3 PASS, 7 FAIL, 7 UNKNOWN, 3 NOT_APPLICABLE**.

- **Case T03** returns FAIL as expected ⇒ **test T03 PASSES**.
- **Case T07** returns UNKNOWN as expected ⇒ **test T07 PASSES**.
- **Case T10** returns NOT_APPLICABLE as expected ⇒ **test T10 PASSES**.
- If all 20 cases return PASS ⇒ **the test suite FAILS** on 17 cases.

Do not plot a chart titled “rule test pass rate = `COUNT(verdict='PASS')/20`.” That measures the **output distribution of the test fixture**, not the correctness of the rule engine.

### 5.3. Code Mutations the Golden Suite Must Catch

| Hypothetical Mutation | Buggy Code | Tests That Must Detect It |
| --- | --- | --- |
| Lower bound | Change `quantity >= 1` to `quantity >= 0` | **T04**. |
| Upper bound | Change `quantity <= 10` to `quantity < 10` | **T02**. |
| Monetary equality | Allow an arbitrary ±1 discrepancy | **T05, T06, T18**. |
| Missing evidence | Use `COALESCE(price,0)` | **T07**. |
| Applicability | Apply rule to CANCELLED as well | **T10**. |
| Currency scope | Drop the VND condition | **T12**. |
| Unknown scope | Default invalid status/currency to PASS/N/A | **T13, T14, T19, T20**. |
| Negative price/amount | Remove domain check | **T15, T16**. |

**Mutation score** can be calculated as:

\[
\text{mutation score}=
\frac{\text{non-equivalent mutants killed by tests}}
     {\text{non-equivalent mutants evaluated}}.
\]

It measures the **sensitivity of the test suite to injected bugs**, not the proportion of valid real-world records. This lesson only describes the mutations; an actual mutation testing tool has not been executed here.

## 6. Evaluating an Independent Operational Data Snapshot

Suppose a source produces **20 observed rows** across two tenants **A/B**, at snapshot `observed-source-v1`, captured at **2026-12-10 09:00+07**. Each row has its own `row_id`, while the **business key** is `(tenant_id,order_id)`.

The fixture intentionally includes:

- **11 PASS** under R-AMOUNT-001:v1.
- **4 FAIL** (2 `AMOUNT_MISMATCH`, 2 `INVALID_DOMAIN`).
- **2 UNKNOWN** (missing quantity or unit price).
- **3 NOT_APPLICABLE** (CANCELLED, PENDING, USD).
- **One key `(A,O001)` appearing in two rows.** Both rows PASS the amount rule, yet still require a uniqueness check.
- One amount mismatch at **R08** is an **order with an approved discount** per synthetic evidence; rule v1 does not model discounts ⇒ the alert may be a **false positive relative to business truth**.

### 6.1. Insert 20 Observed Rows

~~~sql
WITH observed(
    row_id,tenant_id,order_id,order_status,
    currency,quantity,unit_price,reported_amount
) AS (
    VALUES
    ('R01','A','O001','PAID','VND', 1,100000,100000),
    ('R02','A','O002','PAID','VND', 2,150000,300000),
    ('R03','A','O003','PAID','VND', 3, 80000,240000),
    ('R04','A','O004','PAID','VND',10, 10000,100000),
    ('R05','A','O005','PAID','VND', 1,200000,200000),
    ('R06','A','O006','PAID','VND', 2, 50000,100000),
    ('R07','A','O001','PAID','VND', 1,100000,100000),
    ('R08','A','O008','PAID','VND', 2, 60000,119000),
    ('R09','A','O009','PAID','VND', 0,150000,     0),
    ('R10','A','O010','PAID','VND',NULL,200000,200000),
    ('R11','A','O011','CANCELLED','VND',1,30000,99999),
    ('R12','A','O012','PENDING','VND', 1,30000,30000),
    ('R13','B','O013','PAID','VND', 1,180000,180000),
    ('R14','B','O014','PAID','VND', 4,45000,180000),
    ('R15','B','O015','PAID','VND', 2,100000,200000),
    ('R16','B','O016','PAID','VND', 3,70000,210000),
    ('R17','B','O017','PAID','VND', 1,300000,299999),
    ('R18','B','O018','PAID','VND', 2,NULL,240000),
    ('R19','B','O019','PAID','USD', 2,50,100),
    ('R20','B','O020','PAID','VND',11,10000,110000)
)
INSERT INTO rule_inputs (
    population,row_id,tenant_id,order_id,
    order_status,currency,quantity,unit_price,
    reported_amount,received_at
)
SELECT
    'OBSERVED',row_id,tenant_id,order_id,
    order_status,currency,quantity,unit_price,
    reported_amount,
    TIMESTAMPTZ '2026-12-10 08:30+07'
FROM observed;
~~~

Rows `R01` and `R07` share `(tenant_id,order_id)=(A,O001)` but have **different `row_id`s**. Without source event/version evidence, we cannot determine whether this is a benign retry or two duplicate business records emitted by mistake. **Do not delete R07 automatically** just to make metrics look cleaner.

### 6.2. Verdict Distribution on Observed Data

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS observed_rows,
    COUNT(DISTINCT (tenant_id,order_id))
        AS distinct_business_keys,
    COUNT(*) FILTER (WHERE verdict = 'PASS')
        AS pass_rows,
    COUNT(*) FILTER (WHERE verdict = 'FAIL')
        AS fail_rows,
    COUNT(*) FILTER (WHERE verdict = 'UNKNOWN')
        AS unknown_rows,
    COUNT(*) FILTER (WHERE verdict = 'NOT_APPLICABLE')
        AS not_applicable_rows
FROM rule_evaluation
WHERE population = 'OBSERVED'
  AND received_at <= TIMESTAMPTZ '2026-12-10 09:00+07'
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Results:

| Tenant | Physical Rows | Distinct Business Keys | PASS | FAIL | UNKNOWN | NOT_APPLICABLE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **12** | **11** | **7** | **2** | **1** | **2** |
| **B** | **8** | **8** | **4** | **2** | **1** | **1** |
| **Total** | **20** | **19** | **11** | **4** | **2** | **3** |

This is the **result of applying the rule to synthetic real-world data**, not a test success rate. Because the same business key `A/O001` has two PASS rows, counting by **physical rows** differs from counting by **distinct business orders**; always state the grain.

### 6.3. Inspecting Violation Categories

~~~sql
SELECT
    row_id,tenant_id,order_id,order_status,currency,
    quantity,unit_price,reported_amount,
    verdict,reason_code,rule_version
FROM rule_evaluation
WHERE population = 'OBSERVED'
  AND verdict <> 'PASS'
ORDER BY row_id;

SELECT
    reason_code,
    COUNT(*) AS rows_with_this_reason
FROM rule_evaluation
WHERE population = 'OBSERVED'
GROUP BY reason_code
ORDER BY reason_code;
~~~

Key results:

| Reason | Rows | Count |
| --- | --- | ---: |
| `PASS_RULE` | R01–R07, R13–R16 | **11** |
| `AMOUNT_MISMATCH` | R08, R17 | **2** |
| `INVALID_DOMAIN` | R09, R20 | **2** |
| `MISSING_EVIDENCE` | R10, R18 | **2** |
| `OUT_OF_SCOPE_STATUS` | R11, R12 | **2** |
| `OUT_OF_SCOPE_CURRENCY` | R19 | **1** |

R08 has `2×60.000=120.000` while reported is `119.000`. Rule **v1 does not account for discounts**, so it flags `AMOUNT_MISMATCH` accurately per v1. Whether the business considers that record valid **cannot be concluded from SQL alone**; evidence on discounts, taxes, surcharges, or effective prices is required.

### 6.4. Calculating Exact Denominators

Across the 20 operational rows:

- **In scope** per PAID/VND criteria: **17**.
- **Evaluable** as PASS or FAIL: **15**.
- **Missing evidence within scope:** **2**.
- **Outside policy scope:** **3**.
- **PASS among evaluable rows:** `11/15 ≈ 73.33%`.
- **FAIL among evaluable rows:** `4/15 ≈ 26.67%`.
- **Evaluation coverage within scope:** `15/17 ≈ 88.24%`.
- **UNKNOWN within scope:** `2/17 ≈ 11.76%`.
- **Policy scope coverage on physical rows:** `17/20 = 85%`.
- **Rule FAIL across all in-scope rows:** `4/17 ≈ 23.53%`, a different denominator.

\[
\text{pass\_rate\_evaluable}
=\frac{11}{11+4}=\frac{11}{15},
\]

\[
\text{evaluation\_coverage\_in\_scope}
=\frac{11+4}{11+4+2}=\frac{15}{17}.
\]

Both rates must **be reported together**. If only `73.33%` is displayed while hiding the two UNKNOWN records, readers may assume 100% of the applicable population was measured.

~~~sql
WITH m AS (
    SELECT
        COUNT(*) AS observed_rows,
        COUNT(*) FILTER (
            WHERE order_status='PAID' AND currency='VND'
        ) AS in_scope_rows,
        COUNT(*) FILTER (WHERE verdict='PASS')
            AS pass_rows,
        COUNT(*) FILTER (WHERE verdict='FAIL')
            AS fail_rows,
        COUNT(*) FILTER (WHERE verdict='UNKNOWN')
            AS unknown_rows,
        COUNT(*) FILTER (
            WHERE verdict='NOT_APPLICABLE'
        ) AS out_of_scope_rows
    FROM rule_evaluation
    WHERE population='OBSERVED'
)
SELECT
    *,
    ROUND(
        100.0 * pass_rows
        / NULLIF(pass_rows+fail_rows,0),2
    ) AS pass_rate_on_evaluable_pct,
    ROUND(
        100.0 * fail_rows
        / NULLIF(pass_rows+fail_rows,0),2
    ) AS fail_rate_on_evaluable_pct,
    ROUND(
        100.0 * (pass_rows+fail_rows)
        / NULLIF(in_scope_rows,0),2
    ) AS evaluation_coverage_pct,
    ROUND(
        100.0 * unknown_rows
        / NULLIF(in_scope_rows,0),2
    ) AS unknown_rate_in_scope_pct,
    ROUND(
        100.0 * in_scope_rows
        / NULLIF(observed_rows,0),2
    ) AS rule_scope_coverage_pct
FROM m;
~~~

**Important:** if a record has `UNKNOWN_SCOPE` due to an unclear status/currency, do not classify it as **known out-of-scope** to artificially inflate coverage. Report `scope_unknown_count` separately and keep the gate on HOLD for the unresolved population.

## 7. A Passing Rule Does Not Prove Whole-Record Quality

Rule R-AMOUNT-001 checks domains and the amount formula at **row grain**. It **does not check uniqueness of `(tenant_id,order_id)`**.

### 7.1. Detecting Duplicate Business Keys

~~~sql
SELECT
    tenant_id,order_id,
    COUNT(*) AS physical_rows,
    STRING_AGG(row_id,', ' ORDER BY row_id)
        AS source_row_ids
FROM rule_evaluation
WHERE population='OBSERVED'
GROUP BY tenant_id,order_id
HAVING COUNT(*)>1
ORDER BY tenant_id,order_id;
~~~

Result: **A/O001 has 2 physical rows, R01 and R07**, representing **1 duplicate business-key group, 2 affected occurrences, and 1 excess occurrence**.

Both rows **PASS R-AMOUNT-001**. Therefore, all of the following can be true simultaneously:

- **Amount-rule PASS** on each individual row.
- **Business-key uniqueness FAIL** across the row set.
- **Source completeness uncertain** without a manifest or source IDs.
- **Raw total amount double-counted** if both R01 and R07 are summed as two independent orders.
- **Accuracy unverified** because it has not been reconciled against an authoritative source.

**Do not drop R07 using `ROW_NUMBER()=1` before confirming it is a technical retry**; if the two rows represent distinct business orders accidentally assigned the same ID, deleting one will mask an identity bug.

### 7.2. Rules Are Needed at Multiple Grains

| Grain | Example Rule | What It Measures |
| --- | --- | --- |
| **Field** | Customer ID is not blank | Field-level completeness. |
| **Row** | Quantity is within 1..10 | Validity. |
| **Row** | Amount = qty×price per contract | Arithmetic consistency. |
| **Business key** | (tenant,order_id) unique at snapshot | Uniqueness. |
| **Relation** | order.customer_id points to an active customer | Referential consistency. |
| **Dataset** | Order count matches source manifest | Completeness/source coverage. |
| **Temporal** | Data available before deadline | Timeliness. |
| **External truth** | Amount on receipt/contract matches | Accuracy against authority. |

Do not treat a single rule's `PASS` as a label meaning “row verified good in all six quality dimensions.” You need a **quality profile across dimensions, scope, confidence, and hard gates**, not a single average score that hides critical defects.

### 7.3. Duplicates Can Distort Rates

The fixture counts PASS at **physical row** grain: **11/15** evaluable. If R07 is removed after authority confirms it is a retry, physical rows drop to 19 and evaluable PASS rows drop from 11 to **10**; the rate becomes **10/14 ≈ 71.43%**. This does not mean the rule implementation worsened: **the population/grain changed**.

Therefore, when comparing before/after remediation, record:

- Raw vs. canonical grain.
- Dedup key/source version.
- Number of rows removed and the authoritative reason.
- Before/after denominators.
- As-of/source snapshot and rule version.

## 8. Real-World Evaluation Requires Independent Verification Sources

### 8.1. An Alert Can Be Code-Correct Yet Misaligned with Business Goals

Suppose a reviewer finds evidence that R08 received a **valid 1,000 VND discount**, making the `119.000` total accurate per the approved order:

\[
2\times 60.000-1.000=119.000.
\]

Rule v1 only uses `qty×unit_price` and lacks an approved discount field; hence R08 is flagged even though **the business record is valid**. This is a **false alarm relative to the goal of “detecting invalid business orders”**, not evidence that the v1 SQL implementation is buggy.

The remaining three FAIL rows—R09, R17, and R20—in the fixture are **confirmed as true errors** by the synthetic reviewer.

### 8.2. Synthetic Reviewer Labels and Usage Limits

~~~sql
CREATE TEMP TABLE adjudicated_fail_labels (
    row_id text PRIMARY KEY,
    business_truth text NOT NULL CHECK (
        business_truth IN (
            'BUSINESS_VALID','BUSINESS_INVALID'
        )
    ),
    evidence_ref text NOT NULL,
    review_version text NOT NULL
);

INSERT INTO adjudicated_fail_labels VALUES
    ('R08','BUSINESS_VALID',
     'approved-discount-1000-v1','review-001'),
    ('R09','BUSINESS_INVALID',
     'quantity-zero-confirmed','review-001'),
    ('R17','BUSINESS_INVALID',
     'source-amount-verified-mismatch','review-001'),
    ('R20','BUSINESS_INVALID',
     'quantity-domain-confirmed','review-001');
~~~

These labels are **synthetic for this lesson**, not verified truth about any real order. In production, you need independent reviewers/sources, disagreement resolution rules, and an audit trail. Never generate labels using the same code being evaluated.

~~~sql
SELECT
    COUNT(*) AS reviewed_alerts,
    COUNT(*) FILTER (
        WHERE a.business_truth='BUSINESS_INVALID'
    ) AS confirmed_invalid_alerts,
    COUNT(*) FILTER (
        WHERE a.business_truth='BUSINESS_VALID'
    ) AS false_alarms_vs_business_truth,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE a.business_truth='BUSINESS_INVALID'
        ) / NULLIF(COUNT(*),0),2
    ) AS precision_among_reviewed_fail_alerts_pct
FROM adjudicated_fail_labels a
JOIN rule_evaluation r
  ON r.population='OBSERVED'
 AND r.row_id=a.row_id
WHERE r.verdict='FAIL';
~~~

Results for the **four synthetically labeled alerts**:

- **3 confirmed invalid**.
- **1 false alarm** relative to business truth.
- **Precision among the four reviewed alerts = 3/4 = 75%**.

**Do not infer recall from four FAIL labels**, because PASS, UNKNOWN, and NOT_APPLICABLE rows have not been inspected for missed business-invalid records. Nor can precision across all months/tenants be inferred from four rows if the sample is not representative.

### 8.3. Confusion Matrix Requires Defining the Positive Class

With **positive = “record is truly invalid per business truth”**:

| | Reviewer: Business Invalid | Reviewer: Business Valid |
| --- | --- | --- |
| **Rule reports FAIL** | True positive (TP) | False positive (FP) |
| **Rule does not report FAIL** | False negative (FN) | True negative (TN) |

Only compute these metrics when reliable labels exist and handling of UNKNOWN/N/A is defined:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}.
\]

**Do not assign all UNKNOWNs to TN**, nor treat all NOT_APPLICABLE records as business-valid. To measure end-to-end recall, build an **independent audit sample covering both alerts and non-alerts**, including out-of-scope groups when business objectives require it.

### 8.4. Right Conclusion After Reviewer Evaluation

The v1 test suite **can still PASS 20/20** because the rule engine faithfully implements the v1 specification. However, real-world data review provides evidence that **the v1 specification lacks a model for valid discounts**. The proper actions are:

1. Review the rule contract with finance and the data owner.
2. Identify the source and version of `approved_discount` and other adjustments.
3. Propose `R-AMOUNT-001:v2` with the appropriate effective formula.
4. Add **golden cases for valid discounts, discounts lacking authority, and price/tax/rounding boundaries**.
5. Run v1 and v2 side-by-side on a controlled snapshot.
6. Compare **verdict changes**, false alarms, unknown rates, and customer impact.
7. Approve rollout, preserve v1 results, and publish corrected evaluations if needed.

**Do not alter R08's data to 120.000 just to make it PASS**: when a discount is valid, changing the amount to gross destroys accuracy.

## 9. Coverage Testing and Unseen Counterexamples

### 9.1. A 20/20 Test Suite Still Has Blind Spots

The golden suite illustrates v1 logic but does not test every scenario:

- `unit_price` with decimals/minor units, overflow/precision/rounding.
- Discounts, taxes, fees, refunds, or returns.
- Statuses added post-deployment (e.g., `PARTIALLY_PAID`).
- Source currency inconsistent with stored monetary units.
- Late/upsert CDC causing an order to appear in multiple versions.
- Missing customer/foreign key while amount still matches.
- Duplicate event IDs or tenant-scoped business keys.
- Price lists effective as-of a point in time.
- Unfinalized source partitions.
- Schema drift where a parser returns strings instead of numerics.
- Zero price permitted in promotional giveaways.
- Whether the quantity 1..10 policy applies to wholesale channels.
- A record with multiple rule violations where priority masks the secondary error.
- Discrepancies between Java `BigDecimal` and SQL `numeric` due to rounding.
- Deployments using different timezones or different reference snapshots.

**High test coverage does not automatically prove all business use cases are modeled.** Use production incidents, sampling, and data profiling to continuously expand the casebook.

### 9.2. Boundary-Value and Equivalence-Class Testing

For quantity 1..10:

- **Inside lower bound:** 1.
- **Outside lower bound:** 0.
- **Inside upper bound:** 10.
- **Outside upper bound:** 11.
- **Missing:** NULL.
- **Malformed:** string `"two"` if the raw schema permits strings before parsing.
- **Extreme:** max integer or large negative value, per parser/domain contract.

For amount:

- Exact match.
- Expected minus **1 VND**.
- Expected plus **1 VND**.
- NULL.
- Negative.
- Zero (allowed or disallowed depending on quantity/price).
- Rounding/tax/discount per rule version.
- Unit mismatch (VND, USD, minor units).
- Overflow or differing scales across systems.

### 9.3. Metamorphic Tests

When an oracle is unavailable for every input, you can verify **relationships** between input variants:

**Relation A – Scaling quantity within domain:** If a record PASSES with `qty=2, unit=50.000, amount=100.000`, increasing qty to 3 and updating amount to 150.000 ⇒ must still PASS under v1.

**Relation B – Small perturbation error:** Starting from a PASS record, increment reported amount by 1 ⇒ must FAIL/AMOUNT_MISMATCH.

**Relation C – Status change:** Switching from PAID to CANCELLED ⇒ the amount rule does not apply (keeping contract unchanged); do not interpret that as “amount corrected.”

**Relation D – Currency change:** Switching to USD ⇒ the v1 VND rule does not apply; this does **not** verify correct currency conversion.

**Relation E – Adding an exact retry:** At physical row grain, row count increases; per-row verdicts stay the same, though **business-key uniqueness/aggregates** must be checked separately. Never use this relation to conclude all duplicates are valid.

**Relation F – Changing tenant in an equivalent namespace:** When policies are identical and no tenant-specific reference is used, the amount verdict remains unchanged. If policies vary by tenant/channel, tests must use the right version.

Metamorphic tests uncover many implementation bugs, yet **do not replace golden specifications or ground-truth evaluation**.

## 10. Java 17: One Evaluator, Two Call Sites

The Java example below uses **Java 17, `BigDecimal`, `record`, and `EnumMap`** with no framework dependencies. The same `evaluate` function is invoked for:

- **Golden cases:** verifying verdict/reason against predefined expectations.
- **Observed rows:** counting verdicts across the population and detecting duplicate business keys.

This is a **pure data-processing** example; it does not read a database or verify reviewer labels.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class RuleTestingVsObservedQuality {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    enum Reason {
        PASS_RULE,
        INVALID_DOMAIN,
        AMOUNT_MISMATCH,
        MISSING_EVIDENCE,
        UNKNOWN_SCOPE,
        OUT_OF_SCOPE_STATUS,
        OUT_OF_SCOPE_CURRENCY
    }

    record Input(
        String status,
        String currency,
        Integer quantity,
        BigDecimal unitPrice,
        BigDecimal reportedAmount
    ) {}

    record Decision(Verdict verdict, Reason reason) {}

    record Golden(
        String caseId,
        Input input,
        Verdict expectedVerdict,
        Reason expectedReason
    ) {}

    record Observed(
        String rowId,
        String tenant,
        String businessOrderId,
        Input input
    ) {}

    static Input input(
        String status, String currency, Integer quantity,
        Long unitPrice, Long reportedAmount
    ) {
        return new Input(
            status, currency, quantity,
            unitPrice == null
                ? null : BigDecimal.valueOf(unitPrice),
            reportedAmount == null
                ? null : BigDecimal.valueOf(reportedAmount)
        );
    }

    static Decision evaluate(Input i) {
        if (i == null
                || i.status() == null
                || !Set.of("PAID","PENDING","CANCELLED")
                    .contains(i.status())) {
            return new Decision(
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE
            );
        }
        if (!"PAID".equals(i.status())) {
            return new Decision(
                Verdict.NOT_APPLICABLE,
                Reason.OUT_OF_SCOPE_STATUS
            );
        }
        if (i.currency() == null
                || !Set.of("VND","USD").contains(i.currency())) {
            return new Decision(
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE
            );
        }
        if (!"VND".equals(i.currency())) {
            return new Decision(
                Verdict.NOT_APPLICABLE,
                Reason.OUT_OF_SCOPE_CURRENCY
            );
        }
        if (i.quantity() == null
                || i.unitPrice() == null
                || i.reportedAmount() == null) {
            return new Decision(
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE
            );
        }
        if (i.quantity() < 1 || i.quantity() > 10
                || i.unitPrice().signum() <= 0
                || i.reportedAmount().signum() < 0) {
            return new Decision(
                Verdict.FAIL,Reason.INVALID_DOMAIN
            );
        }
        BigDecimal calculated = i.unitPrice().multiply(
            BigDecimal.valueOf(i.quantity())
        );
        if (calculated.compareTo(i.reportedAmount()) != 0) {
            return new Decision(
                Verdict.FAIL,Reason.AMOUNT_MISMATCH
            );
        }
        return new Decision(Verdict.PASS,Reason.PASS_RULE);
    }

    static List<Golden> goldenCases() {
        return List.of(
            new Golden("T01",input("PAID","VND",1,100000L,100000L),
                Verdict.PASS,Reason.PASS_RULE),
            new Golden("T02",input("PAID","VND",10,25000L,250000L),
                Verdict.PASS,Reason.PASS_RULE),
            new Golden("T03",input("PAID","VND",11,10000L,110000L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T04",input("PAID","VND",0,100000L,0L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T05",input("PAID","VND",2,100000L,199999L),
                Verdict.FAIL,Reason.AMOUNT_MISMATCH),
            new Golden("T06",input("PAID","VND",2,100000L,200001L),
                Verdict.FAIL,Reason.AMOUNT_MISMATCH),
            new Golden("T07",input("PAID","VND",2,null,200000L),
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE),
            new Golden("T08",input("PAID","VND",null,100000L,200000L),
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE),
            new Golden("T09",input("PAID","VND",2,100000L,null),
                Verdict.UNKNOWN,Reason.MISSING_EVIDENCE),
            new Golden("T10",input("CANCELLED","VND",2,100000L,199999L),
                Verdict.NOT_APPLICABLE,Reason.OUT_OF_SCOPE_STATUS),
            new Golden("T11",input("PENDING","VND",2,100000L,200000L),
                Verdict.NOT_APPLICABLE,Reason.OUT_OF_SCOPE_STATUS),
            new Golden("T12",input("PAID","USD",2,50L,100L),
                Verdict.NOT_APPLICABLE,Reason.OUT_OF_SCOPE_CURRENCY),
            new Golden("T13",input("PAID",null,2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE),
            new Golden("T14",input(null,"VND",2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE),
            new Golden("T15",input("PAID","VND",1,0L,0L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T16",input("PAID","VND",1,100000L,-1L),
                Verdict.FAIL,Reason.INVALID_DOMAIN),
            new Golden("T17",input("PAID","VND",3,70000L,210000L),
                Verdict.PASS,Reason.PASS_RULE),
            new Golden("T18",input("PAID","VND",3,70000L,210001L),
                Verdict.FAIL,Reason.AMOUNT_MISMATCH),
            new Golden("T19",input("PAI D","VND",2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE),
            new Golden("T20",input("PAID","VN D",2,100000L,200000L),
                Verdict.UNKNOWN,Reason.UNKNOWN_SCOPE)
        );
    }

    static List<Observed> observedRows() {
        return List.of(
            new Observed("R01","A","O001",
                input("PAID","VND",1,100000L,100000L)),
            new Observed("R02","A","O002",
                input("PAID","VND",2,150000L,300000L)),
            new Observed("R03","A","O003",
                input("PAID","VND",3,80000L,240000L)),
            new Observed("R04","A","O004",
                input("PAID","VND",10,10000L,100000L)),
            new Observed("R05","A","O005",
                input("PAID","VND",1,200000L,200000L)),
            new Observed("R06","A","O006",
                input("PAID","VND",2,50000L,100000L)),
            new Observed("R07","A","O001",
                input("PAID","VND",1,100000L,100000L)),
            new Observed("R08","A","O008",
                input("PAID","VND",2,60000L,119000L)),
            new Observed("R09","A","O009",
                input("PAID","VND",0,150000L,0L)),
            new Observed("R10","A","O010",
                input("PAID","VND",null,200000L,200000L)),
            new Observed("R11","A","O011",
                input("CANCELLED","VND",1,30000L,99999L)),
            new Observed("R12","A","O012",
                input("PENDING","VND",1,30000L,30000L)),
            new Observed("R13","B","O013",
                input("PAID","VND",1,180000L,180000L)),
            new Observed("R14","B","O014",
                input("PAID","VND",4,45000L,180000L)),
            new Observed("R15","B","O015",
                input("PAID","VND",2,100000L,200000L)),
            new Observed("R16","B","O016",
                input("PAID","VND",3,70000L,210000L)),
            new Observed("R17","B","O017",
                input("PAID","VND",1,300000L,299999L)),
            new Observed("R18","B","O018",
                input("PAID","VND",2,null,240000L)),
            new Observed("R19","B","O019",
                input("PAID","USD",2,50L,100L)),
            new Observed("R20","B","O020",
                input("PAID","VND",11,10000L,110000L))
        );
    }

    public static void main(String[] args) {
        List<Golden> cases = goldenCases();
        int matched = 0;
        List<String> brokenCases = new ArrayList<>();

        for (Golden g : cases) {
            Decision actual = evaluate(g.input());
            if (actual.verdict() == g.expectedVerdict()
                    && actual.reason() == g.expectedReason()) {
                matched++;
            } else {
                brokenCases.add(g.caseId());
            }
        }
        System.out.println("GOLDEN_CASES=" + cases.size());
        System.out.println("GOLDEN_MATCHED=" + matched);
        System.out.println("GOLDEN_MISMATCH_IDS=" + brokenCases);
        // GOLDEN_CASES=20; GOLDEN_MATCHED=20; [].

        List<Observed> sample = observedRows();
        Map<Verdict,Integer> verdictCounts =
            new EnumMap<>(Verdict.class);
        Map<String,Integer> businessKeyCounts =
            new HashMap<>();

        for (Observed row : sample) {
            Verdict verdict = evaluate(row.input()).verdict();
            verdictCounts.merge(verdict,1,Integer::sum);
            String key = row.tenant() + "|" + row.businessOrderId();
            businessKeyCounts.merge(key,1,Integer::sum);
        }

        long duplicateGroups = businessKeyCounts.values()
            .stream().filter(count -> count > 1).count();

        System.out.println("OBSERVED_ROWS=" + sample.size());
        System.out.println("OBSERVED_VERDICTS=" + verdictCounts);
        System.out.println("DISTINCT_BUSINESS_KEYS="
            + businessKeyCounts.size());
        System.out.println("DUPLICATE_BUSINESS_KEY_GROUPS="
            + duplicateGroups);
        // OBSERVED_ROWS=20
        // {PASS=11, FAIL=4, UNKNOWN=2, NOT_APPLICABLE=3}
        // DISTINCT_BUSINESS_KEYS=19
        // DUPLICATE_BUSINESS_KEY_GROUPS=1

        if (matched != cases.size()
                || verdictCounts.getOrDefault(Verdict.PASS,0) != 11
                || verdictCounts.getOrDefault(Verdict.FAIL,0) != 4
                || verdictCounts.getOrDefault(Verdict.UNKNOWN,0) != 2
                || verdictCounts.getOrDefault(
                    Verdict.NOT_APPLICABLE,0) != 3
                || businessKeyCounts.size() != 19
                || duplicateGroups != 1) {
            throw new AssertionError(
                "RULE_TEST_OR_OBSERVED_PROFILE_MISMATCH"
            );
        }
    }
}
~~~

### 10.1. Interpreting the Java Output

- `GOLDEN_MATCHED=20` only states that **the `evaluate` function matches the 20 provided expected decisions**.
- `OBSERVED_VERDICTS` is the **verdict distribution across the 20 synthetic rows**, not test case results.
- `DUPLICATE_BUSINESS_KEY_GROUPS=1` reveals another quality dimension **not covered inside `evaluate`**.
- The function uses `BigDecimal.compareTo` instead of floating-point operators to avoid false mismatches caused by binary precision.
- The Java snippet does not read manifests, DB transactions, source event versions, reviewer evidence, or external truth. Production must add these layers.

### 10.2. Do Not Use the Same Code as Both Rule and Oracle

A common mistake in Java tests:

~~~java
// Wrong: expected is produced by the very function under test.
Decision expected = evaluate(input);
Decision actual = evaluate(input);
if (!expected.equals(actual)) {
    throw new AssertionError("Never reached");
}
~~~

This example **does not test logic**: a broken function simply compares itself against itself. In the main Java code, `Golden` carries expectations **defined independently** before calling `evaluate`. That is the difference between a meaningful assertion and a tautology.

## 11. Testing Other Quality Dimensions Absent from the Amount Rule

**DATA_QUALITY** evaluates six dimensions, not just formatting validity. Here is how **rule testing** differs from **actual evaluation** for each dimension:

| Dimension | Golden Rule Test | Production Data Evaluation |
| --- | --- | --- |
| **Completeness** | Required fields: populated, NULL, blank, conditional fields. | Missing rate by tenant/status/partition, manifest expected vs. received. |
| **Validity** | Values inside/outside enum, bounds, data types, timezones. | Out-of-domain record rate, schema drift, invalid inputs over time. |
| **Accuracy** | Synthetic data with **known truth/reference** to test reconciliation logic. | Real sampling, reconciling receipts/master data, measuring false positives/negatives. |
| **Consistency** | Conflicting sources, differing version orders, formula mismatches. | Cross-system/cross-field reconciliation, source-of-truth, version/as-of. |
| **Uniqueness** | Duplicate pairs within the same namespace and valid cross-tenant non-duplicates. | Duplicate business key rate and groups with conflicting payloads. |
| **Timeliness** | Cases before/at/after deadline, event vs. ingestion time. | SLA breaches, p95 lag, late-recovered counts, unfinalized windows. |

**A 100% passing suite for an amount rule cannot be called 100% coverage of all six DQ dimensions.** And a dataset with zero amount mismatches cannot be called “100% accurate” without a ground-truth source.

### 11.1. Rules for Verifying Transformation Correctness

Consider a `JOIN` that enriches orders with product names:

- **Rule test:** construct products with 0, 1, and 2 matches; verify the engine handles missing and duplicate references properly.
- **Actual evaluation:** measure in real data how many orders lack a reference, match multiple rows, and how many rows multiply post-join.
- **Business evidence:** if a product legitimately has two locale labels, joining to 2 rows may be valid at `product×locale` grain, yet wrong if downstream treats each row as an independent order.

Similarly, **batch tests** use raw→canonical fixtures to verify invariants; **batch evaluation** uses the source manifest and real outputs to reconcile counts and values.

## 12. Do Not Let the Test Suite Be Fooled by “Too-Clean” Data

### 12.1. Designing a Purposeful Coverage Matrix

A solid rule checklist spans these axes:

- **Scope:** tenants A/B, statuses PAID/PENDING/CANCELLED, VND/USD, NULL/unknown.
- **Values:** normal, boundary, just-outside, extreme, missing, invalid representation.
- **Sources:** new/legacy sources, CDC versions, retries, duplicate keys.
- **Time:** on-time, late, clock skew, reference effective time.
- **Relationships:** foreign key present/absent/multiple matches.
- **Outcomes:** PASS, FAIL per reason, UNKNOWN, NOT_APPLICABLE.
- **Implementations:** SQL vs. Java, local vs. production DB, schema versions.
- **Operations:** retry idempotency, quarantine, publish gate, audit.

You do not need the full Cartesian product of all axes if combinations explode; use **pairwise testing, risk-based prioritization, and property-based generation**. Critical combinations still require explicit cases with golden expectations.

### 12.2. Testing False Negatives Is Harder Than Testing Error Detection

If you only construct known-bad cases and verify the rule catches them, you measure your ability **not to miss certain known bugs**, without knowing whether **false alarms** occur on legitimate exceptions.

Therefore, include:

- **Valid-but-unusual cases:** orders with approved discounts, zero prices allowed under promotional campaigns if permitted by contract, valid cross-tenant ID reuse.
- **Invalid-but-plausible cases:** arithmetic matches but source price is wrong, two source IDs for one order, wrong currency mapping.
- **Insufficient-evidence cases:** master source temporarily unavailable, missing manifest, parent reference unfinalized.
- **Non-applicable cases:** unfinalized status, out-of-scope product, rule applied to the wrong population.

A test suite containing only invalid cases can make an implementation **FAIL everything** and still look good on negative tests.

### 12.3. Versioning Is Part of the Test Contract

When upgrading to `R-AMOUNT-001:v2` to support approved discounts:

- Add the discount source field and authority.
- Define effective dates by date/tenant/channel.
- Lock down rounding and monetary units.
- Update the **approved** golden cases accordingly.
- Retain the v1 regression suite for snapshots requiring historical reproducibility.
- Compare v1/v2 verdicts on the same population/as-of.
- Do not interpret FAIL rate changes caused by a rule version change as data naturally improving.
- Record owner, approval, rule hash, deployment, and rollback plan.

**Before/after comparison reports must hold either the data or the rule version fixed**, or explicitly separate data drift from rule drift.

## 13. CI/CD Gate for Logic and Production Gate for Data

A mature system operates **two distinct gates**.

### 13.1. Rule Release Gate (CI)

**Inputs:** source code, rule spec, versioned test cases, expected verdicts, schema/reference fixtures.

**Example PASS criteria:**

1. Rule spec defines owner, grain, scope, and status semantics.
2. All critical golden cases match.
3. No expected case IDs are dropped, and no expectations are auto-generated from output.
4. NULL, boundary, N/A, and invalid enum tests pass.
5. SQL/Java parity tests are consistent.
6. Property/metamorphic checks and mutation thresholds meet policy.
7. Integration tests against the engine/sink schema version pass.
8. Old→new rule impact analysis has been reviewed.
9. Canary/shadow metrics stay within agreed limits.
10. Release version and rollback artifacts are stored.

### 13.2. Data Publication Gate (Runtime)

**Inputs:** source snapshot/manifest, event IDs/keys, results, rule version, customer/reference evidence, actual quality metrics.

**Example PASS criteria:**

1. Source is finalized and meets manifest completeness.
2. No critical duplicate keys or unexplained data loss.
3. Mandatory rules executed across the required scope.
4. Critical UNKNOWNs are within tolerance or resolved.
5. Zero critical FAILs in the published dataset.
6. Accepted/quarantine/hold preserve keys and values at grain.
7. Timeliness/SLA is measured and never erased by late recovery.
8. Source/reference/rule versions align as-of.
9. Any partial publish has **approval + missing-data metadata**.
10. Downstream receives the right snapshot/revision with an audit trail.

A batch can have **CI rule gate PASS** and **data publication gate BLOCK** because real data has numerous errors. Conversely, publication might appear to PASS on a clean snapshot while the **CI gate FAILS** because a new rule breaks `quantity=0`; **never ship a buggy rule** just because the current operational sample contains no zeros.

### 13.3. Decision Table

| Rule Test Gate | Data Gate | Meaning | Action |
| --- | --- | --- | --- |
| PASS | PASS | Rule is tested and dataset passes policy. | Publish with version and audit. |
| PASS | HOLD/BLOCK | Logic has passing proof, but real data has errors or missing source. | Quarantine/fix source, review business rule. |
| FAIL | Current PASS | Existing data did not trigger the buggy code path. | **Do not** ignore CI failure; block rule rollout. |
| FAIL | FAIL | Both logic and data risks exist. | Analyze independently; do not rely on the new rule's metrics to judge data quality. |
| UNKNOWN (missing tests) | Observed PASS | Rule correctness is unproven. | Add tests/QA; do not declare safety. |

If a deployed rule is later found to FAIL tests, **re-evaluate** current data outcomes; do not assume prior labels are sufficient to certify every PASS/FAIL record.

## 14. Production Monitoring: Detecting Drift and Specification Gaps

Metrics should be tagged with **dataset, source, tenant, business_date, as_of, rule_id/version, source_snapshot, grain, and denominator**.

| Metric | Meaning |
| --- | --- |
| `golden_test_case_count/matched` | Coverage and oracle match rate of the rule build. |
| `golden_failure_by_reason` | Implementation behaviors no longer meeting the contract. |
| `mutation_score` | Test suite sensitivity to non-equivalent mutations. |
| `observed_row_count` | Physical source rows in scope. |
| `observed_distinct_business_keys` | Distinct business keys. |
| `rule_in_scope_count` | Rows within the defined scope. |
| `rule_pass/fail/unknown/not_applicable` | Verdict counts, never collapsed into one boolean. |
| `evaluation_coverage` | (PASS+FAIL) / in-scope when scope is known. |
| `reason_code_share` | Distribution of FAIL/UNKNOWN causes. |
| `duplicate_business_key_groups` | Count of duplicate key groups, independent of the amount rule. |
| `source_manifest_expected_vs_received` | Source completeness by partition. |
| `reviewed_alert_precision` | TP / (TP+FP) on a labeled sample. |
| `nonalert_audit_failure_rate` | Defect rate in an audit sample of non-alerted records. |
| `review_disagreement_rate` | Quality of the labeling process. |
| `rule_version_disagreement_rate` | Verdict disagreement rate between v1 and v2 on the same snapshot. |
| `unknown_evidence_age` | Age of records lacking sufficient evidence. |
| `quarantine_backlog_age` | Time defective records wait for remediation. |
| `late_recovered_count` | Records arriving after SLA. |
| `source_schema_drift` | Unexpected statuses, currencies, or mappings. |
| `rule_execution_failure` | Rule failed to run or timed out; cannot be treated as PASS. |
| `publish_gate` | PASS, PARTIAL, HOLD, or BLOCK. |

### 14.1. Beware of Sample Bias and Quality Drift

If today brings many wholesale orders while the rule was designed for retail quantities `1..10`, rising `INVALID_DOMAIN` errors do not necessarily mean system quality degraded. It may be a **composition shift** or **incorrect policy scope**. To diagnose:

- Segment by tenant, source, channel, currency, and product type.
- Compare rates across the **same eligible population**.
- Hold rule version and as-of constant when evaluating data changes.
- Monitor sample sizes, comparable periods, and seasonality.
- Inspect **sample findings** with evidence, not just charts.
- Check for new schemas and the `UNKNOWN_SCOPE` rate.
- Check reviewer false alarm rate, not just FAIL rate.

A threshold like `FAIL>5%` may not suit every source; critical payment data may need to block on **a single verified error**, whereas statistical drift alerts require minimum sample sizes and baselines.

### 14.2. Sample Monitoring Summary

~~~text
DATA_QUALITY / RULE_TESTING_VS_DATA_EVALUATION
dataset=orders_demo
rule_id=R-AMOUNT-001
rule_version=v1
golden_spec_version=R-AMOUNT-001:v1
rule_test_cases=20
rule_test_cases_matched=20
rule_test_gate=PASS
observed_snapshot=observed-source-v1
observed_as_of=2026-12-10T09:00:00+07:00
observed_grain=physical_source_row
observed_rows=20
distinct_business_keys=19
duplicate_business_key_groups=1
known_in_scope_rows=17
evaluated_rows=15
pass_rows=11
fail_rows=4
unknown_rows=2
not_applicable_rows=3
pass_rate_evaluable=73.33%
evaluation_coverage_in_scope=88.24%
reviewed_fail_alerts=4
confirmed_invalid_alerts=3
false_alarms_vs_business_truth=1
alert_precision_reviewed=75.00%
rule_release_gate=PASS
data_publish_gate=HOLD
data_publish_reason=DUPLICATE_KEY_AND_INVALID_OR_UNKNOWN_ROWS
~~~

These numbers are **synthetic fixtures**. `rule_release_gate=PASS` does not turn `data_publish_gate` into PASS; nor can rule recall be inferred from four reviewer labels.

## 15. Real-World Incidents: Is the Bug in Code, Contract, or Data?

### 15.1. Scenario A: Golden T04 Starts Returning PASS

**Symptom:** after a deploy, `quantity=0` passes in tests. This is a **rule implementation/regression** issue.

**Remediation:**

1. Halt rollout of the faulty rule version.
2. Identify the commit/rule hash and SQL/Java environment.
3. Check whether the boundary `quantity >= 1` was altered to `>= 0`.
4. Re-run the golden suite and mutation/property tests.
5. Identify production snapshots evaluated by the faulty rule.
6. Re-evaluate affected snapshots under the corrected version.
7. Send auditable corrected results downstream.
8. Add the incident to permanent regression cases.

Never handle this by editing every `quantity=0` record in the source to `1` to mask an implementation bug.

### 15.2. Scenario B: 20/20 Tests Pass, Yet Production FAIL Rate Spikes

**Symptom:** many wholesale orders with `quantity>10` are failing.

Possible causes:

- Producer is generating incorrect quantities.
- Rule v1 is only valid for retail but lacks a channel filter.
- A new source records quantity by pack size rather than unit.
- Mapping changed units of measure.
- Genuine anomalous data caused by a pipeline bug.

**Remediation:**

1. Compare populations by channel/source/tenant under the same rule version.
2. Inspect raw samples and authoritative sources.
3. Check policy effective dates and units of measure.
4. Review widening scope and creating a dedicated rule for wholesale.
5. Never silently raise the hard limit just to lower the FAIL rate.
6. Add golden cases for the new domain prior to rollout.
7. Re-evaluate data after the change with snapshot/correction versioning.

### 15.3. Scenario C: 100% Quality Because There Is No Data

If a production table is empty, `COUNT(PASS)/NULLIF(COUNT(*),0)` returns `NULL`, **not 100%**. If a job skipped executing a rule due to timeout, never default every record to PASS.

Distinguish clearly:

- `NO_DATA` when source expected=0 with supporting evidence.
- `SOURCE_MISSING` if expected>0 but received=0.
- `RULE_NOT_EXECUTED` if data exists but the evaluator did not run.
- `UNKNOWN_EVIDENCE` if reference/manifest is missing.
- `PASS` only when a rule executed with sufficient evidence on the proper population.

### 15.4. Scenario D: Reviewer Concludes the Rule Raised a False Alarm

For R08 with a valid discount:

- Do not flip the v1 verdict to PASS without recording the policy mismatch.
- Keep the `R-AMOUNT-001:v1` outcome and reviewer evidence.
- Propose v2 accounting for authoritative adjustments.
- Add R08 to **v2 regression cases** expecting PASS when the discount is provided and verified.
- Add test cases for missing discount, negative discount, and out-of-range discount.
- Canary v2 on the same snapshot; measure verdict shifts and downstream impact.
- Ensure approval and a rollback path.
- Never claim “historical data passed v1” when v1 actually failed it.

## 16. A Closed-Loop Operational Workflow

~~~mermaid
flowchart TD
    A["Business intent + owner + data contract"] --> B["Versioned rule specification"]
    B --> C["Independent golden oracle + boundary/negative cases"]
    C --> D["Run SQL/Java rule implementation"]
    D --> E{"Golden cases match?"}
    E -->|No| F["BLOCK rule release + debug"]
    E -->|Yes| G["Rule CI gate PASS"]
    G --> H["Evaluate actual source snapshot"]
    H --> I["Classify PASS/FAIL/UNKNOWN/N/A"]
    I --> J["Other DQ dimensions + source manifest"]
    J --> K["Sample adjudication vs authority"]
    K --> L{"Data publication gate"}
    L -->|PASS| M["Versioned publish + monitoring"]
    L -->|HOLD/BLOCK| N["Quarantine, investigate, repair or revise policy"]
    N --> O["Add regression cases + controlled rerun"]
    O --> B
~~~

The workflow has **two gates** and a feedback loop. Real-world errors enrich the test suite; rule bugs caught before rollout prevent mis-evaluating production data. Still, **rule test reports and actual data evaluation reports must be stored separately**.

### 16.1. Minimum Evidence Required per Gate

**Rule test gate:**

- Source code/version and approved specification.
- Golden case ID list, expected verdicts/reasons.
- Build ID, engine version, execution timestamp.
- Matched/failed test counts, critical case failures.
- Regression/mutation/integration evidence.
- Approval and release artifact/rollback plan.

**Production data gate:**

- Source dataset/snapshot/as-of/tenant/channel/currency.
- Grain and source manifest/coverage.
- Applied rule ID/version and reference snapshot.
- PASS/FAIL/UNKNOWN/N/A counts and denominators.
- Unique business key/checksum, stage conservation.
- Critical findings and reviewer evidence (if available).
- Publish/quarantine/hold decision and SLA.
- Correction history with owner.

## 17. Practice Exercises

Use `rule_inputs`, `golden_rule_cases`, `adjudicated_fail_labels`, and the `rule_evaluation` view. Do not use `TEST` data to estimate production error rates:

1. **Concept:** Describe the difference between rule testing and actual data evaluation in one question per activity.
2. **Test verdict:** Why can T03 returning FAIL be a PASSING test case?
3. **Test coverage:** Count the golden cases by expected PASS/FAIL/UNKNOWN/N/A.
4. **Golden oracle:** State two risks when expectations are generated by the same `CASE` expression as the implementation.
5. **Boundary:** Why are both T02 `quantity=10` and T03 `quantity=11` needed?
6. **Negative amounts:** What ±1 discrepancy condition do T05/T06 verify?
7. **NULL semantics:** Why must T07 not PASS via `COALESCE(unit_price,0)`?
8. **Scope:** How do T10 `CANCELLED` and T14 `status NULL` differ?
9. **Unknown enum:** Why should T19 status `PAI D` not automatically be treated as out-of-scope?
10. **Mutation:** Suppose code changes `quantity>0` to `quantity>=0`; which case catches the bug?
11. **SQL test gate:** Run the expected-vs-actual comparison query; how many mismatches should appear?
12. **Java test gate:** Run `RuleTestingVsObservedQuality` and verify 20/20 golden matched.
13. **Production profile:** Compute verdict counts for the 20 `OBSERVED` rows.
14. **Tenant split:** Verify Tenant A has 7 PASS/2 FAIL/1 UNKNOWN/2 N/A and Tenant B has 4/2/1/1.
15. **Population grain:** Why does Tenant A have 12 physical rows but only 11 business keys?
16. **Duplicate:** R01/R07 pass the amount rule, yet what uniqueness rule do they violate?
17. **Dedupe authority:** Should R07 be deleted before source event IDs/versions are known?
18. **Denominator:** Compute `PASS/(PASS+FAIL)` and `(PASS+FAIL)/in-scope`.
19. **UNKNOWN:** Why cannot the 2 UNKNOWN rows be included in PASS?
20. **N/A:** Why do 3 NOT_APPLICABLE rows not represent 3 high-quality records?
21. **Status/currency:** If the source introduces status `PARTIALLY_PAID`, how should scope/rule contracts handle it?
22. **Domain:** R09 has `quantity=0` even though `amount=0`; why does the rule still FAIL?
23. **Amount:** R17 differs by 1 VND; against which rule does it fail?
24. **Business truth:** R08 has an approved discount of 1,000; why does v1 report FAIL and require v2?
25. **Reviewer labels:** Compute precision across the four reviewed alerts.
26. **Recall:** Why cannot recall be computed from a label table containing only four FAILs?
27. **False negatives:** Design a random sampling plan for PASS rows to uncover missed defects.
28. **Metric design:** Distinguish the FAIL rate over 15 evaluable rows from the FAIL rate over 17 in-scope rows.
29. **Six dimensions:** Why does the amount rule not prove accuracy, uniqueness, or completeness?
30. **Contract test:** If Java and PostgreSQL differ in rounding, what test would you create?
31. **Property test:** Describe a transformation from one PASS record to another PASS record within the domain.
32. **Metamorphic failure:** If currency changes from VND to USD, must rule v1 return PASS?
33. **CI gate:** If golden test T04 FAILS while the production sample has no `quantity=0`, may we roll out?
34. **Runtime gate:** If CI PASSES while production has 4 critical FAILs and 2 critical UNKNOWNs, should we publish the full dataset?
35. **Time/version:** Switching from v1 to v2 mid-day, how do you compare quality across both periods without confusing rule drift with data drift?
36. **Monitoring:** Propose a dashboard covering rule test metrics, production verdicts, manifest coverage, business reviews, and quarantine SLA.
37. **Incident:** If orders with valid discounts are flagged FAIL en masse, what evidence determines whether to fix the rule or the data?
38. **No data:** When source `expected>0` but `received=0`, how should the pass rate be represented?
39. **Multi-currency:** Can VND and USD values be summed directly for amount reconciliation?
40. **Final design:** Draft a two-column report presenting **rule implementation confidence** and **actual data quality** without falsely concluding that 100% golden test match means 100% clean data.

### Quick Check Answers

- **Rule tests:** 20 cases, **20 matched / 0 mismatched**, matching the oracle. Expected verdict distribution is **3 PASS, 7 FAIL, 7 UNKNOWN, 3 NOT_APPLICABLE**.
- **Observed rows:** 20 physical records, **19 business keys**, one duplicate group `A/O001` with occurrences R01/R07.
- **Observed verdicts:** **11 PASS, 4 FAIL, 2 UNKNOWN, 3 NOT_APPLICABLE**.
- **Tenant A:** 12 physical, 11 keys, **7/2/1/2** across PASS/FAIL/UNKNOWN/N/A.
- **Tenant B:** 8 physical, 8 keys, **4/2/1/1**.
- **In-scope PAID/VND:** 17; **evaluable=15**; `PASS/evaluable=11/15≈73.33%`; `FAIL/evaluable=4/15≈26.67%`; `coverage=15/17≈88.24%`.
- **Actual FAIL reasons:** R08/R17 **AMOUNT_MISMATCH**, R09/R20 **INVALID_DOMAIN**; R10/R18 **MISSING_EVIDENCE** and not defaulted to PASS.
- **Synthetic business review:** three confirmed invalid alerts, one legitimate discount (R08) ⇒ **3/4 = 75% precision among four reviewed alerts**; **recall unknown**.
- **Golden vs. production:** T03 returning FAIL is **test PASS**. R09 returning FAIL is **data-rule FAIL**. These are two distinct concepts.
- **Correct code ≠ correct business spec:** v1 lacks support for approved discounts; review and version v2 instead of altering source data to flatter metrics.
- **Gates:** CI PASS can coexist with data publication HOLD; CI FAIL must block rule release even if the current snapshot looks clean.
- **Evidence:** Lock down source snapshot, rule version, as-of, grain, reviewer authority, denominator, and correction version before drawing conclusions.

## Key Takeaways

**Rule testing asks “does our tool make decisions according to the specification?”, whereas actual data evaluation asks “how good is our data, with what evidence and under what limitations?”.** Store **golden expected verdicts** independently of the implementation, test PASS/FAIL/UNKNOWN/NOT_APPLICABLE and boundaries, and evaluate real data by **snapshot, grain, population, denominators, and the six quality dimensions**. A rule passing 100% of test cases can still emit false alarms when its specification omits discounts, and a dataset with zero FAILs can still be missing source data or contain duplicate IDs. Combining **business review, CI gates, production quality gates, monitoring, and versioned corrections** is what makes DATA_QUALITY trustworthy in SQL/Java pipelines.
