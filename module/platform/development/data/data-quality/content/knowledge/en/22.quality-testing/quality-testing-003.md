# Testing Boundaries, Missing Values, and Business Condition Combinations

## Learning Objectives

After completing this lesson, learners will be able to:

1. Translate a business statement into a **testable rule**: population, grain, trigger condition, value domain, severity, calculation formula, and evidence.
2. Construct test cases **right on the boundary**, **immediately below/above the boundary**, compound boundaries, and off-by-one scenarios for quantity, price, timestamps, length, totals, and time windows.
3. Distinguish **absent field**, **explicit JSON null**, **SQL NULL**, empty value, zero, whitespace strings, mismatched JSON types, and **unknown** states.
4. Design a **decision table** for combinations of `status × tier × coupon`, avoiding checking each field in isolation and missing cross-field constraints.
5. Distinguish `PASS`, `FAIL`, `UNKNOWN / NOT_EVALUABLE`, `ERROR_EVALUATING`, and `NOT_APPLICABLE`; never automatically treat `UNKNOWN` as passed.
6. Build a set of **32 simulated orders** consisting of **6 PASS, 26 FAIL**, validating with separate reconciliation for PAID, PENDING, and CANCELLED.
7. Test using **PostgreSQL JSONB**, checking types prior to casting, recording all errors tagged with JSONPath, and computing results at the correct order grain.
8. Write the corresponding validator in **Java 17 + Jackson/BigDecimal**, guarding numeric types, ranges, nulls, and multi-field conditions.
9. Purposefully combine **boundary-value analysis, equivalence partitioning, decision tables, MC/DC, pairwise, property-based, metamorphic, mutation, regression, and fault-injection testing**.
10. Measure the quality of the test suite itself (coverage, mutation score, false acceptance/false rejection), monitor pipelines, and tie everything back to all six **DATA_QUALITY** dimensions: completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Why Must Data Quality Be Tested with Difficult Cases?

In the **Quality Testing** chapter of the **DATA_QUALITY** module, simple type checks like `qty IS NOT NULL` or `amount > 0` are not enough to protect a data product. An order can have all fields present and every value parseable, yet be **invalid in terms of business combinations**.

For example:

~~~json
{
  "order_id": "O002",
  "status": "PAID",
  "tier": "STANDARD",
  "qty": 5,
  "unit_price_vnd": 100,
  "coupon_code": "SAVE50",
  "discount_vnd": 50,
  "paid_delay_minutes": 60,
  "declared_total_vnd": 450
}
~~~

This order satisfies the illustrative contract because it has a coupon valid for its group, original order value meets the threshold, the discount is exact at 50 VND, payment occurs right on the **60-minute** boundary, and the declared total matches.

Yet changing just one of the following elements reverses the conclusion:

- `qty = 0`: invalid quantity domain.
- `qty = "5"`: invalid **JSON type**, even though the string can be converted to a number.
- `paid_delay_minutes = 61`: exceeds deadline.
- `tier = "VIP"` while still using `SAVE50`: invalid combination.
- `qty = 4`: gross value 400 VND, ineligible to use `SAVE50`.
- `discount_vnd = 49`: wrong mandatory discount amount.
- `declared_total_vnd = 451`: wrong net total, even though every individual field has the right type.
- Missing `paid_delay_minutes`: missing required information for PAID status.
- `paid_delay_minutes = null`: **key present with JSON null**, distinct from a missing key.

This lesson does not try to pick a universal formula for every industry. It explicitly defines **contract version v1**, then builds a test suite with expected outputs so learners know precisely what is being controlled and why.

### 1.1. Connecting the Six Quality Dimensions

| DATA_QUALITY Dimension | Defects Easily Missed by Format-Only Checks | Evidence / Testing |
|---|---|---|
| **Completeness** | Missing `qty`, required payment fields, or source records not delivered | Missing-key tests, expected source manifest |
| **Validity** | `qty=0/11`, `price=99/10001`, JSON string instead of number | Boundary, type, domain, null, and enum tests |
| **Accuracy** | `declared_total_vnd` disagrees with calculation or independent ledger | Reconciliation/oracle, reference snapshot |
| **Consistency** | PAID missing delay, PENDING has delay, VIP uses STANDARD coupon | Decision table, cross-field invariants |
| **Uniqueness** | Retried same event applied twice; two orders sharing a business key | Dedicated identity/duplicate/replay tests |
| **Timeliness** | Payment after 60 minutes; quarantine unresolved within SLA | Time boundary, lag, and age SLOs |

**Validity** of a single order does not prove that **all source orders** arrived; **internal total reconciliation** likewise does not replace independent accuracy evidence.

## 2. From Business Requirements to a Testable Contract

A statement like "orders must be valid" lacks too much detail to write tests. At minimum, define:

| Component | Question Asked | Lesson Contract |
|---|---|---|
| **Data product** | Which dataset is scored? | Source stream/batch `orders-demo-v1` |
| **Grain** | What is one record? | One source order event |
| **Identity** | Which key, and what do duplicates mean? | `source_event_id` in metadata, `order_id` in payload |
| **Rule version** | Which rules apply? | `dq-order-rules-v1` |
| **Evaluation cutoff** | Evaluated as of when? | 2026-12-09T12:00:00Z, illustrative |
| **Population** | Which roots must pass the gate? | All observed raw deliveries |
| **Required** | Is missing or null allowed? | Per contract v1 table in Section 4 |
| **Condition** | When does the rule apply? | Based on `status/tier/coupon_code` |
| **Numeric semantics** | Integer or decimal? | JSON number **integral in value**, no string coercion |
| **Boundary** | Inclusive or exclusive? | `qty∈[1,10]`, `delay∈[0,60]` |
| **Reference** | Where do expected results come from? | Rule oracle + independent ledger when required |
| **Decision** | How are failures handled? | HOLD, quarantine, correction path |
| **Coverage target** | Which scenarios were tested? | Equivalence classes, boundaries, combinations |
| **Publication gate** | When can data be published? | Critical rules PASS + evidence gates |

**An executable rule needs data population, semantics, boundaries, and disposition**, not merely a SQL expression.

### 2.1. Expected Results Must Be Independent of Implementation

Never create golden labels by running the very validator under test and saving its labels as "truth." A golden dataset needs:

1. A contract approved by the business owner.
2. Case descriptions stating clearly which condition changed.
3. Expected decision and expected reason/path determined upfront by the test designer.
4. For arithmetic, independent calculation by formula or reference source.
5. When code disagrees with gold, investigate **both the possibility of a code bug and an erroneous gold label**, never arbitrarily editing expectations just to make tests green.

### 2.2. Difference Between Rule-Level and Record-Level

One record can violate multiple rules. Therefore:

- **Rule result:** `PASS / FAIL / UNKNOWN / ERROR / NOT_APPLICABLE`.
- **Record disposition:** `ACCEPT / HOLD / ERROR_RETRY / QUARANTINE`.
- **Publication state:** `PROVISIONAL / APPROVED / BLOCKED / PUBLISHED`.

For example, an order with `qty=null` and an invalid `coupon_code` does not necessarily carry only one label. In the v1 fixture set, most negative cases vary just one condition to highlight a clear **primary reason**, whereas production should persist **all applicable failures** along with evaluator metadata.

## 3. Boundary Value Analysis

### 3.1. Testing At, Below, and Above the Boundary

For the closed integer interval:

\[
qty \in [1,10]
\]

the representative set of values is:

\[
\{0,1,2,9,10,11\}.
\]

- `0`: immediately below min → FAIL.
- `1`: exact min → PASS for qty domain.
- `2`: immediately above min → PASS for qty domain.
- `9`: immediately below max → PASS for qty domain.
- `10`: exact max → PASS for qty domain.
- `11`: immediately above max → FAIL.

For `unit_price_vnd∈[100,10000]`, boundary points are `99,100,101,9999,10000,10001`.

For `paid_delay_minutes∈[0,60]`, test `-1,0,1,59,60,61`, and always verify PAID status with and without delay.

### 3.2. Boundaries Are Not Only Numeric

| Boundary Type | Cases |
|---|---|
| **String** | Missing key, `""`, whitespace, wrong case, lookalike Unicode characters |
| **Enum** | First/last valid value, new code, lowercase, null, number |
| **Array** | Missing, null, length 0, length 1, length N, above max |
| **Timestamp** | Exact end, 1 ms before/after, DST gap/fold, timezone offset |
| **Decimal** | 1, 1.0, 1.5, -0.0, huge numbers, scientific notation, strings |
| **Join/reference** | Missing key, duplicate keys, stale reference, reference timeout |
| **Workflow** | Unpaid, paid, cancelled, reversed paid status, late-arriving correction |

### 3.3. Compound Boundaries Can Be Harder Than Single Boundaries

The discount threshold is not just the discount number itself. For instance, `SAVE50` activates when:

\[
gross = qty\times unitPrice \ge 500.
\]

Test:

- `gross=400` → ineligible (using qty 4×100 in sample).
- `gross=500` → eligible **right on threshold**.
- `gross=600` → eligible.
- `tier=STANDARD` and `status=PAID` must also hold simultaneously.

A test setting `gross=500` with `status=PENDING` does not prove the coupon threshold because an earlier status rule can block it first.

### 3.4. Testing Equality Signs and Off-by-One Errors

A common mutation bug:

~~~sql
-- Wrong: rejects valid payments occurring at minute 60.
paid_delay_minutes < 60
~~~

This lesson's contract uses:

~~~sql
paid_delay_minutes >= 0
AND paid_delay_minutes <= 60
~~~

A golden case at `60` must PASS; at `61` it must FAIL. Conversely, for half-open time windows use `event_at >= start AND event_at < end` so boundary events are not double-counted. **Never apply a single equality operator uniformly to all rules**: derive it from business meaning.

## 4. Order Contract v1: Required, Optional, Domain, and Status

To stay independent of external systems, everything below is a **lesson-defined test data fixture**, not the actual schema of a specific enterprise.

### 4.1. JSON Root

~~~json
{
  "order_id": "O003",
  "status": "PAID",
  "tier": "VIP",
  "qty": 10,
  "unit_price_vnd": 100,
  "coupon_code": "VIP10",
  "discount_vnd": 100,
  "paid_delay_minutes": 15,
  "declared_total_vnd": 900
}
~~~

| Field | Required? | JSON type | Domain / Explanation |
|---|---|---|---|
| `order_id` | Yes | string | `^O[0-9]{3}$` |
| `status` | Yes | string | Exact `PAID`, `PENDING`, `CANCELLED` |
| `tier` | Yes | string | Exact `STANDARD`, `VIP` |
| `qty` | Yes | integral JSON number | 1 to **10**, inclusive |
| `unit_price_vnd` | Yes | integral JSON number | **100** to **10,000**, inclusive |
| `discount_vnd` | Yes | integral JSON number | **0** to **100,000**, inclusive; also ≤ gross |
| `declared_total_vnd` | Yes | integral JSON number | **0** to **100,000**, inclusive |
| `coupon_code` | No | string if present | `SAVE50` or `VIP10`, null not accepted |
| `paid_delay_minutes` | Conditional on status | integral JSON number if present | Mandatory `0..60` for PAID; PENDING/CANCELLED must **omit the key** |
| Other fields | No | — | Strict v1: `UNEXPECTED_FIELD` error |

Distinguish **optional** from nullable: omitting `coupon_code` is valid; `coupon_code:null` is invalid. `paid_delay_minutes` is mandatory for PAID and **forbidden from appearing** on PENDING/CANCELLED, even with null.

### 4.2. Pre-Discount and Post-Discount Total Formulas

\[
gross=qty\times unit\_price\_vnd.
\]

Discount per contract:

- Without coupon: `discount_vnd=0`.
- With `SAVE50`, discount is exact **50 VND** if eligible.
- With `VIP10`, discount is exact **10% of gross**, rounded **down to whole VND** via `FLOOR(gross/10)`. Since `unit_price_vnd` is not necessarily divisible by 10, the rounding policy must be declared before auditing.
- `discount_vnd` must not exceed gross.
- For PAID: `expected_total = gross - discount`.
- For PENDING: `expected_total = gross` with discount 0, no coupon/delay.
- For CANCELLED: `expected_total = 0` with discount 0, no coupon/delay.

**Do not confuse PENDING quote totals with collected revenue:** a valid PENDING order has `declared_total_vnd=gross` but must **not** be counted toward PAID revenue. A valid CANCELLED order has `declared_total_vnd=0`.

### 4.3. Coupon Conditions

| Coupon | Required Status | Required Tier | Min Gross | Expected Discount |
|---|---|---|---:|---|
| *Key absent* | PAID/PENDING/CANCELLED | STANDARD/VIP | None | 0 |
| `SAVE50` | PAID | STANDARD | **500 VND** | 50 VND |
| `VIP10` | PAID | VIP | **1,000 VND** | `floor(gross/10)` |

A coupon code can be syntactically valid yet still rejected due to **status, tier, gross threshold, or discount amount**.

### 4.4. Testing Goals

- **Domain:** each field has the right type and domain.
- **Cross-field consistency:** status/tier/coupon/discount/delay align.
- **Arithmetic accuracy:** total matches amounts and status.
- **Source completeness:** every expected source event has a disposition; never inferred solely from observed samples.
- **Publication:** contract PASS holds only when required checks pass; independent reference and ownership gates must still apply for financial use.

A small change in one field can affect multiple rules. Negative tests try to vary **one condition relative to a valid base case** to help pinpoint causes; this does not rule out multiple concurrent errors in production.

## 5. Business Decision Table and Combinatorial Coverage

### 5.1. Core Decision Table

| Status | Coupon | Tier | Additional Conditions | Decision |
|---|---|---|---|---|
| PAID | Absent | STANDARD/VIP | discount 0, delay 0..60, total=gross | PASS |
| PAID | SAVE50 | STANDARD | gross≥500, discount 50, delay 0..60 | PASS if total matches |
| PAID | SAVE50 | VIP | Any gross | FAIL: COUPON_TIER_MISMATCH |
| PAID | VIP10 | VIP | gross≥1000, discount=floor(gross/10) | PASS if total matches |
| PAID | VIP10 | STANDARD | Any gross | FAIL: COUPON_TIER_MISMATCH |
| PAID | SAVE50 | STANDARD | gross<500 | FAIL: COUPON_MIN_GROSS_NOT_MET |
| PAID | VIP10 | VIP | gross<1000 | FAIL: COUPON_MIN_GROSS_NOT_MET |
| PENDING | Absent | STANDARD/VIP | discount 0, delay absent, total=gross | PASS |
| CANCELLED | Absent | STANDARD/VIP | discount 0, delay absent, total 0 | PASS |
| PENDING/CANCELLED | Present | Any | — | FAIL: COUPON_NOT_ALLOWED_FOR_STATUS |
| PENDING/CANCELLED | Absent | Any | paid_delay key present | FAIL: UNEXPECTED_PAID_DELAY |
| PAID | Any | Any | paid_delay missing/null/>60 | FAIL: payment-delay rule |
| Any | Wrong type/null field | Any | — | FAIL: structural/domain rule |

An important `NOT_APPLICABLE` case: the rule `paid_delay∈[0,60]` **must not be counted as FAIL** when status=PENDING and the field is properly absent; it is simply **not applicable** to that status.

### 5.2. Evaluation Order for Meaningful Error Reasons

1. Root JSON object, required keys, and unexpected fields.
2. JSON types, null semantics, enum/regex, and numeric domains.
3. Presence/validity of `paid_delay_minutes` based on `status`.
4. Compute `gross` only when inputs are valid.
5. For coupons: **status → tier → min gross → discount amount**.
6. Without a coupon: discount must be exact 0.
7. Check discount does not exceed gross.
8. Only when prerequisite conditions PASS do we compare computed vs. declared total.
9. Route FAIL/UNKNOWN/ERROR to disposition with audit trail and owner.

If a record has `qty=null`, do not attempt to compute `gross=0` and emit a spurious `COUPON_MIN_GROSS_NOT_MET`. A rule depending on missing figures should receive **NOT_EVALUABLE** at the rule layer rather than fabricating a business failure from a guessed default.

