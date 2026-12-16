# Validating Value Domains, Ranges, and Allowed Code Sets

> **Chapter:** Validity  
> **Module:** DATA_QUALITY  
> **Objective:** Design, execute, and monitor **validity** rules using SQL/Java: validating data domains, numeric/temporal ranges, allowed code sets, and effective versions. Learners will distinguish invalid values, missing fields, and insufficient evidence; compute metrics with accurate denominators; and handle failing records in pipelines.

## 1. What Is Validity and How Does It Differ from Other Quality Dimensions?

A value is **valid** when it satisfies the conditions **defined and enforced** for a data field in a specific context. Conditions may involve data type, structure, value domain, numeric range, reference codes, field combinations, or effective timestamps.

Examples:

- `order_status = 'PAID'` may be valid if `PAID` belongs to the contract's allowed status set.
- `quantity = 3` is valid under the rule "quantity is a positive integer."
- `discount_pct = 150` is invalid if the field represents a discount percentage and the agreed domain is 0 to 100.
- `currency_code = 'VND'` may be valid if the code is accepted by the system in scope at the transaction time.

Validity does not imply data is **accurate**. A `total_amount_minor = 200000` satisfies a non-negativity rule yet may still be miscalculated relative to the source invoice. Data with valid status codes but missing source orders is a **dataset-level completeness** issue; two records sharing a key is a **uniqueness** issue; conflicting statuses across two systems is a **consistency** issue; accurate data arriving too late is a **timeliness** issue.

| Quality Dimension | Question | Order Amount Example |
| --- | --- | --- |
| **Validity** | Does the value conform to allowed domains, ranges, and rules? | `total_amount_minor >= 0`. |
| **Completeness** | Is a required value present? | `total_amount_minor IS NOT NULL`. |
| **Accuracy** | Does it reflect business reality and the authoritative source? | Amount matches invoice, tax, and discount. |
| **Consistency** | Does it contradict related data? | Order currency matches line-item currency per policy. |
| **Uniqueness** | Are keys duplicated at the declared grain? | One order has only one row in a finalized snapshot. |
| **Timeliness** | Do values/batches arrive on schedule? | Update timestamps and watermarks meet SLA. |

**Key point:** Never label a value "invalid" merely because it is rare, deviates from familiar patterns, or is absent from an **outdated** code list. Always verify semantics, scope, effective dates, and rule version.

## 2. Distinguishing the Three Core Check Groups

### 2.1. Domain Constraint

A **value domain** is the set of permissible values for an attribute according to its data definition. It may be specified by a data type, a logical predicate, a finite list, an interval, or a combination of constraints.

For example, the domain for `quantity`: positive integer, excluding 0 or decimals; `is_guest`: boolean `true/false` once classified; `order_status`: one of the published statuses. A `text` column does not mean every string is valid.

**Domain width** must reflect business semantics: a signed `refund_adjustment_minor` column may accept negative numbers even though `orders.total_amount_minor` must be non-negative.

### 2.2. Range Constraint

A condition placing a **lower bound**, **upper bound**, or both on ordered values (numbers, dates, timestamps, etc.), inclusive or exclusive:

| Condition | Interpretation | Example |
| --- | --- | --- |
| `x >= 0` | Non-negative; zero allowed. | Order total allowing zero-value orders. |
| `x > 0` | Strictly positive. | Purchased quantity of an order line. |
| `0 <= x AND x <= 100` | Closed interval `[0, 100]`. | Discount percentage on a 0–100 scale. |
| `0 <= x AND x < 1` | Half-open interval `[0, 1)`. | A ratio where 1 is excluded by policy. |
| `valid_from <= d AND d < valid_to` | Half-open effective interval `[from, to)`. | Code table or price list versioning. |

**Watch the units:** `discount_rate = 0.15` on `[0,1]` and `discount_pct = 15` on `[0,100]` can both mean 15%. Applying `BETWEEN 0 AND 100` to a `[0,1]`-scaled field will let erroneous values like 50 slip through.

### 2.3. Allowed Code Set (Enumeration / Reference Code List)

The set of codes accepted by the business or data contract. Two common approaches exist:

- **Inline fixed set in the rule:** `status IN ('CREATED','CONFIRMED','PAID','SHIPPED','CANCELLED')`, suitable for small examples or rarely changing sets.
- **Governed reference table:** `ref_status_codes`, `ref_currency_codes`, `ref_payment_methods` holding code, source, version, effective window, lifecycle status, and owner.

An allowed code set is **not** the list of all values ever observed. `'UNRECOGNIZED'` appearing 1,000 times in data remains invalid if disallowed by the contract. Conversely, a newly introduced code under an effective policy can be valid even if absent from historical data.

### 2.4. Relationship Between the Three Groups

**Value domain** is the broad concept; **range** and **allowed code set** are two concrete ways to specify a domain. One field may have to satisfy multiple conditions simultaneously:

```text
quantity:
  type: integer
  allowed_range: (0, +infinity)

order_status:
  type: text
  allowed_codes: status_codes_for_source_and_effective_date

discount_pct:
  type: decimal
  allowed_range: [0, 100]
  unit: percent_points
```

Do not rely solely on type and regex checks. For instance, product code `'P01'` matches `P[0-9]{2}` yet may still be absent from the valid product catalog or discontinued.

