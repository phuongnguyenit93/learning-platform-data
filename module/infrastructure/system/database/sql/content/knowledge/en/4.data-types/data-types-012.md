# Cross-Type Comparisons and Unconvertible Data Errors

A SQL query can be syntactically valid yet return wrong results because **two values are being compared under two different data types**. Queries can also be rejected at runtime when the DBMS finds no compatible comparison operator, or when a string that looks like a number or date fails to convert to the desired type.

For example, `'2'` and `'10'` are **character strings** if stored in a `TEXT` column. Sorting them lexicographically can yield `'10'` before `'2'`; when stored numerically, `2` is less than `10`. Quoting, column types, casting mechanics, and DBMS-specific rules determine actual semantics.

Within the **Data Types** chapter of Database SQL, this lesson builds the skills to:

- Distinguish **value type**, **column type**, **untyped literals**, and **query parameters**.
- Understand comparisons across integers, decimals, strings, dates/times, and Booleans.
- Recognize when SQL performs **implicit conversion** versus when **explicit casting** is required.
- Diagnose and handle unconvertible data errors, out-of-range values, malformed formats, and `NULL`.
- Design ingestion pipelines that validate and classify bad rows rather than letting a stray `CAST` crash an entire report.
- Write filters, `JOIN`s, sorts, and application queries with consistent types.

**Syntax context:** SQL snippets execute in **PostgreSQL** unless labeled for another DBMS. Type conversion mechanisms differ substantially across PostgreSQL, MySQL, SQL Server, Oracle, and analytical engines, so never extrapolate all PostgreSQL examples blindly to other systems.

## 1. What Does a SQL Comparison Actually Compare?

Compare these two expressions:

```sql
SELECT
    2 < 10 AS numeric_comparison,
    '2'::text COLLATE "C" < '10'::text COLLATE "C"
        AS text_comparison;
```

PostgreSQL results:

| Expression | Result | Explanation |
| --- | --- | --- |
| `2 < 10` | `TRUE` | Both values are compared numerically |
| `'2'::text COLLATE "C" < '10'::text COLLATE "C"` | `FALSE` | Strings compared character-by-character under collation `C`; leading `'2'` is greater than `'1'` |

Looking at displayed characters alone is never enough. Explaining a comparison requires checking **four components**:

1. **Data type of each operand:** `INTEGER`, `NUMERIC`, `TEXT`, `DATE`, `TIMESTAMP`, `BOOLEAN`…
2. **Operator applied:** `=`, `<>`, `<`, `>`, `BETWEEN`, `IN`, `LIKE`…
3. **Operator selection and coercion rules:** The DBMS may match a direct operator, apply an allowed conversion, or raise an error.
4. **Comparison context:** Collation for strings, time zone for certain temporal types, precision for floating-point numbers, and `NULL` for missing data.

There is no universal rule that "SQL always converts strings to numbers automatically" across all DBMSs. This discrepancy causes many bugs when migrating apps or importing data from CSV, JSON, and APIs.

### Literals Without an Initial Concrete Type

In PostgreSQL, a bare string literal such as `'10'` starts with internal type `unknown` until context forces a concrete type. This differs from a **declared `TEXT` column** or a value explicitly cast to `TEXT`.

```sql
-- PostgreSQL: literal '10' is inferred as integer for comparison.
SELECT 10 = '10' AS inferred_literal;
-- TRUE

-- Two already-typed operands: integer and text:
SELECT 10 = '10'::text AS mixed_typed_operands;
-- ERROR: operator does not exist: integer = text
```

The second example intentionally demonstrates an error; do not run it alongside other queries if you want the whole script to succeed. PostgreSQL provides no direct `integer = text` equality operator here.

Key points to remember:

- `'10'` written directly in SQL can have its **type inferred from context**.
- `'10'::text` or a `TEXT` column is **already typed**.
- `10` is a numeric literal; exact resolution still depends on value and context.
- Application parameters (`$1` or `?`) follow driver, declaration, and context typing rules; never assume they behave like untyped `'10'` literals.

Therefore, **a comparison that succeeds with a literal is not guaranteed to work when replacing that literal with a `TEXT` column or parameter**.

## 2. Common Forms of Type Conversion

### 2.1. Implicit Conversion

This is a conversion chosen automatically by the DBMS in a context permitted by its rules.

```sql
SELECT
    1::integer = 1.0::numeric AS same_numeric_value,
    12::smallint < 13::bigint AS integer_families;
```

Both expressions evaluate to `TRUE`. PostgreSQL provides compatible comparison operators and coercion rules across numeric type families, so the author does not need to cast every operand manually.

However, this convenience does not mean **any `TEXT` value that looks like a number will be implicitly converted to a number**.

### 2.2. Explicit Conversion

Two common forms in PostgreSQL:

```sql
SELECT
    CAST('125.50' AS NUMERIC(10, 2)) AS amount_by_cast,
    '125.50'::NUMERIC(10, 2)         AS amount_by_colon;
```

`CAST(expression AS target_type)` is standard SQL syntax; `::` is shorthand specific to PostgreSQL and some compatible engines.

When source and target types differ semantically, explicit casting makes the author's intent clear. Yet `CAST` **does not turn bad data into valid data**: unconvertible values still raise errors.

### 2.3. Lossy Conversion

A type conversion can succeed while discarding information:

```sql
SELECT
    '00123'::integer AS parsed_number,
    CAST(12.75 AS integer) AS converted_integer;
```

