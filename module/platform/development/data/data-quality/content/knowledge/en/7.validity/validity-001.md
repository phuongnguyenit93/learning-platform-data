# Data Type Validation and Safe Type Conversion

## 1. Why Is Data That "Can Be Cast" Not Necessarily Valid?

When ingesting orders from CSVs, APIs, and partner systems, an amount field may arrive as `"1250.50"`, `"1,250.50"`, `"12.345"`, or `"unknown"`. These strings do not necessarily convert to the same numeric type under the same rules. Similarly, `"2026-02-30"` has the valid date shape `YYYY-MM-DD` yet is **not an existing date**; `"000123"` converts to an integer but may strip leading zeros from an **identifier**.

In the **DATA_QUALITY** module, **validity** is the degree to which data conforms to the types, representation formats, value domains, and constraints published in the **data contract**. Data type validation and safe conversion are two critical parts of validity, yet they are not synonymous with:

- **Completeness:** Does a required field have a value?
- **Accuracy:** Does the value match reality or a trusted source document?
- **Consistency:** Do columns and systems follow the same business relationships?
- **Uniqueness:** Are records duplicated by business key?
- **Timeliness:** Does data arrive and get published within the SLA?

For example, an amount `"1250.50"` of valid decimal type and within bounds can still be wrong compared to the verified invoice. Conversely, an order with an accurate amount that arrives late may fail to serve real-time reporting.

**Safe conversion** is not merely "calling a parse function without throwing an error." It must guarantee that **no meaning is lost, no unapproved rounding occurs, no arbitrary unit/time zone changes happen, no leading zeros of identifiers are dropped**, and **the reason each value was accepted or rejected can be explained**.

### Lesson Objectives

Upon completion, learners will be able to:

1. Distinguish **physical type**, **logical type**, **source representation**, and **business domain**.
2. Define explicit conversion rules for integers, decimals, booleans, dates, and timestamps.
3. Separate failures into **missing**, **syntax errors**, **target type overflow**, **non-existent calendar dates**, and **business domain violations**.
4. Write PostgreSQL queries and Java 17 code for controlled conversion without breaking an entire batch.
5. Measure conversion success rate, check coverage, and impact by source/batch.
6. Design quality gates, quarantine, anomaly alerting, and reproducible replay.

## 2. Four Layers to Check Before Casting

Suppose an `amount_text` field arrives as a string. The system needs to answer sequentially:

| Check Layer | Question | Illustration |
|---|---|---|
| **1. Presence** | Is a required field `NULL`, empty, whitespace-only, or a placeholder? | `NULL` requires reason code `MISSING`, not conversion to `0`. |
| **2. Syntax/Format** | Does the string follow the allowed representation pattern? | The contract requires a decimal point; `"1,250.50"` fails that pattern. |
| **3. Target Type Representability** | Does the value convert **exactly** to the chosen type without overflow? | `"9999999999999999999"` does not fit in a 32-bit `integer`. |
| **4. Business Domain** | Is the parsed value within the allowed range for this transaction type? | `-10.00` is a valid decimal but may be invalid for standard sales orders. |

For date data, **calendar validity** must also be checked: regex only tells whether a date has the shape `YYYY-MM-DD`, whereas a strict parser determines that `2026-02-30` does not exist.

**Practical rule:** Retain both `raw_value` and `typed_value` (if convertible), along with `rule_id`, `reason_code`, `rule_version`, `batch_id`, and source record ID. Do not write a default value into the curated column and erase error traces.

### Physical Type vs. Logical Type

| Source Field | Physical Type on Receipt | Logical Type | Warning |
|---|---|---|---|
| `order_id = "000123"` | `text` | Text **identifier** | Do not convert to integer because leading zeros are lost. |
| `quantity_text = "3"` | `text` | Positive integer | Check integer syntax, range, and whether leading zeros are allowed. |
| `amount_text = "1250.50"` | `text` | Decimal with explicit precision/scale | Do not default to `float` or `double` for money. |
| `order_date_text = "2026-12-01"` | `text` | Calendar date (date-only) | Do not automatically add UTC or a time zone when only a date exists. |
| `active_text = "false"` | `text` | Boolean | Do not accept `0` or `"yes"` unless permitted by the contract. |
| `event_time_text` | `text` | Timestamp with offset/zone | Must specify time zone and handling of nonexistent/ambiguous times. |

Choosing the wrong type can produce bad data **even when the CAST succeeds**. For example, postal code `"00123"` should not be stored as a numeric type; a decimal amount should not be silently rounded when cast to `numeric(10,2)`.

## 3. Writing the Conversion Contract Before Writing Code