## 3. Defining Context Before Designing Rules

Suppose table `stg_orders` in a pipeline is a **one-row-per-order snapshot from a source**:

| Field | Expected Type | Semantics and Illustrative Condition |
| --- | --- | --- |
| `order_id` | text | Order ID, required; uniqueness is checked by a separate rule. |
| `source_system` | text | Source system used to determine the applicable version/code set. |
| `order_status` | text | Status per the source system's contract. |
| `quantity` | integer | Units ordered on the aggregated line; must be `> 0` if this field strictly means purchased quantity. |
| `total_amount_minor` | bigint | Order total in **minor currency units**, must be `>= 0`. |
| `discount_pct` | numeric | Discount percentage on the `[0,100]` scale. |
| `currency_code` | text | Currency code permitted by source/region on the transaction date. |
| `occurred_on` | date | Business date used to select the **effective code table**. |
| `updated_at` | timestamptz | Update timestamp used for temporal plausibility; freshness is a separate rule. |

**Note on grain:** If `quantity` is the **total quantity of orders that can include service-only or return items**, the positive-integer rule above may be inappropriate. Confirm units, record types, and exceptions before implementation.

In this lesson's example, assume `order_status` for source `WEB_A` on the rule's effective date allows:

```text
CREATED, CONFIRMED, PAID, SHIPPED, CANCELLED
```

This is an **illustrative training code set**, not a universal list across all commerce platforms. Another source might use `PROCESSING`, `REFUNDED`, or a completely different code list; versions and semantic mappings must be managed.

### 3.1. Sample Dataset for Classification

| Order | `order_status` | `quantity` | `total_amount_minor` | `discount_pct` | Initial Assessment |
| --- | --- | ---: | ---: | ---: | --- |
| O101 | `PAID` | 2 | 300000 | 10 | All pass example domains/ranges. |
| O102 | `PENDING_X` | 1 | 150000 | 0 | Status code absent from list; verify applicable version. |
| O103 | `CANCELLED` | 0 | 0 | 100 | `quantity = 0` fails **if** the positive-quantity rule applies to this order type. |
| O104 | `CREATED` | 3 | -500 | 5 | Negative amount invalid for order total. |
| O105 | `SHIPPED` | 2 | 450000 | 120 | `discount_pct` exceeds upper bound 100. |
| O106 | `NULL` | 1 | 100000 | 0 | Missing status; required-field and valid-code rules must be separated. |
| O107 | `PAID` | 1 | 0 | 100 | Potentially valid for a 100% promotional order; verify business rule separately. |

Do not immediately flag O102 as a definite error before checking whether the source code table is fully synchronized. Conversely, if the contract is finalized without `PENDING_X`, it is a counterexample to the code rule. O103 shows **conditional applicability may be needed**: cancelled orders might have zero active line items depending on grain and `quantity` definition.

## 4. Designing Bounds and Domains Properly

### 4.1. Boundary Operators `<`, `<=`, `>`, `>=`

State explicitly whether bounds are **inclusive or exclusive**. SQL's `BETWEEN 0 AND 100` includes **both 0 and 100**. When a 100% discount is valid, `discount_pct < 100` will produce **false positives**.

Boundary test cases to include:

| Field | Test Value | Expected Under Example Rule |
| --- | ---: | --- |
| `total_amount_minor` | `-1` | `FAIL` |
| `total_amount_minor` | `0` | `PASS` on range, does not prove accuracy |
| `total_amount_minor` | `1` | `PASS` |
| `quantity` | `0` | `FAIL` when `> 0` truly applies |
| `quantity` | `1` | `PASS` |
| `discount_pct` | `-0.01` | `FAIL` |
| `discount_pct` | `0`, `100` | `PASS` |
| `discount_pct` | `100.01` | `FAIL` |

For decimals, use `NUMERIC` in PostgreSQL or `BigDecimal` in Java for money/rate values requiring precision. Floating-point comparisons must account for representation error if the source uses `double`, with rounding rules defined prior to validation.

### 4.2. Avoiding Unit Confusion and Implausibility

`total_amount_minor = 500000` can be 500,000 minor units of VND, or 5,000 major units of a two-decimal currency. Range checks must apply to the **exact unit of measure**. Do not set an arbitrary universal upper cap across all currencies or customer tiers by intuition; bounds per category/source or separate anomaly detection models may be needed.

An unusually high value is a **profiling signal**. Unless a contract forbids that value, investigate evidence rather than automatically marking every outlier `FAIL`.

### 4.3. Time Intervals and Time Zones

For timestamps, a rule like "must not be more than 2 minutes in the future" must specify:

- Which clock is the trusted reference?
- Does the timestamp use `timestamptz` or a string with/without a time zone?
- What is the clock-skew tolerance and who approved it?
- Is comparison against a fixed batch `evaluation_time` or `NOW()` during re-runs?

A timestamp far in the future may be invalid; a **stale** timestamp may violate **timeliness** without necessarily violating format or domain rules. These two requirements must be tracked as two distinct rules.

### 4.4. Empty Values Are Not Always Validity Errors

For `quantity > 0`, if `quantity IS NULL`, **there is no number to determine whether it exceeds 0**. A separate `QUANTITY_REQUIRED` rule can `FAIL` for missing a required field.

