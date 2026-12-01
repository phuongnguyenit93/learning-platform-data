# Explicit Casting, Implicit Conversion, and Choosing CAST

SQL operates on **typed** data. The value `100` in an `INTEGER` column can be added numerically, whereas `'100'` in a `TEXT` column is a character string. Two values may look identical when printed yet be **compared, sorted, and calculated** differently. When data from CSVs, APIs, or applications differs in type from a database column, the key questions are: **who decides the type conversion, when does it occur, and can information be lost?**

This lesson distinguishes three mechanisms: **explicit casting**, **implicit conversion (coercion)**, and **specialized conversion functions**; then it guides how to choose `CAST` based on business needs. Primary examples use **PostgreSQL**. While `CAST(expression AS target_type)` syntax is widespread across SQL, conversion rules and error handling **vary across DBMSs**.

## 1. Data Types Are More Than Display Formats

Suppose an input form submits the string `'125000.50'`. That string may represent money, yet the string itself does not guarantee valid monetary data.

| Data | Type / Meaning | Expected Behavior |
|---|---|---|
| `125000` | Integer | Numeric addition/subtraction and comparison |
| `125000.50` | Can be exact decimal when expression resolves as `NUMERIC`/`DECIMAL` | Monetary math with appropriate precision |
| `'125000.50'` | String literal; specific type may be inferred from context | Requires evaluating type at point of use |
| Column `amount_text TEXT` holding `'125000.50'` | Text stored in column | Must convert to numeric type for monetary calculations |
| `NULL` | Missing/unknown value, possibly typed | Never equivalent to `0` or an empty string |

**Casting** requests interpreting a source expression as a **target type**. A conversion can:

- Preserve mathematical value while changing representation, such as text `'42'` to integer `42`.
- Alter calculation semantics, such as turning integer division into decimal division.
- Lose information, such as dropping time of day when casting `TIMESTAMP` to `DATE`, or rounding decimals.
- Fail due to malformed strings, out-of-range values, or incompatible types without a valid conversion.

```text
Typed source         Conversion          Typed result
TEXT '125000.50'  ── CAST/parse ──>  NUMERIC 125000.50
TEXT 'unknown'    ── CAST       ──>  Error if invalid
INTEGER 5         ── CAST       ──>  NUMERIC 5.00 (when choosing scale 2)
```

`CAST` in a query produces an **expression of the target type**; it **does not alter the column's declared schema type**. Changing a column's stored type requires a schema change such as `ALTER TABLE`, along with planning existing data conversion, permissions, and application impact.

## 2. Explicit Casting vs. Implicit Conversion

### 2.1. Explicit Casting: The SQL Author Decides

```sql
SELECT CAST('42' AS INTEGER) AS quantity;
-- quantity is the integer value 42.
```

The query's intent is unambiguous: the input must convert to `INTEGER`. If the runtime input cannot be parsed under PostgreSQL rules, the query fails with an error.

### 2.2. Implicit Conversion: The DBMS Decides in Context

When operands have different types, the SQL parser must find a matching operator and result type:

```sql
-- PostgreSQL:
SELECT 10 + 2.5 AS total;
-- total = 12.5.
```

In certain cases, the DBMS automatically converts an operand to a compatible type. However, this **does not mean** every string that "looks like a number" is automatically treated as a number.

```sql
-- PostgreSQL: the literal '3' can initially be inferred as INTEGER.
SELECT 2 + '3' AS result;
-- result = 5.

-- By contrast, an already-typed TEXT value is not implicitly coerced to INTEGER in +:
-- SELECT 2 + CAST('3' AS TEXT); -- Operator/type error.

-- Convert explicitly when the source data is genuinely TEXT:
SELECT 2 + CAST(CAST('3' AS TEXT) AS INTEGER) AS result;
```

In PostgreSQL, an untyped string literal like `'3'` starts with pseudo-type `unknown` and gets **resolved from context**. A declared `TEXT` column or an explicitly typed application parameter is not necessarily treated like an `unknown` literal.

Each DBMS has its own type-inference, precedence, and operator-resolution rules. Never assume PostgreSQL, SQL Server, MySQL, and SQLite implicitly coerce values identically.

### 2.3. Specialized Conversion Functions

When input has a **custom format pattern** or output must be a **formatted string**, specialized functions are often needed:

```sql
-- PostgreSQL: parse a date string using day/month/year pattern.
SELECT TO_DATE('14/11/2026', 'DD/MM/YYYY') AS parsed_date;

-- PostgreSQL: format a date into a formatted string.
SELECT TO_CHAR(DATE '2026-11-14', 'DD/MM/YYYY') AS display_date;
```