This lesson uses an order intake table `raw_orders` with text columns: `quantity_text`, `amount_text`, `order_date_text`, `active_text`. All of these fields are **required** for the standard sales order dataset under consideration.

Sample contract:

| Field | Allowed Syntax After Normalization | Target Type | Business Domain |
|---|---|---|---|
| `quantity_text` | `^[1-9][0-9]{0,5}$` | `integer` | From 1 to **100,000** items. |
| `amount_text` | `^(0\|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$` | `numeric(12,2)` | From 0 to **1,000,000,000** currency units. |
| `order_date_text` | `YYYY-MM-DD` valid real calendar date | `date` | From **2020-01-01** to the **closed business date**. |
| `active_text` | `true` or `false`, case-insensitive | `boolean` | Both `true` and `false` are valid. |

The bounds above are **training assumptions**, not industry standards or universal defaults. If a module handles refund transactions, negative amounts may be valid; if values exceed 1 billion, corresponding decimal types and policies are required. The key is that **the contract states bounds explicitly**, avoiding inference from a few clean examples.

We allow stripping **ASCII spaces `U+0020` at both ends**, but **do not** silently convert commas to periods, strip internal characters, recognize currency symbols, or turn the literal `"null"` into SQL `NULL` unless declared as a placeholder. In practice, Unicode whitespace requires an explicit policy; PostgreSQL's default `BTRIM` and Java's `String.strip()` do not behave identically.

### Why Choose Precision/Scale Together with Regex?

`numeric(12,2)` stores **12 digits** total with **2 decimal digits**, meaning at most 10 integer digits. The money regex in this lesson limits values to **at most 10 integer digits and 2 fractional digits**, so syntactically valid strings fit within the target type's representation capacity. If only regex `^[0-9]+(\.[0-9]+)?$` were used, a very long value could overflow upon casting.

**Note:** PostgreSQL may **round** values that have too many decimal places when casting to `numeric(p,s)`. Therefore, **allowed scale must be verified before CAST**, rather than relying on CAST to raise errors for every precision loss.

## 4. Classifying Errors Without Losing Data

A conversion rule can emit outcomes:

| Reason Code | Meaning | Example |
|---|---|---|
| `OK` | Converted to target type without information loss and passed business domain. | `amount_text = "10.50"`. |
| `MISSING` | Required field is missing, empty, or whitespace per contract. | `quantity_text = NULL`. |
| `FORMAT_FAIL` | Representation violates allowed syntax. | `"1,250.50"`, `"TRUE!"`, `"05"` when leading zeros are disallowed. |
| `TYPE_RANGE_FAIL` | Syntactically valid in principle but unrepresentable in the target type. | Number too large for `integer` if parser did not pre-limit length. |
| `INVALID_CALENDAR_DATE` | ISO-like date string whose calendar date does not exist. | `"2026-02-30"`. |
| `DOMAIN_FAIL` | Convertible, yet violates a business rule. | Quantity `999999` exceeds ceiling 100,000. |
| `NOT_APPLICABLE` | Rule does not apply to the confirmed record type. | Refund code check does not apply to standard sales orders. |
| `NOT_EVALUATED` | Should have been checked, but no reliable result was obtained. | Parse job timed out or reference catalog version missing. |

In rule results, two independent fields can be used: `outcome = PASS/FAIL/NOT_APPLICABLE/NOT_EVALUATED` and `reason_code` as above. `MISSING` typically belongs to the **completeness** dimension, whereas `FORMAT_FAIL` or `DOMAIN_FAIL` belongs to **validity**; a combined mandatory rule may record `FAIL + MISSING`, but must not claim "accuracy has been measured."

Do not automatically turn **technical execution errors** into data `FAIL`. If an entire check suite fails due to connection errors, affected rows must be marked **not evaluated**, lowering coverage and blocking certification rather than concluding that all rows are invalid.

```mermaid
flowchart TD
    A["Raw text + source metadata"] --> B{"Required field present?"}
    B -->|No| C["FAIL: MISSING"]
    B -->|Yes| D{"Matches target type shape?"}
    D -->|No| E["FAIL: FORMAT_FAIL"]
    D -->|Yes| F{"Parseable without information loss?"}
    F -->|No| G["FAIL: TYPE_RANGE / INVALID_DATE"]
    F -->|Yes| H{"Within business domain?"}
    H -->|No| I["FAIL: DOMAIN_FAIL"]
    H -->|Yes| J["PASS + typed_value"]
    C --> K["Reason + quarantine/repair"]
    E --> K
    G --> K
    I --> K
    J --> L["Typed table + metrics"]
    K --> L
```