Conversely, if a rule is explicitly defined as combined ("must be present and positive"), it may `FAIL` on `NULL`. Document it clearly as a **combined rule** and do not compare its rate directly with a pure range check.

## 5. Governing Allowed Code Sets

### 5.1. Limitations of Static `IN (...)` Lists

A hardcoded list is easy to read and fast to run:

```sql
order_status IN ('CREATED','CONFIRMED','PAID','SHIPPED','CANCELLED')
```

However, when a provider adds `RETURNED`, redefines `PAID`, or deprecates `CANCELLED` in one source, every hardcoded rule begins producing false positives or false negatives. **Historical** data may also carry codes that were valid at the time but are now retired.

A governed code set typically includes:

| Attribute | Meaning |
| --- | --- |
| `code` | Exact code spelling from the source. |
| `source_system` / `domain_name` | Source and domain to which the code belongs. |
| `valid_from`, `valid_to` | Effective interval of the code, typically `[from, to)`. |
| `code_set_version` | Version used by consumers for reconciliation. |
| `canonical_code` | Internal canonical code if the source uses its own dictionary mapping. |
| `status` / `deprecated` | Whether the code is active, retired, or reserved. |
| `owner`, `approved_at` | Owner and approval evidence. |

**Versioning** is useful only with a synchronization policy: a new code is valid only from its published date/version; deployment must keep source, rule, and reference store aligned.

### 5.2. Distinguishing Unrecognized Codes from Stale Reference Tables

When encountering `order_status = 'RETURNED'` absent from the local code table:

1. **Check version/contract:** Did the producer announce a code expansion?
2. **Check reference table completeness:** Did the code-set sync job succeed, and is its watermark/version current?
3. **Check effective dates:** When did the transaction occur? Was the code valid on that date or only currently?
4. **Conclude:** If the code table is trusted and complete yet excludes the code, emit `FAIL`; if the reference table is not ready, emit `INSUFFICIENT_DATA` and flag a reference-sync issue; if approved, update mapping/version through the approval workflow.

Never treat every code missing from a local list as a **valid business exception**. Equally, never automatically add every newly observed code to the allowed set, or the rule loses all ability to detect bad codes.

### 5.3. Code Lists and Canonical Mapping

Suppose source `WEB_A` uses `PAID` and source `POS_B` uses `SETTLED` for the same "payment captured" meaning. You can define:

```text
WEB_A: PAID    -> CAPTURED
POS_B: SETTLED -> CAPTURED
```

`'SETTLED'` should not be flagged invalid merely because it is absent from `WEB_A`'s code set. Conversely, mapping two codes to the same canonical value does not guarantee identical **semantics and timing** across sources—contract owners must confirm that alignment.

## 6. Data Profiling Before Applying Rules

Profiling reveals **what is actually appearing**, without replacing specifications of **what is allowed**.

| Profiling Question | Metric / Action | Limitation |
| --- | --- | --- |
| What values exist in the field? | `DISTINCT`, `GROUP BY`, top-N values, frequencies | High frequency does not prove validity. |
| Are there `NULL`s, blanks, placeholders? | Missing rows / total rows | Presence is a separate check from validity. |
| What is the actual numeric range? | `MIN`, `MAX`, percentiles, share of negative/0/over-limit | Outliers alone do not prove violations. |
| When does the distribution shift? | Compare across batch/source/tenant/day | Account for campaigns, seasonality, version changes. |
| Which codes are missing from reference? | Anti-join or `NOT EXISTS` with effective-date filter | Unsynchronized reference tables cause false alarms. |
| Did the rule cover all sources? | Manifest, expected counts, watermark | Empty tables cause type/range checks to report 0 errors falsely. |

### 6.1. Profiling with PostgreSQL

```sql
SELECT
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
        WHERE order_status IS NULL OR BTRIM(order_status) = ''
    ) AS missing_status_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_status), ''))
        AS distinct_known_statuses,
    COUNT(*) FILTER (WHERE quantity IS NULL) AS missing_quantity_rows,
    MIN(quantity) AS min_quantity,
    MAX(quantity) AS max_quantity,
    COUNT(*) FILTER (WHERE total_amount_minor < 0)
        AS negative_total_amount_rows,
    COUNT(*) FILTER (
        WHERE discount_pct < 0 OR discount_pct > 100
    ) AS out_of_range_discount_rows
FROM stg_orders
WHERE batch_id = :batch_id;
```

`COUNT(DISTINCT ...)` ignores `NULL`; `MIN/MAX` also skip `NULL`. If all rows are empty, statistics may yield no meaningful results. Always report observed row counts, missing cohorts, and the source manifest.

Status distribution query:

```sql
SELECT
    NULLIF(BTRIM(order_status), '') AS normalized_status,
    COUNT(*) AS row_count
FROM stg_orders
WHERE batch_id = :batch_id
GROUP BY NULLIF(BTRIM(order_status), '')
ORDER BY row_count DESC, normalized_status NULLS FIRST;
```

Normalizing with `BTRIM` is only an example; case sensitivity and Unicode handling must follow the contract. `PAID` and `paid` may be treated as distinct if the code set is case-sensitive.

## 7. PostgreSQL SQL: Checking Domains, Ranges, and Code Sets