### 5.3. Primary Error Precedence Must Not Hide Secondary Faults

Across the 32 fixtures, each FAIL record is designed with **one primary expected reason**; validators can collect multiple failures on production data. For instance, an order with:

~~~json
{"qty":null,"status":"PAID","paid_delay_minutes":null}
~~~

can produce `QTY_NULL` and `PAID_DELAY_NULL`. Rules needing totals or coupons should be marked **NOT_EVALUABLE**, never defaulting to PASS.

Output design:

~~~text
source_event_id, order_id, rule_id, json_path
rule_status: PASS | FAIL | UNKNOWN | ERROR | NOT_APPLICABLE
reason_code, severity, evidence_version
record_disposition: ACCEPT | HOLD | ERROR_RETRY
evaluation_cutoff, rule_version, source_snapshot
~~~

## 6. Missing Values, JSON null, SQL NULL, and Three-Valued Logic

### 6.1. Missing Key Differs from JSON null

~~~json
{"order_id":"O013","status":"PAID","tier":"STANDARD",
 "unit_price_vnd":100,"discount_vnd":0,
 "paid_delay_minutes":0,"declared_total_vnd":100}
~~~

This example is **missing the qty key**.

~~~json
{"order_id":"O012","status":"PAID","tier":"STANDARD",
 "qty":null,"unit_price_vnd":100,
 "discount_vnd":0,"paid_delay_minutes":0,
 "declared_total_vnd":100}
~~~

The second example includes `qty` as **JSON null**. Both lack valid data to compute gross; reason codes should differ (`MISSING_QTY` vs. `QTY_NULL`) so source owners know what to fix.

### 6.2. SQL 3-Valued Logic Can Cause "False Green" Tests

In SQL:

~~~sql
SELECT
    (NULL::NUMERIC >= 1) AS comparison_unknown,
    (NULL::NUMERIC BETWEEN 1 AND 10)
      AS between_unknown;
~~~

Both expressions return **SQL NULL/UNKNOWN**, **not FALSE**. If filtering solely with:

~~~sql
WHERE NOT (qty BETWEEN 1 AND 10)
~~~

rows with NULL qty **will not appear**, because `NOT UNKNOWN = UNKNOWN` and `WHERE` only accepts TRUE. A `NOT ...` check can silently leak NULLs unless missing-value checks are separated.

Similarly, `COUNT(*) FILTER (WHERE rule_pass)` does not automatically count UNKNOWN as FAIL. Rule metrics should have denominators segmented by `eligible/observed/evaluated` and tally each status separately.

### 6.3. Do Not Turn NULL into 0 Without Evidence

Incorrect:

~~~sql
COALESCE(qty,0)*unit_price_vnd
~~~

if `qty` is required. Zero is a business value (and outside the valid domain here), not the meaning of missingness. For optional fields with a default authorized by the **contract version**, create a separate **candidate_defaulted** record with rule ID and provenance; never mutate raw data.

### 6.4. Empty Strings, Whitespace, and Wrong Types

| Raw | Status under v1 |
|---|---|
| `qty` missing | MISSING_QTY |
| `"qty":null` | QTY_NULL |
| `"qty":0` | QTY_OUT_OF_RANGE |
| `"qty":1` | Pass lower boundary |
| `"qty":10` | Pass upper boundary |
| `"qty":11` | QTY_OUT_OF_RANGE |
| `"qty":"2"` | QTY_TYPE_INVALID |
| `"qty":2.5` | QTY_TYPE_INVALID (non-integral) |
| `"qty":true` | QTY_TYPE_INVALID |
| `"coupon_code":null` | COUPON_NULL |
| `"coupon_code":""` | COUPON_INVALID |
| `"coupon_code"` absent | Valid per optional contract |
| `"tier":null` | TIER_NULL |
| `"tier":"VIP "` | TIER_INVALID per strict enum |

Depending on the application, inputs may be trimmed/normalized, provided there is an **approved rule** with impact testing; never silently sanitize strings before knowing whether meaning is altered.

## 7. Distinguishing FAIL, UNKNOWN, ERROR, and NOT_APPLICABLE

### 7.1. Four Frequently Conflated States

| Result | When | Example |
|---|---|---|
| **PASS** | Rule applies, evaluated with sufficient evidence, satisfies condition | PAID delay 60 |
| **FAIL** | Rule applies, sufficient evidence confirms violation | PAID delay 61 |
| **UNKNOWN/NOT_EVALUABLE** | Missing evidence/value to decide dependent rule | Gross needed but qty null |
| **ERROR_EVALUATING** | Checker failed to operate reliably | Reference DB timeout, evaluator exception |
| **NOT_APPLICABLE** | Rule precondition does not hold per contract | Delay range rule on PENDING with absent delay |

A payload missing a required field can produce **FAIL** on the completeness rule while a downstream total rule depending on that field produces **UNKNOWN**, rather than forcing every rule to report the same state.

### 7.2. Publication Gate for Critical Data Elements

A conservative policy:

- Any **critical FAIL** ⇒ `HOLD_DATA_QUALITY`.
- Any **critical UNKNOWN** or `ERROR_EVALUATING` ⇒ `HOLD_INSUFFICIENT_EVIDENCE` or `RETRY_TECHNICAL`; never auto-PASS.
- All applicable critical rules PASS, along with reference/manifest gates ⇒ eligible to advance.
- `NOT_APPLICABLE` carries its own reason and separate denominator, never counted as "quality passed."
- Publish financial/regulated data only upon business owner approval.

Do not use a high overall quality score to "compensate" for a critical error such as a wrong total or missing evidence.

### 7.3. Reference Availability Differs from Missing Reference

For example, verifying accuracy against an independent ledger:

- Ledger query succeeds and key exists → compare values PASS/FAIL.
- Ledger query succeeds on a finalized snapshot and key is absent → `REFERENCE_NOT_FOUND`.
- Ledger timeout/permission error → `ERROR_EVALUATING`.
- Ledger has not passed cutoff → `UNKNOWN_PENDING_REFERENCE`.

Each status has a different owner and runbook. Never copy the declared total into the reference table instead of querying an independent source.

## 8. Multi-Condition Test Design Techniques

### 8.1. Equivalence Partitioning First, Boundaries Second

Partition each field into classes sharing expected behavior, e.g., `qty`:

- Missing.
- Explicit null.
- Non-number type.
- Fractional number.
- Integer below min.
- Integer equal to min.
- Integer within range.
- Integer equal to max.
- Integer above max.
- Very large / overflow / parser limit.

Pick representatives from **each partition**, then add boundary points. Choosing random typical positive integers easily misses 0, 10, 11, or null.

### 8.2. Decision Table and MC/DC

Accepting coupon SAVE50 depends on independent conditions:

\[
A=(status=\mathrm{PAID}),\
B=(tier=\mathrm{STANDARD}),\
C=(gross\ge500),\
D=(discount=50).
\]

Overall PASS holds when \(A\land B\land C\land D\) along with prerequisite checks hold. For **Modified Condition/Decision Coverage (MC/DC)**, find for each condition a pair of tests where flipping only that condition flips the overall decision.

Example starting from a valid SAVE50 test:

| Pair | A | B | C | D | Decision |
|---|---|---|---|---|---|
| Base | T | T | T | T | PASS |
| Flip A | F | T | T | T | FAIL |
| Flip B | T | F | T | T | FAIL |
| Flip C | T | T | F | T | FAIL |
| Flip D | T | T | T | F | FAIL |

**Note:** for true MC/DC, remaining fields and foundational rules must stay consistent. For example, changing status PAID→PENDING might simultaneously make paid_delay an illegal field; in that case the test **fails to isolate A** across the full validator. Test MC/DC on the *isolated coupon decision function* or carefully craft payloads/logic controlling side constraints. Never simply count 5 table rows and claim full-pipeline MC/DC.

### 8.3. Pairwise Does Not Replace Tests for High-Order Interactions

Pairwise covers every **pair** of factor values, useful across many enums and flags. However, the rule `PAID ∧ VIP ∧ VIP10 ∧ gross≥1000 ∧ exact discount` involves a **five-way interaction**; a pairwise suite may miss the exact row triggering all five.

Apply in layers:
1. Mandatory cases from the decision table and special boundaries.
2. Add pairwise to cover remaining two-way interactions.
3. Add random/property-based tests to uncover unexpected combinations.
4. Use mutation testing to check whether tests catch faulty rule edits.

### 8.4. Negative Tests Must Have Diagnostic Value

A test breaking every field at once proves the system rejects bad data, but **does not prove every rule works**. For key boundaries, vary **one property** relative to a valid base case, or inspect all-rule-results directly.

On the same rule, test all three:
- **False acceptance test:** invalid case must be HOLDed.
- **False rejection test:** exact valid boundary case must still PASS.
- **Evaluator failure test:** infrastructure failures must produce ERROR, never silently PASS/FAIL.

## 9. Set of 32 Golden Fixtures: 6 PASS, 26 FAIL

### 9.1. Scope and Expected Results

Each delivery T01–T32 represents a **distinct order ID** (O001–O032). All payloads are syntactically valid JSON, each illustrating at least one boundary, missingness, or business combination test. This fixture set does **not** exhaustively cover source manifests, duplicate events, JSON parser outages, or external reference lookups; those are tested separately.

Base case for most negative tests:

~~~json
{"order_id":"O001","status":"PAID","tier":"STANDARD",
 "qty":1,"unit_price_vnd":100,"discount_vnd":0,
 "paid_delay_minutes":0,"declared_total_vnd":100}
~~~

Expected labels are determined from contract v1 **before running** SQL or Java validators, never computed using the code under test.

### 9.2. Golden Decision Matrix

| Case | Difference / Boundary | Expected | Primary Reason |
|---|---|---|---|
| T01 | PAID min qty, min delay | **PASS** | — |
| T02 | SAVE50 gross=500, delay=60 | **PASS** | — |
| T03 | VIP10 gross=1000 | **PASS** | — |
| T04 | PENDING, no delay | **PASS** | — |
| T05 | CANCELLED, total=0 | **PASS** | — |
| T06 | PAID max price=10000 | **PASS** | — |
| T07 | qty=0 | **FAIL** | `QTY_OUT_OF_RANGE` |
| T08 | qty=11 | **FAIL** | `QTY_OUT_OF_RANGE` |
| T09 | price=99 | **FAIL** | `PRICE_OUT_OF_RANGE` |
| T10 | price=10001 | **FAIL** | `PRICE_OUT_OF_RANGE` |
| T11 | qty is string '2' | **FAIL** | `QTY_TYPE_INVALID` |
| T12 | qty explicit null | **FAIL** | `QTY_NULL` |
| T13 | qty missing | **FAIL** | `MISSING_QTY` |
| T14 | discount explicit null | **FAIL** | `DISCOUNT_NULL` |
| T15 | discount missing | **FAIL** | `MISSING_DISCOUNT` |
| T16 | optional coupon explicit null | **FAIL** | `COUPON_NULL` |
| T17 | tier explicit null | **FAIL** | `TIER_NULL` |
| T18 | tier GOLD | **FAIL** | `TIER_INVALID` |
| T19 | status REFUNDED | **FAIL** | `STATUS_INVALID` |
| T20 | PAID missing delay | **FAIL** | `MISSING_PAID_DELAY` |
| T21 | PAID delay null | **FAIL** | `PAID_DELAY_NULL` |
| T22 | PAID delay 61 | **FAIL** | `PAID_DELAY_OUT_OF_RANGE` |
| T23 | PENDING has delay | **FAIL** | `UNEXPECTED_PAID_DELAY` |
| T24 | CANCELLED has SAVE50 | **FAIL** | `COUPON_NOT_ALLOWED_FOR_STATUS` |
| T25 | VIP uses SAVE50 | **FAIL** | `COUPON_TIER_MISMATCH` |
| T26 | STANDARD uses VIP10 | **FAIL** | `COUPON_TIER_MISMATCH` |
| T27 | SAVE50 gross below 500 | **FAIL** | `COUPON_MIN_GROSS_NOT_MET` |
| T28 | VIP10 gross below 1000 | **FAIL** | `COUPON_MIN_GROSS_NOT_MET` |
| T29 | SAVE50 discount 49 | **FAIL** | `DISCOUNT_MISMATCH` |
| T30 | no coupon discount 5 | **FAIL** | `DISCOUNT_MISMATCH` |
| T31 | PAID total 99 | **FAIL** | `TOTAL_MISMATCH` |
| T32 | CANCELLED total 100 | **FAIL** | `TOTAL_MISMATCH` |

Expected:

\[
32=6\ \mathrm{PASS}+26\ \mathrm{FAIL}.
\]

The six PASS orders are:

| Case | Status | Total (VND) | Financial Classification |
|---|---|---:|---|
| T01 | PAID | 100 | Paid |
| T02 | PAID | 450 | Paid |
| T03 | PAID | 900 | Paid |
| T04 | PENDING | 100 | Quote, unpaid |
| T05 | CANCELLED | 0 | Cancelled, zero revenue |
| T06 | PAID | 10,000 | Paid |
| **Total PASS declared/quote** | | **11,550** | Includes PENDING |
| **Total PAID PASS** | | **11,450** | Paid orders only |

If a dashboard sums 11,550 VND and labels it **collected revenue**, it has included 100 VND from the PENDING order. These two totals belong to **different populations**, even though both come from PASS records.

### 9.3. Coverage Scope

These fixtures cover: both boundaries of qty, unit price, and delay; missing vs. JSON null; string instead of number; status/tier/coupon combinations; minimum gross; wrong discount amount; and wrong declared total. Additional tests in later sections address **non-integral decimals, whitespace, malformed payloads, reference errors, source failures, multiple simultaneous rule FAILs, duplicate source events, and property-based tests**.

## 10. PostgreSQL: Creating Fixtures, Profiling, and Boundary Checks

Execute the blocks below inside a single PostgreSQL session; tables are `TEMP` and do not alter external sources. This section assumes raw JSON already passed parsing; JSON syntax errors require a separate raw-text layer.

### 10.1. Storing Fixtures and Golden Labels

~~~sql
CREATE TEMP TABLE dq_test_cases (
    case_id TEXT PRIMARY KEY,
    payload JSONB NOT NULL,
    expected_decision TEXT NOT NULL
      CHECK (expected_decision IN ('PASS','FAIL')),
    expected_reason TEXT,
    CHECK (
      (expected_decision='PASS' AND expected_reason IS NULL)
      OR
      (expected_decision='FAIL' AND expected_reason IS NOT NULL)
    )
);

INSERT INTO dq_test_cases
  (case_id,payload,expected_decision,expected_reason)
