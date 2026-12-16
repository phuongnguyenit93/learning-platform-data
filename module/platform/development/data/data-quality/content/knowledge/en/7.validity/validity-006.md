# Validating Numbers, Decimal Precision, and Rounding Rules

An order recording `amount_vnd = '100.499'` can pass a "looks like a number" check. If loaded directly into a `NUMERIC(18,2)` column, the database may automatically round it to `100.50`, causing us to **lose visibility that the original input had three decimal places**. In monetary reconciliation, how rounding is done and **when** rounding occurs can create discrepancies even when every step uses the right data type.

In the **Validity** chapter of the **DATA_QUALITY** module, we learn how to define and verify **rules for numeric values, decimal precision, and rounding**. These measurements complement the other five quality dimensions: **completeness, accuracy, consistency, uniqueness, and timeliness**. This lesson uses data profiling, SQL/PostgreSQL, Java `BigDecimal`, pre/post-transformation checks, quality thresholds, and handling of failing records.

> **Core message:** A value can be **syntactically valid** yet **wrong for the business domain**; it can be **arithmetically exact** yet **violate rounding rules**; and it can **reconcile internally** yet still be **inaccurate against the source document**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **data type**, **precision**, **scale**, the actual digit count in input strings, and business precision.
2. Specify validity rules for sign, value domain, units, decimal places, null values, and representation.
3. Explain the difference between exact decimals and binary floating-point numbers; know when to use `NUMERIC` or `BigDecimal`.
4. Distinguish common rounding modes, specifically `HALF_UP`, `HALF_EVEN`, `DOWN`, `CEILING`, and `FLOOR`, including negative numbers.
5. Write SQL to measure errors before casting, validate post-rounding numbers, and reconcile monetary totals across processing stages.
6. Apply Java 17+ to enforce numeric contracts and compute amounts consistently with approved policy.
7. Design metrics, `PASS/WARN/BLOCK` actions, quarantine handling, and per-source numeric error monitoring.

## 2. Three Validation Layers for Numeric Data

A numeric data rule typically has **three non-interchangeable layers**:

| Layer | Question | Violation Example |
|---|---|---|
| **Representation / Type** | Can it be read as a number per the exact input specification? | `'1,234.50'` under a contract allowing only decimal points and no grouping separators. |
| **Domain and Precision** | Does the value have the right sign, range, precision/scale, and unit? | Item quantity = -2; discount rate = 1.5 when contracted from 0 to 1. |
| **Rounding and Reconciliation** | Does the calculation use the right mode, rounding level, and rounding stage? | Rounding per line item instead of rounding the order total; using a different rounding mode than the settlement ledger. |

Examples:

- `'250.00'` is valid decimal syntax. Yet if it represents an **integer item count**, the two trailing zeros may be unwanted formatting; if it is a price, they may be completely valid.
- `'-150.25'` is syntactically valid, yet wrong if the field is **positive order revenue**; it can be valid if it is a **negative refund entry**.
- `'0.00'` is not missing and is syntactically valid. However, if a `SALE` transaction requires strictly positive values, this is invalid.
- `'999999999999999999999'` is all digits yet may exceed type capacity or business bounds.

Thus, checking **syntax** is only the starting point. A quality contract must specify **units and numeric meaning**: VND, USD, item count, percentage, time offset, coordinates, etc. Values of different units must never be compared or summed arbitrarily.

## 3. Precision, Scale, and Input Digit Count

### 3.1. Concepts in Decimal Data

In a typical `NUMERIC(p,s)` type:

- **Precision (`p`)**: Total number of decimal digits supported by the declared type.
- **Scale (`s`)**: Number of digits stored to the right of the decimal point.
- In PostgreSQL, `NUMERIC(18,4)` allows up to **14 integer digits** and stores **4 fractional digits**; inputs with more fractional digits are **rounded upon casting to the type**.

| Raw Data | Type / Issue | Comment |
|---|---|---|
| `12345.6789` | `NUMERIC(18,4)` | Represents this decimal value exactly. |
| `12345.6789` | `NUMERIC(18,2)` | On cast, PostgreSQL rounds to `12345.68`; original detail is lost if not stored separately. |
| `1.2300` | Representation limit of at most two digits after decimal point | **Violates string-digit counting**, even though numeric value equals `1.23`. |
| `1.2300` | Value granularity requirement of 0.01 | **Can be valid** because `1.2300 = 1.23` exactly. |
| `999.995` | Cast to `NUMERIC(5,2)` | Rounds to 1000.00, exceeding the three allowed integer digits and raising an overflow error. |