The queries below use the illustrative fields from Section 3. `:batch_id` and `:code_set_version` are **bind parameters supplied by the application/driver**, not built-in PostgreSQL variables. When running directly, use your tool's bind parameters or substitute appropriate values.

### 7.1. Status Domain Rule with a Fixed List

```sql
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status IS NULL OR BTRIM(order_status) = ''
            THEN 'INSUFFICIENT_DATA'
        WHEN order_status IN (
            'CREATED', 'CONFIRMED', 'PAID', 'SHIPPED', 'CANCELLED'
        )
            THEN 'PASS'
        ELSE 'FAIL'
    END AS status_code_result
FROM stg_orders
WHERE batch_id = :batch_id;
```

`INSUFFICIENT_DATA` is the verdict for **the membership check alone** when no code exists to look up. A separate rule, `ORDER_STATUS_REQUIRED`, returns `FAIL` if status is mandatory yet missing. If the code set is unverified for a given `source_system`, do not apply a static list to conclude `FAIL` across all sources.

Avoid:

```sql
-- Easy to miss NULL because SQL uses three-valued logic.
WHERE order_status NOT IN (
    'CREATED', 'CONFIRMED', 'PAID', 'SHIPPED', 'CANCELLED'
)
```

When `order_status IS NULL`, `NOT IN` evaluates to `UNKNOWN`, so `WHERE` drops the row. Check `NULL` explicitly per policy; if the right-hand subquery contains `NULL`, `NOT IN` can also yield unexpected results. With reference tables, prefer `NOT EXISTS` while still handling missing source values independently.

### 7.2. Checking Numeric Ranges and Null Conditions

```sql
SELECT
    order_id,
    quantity,
    total_amount_minor,
    discount_pct,
    CASE
        WHEN quantity IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN quantity > 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS quantity_positive_result,
    CASE
        WHEN total_amount_minor IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN total_amount_minor >= 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS non_negative_total_result,
    CASE
        WHEN discount_pct IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN discount_pct BETWEEN 0 AND 100 THEN 'PASS'
        ELSE 'FAIL'
    END AS discount_range_result
FROM stg_orders
WHERE batch_id = :batch_id;
```

Note that `BETWEEN` is inclusive on both endpoints; if the contract requires `0 <= discount_pct < 100`, write `discount_pct >= 0 AND discount_pct < 100` explicitly. Track missingness for nullable columns under separate completeness rules.

**One record can violate multiple rules simultaneously**; do not store only an `overall_is_valid` flag and lose root causes. You may aggregate for routing, but retain individual `rule_id`, `outcome`, and `reason_code` records.

### 7.3. Checking Codes Against an Effective-Dated Reference Table

Assume table `ref_status_codes` contains:

```text
source_system text
code text
valid_from date
valid_to date  -- NULL: no end date yet
code_set_version text
```

Each row indicates `code` is allowed during **`[valid_from, valid_to)`** for a source/version. Run the rule once reference data for `run_id` is verified complete. Example:

```sql
SELECT
    o.order_id,
    o.source_system,
    o.order_status,
    o.occurred_on,
    CASE
        WHEN o.order_status IS NULL OR BTRIM(o.order_status) = ''
            THEN 'INSUFFICIENT_DATA'
        WHEN o.source_system IS NULL OR o.occurred_on IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM ref_status_codes AS r
            WHERE r.source_system = o.source_system
              AND r.code = o.order_status
              AND r.code_set_version = :code_set_version
              AND o.occurred_on >= r.valid_from
              AND (r.valid_to IS NULL OR o.occurred_on < r.valid_to)
        )
            THEN 'PASS'
        ELSE 'FAIL'
    END AS status_membership_result
FROM stg_orders AS o
WHERE o.batch_id = :batch_id;
```

**Mandatory precondition:** The code table for `source_system` and `:code_set_version` must exist, not be partially loaded, and be confirmed **complete up to the evaluation point**. If the reference table is empty due to a sync failure, every code will falsely return `FAIL`. Verify the reference manifest/version **before running the rule**; if incomplete, emit rule-level `INSUFFICIENT_DATA` with `execution_status`/reference-not-ready reason instead of declaring codes invalid.

Each code should have **consistent, non-overlapping effective intervals**. Using `EXISTS` avoids row multiplication caused by `JOIN` if the reference table has duplicate entries. Even so, duplicates/overlaps in the code table itself should have an independent data quality rule.

### 7.4. Finding Out-of-Set Codes and Aggregating by Group

Once reference readiness is verified, inspect invalid codes per rule:

```sql
WITH assessed AS (
    SELECT
        o.order_id,
        o.order_status,
        o.source_system,
        o.occurred_on,
        CASE
            WHEN o.order_status IS NULL OR BTRIM(o.order_status) = ''
              OR o.source_system IS NULL OR o.occurred_on IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1
                FROM ref_status_codes AS r
                WHERE r.source_system = o.source_system
                  AND r.code = o.order_status
                  AND r.code_set_version = :code_set_version
                  AND o.occurred_on >= r.valid_from
                  AND (r.valid_to IS NULL OR o.occurred_on < r.valid_to)
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS result_code
    FROM stg_orders AS o
    WHERE o.batch_id = :batch_id
)
SELECT
    source_system,
    order_status,
    COUNT(*) AS violating_rows
FROM assessed
WHERE result_code = 'FAIL'
GROUP BY source_system, order_status
ORDER BY violating_rows DESC, source_system, order_status;
```