## 5. PostgreSQL: Checking Before Casting

Assume the source table already exists:

```text
raw_orders(
    batch_id          text,
    ingest_row_id     text,
    source_system     text,
    quantity_text     text,
    amount_text       text,
    order_date_text   text,
    active_text       text
)
```

Each `(batch_id, ingest_row_id)` represents **one received row**; this is the technical grain so that two rows with duplicate order keys are not lost. `:batch_id` and `:business_date` are **bind parameters supplied by the job** (the date parameter has type `date`), not SQL variables inherently present in every PostgreSQL runner.

### 5.1. Why Not CAST an Entire Column Immediately?

```sql
-- Do not run directly on unverified raw data:
SELECT amount_text::numeric(12,2)
FROM raw_orders
WHERE batch_id = :batch_id;
```

If one row contains `'abc'`, the entire statement can fail. If it contains `'12.345'`, casting to `numeric(12,2)` can round to the scale instead of raising an error. Both situations are dangerous if the pipeline **fails to record the offending row and reason**.

### 5.2. Strict ISO Date Try-Parse Function

In PostgreSQL, regex only verifies string structure; actual calendar conversion is needed. Define a function that accepts only `YYYY-MM-DD` calendar dates and returns `NULL` when invalid:

```sql
CREATE OR REPLACE FUNCTION dq_try_iso_date(p_text text)
RETURNS date
LANGUAGE plpgsql
STABLE
STRICT
AS $$
DECLARE
    parsed_date date;
BEGIN
    IF p_text !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
        RETURN NULL;
    END IF;

    parsed_date := p_text::date;
    -- Ensure the result is not interpreted into a different representation.
    IF TO_CHAR(parsed_date, 'YYYY-MM-DD') <> p_text THEN
        RETURN NULL;
    END IF;
    RETURN parsed_date;
EXCEPTION
    WHEN invalid_datetime_format OR datetime_field_overflow THEN
        RETURN NULL;
END;
$$;
```

The function above is an example for PostgreSQL environments that permit creating functions. If an environment disallows creating functions, perform safe parsing in Java or an appropriate ETL layer, then load the parsed results and reason codes. Do not use a date conversion function that automatically adjusts out-of-range dates without verifying source date validity.

### 5.3. Classifying and Casting per Field

The query below separates **controlled normalization → parsing → domain evaluation → emitting rule results**. Regex limits digit counts prior to casting so `integer` and `numeric(12,2)` do not overflow.

```sql
WITH normalized AS (
    SELECT
        batch_id,
        ingest_row_id,
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 'UNKNOWN_SOURCE') AS source_group,
        NULLIF(BTRIM(quantity_text), '') AS quantity_norm,
        NULLIF(BTRIM(amount_text), '') AS amount_norm,
        NULLIF(BTRIM(order_date_text), '') AS date_norm,
        NULLIF(BTRIM(active_text), '') AS active_norm
    FROM raw_orders
    WHERE batch_id = :batch_id
),
parsed AS (
    SELECT n.*,
        CASE WHEN quantity_norm ~ '^[1-9][0-9]{0,5}$'
             THEN quantity_norm::integer
             ELSE NULL END AS quantity_value,
        CASE WHEN amount_norm ~
                  '^(0|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$'
             THEN amount_norm::numeric(12,2)
             ELSE NULL END AS amount_value,
        dq_try_iso_date(date_norm) AS order_date_value,
        CASE
            WHEN LOWER(active_norm) = 'true' THEN TRUE
            WHEN LOWER(active_norm) = 'false' THEN FALSE
            ELSE NULL
        END AS active_value
    FROM normalized AS n
),
assessed AS (
    SELECT p.*,
        CASE
            WHEN quantity_norm IS NULL THEN 'MISSING'
            WHEN quantity_value IS NULL THEN 'FORMAT_FAIL'
            WHEN quantity_value > 100000 THEN 'DOMAIN_FAIL'
            ELSE 'OK'
        END AS quantity_reason,
        CASE
            WHEN amount_norm IS NULL THEN 'MISSING'
            WHEN amount_value IS NULL THEN 'FORMAT_FAIL'
            WHEN amount_value > 1000000000 THEN 'DOMAIN_FAIL'
            ELSE 'OK'
        END AS amount_reason,
        CASE
            WHEN date_norm IS NULL THEN 'MISSING'
            WHEN date_norm !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                 THEN 'FORMAT_FAIL'
            WHEN order_date_value IS NULL THEN 'INVALID_CALENDAR_DATE'
            WHEN order_date_value < DATE '2020-01-01'
              OR order_date_value > CAST(:business_date AS date)
                 THEN 'DOMAIN_FAIL'
            ELSE 'OK'
        END AS date_reason,
        CASE
            WHEN active_norm IS NULL THEN 'MISSING'
            WHEN active_value IS NULL THEN 'FORMAT_FAIL'
            ELSE 'OK'
        END AS active_reason
    FROM parsed AS p
)
SELECT
    a.batch_id,
    a.ingest_row_id,
    a.source_group,
    r.rule_id,
    CASE WHEN r.reason_code = 'OK' THEN 'PASS'
         ELSE 'FAIL' END AS outcome,
    r.reason_code
FROM assessed AS a
CROSS JOIN LATERAL (
    VALUES
        ('DQ-VALID-QTY', a.quantity_reason),
        ('DQ-VALID-AMOUNT', a.amount_reason),
        ('DQ-VALID-DATE', a.date_reason),
        ('DQ-VALID-BOOL', a.active_reason)
) AS r(rule_id, reason_code)
ORDER BY a.ingest_row_id, r.rule_id;
```