`'00123'::integer` produces `123`, dropping the two leading `0`s. For order codes, postal codes, account numbers, or product codes, leading `0`s are **part of the identifier** and must not be stripped. Never convert an identifier to a number merely because all of its characters are digits.

Converting a decimal to an integer can lose the fractional part according to engine-specific rules. In PostgreSQL, casting `NUMERIC` to an integer **rounds** to the nearest integer; never assume every DBMS truncates decimals the same way.

### 2.4. Formatting Is Not Type Conversion

These two tasks serve opposite goals:

- **Parsing / type conversion:** `'125.50'::numeric` turns text into a number for arithmetic.
- **Display formatting:** `TO_CHAR(125.50::numeric, 'FM999990.00')` turns a number into text for presentation.

If you sort or compare formatted strings numerically, you fall back into lexicographical comparison bugs. The rule is: **store the right type for computation; format at the output layer**.

## 3. Why Do Type Conversions Fail?

There are four primary error categories. Keep them distinct because each requires a different fix.

| Scenario Category | PostgreSQL Example | Problem |
| --- | --- | --- |
| No matching comparison operator | `10 = '10'::text` | Operand types lack a matching `=` operator |
| String violates target syntax | `'ten'::integer` | `TEXT` value cannot be parsed as an integer |
| Out of range or precision | `'99999999999'::integer` | Number exceeds `INTEGER` bounds |
| Invalid date/time value | `'2025-02-30'::date` | February 30 does not exist |

The examples below **intentionally trigger errors**; run them individually when observing error messages:

```sql
-- No comparison operator found for integer = text.
SELECT 10 = '10'::text;

-- invalid input syntax for type integer
SELECT CAST('ten' AS integer);

-- integer out of range
SELECT CAST('99999999999' AS integer);

-- date/time field value out of range
SELECT CAST('2025-02-30' AS date);
```

In PostgreSQL, these errors commonly map to SQLSTATE codes such as:

- `42883`: no matching operator/function (*undefined_function*), including `operator does not exist`.
- `22P02`: invalid input text syntax (*invalid_text_representation*).
- `22003`: numeric value out of range (*numeric_value_out_of_range*).
- `22008`: date/time field out of range (*datetime_field_overflow*); other temporal errors may carry different codes.

Exact error names, SQLSTATE codes, and timing depend on the expression and specific types. Applications should log error codes and diagnostics internally without exposing raw SQL internals to end users.

### Even Strings That "Look Numeric" May Not Convert

```sql
SELECT
    '120.50'::numeric AS normal_decimal,
    ' 120.50 '::numeric AS whitespace_accepted,
    '1e2'::numeric AS scientific_notation;
```

PostgreSQL accepts all three as valid numbers. However, `'1,200.50'` with a thousands separator is **rejected** by direct `::numeric`:

```sql
SELECT '1,200.50'::numeric;
-- ERROR: invalid input syntax for type numeric
```

This highlights that "parseable by PostgreSQL" and "valid under business format rules" are two different criteria. Some systems allow grouping commas, others require decimal dots, and others forbid negative numbers or scientific notation. Define conventions explicitly upfront.

## 4. Numbers vs. Numbers: Type Compatibility Does Not Guarantee Safety

### 4.1. `INTEGER`, `BIGINT`, and `NUMERIC`

```sql
SELECT
    42::integer = 42::bigint   AS integer_bigint_equal,
    42::integer = 42.00::numeric AS integer_numeric_equal,
    99.99::numeric > 99::integer AS decimal_greater;
```

All three evaluate to `TRUE`. Numeric types interoperate in comparisons, yet target type and magnitude still matter.

Typical PostgreSQL bounds:

| Type | Meaning | Things to Watch |
| --- | --- | --- |
| `SMALLINT` | 2-byte integer | Narrow range |
| `INTEGER` / `INT` | 4-byte integer | Maximum `2,147,483,647` |
| `BIGINT` | 8-byte integer | Better suited for large counts / numeric IDs |
| `NUMERIC(p, s)` | Exact decimal with precision `p` and scale `s` | Can error if value after rounding exceeds allowed digits |
| `REAL` / `DOUBLE PRECISION` | Binary floating-point real number | Has representation error; avoid exact equality checks for decimal-sensitive math |

For example, `NUMERIC(12,2)` allows at most 10 integer digits and 2 fractional digits. Values with too many integer digits will overflow.

### 4.2. Comparing Floating-Point Numbers

```sql
SELECT
    0.1::double precision + 0.2::double precision
        = 0.3::double precision AS floating_point_equal,
    0.1::numeric + 0.2::numeric
        = 0.3::numeric AS decimal_equal;
```

The first comparison can evaluate to `FALSE` because binary floats cannot represent many decimal fractions exactly, whereas the `NUMERIC` calculation yields `TRUE`. For money or financial reconciliation, use `NUMERIC`/`DECIMAL` with an agreed rounding policy.

If floating point is unavoidable, test differences against a domain-appropriate tolerance:

```sql
SELECT ABS(
    (0.1::double precision + 0.2::double precision)
    - 0.3::double precision
) < 1e-10::double precision AS approximately_equal;
```

The `1e-10` threshold is purely illustrative; real applications must pick tolerances from units, scale, and accuracy needs.

### 4.3. Never Use Strings to Test Numeric Equality

```sql
SELECT
    '100'::text = '0100'::text AS text_equal,
    '100'::integer = '0100'::integer AS numeric_equal;
```