This output distinguishes an isolated typo from a new code appearing across thousands of orders. However, **high frequency does not make a code valid**; it signals priority for reconciliation with the producer.

### 7.5. Checking Plausible Timestamps

Suppose `updated_at` has type `timestamptz` and the source clock has a 2-minute tolerance. Results for a run should use a fixed `evaluation_time` supplied by the job:

```sql
SELECT
    order_id,
    updated_at,
    CASE
        WHEN updated_at IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN updated_at > :evaluation_time + INTERVAL '2 minutes'
            THEN 'FAIL'
        ELSE 'PASS'
    END AS plausible_updated_at_result
FROM stg_orders
WHERE batch_id = :batch_id;
```

The "not too far in the future" check is a **timestamp domain plausibility rule**, not a substitute for freshness rules. Source schedules, time zones, clock skew, and reprocessing timestamps must be stated in the contract.

## 8. Measuring Result Rates with Clear Denominators and Coverage

Suppose a validity rule evaluated over **9,800** received records yields:

| Outcome | Rows | Meaning |
| --- | ---: | --- |
| `PASS` | 9,480 | Checked and valid under the rule. |
| `FAIL` | 150 | Checked and violated the rule. |
| `INSUFFICIENT_DATA` | 120 | Lacked data/preconditions to conclude. |
| `NOT_APPLICABLE` | 50 | Confirmed out of scope for this rule. |
| **Total Observed** | **9,800** | Only data that entered the check set. |

If the source manifest expects **10,000** records (same grain and scope, no duplicate keys), then:

```text
arrival_coverage = 9,800 / 10,000 = 98.00%
candidate_rows   = 9,480 + 150 + 120 = 9,750
decided_rows     = 9,480 + 150 = 9,630
decision_coverage = 9,630 / 9,750 ≈ 98.77%
confirmed_invalid_rate_on_candidates = 150 / 9,750 ≈ 1.54%
invalid_rate_among_decided = 150 / 9,630 ≈ 1.56%
```

Never claim "98.46% of all source data is valid" by dividing `9480/9630`: that figure covers only **decided rows for this single rule**, omitting 120 undetermined, 50 out-of-scope, and 200 unarrived records.

For a rule with candidate scope `N = PASS + FAIL + INSUFFICIENT_DATA`:

```text
lower_possible_failure_share = FAIL / N
upper_possible_failure_share = (FAIL + INSUFFICIENT_DATA) / N
```

This interval is a **conservative scenario bound**, not a statistical confidence interval. If some undetermined rows are later proven **out of scope**, the final applicable denominator changes and must be recomputed. When the set is empty or denominator is 0, report **undetermined** instead of 0%/100%.