**Important points when reading the SQL:**

1. `NULLIF(BTRIM(...), '')` folds SQL `NULL` and strings containing only **leading/trailing ASCII spaces** into the missing state; tabs, NBSP, and other Unicode whitespace require an explicit policy. For source investigation, **raw fields** must still be retained and `NULL`, empty string, and whitespace-only counts tracked separately during profiling.
2. `quantity_value` is cast only if the string has **1–6 digits** starting from 1 to 9; thus it cannot overflow `integer`. `"05"` violates the specified *representation format* even though a lenient parser could parse it as 5.
3. `amount_value` is produced only after verifying at most 10 integer digits and at most 2 fractional digits. `"1,250.00"` and `"12.345"` are not silently altered or rounded.
4. `order_date_value` is genuinely parsed, not merely regex-checked. `"2026-02-30"` has a valid shape but returns `INVALID_CALENDAR_DATE`.
5. `active_value = FALSE` **is a valid result**, not missing. Only `active_value IS NULL` indicates unparseable or absent input.
6. These are four **mandatory per-row rules** for the example. A system with optional rules must separate `NOT_APPLICABLE`; if the parser step hits an infrastructure error, it must emit `NOT_EVALUATED` rather than automatically marking data `FAIL`.

### 5.4. Promoting Typed Values to a Curated Table

After classification, promote to the typed table only when rules **mandatory for the intended use** pass; route the remainder to quarantine or a remediation queue. One design stores results in a staging table containing typed columns and error flags:

```text
dq_order_cast_results(
    run_id, batch_id, ingest_row_id,
    source_system, rule_set_version,
    quantity_value integer,
    amount_value numeric(12,2),
    order_date_value date,
    active_value boolean,
    has_blocking_error boolean,
    checked_at timestamptz
)
```

Do not use statements like `CAST(amount_text AS numeric)` directly in a production `INSERT` unless every record is guaranteed convertible. Preserve raw values and idempotency: the same `run_id` and `ingest_row_id` must not produce two final outcomes for one rule on job retry.

## 6. Tricky Edge Cases That Cause Silent Errors

### 6.1. Integers: Leading Zeros, Signs, and Overflow

For **item quantities**, the example contract accepts only `1` to `100000`, disallowing `+` signs, internal spaces, or leading zeros. `"05"` receives `FORMAT_FAIL`, not because 5 is out of range, but because **the representation is disallowed**. For **postal codes or order codes**, do not parse as numbers in the first place: leading zeros may carry identifying meaning.

Very large numbers must be caught **before** casting to `integer` in SQL. Java's `Integer.parseInt` throws `NumberFormatException` on overflow; do not catch it and assign 0 or truncate digits.

### 6.2. Decimals and Money: Precision, Scale, and Locale

| Value | Verdict Under Example Contract | Reason |
|---|---|---|
| `"0"` | Allowed | Non-negative, at most two fractional digits. |
| `"10.5"` | Allowed | Can be type-normalized to `10.50` without changing value. |
| `"12.345"` | `FORMAT_FAIL` | Has three fractional digits; do not auto-round. |
| `"1,250.00"` | `FORMAT_FAIL` | Comma is not permitted by the contract. |
| `"-50.00"` | `FORMAT_FAIL` under sample contract | Sales orders forbid negative signs; refunds need a separate contract/rule. |
| `"1e3"` | `FORMAT_FAIL` | Scientific notation is not declared. |
| `"9999999999.99"` | `DOMAIN_FAIL` | Fits `numeric(12,2)` but exceeds the 1 billion business ceiling. |