Results are `FALSE` and `TRUE`, respectively. If `'0100'` is a business code, string typing and string equality are what you want to keep. If it is a quantity, numeric comparison is right.

## 5. Strings vs. Strings: Collation, Ordering, and Identifier Distinction

When both sides are `TEXT`/`VARCHAR`, comparisons follow string rules. For ordering operators (`<`, `>`) and `ORDER BY`, **collation** governs sort order.

```sql
SELECT value
FROM (VALUES ('2'), ('10'), ('100'), ('3')) AS t(value)
ORDER BY value COLLATE "C";
```

Result under collation `C`:

```text
10
100
2
3
```

Sorting the same values numerically:

```sql
SELECT value
FROM (VALUES ('2'), ('10'), ('100'), ('3')) AS t(value)
ORDER BY value::integer;
```

Result:

```text
2
3
10
100
```

Casting for sorting is safe only when **all data is guaranteed to be valid numbers** and numeric sorting fits business meaning. If the dataset contains `'N/A'`, `ORDER BY value::integer` fails. If the values are product codes, numeric sorting may even violate business rules.

### Case Sensitivity, Accents, and Whitespace

- Case comparison rules depend on collation and data type; never assume `'abc'` and `'ABC'` are always equal.
- Leading/trailing spaces alter string values. Use `BTRIM` to normalize when business rules permit.
- For case-sensitive codes, avoid blindly applying `LOWER` everywhere; normalization must match identifier rules.
- `CHAR(n)` handles padding spaces differently from `VARCHAR`/`TEXT`; watch this when designing keys or comparing legacy data.

For Unicode and multilingual text, collation directly controls sorting and sometimes equality semantics depending on collation type. Never tie identifier validation to vague assumptions about dictionary order.

## 6. Dates: Comparing Date Strings vs. Real Dates Are Two Different Things

### 6.1. Non-Standard Formats Break String Ordering

```sql
SELECT
    '2025-2-9'::text COLLATE "C"
        < '2025-12-01'::text COLLATE "C" AS lexical_comparison,
    DATE '2025-02-09'
        < DATE '2025-12-01' AS date_comparison;
```

Results are `FALSE` and `TRUE`, respectively. Inconsistent digit counts cause lexicographical comparison to invert chronological order.

Even when ISO `YYYY-MM-DD` strings are padded uniformly and happen to sort chronologically, a date column should still use `DATE` because:

- The DBMS validates that calendar dates actually exist.
- Date arithmetic, intervals, and temporal functions work natively.
- It avoids display-format and collation dependencies.
- Filters can leverage indexes on `DATE` or `TIMESTAMP` columns effectively.

### 6.2. Comparing `DATE` with `TIMESTAMP`

```sql
SELECT
    DATE '2025-02-13'
        = TIMESTAMP '2025-02-13 00:00:00' AS at_midnight,
    DATE '2025-02-13'
        < TIMESTAMP '2025-02-13 14:30:00' AS before_afternoon;
```

In PostgreSQL, both evaluate to `TRUE`. When compared against a naive `TIMESTAMP`, a `DATE` promotes to midnight (`00:00:00`) at the start of that day. However, if your goal is "all records on Feb 13," comparing equality with a date cannot replace a **time range** spanning the whole day.

```sql
-- Include every instant on February 13, 2025.
SELECT order_id, paid_at
FROM typed_orders
WHERE paid_at >= TIMESTAMP '2025-02-13 00:00:00'
  AND paid_at <  TIMESTAMP '2025-02-14 00:00:00';
```

`typed_orders` here **illustrates an existing table with typed columns**, not a temporary table created in this lesson. The half-open filter `>= start` and `< next_start` works cleanly with high-precision timestamps; avoid ending at `23:59:59`, which misses fractional seconds.

### 6.3. Time Zones and Absolute Instants

`TIMESTAMP WITHOUT TIME ZONE` represents wall-clock date and time without time zone metadata. `TIMESTAMP WITH TIME ZONE` (abbreviated `TIMESTAMPTZ` in PostgreSQL) represents real instants with time zone conversion rules.

```sql
SELECT
    TIMESTAMPTZ '2025-02-13 08:00:00+00'
      = TIMESTAMPTZ '2025-02-13 15:00:00+07'
      AS same_instant;
```

This returns `TRUE`: both strings represent the exact same instant. When casting or comparing between zoned and unzoned types, results can depend on the **session time zone**; applications must explicitly define which time zone values are stored and interpreted in.

### 6.4. Invalid Date Strings Must Be Caught

```sql
SELECT CAST('2025-02-30' AS DATE);
-- ERROR: date does not exist
```

A regex checking `YYYY-MM-DD` alone cannot guarantee a valid date: `2025-02-30` matches the pattern yet is invalid on the calendar. Other inputs like `15/02/2025` can be misparsed across locales. Standardize input formats, validate with the system's date parser, and log rejection reasons.

## 7. Booleans: Avoid Relying on Surface Similarity Between Numbers, Strings, and Logic

In PostgreSQL, `BOOLEAN` takes `TRUE`, `FALSE`, and `NULL`. PostgreSQL accepts several string inputs for Boolean, including `'true'`, `'false'`, `'yes'`, `'no'`, `'on'`, `'off'`, `'1'`, and `'0'`. That **does not mean** comparing `BOOLEAN` with `INTEGER` or `TEXT` works implicitly everywhere.

```sql
SELECT
    'yes'::boolean AS parsed_boolean,
    '1'::boolean   AS parsed_digit,
    TRUE = 'true'  AS inferred_boolean_literal;
```