`CAST` focuses on **type conversion**; `TO_DATE`/`TO_CHAR` add **parsing or formatting patterns**. Converting a string to a date still requires valid calendar input; matching a character pattern alone does not guarantee the calendar date exists.

## 3. `CAST` Syntax and Two Ways to Write It in PostgreSQL

### 3.1. Standard SQL Syntax

```sql
CAST(expression AS target_data_type)
```

`expression` can be a literal, column, arithmetic expression, function call, `CASE`, or other expression. `target_data_type` is the destination type, optionally including length or precision parameters.

```sql
SELECT
    CAST('2026-11-14' AS DATE)           AS report_date,
    CAST('150000.75' AS NUMERIC(12, 2)) AS amount,
    CAST(42 AS VARCHAR(20))             AS code_text,
    CAST('true' AS BOOLEAN)             AS is_active;
```

In PostgreSQL, the output expressions have types `DATE`, `NUMERIC(12,2)`, `VARCHAR(20)`, and `BOOLEAN`, respectively. `AS report_date` is the **output column alias**, distinct from `AS DATE` **inside** `CAST`.

PostgreSQL also offers shorthand syntax:

```sql
SELECT
    CAST('42' AS INTEGER) AS standard_style,
    '42'::INTEGER         AS postgres_style;
```

Both forms are semantically equivalent in PostgreSQL. The `::` syntax is convenient in pure PostgreSQL code, yet it is not portable across all databases. For cross-platform SQL, `CAST(... AS ...)` is usually clearer and more portable.

### 3.2. Inspecting Expression Types

PostgreSQL provides `pg_typeof` for learning and diagnostics:

```sql
SELECT
    pg_typeof(CAST('42' AS INTEGER)) AS numeric_kind,
    pg_typeof(CAST('42' AS TEXT))    AS text_kind,
    pg_typeof(CAST('42' AS NUMERIC)) AS decimal_kind;
```

`pg_typeof` is a PostgreSQL utility. Other DBMSs require their own type-inspection functions.

### 3.3. Where Can `CAST` Appear in a Query?

Casts can appear in `SELECT`, `WHERE`, `ORDER BY`, `GROUP BY`, or aggregate expressions:

```sql
-- Structural example, assuming amount_text contains only valid numeric strings.
SELECT CAST(amount_text AS NUMERIC(12, 2)) AS amount
FROM payment_import;

-- Filter numerically rather than lexicographically.
SELECT *
FROM payment_import
WHERE CAST(amount_text AS NUMERIC(12, 2)) >= 100000;

-- Group '01' and '1' under the same integer key 1.
SELECT CAST(group_code AS INTEGER) AS numeric_code, COUNT(*)
FROM raw_groups
GROUP BY CAST(group_code AS INTEGER);
```

These queries assume `payment_import` and `raw_groups` exist and all relevant values are convertible. **Valid syntax placement does not guarantee clean data.** When handling raw inputs, classify bad rows before casting; Section 9 walks through a complete example.

## 4. When Implicit Conversion Produces Unexpected Results

### 4.1. Text Comparison Is Not Numeric Comparison

Suppose `'2'`, `'10'`, `'001'`, and `'1'` are stored as `TEXT`. Text sort order may be `'001'`, `'1'`, `'10'`, `'2'` depending on collation. Treated as **numbers**, the order is `1, 1, 2, 10`.

```sql
WITH sample(value_text) AS (
    VALUES ('2'), ('10'), ('001'), ('1')
)
SELECT value_text
FROM sample
ORDER BY value_text;
```

Sorting by **numeric value**:

```sql
WITH sample(value_text) AS (
    VALUES ('2'), ('10'), ('001'), ('1')
)
SELECT
    value_text,
    CAST(value_text AS INTEGER) AS value_number
FROM sample
ORDER BY CAST(value_text AS INTEGER), value_text;
```

More important than display order: **`'001'` and `'1'` are two distinct strings that both cast to the number `1`**. If these are customer codes, warehouse codes, order codes, or postal codes that must preserve leading zeros, casting to `INTEGER` destroys the original meaning. If they are quantities, numeric typing is appropriate.

### 4.2. `CASE`, `COALESCE`, and `UNION` Must Resolve Compatible Types

The branches of a `CASE` expression must resolve to a single compatible result type:

```sql
SELECT
    CASE
        WHEN TRUE THEN CAST(100.50 AS NUMERIC(10, 2))
        ELSE CAST(0 AS NUMERIC(10, 2))
    END AS selected_amount;
```

`COALESCE` returns the first non-`NULL` argument and must likewise resolve a compatible result type:

```sql
SELECT COALESCE(
    CAST(NULL AS NUMERIC(12, 2)),
    CAST(0 AS NUMERIC(12, 2))
) AS amount_or_zero;
```

Corresponding branches of `UNION ALL` must match in column count and compatible types:

```sql
SELECT CAST(1 AS NUMERIC(10, 2)) AS value
UNION ALL
SELECT CAST(2.50 AS NUMERIC(10, 2));
```

Explicitly specifying types is especially helpful when a branch is `NULL`, an untyped parameter, or a complex expression. Never rely on `CASE` or `UNION` to silently repair mismatched source types.

### 4.3. Conversion Rules Depend on the DBMS

Some systems silently convert invalid strings to `0` or emit warnings in certain modes, while others raise errors. Thus, **a query returning rows without error does not prove the conversion is business-valid**. When target types matter, specify `CAST` explicitly or pass properly typed parameters from the application.

## 5. Numeric Casting: Fractions, Precision, and Range Overflow

### 5.1. Integer Division: Cast **Before** Dividing

In PostgreSQL:

```sql
SELECT 5 / 2 AS integer_division;
-- 2: integer division discards the remainder.

SELECT CAST(5 AS NUMERIC) / 2 AS decimal_division;
-- 2.5: decimal division.
```

Compare where the cast is placed:

```sql
SELECT CAST(5 / 2 AS NUMERIC(10, 2)) AS too_late;
-- 2.00: integer division already happened.

SELECT CAST(5 AS NUMERIC(10, 2)) / 2 AS correct;
-- 2.50: fractional part is preserved.
```

Conversion rates, percentages, average scores, and average prices frequently break when casting **after** an intermediate expression has already lost its fractional digits.

### 5.2. `NUMERIC`/`DECIMAL` Differs from `FLOAT`

| Group | Characteristics | Typical Uses |
|---|---|---|
| `SMALLINT`, `INTEGER`, `BIGINT` | Whole numbers, bounded range | Quantities, numeric IDs |
| `NUMERIC(p,s)`, `DECIMAL(p,s)` | Exact decimals with explicit precision and scale | Money, taxes, figures requiring exact decimal arithmetic |
| `REAL`, `DOUBLE PRECISION` | Approximate binary floating point | Measurements and math tolerating rounding error |

```sql
SELECT
    CAST('123.45' AS NUMERIC(10, 2))    AS exact_decimal,
    CAST('123.45' AS DOUBLE PRECISION) AS approximate_float;
```

Both results may **display identically** yet differ internally. Many decimal fractions such as `0.1` cannot be represented exactly in binary floating point. For monetary math requiring consistent decimal exactness, pick `NUMERIC`/`DECIMAL` with appropriate bounds.

### 5.3. What Does `NUMERIC(10,2)` Mean?

In PostgreSQL, `NUMERIC(10,2)` has **10 total digits**, including **2 digits after the decimal point**; thus the integer part fits up to 8 digits.

```sql
SELECT
    CAST(12.345 AS NUMERIC(6, 2)) AS rounded_decimal;
-- 12.35.
```

Reducing scale can cause rounding. Casting to a smaller range can fail:

```sql
-- PostgreSQL: SMALLINT accepts only -32768 to 32767.
-- SELECT CAST(40000 AS SMALLINT);

-- NUMERIC(5,2) allows at most 3 integer digits.
-- SELECT CAST(12345.67 AS NUMERIC(5,2));
```

The failing examples are commented out; run them separately in a test environment to observe the error messages.

### 5.4. Casting to Integer: Rounding or Truncation?

Never assume `CAST(decimal AS INTEGER)` means **truncate toward zero** in every DBMS. In PostgreSQL:

```sql
SELECT
    CAST(12.7 AS INTEGER)         AS rounded_integer,
    CAST(TRUNC(12.7) AS INTEGER) AS truncated_integer;
-- Respectively 13 and 12.
```

PostgreSQL rounds when casting `NUMERIC` to an integer; use `TRUNC` when the explicit intent is dropping the fractional part. Other DBMSs handle this differently, so choose conversion functions aligned with business rules and test on your target engine.

### 5.5. Formatted Numeric Strings with Separators Are Not Always Valid