`"1,250"` can mean **one thousand two hundred fifty** or **one point two five zero** depending on locale. Do not replace `,` with `.` or strip commas before knowing the source's locale and semantics. If a contract allows multiple locales, build a converter **versioned per source** with golden reference test cases.

Do not use `double` for monetary reconciliation when exact decimal digits are required; prefer `BigDecimal` in Java and `numeric` in PostgreSQL, accompanied by agreed unit, scale, and rounding rules.

### 6.3. Dates and Timestamps: Parsing Correctly Is Not Enough

`"2026-02-30"` has valid shape but invalid calendar date; `"2024-02-29"` is a valid date. `"2026/12/01"` may be valid for a slash-delimited source, yet fails the example's **ISO contract**. `"2026-12-11"` is an existing date yet may exceed the **business date** `2026-12-10` and receive `DOMAIN_FAIL`.

Distinguish:

- **Business date (`LocalDate`/`date`):** carries no inherent time zone or time of day.
- **Absolute instant (`Instant`/`timestamptz`):** requires a specified offset/time zone when parsing, not guessed from the host environment.
- **Local clock time:** may not exist or may occur twice during Daylight Saving Time transitions in some regions; requires timezone and resolver rules.

If an offset is missing from a timestamp string whose target type is an absolute instant, **do not silently assign UTC** unless the contract explicitly states the source data is always UTC. For timestamp data, validate **time precision**, **format**, and **SLA** separately.

### 6.4. Booleans: Do Not Let the Parser Swallow Errors

Some convenience libraries interpret many strings as false or truthy/falsy without raising errors. For instance, Java's `Boolean.parseBoolean("abc")` returns `false`, and `Boolean.parseBoolean(null)` also returns `false`. That conflates invalid input with valid negation.

When a contract accepts only `true`/`false`, verify the allowed vocabulary **before** converting. `"false"` is `PASS` with value `false`; `"0"` and `"yes"` are `FORMAT_FAIL` until the business expands the contract.

## 7. Java 17: A Parser Returning Both Value and Reason

The example below does not use exceptions for normal data flow control; it checks syntax and domain before constructing typed values. Date parsing uses `LocalDate` with `ResolverStyle.STRICT`. Normalization strips **only ASCII spaces `U+0020` at both ends** to match the contract and PostgreSQL's default `BTRIM`.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;
import java.util.regex.Pattern;

public final class SafeTypeValidator {
    public enum Code {
        OK, MISSING, FORMAT_FAIL, INVALID_CALENDAR_DATE, DOMAIN_FAIL
    }

    public record Result<T>(T value, Code code) {
        public boolean passed() {
            return code == Code.OK;
        }
    }

    private static final Pattern QUANTITY =
        Pattern.compile("[1-9][0-9]{0,5}");
    private static final Pattern AMOUNT =
        Pattern.compile("(?:0|[1-9][0-9]{0,9})(?:\\.[0-9]{1,2})?");
    private static final Pattern DATE =
        Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");

    private static final DateTimeFormatter ISO_DATE =
        DateTimeFormatter.ISO_LOCAL_DATE
            .withResolverStyle(ResolverStyle.STRICT);
    private static final BigDecimal MAX_AMOUNT =
        new BigDecimal("1000000000");

    private static String normalizeAsciiSpaces(String raw) {
        if (raw == null) return null;
        int start = 0;
        int end = raw.length();
        while (start < end && raw.charAt(start) == ' ') start++;
        while (end > start && raw.charAt(end - 1) == ' ') end--;
        String candidate = raw.substring(start, end);
        return candidate.isEmpty() ? null : candidate;
    }

    public static Result<Integer> quantity(String raw) {
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        if (!QUANTITY.matcher(s).matches()) {
            return new Result<>(null, Code.FORMAT_FAIL);
        }
        // Regex limits to at most six digits, so Integer.parseInt cannot overflow.
        int value = Integer.parseInt(s);
        if (value > 100000) {
            return new Result<>(value, Code.DOMAIN_FAIL);
        }
        return new Result<>(value, Code.OK);
    }

    public static Result<BigDecimal> amount(String raw) {
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        if (!AMOUNT.matcher(s).matches()) {
            return new Result<>(null, Code.FORMAT_FAIL);
        }
        BigDecimal value = new BigDecimal(s).setScale(2);
        if (value.compareTo(MAX_AMOUNT) > 0) {
            return new Result<>(value, Code.DOMAIN_FAIL);
        }
        return new Result<>(value, Code.OK);
    }