All three evaluate to `TRUE` in PostgreSQL. Yet the following has no direct Boolean-to-Integer comparison operator:

```sql
SELECT TRUE = 1;
-- ERROR: operator does not exist: boolean = integer
```

For ingested data, accepted input values must follow an explicit API contract—such as **accepting only `true`/`false`** or **only `1`/`0`**. A permissive parser may accept more forms than the business intends to allow.

## 8. `NULL`: Not an Empty String, Zero, or Value for Equality Comparison

`NULL` represents an unknown or absent value, depending on column semantics. It does not equal `0`, differs from `''`, and cannot be tested with `= NULL`.

```sql
SELECT
    NULL::integer = 0 AS null_equals_zero,
    NULL::integer = NULL::integer AS two_nulls_equal,
    NULL::integer IS NULL AS null_detected;
```

Results are `NULL`, `NULL`, and `TRUE`, respectively. In `WHERE`, only rows evaluating to `TRUE` are kept; both `FALSE` and `UNKNOWN` (represented as Boolean `NULL`) are excluded.

### Safe Comparisons with `NULL`

```sql
SELECT
    NULL::integer IS NOT DISTINCT FROM NULL::integer AS both_missing,
    NULL::integer IS DISTINCT FROM 0::integer AS missing_vs_zero,
    5::integer IS NOT DISTINCT FROM 5::integer AS same_value;
```

All three return `TRUE` in PostgreSQL. `IS [NOT] DISTINCT FROM` is useful when business logic wants **two `NULL`s treated as equal** during reconciliation; operands must still have compatible types.

### Casting with `NULL`

```sql
SELECT
    CAST(NULL AS integer) AS null_integer,
    NULLIF(BTRIM('   '), '') AS blank_as_null;
```

`CAST(NULL AS integer)` remains `NULL` without error. `NULLIF(BTRIM(...), '')` neatly converts whitespace-only strings to `NULL` before parsing. However, it **cannot** handle malformed strings like `'N/A'` or `'12x'`: casting those still raises an error.

Specifically, `COALESCE` is not a safe type-conversion shield:

```sql
-- Valid: both arguments unify to integer.
SELECT COALESCE(NULL::integer, 0);

-- Intentionally failing example: cannot convert 'N/A' to integer.
SELECT COALESCE(NULL::integer, 'N/A');
```

PostgreSQL must resolve a single common result type for `COALESCE`. The literal `'N/A'` is coerced toward integer and fails, even though the first argument is `NULL`.

## 9. Building a Raw Staging Dataset for Practice

In practice, CSV files often land in staging tables as text columns. This is the ideal setting to see how **type conversion differs from business validation**.

Create a temporary table:

```sql
CREATE TEMP TABLE imported_payments_raw (
    raw_order_code TEXT,
    raw_amount     TEXT,
    raw_paid_date  TEXT,
    raw_enabled    TEXT
);

INSERT INTO imported_payments_raw (
    raw_order_code, raw_amount, raw_paid_date, raw_enabled
) VALUES
    ('A001', '120.50',             '2025-02-13', 'true'),
    ('A002', ' 80 ',               '2025-02-14', 'false'),
    ('A003', 'N/A',                '2025-02-15', 'true'),
    ('A004', '',                   '2025-02-30', 'yes'),
    ('A005', '1,200.50',           '15/02/2025', '1'),
    ('A006', '999999999999999999', '2025-02-16', 'false'),
    ('A007', NULL,                 NULL,         NULL),
    ('A008', '-20.00',             '2025-02-18', 'false');
```

The test rows are crafted deliberately:

| Code | `raw_amount` | Scenario |
| --- | --- | --- |
| A001 | `120.50` | Valid decimal number |
| A002 | ` 80 ` | Surrounding whitespace needing trimming |
| A003 | `N/A` | Missing-data marker, not a number |
| A004 | Empty string | No amount supplied |
| A005 | `1,200.50` | Contains thousands separator |
| A006 | `999999999999999999` | Exceeds target `NUMERIC(12,2)` range |
| A007 | `NULL` | Truly missing value |
| A008 | `-20.00` | Syntactically valid number, yet **forbidden** under non-negative policy |

`raw_paid_date` also mixes valid dates, non-existent dates, and non-ISO formats. `raw_enabled` mixes Boolean representations. **Never destructively overwrite a staging table before defining ingestion rules**; retain raw data for auditing and investigating rejected rows.

## 10. Error-Prone Queries on Raw Staging Tables

### 10.1. Comparing `TEXT` with `INTEGER`

```sql
SELECT raw_order_code
FROM imported_payments_raw
WHERE raw_amount > 100;
-- PostgreSQL: no matching operator for text > integer.
```

This fails on types because `raw_amount` is `TEXT`. A tempting "quick fix" looks like:

```sql
SELECT raw_order_code
FROM imported_payments_raw
WHERE raw_amount > '100';
```

Now the query **runs** because `'100'` resolves as text matching the `TEXT` column. Yet it compares **strings by collation**, not numbers. It can return the wrong rows, and `'N/A'` or empty strings still enter character comparison.

### 10.2. Casting an Entire Column Inside `WHERE`

```sql
SELECT raw_order_code
FROM imported_payments_raw
WHERE raw_amount::numeric > 100;
-- ERROR when encountering values like 'N/A' or '1,200.50'.
```

Direct casting converts valid rows, yet **a single bad row aborts the entire query**.