A common confusion is that **digit count in representation** does not always equal **numeric value granularity**. In `1.2300`, the trailing zeros do not change the value. The rule "input string may have at most two digits after the dot" differs from "value has no increment smaller than 0.01." Choose **one specific meaning** for each rule.

### 3.2. Exact Types vs. Binary Floating-Point

In PostgreSQL, `NUMERIC/DECIMAL` suits decimal arithmetic requiring exactness. In Java, `BigDecimal` suits money or metrics needing deterministic rounding. Conversely, `REAL/DOUBLE PRECISION` and Java `float/double` use **binary floating-point**, which cannot represent many decimal fractions like `0.1` exactly.

Java illustration:

```java
double total = 0.1 + 0.2;
System.out.println(total == 0.3); // false

BigDecimal exact = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));
System.out.println(exact.compareTo(new BigDecimal("0.3")) == 0);
// true
```

Do not construct `BigDecimal` for money via `new BigDecimal(0.1)`: that constructor receives the **already approximated binary value**. Use decimal strings (`new BigDecimal("0.1")`), integer minor units with explicit scale, or `BigDecimal.valueOf(...)` when converting an existing `double`, while examining upstream sources of inaccuracy.

In `BigDecimal`, `compareTo` compares **numeric value**; `equals` also compares **scale**. For example, `new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0`, whereas `equals` returns false. Clarify whether the rule tests **value** or **representation**.

## 4. Rounding Rules Must Be Contracted

**Rounding** is a potentially lossy transformation; **truncation** (dropping digits) is not nearest-neighbor rounding. A rounding rule must specify at minimum:

- **Unit**: e.g., VND, whole VND after rounding, or USD to cents.
- **Target scale**: `0` fractional digits for whole-VND amounts in the example.
- **Rounding mode**: `HALF_UP`, `HALF_EVEN`, `DOWN`, etc.
- **Rounding stage**: per line item, per tax component, after order sum, or at reconciliation.
- **Included records**: valid lines only; treatment of refunds, fees, negatives, and adjustments.
- **Accepted discrepancy**: zero tolerance or approved tolerance; denominator and monitoring.

### 4.1. Comparing Common Rounding Modes

| Mode | Rule | Example Rounding to Integer |
|---|---|---|
| `HALF_UP` | Nearest neighbor; ties round **away from 0** | `2.5 → 3`; `-2.5 → -3` |
| `HALF_EVEN` | Nearest neighbor; ties round to even last digit | `2.5 → 2`; `3.5 → 4`; `-2.5 → -2` |
| `DOWN` | Truncate toward **0** | `2.9 → 2`; `-2.9 → -2` |
| `UP` | Round **away from 0** if any nonzero fraction is dropped | `2.1 → 3`; `-2.1 → -3` |
| `CEILING` | Round toward **+∞** | `2.1 → 3`; `-2.1 → -2` |
| `FLOOR` | Round toward **-∞** | `2.1 → 2`; `-2.1 → -3` |

In PostgreSQL, `ROUND(numeric, scale)` rounds `NUMERIC` values to nearest with ties **away from 0**, matching `HALF_UP` for the examples above. **Do not generalize this behavior to `DOUBLE PRECISION`**; floating-point tie-breaking depends on implementation and environment. In Java, use `BigDecimal.setScale(scale, RoundingMode.HALF_UP)` when the contract requires identical behavior.

Whole-VND rounding example:

```sql
SELECT
    ROUND( 2.5::NUMERIC, 0) AS positive_half,  --  3
    ROUND(-2.5::NUMERIC, 0) AS negative_half,  -- -3
    ROUND( 2.49::NUMERIC, 0) AS lower_half,    --  2
    ROUND( 2.51::NUMERIC, 0) AS upper_half;    --  3
```

**There is no universally "correct" rounding mode for every business.** Mode and stage must be confirmed by business/finance owners, especially for payments, invoicing, taxes, or reconciliation.

### 4.2. Rounding Per Line Differs from Rounding After Summing

Suppose an order has two lines each with pre-round amount **10.50 VND**:

```text
Approach A — HALF_UP per line:
  ROUND(10.50, 0) + ROUND(10.50, 0)
  = 11 + 11 = 22 VND

Approach B — sum first, round after:
  ROUND(10.50 + 10.50, 0)
  = ROUND(21.00, 0) = 21 VND
```

A **1 VND difference** does not necessarily mean one system is "wrong at math"; the two systems may be **rounding at different stages**. Yet for any given business contract, only one approved formula is authoritative. Reconcile strictly against that formula rather than arbitrarily widening tolerance to hide differences.

SQL illustration:

```sql
WITH order_lines(line_id, amount_pre_round) AS (
    VALUES
      ('L1', 10.50::NUMERIC),
      ('L2', 10.50::NUMERIC)
)
SELECT
    SUM(ROUND(amount_pre_round, 0)) AS round_each_line,
    ROUND(SUM(amount_pre_round), 0) AS round_after_sum,
    SUM(ROUND(amount_pre_round, 0))
       - ROUND(SUM(amount_pre_round), 0) AS difference_vnd
FROM order_lines;
```

When tax, discount, and shipping fees apply, document calculation order and rounding precision **for every component**, not just a final `scale=0` at the end of the pipeline.

## 5. Sample Data Contract: VND Monetary Transactions

In this example, a pipeline ingests sales and refund transactions in batches. Raw data is retained as text **before casting**:

```text
raw_money_events(
    batch_id TEXT,
    event_id TEXT,
    txn_type TEXT,       -- SALE or REFUND
    currency_code TEXT,  -- VND
    amount_raw TEXT,     -- decimal string from source
    ingested_at TIMESTAMPTZ
)
```

Assumptions chosen **solely for this lesson**:

1. `(batch_id, event_id)` is the unique event key; `event_id` must be non-empty. Re-ingested events must have idempotent keys without duplication.
2. `amount_raw` accepts only an optional `-` sign, **1–13 integer digits**, an optional decimal point, and **1–4 fractional digits**. No grouping commas, currency symbols, exponents, or **internal** spaces; leading/trailing spaces may be trimmed per contract.
3. For pre-rounding checks, stage as `NUMERIC(18,4)`; business limit `ABS(amount) ≤ 1,000,000,000,000 VND`.
4. `SALE` requires a **positive** amount; `REFUND` requires a **negative** amount. `0` is invalid for both types.
5. Published output is **whole VND** via `ROUND(amount, 0)` with `HALF_UP` behavior. A non-zero pre-round amount that rounds to 0 must also **not be published**.
6. Every event must have `currency_code='VND'`. Do not convert USD to VND without an exchange rate, effective timestamp, and reference table version.

This is an **illustrative contract**. Complimentary transactions, partial refunds, other currencies, taxes/fees, and invoice rules may require different policies; never copy these assumptions into production without business-owner approval.

### 5.1. Cases to Classify

| `txn_type` | `amount_raw` | Classification | Reason |
|---|---|---|---|
| SALE | `'100.49'` | PASS, publish **100 VND** | Valid format, positive, and remains positive after rounding. |
| SALE | `'100.50'` | PASS, publish **101 VND** | HALF_UP at half-VND boundary. |
| SALE | `'0.49'` | FAIL | Positive pre-round, becomes **0 VND** after rounding. |
| SALE | `'-1.25'` | FAIL | Wrong sign for `SALE`. |
| REFUND | `'-10.50'` | PASS, publish **-11 VND** | Negative allowed for refunds; HALF_UP away from 0. |
| REFUND | `'-0.49'` | FAIL | Refund collapses to **0 VND** after rounding. |
| SALE | `'1,000.00'` | FAIL | Comma disallowed by syntax contract. |
| SALE | `'12.34567'` | FAIL | Has **5** decimal digits, exceeding limit of **4**. |
| SALE | `' 25.50 '` | PASS, publish **26 VND** | Only outer whitespace stripped. |
| SALE | `NULL` | FAIL | Missing required value, not zero. |

A single record can violate multiple rules simultaneously. To compute **distinct invalid records**, combine error flags with row-level **OR**; never sum per-rule violations and call that the failing record count.

## 6. Pre-Cast Syntax and Domain Validation in PostgreSQL

**Common pitfall:** Casting strings straight to `NUMERIC(18,0)` or `NUMERIC(18,2)` before checking can **round away violations before detection**. Malformed strings can also raise cast errors and abort the whole batch.