    public static Result<LocalDate> orderDate(
        String raw, LocalDate businessDate
    ) {
        if (businessDate == null) {
            throw new IllegalArgumentException(
                "Business date must be fixed for the evaluation run");
        }
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        if (!DATE.matcher(s).matches()) {
            return new Result<>(null, Code.FORMAT_FAIL);
        }
        final LocalDate value;
        try {
            value = LocalDate.parse(s, ISO_DATE);
        } catch (DateTimeParseException ex) {
            return new Result<>(null, Code.INVALID_CALENDAR_DATE);
        }
        if (value.isBefore(LocalDate.of(2020, 1, 1))
                || value.isAfter(businessDate)) {
            return new Result<>(value, Code.DOMAIN_FAIL);
        }
        return new Result<>(value, Code.OK);
    }

    public static Result<Boolean> active(String raw) {
        String s = normalizeAsciiSpaces(raw);
        if (s == null) return new Result<>(null, Code.MISSING);
        switch (s.toLowerCase(Locale.ROOT)) {
            case "true":
                return new Result<>(true, Code.OK);
            case "false":
                return new Result<>(false, Code.OK);
            default:
                return new Result<>(null, Code.FORMAT_FAIL);
        }
    }
}
```

### Usage and Output

```java
import java.time.LocalDate;

class Demo {
    public static void main(String[] args) {
        LocalDate businessDate = LocalDate.of(2026, 12, 10);

        System.out.println(
            SafeTypeValidator.quantity(" 4 ").code());  // OK
        System.out.println(
            SafeTypeValidator.quantity("05").code());   // FORMAT_FAIL
        System.out.println(
            SafeTypeValidator.amount("12.345").code()); // FORMAT_FAIL
        System.out.println(
            SafeTypeValidator.orderDate(
                "2026-02-30", businessDate).code());     // INVALID_CALENDAR_DATE
        System.out.println(
            SafeTypeValidator.active("false").value()); // false, valid
        System.out.println(
            SafeTypeValidator.active("yes").code());    // FORMAT_FAIL
    }
}
```

In this example, Java `BigDecimal.setScale(2)` only **pads trailing zeros** to the fractional part because the regex already guarantees at most two fractional digits, so no rounding is needed. If you change the regex to allow more fractional digits, you must explicitly choose a policy of **rejection**, **approved rounding**, or **preserving scale**, rather than keeping the operation untested.

The example throws an exception when the **required configuration `businessDate` is missing**, because that is an environment/rule-execution failure rather than an `order_date_text` value error. In a real pipeline, mark the check run as `NOT_EVALUATED`, alert the owner, and withhold batch certification; do not turn technical exceptions into `FORMAT_FAIL` on source data.

### Ensuring SQL and Java Consistency

The SQL and Java examples share the same rules for trimming boundary ASCII spaces, integer regex, money scale, quantity limits, amount limits, and business date bounds. Before going to production, run a suite of **golden test cases** across both implementations. Never assume that:

- `String.trim()`, `String.strip()`, and PostgreSQL `BTRIM()` handle all whitespace identically;
- a library's default boolean parser is strict;
- automatic numeric casting in PostgreSQL/JDBC matches `BigDecimal`;
- the host machine's default time zone or locale equals the data contract.

In particular, in JDBC, reading a SQL `NULL` column through certain primitive getters can return a default value; after `ResultSet.getInt(...)`, call `wasNull()` if you need to distinguish `NULL` from `0`, or retrieve an object type using the appropriate API.

## 8. Measuring Results and Coverage with the Right Denominator

A conversion check must explicitly report **input count**, **missing count**, **syntactically valid count**, **successfully parsed count**, and **business-domain-passing count**. Do not take the parse success rate and immediately call it the *data accuracy* rate: accuracy requires reconciliation against reality.

Two common rates:

\[
\text{Parse Success Among Present}(\%) =
100\times\frac{\text{safely parsed values}}
{\text{present values within parse scope}}
\]

\[
\text{Usable Rate Among Required}(\%) =
100\times\frac{\text{values passing type and business domain}}
{\text{values required in population}}
\]

If all four fields are required on every row, **the denominator for each rule** equals the number of input rows. `COUNT(field)` **is not** that denominator: it skips `NULL` yet still counts empty strings. If a rule applies only to specific transactions, define `applicable_when` before computing rates.

Given a results table `dq_validity_results` with unique grain `(run_id, ingest_row_id, rule_id, rule_version)`, one row per evaluated rule containing `outcome` and `reason_code`:

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE outcome IN ('PASS', 'FAIL')
    ) AS evaluated_checks,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed_checks,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL' AND reason_code = 'MISSING'
    ) AS missing_values,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL' AND reason_code = 'FORMAT_FAIL'
    ) AS format_failures,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL' AND reason_code = 'DOMAIN_FAIL'
    ) AS domain_failures,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS rule_pass_rate_pct
FROM dq_validity_results
WHERE run_id = :run_id AND rule_version = :rule_version
GROUP BY rule_id
ORDER BY rule_id;
```