Another idea is filtering strings that look valid before casting:

```sql
-- Do not rely on AND clause ordering to guard against cast errors.
SELECT raw_order_code
FROM imported_payments_raw
WHERE raw_amount ~ '^[0-9]+([.][0-9]+)?$'
  AND raw_amount::numeric > 100;
```

The problem is that SQL does not guarantee the left-hand side of `AND` always evaluates before the right-hand side. The query optimizer can reorder predicate evaluation. Moreover, regex only checks **shape**, not numeric range, precision, or business rules.

For ingestion, validate separately and apply `CAST` only inside a confirmed branch, or use a safe conversion mechanism supported by your DBMS.

### 10.3. Filtering Dates as Strings

```sql
SELECT raw_order_code
FROM imported_payments_raw
WHERE raw_paid_date >= '2025-02-14';
```

This compares **`TEXT` against `TEXT`**. Values like `'15/02/2025'` or malformed strings can produce results contradicting "paid on or after Feb 14." Succeeding silently is even more dangerous than a failed `CAST`, because the query completes while producing corrupted reports.

## 11. Controlled Validation and Conversion in PostgreSQL

### 11.1. Specify Target Type and Data Contract Explicitly

Suppose the amount requirements are:

- Non-negative.
- At most 10 integer digits and at most 2 fractional digits.
- Period `.` as decimal separator.
- No thousands separators, currency prefixes, or scientific notation.
- Empty or whitespace-only strings count as **missing**, not `0`.

The target type is `NUMERIC(12,2)`. Crucially, although PostgreSQL can parse `'1e2'` as `100`, the contract above **deliberately forbids** it on ingestion.

### 11.2. Validating Input Syntax with `pg_input_is_valid` (PostgreSQL 16+)

PostgreSQL 16 introduced `pg_input_is_valid(text, type_name)` to test whether a string is valid for a target type's input function, for types supporting soft error handling.

```sql
SELECT
    pg_input_is_valid('120.50', 'numeric') AS valid_numeric,
    pg_input_is_valid('N/A', 'numeric') AS invalid_numeric,
    pg_input_is_valid('999999999999999999', 'numeric') AS syntactically_numeric;
```

The first two columns return `TRUE` and `FALSE`. The third returns `TRUE` because that number is valid for an unconstrained `NUMERIC`; **it still exceeds the `NUMERIC(12,2)` bounds** in our contract.

Keep this distinction clear:

> **Being parseable as a target type** does not prove **compliance with width, precision, and business policy constraints**.

Prior to PostgreSQL 16, `pg_input_is_valid` is unavailable. Validate at the ingestion layer or write a controlled PL/pgSQL conversion function with exception handling where needed. Never assume another system's `TRY_CAST` syntax works natively in PostgreSQL.

Some specialized types' input functions may not yet support `pg_input_is_valid` soft error reporting and can still raise errors. Verify type support before using it beyond standard types.

### 11.3. Classifying Values Before Casting to `NUMERIC(12,2)`

The example below uses **two layers of checks**: business format validation via regex and PostgreSQL numeric parser validation. It runs on PostgreSQL 16+.

```sql
WITH normalized AS (
    SELECT
        raw_order_code,
        raw_amount,
        NULLIF(BTRIM(raw_amount), '') AS amount_text
    FROM imported_payments_raw
),
classified AS (
    SELECT
        raw_order_code,
        raw_amount,
        amount_text,
        CASE
            WHEN amount_text IS NULL THEN 'missing'
            WHEN amount_text ~ '^[0-9]{1,10}([.][0-9]{1,2})?$'
                 AND pg_input_is_valid(amount_text, 'numeric')
                THEN 'valid'
            ELSE 'invalid'
        END AS amount_status
    FROM normalized
)
SELECT
    raw_order_code,
    raw_amount,
    amount_status,
    CASE
        WHEN amount_status = 'valid'
            THEN amount_text::NUMERIC(12, 2)
        ELSE NULL
    END AS amount_value
FROM classified
ORDER BY raw_order_code;
```

Layer-by-layer explanation:

1. `BTRIM` strips leading/trailing spaces; `NULLIF(..., '')` folds empty strings into the missing state.
2. Regex `^[0-9]{1,10}([.][0-9]{1,2})?$` restricts integer digits to 1–10 and decimal digits to 0–2, disallowing minus signs and thousands separators.
3. `pg_input_is_valid(..., 'numeric')` confirms PostgreSQL's numeric parser accepts the string.
4. The outer `CASE` casts to `::NUMERIC(12,2)` only when `amount_status = 'valid'`.
5. `amount_status` preserves classification reasons instead of silently turning errors into `0`.

Expected output:

| Code | Status | Converted Amount |
| --- | --- | ---: |
| A001 | `valid` | 120.50 |
| A002 | `valid` | 80.00 |
| A003 | `invalid` | `NULL` |
| A004 | `missing` | `NULL` |
| A005 | `invalid` | `NULL` |
| A006 | `invalid` | `NULL` |
| A007 | `missing` | `NULL` |
| A008 | `invalid` | `NULL` |

Under this contract, `0000000000.99` satisfies format and width, even though you might want an extra normalization rule for leading `0`s. Cases like that remind us that **technical rules are only part of a data contract**.

### 11.4. Handling Dates and Booleans as Separate Steps

For dates, specify accepted input formats, such as `YYYY-MM-DD` only. Regex checks shape but misses Feb 30, leap-year issues, and invalid calendar dates; add **calendar validation** using an appropriate parser. In complex pipelines, track distinct temporal error codes.