Below is a profiling query for **PostgreSQL 15+**; `$1` is the application-supplied `batch_id`. Regex caps digit counts **prior to cast** so syntactically valid strings fit inside `NUMERIC(18,4)`.

### 6.1. Generating Row-Level Error Flags

```sql
WITH normalized AS (
    SELECT
        batch_id,
        event_id,
        txn_type,
        currency_code,
        NULLIF(BTRIM(amount_raw), '') AS amount_token
    FROM raw_money_events
    WHERE batch_id = $1
),
shape AS (
    SELECT
        *,
        (amount_token IS NOT NULL
          AND amount_token ~ '^-?[0-9]{1,13}(\.[0-9]{1,4})?$')
            AS format_ok,
        CASE
            WHEN amount_token IS NULL THEN NULL
            WHEN POSITION('.' IN amount_token) > 0
                THEN LENGTH(SPLIT_PART(amount_token, '.', 2))
            ELSE 0
        END AS textual_scale
    FROM normalized
),
parsed AS (
    SELECT
        *,
        CASE
            WHEN format_ok THEN amount_token::NUMERIC(18,4)
            ELSE NULL
        END AS amount_decimal
    FROM shape
),
row_flags AS (
    SELECT
        *,
        (amount_token IS NULL) AS missing_amount,
        (amount_token IS NOT NULL AND NOT format_ok)
            AS invalid_format,
        (txn_type IS NULL
           OR txn_type NOT IN ('SALE', 'REFUND'))
            AS invalid_type,
        (currency_code IS DISTINCT FROM 'VND')
            AS invalid_currency,
        CASE
            WHEN amount_decimal IS NULL THEN FALSE
            WHEN txn_type = 'SALE' THEN amount_decimal <= 0
            WHEN txn_type = 'REFUND' THEN amount_decimal >= 0
            ELSE FALSE
        END AS invalid_sign,
        CASE
            WHEN amount_decimal IS NOT NULL
                THEN ROUND(amount_decimal, 0) = 0
            ELSE FALSE
        END AS rounded_to_zero,
        CASE
            WHEN amount_decimal IS NOT NULL
                THEN ABS(amount_decimal) > 1000000000000::NUMERIC
            ELSE FALSE
        END AS over_business_limit
    FROM parsed
)
SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE missing_amount) AS missing_amount,
    COUNT(*) FILTER (WHERE invalid_format) AS invalid_format,
    COUNT(*) FILTER (WHERE invalid_type) AS invalid_type,
    COUNT(*) FILTER (WHERE invalid_currency) AS invalid_currency,
    COUNT(*) FILTER (WHERE invalid_sign) AS invalid_sign,
    COUNT(*) FILTER (WHERE rounded_to_zero) AS rounded_to_zero,
    COUNT(*) FILTER (WHERE over_business_limit) AS over_business_limit,
    COUNT(*) FILTER (
        WHERE missing_amount
           OR invalid_format
           OR invalid_type
           OR invalid_currency
           OR invalid_sign
           OR rounded_to_zero
           OR over_business_limit
    ) AS distinct_invalid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE missing_amount
               OR invalid_format
               OR invalid_type
               OR invalid_currency
               OR invalid_sign
               OR rounded_to_zero
               OR over_business_limit
        ) / NULLIF(COUNT(*), 0),
        4
    ) AS invalid_row_pct
FROM row_flags;
```

**Explanation:**

- The `format_ok` regex allows `-123.4567` and `12`; it rejects `+` signs, grouping characters, exponents, internal whitespace, over 13 integer digits, or over 4 fractional digits.
- `amount_decimal` is constructed only when format passes, preventing downstream calculations from receiving malformed strings. Up to 13 integer digits + 4 fractional digits fits safely within `NUMERIC(18,4)`.
- `missing_amount` and `invalid_format` are separate error classes. Missing values are never cast to `0`.
- `invalid_sign` applies only when transaction type is valid `SALE`/`REFUND`; `invalid_type` is measured independently.
- `rounded_to_zero` is a **post-rounding** check, vital for sub-0.5 VND amounts.
- `over_business_limit` enforces the business domain **prior to publication**; the cap is illustrative.
- `textual_scale` reports fractional digits in the **source representation** as a diagnostic metric; in this example 0–4 is not an error.
- If the batch is empty, `invalid_row_pct = NULL`. Verify ingest schedule, manifest, and `checked_rows = 0`; **never treat that as PASS**.