**Important warning:** This query measures **rates over rows that produced results**, without knowing whether records or expected rules are missing. To verify coverage, reconcile `dq_run_rows` and the expected check set against actual results, including checks with no result row. `NOT_APPLICABLE` must not be counted as PASS; `NOT_EVALUATED` and missing checks must appear in coverage metrics.

Similarly, **record error rate** = number of `ingest_row_id`s with at least one `FAIL` / total rows in the batch, not total `FAIL` check occurrences / row count. When one row fails date, amount, and boolean simultaneously, it is still **one affected record** yet **three failed checks**.

## 9. Pipeline Monitoring and Handling Conversion Failures

A safe pipeline can operate along the following flow:

```mermaid
flowchart LR
    A["Raw: preserve strings + source"] --> B["Data profiling: length, chars, inferred type"]
    B --> C["Define contract, locale, and version"]
    C --> D["Safe parse + reason_code"]
    D -->|PASS| E["Typed/curated table"]
    D -->|FAIL| F["Quarantine + reason"]
    D -->|NOT_EVALUATED| G["Rule/config/job incident"]
    F --> H["Fix source / approved mapping"]
    H --> I["Idempotent replay"]
    I --> D
    E --> J["Metrics + freshness monitoring"]
    F --> J
    G --> J
```

### Distinguishing Root Causes for Proper Action

| Issue | Appropriate Action | What Not to Do |
|---|---|---|
| `amount_text = "1,250.00"` from a dot-decimal contracted source | Verify locale and deploy a versioned parser upgrade if genuinely allowed. | Blindly strip all commas from amounts. |
| `amount_text = "abc"` | Quarantine the row, notify the source, and keep `FORMAT_FAIL`. | Convert to 0 so downstream does not fail. |
| `order_date_text = "2026-02-30"` | Record `INVALID_CALENDAR_DATE` and ask the source to verify the date. | "Fix" it to March 1 without evidence. |
| `quantity_text = "05"` | Log representation error per contract; check whether leading zeros are permitted. | Silently fix when identifier vs. numeric meaning is unclear. |
| Rule requires reference data, but catalog failed | Emit `NOT_EVALUATED` and alert the configuration owner. | Mark every row as invalid data. |
| Entire batch never arrived | Check SLA/manifest and ingestion job. | Report 100% valid because zero failing rows were seen. |

**Minimum audit trail** for an error: `dataset_id`, `batch_id`, `ingest_row_id`, `source_system`, `field_name`, `raw_value_reference`, `target_type`, `rule_id`, `rule_version`, `outcome`, `reason_code`, `checked_at`, and owner. Sensitive fields should be masked or stored only as safe references, avoiding verbatim personal data in public alerting channels.

Anomaly signals to monitor by source, order type, product, region, and time:

- Sudden spike in `FORMAT_FAIL` rate after a partner updates money formatting.
- Rising calendar-invalid date rate in manual file exports.
- Data parses cleanly yet `DOMAIN_FAIL` rises, indicating business shifts or source bugs.
- A data cohort has `0` rows; zero errors does not prove the cohort passed.
- A new rule has fewer `FAIL`s yet more `NOT_EVALUATED`s, meaning coverage dropped.

When reporting an incident, include **affected row count, failed check count, numerator/denominator, rule version, and SLA**. For large batches, prefer quarantining affected rows or partitions rather than halting unrelated data; however, critical financial datasets may require blocking publication until reconciled.

## 10. Hands-on Exercise: Safe Conversion for a Batch

Suppose a batch has **8 records**. Each record requires `quantity_text`, `amount_text`, `order_date_text`, and `active_text`. Apply the contract from Section 3; the closed business date is **2026-12-10**. Spaces in `r8` are **boundary ASCII spaces**.

| Row | quantity_text | amount_text | order_date_text | active_text |
|---|---|---|---|---|
| `r1` | `"3"` | `"1250.50"` | `"2026-12-01"` | `"true"` |
| `r2` | `"0"` | `"12.345"` | `"2026-02-30"` | `"yes"` |
| `r3` | SQL `NULL` | `"0"` | `"2026-11-30"` | `"false"` |
| `r4` | `"5"` | `"1,250.00"` | `"2026/12/01"` | `"TRUE"` |
| `r5` | `"999999"` | `"9999999999.99"` | `"2019-12-31"` | `"false"` |
| `r6` | `"05"` | `"10.00"` | `"2026-12-10"` | `"false"` |
| `r7` | `"10"` | SQL `NULL` | `"2026-12-11"` | `"1"` |
| `r8` | `" 4 "` | `"100"` | `"2026-12-09"` | `"true"` |