For Booleans, do not rely blindly on every literal PostgreSQL happens to accept. For instance, if the contract allows only `true`/`false`, normalize safely:

```sql
SELECT
    raw_order_code,
    raw_enabled,
    CASE LOWER(BTRIM(raw_enabled))
        WHEN 'true' THEN TRUE
        WHEN 'false' THEN FALSE
        ELSE NULL
    END AS enabled_value,
    CASE
        WHEN raw_enabled IS NULL OR BTRIM(raw_enabled) = ''
            THEN 'missing'
        WHEN LOWER(BTRIM(raw_enabled)) IN ('true', 'false')
            THEN 'valid'
        ELSE 'invalid'
    END AS enabled_status
FROM imported_payments_raw
ORDER BY raw_order_code;
```

Here `'yes'` and `'1'` are flagged **`invalid` under the example contract**, even though PostgreSQL could cast them to Boolean. Separating status and value prevents mistaking a failed-conversion `NULL` for a valid `FALSE`.

### 11.5. Retaining Failed Rows for Source Remediation

An ingestion pipeline can be modeled as follows:

```mermaid
flowchart TD
    A["CSV / API / TEXT staging source"] --> B["Normalize whitespace and NULL"]
    B --> C{"Matches contract and target type?"}
    C -- "Yes" --> D["Controlled type cast"]
    D --> E["Validate business constraints"]
    E --> F["Load into typed target table"]
    C -- "No" --> G["Quarantine / error log"]
    E -- "Failed" --> G
    G --> H["Fix at source and re-ingest safely"]
```

Never silently wrap with `COALESCE(CAST(...), 0)` to turn bad data into `0`. If `CAST` hits an invalid string, it fails **before `COALESCE` ever runs**. Even with a safe-cast returning `NULL`, replacing all `NULL`s with `0` still erases error diagnostics that need remediation.

In operational pipelines, store source row ID, raw value, normalized value, error reason, and ingestion timestamp for traceability. Promote rows to production tables only after explicit handling of discards, corrections, or rejections.

## 12. Even a `CASE` Expression Must Unify Data Types

SQL must resolve a single result type for the entire `CASE` expression, even when runtime logic enters only one branch.

```sql
-- PostgreSQL: errors trying to coerce literal 'unknown' to integer.
SELECT CASE WHEN TRUE THEN 100 ELSE 'unknown' END;
```

If the goal is returning a **display label**, cast both branches to `TEXT`:

```sql
SELECT CASE
    WHEN TRUE THEN 100::text
    ELSE 'unknown'::text
END AS display_label;
```

If the goal is returning a **number**, keep numeric typing, use `NULL` for unknown values, and return a separate status column:

```sql
SELECT
    CASE
        WHEN FALSE THEN 100::numeric
        ELSE NULL::numeric
    END AS numeric_value,
    CASE
        WHEN FALSE THEN 'valid'
        ELSE 'unknown'
    END AS value_status;
```

### `UNION`, `VALUES`, and `COALESCE` Also Require a Common Type

```sql
-- Wrong: 'N/A' gets evaluated in the context of a numeric output column.
SELECT 10 AS amount
UNION ALL
SELECT 'N/A';
```

In PostgreSQL, the `'N/A'` literal above attempts to coerce to the first branch's numeric type and fails. To combine numeric rows with error records, design **two columns** (typed numeric value and status), or intentionally convert everything to text if the output is strictly for display.

Likewise, `COALESCE` arguments must share a compatible common type. `COALESCE(some_integer, 'unknown')` is not a valid way to emit a missing label for a numeric field.

## 13. Comparing and `JOIN`ing Two Tables with Mismatched Key Types

Suppose a transactions table uses a numeric key:

```sql
CREATE TEMP TABLE transactions_typed (
    transaction_id INTEGER PRIMARY KEY,
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO transactions_typed(transaction_id, amount) VALUES
    (123, 100.00),
    (124, 200.00);
```

And a CSV staging table carries transaction codes as strings:

```sql
CREATE TEMP TABLE transaction_links_raw (
    transaction_code TEXT
);

INSERT INTO transaction_links_raw(transaction_code) VALUES
    ('123'),
    ('00123'),
    ('124'),
    ('ABC');
```

You cannot directly join `INTEGER` and `TEXT` with standard `=` in PostgreSQL:

```sql
SELECT t.transaction_id, l.transaction_code
FROM transactions_typed AS t
JOIN transaction_links_raw AS l
  ON t.transaction_id = l.transaction_code;
-- ERROR: operator does not exist: integer = text
```

Casting every source string to `INTEGER` crashes on `'ABC'`. Worse, `'123'` and `'00123'` both cast to `123`, potentially joining one transaction record to **two distinct source codes**.

The right fix depends on key semantics:

- If it is genuinely a **numeric ID**, validate and convert in a controlled cleaning step, rejecting or flagging invalid codes.
- If it is an **identifier code**, you may need to redesign the key column as text and decide explicitly whether `'123'` and `'00123'` are distinct codes.
- If source and target use different encoding schemes, maintain an **identifier mapping table** or business-approved normalization rule; never silently strip leading `0`s via `CAST`.

**Lesson on post-`JOIN` row counts:** when casting collapses distinct keys into duplicates, joins silently multiply rows. That is a severe data-integrity bug, not just a question of whether the SQL runs.

## 14. Casting Filter Columns Can Affect Performance