```sql
SELECT CAST('125000.50' AS NUMERIC(12, 2)) AS amount;

-- Never assume the strings below are accepted by CAST:
-- '125,000.50'
-- '125.000,50'
-- '125 000,50 VND'
```

Commas, periods, and spaces carry different meanings across locales. Standardize **one canonical source format** or use a locale-aware parser for known input formats; never let UI currency formatting dictate internal storage types.

## 6. Text: Converting to String Does Not Mean Formatting

### 6.1. Number to String

```sql
SELECT
    CAST(101 AS VARCHAR(20)) AS order_code,
    CAST(125000.50 AS VARCHAR(30)) AS amount_text;
```

The result is text, suitable for concatenation or display. However, `CAST` uses the DBMS's default string representation; it does not insert thousands separators or currency symbols.

If you need a **formatted display string** in PostgreSQL:

```sql
SELECT TO_CHAR(125000.50, 'FM999,999,990.00') AS display_amount;
```

`TO_CHAR` returns text. Whenever you still need to add, subtract, or aggregate values, keep them in numeric types.

### 6.2. String to Number

```sql
SELECT CAST('125000.50' AS NUMERIC(12, 2)) AS amount;
```

The conversion succeeds only when the string matches a format accepted by the DBMS. In PostgreSQL:

```sql
-- Error: cannot parse string as NUMERIC.
-- SELECT CAST('unknown' AS NUMERIC(12, 2));
```

`CAST` does not automatically return `NULL` on bad inputs. When ingesting CSVs or APIs, separate **missing data**, **malformed data**, and **valid numbers** before aggregating into reports.

### 6.3. Shortening String Length Can Truncate Characters

In PostgreSQL, **explicitly** casting to `VARCHAR(n)` truncates the string to `n` characters:

```sql
SELECT CAST('DATABASE' AS VARCHAR(4)) AS short_text;
-- 'DATA'.
```

This contrasts with inserting an overly long string into a `VARCHAR(n)` column, which raises an error. Never use a narrow cast as a way to "verify a string is short enough," because the data gets silently truncated before any check runs.

With Unicode, **character count differs from byte count**:

```sql
SELECT
    CHAR_LENGTH('Đà Nẵng') AS number_of_characters,
    OCTET_LENGTH('Đà Nẵng') AS number_of_bytes;
```

In UTF-8, certain characters require multiple bytes. Converting `TEXT` to `VARCHAR` does not change character encoding. Likewise, **collation** governs sorting and comparison; casting between text types does not magically guarantee Vietnamese alphabetical sort order.

## 7. Dates and Times: Potential Data Loss and Calendar Date Shifts

### 7.1. String to `DATE`

```sql
-- PostgreSQL: unambiguous ISO format.
SELECT CAST('2026-11-14' AS DATE) AS due_date;
```

Prefer ISO `YYYY-MM-DD` to avoid ambiguity. A string like `'11/12/2026'` can mean November 12 or December 11 depending on locale and system. When input is strictly `DD/MM/YYYY`, PostgreSQL supports:

```sql
SELECT TO_DATE('14/11/2026', 'DD/MM/YYYY') AS due_date;
```

Verify source date validity; matching a character mask does not guarantee a valid calendar date.

### 7.2. Three Temporal Types in PostgreSQL

| Type | Meaning | Example |
|---|---|---|
| `DATE` | Calendar date, no time of day | Birth date, due date |
| `TIMESTAMP WITHOUT TIME ZONE` (`TIMESTAMP`) | Wall-clock date + time, no built-in time zone | Local opening hours |
| `TIMESTAMP WITH TIME ZONE` (`TIMESTAMPTZ`) | A defined instant; displayed in session time zone | Order creation timestamp |

```sql
SELECT
    CAST(DATE '2026-11-14' AS TIMESTAMP) AS start_of_day,
    CAST(TIMESTAMP '2026-11-14 09:30:45' AS DATE) AS just_date;
```

Casting `DATE` to `TIMESTAMP` typically sets time to `00:00:00` on that date. Casting `TIMESTAMP` to `DATE` **discards the time component**. If a business question needs both date and time, you cannot recover the lost time after casting to `DATE`.

### 7.3. Casting `TIMESTAMPTZ` to `DATE` Depends on Session Time Zone

The exact same instant at 00:30 in Vietnam is still the previous calendar day in UTC:

```sql
SET TIME ZONE 'UTC';

SELECT CAST(
    TIMESTAMPTZ '2026-11-14 00:30:00+07' AS DATE
) AS date_in_utc;
-- 2026-11-13.

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT CAST(
    TIMESTAMPTZ '2026-11-14 00:30:00+07' AS DATE
) AS date_in_vietnam;
-- 2026-11-14.

RESET TIME ZONE;
```