The query above validates **numeric values and transaction types**, but does not measure `event_id` uniqueness, missing source records, timeliness, or ledger accuracy. Separate quality gates are required for those dimensions.

### 6.2. Testing "Written Digits" vs. "True Value Granularity"

These two rules are **not equivalent**:

```sql
WITH input_values(amount_raw) AS (
    VALUES ('1.2300'), ('1.2340'), ('1.23'), ('2')
),
normalized AS (
    SELECT amount_raw, amount_raw::NUMERIC AS amount_value
    FROM input_values
)
SELECT
    amount_raw,
    CASE
        WHEN POSITION('.' IN amount_raw) > 0
            THEN LENGTH(SPLIT_PART(amount_raw, '.', 2))
        ELSE 0
    END AS digits_after_dot_in_text,
    (amount_value = ROUND(amount_value, 2))
        AS value_is_exact_at_two_decimals
FROM normalized;
```

| Input | Fractional Digits in String | Value Exactly Representable to 2 Decimals? |
|---|---:|---|
| `1.2300` | 4 | Yes |
| `1.2340` | 4 | No |
| `1.23` | 2 | Yes |
| `2` | 0 | Yes |

If the contract mandates **formatting with at most two digits after the decimal point**, `1.2300` fails representation. If the contract mandates **value granularity no finer than 0.01**, `1.2300` is value-valid. Always specify whether a rule checks **textual scale** or **numeric exactness**.

### 6.3. Producing Published VND After Validation

The example below selects rows eligible for transformation; key gates, reconciliation, and source manifests must still run before final release:

```sql
WITH normalized AS (
    SELECT
        event_id, txn_type, currency_code,
        NULLIF(BTRIM(amount_raw), '') AS amount_token
    FROM raw_money_events
    WHERE batch_id = $1
),
parsed AS (
    SELECT
        event_id, txn_type, currency_code,
        CASE
            WHEN amount_token ~ '^-?[0-9]{1,13}(\.[0-9]{1,4})?$'
                THEN amount_token::NUMERIC(18,4)
            ELSE NULL
        END AS amount_decimal
    FROM normalized
)
SELECT
    event_id,
    txn_type,
    amount_decimal AS before_rounding,
    ROUND(amount_decimal, 0)::NUMERIC(18,0)
        AS published_amount_vnd
FROM parsed
WHERE currency_code = 'VND'
  AND ABS(amount_decimal) <= 1000000000000::NUMERIC
  AND (
       (txn_type = 'SALE'   AND amount_decimal > 0)
    OR (txn_type = 'REFUND' AND amount_decimal < 0)
  )
  AND ROUND(amount_decimal, 0) <> 0;
```

This illustrates filtering rows that pass **numeric value rules**. Never silently discard failing rows and report the batch as "100% passed": rejected counts, reason codes, and business impact must go to **quarantine**; source → accepted → rejected and accepted-key → target reconciliations must still run.

## 7. Reconciling Line-Level and Order-Level Rounding

Suppose target policy requires **per-line rounding**, then summing to the order; every table must follow the same contract:

```sql
-- stg_order_lines(batch_id, order_id, line_id, amount_pre_round)
WITH per_line AS (
    SELECT
        batch_id,
        order_id,
        line_id,
        amount_pre_round,
        ROUND(amount_pre_round, 0) AS rounded_line_vnd
    FROM stg_order_lines
    WHERE batch_id = $1
)
SELECT
    order_id,
    SUM(rounded_line_vnd) AS total_by_policy_vnd,
    ROUND(SUM(amount_pre_round), 0) AS alternative_round_at_end_vnd,
    SUM(rounded_line_vnd)
      - ROUND(SUM(amount_pre_round), 0)
        AS rounding_stage_difference_vnd
FROM per_line
GROUP BY order_id;
```

**Reconcile at the exact grain.** Verify `(batch_id, order_id, line_id)` uniqueness and completeness of valid lines before summing. If a JOIN to exchange rates or taxes duplicates lines, order totals become wrong even when every line's `amount_pre_round` is valid.

When comparing `total_by_policy_vnd` to an authoritative settlement ledger total, first align cutoff times, transaction statuses, currencies, refunds, and formulas. Valid syntax and precision on individual lines **do not prove the money total matches reality**.

### 7.1. Tolerance Is Not a Shortcut to Ignore Errors