Suppose the primary table uses proper column types:

```sql
CREATE TEMP TABLE typed_payments (
    payment_id INTEGER PRIMARY KEY,
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO typed_payments VALUES
    (1, 100.00), (2, 250.00), (3, 80.00);
```

We can index the `amount` column:

```sql
CREATE INDEX idx_typed_payments_amount
    ON typed_payments(amount);
```

Properly typed filter predicate:

```sql
SELECT payment_id, amount
FROM typed_payments
WHERE amount >= 100::numeric
ORDER BY amount;
```

Casting **the column itself** can disrupt index usage:

```sql
-- Demonstrates an inappropriate filter when numeric comparison is intended:
SELECT payment_id
FROM typed_payments
WHERE amount::text >= '100';
```

This performs string comparison, risking both wrong semantic results and bypassing normal numeric use of the `amount` index. When an expression on a column is genuinely needed, consider an expression index—only after measuring real workload demand.

Having matching types **does not guarantee** the server picks an index: the optimizer also weighs table size, statistics, and predicate selectivity. Use `EXPLAIN` to inspect plans rather than adding indexes by guesswork.

## 15. Query Parameters in Applications: Preserve Types at the Boundary

When a Java/JDBC application passes values into SQL, use **prepared statements** and type-matched bind methods instead of string concatenation or implicit coercion.