`SET TIME ZONE` changes **how the session derives a calendar date from an instant**, not the underlying instant. If a report requires "the calendar date in Vietnam" regardless of connection settings, specify the region explicitly:

```sql
SELECT CAST(
    TIMESTAMPTZ '2026-11-14 00:30:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AS DATE
) AS business_date_in_vietnam;
```

In PostgreSQL, `TIMESTAMPTZ AT TIME ZONE 'Asia/Ho_Chi_Minh'` converts the instant to a local `TIMESTAMP` in that zone; casting to `DATE` then extracts the local calendar date there.

### 7.4. Temporal Values Differ from Display Strings

```sql
SELECT
    CAST(TIMESTAMP '2026-11-14 09:30:45' AS DATE) AS date_value,
    TO_CHAR(TIMESTAMP '2026-11-14 09:30:45', 'DD/MM/YYYY') AS display_text;
```

`date_value` is a `DATE` for calendar comparisons and math. `display_text` is text for human readers. Sorting `DD/MM/YYYY` strings alphabetically **does not** sort chronologically.

## 8. `BOOLEAN`, `NULL`, and Cast Errors

### 8.1. Boolean

```sql
-- PostgreSQL:
SELECT
    CAST('true' AS BOOLEAN)  AS active,
    CAST('false' AS BOOLEAN) AS disabled;
```

DBMSs do not share identical rules for `'1'`, `'yes'`, `'false'`, or native boolean types. Never convert form inputs to booleans relying on an assumption claimed to work across every database.

### 8.2. `CAST(NULL AS type)` Is Still `NULL`

```sql
SELECT
    CAST(NULL AS INTEGER) AS missing_count,
    CAST(NULL AS DATE)    AS missing_date;
```

Both expressions remain valueless yet carry an **explicit type**. This is useful in `CASE`, `UNION`, or queries needing typed output metadata when values are absent.

`CAST` does not turn `NULL` into `0`:

```sql
SELECT COALESCE(
    CAST(NULL AS NUMERIC(12, 2)),
    CAST(0 AS NUMERIC(12, 2))
) AS amount_or_zero;
```

Substitute `0` for `NULL` only when business rules dictate it, because "unknown amount" and "zero amount" often carry different meanings.

### 8.3. `CAST` Is Not a "Try-Convert" Function

In PostgreSQL:

```sql
-- Run separately in a test environment to observe errors:
-- SELECT CAST('abc' AS INTEGER);
-- SELECT CAST('2026-02-30' AS DATE);
```

Invalid values normally cause the statement to **error out**. Some DBMSs provide "try converting and return `NULL` on failure" functions such as `TRY_CAST` (SQL Server) or `SAFE_CAST` (BigQuery). Standard PostgreSQL has no built-in `TRY_CAST` with that exact syntax.

## 9. Practice: Converting Monetary CSV Data Safely

Suppose an external source sends a monetary column as text. We preserve raw strings in a staging table to separate valid numbers, bad data, and missing values.

### 9.1. Creating Sample Data in PostgreSQL

```sql
CREATE TEMP TABLE incoming_amounts (
    source_id INTEGER PRIMARY KEY,
    amount_text TEXT
);

INSERT INTO incoming_amounts (source_id, amount_text) VALUES
    (1, '125000.50'),
    (2, ' 200000 '),
    (3, 'N/A'),
    (4, ''),
    (5, NULL),
    (6, '99000');

SELECT source_id, amount_text
FROM incoming_amounts
ORDER BY source_id;
```

This is a **temporary** table in the current PostgreSQL session. To re-run from scratch, open a new session or use a different temporary table name. Running `CAST(amount_text AS NUMERIC(12,2))` directly across all rows fails on `'N/A'`.

### 9.2. Defining Valid Input Rules

This exercise defines an explicit rule: **non-negative** amount, 1 to 10 integer digits, optional 1–2 decimal digits using a period; trim leading/trailing spaces. Empty strings or `NULL` are **missing**; anything else violating the rule is **invalid**. This is an **example convention**, not a universal monetary import standard.

```sql
SELECT
    source_id,
    amount_text,
    CASE
        WHEN amount_text IS NULL OR BTRIM(amount_text) = ''
            THEN 'missing'
        WHEN BTRIM(amount_text) ~ '^[0-9]{1,10}([.][0-9]{1,2})?$'
            THEN 'valid'
        ELSE 'invalid'
    END AS parse_status
FROM incoming_amounts
ORDER BY source_id;
```