Distinguish:

- **Calculation tolerance**: an approved variance bound stemming from rounding methodology or estimated quantities; has explicit units, scope, and reference.
- **Contract violation**: wrong `rounding mode` or wrong rounding stage; even a 1 VND difference must be classified as a violation if the contract mandates exact match.
- **Unmeasurable data**: missing reconciliation ledger, missing rule version, or unclosed snapshot; never treat as zero difference.

For many payment workflows, variance must equal **0 against the finalized calculation formula**, and every exception must be approved and audited. Never relax 0 to 1 VND simply because discrepancies keep appearing.

## 8. Java 17+: Numeric Validation and Rounding with BigDecimal

The Java implementation below enforces the exact contract from Section 5. Inputs are read as **strings**, constructing `BigDecimal` only after syntax passes. The returned result exposes **error reasons**, rather than silently returning a rounded number:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public final class MoneyRuleValidator {
    private static final Pattern DECIMAL_TEXT =
        Pattern.compile("-?[0-9]{1,13}(\\.[0-9]{1,4})?");
    private static final BigDecimal MAX_ABS =
        new BigDecimal("1000000000000");

    public enum Kind { SALE, REFUND }

    public record Result(
        boolean valid,
        BigDecimal amountBeforeRounding,
        BigDecimal publishedVnd,
        List<String> errors
    ) {}

    public static Result validate(Kind kind, String currency,
                                  String rawAmount) {
        List<String> errors = new ArrayList<>();
        if (kind == null) errors.add("UNKNOWN_TRANSACTION_KIND");
        if (!"VND".equals(currency)) errors.add("INVALID_CURRENCY");

        if (rawAmount == null || rawAmount.isBlank()) {
            errors.add("MISSING_AMOUNT");
            return new Result(false, null, null, List.copyOf(errors));
        }

        String text = rawAmount.trim();
        if (!DECIMAL_TEXT.matcher(text).matches()) {
            errors.add("INVALID_DECIMAL_FORMAT_OR_SCALE");
            return new Result(false, null, null, List.copyOf(errors));
        }

        BigDecimal amount = new BigDecimal(text);

        if (amount.abs().compareTo(MAX_ABS) > 0)
            errors.add("OUT_OF_BUSINESS_RANGE");

        if (kind == Kind.SALE && amount.signum() <= 0)
            errors.add("SALE_AMOUNT_NOT_POSITIVE");
        if (kind == Kind.REFUND && amount.signum() >= 0)
            errors.add("REFUND_AMOUNT_NOT_NEGATIVE");

        BigDecimal published =
            amount.setScale(0, RoundingMode.HALF_UP);

        if (published.signum() == 0)
            errors.add("ZERO_AFTER_ROUNDING");

        if (!errors.isEmpty()) {
            return new Result(false, amount, null,
                              List.copyOf(errors));
        }
        return new Result(true, amount, published, List.of());
    }

    public static void main(String[] args) {
        System.out.println(validate(Kind.SALE, "VND", "100.50"));
        // PASS: publishedVnd = 101
        System.out.println(validate(Kind.REFUND, "VND", "-10.50"));
        // PASS: publishedVnd = -11
        System.out.println(validate(Kind.SALE, "VND", "0.49"));
        // FAIL: ZERO_AFTER_ROUNDING
        System.out.println(validate(Kind.SALE, "VND", "12.34567"));
        // FAIL: INVALID_DECIMAL_FORMAT_OR_SCALE
    }
}
```

In production, add event IDs, rule version, pipeline build, timestamps, business fields, log redaction for sensitive data, and source–target reconciliation. Never use `new BigDecimal(double)` for money. For **division** with non-terminating decimal expansions such as `1 ÷ 3`, specify **scale and rounding mode** or `MathContext` per contract; otherwise `BigDecimal.divide` can throw `ArithmeticException`.

### 8.1. Cross-Checking Consistency Between SQL and Java

Run a shared test suite through both implementations:

| Input | PostgreSQL `ROUND(NUMERIC,0)` | Java `HALF_UP` |
|---|---:|---:|
| `100.49` | 100 | 100 |
| `100.50` | 101 | 101 |
| `-10.50` | -11 | -11 |
| `-10.49` | -10 | -10 |
| `0.49` | 0 | 0 (then rejected by business rule) |
| `1.2300` | 1 | 1 |

Test **negative, positive, zero, half-unit ties, precision bounds, missing inputs, and overlong strings**. Never compare only positive integers without fractions.

## 9. Choosing Quality Metrics and Enforcement Actions

A minimal metric suite for numeric validation should include:

| Metric | Formula | Meaning |
|---|---|---|
| `missing_amount_rows` | Count `NULL`/empty strings | Numeric field completeness |
| `invalid_format_rows` | Count strings failing regex post-normalization | Representation validity |
| `invalid_sign_rows` | Count wrong sign for `SALE/REFUND` | Business validity |
| `out_of_range_rows` | Count numbers exceeding domain bounds | Value-limit control |
| `rounded_to_zero_rows` | Count non-zero inputs rounding to 0 (or all zeroed rows, as defined) | Rounding impact check |
| `distinct_invalid_rows` | Count rows violating **at least one** rule | Quarantine/block rate |
| `rounding_mismatch_rows` | Count target rows differing from authoritative calculation | Transformation check |
| `reconciliation_difference_vnd` | Total VND difference vs. authoritative source | Consistency/accuracy within reconciliation scope |
| `pipeline_p95_latency` | p95 delay from source timestamp to output | Timeliness; define measurement anchors |

Error rate formula:

```text
invalid_row_pct
   = 100 × distinct_invalid_rows / checked_rows