Java example using `java.sql` and `java.math.BigDecimal`:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class PaymentLookup {
    public static void printPaymentsAtLeast(
            Connection connection,
            BigDecimal minAmount
    ) throws SQLException {
        String sql = """
            SELECT payment_id, amount
            FROM typed_payments
            WHERE amount >= ?
            ORDER BY amount, payment_id
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, minAmount);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(
                        rows.getInt("payment_id") + ": " +
                        rows.getBigDecimal("amount")
                    );
                }
            }
        }
    }
}
```

This snippet expects `typed_payments` to exist in the same session/connection; PostgreSQL temporary tables are visible only inside the session that created them. Production systems manage tables and schemas via migrations rather than per-session setup.

In the application:

1. Parse user input into `BigDecimal` using application validation; return a meaningful input error if invalid.
2. Bind with `setBigDecimal` to pass a **numeric value**, never concatenating raw input into SQL text.
3. Compare against a `NUMERIC` column so both sides share exact decimal semantics.
4. Log and distinguish data-validation errors from database errors; never use PostgreSQL exception messages as your sole input-validation mechanism.

Prepared statements also defend against SQL injection. Still, they do not automatically validate bad data: binding `'abc'` to a numeric parameter still fails if binding/coercion breaks or validation was skipped.

## 16. Comparing Error Handling Across SQL DBMSs

Never copy type-conversion SQL verbatim across engines without checking official documentation and exact versions.

| DBMS | Key Characteristics to Remember |
| --- | --- |
| **PostgreSQL** | Strict about operators across already-typed operands; supports `CAST`/`::`; PostgreSQL 16+ provides `pg_input_is_valid` for supporting types. No general `TRY_CAST` like SQL Server. |
| **SQL Server** | Enforces **data type precedence**; mixed-type comparisons coerce the lower-precedence type to the higher-precedence type, which can fail on bad data. Offers `TRY_CAST`/`TRY_CONVERT` returning `NULL` for many failed conversions, though not all conversions are permitted. |
| **MySQL** | In several comparison contexts, converts strings to numbers more permissively; non-numeric strings can trigger silent coercion, warnings, or surprising results. Exact behavior depends on version, context, and `sql_mode`. |
| **Oracle Database** | Performs implicit conversions in certain contexts, yet results and errors can depend on date/number formats and NLS settings. Prefer explicit conversions with explicit format masks. |
| **BigQuery (GoogleSQL)** | Distinguishes standard `CAST` from `SAFE_CAST`; `SAFE_CAST` returns `NULL` for many runtime conversion errors, though invalid type pairings are still rejected at SQL analysis time. |

Corresponding concepts across engines—**do not run all of these in one DBMS**:

```sql
-- SQL Server:
SELECT TRY_CONVERT(decimal(12, 2), 'N/A') AS amount_or_null;

-- BigQuery GoogleSQL:
SELECT SAFE_CAST('N/A' AS NUMERIC) AS amount_or_null;

-- PostgreSQL 16+:
SELECT pg_input_is_valid('N/A', 'numeric') AS input_is_numeric;
```

A function returning `NULL` on conversion failure solves **not crashing the whole query**, yet it still leaves unsolved **recording bad rows, distinguishing missing values, and enforcing business rules**. For reports, retain a status column or rejected-row log.

## 17. Common Anti-Patterns and Safer Alternatives

| Risky Pattern | Root Cause | Safer Approach |
| --- | --- | --- |
| `text_amount > '100'` | String comparison, not numeric | Normalize/parse to `NUMERIC` first; store in numeric column |
| `text_amount::numeric > 100` on dirty data | One malformed string aborts `CAST` | Classify values first, cast only valid branch, or use safe-cast |
| `WHERE regex_ok AND raw_value::integer > 0` | Evaluation order of `AND` clauses is not guaranteed | Build safe conversion expressions; never rely on short-circuiting |
| `raw_code::integer = numeric_code` | Drops leading `0`s, risking key collisions | Verify key semantics; use string keys or explicit mapping tables |
| `raw_date >= '2025-02-01'` on `TEXT` column | Character-based filtering | Parse valid dates and store in `DATE`/`TIMESTAMP` columns |
| `COALESCE(raw_text::numeric, 0)` | `CAST` errors before `COALESCE` runs | Validate before casting and distinguish missing from invalid data |
| `amount::text = '100'` on numeric column | Replaces numeric semantics with text, hurting numeric indexes | Keep column numeric; pass numeric parameters/literals |
| `CASE ... THEN amount ELSE 'N/A' END` | Branches lack a valid common type | Separate numeric value and status columns; or cast both to `TEXT` intentionally for display |
| Exact equality on floating-point numbers | Binary representation error | Use `NUMERIC` for exact decimals or a suitable tolerance |
| Treating `NULL` as `0` | Alters data semantics | Define explicit missing-data rules before `COALESCE` |

## 18. Practice Exercises with Answers

### Exercise 1 — How Do String Literals Differ from `TEXT` Columns?

Predict these two PostgreSQL expressions:

```sql
SELECT 25 = '25';

SELECT 25 = '25'::text;
```

**Answer:** The first returns `TRUE` because the untyped literal is inferred as a matching integer. The second errors because no `integer = text` operator exists. Takeaway: **never assume a table with a `TEXT` column will compare with integers just because a literal example worked**.

### Exercise 2 — Sorting Numeric Values Stored as Text

For `'2'`, `'10'`, `'100'`, and `'3'`, how do `TEXT COLLATE "C"` order and numeric order differ?

**Answer:**

- As text: `10, 100, 2, 3`.
- As numbers: `2, 3, 10, 100`.

If `'N/A'` also appears in the column, casting all rows to `INTEGER` to sort will fail. Validate before casting rather than running `CAST` directly on dirty columns.

### Exercise 3 — Classifying Imported Data

Apply the contract—non-negative `NUMERIC(12,2)`, no grouping separators, at most two decimal places—to `imported_payments_raw`.

**Answer:** A001 and A002 are **valid**; A004 and A007 are **missing**; A003, A005, A006, and A008 are **invalid**. Note: A008 is parseable as a number yet violates the **non-negative rule**.

### Exercise 4 — Is Regex Enough to Validate Dates?

```sql
SELECT '2025-02-30' ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
    AS format_looks_correct;
```

**Answer:** `TRUE`, because regex checks character shape only. Yet February 30, 2025 does not exist and cannot convert to a valid `DATE`. Calendar validity must also be verified.

### Exercise 5 — Why Cannot `COALESCE` Rescue a Malformed Numeric String?

```sql
SELECT COALESCE('N/A'::numeric, 0);
```

**Answer:** SQL must evaluate `'N/A'::numeric` before passing it to `COALESCE`. Conversion fails immediately at the string-parsing step. To apply a default safely, **classify missing/invalid values** first and decide explicitly whether `0` is appropriate.

### Exercise 6 — Join Key Design

Table A has string code `'00123'` (`TEXT`), while Table B has `123` (`INTEGER`). Should you cast Table A to `INTEGER` and join with `=`?

**Answer:** You cannot decide from surface digits alone. If both represent the exact same numeric ID, verify business rules and normalize cleanly. If leading `0`s carry meaning, casting destroys identifier semantics. If Table A also contains unparseable codes, casting the whole column crashes. Clarify key semantics before writing the `JOIN`.

### Exercise 7 — Normalizing Boolean Flags on Ingestion

Suppose only `true` and `false` are permitted, case-insensitively after trimming leading/trailing spaces. How are `'TRUE'`, `' yes '`, `'0'`, and `NULL` classified?

**Answer:** `'TRUE'` is valid and maps to `TRUE`; `' yes '` and `'0'` are invalid under **this specific contract**, even though PostgreSQL can cast them to `BOOLEAN`; `NULL` is missing data. If the business wants to accept `yes/no/0/1`, update both the contract and normalizer deliberately.

## 19. Reasoning Checklist for Cross-Type Comparisons

When encountering `operator does not exist`, `invalid input syntax`, strange sort orders, or exploding `JOIN` row counts, follow this sequence:

1. **Identify the actual type of every operand.** Check the schema, bound parameters, or `pg_typeof(expression)` in PostgreSQL for expressions.
2. **Determine business meaning.** Is it a quantity, currency amount, date/time, boolean flag, or identifier code? Identical characters can require opposite handling.
3. **Separate operator errors from data errors.** Missing `INTEGER = TEXT` is a typing mismatch; `'abc'::INTEGER` is a value syntax error; `'99999999999'::INTEGER` is a range overflow.
4. **Pick explicit target types.** Use exact decimals for money; proper temporal types for instants/dates; keep `TEXT` for codes with leading `0`s.
5. **Validate data at boundaries.** Test empty strings, `NULL`, unexpected characters, mixed date formats, negative values, huge numbers, and locale separators.
6. **Convert safely and log failure reasons.** Use staging tables with raw, parsed, and status columns; promote only valid rows to target tables.
7. **Rewrite comparisons and `JOIN`s with consistent types.** Never convert numeric columns to `TEXT` just to silence errors when numeric semantics are required; never cast string IDs to integers when identifier semantics forbid it.
8. **Optimize only after correctness.** Inspect indexes and `EXPLAIN` plans, especially wherever casts wrap columns in `WHERE`/`JOIN`.

The core principle of this topic is: **convertibility is merely a technical check; valid comparisons must preserve data meaning.** A reliable query makes source types, target types, conversion rules, edge-case inputs, and comparison semantics explicit before business decisions rely on its results.