The `~` operator is PostgreSQL regular expression matching. Expected output:

| source_id | amount_text | parse_status |
|---:|---|---|
| 1 | `125000.50` | `valid` |
| 2 | ` 200000 ` | `valid` |
| 3 | `N/A` | `invalid` |
| 4 | Empty string | `missing` |
| 5 | `NULL` | `missing` |
| 6 | `99000` | `valid` |

### 9.3. Cast Only Values Passing the Rule

```sql
WITH parsed AS (
    SELECT
        source_id,
        amount_text,
        CASE
            WHEN BTRIM(amount_text) ~ '^[0-9]{1,10}([.][0-9]{1,2})?$'
                THEN CAST(BTRIM(amount_text) AS NUMERIC(12, 2))
            ELSE CAST(NULL AS NUMERIC(12, 2))
        END AS amount_value,
        CASE
            WHEN amount_text IS NULL OR BTRIM(amount_text) = ''
                THEN 'missing'
            WHEN BTRIM(amount_text) ~ '^[0-9]{1,10}([.][0-9]{1,2})?$'
                THEN 'valid'
            ELSE 'invalid'
        END AS parse_status
    FROM incoming_amounts
)
SELECT source_id, amount_text, amount_value, parse_status
FROM parsed
ORDER BY source_id;
```

| source_id | amount_value | parse_status |
|---:|---:|---|
| 1 | 125000.50 | `valid` |
| 2 | 200000.00 | `valid` |
| 3 | `NULL` | `invalid` |
| 4 | `NULL` | `missing` |
| 5 | `NULL` | `missing` |
| 6 | 99000.00 | `valid` |

The regex here allows at most 10 integer digits and 2 fractional digits, matching the capacity of `NUMERIC(12,2)`. A looser validation check might accept a "syntactically numeric" string that still **overflows the target type**. Account for syntax, range, and precision together.

Do not drop `parse_status` when processing raw data: a `NULL` after parsing can come from either a **missing value** or an **invalid value**. Production ingestion pipelines should log invalid rows for operator remediation rather than silently treating them as zero.

### 9.4. Aggregating Parsed Amounts

```sql
WITH parsed AS (
    SELECT
        CASE
            WHEN BTRIM(amount_text) ~ '^[0-9]{1,10}([.][0-9]{1,2})?$'
                THEN CAST(BTRIM(amount_text) AS NUMERIC(12, 2))
            ELSE CAST(NULL AS NUMERIC(12, 2))
        END AS amount_value
    FROM incoming_amounts
)
SELECT
    COUNT(amount_value) AS valid_amount_count,
    SUM(amount_value) AS total_amount
FROM parsed;
```

Result: **3 valid amounts**, totaling **424000.50**. `COUNT(amount_value)` and `SUM(amount_value)` ignore `NULL` values. That is the total of **values valid under the exercise rules**; it does not mean a business workflow has resolved the `invalid` rows.

### 9.5. Mental Workflow for Imported Data

```text
External CSV / API
          │
          ▼
Preserve raw strings (staging)
          │
          ▼
Define valid format and domain rules
          │
          ▼
Classify valid / invalid / missing
          │
       ┌──┴─────────────┐
       ▼                ▼
      valid       invalid / missing
       │                │
       ▼                ▼
 CAST to target     Log errors and
 data type          remediate at source
       │
       ▼
Persist into properly typed column
```

Whenever possible, declare proper column types during schema design and validate at the application/database boundary. Avoid leaving monetary values in `TEXT` long-term and forcing every reporting query to re-cast them.

## 10. Choosing Where to Place `CAST` and Performance Impact

### 10.1. Casting a Column in `WHERE` Can Affect Index Usage

Suppose `orders` has a `created_at TIMESTAMP` column with a standard B-tree index:

```sql
-- Casting the column to DATE inside the filter predicate.
SELECT order_id
FROM orders
WHERE CAST(created_at AS DATE) = DATE '2026-11-14';
```

The requirement "on November 14, 2026" can be written as a **half-open range**:

```sql
SELECT order_id
FROM orders
WHERE created_at >= TIMESTAMP '2026-11-14 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-15 00:00:00';
```

For a **time-zone-naive `TIMESTAMP`** column as assumed here, the second form makes it much easier for the optimizer to use an index directly on `created_at`, without computing `CAST` per row before comparing. DBMSs may support **expression/function-based indexes** or special optimizations, so treat this as a design guideline rather than "every cast is always slow."