```

The denominator is the count of **eligible rows** at a finalized point. If one row has both a wrong sign and rounds to zero, it counts **once** in `distinct_invalid_rows`, even though two rule checks failed. When `checked_rows = 0`, the rate is **UNKNOWN/NOT_MEASURED**; inspect the schedule and manifest.

### 9.1. Risk- and Purpose-Based Thresholds

| Situation | Illustrative Rule | Action |
|---|---|---|
| Settlement / Payment data | Zero tolerance for malformed numbers, wrong signs, or formula mismatches | **BLOCK** affected dataset, fix, and reconcile again. |
| Operational KPI dashboards | Revenue money fields must meet contract; secondary descriptive fields may warn | **BLOCK** revenue KPIs on numeric errors; keep bad KPIs out of reports. |
| Exploratory analysis | Valid subset may be used with exclusion flags if approved | **WARN** and disclose denominator, excluded rows, and distribution impact. |
| Reference / FX rate outage | Unknown unit, FX rate, or reconciliation version | **UNKNOWN/BLOCK** per policy; never guess. |

Never average all rules into a single score to "offset" money errors. Thresholds must have an owner, effective version, and scope; assumptions in this lesson are **illustrative**, not universal financial regulations.

## 10. Handling Errors and Monitoring Post-Transformation

When numeric values fail checks, avoid **silent cleaning** by casting and discarding raw clues. Recommended workflow:

1. **Preserve raw input** in secure raw storage alongside `batch_id`, `event_id`, `source_system`, `rule_id`, `rule_version`, timestamp, and unit.
2. **Classify errors**: missing, malformed, wrong sign/domain, precision/scale overflow, rounded-to-zero, wrong rounding policy, or reconciliation mismatch.
3. **Tag valid/quarantined rows** per contract; a row with multiple failures remains **one quarantined record**, while `reason_code`s can be stored as a list.
4. **Trace root cause**: bad source payload, sign mapping bug, locale format shift, premature cast to `NUMERIC(p,s)`, row-multiplying JOIN, or rounding at the wrong stage.
5. **Fix at the origin**, replay idempotently, reconcile row counts and key sets, and inspect both `amount_pre_round` and `amount_published`.
6. **Monitor by source, version, and time**: format error rate, tie-rounding counts, variance amounts, quarantined counts, unmeasured share, and publication SLA.

For example, a new API switches `'1234.56'` to `'1.234,56'` in a localized format. The current regex will spike `invalid_format_rows`; this may be a **contract change** rather than wrong amounts. If the source owner approves the new format, create a **new versioned parse rule and shadow-test it**, rather than guessing comma/dot replacements since `'1,234'` is ambiguous.

Track **monetary value affected** as well as row error rate: 1 bad row out of 100,000 could be a huge transaction. In monetary reports, never put personal or sensitive data into metric labels; link to evidence in an access-controlled audit store.

## 11. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Casting strings directly to `NUMERIC(18,2)` before checking | Source scale may be rounded away and representation bugs hidden | Validate `amount_raw` first; keep raw and rule version |
| Using `double` for money | Binary representation drift affects equality and rounding | Use `NUMERIC`/`BigDecimal` and explicit contracts |
| Treating `0` as `NULL` | Conflates missingness with genuine zero values | Measure completeness and validity separately |
| Checking positivity only before rounding | `0.49` becomes 0 VND yet still gets published | Validate post-rounding outcomes too |
| Specifying `scale` without rounding mode | Two systems diverge on half-way ties | Specify `HALF_UP/HALF_EVEN` explicitly and test negatives |
| Rounding per line in one layer and per order in another | Totals diverge despite identical source data | Lock calculation order and reconcile at the same grain |
| Widening tolerance to pass gates | Masks rounding or monetary bugs | Investigate, version formulas; require formal exception approval |
| Ignoring rejected data | Output reports look clean while transactions vanish | Quarantine and reconcile row counts, keys, and amounts |
| Comparing amounts across different units directly | False alarms or missed discrepancies | Standardize currency, FX rate, effective date, and rounding |

## 12. Hands-on Exercise

A batch contains 10 VND monetary events:

| `event_id` | Type | `amount_raw` |
|---|---|---|
| E01 | SALE | `100.49` |
| E02 | SALE | `100.50` |
| E03 | SALE | `0.49` |
| E04 | SALE | `-1.25` |
| E05 | REFUND | `-10.50` |
| E06 | REFUND | `-0.49` |
| E07 | SALE | `1,000.00` |
| E08 | SALE | `12.34567` |
| E09 | SALE | ` 25.50 ` |
| E10 | SALE | `NULL` |

Assume all have `currency_code='VND'`, unique `event_id`s, and the contract from Section 5: at most 13 integer digits, at most 4 fractional digits, `SALE > 0`, `REFUND < 0`, `HALF_UP` rounding to whole VND, and post-round result cannot equal 0.

**Tasks:**

1. Classify each event as `PASS/FAIL` and list error codes for `FAIL`.
2. Count valid rows, distinct invalid rows, and batch error rate.
3. Compute the **total rounded amount of PASS events**; exclude FAIL rows.
4. Given two lines of `10.50` each, prove order totals differ between rounding before vs. after summing.
5. Why can `1.2300` pass two-decimal value precision yet fail a contract limiting **string representation** to at most two fractional digits?
6. List at least three pieces of evidence needed to investigate discrepancies between PostgreSQL and Java.

### Reference Answers

1. `E01 PASS → 100`; `E02 PASS → 101`; `E03 FAIL (ZERO_AFTER_ROUNDING)`; `E04 FAIL (SALE_AMOUNT_NOT_POSITIVE)`; `E05 PASS → -11`; `E06 FAIL (ZERO_AFTER_ROUNDING)`; `E07 FAIL (INVALID_DECIMAL_FORMAT_OR_SCALE: comma)`; `E08 FAIL (INVALID_DECIMAL_FORMAT_OR_SCALE: five fractional digits)`; `E09 PASS → 26`; `E10 FAIL (MISSING_AMOUNT)`.
2. **4 PASS rows**, **6 FAIL rows** out of 10; error rate `6 / 10 × 100 = 60%`. In this sample, each FAIL row has one primary cause; real data may trigger multiple causes per row.
3. Sum of PASS rows: `100 + 101 - 11 + 26 = 216 VND`. This is net signed amount per contract, not gross `SALE`-only revenue.
4. `ROUND(10.50,0)+ROUND(10.50,0)=22`; `ROUND(10.50+10.50,0)=21`. Difference of **1 VND** due to rounding stage.
5. `1.2300` has numeric value **1.23**, exact at the 0.01 level; yet the string has **4 fractional digits**, violating a "max 2 digits" format rule.
6. Keep **raw value**, `rule_id` and version, `rounding_mode`, `scale`, **rounding stage**, `run_id`/`batch_id`, SQL/Java versions, currency unit, pre/post-rounding values, and reconciliation snapshot/source.

## 13. Summary

Proper numeric validation means **check before casting → validate domain, sign, and unit → verify precision/scale at the contracted level → apply the exact rounding mode and stage → validate post-transformation output → reconcile against authoritative sources**. Preserve raw values, metric numerators/denominators, rule versions, quarantine reasons, and pipeline lineage. A number stored without error is not automatically **valid**, and an internally consistent rounded total is not necessarily **business-accurate**.