### 8.1. SQL Aggregating P/F/U/A for a Rule

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN discount_pct IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN discount_pct BETWEEN 0 AND 100 THEN 'PASS'
        ELSE 'FAIL'
    END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
),
counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
)
SELECT
    total_rows,
    pass_rows, fail_rows, insufficient_rows, not_applicable_rows,
    pass_rows + fail_rows + insufficient_rows AS candidate_rows,
    ROUND(
        (pass_rows + fail_rows)::numeric
        / NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS decision_coverage,
    ROUND(
        fail_rows::numeric
        / NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS confirmed_invalid_rate_on_candidates,
    CASE
        WHEN total_rows = 0 THEN 'INSUFFICIENT_DATA'
        WHEN fail_rows > 0 THEN 'FAIL'
        WHEN insufficient_rows > 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS zero_tolerance_rule_result
FROM counts;
```

The `discount_pct` rule in this example **applies to all received rows**, so `not_applicable_rows` will be 0. In conditional rules (such as `tracking_number` only for shipped deliveries), emit `NOT_APPLICABLE` when clear evidence exists and exclude that group from the applicable denominator.

A **zero-tolerance** `FAIL` means at least one row is confirmed in violation, not that 100% of rows failed. If the business allows a maximum violation rate, define a **threshold-based aggregation rule** rather than copying a zero-tolerance policy.

### 8.2. Thresholds Must Account for Unevaluated Rows

Suppose targets are "invalid code rate at most 1%" and "decision coverage at least 99%." When `F/N = 0.8%` but `(F+U)/N = 3%`, you cannot certify compliance because those `U` rows may turn out to be failures. Conversely, if `F/N > 1%`, the target is already violated on the candidate set even with undetermined rows remaining.

If there are **critical codes** where even one violation affects money or compliance, policy may block immediately regardless of overall rates. Never lower alerts by dropping hard-to-check sources or partitions from the denominator.

## 9. Java 17: Designing Range and Code-Set Validation

Java enables early input checking at ingestion before loading into the warehouse. The example below uses `BigDecimal` for percentage range comparisons and a code catalog with **effective intervals**. The code-window list is provided by a governed source; the example makes no direct API calls.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;

public final class OrderValidityValidator {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA
    }

    public record Decision(
        String ruleId, Outcome outcome, String reasonCode
    ) {}

    public record CodeWindow(
        String sourceSystem,
        String code,
        LocalDate validFrom,
        LocalDate validToExclusive
    ) {}

    public record OrderRow(
        String sourceSystem,
        String status,
        LocalDate occurredOn,
        Integer quantity,
        Long totalAmountMinor,
        BigDecimal discountPct
    ) {}

    public static Decision quantityPositive(OrderRow row) {
        Objects.requireNonNull(row, "row");
        if (row.quantity() == null) {
            return new Decision(
                "QUANTITY_POSITIVE", Outcome.INSUFFICIENT_DATA,
                "QUANTITY_MISSING"
            );
        }
        if (row.quantity() <= 0) {
            return new Decision(
                "QUANTITY_POSITIVE", Outcome.FAIL,
                "QUANTITY_OUTSIDE_POSITIVE_RANGE"
            );
        }
        return new Decision(
            "QUANTITY_POSITIVE", Outcome.PASS, "QUANTITY_IN_RANGE"
        );
    }

    public static Decision amountNonNegative(OrderRow row) {
        Objects.requireNonNull(row, "row");
        if (row.totalAmountMinor() == null) {
            return new Decision(
                "AMOUNT_NON_NEGATIVE", Outcome.INSUFFICIENT_DATA,
                "AMOUNT_MISSING"
            );
        }
        return row.totalAmountMinor() >= 0
            ? new Decision("AMOUNT_NON_NEGATIVE", Outcome.PASS,
                           "AMOUNT_IN_RANGE")
            : new Decision("AMOUNT_NON_NEGATIVE", Outcome.FAIL,
                           "AMOUNT_NEGATIVE");
    }

    public static Decision discountPercentage(OrderRow row) {
        Objects.requireNonNull(row, "row");
        BigDecimal pct = row.discountPct();
        if (pct == null) {
            return new Decision(
                "DISCOUNT_PCT_RANGE", Outcome.INSUFFICIENT_DATA,
                "DISCOUNT_PCT_MISSING"
            );
        }
        if (pct.compareTo(BigDecimal.ZERO) < 0
                || pct.compareTo(BigDecimal.valueOf(100)) > 0) {
            return new Decision(
                "DISCOUNT_PCT_RANGE", Outcome.FAIL,
                "DISCOUNT_OUTSIDE_ZERO_TO_100"
            );
        }
        return new Decision(
            "DISCOUNT_PCT_RANGE", Outcome.PASS, "DISCOUNT_IN_RANGE"
        );
    }

    public static Decision statusMembership(
        OrderRow row,
        List<CodeWindow> approvedCodes,
        boolean referenceComplete
    ) {
        Objects.requireNonNull(row, "row");
        Objects.requireNonNull(approvedCodes, "approvedCodes");

        if (row.status() == null || row.status().isBlank()
                || row.sourceSystem() == null
                || row.occurredOn() == null) {
            return new Decision(
                "STATUS_ALLOWED_SET", Outcome.INSUFFICIENT_DATA,
                "STATUS_OR_CONTEXT_MISSING"
            );
        }
        if (!referenceComplete) {
            return new Decision(
                "STATUS_ALLOWED_SET", Outcome.INSUFFICIENT_DATA,
                "REFERENCE_CODE_SET_NOT_READY"
            );
        }

        boolean allowed = approvedCodes.stream().anyMatch(code ->
            Objects.equals(code.sourceSystem(), row.sourceSystem())
            && Objects.equals(code.code(), row.status())
            && !row.occurredOn().isBefore(code.validFrom())
            && (code.validToExclusive() == null
                || row.occurredOn().isBefore(code.validToExclusive()))
        );

        return allowed
            ? new Decision("STATUS_ALLOWED_SET", Outcome.PASS,
                           "STATUS_APPROVED_AT_EVENT_DATE")
            : new Decision("STATUS_ALLOWED_SET", Outcome.FAIL,
                           "STATUS_NOT_IN_APPROVED_SET");
    }
}
```

**Intentional limitations of this example:**

- `referenceComplete` must be verified **by manifest/version, source scope, and effective window** from the pipeline, not set to `true` merely because the list is non-empty.
- The code checks membership for **one source and one date**. If the system uses `code_set_version`, add a version field to `CodeWindow`, `OrderRow`, or a run parameter and filter to the exact version.
- `OrderRow.status()` must not silently call `toUpperCase()` or `trim()` to alter data if the contract is case-sensitive; identical normalization rules must be enforced consistently in both SQL and Java.
- `quantityPositive` and `amountNonNegative` check only the **range of known values**; required-field checks are independent completeness rules. If `quantity` does not apply to an order type, add a scope branch before invoking the rule.
- Java `Long` and `BigDecimal` prevent certain representation issues, yet inputs must still be parsed with error checks, units, and appropriate maximum bounds.
- Row-level rules cannot detect **duplicate keys**, **entire missing batches**, **cross-table contradictions**, or **late sources**; dataset-level SQL checks and pipeline monitoring are required.

### 9.1. Required Test Cases

| Scenario | Rule | Expected |
| --- | --- | --- |
| `quantity = null` | `QUANTITY_POSITIVE` | `INSUFFICIENT_DATA`; separate `QUANTITY_REQUIRED` may `FAIL`. |
| `quantity = 0` | `QUANTITY_POSITIVE` | `FAIL` if the rule applies. |
| `quantity = 1` | `QUANTITY_POSITIVE` | `PASS`. |
| `totalAmountMinor = -1` | `AMOUNT_NON_NEGATIVE` | `FAIL`. |
| `totalAmountMinor = 0` | `AMOUNT_NON_NEGATIVE` | `PASS`. |
| `discountPct = 100.00` | `DISCOUNT_PCT_RANGE` | `PASS` under closed interval. |
| `discountPct = 100.01` | `DISCOUNT_PCT_RANGE` | `FAIL`. |
| Code effective at `occurredOn` | `STATUS_ALLOWED_SET` | `PASS` when reference is complete. |
| Code expired before `occurredOn` | `STATUS_ALLOWED_SET` | `FAIL` if reference is confirmed complete. |
| Code table not yet synced | `STATUS_ALLOWED_SET` | `INSUFFICIENT_DATA`, do not fail every code. |

## 10. Integrating Rules into Pipelines, Error Handling, and Monitoring

```mermaid
flowchart TD
    A["Data contract and code-table version"] --> B["Ingest + manifest + watermark"]
    B --> C["Profiling: distributions, NULL, min/max, unknown codes"]
    C --> D["SQL or Java range/domain/code-set checks"]
    D --> E{"Rule outcome"}
    E -->|PASS| F["Persist result, proceed to remaining rules"]
    E -->|FAIL| G["Log violation, quarantine / fix source"]
    E -->|INSUFFICIENT| H["Check reference, await data and recheck"]
    G --> I["Idempotent reprocessing + regression check"]
    H --> D
    I --> D
    F --> J["Aggregate metrics + monitor drift"]
    J --> C
```

### 10.1. What Should a Result Record Keep?

An illustrative example, not a mandatory schema:

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.orders_snapshot"
dataset_version: "snapshot-20261210-0955"
record_key: "O102"
rule_id: "STATUS_ALLOWED_SET"
rule_version: "2.0"
outcome: "INSUFFICIENT_DATA"
reason_code: "REFERENCE_CODE_SET_NOT_READY"
source_system: "WEB_A"
observed_value: "PENDING_X"
code_set_version: "2026-12-10"
effective_on: "2026-12-10"
evaluated_at: "2026-12-10T10:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "order-data-producer"
recheck_at: "2026-12-10T10:15:00+07:00"
```

Once the code table is ready, re-run the rule against the same snapshot and context to record the updated verdict while **retaining result history**. In real logs, avoid storing unnecessary personal data; keep business codes and trace keys under appropriate access controls.

### 10.2. Choosing Actions for Each Verdict

| Status | Action |
| --- | --- |
| **`PASS`** | Store result with rule/version and continue checking other quality dimensions. |
| **`FAIL`** | Record exact value, rule, bound, or code set violated; assess impact and block/quarantine/alert by severity. |
| **`INSUFFICIENT_DATA`** | Record missing precondition (value, source, watermark, code set), owner, and recheck deadline. |
| **`NOT_APPLICABLE`** | Record the out-of-scope policy; do not count as a `PASS` for this rule. |
| **Rule execution error** | Log `execution_status` and infrastructure error separately; never mark data invalid when SQL times out. |

When remediating data, **fix at the source or via an approved process**, preserve the raw record, republish idempotently, and re-measure post-fix. Never coerce every unknown status to `'CREATED'`, clamp `discount_pct = 150` down to 100, or turn negative amounts into 0 just to "pass the rule": doing so corrupts transaction meaning and masks source defects.

### 10.3. Avoiding False Positives and False Negatives

| Issue | Common Cause | Remedy |
| --- | --- | --- |
| **False positive** on valid new code | Local allowed set is on an older version | Govern effective-dated code tables; verify version/watermark prior to evaluation. |
| **False positive** on `discount_pct = 100` | Using `< 100` despite policy allowing 100% | Test boundaries and document open vs. closed bounds. |
| **False positive** on negative numbers in refunds | Applying order-total domain to signed adjustments | Lock down grain and field semantics before choosing ranges. |
| **False negative** on missing data | `WHERE value NOT IN (...)` skips `NULL` | Check `NULL`/placeholders explicitly and use completeness rules. |
| **False negative** on invalid codes | Auto-adding every newly observed code to allowed set | Use only approved sets with an owner and change history. |
| **False negative** on absent source | Checking only received tables and seeing 0 violating rows | Reconcile manifests, key counts, watermarks, and source schedules. |
| **SQL/Java discrepancy** | Different string normalization or unit scales | Shared test suite, rule version, and unified parse/normalize conventions. |

### 10.4. Batch-Level and Rule-Level Dashboards

Publish: expected vs. received input counts, `PASS/FAIL/U/N/A` counts, denominators, error rates per rule, new codes, expired codes, out-of-bound values, rows missing preconditions, reference-table freshness, rule execution failures, processing duration, and post-remediation rates.

For drift, break down by source/tenant/day/transaction type rather than looking only at one enterprise-wide percentage. A rare unusual value is not necessarily wrong, whereas a sudden spike in unrecognized codes can signal a **new schema/code set**, a mapping bug, or unsynchronized ingestion.

## 11. Hands-on Exercises

### Exercise 1 — Distinguishing Domain, Range, and Allowed Code Set

Given these rules:

1. `quantity` is an integer greater than 0.
2. `discount_pct` lies within `[0,100]`.
3. `order_status` belongs to `WEB_A`'s status set effective on the order date.
4. `customer_id` is required for registered customers.

**Task:** Classify which rule focuses on type/domain, range, allowed code set, and conditional completeness.

**Answer:** (1) integer type domain with positive range; (2) closed range; (3) time-effective allowed code set; (4) conditional completeness, not to be conflated with validity.

### Exercise 2 — Evaluating Boundary Values

Rule `discount_pct BETWEEN 0 AND 100` applies to a `NUMERIC` field. Classify:

| Value | Verdict of **Range Rule** | Reason |
| --- | --- | --- |
| `-0.1` | `FAIL` | Less than 0. |
| `0` | `PASS` | Lower bound is inclusive. |
| `50.5` | `PASS` | Within range. |
| `100` | `PASS` | Upper bound is inclusive. |
| `100.01` | `FAIL` | Exceeds upper bound. |
| `NULL` | `INSUFFICIENT_DATA` | No value to compare range; separate required-field rule may `FAIL`. |

**Follow-up:** If the source stores ratios on a `[0,1]` scale, would 50.5 still `PASS`? **No**, because the unit/scale differs; the rule definition and tests must be updated accordingly.

### Exercise 3 — Time-Varying Code Sets

Code `RETURNED` is added for source `WEB_A` with `valid_from = 2026-12-01`, `valid_to = NULL` (no end date yet), and the reference version is fully approved.

**Task:** Evaluate `RETURNED` on 2026-11-30, 2026-12-01, and 2026-12-05. Assume no other effective windows exist.

**Answer:** 2026-11-30 `FAIL` because not yet effective; 2026-12-01 and 2026-12-05 `PASS`. If the code table is not fully synced at runtime, **do not** conclude `FAIL` merely from not finding the code; emit `INSUFFICIENT_DATA` and trigger reconciliation.

### Exercise 4 — Computing Rates with Accurate Denominators

A batch expects 5,000 records per an independent manifest and has received 4,800. The status rule yields `P=4,500`, `F=120`, `U=130`, `A=50`.

Compute arrival coverage, decision coverage, confirmed `FAIL` rate over candidates, and the conservative upper bound of the invalid rate.

**Answer:**

```text
arrival_coverage = 4,800 / 5,000 = 96%
N = 4,500 + 120 + 130 = 4,750
D = 4,500 + 120 = 4,620
decision_coverage = 4,620 / 4,750 ≈ 97.26%
confirmed_invalid_rate = 120 / 4,750 ≈ 2.53%
upper_possible_invalid_rate = (120 + 130) / 4,750 ≈ 5.26%
```

No claim can be made about the **200 unarrived records**. If one code appears frequently among the 130 `U` cases, inspect the reference table and version rather than assuming all pass or all fail.

### Exercise 5 — SQL/Java Practice

1. Write SQL returning `PASS/FAIL/INSUFFICIENT_DATA` for `quantity > 0`, checking `quantity IS NULL` explicitly; inspect results when `quantity = 0`.
2. Write SQL using `NOT EXISTS` to find `currency_code` values absent from `ref_currency_codes` **matching source, date, and version**, guarded by confirmation that the reference table is fully synced.
3. Add `code_set_version` to Java's `CodeWindow` and filter by version. Write tests on `valid_from`, exact `valid_to`, and one day after.
4. Simulate running the rule when the reference table is empty due to a sync failure: verify the code returns `INSUFFICIENT_DATA` instead of failing every row.
5. Create an empty batch with zero records: verify the dashboard shows **no data / undetermined** and checks batch-level completeness against the manifest.

### Exercise 6 — Evaluating Statements

| Statement | True/False | Explanation |
| --- | --- | --- |
| "A value of the right type is always valid." | **False** | Business domains can be narrower than data types. |
| "`BETWEEN 0 AND 100` includes both 0 and 100." | **True** | Both endpoints are inclusive. |
| "`NULL` in `WHERE x NOT IN (...)` is always selected." | **False** | Condition evaluates to `UNKNOWN`; `WHERE` drops the row. |
| "The same code can be valid in one source and invalid in another." | **True** | Code sets and mappings must be evaluated per source. |
| "If an old code is retired today, all historical transactions carrying it become invalid." | **False** | Evaluate effective windows at the business event date. |
| "Zero amount is always invalid for an order total." | **False** | May be a valid promotion or adjustment depending on policy. |
| "Zero violating rows in an empty table proves source data is 100% valid." | **False** | There is insufficient evidence to evaluate. |
| "Java and SQL must share the same normalization, units, and rule version." | **True** | Otherwise different layers produce inconsistent verdicts. |

## 12. Key Takeaways

- A **value domain** constrains acceptable values; **ranges** and **allowed code sets** are two ways to specify domains in business terms.
- Check **bounds, types, units, source, version, and effective dates** accurately. A new code or rare value alone is insufficient proof of an error.
- **`NULL`/blank, out-of-set codes, out-of-bound values, and missing reference data** are distinct situations; record `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` per rule scope without hiding execution errors.
- Quality metrics require **counts, denominators, decision coverage, and source coverage**; never claim 100% pass on incomplete batches or empty tables.
- Operationalize rules through **data profiling, SQL/Java, governed code tables, boundary tests, reconciliation, error remediation, and pipeline monitoring**, alongside completeness, accuracy, consistency, uniqueness, and timeliness.