If the column is actually `TIMESTAMPTZ`, resolve the business time zone for that calendar day first and compute the two corresponding boundary instants; never substitute naive midnight timestamps mechanically.

### 10.2. Cast Parameters to Match the Column, Not Columns Arbitrarily

Suppose `orders.order_id` is `INTEGER`:

```sql
-- Comparing matching numeric types.
SELECT order_id
FROM orders
WHERE order_id = 101;

-- Can alter comparison semantics and prevent index usage:
SELECT order_id
FROM orders
WHERE CAST(order_id AS TEXT) = '101';
```

If an application parameter arrives as a string, **bind it with the right type** in the driver or cast the **parameter** at a controlled boundary. There is rarely a good reason to convert every integer in a column to text just to compare against a string parameter. When tuning, verify with `EXPLAIN` and real execution plans after confirming semantic correctness.

### 10.3. Choose `CAST` for Data Semantics, Not Shorter SQL

Ask these questions before casting:

1. Is this value an **identifier code** whose surface characters must stay intact, or a **number** for arithmetic?
2. What is the source type: column, parameter, literal, or expression result?
3. Could casting lose fractional digits, leading zeros, characters, numeric range, or calendar dates?
4. Might source data be malformed or contain `NULL`?
5. Are we converting for **computation** or merely **display formatting**?
6. Is the cast placed on an indexed column or at the input/parameter boundary?

If the column type is already right and the operator has the right semantics, do not add redundant `CAST` calls just "to be safe."

## 11. Differences Across DBMSs

`CAST` syntax is widespread, yet **target type names** and **error behavior** are not fully portable.

| DBMS | Common Syntax | Key Notes |
|---|---|---|
| PostgreSQL | `CAST(x AS INTEGER)`, `x::INTEGER` | Infers untyped `unknown` literals; invalid casts normally raise errors; no built-in `TRY_CAST` |
| SQL Server | `CAST(x AS INT)`, `CONVERT(INT, x)` | Provides `TRY_CAST`/`TRY_CONVERT` returning `NULL` on many conversion failures |
| MySQL | `CAST(x AS SIGNED)`, `CAST(x AS DECIMAL(12,2))` | May emit warnings or unexpected numeric coercions; errors depend on context and `sql_mode` |
| SQLite | `CAST(x AS INTEGER)`, `CAST(x AS REAL)` | Dynamic typing and type affinity; non-numeric strings cast to numeric become `0` |
| BigQuery (GoogleSQL) | `CAST(x AS INT64)`, `SAFE_CAST(x AS INT64)` | `SAFE_CAST` returns `NULL` for many runtime conversion errors |

SQL Server-specific example:

```sql
-- SQL Server:
SELECT
    TRY_CAST('123' AS INT) AS valid_number,
    TRY_CAST('abc' AS INT) AS invalid_number;
-- In this example: 123 and NULL.
```

`TRY_CAST` is not a promise that every disallowed cast or edge case returns `NULL`. When invalid values turn into `NULL`, track a status flag to separate them from genuinely missing inputs.

BigQuery-specific example:

```sql
-- BigQuery (GoogleSQL):
SELECT
    SAFE_CAST('123' AS INT64) AS valid_number,
    SAFE_CAST('abc' AS INT64) AS invalid_number;
```

SQLite-specific example:

```sql
-- SQLite:
SELECT CAST('abc' AS INTEGER) AS result;
-- Returns 0 in SQLite, not an error as in PostgreSQL.
```

Never copy an error-detection strategy verbatim from PostgreSQL to SQLite or MySQL without checking conversion rules. In financial data, `0` is a valid monetary value, so silently turning malformed text into `0` creates hard-to-spot bugs.

When cross-platform SQL portability is required, prefer `CAST(... AS ...)` with standard types, avoid engine-specific shorthands unless needed, and **re-test** float-to-int rounding/truncation, string truncation, dates, `NULL`, overflow, and malformed input handling on the target DBMS.

## 12. Conversion Strategy Cheat Sheet