**Tasks:**

1. For each cell, assign `OK`, `MISSING`, `FORMAT_FAIL`, `INVALID_CALENDAR_DATE`, or `DOMAIN_FAIL`. Explain why `"05"` parses to 5 in a typical parser yet fails the contract.
2. Compute the **record error rate** over the 8 rows and the **check failure rate** over the 4 mandatory rules, assuming all checks completed execution.
3. Count `MISSING`, `FORMAT_FAIL`, `INVALID_CALENDAR_DATE`, and `DOMAIN_FAIL` errors by category, and verify the sum matches total `FAIL` checks.
4. Write SQL using `CASE` + regex to CAST `quantity_text` only when safely representable as `integer`. Contrast with casting the entire column directly.
5. Write Java using `BigDecimal` for amounts and `LocalDate` for dates. Explain why `Boolean.parseBoolean("yes")` is unsuitable for this contract.
6. Suppose source `PARTNER` begins sending `"1.250,50"`; propose how to investigate error rates by source, confirm locale, and introduce a versioned rule change without corrupting historical amounts.
7. Suppose zero records arrive from source `POS` despite a schedule expecting 500 orders: explain why row-level type checks on received rows cannot detect this issue and design a batch-level rule.

### Reference Results

| Row | quantity | amount | date | active | FAIL Count |
|---|---|---|---|---|---:|
| `r1` | OK | OK | OK | OK | 0 |
| `r2` | FORMAT_FAIL | FORMAT_FAIL | INVALID_CALENDAR_DATE | FORMAT_FAIL | 4 |
| `r3` | MISSING | OK | OK | OK | 1 |
| `r4` | OK | FORMAT_FAIL | FORMAT_FAIL | OK | 2 |
| `r5` | DOMAIN_FAIL | DOMAIN_FAIL | DOMAIN_FAIL | OK | 3 |
| `r6` | FORMAT_FAIL | OK | OK | OK | 1 |
| `r7` | OK | MISSING | DOMAIN_FAIL | FORMAT_FAIL | 3 |
| `r8` | OK | OK | OK | OK | 0 |

**6/8 rows** contain at least one error, giving **record error rate = 75%**. Four rules across 8 rows yield **32 checks**, with **14 FAIL checks**, so **check failure rate = 14/32 = 43.75%**. PASS checks = 18.

By reason code: **MISSING = 2** (`r3.quantity`, `r7.amount`); **FORMAT_FAIL = 7** (`r2` has 3, `r4` has 2, `r6` has 1, `r7` has 1); **INVALID_CALENDAR_DATE = 1** (`r2.date`); **DOMAIN_FAIL = 4** (`r5` has 3, `r7.date` has 1). Total `2 + 7 + 1 + 4 = 14`, matching the FAIL check count. `"false"` in `r3`, `r5`, and `r6` remains a valid boolean, not a missing value.

## 11. Practical Safe Type Conversion Checklist

1. **Choose the logical type first:** Is the field an identifier, measure, currency amount, calendar date, or absolute instant? Never parse codes with leading zeros as numbers.
2. **Lock down the source contract:** Syntax/locale, whitespace, unit, precision, scale, business date, and domain rules.
3. **Separate missing from invalid:** Record `MISSING`, `FORMAT_FAIL`, `TYPE_RANGE_FAIL`, `INVALID_CALENDAR_DATE`, `DOMAIN_FAIL` instead of silently defaulting.
4. **Parse with guardrails:** Limit digit counts before CAST, parse dates strictly, verify booleans against an allowed vocabulary, and avoid uncontracted rounding.
5. **Preserve both raw and typed values:** Store the raw value, typed result when valid, `reason_code`, source row, run, and rule version.
6. **Measure with exact denominators:** Track input rows, failing rows, failed checks, unevaluated rules, and absent batches/sources.
7. **Test SQL/Java consistency:** Include boundary cases, null/empty, Unicode, locales, overflow, leading zeros, leap days, and timezone-offset timestamps.
8. **Operationalize decisions:** Quarantine, alerting, quality gates, owners, idempotent replay, and distribution-shift monitoring by source/product/region.

**Key takeaway:** Proper data type validation is not about forcing every string into some value. The goal is to **convert only when there is solid evidence the value conforms to the target type and business contract; otherwise, preserve the evidence, classify the failure, and handle it under control**. That is the foundation of data validity in reliable SQL/Java pipelines.