VALUES
 ('T01', '{"order_id":"O001","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'PASS', NULL),
 ('T02', '{"order_id":"O002","status":"PAID","tier":"STANDARD","qty":5,"unit_price_vnd":100,"discount_vnd":50,"paid_delay_minutes":60,"declared_total_vnd":450,"coupon_code":"SAVE50"}'::jsonb, 'PASS', NULL),
 ('T03', '{"order_id":"O003","status":"PAID","tier":"VIP","qty":10,"unit_price_vnd":100,"discount_vnd":100,"paid_delay_minutes":15,"declared_total_vnd":900,"coupon_code":"VIP10"}'::jsonb, 'PASS', NULL),
 ('T04', '{"order_id":"O004","status":"PENDING","tier":"VIP","qty":1,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":100}'::jsonb, 'PASS', NULL),
 ('T05', '{"order_id":"O005","status":"CANCELLED","tier":"STANDARD","qty":2,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":0}'::jsonb, 'PASS', NULL),
 ('T06', '{"order_id":"O006","status":"PAID","tier":"VIP","qty":1,"unit_price_vnd":10000,"discount_vnd":0,"paid_delay_minutes":60,"declared_total_vnd":10000}'::jsonb, 'PASS', NULL),
 ('T07', '{"order_id":"O007","status":"PAID","tier":"STANDARD","qty":0,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_OUT_OF_RANGE'),
 ('T08', '{"order_id":"O008","status":"PAID","tier":"STANDARD","qty":11,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_OUT_OF_RANGE'),
 ('T09', '{"order_id":"O009","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":99,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PRICE_OUT_OF_RANGE'),
 ('T10', '{"order_id":"O010","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":10001,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PRICE_OUT_OF_RANGE'),
 ('T11', '{"order_id":"O011","status":"PAID","tier":"STANDARD","qty":"2","unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_TYPE_INVALID'),
 ('T12', '{"order_id":"O012","status":"PAID","tier":"STANDARD","qty":null,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'QTY_NULL'),
 ('T13', '{"order_id":"O013","status":"PAID","tier":"STANDARD","unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'MISSING_QTY'),
 ('T14', '{"order_id":"O014","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":null,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'DISCOUNT_NULL'),
 ('T15', '{"order_id":"O015","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'MISSING_DISCOUNT'),
 ('T16', '{"order_id":"O016","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100,"coupon_code":null}'::jsonb, 'FAIL', 'COUPON_NULL'),
 ('T17', '{"order_id":"O017","status":"PAID","tier":null,"qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'TIER_NULL'),
 ('T18', '{"order_id":"O018","status":"PAID","tier":"GOLD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'TIER_INVALID'),
 ('T19', '{"order_id":"O019","status":"REFUNDED","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'STATUS_INVALID'),
 ('T20', '{"order_id":"O020","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'MISSING_PAID_DELAY'),
 ('T21', '{"order_id":"O021","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":null,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PAID_DELAY_NULL'),
 ('T22', '{"order_id":"O022","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":61,"declared_total_vnd":100}'::jsonb, 'FAIL', 'PAID_DELAY_OUT_OF_RANGE'),
 ('T23', '{"order_id":"O023","status":"PENDING","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'UNEXPECTED_PAID_DELAY'),
 ('T24', '{"order_id":"O024","status":"CANCELLED","tier":"STANDARD","qty":5,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":0,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'COUPON_NOT_ALLOWED_FOR_STATUS'),
 ('T25', '{"order_id":"O025","status":"PAID","tier":"VIP","qty":5,"unit_price_vnd":100,"discount_vnd":50,"paid_delay_minutes":0,"declared_total_vnd":450,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'COUPON_TIER_MISMATCH'),
 ('T26', '{"order_id":"O026","status":"PAID","tier":"STANDARD","qty":10,"unit_price_vnd":100,"discount_vnd":100,"paid_delay_minutes":0,"declared_total_vnd":900,"coupon_code":"VIP10"}'::jsonb, 'FAIL', 'COUPON_TIER_MISMATCH'),
 ('T27', '{"order_id":"O027","status":"PAID","tier":"STANDARD","qty":4,"unit_price_vnd":100,"discount_vnd":50,"paid_delay_minutes":0,"declared_total_vnd":350,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'COUPON_MIN_GROSS_NOT_MET'),
 ('T28', '{"order_id":"O028","status":"PAID","tier":"VIP","qty":9,"unit_price_vnd":100,"discount_vnd":90,"paid_delay_minutes":0,"declared_total_vnd":810,"coupon_code":"VIP10"}'::jsonb, 'FAIL', 'COUPON_MIN_GROSS_NOT_MET'),
 ('T29', '{"order_id":"O029","status":"PAID","tier":"STANDARD","qty":5,"unit_price_vnd":100,"discount_vnd":49,"paid_delay_minutes":0,"declared_total_vnd":451,"coupon_code":"SAVE50"}'::jsonb, 'FAIL', 'DISCOUNT_MISMATCH'),
 ('T30', '{"order_id":"O030","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":5,"paid_delay_minutes":0,"declared_total_vnd":95}'::jsonb, 'FAIL', 'DISCOUNT_MISMATCH'),
 ('T31', '{"order_id":"O031","status":"PAID","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"paid_delay_minutes":0,"declared_total_vnd":99}'::jsonb, 'FAIL', 'TOTAL_MISMATCH'),
 ('T32', '{"order_id":"O032","status":"CANCELLED","tier":"STANDARD","qty":1,"unit_price_vnd":100,"discount_vnd":0,"declared_total_vnd":100}'::jsonb, 'FAIL', 'TOTAL_MISMATCH');
~~~

In real applications, golden labels must be stored with review/approval and versioning, never regenerated from current outputs. Fixtures sit in the same table here to allow direct comparison when running the example.

### 10.2. Input Profiling

~~~sql
SELECT
  COUNT(*) AS fixtures,
  COUNT(*) FILTER (
    WHERE expected_decision='PASS'
  ) AS expected_pass,
  COUNT(*) FILTER (
    WHERE expected_decision='FAIL'
  ) AS expected_fail,
  COUNT(DISTINCT payload->>'order_id') AS unique_order_ids
FROM dq_test_cases;
~~~

Expected: **32, 6, 26, 32**. The sample contains 32 distinct order IDs, though that is not completeness/uniqueness proof on a real upstream source.

### 10.3. Missing vs. Explicit JSON null

~~~sql
SELECT
  case_id,
  payload ? 'qty' AS qty_key_exists,
  jsonb_typeof(payload->'qty') AS qty_json_type,
  payload ? 'coupon_code' AS coupon_key_exists,
  jsonb_typeof(payload->'coupon_code') AS coupon_json_type,
  payload ? 'paid_delay_minutes' AS delay_key_exists,
  jsonb_typeof(payload->'paid_delay_minutes') AS delay_type
FROM dq_test_cases
WHERE case_id IN (
  'T11','T12','T13','T16','T20','T21','T23'
)
ORDER BY case_id;
~~~

T11: qty is a JSON string; T12: key qty exists and is JSON null; T13: key is absent so `payload->'qty'` returns SQL NULL. T16: optional coupon has the key with JSON null, which is **not** equivalent to absent. T20 lacks paid delay for PAID; T21 delay is JSON null; T23 PENDING has delay number 0 even though the contract requires it absent.

### 10.4. JSON-Level Domain Boundary Checks

~~~sql
SELECT
    case_id, payload->'qty' AS qty,
    payload->'unit_price_vnd' AS unit_price_vnd,
    payload->'paid_delay_minutes' AS paid_delay_minutes,
    expected_reason
FROM dq_test_cases
WHERE case_id IN (
  'T01','T02','T03','T06',
  'T07','T08','T09','T10','T22'
)
ORDER BY case_id;
~~~

Boundaries **qty=1,10**, **price=100,10000**, **paid_delay=0,60** are accepted. Just outside the boundaries, `qty=0/11, price=99/10001, delay=61` are rejected. Record-level tests must also verify **reason code** to ensure the validator fails for the intended rule rather than an unrelated error.

## 11. PostgreSQL: Helper for Integral JSON Numbers and Domains

Do not immediately cast JSON strings to numbers. A JSON number `2.0` can be accepted under this lesson's **integral-by-value policy** (mathematically equal to 2); `"2"` is a JSON string and is rejected. If business rules require a literal integer token (rejecting 2.0, 2e0), inspect the **raw lexical token** before converting to JSONB.

### 11.1. State-Returning Helper Instead of Boolean Only

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_integer_state(
    value_json JSONB,
    minimum_value NUMERIC,
    maximum_value NUMERIC
)
RETURNS TEXT
LANGUAGE SQL IMMUTABLE
AS $state$
    SELECT CASE
      WHEN value_json IS NULL THEN 'MISSING'
      WHEN jsonb_typeof(value_json)='null' THEN 'NULL'
      WHEN jsonb_typeof(value_json)<>'number'
        THEN 'TYPE_INVALID'
      WHEN (value_json #>> '{}')::NUMERIC <>
           trunc((value_json #>> '{}')::NUMERIC)
        THEN 'TYPE_INVALID'
      WHEN (value_json #>> '{}')::NUMERIC
           NOT BETWEEN minimum_value AND maximum_value
        THEN 'OUT_OF_RANGE'
      ELSE 'PASS'
    END;
$state$;
~~~

The MISSING state here means **SQL NULL was passed into the helper**. When called with `payload->'qty'`, it corresponds to an absent key. If the source stores SQL NULL for the entire payload, an independent root rule is needed; do not call that a missing field.

### 11.2. Helper Boundary Tests

~~~sql
SELECT
    pg_temp.dq_integer_state(
      '1'::jsonb,1,10
    ) AS exactly_min,
    pg_temp.dq_integer_state(
      '10'::jsonb,1,10
    ) AS exactly_max,
    pg_temp.dq_integer_state(
      '0'::jsonb,1,10
    ) AS below_min,
    pg_temp.dq_integer_state(
      '11'::jsonb,1,10
    ) AS above_max,
    pg_temp.dq_integer_state(
      '2.0'::jsonb,1,10
    ) AS integral_decimal,
    pg_temp.dq_integer_state(
      '2.5'::jsonb,1,10
    ) AS fractional,
    pg_temp.dq_integer_state(
      '"2"'::jsonb,1,10
    ) AS numeric_string,
    pg_temp.dq_integer_state(
      'null'::jsonb,1,10
    ) AS explicit_json_null,
    pg_temp.dq_integer_state(
      NULL::jsonb,1,10
    ) AS missing_value;
~~~

Expected in order: `PASS, PASS, OUT_OF_RANGE, OUT_OF_RANGE, PASS, TYPE_INVALID, TYPE_INVALID, NULL, MISSING`. A test using boolean `number >= minimum` cannot distinguish all these outcome classes.

### 11.3. Accurate Classification and Evaluator Errors

PostgreSQL `NUMERIC` avoids floating-point errors in monetary arithmetic. Still:

- Domain bounds remain necessary to prevent overflow in downstream applications/integers.
- For syntactically invalid JSON text, parsing can fail **before the helper runs**; that is a raw parser-layer failure.
- If the database times out accessing a reference, **do not classify as invalid payload**; classify as `ERROR_EVALUATING`.
- If PostgreSQL/Jackson disagree on number rules, adjust the contract/parser or update code so both enforce identical semantics.
- A passing helper test does not prove the record passes; business combinations and totals must still run.

## 12. PostgreSQL: Validator Combining Domain, Missingness, and Business Conditions

### 12.1. Multi-Issue Function with JSONPath

The following function accepts a JSONB payload, returning **0 rows** when all v1 contract checks pass or multiple rows `(reason_code, json_path)` on violation. Using `pg_temp` restricts scope to the example session.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.dq_validate_order(
    p JSONB
)
RETURNS TABLE (
    reason_code TEXT,
    json_path TEXT
)
LANGUAGE plpgsql
AS $dq_order$
DECLARE
    r RECORD;
    field_name TEXT;
    numeric_state TEXT;
    issue_count INTEGER := 0;
    v_status TEXT;
    v_tier TEXT;
    v_coupon TEXT;
    v_qty NUMERIC;
    v_price NUMERIC;
    v_discount NUMERIC;
    v_declared NUMERIC;
    gross NUMERIC;
    expected_discount NUMERIC := 0;
    expected_total NUMERIC;
BEGIN
    IF jsonb_typeof(p) IS DISTINCT FROM 'object' THEN
        reason_code := 'ROOT_NOT_OBJECT';
        json_path := '$';
        RETURN NEXT;
        RETURN;
    END IF;

    -- Strict root schema, record every unknown key.
    FOR field_name IN SELECT jsonb_object_keys(p)
    LOOP
        IF field_name NOT IN (
            'order_id','status','tier','qty',
            'unit_price_vnd','discount_vnd',
            'declared_total_vnd','coupon_code',
            'paid_delay_minutes'
        ) THEN
            reason_code := 'UNEXPECTED_FIELD';
            json_path := '$.' || field_name;
            RETURN NEXT;
            issue_count := issue_count + 1;
        END IF;
    END LOOP;

    -- Order identity must be a business-key-shaped string.
    IF NOT (p ? 'order_id') THEN
        reason_code := 'MISSING_ORDER_ID';
        json_path := '$.order_id';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'order_id') <> 'string'
       OR (p->>'order_id') !~ '^O[0-9]{3}$' THEN
        reason_code := 'ORDER_ID_INVALID';
        json_path := '$.order_id';
        RETURN NEXT;
        issue_count := issue_count + 1;
    END IF;

    -- Required enum status, with explicit null separate.
    IF NOT (p ? 'status') THEN
        reason_code := 'MISSING_STATUS';
        json_path := '$.status';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'status')='null' THEN
        reason_code := 'STATUS_NULL';
        json_path := '$.status';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'status') <> 'string'
       OR (p->>'status') NOT IN (
           'PAID','PENDING','CANCELLED'
       ) THEN
        reason_code := 'STATUS_INVALID';
        json_path := '$.status';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSE
        v_status := p->>'status';
    END IF;

    IF NOT (p ? 'tier') THEN
        reason_code := 'MISSING_TIER';
        json_path := '$.tier';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'tier')='null' THEN
        reason_code := 'TIER_NULL';
        json_path := '$.tier';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSIF jsonb_typeof(p->'tier') <> 'string'
       OR (p->>'tier') NOT IN ('STANDARD','VIP') THEN
        reason_code := 'TIER_INVALID';
        json_path := '$.tier';
        RETURN NEXT;
        issue_count := issue_count + 1;
    ELSE
        v_tier := p->>'tier';
    END IF;

    -- Validate numeric fields WITHOUT string coercion.
    FOR r IN
        SELECT *
        FROM (VALUES
          ('qty'::text,1::numeric,10::numeric,'QTY'::text),
          ('unit_price_vnd',100::numeric,10000::numeric,'PRICE'),
          ('discount_vnd',0::numeric,100000::numeric,'DISCOUNT'),
          ('declared_total_vnd',0::numeric,100000::numeric,
             'DECLARED_TOTAL')
        ) AS x(field_name,min_allowed,max_allowed,prefix)
    LOOP
        numeric_state := pg_temp.dq_integer_state(
            p->r.field_name,
            r.min_allowed,
            r.max_allowed
        );
        IF numeric_state <> 'PASS' THEN
            IF numeric_state='MISSING' THEN
                reason_code := 'MISSING_' || r.prefix;
            ELSE
                reason_code :=
                    r.prefix || '_' || numeric_state;
            END IF;
            json_path := '$.' || r.field_name;
            RETURN NEXT;
            issue_count := issue_count + 1;
        ELSE
            CASE r.field_name
              WHEN 'qty'
                THEN v_qty := (p->>'qty')::numeric;
              WHEN 'unit_price_vnd'
                THEN v_price :=
                    (p->>'unit_price_vnd')::numeric;
              WHEN 'discount_vnd'
                THEN v_discount :=
                    (p->>'discount_vnd')::numeric;
              WHEN 'declared_total_vnd'
                THEN v_declared :=
                    (p->>'declared_total_vnd')::numeric;
            END CASE;
        END IF;
    END LOOP;

    -- Optional coupon: missing is allowed; explicit null is not.
    IF p ? 'coupon_code' THEN
        IF jsonb_typeof(p->'coupon_code')='null' THEN
            reason_code := 'COUPON_NULL';
            json_path := '$.coupon_code';
            RETURN NEXT;
            issue_count := issue_count + 1;
        ELSIF jsonb_typeof(p->'coupon_code') <> 'string'
           OR (p->>'coupon_code') NOT IN (
              'SAVE50','VIP10'
           ) THEN
            reason_code := 'COUPON_INVALID';
            json_path := '$.coupon_code';
            RETURN NEXT;
            issue_count := issue_count + 1;
        ELSE
            v_coupon := p->>'coupon_code';
        END IF;
    END IF;

    -- Payment delay is required for PAID, forbidden otherwise.
    IF v_status='PAID' THEN
        numeric_state := pg_temp.dq_integer_state(
            p->'paid_delay_minutes',0,60
        );
        IF numeric_state <> 'PASS' THEN
            IF numeric_state='MISSING' THEN
                reason_code := 'MISSING_PAID_DELAY';
            ELSIF numeric_state='NULL' THEN
                reason_code := 'PAID_DELAY_NULL';
            ELSE
                reason_code :=
                    'PAID_DELAY_' || numeric_state;
            END IF;
            json_path := '$.paid_delay_minutes';
            RETURN NEXT;
            issue_count := issue_count + 1;
        END IF;
    ELSIF v_status IN ('PENDING','CANCELLED') THEN
        IF p ? 'paid_delay_minutes' THEN
            reason_code := 'UNEXPECTED_PAID_DELAY';
            json_path := '$.paid_delay_minutes';
            RETURN NEXT;
            issue_count := issue_count + 1;
        END IF;
    END IF;

    -- Incomplete/invalid structural inputs cannot feed arithmetic.
    IF issue_count > 0 THEN
        RETURN;
    END IF;

    gross := v_qty * v_price;

    IF v_discount > gross THEN
        reason_code := 'DISCOUNT_EXCEEDS_GROSS';
        json_path := '$.discount_vnd';
        RETURN NEXT;
        RETURN;
    END IF;

    -- Cross-field gates ordered by status, tier, threshold, amount.
    IF v_status IN ('PENDING','CANCELLED')
       AND v_coupon IS NOT NULL THEN
        reason_code := 'COUPON_NOT_ALLOWED_FOR_STATUS';
        json_path := '$.coupon_code';
        RETURN NEXT;
        RETURN;
    END IF;

    IF v_coupon='SAVE50' THEN
        IF v_tier<>'STANDARD' THEN
            reason_code := 'COUPON_TIER_MISMATCH';
            json_path := '$.tier';
            RETURN NEXT;
            RETURN;
        ELSIF gross<500 THEN
            reason_code := 'COUPON_MIN_GROSS_NOT_MET';
            json_path := '$.coupon_code';
            RETURN NEXT;
            RETURN;
        END IF;
        expected_discount := 50;

    ELSIF v_coupon='VIP10' THEN
        IF v_tier<>'VIP' THEN
            reason_code := 'COUPON_TIER_MISMATCH';
            json_path := '$.tier';
            RETURN NEXT;
            RETURN;
        ELSIF gross<1000 THEN
            reason_code := 'COUPON_MIN_GROSS_NOT_MET';
            json_path := '$.coupon_code';
            RETURN NEXT;
            RETURN;
        END IF;
        expected_discount := floor(gross / 10);
    END IF;

    IF v_status IN ('PENDING','CANCELLED')
       AND v_discount <> 0 THEN
        reason_code := 'DISCOUNT_MUST_BE_ZERO_FOR_NONPAID';
        json_path := '$.discount_vnd';
        RETURN NEXT;
        RETURN;
    END IF;

    IF v_discount <> expected_discount THEN
        reason_code := 'DISCOUNT_MISMATCH';
        json_path := '$.discount_vnd';
        RETURN NEXT;
        RETURN;
    END IF;

    expected_total := CASE
        WHEN v_status='CANCELLED' THEN 0
        WHEN v_status='PENDING' THEN gross
        ELSE gross - v_discount
    END;

    IF v_declared <> expected_total THEN
        reason_code := 'TOTAL_MISMATCH';
        json_path := '$.declared_total_vnd';
        RETURN NEXT;
    END IF;
END;
$dq_order$;
~~~

### 12.2. Why Does Order Matter?

- For T12 (JSON null qty), the helper returns `NULL`, emits `QTY_NULL`, and **does not** perform multiplication on the missing value.
- For T13 (missing qty key), the helper returns `MISSING` and emits `MISSING_QTY`.
- For T21 (JSON null delay), it emits `PAID_DELAY_NULL`; for T20 (missing delay), `MISSING_PAID_DELAY`.
- For T23 (PENDING with delay number 0), `UNEXPECTED_PAID_DELAY`; 0 is not treated as "equivalent to absent."
- For T25/T26, tier mismatch is caught **before** evaluating thresholds/discounts.
- For T27/T28, minimum gross threshold is caught before discount mismatch.
- For T29/T30, discount mismatch is checked before declared total mismatch.
- For T31/T32, structure/discount pass so `TOTAL_MISMATCH` is finally emitted.
- If one field fails schema checks, the function still collects errors on other independent fields; it only **halts cross-field arithmetic** when prerequisite inputs are invalid.

This function does **not** by itself handle source completeness, duplicate source events, or reference network errors. Those belong to separate rules/gates that must be tested independently.

## 13. PostgreSQL: Running Golden Assertions and Computing Correct Denominators

### 13.1. Storing Actual Issues and Decisions

~~~sql
CREATE TEMP VIEW dq_actual_issues AS
SELECT
    c.case_id,
    i.reason_code,
    i.json_path
FROM dq_test_cases AS c
CROSS JOIN LATERAL pg_temp.dq_validate_order(
    c.payload
) AS i;

CREATE TEMP VIEW dq_actual_decisions AS
SELECT
    c.case_id,
    COUNT(i.reason_code) AS issue_count,
    CASE
      WHEN COUNT(i.reason_code)=0 THEN 'PASS'
      ELSE 'FAIL'
    END AS actual_decision,
    MIN(i.reason_code) AS actual_reason
FROM dq_test_cases AS c
LEFT JOIN dq_actual_issues AS i
  ON i.case_id=c.case_id
GROUP BY c.case_id;
~~~

Important: the decision view starts from **all test cases**. The `dq_validate_order` function returns zero rows on PASS; using the issues view alone as the denominator would make all six PASS cases vanish.

### 13.2. Comparing Actual vs. Expected, Not Just Totals

~~~sql
SELECT
    c.case_id,
    c.expected_decision,
    d.actual_decision,
    c.expected_reason,
    d.actual_reason,
    d.issue_count,
    (
      c.expected_decision=d.actual_decision
      AND c.expected_reason
          IS NOT DISTINCT FROM d.actual_reason
      AND d.issue_count=CASE
          WHEN c.expected_decision='PASS' THEN 0
          ELSE 1
      END
    ) AS golden_match
FROM dq_test_cases AS c
JOIN dq_actual_decisions AS d
  ON d.case_id=c.case_id
ORDER BY c.case_id;
~~~

For **fixtures T01–T32**, every `golden_match` must be TRUE. If a negative test is rejected for a **different reason**, that is still a **regression failure** and must not pass merely because the record-level FAIL matches.

### 13.3. Verifying Row Conservation and Issue Counts

~~~sql
SELECT
    COUNT(*) AS case_count,
    COUNT(*) FILTER (
      WHERE actual_decision='PASS'
    ) AS actual_pass,
    COUNT(*) FILTER (
      WHERE actual_decision='FAIL'
    ) AS actual_fail,
    SUM(issue_count) AS issue_rows
FROM dq_actual_decisions;
~~~

Expected:

~~~text
case_count=32
actual_pass=6
actual_fail=26
issue_rows=26
~~~

Each negative fixture is designed with **one primary error**, hence issue_rows=26 in this set; **in production a single record can have multiple issues**, so never treat `SUM(issue_count)=COUNT(FAIL)` as an invariant law.

### 13.4. Query to Inspect Mismatches Before Release

~~~sql
WITH checks AS (
    SELECT c.case_id,
           c.expected_decision, d.actual_decision,
           c.expected_reason, d.actual_reason,
           d.issue_count
    FROM dq_test_cases AS c
    LEFT JOIN dq_actual_decisions AS d
      ON d.case_id=c.case_id
)
SELECT *
FROM checks
WHERE actual_decision IS NULL
   OR expected_decision
      IS DISTINCT FROM actual_decision
   OR expected_reason
      IS DISTINCT FROM actual_reason
   OR issue_count IS DISTINCT FROM
      CASE WHEN expected_decision='PASS' THEN 0 ELSE 1 END
ORDER BY case_id;
~~~

Expected result: **0 rows**. If a mismatch appears, inspect the exact case, rule version, null semantics, and oracle; never "fix" it by altering expected results to match actual.

### 13.5. Financial Totals of the Accepted Subset

~~~sql
WITH accepted AS MATERIALIZED (
    SELECT
        c.case_id,
        c.payload
    FROM dq_test_cases AS c
    JOIN dq_actual_decisions AS a
      ON a.case_id=c.case_id
    WHERE a.actual_decision='PASS'
)
SELECT
    COUNT(*) AS accepted_orders,
    COUNT(*) FILTER (
        WHERE payload->>'status'='PAID'
    ) AS accepted_paid_orders,
    SUM(
      (payload->>'declared_total_vnd')::NUMERIC
    ) AS sum_accepted_declared_vnd,
    SUM(
      (payload->>'declared_total_vnd')::NUMERIC
    ) FILTER (
      WHERE payload->>'status'='PAID'
    ) AS paid_payable_vnd
FROM accepted;
~~~

Expected: **6 accepted orders**, **4 PAID orders**, **11,550 VND across accepted orders of all statuses**, **11,450 VND for PAID only**. Separate `PENDING quote` from collected cash.

### 13.6. Do Not Treat Fixture Expectations as an Independent Business Reference

To verify financial accuracy against a ledger, use a reference table backed by upstream evidence:

~~~sql
CREATE TEMP TABLE dq_paid_ledger_reference (
    order_id TEXT PRIMARY KEY,
    paid_amount_vnd NUMERIC(20,0) NOT NULL,
    reference_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_paid_ledger_reference VALUES
 ('O001',100,'ledger-demo-v1'),
 ('O002',450,'ledger-demo-v1'),
 ('O003',900,'ledger-demo-v1'),
 ('O006',10000,'ledger-demo-v1');

WITH paid AS MATERIALIZED (
  SELECT
    c.payload->>'order_id' AS order_id,
    (c.payload->>'declared_total_vnd')::NUMERIC AS payable
  FROM dq_test_cases AS c
  JOIN dq_actual_decisions AS a
    ON a.case_id=c.case_id
  WHERE a.actual_decision='PASS'
    AND c.payload->>'status'='PAID'
)
SELECT p.order_id,p.payable,
       l.paid_amount_vnd,
       CASE
         WHEN l.order_id IS NULL
           THEN 'HOLD_REFERENCE_NOT_FOUND'
         WHEN p.payable=l.paid_amount_vnd
           THEN 'REFERENCE_MATCH'
         ELSE 'HOLD_ACCURACY_MISMATCH'
       END AS reconciliation
FROM paid AS p
LEFT JOIN dq_paid_ledger_reference AS l
  ON l.order_id=p.order_id
ORDER BY p.order_id;
~~~

Expected: **4 REFERENCE_MATCH** against the simulated snapshot. Real systems must verify ledger completeness/as-of/availability and authorization; a mock table does not mean real data is certified.

## 14. Extended SQL Tests Beyond the 32 Fixtures

The following cases do **not** change the denominator of 32, because they are passed directly into the validator function or test the surrounding environment.

### 14.1. Fractional Decimal, Unknown Coupon, Extra Field, Discount Exceeding Gross

~~~sql
-- Qty 1.5: TYPE_INVALID, no rounding.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1.5,
    "unit_price_vnd":100,"discount_vnd":0,
    "paid_delay_minutes":0,"declared_total_vnd":100}'::jsonb
);

-- Coupon absent from v1: COUPON_INVALID.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1,
    "unit_price_vnd":100,"coupon_code":"SAVE20",
    "discount_vnd":0,"paid_delay_minutes":0,
    "declared_total_vnd":100}'::jsonb
);

-- Unknown root field: UNEXPECTED_FIELD.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1,
    "unit_price_vnd":100,"discount_vnd":0,
    "paid_delay_minutes":0,"declared_total_vnd":100,
    "debug":true}'::jsonb
);

-- Discount > gross but within global allowed range.
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099","status":"PAID",
    "tier":"STANDARD","qty":1,
    "unit_price_vnd":100,"discount_vnd":101,
    "paid_delay_minutes":0,"declared_total_vnd":0}'::jsonb
);
~~~

Expected respectively: `QTY_TYPE_INVALID`, `COUPON_INVALID`, `UNEXPECTED_FIELD`, `DISCOUNT_EXCEEDS_GROSS`. In the last case, `discount=101` stays within global range [0,100000] yet exceeds **gross=100**; that is a **cross-field condition**, not a numeric type error.

### 14.2. A Record with Multiple Faults

~~~sql
SELECT *
FROM pg_temp.dq_validate_order(
  '{"order_id":"O099",
    "status":"PAID",
    "tier":"STANDARD",
    "qty":null,
    "unit_price_vnd":"100",
    "discount_vnd":0,
    "paid_delay_minutes":null,
    "declared_total_vnd":100}'::jsonb
);
~~~

Expected multiple independent faults: `QTY_NULL`, `PRICE_TYPE_INVALID`, `PAID_DELAY_NULL`. Total and coupon rules must be treated as **not evaluable** due to missing valid inputs; never fabricate a spurious `TOTAL_MISMATCH`.

### 14.3. Non-Object Root and Parser Errors

~~~sql
SELECT *
FROM pg_temp.dq_validate_order(
  'null'::jsonb
);
~~~

Expected: `ROOT_NOT_OBJECT`. For syntactically broken JSON text, failure occurs when the parser executes `::jsonb`; production must catch `INVALID_JSON_SYNTAX` at ingress/quarantine and preserve raw bytes, rather than expecting the JSONB validator to repair syntax.

### 14.4. Source Duplicates and Delivery Replay

The 32 fixtures have 32 distinct order IDs. In production, an **identical** resent source event ID should be idempotently skipped; a source event ID with a different payload is a **conflict** or a valid versioned source correction. Never handle this simply via `SELECT DISTINCT order_id` because one order can undergo multiple lifecycle events.

Test the source ledger separately:

~~~text
(source=A,event_id=EV-100,revision=1,payload_hash=h1)
(source=A,event_id=EV-100,revision=1,payload_hash=h1)
  -> IDENTICAL_REPLAY, no second effect

(source=A,event_id=EV-100,revision=1,payload_hash=h2)
  -> EVENT_ID_PAYLOAD_CONFLICT, HOLD

(source=A,event_id=EV-100,revision=2,payload_hash=h3)
  -> NEW_REVISION if source contract authorizes revisions
~~~

These scenarios belong to **uniqueness/consistency** and must not be ignored merely because all 32 root-level tests pass.

## 15. Java 17 + Jackson: Validator for the Exact 32 Golden Fixtures

### 15.1. Choosing the Test Structure

Java SE 17 does not bundle a standard JSON parser. This example uses **Jackson Databind 2.x**, `JsonNode`, and `BigDecimal`. In a Maven project, declare an organization-approved dependency, for example:

~~~xml
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.3</version>
</dependency>
~~~

This is an **example library version**, not a claim that it is the latest release; check security/compatibility before deploying. Save the following class as `QualityBoundaryRules.java`. It uses the same 32 JSON fixtures as the SQL section, not production data.

### 15.2. Complete Java 17 Code

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QualityBoundaryRules {
    static final Set<String> ALLOWED_FIELDS = Set.of(
        "order_id","status","tier","qty","unit_price_vnd",
        "discount_vnd","declared_total_vnd",
        "coupon_code","paid_delay_minutes"
    );
    static final Set<String> STATUSES =
        Set.of("PAID","PENDING","CANCELLED");
    static final Set<String> TIERS =
        Set.of("STANDARD","VIP");
    static final Set<String> COUPONS =
        Set.of("SAVE50","VIP10");

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal ONE = BigDecimal.ONE;
    static final BigDecimal TEN = new BigDecimal("10");
    static final BigDecimal HUNDRED = new BigDecimal("100");
    static final BigDecimal FIFTY = new BigDecimal("50");
    static final BigDecimal FIVE_HUNDRED =
        new BigDecimal("500");
    static final BigDecimal THOUSAND =
        new BigDecimal("1000");

    record Fixture(
        String id,
        String json,
        String expectedDecision,
        String expectedReason
    ) {}

    record Issue(String code, String path) {}

    record Result(List<Issue> issues) {
        String decision() {
            return issues.isEmpty() ? "PASS" : "FAIL";
        }
        String primaryReason() {
            return issues.isEmpty() ? null :
                issues.get(0).code();
        }
    }

    static void fail(
        List<Issue> issues, String code, String path
    ) {
        issues.add(new Issue(code,path));
    }

    static BigDecimal checkNumber(
        JsonNode root,
        String field,
        BigDecimal min,
        BigDecimal max,
        String prefix,
        List<Issue> issues
    ) {
        JsonNode node=root.get(field);
        if (node==null) {
            fail(issues,"MISSING_"+prefix,"$."+field);
            return null;
        }
        if (node.isNull()) {
            fail(issues,prefix+"_NULL","$."+field);
            return null;
        }
        if (!node.isNumber()) {
            fail(issues,prefix+"_TYPE_INVALID","$."+field);
            return null;
        }
        BigDecimal n=node.decimalValue();
        if (n.stripTrailingZeros().scale()>0) {
            fail(issues,prefix+"_TYPE_INVALID","$."+field);
            return null;
        }
        if (n.compareTo(min)<0 || n.compareTo(max)>0) {
            fail(issues,prefix+"_OUT_OF_RANGE","$."+field);
            return null;
        }
        return n;
    }

    static String checkEnum(
        JsonNode root,
        String field,
        Set<String> allowed,
        String prefix,
        List<Issue> issues
    ) {
        JsonNode n=root.get(field);
        if (n==null) {
            fail(issues,"MISSING_"+prefix,"$."+field);
            return null;
        }
        if (n.isNull()) {
            fail(issues,prefix+"_NULL","$."+field);
            return null;
        }
        if (!n.isTextual() || !allowed.contains(n.asText())) {
            fail(issues,prefix+"_INVALID","$."+field);
            return null;
        }
        return n.asText();
    }

    static Result validate(JsonNode root) {
        List<Issue> issues=new ArrayList<>();

        if (root==null || !root.isObject()) {
            fail(issues,"ROOT_NOT_OBJECT","$");
            return new Result(List.copyOf(issues));
        }

        Iterator<String> fields=root.fieldNames();
        while (fields.hasNext()) {
            String field=fields.next();
            if (!ALLOWED_FIELDS.contains(field)) {
                fail(issues,"UNEXPECTED_FIELD","$."+field);
            }
        }

        JsonNode id=root.get("order_id");
        if (id==null) {
            fail(issues,"MISSING_ORDER_ID","$.order_id");
        } else if (!id.isTextual()
            || !id.asText().matches("O[0-9]{3}")) {
            fail(issues,"ORDER_ID_INVALID","$.order_id");
        }

        String status=checkEnum(
            root,"status",STATUSES,"STATUS",issues);
        String tier=checkEnum(
            root,"tier",TIERS,"TIER",issues);

        BigDecimal qty=checkNumber(
            root,"qty",ONE,TEN,"QTY",issues);
        BigDecimal price=checkNumber(
            root,"unit_price_vnd",HUNDRED,
            new BigDecimal("10000"),"PRICE",issues);
        BigDecimal discount=checkNumber(
            root,"discount_vnd",ZERO,
            new BigDecimal("100000"),"DISCOUNT",issues);
        BigDecimal declared=checkNumber(
            root,"declared_total_vnd",ZERO,
            new BigDecimal("100000"),"DECLARED_TOTAL",issues);

        String coupon=null;
        JsonNode couponNode=root.get("coupon_code");
        if (couponNode!=null) {
            if (couponNode.isNull()) {
                fail(issues,"COUPON_NULL","$.coupon_code");
            } else if (!couponNode.isTextual()
                || !COUPONS.contains(couponNode.asText())) {
                fail(issues,"COUPON_INVALID","$.coupon_code");
            } else {
                coupon=couponNode.asText();
            }
        }

        if ("PAID".equals(status)) {
            checkNumber(
                root,"paid_delay_minutes",ZERO,
                new BigDecimal("60"),
                "PAID_DELAY",issues);
        } else if ("PENDING".equals(status)
            || "CANCELLED".equals(status)) {
            if (root.has("paid_delay_minutes")) {
                fail(issues,"UNEXPECTED_PAID_DELAY",
                    "$.paid_delay_minutes");
            }
        }

        // Prevent fake arithmetic errors from invalid input.
        if (!issues.isEmpty()) {
            return new Result(List.copyOf(issues));
        }

        BigDecimal gross=qty.multiply(price);
        if (discount.compareTo(gross)>0) {
            fail(issues,"DISCOUNT_EXCEEDS_GROSS",
                "$.discount_vnd");
            return new Result(List.copyOf(issues));
        }

        if (!"PAID".equals(status) && coupon!=null) {
            fail(issues,"COUPON_NOT_ALLOWED_FOR_STATUS",
                "$.coupon_code");
            return new Result(List.copyOf(issues));
        }

        BigDecimal expectedDiscount=ZERO;
        if ("SAVE50".equals(coupon)) {
            if (!"STANDARD".equals(tier)) {
                fail(issues,"COUPON_TIER_MISMATCH",
                    "$.tier");
                return new Result(List.copyOf(issues));
            }
            if (gross.compareTo(FIVE_HUNDRED)<0) {
                fail(issues,"COUPON_MIN_GROSS_NOT_MET",
                    "$.coupon_code");
                return new Result(List.copyOf(issues));
            }
            expectedDiscount=FIFTY;

        } else if ("VIP10".equals(coupon)) {
            if (!"VIP".equals(tier)) {
                fail(issues,"COUPON_TIER_MISMATCH",
                    "$.tier");
                return new Result(List.copyOf(issues));
            }
            if (gross.compareTo(THOUSAND)<0) {
                fail(issues,"COUPON_MIN_GROSS_NOT_MET",
                    "$.coupon_code");
                return new Result(List.copyOf(issues));
            }
            expectedDiscount=gross.divide(
                TEN,0,RoundingMode.FLOOR);
        }

        if (!"PAID".equals(status)
            && discount.compareTo(ZERO)!=0) {
            fail(issues,
                "DISCOUNT_MUST_BE_ZERO_FOR_NONPAID",
                "$.discount_vnd");
            return new Result(List.copyOf(issues));
        }

        if (discount.compareTo(expectedDiscount)!=0) {
            fail(issues,"DISCOUNT_MISMATCH",
                "$.discount_vnd");
            return new Result(List.copyOf(issues));
        }

        BigDecimal expectedTotal =
            "CANCELLED".equals(status) ? ZERO :
            "PENDING".equals(status) ? gross :
            gross.subtract(discount);

        if (declared.compareTo(expectedTotal)!=0) {
            fail(issues,"TOTAL_MISMATCH",
                "$.declared_total_vnd");
        }
        return new Result(List.copyOf(issues));
    }

    static List<Fixture> fixtures() {
        return List.of(
        new Fixture("T01", "{\"order_id\":\"O001\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "PASS", null),
        new Fixture("T02", "{\"order_id\":\"O002\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":50,\"paid_delay_minutes\":60,\"declared_total_vnd\":450,\"coupon_code\":\"SAVE50\"}", "PASS", null),
        new Fixture("T03", "{\"order_id\":\"O003\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":10,\"unit_price_vnd\":100,\"discount_vnd\":100,\"paid_delay_minutes\":15,\"declared_total_vnd\":900,\"coupon_code\":\"VIP10\"}", "PASS", null),
        new Fixture("T04", "{\"order_id\":\"O004\",\"status\":\"PENDING\",\"tier\":\"VIP\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":100}", "PASS", null),
        new Fixture("T05", "{\"order_id\":\"O005\",\"status\":\"CANCELLED\",\"tier\":\"STANDARD\",\"qty\":2,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":0}", "PASS", null),
        new Fixture("T06", "{\"order_id\":\"O006\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":1,\"unit_price_vnd\":10000,\"discount_vnd\":0,\"paid_delay_minutes\":60,\"declared_total_vnd\":10000}", "PASS", null),
        new Fixture("T07", "{\"order_id\":\"O007\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":0,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_OUT_OF_RANGE"),
        new Fixture("T08", "{\"order_id\":\"O008\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":11,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_OUT_OF_RANGE"),
        new Fixture("T09", "{\"order_id\":\"O009\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":99,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "PRICE_OUT_OF_RANGE"),
        new Fixture("T10", "{\"order_id\":\"O010\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":10001,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "PRICE_OUT_OF_RANGE"),
        new Fixture("T11", "{\"order_id\":\"O011\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":\"2\",\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_TYPE_INVALID"),
        new Fixture("T12", "{\"order_id\":\"O012\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":null,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "QTY_NULL"),
        new Fixture("T13", "{\"order_id\":\"O013\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "MISSING_QTY"),
        new Fixture("T14", "{\"order_id\":\"O014\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":null,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "DISCOUNT_NULL"),
        new Fixture("T15", "{\"order_id\":\"O015\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "MISSING_DISCOUNT"),
        new Fixture("T16", "{\"order_id\":\"O016\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100,\"coupon_code\":null}", "FAIL", "COUPON_NULL"),
        new Fixture("T17", "{\"order_id\":\"O017\",\"status\":\"PAID\",\"tier\":null,\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "TIER_NULL"),
        new Fixture("T18", "{\"order_id\":\"O018\",\"status\":\"PAID\",\"tier\":\"GOLD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "TIER_INVALID"),
        new Fixture("T19", "{\"order_id\":\"O019\",\"status\":\"REFUNDED\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "STATUS_INVALID"),
        new Fixture("T20", "{\"order_id\":\"O020\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":100}", "FAIL", "MISSING_PAID_DELAY"),
        new Fixture("T21", "{\"order_id\":\"O021\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":null,\"declared_total_vnd\":100}", "FAIL", "PAID_DELAY_NULL"),
        new Fixture("T22", "{\"order_id\":\"O022\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":61,\"declared_total_vnd\":100}", "FAIL", "PAID_DELAY_OUT_OF_RANGE"),
        new Fixture("T23", "{\"order_id\":\"O023\",\"status\":\"PENDING\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":100}", "FAIL", "UNEXPECTED_PAID_DELAY"),
        new Fixture("T24", "{\"order_id\":\"O024\",\"status\":\"CANCELLED\",\"tier\":\"STANDARD\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":0,\"coupon_code\":\"SAVE50\"}", "FAIL", "COUPON_NOT_ALLOWED_FOR_STATUS"),
        new Fixture("T25", "{\"order_id\":\"O025\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":50,\"paid_delay_minutes\":0,\"declared_total_vnd\":450,\"coupon_code\":\"SAVE50\"}", "FAIL", "COUPON_TIER_MISMATCH"),
        new Fixture("T26", "{\"order_id\":\"O026\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":10,\"unit_price_vnd\":100,\"discount_vnd\":100,\"paid_delay_minutes\":0,\"declared_total_vnd\":900,\"coupon_code\":\"VIP10\"}", "FAIL", "COUPON_TIER_MISMATCH"),
        new Fixture("T27", "{\"order_id\":\"O027\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":4,\"unit_price_vnd\":100,\"discount_vnd\":50,\"paid_delay_minutes\":0,\"declared_total_vnd\":350,\"coupon_code\":\"SAVE50\"}", "FAIL", "COUPON_MIN_GROSS_NOT_MET"),
        new Fixture("T28", "{\"order_id\":\"O028\",\"status\":\"PAID\",\"tier\":\"VIP\",\"qty\":9,\"unit_price_vnd\":100,\"discount_vnd\":90,\"paid_delay_minutes\":0,\"declared_total_vnd\":810,\"coupon_code\":\"VIP10\"}", "FAIL", "COUPON_MIN_GROSS_NOT_MET"),
        new Fixture("T29", "{\"order_id\":\"O029\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":5,\"unit_price_vnd\":100,\"discount_vnd\":49,\"paid_delay_minutes\":0,\"declared_total_vnd\":451,\"coupon_code\":\"SAVE50\"}", "FAIL", "DISCOUNT_MISMATCH"),
        new Fixture("T30", "{\"order_id\":\"O030\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":5,\"paid_delay_minutes\":0,\"declared_total_vnd\":95}", "FAIL", "DISCOUNT_MISMATCH"),
        new Fixture("T31", "{\"order_id\":\"O031\",\"status\":\"PAID\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"paid_delay_minutes\":0,\"declared_total_vnd\":99}", "FAIL", "TOTAL_MISMATCH"),
        new Fixture("T32", "{\"order_id\":\"O032\",\"status\":\"CANCELLED\",\"tier\":\"STANDARD\",\"qty\":1,\"unit_price_vnd\":100,\"discount_vnd\":0,\"declared_total_vnd\":100}", "FAIL", "TOTAL_MISMATCH")
        );
    }

    static ObjectNode copyFixture(
        ObjectMapper mapper, Fixture fixture
    ) throws Exception {
        return (ObjectNode) mapper.readTree(fixture.json())
            .deepCopy();
    }

    static void expectReason(
        JsonNode doc, String expected
    ) {
        Result r=validate(doc);
        if (r.issues().size()!=1
            || !expected.equals(r.primaryReason())) {
            throw new IllegalStateException(
                "Expected "+expected+" but got "+r.issues());
        }
    }

    static void additionalBoundaryTests(
        ObjectMapper mapper, List<Fixture> cases
    ) throws Exception {
        Fixture seed=cases.get(0); // T01, valid base.

        ObjectNode q0=copyFixture(mapper,seed);
        q0.put("qty",0);
        expectReason(q0,"QTY_OUT_OF_RANGE");

        ObjectNode q11=copyFixture(mapper,seed);
        q11.put("qty",11);
        expectReason(q11,"QTY_OUT_OF_RANGE");

        ObjectNode qNull=copyFixture(mapper,seed);
        qNull.putNull("qty");
        expectReason(qNull,"QTY_NULL");

        ObjectNode qMissing=copyFixture(mapper,seed);
        qMissing.remove("qty");
        expectReason(qMissing,"MISSING_QTY");

        ObjectNode qString=copyFixture(mapper,seed);
        qString.put("qty","2");
        expectReason(qString,"QTY_TYPE_INVALID");

        ObjectNode qFraction=copyFixture(mapper,seed);
        qFraction.put("qty",1.5);
        expectReason(qFraction,"QTY_TYPE_INVALID");

        ObjectNode delayed=copyFixture(mapper,seed);
        delayed.put("paid_delay_minutes",60);
        if (!validate(delayed).issues().isEmpty()) {
            throw new IllegalStateException(
                "Delay exactly 60 must PASS");
        }

        ObjectNode delayed61=copyFixture(mapper,seed);
        delayed61.put("paid_delay_minutes",61);
        expectReason(delayed61,
            "PAID_DELAY_OUT_OF_RANGE");

        ObjectNode missingDelay=copyFixture(mapper,seed);
        missingDelay.remove("paid_delay_minutes");
        expectReason(missingDelay,"MISSING_PAID_DELAY");

        ObjectNode nullCoupon=copyFixture(mapper,seed);
        nullCoupon.putNull("coupon_code");
        expectReason(nullCoupon,"COUPON_NULL");

        ObjectNode extra=copyFixture(mapper,seed);
        extra.put("debug",true);
        expectReason(extra,"UNEXPECTED_FIELD");

        ObjectNode overGross=copyFixture(mapper,seed);
        overGross.put("discount_vnd",101);
        overGross.put("declared_total_vnd",0);
        expectReason(overGross,"DISCOUNT_EXCEEDS_GROSS");

        ObjectNode pending=copyFixture(mapper,seed);
        pending.put("status","PENDING");
        pending.remove("paid_delay_minutes");
        if (!validate(pending).issues().isEmpty()) {
            throw new IllegalStateException(
                "PENDING with absent delay must PASS");
        }

        ObjectNode multiple=copyFixture(mapper,seed);
        multiple.putNull("qty");
        multiple.put("unit_price_vnd","100");
        multiple.putNull("paid_delay_minutes");
        if (validate(multiple).issues().size()!=3) {
            throw new IllegalStateException(
                "Independent errors must all be collected");
        }
    }

    public static void main(String[] args)
        throws Exception {
        ObjectMapper mapper=new ObjectMapper();
        mapper.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
        mapper.enable(
            DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);

        List<Fixture> cases=fixtures();
        if (cases.size()!=32) {
            throw new IllegalStateException("Fixture loss");
        }

        Set<String> seenCaseIds=new HashSet<>();
        int accepted=0;
        int rejected=0;
        int paidAccepted=0;
        BigDecimal acceptedTotal=ZERO;
        BigDecimal paidTotal=ZERO;
        Map<String,Integer> reasonCounts=new HashMap<>();

        for (Fixture f : cases) {
            if (!seenCaseIds.add(f.id())) {
                throw new IllegalStateException(
                    "Duplicate case ID "+f.id());
            }

            JsonNode root=mapper.readTree(f.json());
            Result actual=validate(root);
            String decision=actual.decision();
            String reason=actual.primaryReason();

            if (!f.expectedDecision().equals(decision)
                || (f.expectedReason()==null
                   ? reason!=null
                   : !f.expectedReason().equals(reason))
                || actual.issues().size()
                    != ("PASS".equals(f.expectedDecision())
                       ? 0:1)) {
                throw new IllegalStateException(
                    "Golden mismatch "+f.id()+": "
                    +actual.issues());
            }

            if ("PASS".equals(decision)) {
                accepted++;
                BigDecimal total=
                    root.get("declared_total_vnd")
                        .decimalValue();
                acceptedTotal=acceptedTotal.add(total);
                if ("PAID".equals(
                    root.get("status").asText())) {
                    paidAccepted++;
                    paidTotal=paidTotal.add(total);
                }
            } else {
                rejected++;
                reasonCounts.merge(
                    reason,1,Integer::sum);
            }
            System.out.printf(
                "%s expected=%s actual=%s reason=%s%n",
                f.id(),f.expectedDecision(),
                decision,reason);
        }

        if (accepted!=6 || rejected!=26
            || paidAccepted!=4
            || acceptedTotal.compareTo(
                new BigDecimal("11550"))!=0
            || paidTotal.compareTo(
                new BigDecimal("11450"))!=0
            || reasonCounts.values().stream()
                .mapToInt(Integer::intValue).sum()!=26) {
            throw new IllegalStateException(
                "Totals/counts golden failure");
        }

        additionalBoundaryTests(mapper,cases);

        System.out.printf(
            "FINAL raw=%d PASS=%d FAIL=%d PAID_PASS=%d "
              +"accepted_all=%s paid_only=%s%n",
            cases.size(),accepted,rejected,paidAccepted,
            acceptedTotal,paidTotal);
        System.out.println("Golden tests PASS");
    }
}
~~~

### 15.3. Expected Output

~~~text
T01 expected=PASS actual=PASS reason=null
T02 expected=PASS actual=PASS reason=null
T03 expected=PASS actual=PASS reason=null
T04 expected=PASS actual=PASS reason=null
T05 expected=PASS actual=PASS reason=null
T06 expected=PASS actual=PASS reason=null
T07 expected=FAIL actual=FAIL reason=QTY_OUT_OF_RANGE
...
T31 expected=FAIL actual=FAIL reason=TOTAL_MISMATCH
T32 expected=FAIL actual=FAIL reason=TOTAL_MISMATCH
FINAL raw=32 PASS=6 FAIL=26 PAID_PASS=4 accepted_all=11550 paid_only=11450
Golden tests PASS
~~~

### 15.4. Limitations of the Sample Program

- `checkNumber` validates JSON numbers **integral in value**, rejects JSON strings, and avoids `double` for monetary arithmetic. A stricter lexical-number policy must inspect raw tokens prior to parsing.
- The validator returns a **list of issues**, yet the example stops business arithmetic upon domain issues so it does not emit spurious `TOTAL_MISMATCH` errors caused by missing fields.
- `additionalBoundaryTests` tests cases outside the 32 fixtures without modifying the golden data.
- Java runs in memory; there is no durable source-event ledger, transaction, reference service, replay/concurrency handling, stream watermark, or external outbox. Do not infer "exactly once" from this example.
- An `ObjectMapper.readTree` exception on syntactically invalid raw JSON must be caught at ingestion, storing `INVALID_JSON_SYNTAX` and the raw pointer. Do not treat parser exceptions as business FAILs unless policy defines them that way.
- Contract PASS results **do not replace** independent financial references, source completeness, or publication authorization.

## 16. Designing Multi-Fault Testing, Rule Precedence, and Evidence Preservation

### 16.1. Rule DAG and Applicability Conditions

Constraints can be modeled as a **dependency graph**:

~~~mermaid
flowchart TD
    A["Raw JSON + event ID"] --> B["Root/field presence + JSON type"]
    B --> C{"All fields present and domain-valid?"}
    C -->|No| H["FAIL + path; dependent rules NOT_EVALUABLE"]
    C -->|Yes| D["gross = qty × unit_price"]
    D --> E["status/tier/coupon business gate"]
    E --> F{"Business rules PASS?"}
    F -->|No| H
    F -->|Yes| G["expected_total vs declared_total"]
    G --> I{"Internal total PASS?"}
    I -->|No| H
    I -->|Yes| J["Independent reference + source completeness"]
    J --> K{"Critical evidence gates PASS?"}
    K -->|Yes| L["READY_FOR_APPROVAL"]
    K -->|No| M["UNKNOWN/ERROR/HOLD"]
    H --> N["Quarantine/owner/correction"]
    M --> N
~~~

A `total_reconciles` rule depends on `qty,price,discount,status`. If qty is invalid, the total rule's status should be `NOT_EVALUABLE`, whereas the required qty check must be `FAIL`. This is why a **rule results** table separate from a single `is_valid` flag is needed.

### 16.2. Example of Multi-Rule Results

Using payload:

~~~json
{
  "order_id":"O099",
  "status":"PAID",
  "tier":"STANDARD",
  "qty":null,
  "unit_price_vnd":"100",
  "discount_vnd":0,
  "paid_delay_minutes":null,
  "declared_total_vnd":100
}
~~~

Reasonable output:

| Rule | Status | Reason / Path |
|---|---|---|
| `qty_presence/type` | FAIL | QTY_NULL, `$.qty` |
| `price_type` | FAIL | PRICE_TYPE_INVALID, `$.unit_price_vnd` |
| `paid_delay_presence/type` | FAIL | PAID_DELAY_NULL, `$.paid_delay_minutes` |
| `gross_computation` | NOT_EVALUABLE | Missing valid qty/price |
| `coupon_discount_rule` | NOT_EVALUABLE | No gross |
| `declared_total_check` | NOT_EVALUABLE | Cannot compute expected_total |
| **Record disposition** | **HOLD** | Retain raw + all errors |

**Common mistake:** applying `COALESCE(qty,0)` and `COALESCE(price,0)`, computing gross 0, and emitting a cascade of meaningless business failures. Exit safely or mark dependents NOT_EVALUABLE instead of treating defaults as real data.

### 16.3. Reason Ordering and Reproducibility

In single-fault negative cases, the primary reason is unambiguous. With multiple faults, a query using `MIN(reason_code)` to display a primary reason merely picks alphabetically, **not by business priority**. Production should store:

~~~text
rule_id, priority, dimension, severity,
applicability_status, evaluation_status,
reason_code, json_path, evidence_version
~~~

Retain **all failures**; the primary reason can be selected by versioned severity/priority. Never let HashMap or JSON object field iteration order determine random reasons across runs.

## 17. Property-Based Testing: Verifying Invariants Instead of Single Examples

### 17.1. Testing One Case Proves Very Little

Golden cases ensure known defects are caught. Yet with sources having hundreds of combinations, enumerating every value is infeasible. **Property-based testing (PBT)** generates many constraint-satisfying inputs and checks an *invariant*.

For example, with PAID, no coupon, tier STANDARD:

\[
1\le qty\le 10,\quad
100\le price\le 10000,\quad
0\le delay\le 60.
\]

When discount 0 and declared_total=qty×price, the validator **must PASS** (with valid required metadata and no unexpected fields). This property holds across many combinations of values.

### 17.2. Properties Worth Testing

| Property | Input Generation | Expected |
|---|---|---|
| **P1 — in-range** | qty∈[1,10], price∈[100,10000], delay∈[0,60] | PAID no coupon, discount 0, declared=gross → PASS |
| **P2 — below/above qty** | qty≤0 or qty≥11 | FAIL QTY_OUT_OF_RANGE if other fields valid |
| **P3 — integral token type** | qty as JSON string containing digits | FAIL QTY_TYPE_INVALID, no auto-parse |
| **P4 — coupon SAVE50** | STANDARD PAID, gross≥500, discount 50, total=gross−50 | PASS |
| **P5 — SAVE50 threshold** | STANDARD PAID, gross<500 | FAIL COUPON_MIN_GROSS_NOT_MET |
| **P6 — coupon VIP10** | VIP PAID, gross≥1000, discount=floor(gross/10) | PASS |
| **P7 — VIP10 mismatch** | Perturb valid discount by ±1 keeping all else intact | FAIL DISCOUNT_MISMATCH |
| **P8 — CANCELLED** | Coupon absent, delay absent, discount 0, total 0 | PASS even if gross>0 |
| **P9 — PENDING** | Coupon absent, delay absent, discount 0, total=gross | PASS, excluded from PAID revenue |
| **P10 — unknown coupon** | Coupon other than SAVE50/VIP10 | FAIL COUPON_INVALID |
| **P11 — deterministic** | Same payload, rule version, and evidence | Identical rule results and decision |
| **P12 — no silent repair** | JSON string/null for qty | Never turns PASS via defaults/trim |

PBT needs **shrinking**: when a random fault is found, the framework shrinks the input down to a readable counterexample, such as `qty=11` instead of a massive number.

### 17.3. Generating Test Data Without Breaking Other Conditions

To isolate testing `paid_delay=61`, the base payload must:

- Have status=PAID and complete fields.
- Have no coupon or a valid coupon.
- Have consistent qty/price/discount/total.
- Have no unexpected root fields.

If the generator creates a payload that simultaneously has `discount_vnd=null`, a record-level PASS/FAIL test could fail because of discount rather than delay. Use **constrained generators** and assert the **reason code**, rather than merely expecting rejection.

### 17.4. Suggested Java PBT Structure

Conceptual pattern (pseudocode, independent of any specific PBT library):

~~~java
for (int iteration=0; iteration<10000; iteration++) {
    int qty = randomIntegerInclusive(1,10);
    int price = randomIntegerInclusive(100,10000);
    int delay = randomIntegerInclusive(0,60);

    JsonNode record = buildPaidNoCoupon(
        qty, price, delay,
        qty * price
    );
    assertPass(validate(record));

    JsonNode changed = withQty(record, 11);
    assertReason(validate(changed), "QTY_OUT_OF_RANGE");
}
~~~

**Important note:** this snippet is a **test generator illustration**, not part of the standalone Java class in Section 15. Actual execution requires a framework such as jqwik/JUnit QuickCheck or a custom generator + assertions with seed/replay/shrinking and version pinning.

### 17.5. Seed, Reproducibility, and Coverage

Each property-based test run should record:
- Seed, generator version, rule version.
- Test count, distribution across each equivalence class.
- Shrunk counterexample.
- Source fixture ID / expected reason.
- Build artifact version and evaluator environment.

If CI fails on a seed, you can **replay the exact seed** to investigate. Never simply "re-run random tests" and assume the bug disappeared.

## 18. Metamorphic Testing: Controlled Data Transformations

When no independent oracle exists for every record, certain **transformation relations** must still hold.

### 18.1. Invariance and Expected Change

| Transformation from Valid Payload | Expected Relation |
|---|---|
| Change `order_id` from O001 to O099 matching regex | Decision stays PASS (ignoring external uniqueness) |
| Change qty 1→2, keep price 100, update total 100→200 | PASS without coupon |
| Change price 100→101, keep qty 1, update total 100→101 | PASS; amount increases by exactly 1 VND |
| Change PAID→PENDING, **drop paid_delay**, keep discount 0 and total=gross | PASS, excluded from PAID revenue |
| Change PAID→CANCELLED, **drop paid_delay**, keep discount 0, set total→0 | PASS, excluded from revenue |
| Change PAID delay 0→60 | Remains PASS |
| Change PAID delay 60→61 | FAIL PAID_DELAY_OUT_OF_RANGE |
| Change qty number 1→string "1" | FAIL QTY_TYPE_INVALID |
| Change optional coupon absent→JSON null | FAIL COUPON_NULL |
| Change SAVE50 gross 500→499 keeping other conditions valid | FAIL COUPON_MIN_GROSS_NOT_MET |
| Change VIP10 gross 1000→1001, recompute floor discount and total | PASS |
| Offset `declared_total_vnd` of a PAID PASS by +1 | FAIL TOTAL_MISMATCH |
| Add `debug` field to root | FAIL UNEXPECTED_FIELD under strict v1 |

A **metamorphic relation** must specify which companion fields change together to preserve other invariants. Changing qty without updating declared_total rightly yields FAIL — it tests total consistency rather than isolating the qty domain.

### 18.2. Testing One Unit Around Coupon Min Gross

To verify SAVE50 thresholds on both sides and equality, use PAID STANDARD, qty 1, and prices:

| Gross | Unit Price | Discount | Declared Total | Expected |
|---:|---:|---:|---:|---|
| 499 | 499 | 50 | 449 | **FAIL threshold** |
| **500** | **500** | 50 | 450 | **PASS** |
| 501 | 501 | 50 | 451 | **PASS** |

Similarly for VIP10, using qty 1:

| Gross | Declared Discount | Declared Total | Expected |
|---:|---:|---:|---|
| 999 | 99 | 900 | FAIL threshold |
| **1,000** | **100** | 900 | PASS |
| 1,001 | 100 (floor) | 901 | PASS |

All these prices stay inside the price domain [100,10000]. Testing **999 and 1001** offers finer precision than checking only T28 gross 900 and T03 gross 1000.

### 18.3. Transformations Must Respect Business Meaning

A metamorphic test must not assume switching tier STANDARD→VIP while keeping `SAVE50` stays PASS. It **must flip to FAIL** due to business rules. Likewise, adding a duplicate event should not raise revenue if it is an **identical replay**, whereas a *new legitimate source event* sharing the same order ID may need processing as a valid revision.

## 19. Mutation Testing: Knowing Whether Tests Actually Catch Bugs

### 19.1. Mutations Worth Testing

| Code Mutation | Injected Bug | Golden Case That Must Catch It |
|---|---|---|
| `qty >= 1` to `qty > 1` | Rejects exact min qty | T01 |
| `qty <= 10` to `qty < 10` | Rejects exact max qty | T03 |
| `price >= 100` to `price > 100` | Rejects exact min price | T01 |
| `price <= 10000` to `price < 10000` | Rejects exact max price | T06 |
| `delay <= 60` to `delay < 60` | Rejects minute 60 | T02/T06 |
| `delay <= 60` to `delay <= 61` | Accepts minute 61 | T22 |
| `gross >= 500` to `gross > 500` | Rejects SAVE50 right on threshold | T02 |
| `gross >= 1000` to `gross > 1000` | Rejects VIP10 right on threshold | T03 |
| Auto-cast string `"2"` to number | False acceptance on qty type | T11 |
| Remove JSON null branch, treat as missing | Wrong reason code | T12/T16/T21 |
| Remove tier constraint on coupons | Wrong-tier coupon PASSes | T25/T26 |
| Remove status constraint on coupons | CANCELLED with coupon PASSes | T24 |
| Remove exact discount comparison | Wrong discount accepted | T29/T30 |
| Remove total comparison | Wrong total accepted | T31/T32 |
| Use PAID total formula for CANCELLED | Rejects valid cancellation or accepts wrong one | T05/T32 |
| Count PENDING as PAID in revenue query | Overstates revenue | Check 11,450 vs. 11,550 |

A test **kills a mutation** when the faulty edit causes at least one assertion to fail. In this example, the table is a **test plan**, not the output of having executed a mutation framework.

### 19.2. Mutation Score Needs a Clear Denominator

\[
mutation\_score=
\frac{\#\mathrm{killed\ non\text{-}equivalent\ mutants}}
     {\#\mathrm{executed\ non\text{-}equivalent\ mutants}}.
\]

Do not count equivalent mutants indistinguishable under valid inputs as genuine gaps; review and exclude/document them. A suite with 100% line coverage can still leave many mutants alive when code executes without **strong enough assertions**.

### 19.3. Never Turn Mutation Testing into a Production Defect

Mutations run strictly in test environments, never altering production rules or live data tables. In particular, mutations relaxing coupons/discounts could cause financial impact if accidentally deployed; CI must enforce isolation and artifact promotion gates.

## 20. Multi-Layer Testing Organization in Pipelines

### 20.1. Data Quality Testing Pyramid

| Layer | Scope | Representative Cases |
|---|---|---|
| **Parser unit** | Raw bytes → typed JSON object | JSON syntax, duplicate keys, Unicode, number tokens |
| **Field validator unit** | One field at a time | qty min/max/null/string/fractional |
| **Business rule unit** | Normalized valid inputs | status × tier × coupon × threshold |
| **Record integration** | One root with all-rule-results | 32 golden fixtures, path/reason/priority |
| **Reference integration** | Querying independent systems | Reference match, key absent, timeout, stale |
| **Pipeline/ETL integration** | End-to-end batch or stream | Quarantine, checkpoint, replay, version |
| **Consumer contract** | Output tables/streams | PENDING excluded from PAID revenue, idempotency |
| **Operational SLO** | Monitoring over time | Scan coverage, error budgets, HOLD age |

Do not write a single `COUNT(*) WHERE amount IS NULL` query and consider business logic tested. Each layer guards against a distinct class of risk.

### 20.2. Contract Tests with Producers and Consumers

Producers must know:
- Standard JSON types, null policies, required fields, enums, and domains.
- Active rule version and rollout schedule.
- How to send corrections/revisions/source event IDs.
- Interpretation of reason codes and HOLD remediation paths.

Consumers must know:
- Whether `PASS` includes independent accuracy/reference checks yet.
- Whether the table holds PENDING quotes or PAID revenue.
- Whether provisional rows, corrections, and restatements exist.
- When evidence is missing, whether output is HOLDed or PROVISIONAL.
- Which denominators back freshness and quality SLOs.

### 20.3. Illustrative CI/CD Gate

A test build pipeline might execute:

~~~text
1. Parse/compile contract and validator.
2. Verify schema version and rule ID uniqueness.
3. Load immutable golden fixtures and expected decisions.
4. Run PostgreSQL golden test: mismatch count must be 0.
5. Run Java golden test: exact decision/reason matches.
6. Run boundary and combination tests.
7. Run property tests with pinned seed and generated corpus.
8. Run selected mutation tests, review surviving critical mutants.
9. Fault-inject reference timeout and evaluator failures.
10. Validate quarantine, checkpoint, idempotent replay.
11. Compare affected consumer materialization with expected outputs.
12. Publish artifact only after approved critical gates.
~~~

**Real systems** require release controls, isolated test environments, migrations, and rollback mechanisms; this lesson outlines the workflow rather than executing live CI on the authoring machine.

### 20.4. Regression When Changing Rules

Suppose max qty increases from 10 to 20 in contract v2:

- T08 qty 11 previously FAILed; afterward it passes **qty**, yet its total must still be recalculated. Do not simply flip T08's label to PASS while declared_total remains 100 and actual gross = 1100.
- Use a test fixture **with a matching total** for v2, or update payable/discount per contract.
- Diff the count of decision flips, affected sources/consumers, amount deltas, and false acceptance risk.
- Retain rule v1 for historical runs or apply an explicit restatement.
- Do not delete v1 golden cases if audits require reproducing pre-change results.

A business rule change does not mean upstream data "got better" or "got worse"; it may simply have changed the **definition of valid**.

## 21. SLIs/SLOs and Dashboards for the Testing Activity Itself

### 21.1. Metrics at the Right Grain

| SLI | Definition | Common Confusion |
|---|---|---|
| `raw_event_accounting_rate` | (delivered with disposition) / expected source events | Expected must be independent, never taken from processed counts |
| `fixture_exact_match_rate` | Exact decision + reason + issue count matches / golden fixtures | Do not compare PASS/FAIL only |
| `boundary_case_coverage` | Tested min/min±1/max±1 / applicable boundaries | Needs an owner-reviewed coverage table |
| `decision_table_coverage` | Tested priority business combinations / required combinations | Pairwise does not cover all AND clauses |
| `mcdc_condition_coverage` | Conditions with independent-effect evidence / applicable conditions | Must truly isolate the condition |
| `mutation_kill_rate` | Non-equivalent killed mutants / executed applicable mutants | Exclude equivalent mutants from denominator |
| `critical_false_accept_count` | Critical invalid cases ACCEPTed | Should have a hard test gate of 0 |
| `critical_false_reject_count` | Critical valid cases HOLDed | Guards against boundary false rejections |
| `unknown_rule_result_rate` | UNKNOWN/NOT_EVALUABLE / applicable rule attempts | Never coerce UNKNOWN to FAIL/PASS |
| `evaluator_error_rate` | ERROR / attempts | Infrastructure failure differs from data defect |
| `quarantine_rate` | HELD records / raw records | Report by source/version/cohort |
| `quarantine_resolution_age_p95` | P95 age of HOLD until resolution | Correction timeliness |
| `publication_delay_p95` | P95 publish_at−event_at or source_commit_at | State clock basis explicitly |
| `independent_reference_coverage` | Eligible records with source evidence / eligible records | Never infer accuracy from internal reconciliation |
| `duplication_conflict_count` | Same source event ID with conflicting payload | At exact identity scope |

### 21.2. Measurements of the Simulated Fixture Set

| Metric | Value |
|---|---:|
| Physical fixture roots | **32** |
| PASS exact expected | **6** |
| FAIL exact expected | **26** |
| Fixture golden disposition ratio | **6/32 = 18.75% PASS** |
| Fixture FAIL rate | **26/32 = 81.25%** |
| Total PASS declared/quote | **11,550 VND** |
| PASS PAID orders | **4** |
| PAID-only expected payable | **11,450 VND** |
| Exact golden mismatches | **0** (target when code is right) |
| Expected source event population | **Not provided** |
| Independent accuracy beyond 4 mock ledger rows | **Not verified** |

**81.25% FAIL is not a production defect rate** — the fixture intentionally concentrates negative cases. Operational SLIs must be measured over real production populations and cutoffs, never using a test suite's ratio to judge upstream source health.

### 21.3. Illustrative SLOs

You might set:

- **100% golden critical boundary/combination cases** must have exact matches before merge.
- **0 critical false acceptances** in the approved golden/contract suite.
- **0 UNKNOWN/ERROR** silently coerced to PASS for publication.
- **100% mismatches** carry case ID, rule/version, source, expected/actual, and root-cause owner.
- **100% quarantine events** carry raw pointer, reason, severity, owner, and replay/correction path.
- **100% corrections/re-evaluations** preserve as-was-known audit history and rule versions.
- **99% evaluator attempts** complete within the agreed technical timeout.

These thresholds are **illustrative design targets** and must be calibrated to business risk, CDEs, source volume, and consumer agreements. A data-error SLO must never be used to mask evaluator outages.

### 21.4. Rule-Level Denominators Differ from Record-Level Denominators

If one record has three FAILs, `rule_failures` is three while `held_records` is one. For status=PENDING records, the payment-delay range rule can be **NOT_APPLICABLE**. Thus:

- `COUNT(rule failure)` does not equal `COUNT(held order)`.
- `PASS / (PASS+FAIL)` differs from `PASS / all attempts` when UNKNOWN, ERROR, or N/A exist.
- `accepted/observed` is insufficient to infer `completeness of expected source universe`.
- Metrics require snapshot cutoff, source/rule/reference versions, grain, and sample counts.

## 22. Runbook: Investigating When Quality Testing Detects a Discrepancy

### 22.1. Diagnosing a Failing Golden Case

1. **Identify case/input:** `case_id`, original JSON/raw pointer, source event ID, business order ID, and snapshot.
2. **Lock versions:** business contract, rule set, reference snapshot, evaluator build, parser/numeric semantics.
3. **Record expected vs. actual:** record decision, primary reason, all rule statuses/JSONPaths, issue count.
4. **Verify test data:** does the negative case still isolate its target condition? Was payload modified on rerun?
5. **Check rule order:** was a type/null error masked by a dependent total error?
6. **Check SQL 3VL:** did a `NOT condition` filter drop UNKNOWN when filtering NULLs?
7. **Check exact thresholds:** equality bounds, integer vs. decimal, timezone if wall-clock times exist.
8. **Check combined conditions:** do status/tier/coupon/min gross/exact discount align?
9. **Check the oracle:** was expected backed by business approval or computed by an old implementation?
10. **Compare SQL and Java:** do both share null policies, numeric semantics, field parsing, and rule version?
11. **Check source/reference:** an HTTP 503 is ERROR, not a missing key; is the snapshot finalized/as-of?
12. **Separate source bugs from evaluator bugs:** reproduce with a frozen sample and alternate build.
13. **Assess impact:** is the mismatch false acceptance or false rejection; which CDEs/consumers are affected?
14. **Isolate before fixing:** HOLD publication if critical; do not manually patch raw data or golden labels.
15. **Fix implementation or contract:** every change needs versioning, review, and a changelog.
16. **Run regression:** exact 32 fixtures, boundary, mutation, property, negative/technical tests.
17. **Reconcile consumers:** PAID/PENDING/CANCELLED totals, paid ledger, and historical restatements.
18. **Log the incident:** root cause, owner, payload/evidence, policy versions, cutoff, affected event IDs.
19. **Add a golden vector:** add a case covering the exact failure class uncovered if coverage was missing.
20. **Release only when gates pass:** critical exact-match, source/reference evidence, and approvals.

### 22.2. Incident A — NULL Escaped via WHERE NOT

An engineer looked for invalid records using only:

~~~sql
WHERE NOT (qty BETWEEN 1 AND 10)
~~~

When qty is SQL NULL, the inner expression is UNKNOWN, and `NOT UNKNOWN` stays UNKNOWN, so `WHERE` **drops the record**. Remediation:

- Check missingness and JSON null in raw prior to casting.
- Emit `MISSING_QTY` or `QTY_NULL`.
- Test `qty=0/1/10/11` alongside missing/null/string/fractional.
- Do not use `COALESCE(qty,0)` unless the business authorized a default.
- Reconcile raw source counts with disposition counts so no event vanishes.

### 22.3. Incident B — PENDING with paid_delay=0 Still Accepted

A validator checked `paid_delay_minutes BETWEEN 0 AND 60` only when the field was present; since 0 falls in range, it let a PENDING order with delay pass the gate. However, the contract mandates that for PENDING this field **must not have the key**.

Diagnosis: distinguish **numeric domain when applicable** from **field presence condition**. T23 is the golden case catching this exact bug; it cannot be fixed by adjusting min/max bounds.

### 22.4. Incident C — VIP Used SAVE50 with Exact 50 Discount

T25 has tier VIP, coupon SAVE50, gross 500, discount 50, declared 450 — all internal arithmetic checks out. Yet the coupon's tier violates the STANDARD-only rule, so it must FAIL `COUPON_TIER_MISMATCH`.

**Internal amount accuracy cannot substitute for business condition consistency.** You need a decision table, not merely an arithmetic check on totals.

### 22.5. Incident D — Revenue Discrepancy of Exactly 100 VND

The accepted subset has declared total 11,550 while finance expected 11,450. The exact 100 VND delta is PENDING order T04:

- Summing all PASS orders: 11,550.
- Summing PAID PASS orders properly: 11,450.
- CANCELLED T05 contributes 0.

The root cause is **wrong population/status filter**, not a BigDecimal or coupon formula bug. Add a consumer contract test filtered to the PAID population rather than altering T04's amount.

### 22.6. Incident E — Rule Changed Without Updating Version

The dev team raised max qty 10→20 and flipped T08 expected to PASS, yet T08 still had declared_total 100 while qty 11×price 100=1100. Once the domain rule relaxed, **`TOTAL_MISMATCH` still remained**.

Design complete v2 test fixtures with updated totals, run shadow evaluation in parallel, and version outputs. Never use "increased PASS count" as a quality metric when the contract itself changed.

### 22.7. Incident F — Reference Service Did Not Respond

A rule comparing payment amounts against the ledger hit a timeout. It cannot know whether data is wrong or the reference lacks the key. Record `ERROR_EVALUATING`, trigger technical retry, and HOLD publications requiring evidence. If an evaluator failure causes a job to push records into PASS by default, that is a **critical control bypass**, not a routine throughput incident.

## 23. Common Anti-Patterns and How to Avoid Them

| Anti-Pattern | Consequence | Correct Practice |
|---|---|---|
| Testing only "typical" data | Misses exact boundaries | Min−1, min, min+1, max−1, max, max+1 |
| Using `BETWEEN` with unclear inclusivity | Off-by-one across windows/ranges | Explicit boundary contract and golden equality tests |
| Checking `qty>0` while omitting max | Huge quantities accepted | Bounded range [1,10] |
| Using `NOT(condition)` to find nulls | SQL UNKNOWN skips WHERE filter | Explicit missing/null rules |
| Coercing `"2"` to JSON number | Hides producer type drift | Strict type checking or versioned migration |
| Treating `coupon:null` as absent | Wrong optionality semantics | Key presence + JSON null checks |
| Treating `paid_delay=0` as absent | PENDING leaks payment metadata | Status-based presence conditions |
| Checking only per-field schema | Wrong-tier/status coupons still PASS | Decision table |
| Checking computed total only | Wrong tier still satisfies total arithmetic | Cross-field gates prior to total check |
| Computing gross from default 0 on missing qty | Spurious FAILs / false acceptance | NOT_EVALUABLE for dependents |
| Not separating FAIL/UNKNOWN/ERROR | Outages blamed on producer data errors | Clear evaluation states |
| Counting NOT_APPLICABLE as PASS | Inflated SLIs | Applicability-scoped denominators |
| Asserting record FAIL only | Bugs can fail for the wrong reason | Assert exact reason/path/count |
| Generating gold from code under test | Circular oracle | Hand-authored / approved expectations |
| Randomizing tests without saving seed | Non-reproducible failures | Pin seed, generator version, shrinking |
| Using pairwise for complex AND rules | Can miss high-order combinations | Supplement with decision table / MC/DC |
| Reporting line coverage only | Hides weak assertions | Mutation score and semantic coverage |
| Relaxing rules to reduce FAILs | Increases false acceptance | Policy approval + risk analysis |
| Dropping PENDING without recording | Loss of quote evidence | Store by status, separate revenue |
| Adding all PASSes into PAID revenue | Overstates revenue | Status-specific consumer contract |
| Using double for money | Precision/range bugs | NUMERIC/BigDecimal |
| Auto-rounding 1.5 to 1 or 2 | Violates integer quantity contract | Reject fractional inputs |
| Taking reference from raw itself | Circular verification | Independent ledger |
| Treating reference timeout as NOT_FOUND | Misattributes fault owner | ERROR_EVALUATING |
| Handling one FAIL and dropping others | Owners lack complete fix guidance | All-rule-results + primary priority |
| Dropping sources/versions | Results cannot be reproduced | Immutable raw, rule/reference versions |
| Checking duplicate order_id within one batch only | Misses cross-batch replays | Durable source-event ledger |
| Changing schema/rules without running old gold | Silent regressions | Versioned golden suites |
| Checkpointing past errors without durable quarantine | Lost defective records | Atomic disposition/checkpointing |
| Treating test suite FAIL rate as production rate | Misinterpreted KPIs | Clear population/grain |
| Not testing timeouts/low memory | Evaluator bugs mislabeled as business FAILs | Fault injection, technical retry |
| Auto-publishing after contract PASS | Missing source coverage/approvals | Independent hard gates |
| Not gating CDEs with critical rules | High overall score masks dangerous errors | Fail-closed for critical rules |

## 24. Practice Exercises with Solutions

### Exercise A — Equality Signs for qty

Domain qty is [1,10]. Classify 0, 1, 10, 11 when all other conditions are valid and totals are adjusted accordingly.

**Solution:** 0 and 11 are **QTY_OUT_OF_RANGE**; 1 and 10 pass the **qty domain**. For the full record to PASS, business fields and declared total must also match.

### Exercise B — Equality Signs for Unit Price

Unit price ∈[100,10000]. Which classes do 99, 100, 10000, 10001 belong to?

**Solution:** 99/10001 are OUT_OF_RANGE; 100/10000 pass the domain. Exact boundary tests catch `>` mistaken for `>=` or `<` for `<=`.

### Exercise C — Delay Boundaries and PAID Status

Values `-1,0,60,61` for PAID.

**Solution:** -1 and 61 FAIL `PAID_DELAY_OUT_OF_RANGE`; 0 and 60 pass range. Status must be PAID; never infer from this that PENDING permits delay 0.

### Exercise D — Missing vs. Explicit JSON null

T20 lacks key paid_delay, while T21 has `paid_delay_minutes:null`. What are the two reasons?

**Solution:** `MISSING_PAID_DELAY` and `PAID_DELAY_NULL`, distinct. SQL needs key existence or a state helper; Java must distinguish `get()==null` from `isNull()`.

### Exercise E — Optional Coupon

Compare omitting coupon_code against `coupon_code:null`.

**Solution:** Absent is valid; JSON null yields `COUPON_NULL`. Optional means the key **may be absent**, not that arbitrary null values are allowed when present.

### Exercise F — Why Isn't `"2"` Accepted as qty 2?

T11 has `qty:"2"` under numeric requirement v1.

**Solution:** A JSON string differs from a JSON number; `QTY_TYPE_INVALID`. If conversion is desired in a future version, producers and consumers must agree on semantics; never auto-parse inside the current validator.

### Exercise G — PAID with SAVE50 Right on Threshold

T02 has qty 5, unit_price 100, gross 500, discount 50, delay 60. What is the total?

**Solution:** \(gross=500\), discount 50, payable=**450 VND**. Exact gross threshold and max delay both hold, so **PASS** given valid status/tier.

### Exercise H — SAVE50 Immediately Below Threshold

STANDARD PAID, qty 1, price 499, coupon SAVE50, discount 50, total 449.

**Solution:** `COUPON_MIN_GROSS_NOT_MET`, because gross 499 is less than 500. Total 449 matching post-discount arithmetic **does not prove** coupon eligibility.

### Exercise I — SAVE50 Immediately Above Threshold

STANDARD PAID, qty 1, price 501, SAVE50, discount 50, total 451, delay 0.

**Solution:** PASS under contract v1; gross 501 meets threshold, discount is exact 50, total 451.

### Exercise J — VIP10 and Floor

VIP PAID, gross 1001, coupon VIP10. Compute discount and payable.

**Solution:** `floor(1001/10)=100` VND, payable=**901 VND**. Declaring discount 101 yields `DISCOUNT_MISMATCH`. Never use double to decide rounding.

### Exercise K — VIP10 at 999 and 1000

VIP PAID, gross 999 and 1000 respectively; all other fields adjusted accordingly.

**Solution:** Gross 999 FAILs threshold; gross 1000 PASSes with discount 100, total 900. Using qty 1 keeps unit prices 999/1000 inside the price domain.

### Exercise L — Wrong Tier Despite Matching Amounts

VIP PAID uses SAVE50 with gross 500, discount 50, total 450.

**Solution:** `COUPON_TIER_MISMATCH`. Internal amount reconciliation may hold, yet the coupon is invalid for that tier.

### Exercise M — Wrong Status Despite Matching Tier

CANCELLED STANDARD gross 500 has coupon SAVE50, discount 0, declared 0, and no delay.

**Solution:** `COUPON_NOT_ALLOWED_FOR_STATUS` because CANCELLED disallows coupons. Declaring 0 matching cancellation payable does not make the coupon valid.

### Exercise N — PENDING with delay 0

A PENDING order has `paid_delay_minutes:0`, with other fields valid.

**Solution:** `UNEXPECTED_PAID_DELAY`. The rule requires the **field to be absent**, not "zero or missing."

### Exercise O — PENDING Does Not Record Revenue

T04 has status PENDING, gross 100, coupon absent, discount 0, declared 100, paid_delay absent.

**Solution:** Contract PASSes, yet it does **not** belong to PAID revenue. It is a quote/amount awaiting payment.

### Exercise P — CANCELLED with Positive Gross

T05 has qty 2×price 100=200, status CANCELLED, discount 0, declared 0, no coupon/delay.

**Solution:** PASS because CANCELLED status requires payable 0. Never force declared=gross uniformly across every status.

### Exercise Q — Wrong Discount Amount

T29 gross 500, SAVE50, declared discount 49, declared total 451. Reason?

**Solution:** `DISCOUNT_MISMATCH`: the contract mandates discount 50, even though 500−49=451 reconciles with declared total. Coupon amount rules are checked before totals.

### Exercise R — Wrong Declared Total

T31 PAID no coupon gross 100, discount 0, but declared 99.

**Solution:** `TOTAL_MISMATCH`. Domain and combinations pass, while final arithmetic reconciliation fails.

### Exercise S — Discount Exceeds Gross

PAID no coupon, gross 100, discount 101 (even though discount domain allows up to 100,000).

**Solution:** `DISCOUNT_EXCEEDS_GROSS`, a **cross-field constraint** independent of the numeric domain. Do not compute a negative payable and accept it.

### Exercise T — SQL UNKNOWN

With SQL NULL qty, what does `NOT(qty BETWEEN 1 AND 10)` return and how does `WHERE` behave?

**Solution:** Returns UNKNOWN/SQL NULL, so `WHERE` excludes the row. Explicit missing/null checks must run upfront without treating `NOT UNKNOWN` as TRUE.

### Exercise U — One Record with Three Faults

PAID has JSON null qty, unit_price_vnd as string "100", and JSON null delay.

**Solution:** `QTY_NULL`, `PRICE_TYPE_INVALID`, `PAID_DELAY_NULL`. Dependent gross/discount/total checks are **NOT_EVALUABLE**, avoiding spurious additional failures.

### Exercise V — Counting Fixtures Properly

32 cases, 6 PASS, 26 FAIL. Can we say the production pass rate is 18.75%?

**Solution:** **No**. This golden set intentionally packs negative tests; 6/32=18.75% describes fixture composition, not production health.

### Exercise W — Total Payable vs. PAID Revenue

PASS amounts: 100, 450, 900, 100 (PENDING), 0 (CANCELLED), 10000.

**Solution:** Total accepted declared/quote **11,550 VND**, PAID-only total **11,450 VND**. Never include PENDING 100 in collected revenue.

### Exercise X — False PASS on Reason Check

T25 expects `COUPON_TIER_MISMATCH`, but the implementation returns `TOTAL_MISMATCH` (record still FAILs). Does gold pass?

**Solution:** **No**. Exact golden assertions must compare decision, **reason code/path, and issue count**. A validator can reject with "the right overall outcome" for the wrong bug.

### Exercise Y — Is Pairwise Enough?

A rule requires PAID∧VIP∧VIP10∧gross≥1000∧exact discount. What does a pairwise suite guarantee?

**Solution:** It covers **every pair of values** per pairwise design, not necessarily the full five-condition combination. Supplement with high-order decision-table/MC/DC or property tests.

### Exercise Z — MC/DC on an Isolated Coupon Function

Base SAVE50 PASS with A=statusPAID, B=tierSTANDARD, C=gross≥500, D=discount50. How do you test the isolated effect of C?

**Solution:** Hold A, B, D true; change gross from 500 to 499 via unit price or qty and update declared total to avoid triggering the independent total rule. The coupon gate decision must flip PASS→FAIL due to C. At full-record scope, manage dependencies carefully to avoid invalid MC/DC claims.

### Exercise AA — Wrong Threshold Mutation

A developer changes `delay<=60` to `delay<60`. Which test catches it?

**Solution:** T02 or T06, which have delay exact 60 and expected PASS. The mutation forces them to FAIL. Testing 61 cannot catch dropping the valid upper boundary.

### Exercise AB — Relaxing Max qty Makes T08 PASS?

In v2 max qty rises from 10 to 20. T08 has qty 11, price 100, declared 100.

**Solution:** T08 now passes the **qty domain**, yet gross=1100 and declared 100 ⇒ **`TOTAL_MISMATCH`**. Do not blindly flip expected to PASS; to test v2 PASS, update declared to 1100 and keep remaining business rules valid.

### Exercise AC — Reference Timeout

Reference ledger returns HTTP 503, while order payload is complete and internal total holds. Can accuracy be marked PASS?

**Solution:** **No**. Classify as `ERROR_EVALUATING` or HOLD_EVIDENCE and run technical retries; never collapse a timeout into REFERENCE_NOT_FOUND or PASS.

### Exercise AD — Duplicate Source Event

Source A sends the same event ID revision 1 payload hash h1 twice, and once with hash h2.

**Solution:** Both h1 occurrences are an **identical replay** with no second side effect; h2 sharing ID/revision is a **payload conflict** requiring HOLD. If revision 2 is authorized by contract, it is a new revision event, never handled via `DISTINCT order_id`.

## 25. Golden Tests, Acceptance Criteria, and Checklist

### 25.1. Final Test Matrix

| Group | Vectors | Expected |
|---|---|---|
| Required/root | T13, T15, T20, plus root JSON null | Missing / ROOT_NOT_OBJECT |
| Explicit JSON null | T12, T14, T16, T17, T21 | Null-specific reasons |
| Numeric type | T11, fractional qty 1.5, price string | TYPE_INVALID, no casting |
| Qty boundaries | T01, T03, T07, T08 | [1,10] inclusive |
| Price boundaries | T01, T06, T09, T10 | [100,10000] inclusive |
| Delay boundaries | T01, T02, T06, T22, plus -1 | [0,60] inclusive |
| Enum | T18, T19, plus null status | INVALID/NULL on exact field |
| Optional coupon | T01, T16, plus empty string | Absent PASS, null/empty FAIL |
| SAVE50 min gross | T02, T27, plus gross 499/501 | 499 FAIL; 500, 501 PASS |
| VIP10 min gross | T03, T28, plus gross 999/1001 | 999 FAIL; 1000, 1001 PASS |
| Tier combinations | T25, T26 | COUPON_TIER_MISMATCH |
| Status/coupon | T24, plus PENDING coupon | COUPON_NOT_ALLOWED_FOR_STATUS |
| Status/delay | T20, T21, T22, T23, T04, T05 | Correct presence/absence/delay |
| Exact discount | T29, T30, plus ±1 VIP10 | DISCOUNT_MISMATCH |
| Discount vs. gross | Add gross 100 discount 101 | DISCOUNT_EXCEEDS_GROSS |
| Declared reconciliation | T31, T32 | TOTAL_MISMATCH |
| No false rejection | T01–T06 | Exact PASS |
| No false acceptance | T07–T32 | Exact FAIL with right reason |
| Multiple failures | qty null, price string, delay null | Three failures; total N/A |
| Reference unavailable | Service timeout/503 | ERROR_EVALUATING, no PASS |
| Reference missing final | Lookup succeeds yet key absent | HOLD_REFERENCE_NOT_FOUND |
| Exact golden regression | 32 fixtures | 32/32 exact matches |
| PAID-only revenue | T01–T06 subset | 4 PAID, 11,450 VND |
| All accepted quote/payable | T01–T06 | 6 PASS, 11,550 VND |
| Idempotent replay | Same source event/revision | No extra effect |
| Payload conflict | Same ID/revision, different hash | HOLD source conflict |
| Contract v2 regression | qty max 10→20 | Recompute totals, version outputs |
| Raw parser failures | Malformed JSON, duplicate keys | Quarantine + raw, no silent loss |
| Historical correction | Approved source revision | Revalidate/restate with audit |
| Full rerun | Same data/rule/reference/cutoff | Identical decisions and amounts |

### 25.2. Exercise Acceptance Criteria

Technical evaluation is considered **demo-ready** when:

- All 32 fixtures parse cleanly with zero lost case IDs.
- Both SQL and Java return **6 PASS, 26 FAIL** and **exact reasons across all 26 negative cases**.
- T01–T06 suffer no false rejection at boundaries.
- Missing keys differ from JSON null, and strings are not coerced to numbers.
- T23 is rejected for paid-delay presence, not for delay=0 being out of range.
- T24–T28 fail accurately on status/tier/threshold rules.
- T29–T30 fail discount, T31–T32 fail total.
- Accepted sum is **11,550 VND**; PAID-only sum is **11,450 VND**.
- Multi-fault case logs all three issues without fabricating arithmetic failures.
- Golden assertions verify not only PASS/FAIL but also reason codes and issue counts.
- Operators understand that contract PASS does **not yet** prove source completeness or independent accuracy.

These criteria are **expectations** for learners to run in a suitable environment; authoring the lesson does not mean the code/tests were executed live here.

### 25.3. Pre-Production Checklist

- [ ] Source/data product, record grain, event IDs, cutoff, and owner are defined.
- [ ] Business contract/rule version and schema are approved.
- [ ] Golden oracle is independent of implementation and fixture versioned.
- [ ] Missing, JSON null, SQL NULL, empty, invalid type, and boundary cases are covered.
- [ ] Numeric domains and inclusive/exclusive operators are documented.
- [ ] NUMERIC/BigDecimal and agreed rounding rules are used.
- [ ] Parser/type checks execute prior to casting/business arithmetic.
- [ ] No silent coercion of JSON strings to numbers or nulls to 0.
- [ ] Rule applicability per status is clear; NOT_APPLICABLE is never counted as PASS.
- [ ] UNKNOWN, ERROR, and FAIL are logged distinctly, never failing open on CDEs.
- [ ] Decision tables cover coupon/status/tier/min gross/discount.
- [ ] Exact boundary tests exist for discount thresholds and payment delays.
- [ ] Tests cover both false acceptance and false rejection.
- [ ] Validator persists all-rule-results, primary priority, and JSONPath.
- [ ] Rules depending on invalid inputs become NOT_EVALUABLE without emitting fake errors.
- [ ] Test suite measures record/rule/combination coverage and exact golden matches.
- [ ] Property-based seeds/shrinking and metamorphic relations cover critical rules.
- [ ] Mutation tests evaluate sensitivity to off-by-one edits and dropped constraints.
- [ ] SQL and Java share identical test data, number/null semantics, and policy version.
- [ ] CI tests reference outages, parser errors, timeouts, and quarantine failures.
- [ ] Source event replay/duplicate/conflict scenarios are tested by exact key/revision.
- [ ] Checkpoints/quarantine/outboxes durably retain failed events with idempotency.
- [ ] Critical accuracy reconciles against an independent ledger with snapshot/as-of.
- [ ] Completeness measures against source manifest/expected population, not observed counts alone.
- [ ] PAID revenue is separated from PENDING quotes and CANCELLED zeros.
- [ ] SLIs record exact denominators, grain, applicable rules, severity, and samples.
- [ ] Quarantine includes source lineage, owner, reason, SLA, and correction/replay path.
- [ ] Rule changes require contract v2, shadow regression, impact analysis, and restatements.
- [ ] Publication critical gates require approval and cannot be overridden by aggregate scores.
- [ ] Monitoring spans **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## Key Takeaways

- **Boundary testing must test valid boundary values too**, not only invalid ones: `qty=1/10`, `price=100/10000`, `delay=0/60`, exact coupon gross 500/1000.
- **Missing fields, explicit JSON null, and zero are not equivalent.** SQL three-valued logic prevents `NOT(condition)` from catching NULLs automatically; dedicated rules and UNKNOWN/NOT_EVALUABLE states are required for dependent calculations.
- **Field-by-field checks are insufficient for business rules.** SAVE50 requires PAID∧STANDARD∧gross≥500∧discount 50; VIP10 requires PAID∧VIP∧gross≥1000∧floor discount; PENDING/CANCELLED disallow coupons and paid delays.
- **Golden tests must compare exact reasons**, not merely rejection. Combine boundaries, decision tables, MC/DC, PBT, metamorphic, and mutation tests to detect false acceptance and false rejection.
- Across the **32 test fixtures**, expect **6 PASS + 26 FAIL**; the six valid orders total **11,550 VND** declared/quoted yet only **11,450 VND** PAID — never mix the two denominators.
- To protect **DATA_QUALITY**, preserve raw data, lineage, rule versions, reference evidence, checkpoints/quarantine, rollback/replay, and publication gates while continuously monitoring **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.