| Requirement | Recommended Approach | Pitfall to Avoid |
|---|---|---|
| Verified string `'150000.75'` representing money | `CAST(... AS NUMERIC(12,2))` | Using `FLOAT` casually for money |
| Dividing two integers while keeping decimals | Cast **one operand to `NUMERIC` before dividing** | Casting after integer division has already run |
| Outputting a date as `DD/MM/YYYY` | Formatting function or UI layer | Sorting formatted date strings lexicographically as dates |
| Parsing input date `DD/MM/YYYY` | Pattern-based parser + calendar validation | Relying on session locale defaults for ambiguous dates |
| Imported text containing `N/A` | Classify inputs first, then cast only valid rows | Casting the whole column expecting automatic `NULL` |
| Preserving code `'00045'` | Store as `TEXT`/`VARCHAR` with format rules | Casting to integer `45` and losing leading zeros |
| Filtering an `INTEGER` column with external parameter | Bind or cast the parameter to integer | Casting the entire column to `TEXT` on every query |
| Replacing `NULL` in reports | `COALESCE` with business-approved fallback | Treating every missing value as `0` automatically |

## 13. Self-Practice Exercises

The following exercises target PostgreSQL. Before running them, predict the **result type**, **value**, and **where errors can happen**.

### Exercise 1 — Cast Placement

```sql
SELECT CAST(7 / 2 AS NUMERIC(10,2)) AS a;
SELECT CAST(7 AS NUMERIC(10,2)) / 2 AS b;
```

Why do `a` and `b` differ?

### Exercise 2 — Codes with Leading Zeros

An order has code `'00045'`. What type should you choose to preserve the exact code on invoices? What information does `CAST('00045' AS INTEGER)` discard?

### Exercise 3 — Monetary Amounts Entered as Text

Given four inputs `'120.50'`, `'abc'`, `''`, and `NULL`. Under a rule accepting only decimal numbers using a period, classify them as **valid/invalid/missing**; explain why malformed inputs should not be turned into `0`.

### Exercise 4 — Filtering Dates Without Casting the Column

Suppose `visits(visit_id INTEGER, visited_at TIMESTAMP)` has an index on `visited_at`. Write a query fetching all visits on November 14, 2026 using a half-open range instead of `CAST(visited_at AS DATE)`.

### Exercise 5 — Calendar Date Across Two Time Zones

Given `TIMESTAMPTZ '2026-11-14 00:30:00+07'`, what date does `CAST(... AS DATE)` return in a PostgreSQL session set to `UTC`? What about `Asia/Ho_Chi_Minh`? How do you express "the date in Vietnam" regardless of session time zone?

### Exercise 6 — Aggregating Imported Data

Using `incoming_amounts` from Section 9, calculate the sum of valid amounts and count the `valid`, `invalid`, and `missing` rows. Explain why parsed amounts should be stored as `NUMERIC` rather than kept as `TEXT` for long-term reporting.

<details>
<summary>Reference Solutions</summary>

**Exercise 1:** `a = 3.00`, because `7 / 2` performs integer division in PostgreSQL, discarding the remainder before casting. `b = 3.50`, because one operand is `NUMERIC` before division.

**Exercise 2:** Choose `VARCHAR`/`TEXT` with appropriate length and format constraints; casting to `INTEGER` yields `45` and strips the leading zeros.

**Exercise 3:** `'120.50'` is valid; `'abc'` is invalid syntax; `''` and `NULL` are treated as missing under the exercise convention. Zero is a valid monetary figure and must not mask invalid input data.

**Exercise 4:**

```sql
SELECT visit_id, visited_at
FROM visits
WHERE visited_at >= TIMESTAMP '2026-11-14 00:00:00'
  AND visited_at <  TIMESTAMP '2026-11-15 00:00:00';
```

**Exercise 5:** A `UTC` session returns `2026-11-13`; a Vietnam session returns `2026-11-14`. You can pin the date calculation explicitly:

```sql
SELECT CAST(
    TIMESTAMPTZ '2026-11-14 00:30:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    AS DATE
) AS vietnam_date;
```

**Exercise 6:** There are 3 valid rows, 1 invalid row, and 2 missing rows; the sum of valid amounts is `424000.50`. `NUMERIC` supports exact decimal arithmetic and precision; `TEXT` lacks monetary arithmetic semantics.

</details>

## 14. Principles to Carry into Subsequent SQL Lessons

**Implicit conversion** is a DBMS decision in a specific expression context; it does not guarantee every value that "looks right" converts safely. **Explicit casting** via `CAST(expression AS target_type)` clarifies query intent, yet it does not guarantee valid source data, prevent precision loss, or handle conversion errors by itself.

Choose types matching **business meaning** from initial column design; clean and validate data at the **ingestion boundary**; cast **before arithmetic** when changing calculation semantics; separate **type conversion** from **display formatting**; and evaluate time zone, numeric range, string length, and index effects before adding `CAST` to queries. Intentional casting keeps SQL readable and prevents silent data discrepancies.
