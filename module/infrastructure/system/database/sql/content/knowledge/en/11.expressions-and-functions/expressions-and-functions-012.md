# CAST and Safe Type Conversion Across DBMS Capabilities

In SQL, data is stored with **data types**: integers, decimals, text, dates/times, booleans, UUIDs, JSON, and more. An input imported from CSV might arrive as a string `'1250.75'`, whereas revenue calculation requires a numeric value `1250.75`; `'2026-07-01'` might be text, whereas date comparison requires `DATE`. **Type conversion** transforms values from a source representation into the type required by an expression, target column, or application.

`CAST` is SQL's standard explicit conversion syntax:

```sql
CAST(expression AS target_type)
```

However, **having `CAST` syntax does not mean conversion always succeeds or is always safe**. `'abc'` cannot be parsed as a valid integer under normal rules; `2147483648` exceeds 32-bit signed integer limits; `'2026-02-30'` is not a valid calendar date; and casting a high-digit monetary figure into too small a numeric type can lose precision or raise an error.

DBMSs handle these cases using **their own capabilities and rules**: some raise an error immediately, some offer `TRY_CAST` or `SAFE_CAST` to return `NULL` when conversion fails, and some convert quite "permissively"—sometimes returning `0` or a truncated value with a warning. Therefore, safe conversion means **picking the right target type, validating inputs, detecting failures, handling missing data, and protecting business semantics**—not merely adding the `CAST` keyword.

This lesson focuses on PostgreSQL, Microsoft SQL Server, MySQL, and Oracle Database, and also highlights BigQuery and SQLite to clarify differences. Primary examples use **PostgreSQL** with temporary tables, while DBMS-specific examples are clearly labeled; **never copy queries verbatim from one system to another without checking syntax and conversion rules**.

## 1. Why Is Type Conversion Needed?

Three common scenarios:

1. **Ingesting external data:** CSVs, APIs, and forms often deliver numbers or dates as strings; parse and validate before storing in `INTEGER`, `NUMERIC`, or `DATE`.
2. **Formatting output expressions:** displaying numbers as text, building composite display codes, or normalizing values for a report.
3. **Joining data across sources:** one table's reference column is numeric while another's is text; convert to a shared type domain after verifying data conventions.

PostgreSQL example:

```sql
SELECT
    CAST('42' AS INTEGER) AS quantity,
    CAST('1250.75' AS NUMERIC(12, 2)) AS amount,
    CAST('2026-07-01' AS DATE) AS order_date;
```

The three expressions produce an **integer**, a **decimal with precision/scale limits**, and a **date**, respectively. The inputs are strings, yet the returned values have their new types.

### 1.1. Type Conversion Differs from Mutating Source Data

A `SELECT` statement:

```sql
SELECT CAST(raw_quantity AS INTEGER) AS quantity
FROM staging_import;
```

only computes an **output expression**; it does not update `staging_import.raw_quantity`. To write converted values into a target table or alter an existing column, use a separate write operation such as `INSERT ... SELECT`, `UPDATE`, or an `ALTER TABLE` migration. On write, target column constraints like `NOT NULL`, `CHECK`, and `UNIQUE` must still hold.

### 1.2. Explicit, Implicit, and Safe-Handled Conversions

| Kind | What the SQL Author Sees | Risk |
| --- | --- | --- |
| **Explicit** | `CAST(raw_text AS INTEGER)` or equivalent syntax | May error, truncate, round, or lose information |
| **Implicit** | DBMS converts types automatically in math, comparisons, or inserts | Obscures intent; depends on type precedence and DBMS |
| **Error-handled conversion** | `TRY_CAST`, `TRY_CONVERT`, `SAFE_CAST`, or custom patterns | Can return NULL and hide the failure reason if unlogged |

For example, `number_column = '42'` may be resolved by one DBMS converting the string to a number, while another system or edge case rejects it or applies different precedence rules. To keep SQL clear and portable, **bind parameters with the right types** or convert explicitly only where truly needed.

## 2. CAST: Basic Syntax and Target Types

Standard syntax:

```sql
CAST(expression AS data_type)
```

Examples in PostgreSQL:

```sql
SELECT
    CAST('123' AS INTEGER) AS int_value,
    CAST('123.45' AS NUMERIC(10, 2)) AS decimal_value,
    CAST(123 AS TEXT) AS text_value,
    CAST('2026-07-01' AS DATE) AS date_value,
    CAST(NULL AS INTEGER) AS typed_null;
```

`CAST(NULL AS INTEGER)` still evaluates to **NULL**, but the expression has type `INTEGER` so the DBMS can resolve the output column type. `CAST` does not convert `NULL` into `0`, an empty string, or a default value.

### 2.1. Syntax Differences Across DBMSs

| DBMS | Conversion Example | Notes |
| --- | --- | --- |
| PostgreSQL | `CAST('42' AS INTEGER)` or `'42'::INTEGER` | `::` is PostgreSQL's shorthand cast operator |
| SQL Server | `CAST('42' AS INT)` or `CONVERT(INT, '42')` | `CONVERT` supports a *style* parameter useful for date/time formats |
| MySQL | `CAST('42' AS SIGNED)` | Target type names accepted by `CAST` differ; unsigned uses `UNSIGNED` |
| Oracle | `CAST('42' AS NUMBER(10))` | Provides `TO_NUMBER`, `TO_DATE`, `TO_CHAR` with format models |
| BigQuery (GoogleSQL) | `CAST('42' AS INT64)` | Provides `SAFE_CAST` for runtime conversion errors |
| SQLite | `CAST('42' AS INTEGER)` | Dynamic typing and permissive conversion behavior |

Integer, string, and date type names and cast syntax **are not completely uniform**. For example, BigQuery's `INT64` is not the universal `BIGINT` accepted elsewhere; MySQL's `SIGNED` inside `CAST` is not standard portable SQL.

### 2.2. Common Target Type Choices

| Data to Represent | Target Type to Consider | Why |
| --- | --- | --- |
| Count quantities | `INTEGER`, `BIGINT`, or suitable integer type | No decimal fraction needed; watch range limits |
| Monetary amounts | `NUMERIC(p,s)` / `DECIMAL(p,s)` | Exact decimal precision per config; avoids binary FLOAT error in currency |
| Calendar dates without time | `DATE` | Expresses calendar date without time-of-day |
| Points in time | `TIMESTAMP`/`TIMESTAMPTZ` or equivalent | Align time zone semantics and display behavior |
| Codes with leading zeros | `TEXT` / `VARCHAR` | Preserves codes like `00123`; not every digit string is an arithmetic number |
| True/false flags | DBMS boolean type | Distinguishes `FALSE` from `NULL` when state can be unknown |

**Choose types based on data meaning, not string appearance.** Customer code `'000123'` looks like digits, yet casting it to `INTEGER` strips the three leading zeros. When leading zeros are part of the business identifier, never cast it to a number.

## 3. Practice Dataset: Imperfect External Data

In PostgreSQL, create a temporary table holding raw input as received from a CSV or API:

```sql
CREATE TEMP TABLE demo_import_staging (
    source_row INTEGER PRIMARY KEY,
    raw_quantity TEXT NULL,
    raw_amount TEXT NULL,
    raw_order_date TEXT NULL,
    raw_customer_code TEXT NULL
);

INSERT INTO demo_import_staging
    (source_row, raw_quantity, raw_amount, raw_order_date, raw_customer_code)
VALUES
    (1, '12',         '1200.50',           '2026-07-01', '000123'),
    (2, '0',          '0.00',              '2026-07-02', '000124'),
    (3, 'abc',        '12x',               '2026-02-30', '000125'),
    (4, NULL,         NULL,               NULL,         NULL),
    (5, '2147483648', '1000000000000.00',  '2026-07-03', '000126'),
    (6, ' 7 ',        '1,234.56',          '07/04/2026', '000127'),
    (7, '-2',         '-5.00',             '2026-07-04', '000128');
```

| Row | raw_quantity | raw_amount | raw_order_date | Issue to Examine |
| ---: | --- | --- | --- | --- |
| 1 | `'12'` | `'1200.50'` | `'2026-07-01'` | Data matches expected format |
| 2 | `'0'` | `'0.00'` | `'2026-07-02'` | Valid zero value, not missing |
| 3 | `'abc'` | `'12x'` | `'2026-02-30'` | Invalid number format and nonexistent date |
| 4 | NULL | NULL | NULL | Missing data; distinct from present but invalid data |
| 5 | `'2147483648'` | `'1000000000000.00'` | `'2026-07-03'` | Numeric syntax, but exceeds target type range |
| 6 | `' 7 '` | `'1,234.56'` | `'07/04/2026'` | Whitespace, group separator, and ambiguous date |
| 7 | `'-2'` | `'-5.00'` | `'2026-07-04'` | Type conversion succeeds, but may violate business rules |

Values in this table are **stored as TEXT** because this is unvalidated raw input. Raw data remains inspectable for error investigation instead of being collapsed into `0` or `NULL` without recording why right at ingestion.

### 3.1. Trying Plain CAST and Observing Risks

```sql
-- PostgreSQL: valid.
SELECT CAST(raw_quantity AS INTEGER) AS quantity
FROM demo_import_staging
WHERE source_row = 1;
-- 12
```

```sql
-- PostgreSQL: error because 'abc' is not a valid integer representation.
SELECT CAST(raw_quantity AS INTEGER) AS quantity
FROM demo_import_staging
WHERE source_row = 3;
```

```sql
-- PostgreSQL: error because it exceeds 32-bit INTEGER range.
SELECT CAST(raw_quantity AS INTEGER) AS quantity
FROM demo_import_staging
WHERE source_row = 5;
```

`2147483648` is syntactically all digits, yet larger than PostgreSQL's 32-bit signed `INTEGER` maximum `2147483647`. Switching to `BIGINT` handles that specific number if business bounds permit, though not every long digit string fits in `BIGINT`.

```sql
-- PostgreSQL: February 30 does not exist.
SELECT CAST(raw_order_date AS DATE)
FROM demo_import_staging
WHERE source_row = 3;
```

This statement fails with a conversion error; February 30 is never treated as a valid date. Across other parse functions and DBMSs, invalid dates may be rejected, coerced to special values, or handled under different rules; **never assume `CAST` and date-parsing functions behave identically**.

## 4. "Safety" in Type Conversion Has Multiple Layers

Safe conversion does not simply mean "never throw an exception." Distinguish:

1. **Syntactic validity:** can `'12'` be parsed as a number, or `'2026-07-01'` as a `DATE`?
2. **Type range validity:** does the value fit within `INTEGER`, `DECIMAL(p,s)`, and string length bounds?
3. **Business rule validity:** must quantity be > 0? Can total amount be negative?
4. **No loss of critical information:** is text truncated, are leading zeros dropped, is excessive rounding applied, or is time zone shifted?
5. **Error detection and logging:** when parsing fails, do you know **which row**, **which field**, **what raw value**, and **why**?

| Input | Succeeds at Type Level? | Acceptable in Business Logic? |
| --- | --- | --- |
| `'0'` → INTEGER 0 | Yes | Possibly, if zero quantity is allowed |
| `'-2'` → INTEGER -2 | Yes | No if quantity must be non-negative |
| `'00123'` → INTEGER 123 | Yes | No if it is a code needing leading zeros |
| `'1.999'` → DECIMAL(10,2) | Depends on DBMS and rounding rules | Must decide whether rounding is permitted |
| `'2026-02-30'` → DATE | Not a valid date | No |
| `'abc'` → INTEGER | Not a valid integer | No |

A "try-cast" function returning `NULL` avoids some runtime crashes, yet **a `NULL` result does not tell whether the input was genuinely missing or failed parsing**. That is why ingestion pipelines should keep raw values and a separate data-quality status.

## 5. PostgreSQL: Strict CAST, `::`, and Error Handling

PostgreSQL supports both forms:

```sql
SELECT
    CAST('125' AS INTEGER) AS a,
    '125'::INTEGER AS b,
    CAST('2026-07-01' AS DATE) AS d,
    '2026-07-01'::DATE AS d2;
```

`::` is PostgreSQL's shorthand cast operator. For developers working across multiple DBMSs, `CAST(... AS ...)` communicates intent more portably, even though type names and semantics still differ.

### 5.1. Failed CAST Usually Aborts the Entire Query

PostgreSQL has no built-in general `TRY_CAST` equivalent to SQL Server. If an invalid value reaches a `CAST` expression and gets evaluated, the DBMS raises an error and aborts the query before returning results. A separate `WHERE` clause is not always a guaranteed shield because the optimizer can reorder expression evaluation.

Do not write patterns like:

```sql
-- Unsafe to rely on WHERE always blocking bad values before CAST:
SELECT raw_quantity::INTEGER
FROM demo_import_staging
WHERE raw_quantity ~ '^[0-9]+$';
```

Even though the regex matches only digits, it **does not check numeric range overflow**: row 5 is all digits yet still fails `INTEGER` casting. Moreover, predicates and expressions can be reordered, pushed down, or simplified by the optimizer; pre-cast guards must be designed deliberately.

### 5.2. PostgreSQL 16+: `pg_input_is_valid`

PostgreSQL 16 and later provide **`pg_input_is_valid(text, type_name)`** to test whether a text value can be parsed by the specified type's input function.

```sql
SELECT
    source_row,
    raw_quantity,
    pg_input_is_valid(raw_quantity, 'integer') AS can_parse_integer
FROM demo_import_staging
ORDER BY source_row;
```

On the sample data, `'12'`, `'0'`, `' 7 '`, and `'-2'` are valid for `INTEGER`; `'abc'` and `'2147483648'` are invalid for `INTEGER`. `NULL` inputs must be separated explicitly rather than treating a `NULL` validation result as a format error.

You can embed the check inside a **CASE**:

```sql
SELECT
    source_row,
    raw_quantity,
    CASE
        WHEN raw_quantity IS NULL
             OR BTRIM(raw_quantity) = ''
            THEN NULL
        WHEN pg_input_is_valid(BTRIM(raw_quantity), 'integer')
            THEN BTRIM(raw_quantity)::INTEGER
        ELSE NULL
    END AS quantity
FROM demo_import_staging
ORDER BY source_row;
```

For types supporting PostgreSQL's soft error reporting, `pg_input_is_valid` avoids errors from invalid numeric strings or overflows; `CASE` casts only in the validated branch. **This function depends on the PostgreSQL version and whether the target type's input function supports soft errors:** for unsupported types or extensions, it can still raise an error instead of returning `FALSE`. Verify against your actual data types and DBMS documentation.

When inputs are ISO dates, combine an **exact format check** with `DATE` input validation:

```sql
SELECT
    source_row,
    raw_order_date,
    CASE
        WHEN raw_order_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
         AND pg_input_is_valid(raw_order_date, 'date')
        THEN raw_order_date::DATE
        ELSE NULL
    END AS parsed_date
FROM demo_import_staging;
```

The regex enforces `YYYY-MM-DD`; the `DATE` check rejects **nonexistent calendar dates** that a syntactic regex alone would accept. Internationalized date/time ingestion still needs explicit time zone and format rules.

### 5.3. Older PostgreSQL Versions and Exception Handling

On versions lacking `pg_input_is_valid`, you can:

- Validate data in the application layer before binding to target column types.
- Normalize and check format patterns **alongside range checks**; never trust regex alone.
- Use staging tables and a PL/pgSQL function catching specific conversion exceptions when batch conversion must not abort on bad rows.

Illustrative helper function, **PostgreSQL-only**:

```sql
CREATE OR REPLACE FUNCTION demo_try_integer(p_text TEXT)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_text IS NULL OR BTRIM(p_text) = '' THEN
        RETURN NULL;
    END IF;

    RETURN BTRIM(p_text)::INTEGER;
EXCEPTION
    WHEN invalid_text_representation OR numeric_value_out_of_range
    THEN RETURN NULL;
END;
$$;

SELECT
    source_row,
    raw_quantity,
    demo_try_integer(raw_quantity) AS quantity
FROM demo_import_staging
ORDER BY source_row;
```

This function catches invalid syntax and numeric overflow; other exceptions are not silently swallowed. In production code, keep `EXCEPTION` scopes narrow and intentional; catching `OTHERS` unconditionally hides real system issues. Calling a PL/pgSQL exception-handling function over huge datasets also carries overhead, so evaluate at realistic ingestion scale. The function above is created in the current schema; for learning cleanup, drop it with `DROP FUNCTION demo_try_integer(TEXT);`.

### 5.4. `to_date` and `to_timestamp` Do Not Replace All Validation

PostgreSQL also provides format-driven parsing functions:

```sql
SELECT TO_DATE('2026-07-01', 'YYYY-MM-DD');
```

Format functions help when inputs follow a known template. However, template parsing can follow different character-skipping or normalization rules than `CAST(... AS DATE)`; never assume `TO_DATE(raw, 'YYYY-MM-DD')` rejects every malformed input per source contract.

When strict ISO dates are required, **verify both format and calendar validity**; when handling timestamps, verify whether offsets/time zones apply. Function names and format models also differ across DBMSs.

## 6. SQL Server: `TRY_CAST`, `TRY_CONVERT`, and Styles

Microsoft SQL Server provides two mechanisms for guarded conversion:

```sql
SELECT
    TRY_CAST('123' AS INT) AS valid_integer,    -- 123
    TRY_CAST('abc' AS INT) AS invalid_integer,  -- NULL
    TRY_CAST('2147483648' AS INT) AS overflowed;-- NULL
```

`TRY_CAST` returns `NULL` when a conversion is permitted at the type level but **the input value cannot be validly converted**. This contrasts with regular `CAST`, where conversion errors abort the query.

**Do not treat `TRY_CAST` as a promise never to error:** SQL Server still raises an error if a conversion between two types is **explicitly disallowed**; certain inputs or size limits also have constraints.

### 6.1. `TRY_CONVERT` When Choosing Date Styles

SQL Server provides `TRY_CONVERT(data_type, expression, style)`:

```sql
SELECT
    TRY_CONVERT(DATE, '2026-07-01', 23) AS valid_date,
    TRY_CONVERT(DATE, '2026-02-30', 23) AS invalid_date;
```

Style `23` specifies `yyyy-mm-dd` in SQL Server. The first returns a valid date, while the nonexistent date returns `NULL` on failure.

An example with an ISO 8601 timestamp string:

```sql
SELECT TRY_CONVERT(
    DATETIME2,
    '2026-07-01T14:30:00',
    126
) AS parsed_timestamp;
```

Style `126` matches ISO 8601 forms. Choose a type with or without offset matching your real data; `DATETIME2` does not carry offset semantics like `DATETIMEOFFSET`.

### 6.2. Separate Blank Inputs Before `TRY_CAST`

Some SQL Server conversion rules coerce **empty strings** into default numeric or date values instead of returning `NULL`. Never assume `TRY_CAST(raw AS INT) IS NULL` catches **every** blank input field.

If product policy treats empty or whitespace-only strings as **missing data**, normalize first:

```sql
-- SQL Server 2017+ supports TRIM.
SELECT
    TRY_CONVERT(INT, NULLIF(TRIM(raw_quantity), ''))
        AS quantity,
    TRY_CONVERT(DECIMAL(12, 2), NULLIF(TRIM(raw_amount), ''))
        AS amount,
    TRY_CONVERT(DATE, NULLIF(TRIM(raw_order_date), ''), 23)
        AS order_date
FROM import_staging;
```

`import_staging` in this T-SQL snippet is a hypothetical SQL Server source table, not the PostgreSQL temporary table from Section 3. `NULLIF(TRIM(raw_quantity), '')` turns trimmed blank strings into `NULL`; `TRY_CONVERT` then evaluates non-blank inputs. On older SQL Server versions lacking `TRIM`, use `LTRIM(RTRIM(...))`.

### 6.3. `TRY_CAST` Does Not Explain Why a Result Is NULL

Suppose three rows contain `NULL`, `'abc'`, and `'0'`. In SQL Server, after normalization:

```sql
SELECT
    raw_quantity,
    CASE
        WHEN raw_quantity IS NULL THEN 'MISSING'
        WHEN TRIM(raw_quantity) = '' THEN 'BLANK'
        WHEN TRY_CONVERT(INT, raw_quantity) IS NULL THEN 'INVALID'
        ELSE 'VALID'
    END AS parse_state
FROM import_staging;
```

The labels `MISSING`, `BLANK`, `INVALID`, and `VALID` distinguish **missing values**, **blank fields**, **malformed inputs**, and **valid values**. That is the information needed to resolve ingestion errors; using `COALESCE(TRY_CAST(raw AS INT), 0)` turns both missing and invalid inputs into 0.

## 7. Oracle: `TO_NUMBER`, `TO_DATE`, and Conversion Error Handling

Oracle supports `CAST` alongside dedicated conversion functions:

```sql
SELECT
    CAST('42' AS NUMBER(10)) AS quantity,
    TO_NUMBER('1250.75', '9999999D99',
              'NLS_NUMERIC_CHARACTERS=''.,''') AS amount,
    TO_DATE('2026-07-01', 'YYYY-MM-DD') AS order_date
FROM dual;
```

In Oracle, numeric formatting can depend on **NLS** settings. Decimal separators `.` or `,` must match source conventions. `D` represents the NLS decimal character in `TO_NUMBER` format models; the `NLS_NUMERIC_CHARACTERS` parameter explicitly sets decimal and group characters for the conversion expression.

### 7.1. `DEFAULT ... ON CONVERSION ERROR`

Starting in Oracle Database 12.2, supported conversion functions accept a fallback value when character conversion fails:

```sql
SELECT
    TO_NUMBER('abc' DEFAULT NULL ON CONVERSION ERROR)
        AS invalid_number,
    TO_DATE('2026-02-30' DEFAULT NULL ON CONVERSION ERROR,
            'FXYYYY-MM-DD')
        AS invalid_date
FROM dual;
```

Both values that cannot convert under the specified rules return `NULL` instead of raising a conversion error. The `FX` prefix in Oracle date format models enforces stricter format matching.

`DEFAULT ... ON CONVERSION ERROR` **does not mask every error raised while evaluating the input expression**. If the argument expression itself errors before conversion, the fallback does not catch it. Also ensure the default expression itself has a compatible type/format.

When a program must distinguish missing data from parse errors, Oracle provides `VALIDATE_CONVERSION` in supporting versions to test whether a value converts to a target type without converting and storing it immediately. Match format models/NLS settings to the target conversion function and test `NULL` behavior per application policy.

### 7.2. Empty Strings in Oracle Differ from PostgreSQL

In common character types like `VARCHAR2`, Oracle treats empty strings `''` as `NULL`. Thus, an ingestion pipeline relying on `''` vs. `NULL` distinctions in PostgreSQL or MySQL changes behavior on Oracle.

There is no universal safe conversion rule without specifying the target DBMS and data domain. Beyond `CAST`/`TO_*`, verify how Oracle handles spaces, NLS, empty strings, and date formats.

## 8. MySQL: CAST Can Convert with Warnings or Default Values

MySQL supports `CAST`, though target type names have quirks:

```sql
SELECT
    CAST('42' AS SIGNED) AS signed_value,
    CAST('42' AS UNSIGNED) AS unsigned_value,
    CAST('1250.75' AS DECIMAL(12, 2)) AS amount,
    CAST('2026-07-01' AS DATE) AS order_date;
```

**Do not assume MySQL raises an error on invalid numeric strings**, especially in `SELECT` expressions. Certain MySQL string-to-number casts parse **leading numeric prefixes** with a warning, or evaluate to `0` when no valid numeric prefix exists; exact behavior depends on target type, statement context, `sql_mode`, and version.

Example to watch carefully:

```sql
-- MySQL: check both results and warnings;
-- do not assume both expressions error like PostgreSQL.
SELECT
    CAST('12x' AS UNSIGNED) AS maybe_twelve,
    CAST('abc' AS UNSIGNED) AS maybe_zero;
```

To inspect warnings in a test session, run:

```sql
SHOW WARNINGS;
```

Warnings indicate the conversion may not accurately reflect the raw input; **a `0` result does not prove the user entered zero**. Distinguish `raw = '0'` from `raw = 'abc'` by validating data before casting.

### 8.1. No Universal Built-In `TRY_CAST` Like SQL Server

In MySQL, do not assume a standard `TRY_CAST` or `SAFE_CAST` works like SQL Server or BigQuery. A practical strategy is:

1. Normalize text per source contract (whitespace, decimal separators).
2. Validate type **syntax** using an appropriate expression.
3. Validate **numeric range** and calendar date validity, not merely digit characters.
4. Cast intentionally and check query warnings/errors.
5. Route invalid rows to an error table or handle in the application layer instead of silently turning them into `0`.

Regex only validates **syntax**. For example, `'99999999999999999999999'` is all digits yet can overflow the target numeric type; `'2026-02-30'` matches `YYYY-MM-DD` yet is a nonexistent date.

### 8.2. Formatted Date Functions Are Not Complete Validators

MySQL provides functions such as `STR_TO_DATE` to parse dates by format:

```sql
-- MySQL: conceptual format-based date parsing.
SELECT STR_TO_DATE('2026-07-01', '%Y-%m-%d');
```

Acceptance of invalid dates and warning/error behavior in MySQL has evolved across versions and depends on `sql_mode`. **Never infer that every invalid input always returns `NULL`**; when strict date validation is required, verify exact version behavior and validate inputs.

## 9. BigQuery and SQLite Show That "Safe" Has No Single Standard

### 9.1. BigQuery (GoogleSQL): `SAFE_CAST`

BigQuery supports:

```sql
SELECT
    SAFE_CAST('42' AS INT64) AS valid_number,
    SAFE_CAST('abc' AS INT64) AS invalid_number,
    SAFE_CAST('2026-07-01' AS DATE) AS valid_date,
    SAFE_CAST('2026-02-30' AS DATE) AS invalid_date;
```

`SAFE_CAST` returns `NULL` when a conversion is valid at the type level but **the specific value fails at runtime**. For fundamentally incompatible type pairs rejected during analysis, SQL still errors before execution; `SAFE_CAST` does not make arbitrary type pairs convertible.

Crucially, `NULL` results from `SAFE_CAST` must be paired with raw values or status columns when distinguishing missing data from unparseable data.

### 9.2. SQLite: Permissive Casting Requires Explicit Validation

SQLite uses dynamic typing and **type affinity**, making `CAST` behave very differently from PostgreSQL:

```sql
-- SQLite: illustrative examples of potentially surprising behavior.
SELECT
    CAST('123' AS INTEGER) AS valid_integer,
    CAST('abc' AS INTEGER) AS nonnumeric_to_zero,
    CAST('12x' AS INTEGER) AS numeric_prefix;
```

Under SQLite's `INTEGER` cast rules, `'abc'` converts to **0**, and `'12x'` converts to **12** by reading the parseable numeric prefix. That fails requirements demanding "invalid inputs must be rejected."

Therefore, even when tables use `STRICT` mode in supporting SQLite versions, **never treat a plain `CAST` result as proof that the original text was a valid number**. Validate format and range in the data/application layer, store raw inputs, or use explicit validation constraints.

### 9.3. Mechanism Comparison Table

| DBMS | Standard Conversion | Notable Safe Mechanism or Strategy | Misconceptions to Avoid |
| --- | --- | --- | --- |
| PostgreSQL | `CAST`, `::` | `pg_input_is_valid` (16+ for supported types), CASE, PL/pgSQL exceptions, app validation | No default built-in `TRY_CAST`; regex alone does not check range |
| SQL Server | `CAST`, `CONVERT` | `TRY_CAST`, `TRY_CONVERT` with style | `TRY_*` does not catch disallowed type pairs or distinguish blanks automatically |
| Oracle | `CAST`, `TO_NUMBER`, `TO_DATE` | `DEFAULT ... ON CONVERSION ERROR` on supported functions (12.2+), `VALIDATE_CONVERSION` | NLS, format models, and empty-string-as-NULL affect outputs |
| MySQL | `CAST(... AS SIGNED/UNSIGNED/DECIMAL/DATE...)` | Pre-validation, checking warnings, `sql_mode`, and source contracts | Some casts extract numeric prefixes or yield 0 |
| BigQuery | `CAST` | `SAFE_CAST` | Incompatible type pairs still fail at analysis time |
| SQLite | `CAST` | Explicit validation in app/schema/data | Permissive `CAST` can return 0 or leading numeric prefixes |

**There is no single "`TRY_CAST` that works identically everywhere."** Even when using an ORM or multi-dialect SQL library, test conversions against the actual target DBMS and version.

## 10. Decimals, Overflow, and Precision Loss

### 10.1. Precision and Scale in DECIMAL/NUMERIC

`DECIMAL(p,s)` or `NUMERIC(p,s)` defines:

- **Precision p:** total number of allowed decimal digits.
- **Scale s:** number of digits after the decimal point.
- **p - s:** maximum digits allowed before the decimal point.

For example, `NUMERIC(12,2)` stores up to **10 digits before the decimal point** and **2 digits after**, within type limits. `1200.50` fits, whereas `1000000000000.00` (one trillion) overflows `NUMERIC(12,2)`.

```sql
-- PostgreSQL: valid.
SELECT CAST('1200.50' AS NUMERIC(12, 2));

-- PostgreSQL: error due to too many digits before the decimal point.
-- SELECT CAST('1000000000000.00' AS NUMERIC(12, 2));
```

Casting a value with **more decimal digits than `s`** may round it according to DBMS/type rules; never assume `CAST` always preserves exact input digits verbatim.

```sql
-- PostgreSQL: rounds to two digits after the decimal point.
SELECT CAST('12.345' AS NUMERIC(12, 2));
```

If business rules require **rejecting inputs with more than two decimal places**, do not simply run `CAST` and assume a succeeding cast proves valid input scale. Check source scale before casting or enforce explicit business rules.

### 10.2. FLOAT Is Not Equivalent to DECIMAL

Floating-point types (`FLOAT`, `REAL`, `DOUBLE PRECISION`) use approximate binary representation. Many decimal fractions like `0.1` cannot be represented exactly in finite binary. Converting `FLOAT` to `DECIMAL` also depends on rounding and digit representation at conversion time.

For currency requiring exact unit precision, prefer **`DECIMAL`/`NUMERIC`** or integer counts of the smallest currency unit over `FLOAT`. Whichever type is chosen, **rounding rules at calculation boundaries** must be standardized.

### 10.3. INTEGER and Range Limits

An all-digits string **does not guarantee** it converts to `INTEGER`:

```sql
-- PostgreSQL: cast raises an overflow error.
SELECT '2147483648'::INTEGER;

-- BIGINT has a wider range covering this specific value.
SELECT '2147483648'::BIGINT;
```

Negative values can also cast cleanly to `INTEGER`, yet get rejected by `CHECK (quantity >= 0)` when written to the target table. **Type validation and business-rule validation are two separate steps**.

### 10.4. Casting to Length-Limited Strings

```sql
-- PostgreSQL: explicit cast to VARCHAR(3)
-- can silently truncate oversized data.
SELECT CAST('ABCDEF' AS VARCHAR(3));
```

In PostgreSQL, explicitly casting to a length-bounded character type can **truncate** instead of raising an error, unlike some column-assignment contexts. SQL Server also truncates in certain `VARCHAR(n)` conversions. Never use `CAST` as a length validator without knowing your DBMS's exact rules.

When handling IDs, phone numbers, or SKUs, avoid truncating data just to fit a target column. Check string lengths, report meaningful errors, and size columns appropriately.

## 11. Date and Time: Formats, Time Zones, and Calendar Dates

`'2026-07-01'` is unambiguous when the source commits to ISO `YYYY-MM-DD`. By contrast, `'07/04/2026'` has at least two common meanings: **April 7** under `DD/MM/YYYY` or **July 4** under `MM/DD/YYYY`.

Relying on automatic `DATE` casting causes the DBMS to consult locale, `DATESTYLE`, or `NLS` settings and return unexpected dates. **Formats must be part of the data contract**, never left to session defaults.

### 11.1. Calendar Dates and Timestamps Are Not the Same

| Conceptual Type | Example | Question Represented |
| --- | --- | --- |
| DATE | `2026-07-01` | Which calendar date? |
| Zone-less TIMESTAMP | `2026-07-01 09:30:00` | What time on which local wall clock? |
| Timestamp with offset/time zone | `2026-07-01T09:30:00+07:00` | Which instant on the global timeline? |

In PostgreSQL, casting `TIMESTAMPTZ` to `DATE` depends on the **session time zone**, because one UTC instant can belong to two different calendar dates across regions.

```sql
-- PostgreSQL: explicitly specify the date in the business time zone.
SELECT
    (TIMESTAMPTZ '2026-07-01 00:30:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date;
```

If an application reports daily revenue in Vietnam, agree on which time zone defines the date; do not simply cast timestamps to `DATE` under default session settings and expect identical outputs across environments.

### 11.2. Filtering by Date: Avoid Casting Columns in WHERE When Possible

Instead of:

```sql
-- PostgreSQL: simple to write, but hinders index usage
-- and for TIMESTAMPTZ depends on session time zone.
SELECT order_id
FROM orders
WHERE created_at::DATE = DATE '2026-07-01';
```

once **business time boundaries** are defined, use a **half-open** interval:

```sql
-- PostgreSQL example: one day at +07 offset.
SELECT order_id
FROM orders
WHERE created_at >= TIMESTAMPTZ '2026-07-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-07-02 00:00:00+07';
```

This compares the column in its native temporal type, helping the planner use a B-tree index on `created_at` while avoiding missing rows with late-day milliseconds/microseconds. Never use `BETWEEN start AND end` if `end` is next-day midnight: `BETWEEN` is inclusive on both bounds and captures midnight of the next day.

The `+07` example fits Vietnam's date here. In DST-observing zones, **never assume every calendar day is exactly 24 UTC hours**; compute both boundaries using the business's IANA time zone.

### 11.3. Never Use Implicit Date Casting on Ambiguous Source Data

For inputs like `'07/04/2026'`, first determine whether the source means `DD/MM/YYYY` or `MM/DD/YYYY`, then parse using explicit DBMS format functions. If a source has no contract or mixes formats, **quarantine it for cleaning** rather than guessing from production session settings.

## 12. Safe Conversion in Ingestion Pipelines

A reliable ingestion pipeline separates into four stages:

```text
CSV / API / external data
         |
         v
Staging: store raw_* verbatim and source row ID
         |
         v
Normalize per source contract (whitespace, separators, codes)
         |
         v
Validate format + type range + business rules
         |
         +---- valid ----> convert types, INSERT into target table
         |
         +---- invalid ---> log error, preserve raw data,
                            never silently turn into 0 / fake values
```

### 12.1. Keep Statuses to Distinguish Missing vs. Invalid

In PostgreSQL 16+, classify raw integer strings:

```sql
SELECT
    source_row,
    raw_quantity,
    CASE
        WHEN raw_quantity IS NULL THEN 'MISSING'
        WHEN BTRIM(raw_quantity) = '' THEN 'BLANK'
        WHEN NOT pg_input_is_valid(BTRIM(raw_quantity), 'integer')
            THEN 'INVALID_INTEGER'
        WHEN BTRIM(raw_quantity)::INTEGER < 0
            THEN 'NEGATIVE_NOT_ALLOWED'
        ELSE 'VALID'
    END AS quantity_state
FROM demo_import_staging
ORDER BY source_row;
```

Meaning:

- Row 1 has quantity 12 → `VALID`.
- Row 2 has quantity 0 → `VALID` **if business rules permit 0**.
- Row 3 has `abc` → `INVALID_INTEGER`.
- Row 4 is NULL → `MISSING`.
- Row 5 overflows INTEGER → `INVALID_INTEGER`.
- Row 6 has `' 7 '` → `VALID` after BTRIM.
- Row 7 has `-2` → `NEGATIVE_NOT_ALLOWED`.

If business rules require quantity **greater than 0**, change the threshold to `<= 0` so row 2 is also rejected. Never treat `0` as an automatic error just because it often means "none".

### 12.2. Target Tables with Appropriate Constraints

```sql
CREATE TEMP TABLE demo_imported_orders (
    source_row INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    order_date DATE NOT NULL,
    customer_code TEXT NOT NULL
);
```

Constraints protect target table integrity:

- `quantity` and `amount` are non-NULL and non-negative.
- `order_date` must be a defined `DATE`.
- `customer_code` is `TEXT` to preserve `'000123'`.
- `source_row` identifies each source row for traceability.

Never dump all raw rows into the target table via an unchecked `CAST`. Bad rows require separate handling; succeeding at type conversion alone is not enough to satisfy business validity.

### 12.3. A Query Previewing Valid Rows for the Target Table

To express intent clearly without relying on a built-in `TRY_CAST` absent in PostgreSQL, the following uses a **CTE** and PostgreSQL 16+ validation:

```sql
WITH checked AS (
    SELECT
        source_row,
        raw_quantity,
        raw_amount,
        raw_order_date,
        raw_customer_code,
        pg_input_is_valid(BTRIM(raw_quantity), 'integer') AS qty_ok,
        pg_input_is_valid(BTRIM(raw_amount), 'numeric') AS amount_ok,
        (
            raw_order_date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
            AND pg_input_is_valid(raw_order_date, 'date')
        ) AS date_ok
    FROM demo_import_staging
)
SELECT
    source_row,
    CASE WHEN qty_ok THEN BTRIM(raw_quantity)::INTEGER END AS quantity,
    CASE WHEN amount_ok THEN BTRIM(raw_amount)::NUMERIC END AS amount,
    CASE WHEN date_ok THEN raw_order_date::DATE END AS order_date,
    raw_customer_code AS customer_code
FROM checked
ORDER BY source_row;
```

This is a **`SELECT` preview of parsed results**, not yet a filtered `INSERT`. `NULL`s appear for invalid fields, alongside negative numbers violating business rules or numbers overflowing `NUMERIC(12,2)`. Before inserting into the target table, add checks for **precision/scale**, numeric bounds, required fields, and code validity, then insert only rows passing every rule.

Do not assume `pg_input_is_valid(raw_amount, 'numeric')` guarantees every value fits `NUMERIC(12,2)`: that function validates **general `numeric` input syntax**, not the target column's precision and scale limits. This query deliberately separates type parsing from business validation to avoid hiding rounding or precision-overflow risks.

### 12.4. Log Errors Instead of Silently Substituting Numbers

An error log table might look like:

| source_row | column_name | raw_value | error_code | detail |
| ---: | --- | --- | --- | --- |
| 3 | raw_quantity | abc | INVALID_INTEGER | Cannot convert to integer |
| 3 | raw_order_date | 2026-02-30 | INVALID_DATE | Date does not exist |
| 5 | raw_quantity | 2147483648 | OUT_OF_RANGE | Exceeds INTEGER range |
| 6 | raw_amount | 1,234.56 | AMBIGUOUS_SEPARATOR | Group separator convention undefined |
| 7 | raw_quantity | -2 | BUSINESS_RULE | Quantity must be non-negative |

This illustrates **error-tracking data**, not automatic SQL output from the queries above. Teams must design error codes and remediation workflows so operators can fix and re-import bad rows.

### 12.5. Never Turn Errors into 0 with COALESCE

A dangerous pattern in systems with `TRY_CAST`:

```sql
-- SQL Server: treats errors and missing data identically as 0.
SELECT COALESCE(TRY_CAST(raw_amount AS DECIMAL(12, 2)), 0)
FROM import_staging;
```

Inputs `NULL`, `'abc'`, and `'999999999999999999999'` all collapse to `0` in the output. For monetary amounts, reports would record **0** as if a valid zero amount were supplied.

Instead, keep two distinct outputs: **parsed value** (nullable) and **quality status**, or route invalid rows to a rejection table. Only use `COALESCE(..., 0)` when "missing explicitly means 0" is a verified business rule.

## 13. Type Conversion in WHERE, JOIN, and Performance Impacts

Type conversion may yield the right semantics yet **harm index usage**.

For example, assume `orders.customer_id` is an indexed `INTEGER`:

```sql
-- Query may have to transform the column value for every row.
SELECT order_id
FROM orders
WHERE CAST(customer_id AS TEXT) = '42';
```

To look up `customer_id = 42`, it is much better to **bind an `INTEGER` parameter** and compare directly:

```sql
SELECT order_id
FROM orders
WHERE customer_id = 42;
```

Wrapping the column in `CAST` can prevent standard B-tree index usage in many plans unless the DBMS applies a special optimization or an expression index exists. Comparing matching types expresses intent cleanly and avoids per-row column conversion.

### 13.1. Joining Two Columns of Different Types

```sql
-- Conceptual example:
SELECT a.id, b.description
FROM orders AS a
JOIN legacy_orders AS b
    ON CAST(a.order_id AS TEXT) = b.legacy_order_id;
```

This join works when codes align cleanly, yet carries risks:

- One side has `'00042'`, the other has `42`: casting `42` to `TEXT` yields `'42'`, which does not match `'00042'`.
- Casting text to number fails or behaves permissively on non-numeric codes.
- The optimizer may struggle to use an index on the cast column.
- The two systems may have **colliding ID spaces** despite matching numeric formatting.

The long-term fix is **normalizing types during ingestion or schema migration** so join keys share type and meaning, rather than keeping `CAST` in every `JOIN`. When schemas cannot change, enforce controlled conversion, appropriate indexes, and invalid-code handling.

### 13.2. Inspect Plans Rather Than Asserting CAST Is Always Slow

In PostgreSQL:

```sql
EXPLAIN
SELECT order_id
FROM orders
WHERE customer_id = 42;
```

With representative data, `EXPLAIN (ANALYZE, BUFFERS)` shows actual row counts, scan methods, costs, and buffer reads; `ANALYZE` **actually runs the `SELECT`**. A DBMS can sometimes optimize casts or use an expression index; avoid simplistic claims like "every `CAST` in `WHERE` disables indexes." What matters is **comparing the right types in the right places** and measuring real plans.

## 14. Type Conversion and Parameterization in Applications

When parameters arrive from an API or form, separate:

- **Application-boundary validation:** does input match format, size, and business rules?
- **Typed parameter binding:** SQL receives numbers as numeric parameters and dates as temporal parameters via driver APIs.
- **Database constraints:** target tables still enforce `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY`.
- **Error reporting:** preserve raw inputs and actionable messages when invalid.

Java/JDBC example, assuming values were parsed to appropriate types in application code:

```java
String sql = """
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE customer_id = ?
      AND total_amount >= ?
    ORDER BY order_id
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);
    statement.setBigDecimal(2, minimumAmount);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            BigDecimal total = rs.getBigDecimal("total_amount");
            // Process data according to business logic.
        }
    }
}
```

This assumes `Connection connection`, variables `long customerId` and `BigDecimal minimumAmount`, and appropriate JDBC imports. It **needs no `CAST` on columns in `WHERE`** because parameters are bound with matching types. Prepared statements also prevent SQL injection compared to concatenating user input strings into SQL.

When binding `TIMESTAMP`, `DATE`, `UUID`, or array types, check your specific JDBC driver and version mappings. Never assume arbitrary date strings are interpreted identically by drivers across every DBMS.

## 15. Common Pitfalls and Misconceptions

| Misconception / Pitfall | Problem | Fix |
| --- | --- | --- |
| "`CAST` is always safe." | Bad strings and overflows raise errors | Validate input or use supported try-cast mechanisms |
| "Every DBMS has `TRY_CAST`." | PostgreSQL/MySQL/SQLite lack SQL Server's built-in `TRY_CAST` | Choose mechanisms matching your DBMS and version |
| "`TRY_CAST` returning NULL means the field was blank." | NULL can mean parse failure or a NULL source | Store raw input and parse status |
| "`COALESCE(TRY_CAST(...), 0)` fixes all errors." | Invalid data becomes a fake zero | Substitute 0 only per verified business rules, never to hide errors |
| "An all-digits string always casts to INTEGER." | Can overflow 32-bit/64-bit integer ranges | Validate against target type bounds |
| "Regex `YYYY-MM-DD` validates dates." | `'2026-02-30'` matches syntax yet does not exist | Validate calendar dates with a real date parser |
| "MySQL/SQLite will surely error on `'abc'`." | Some systems return 0 or leading numeric prefixes with warnings | Validate explicitly; inspect warnings and versions |
| "`DECIMAL(12,2)` keeps all input digits." | Enforces precision/scale; may round or overflow | Validate scale and value bounds |
| "Code `'000123'` should be converted to INTEGER." | Loses leading zeros and alters identifier meaning | Store codes as text when formatting matters |
| "Casting a timestamp to DATE always gives the same day." | Can depend on session time zone | Specify business time zone explicitly |
| "Empty strings behave like NULL everywhere." | PostgreSQL/MySQL differ from Oracle on many character types | Check target DBMS semantics |
| "Casting to VARCHAR(n) always errors if too long." | Some systems silently truncate | Check string lengths before casting |
| "Casting a column in WHERE never affects indexes." | Can alter access paths and increase scan cost | Bind typed parameters and inspect `EXPLAIN` |
| "`TRY` removes the need for business checks." | `-2` casts cleanly even when quantity must be non-negative | Enforce `CHECK` constraints and domain validation |
| "Commas in `1,234.56` are always thousands separators." | Separator meaning depends on locale | Define source format contracts and parse explicitly |

## 16. Practice Exercises

### Exercise 1 — Basic CAST

In PostgreSQL, convert `'42'` to `INTEGER`, `'12.50'` to `NUMERIC(10,2)`, and `'2026-07-01'` to `DATE`. Then try casting `'abc'` to `INTEGER`. Distinguish a **type conversion error** from a `NULL` source value.

Hint: use `CAST(... AS ...)`; in PostgreSQL you can also use `::`.

### Exercise 2 — Zero, NULL, and Invalid Strings

An input list of quantities contains `'0'`, `NULL`, `''`, `'abc'`, and `'12'`. Design at least three states: `VALID`, `MISSING_OR_BLANK`, `INVALID`. Why does `COALESCE(TRY_CAST(raw AS INTEGER), 0)` lose information? In SQL Server, write a `CASE` combining `NULLIF(TRIM(...), '')` and `TRY_CONVERT`.

### Exercise 3 — Numeric Overflow

Explain why `'2147483648'` consists entirely of digits yet fails casting to PostgreSQL `INTEGER`. Does `BIGINT` handle this value? What happens if an application tries casting a value exceeding `BIGINT`'s range?

### Exercise 4 — Syntactically Valid Date, Invalid Calendar Date

Compare `'2026-07-01'`, `'2026-02-30'`, and `'07/04/2026'`. Which is in ISO format and a real calendar date? Why is checking `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` alone insufficient? Propose date checks using PostgreSQL 16+ and SQL Server `TRY_CONVERT` with an appropriate style.

### Exercise 5 — Preserving Leading Zeros in Codes

`raw_customer_code = '000123'`. If converted to an integer and stored back as text, what is lost? Why is `customer_code TEXT` often better than `INTEGER` even when codes contain only digits? When should a code actually be numeric?

### Exercise 6 — Parsing Currency from CSV

A source contains `'1200.50'`, `'1,200.50'`, `'1200,50'`, `'12x'`, and `'1000000000000.00'`. Define the format contract: decimal mark, grouping separator, decimal places, and range limits. Classify which cases to reject or normalize before writing `NUMERIC(12,2)`; never blindly strip commas without knowing the locale.

### Exercise 7 — Writing SQL for Two DBMSs

Extract an integer from `'abc'` without letting this input error abort the entire query:

1. Write the SQL Server query using `TRY_CAST`.
2. Write the PostgreSQL 16+ query using `pg_input_is_valid` with `CASE`.

Explain how availability differs between the two mechanisms and the limitation of inspecting only `NULL` output.

### Exercise 8 — TRY_CAST and Business Domain Validation

If `TRY_CAST('-5' AS INT)` succeeds in SQL Server, should `quantity = -5` be inserted into an inventory table? Add a `CHECK(quantity >= 0)` constraint or business validation step. Explain why `TRY_CAST` does not replace `CHECK`.

### Exercise 9 — Choosing Types in WHERE

A table has an indexed `customer_id BIGINT` column. Compare `WHERE CAST(customer_id AS TEXT) = '42'` with `WHERE customer_id = ?` binding an integer parameter in JDBC. Why is the second usually better for index usage and semantics? When might casting a column still be required?

### Exercise 10 — Reporting by Day in Vietnam

A column `created_at TIMESTAMPTZ` stores instants. Business logic needs transactions on `2026-07-01` in `Asia/Ho_Chi_Minh`. Write the half-open interval condition and explain why `created_at::DATE = ...` depends on the session time zone. How would boundary computation change in a DST-observing zone?

## 17. Conclusion: Safe Conversion Preserves Meaning and Surfaces Errors

A mechanism-selection strategy can be summarized as:

```text
Are source data types and formats clearly defined?
      |
      +-- No  -> define source contract / store raw / classify errors
      |
      +-- Yes -> choose target type based on business meaning
                      |
                      +-- standard CAST for already-validated data
                      |
                      +-- if inputs may fail:
                          SQL Server -> TRY_CAST / TRY_CONVERT
                          BigQuery   -> SAFE_CAST
                          Oracle     -> DEFAULT ... ON CONVERSION ERROR
                          PostgreSQL -> pg_input_is_valid (16+) / custom handling
                          MySQL      -> pre-validation, warnings, sql_mode
                          SQLite     -> explicit validation (CAST is permissive)
                      |
                      v
             Validate range, precision, format, and time zone
                      |
                      v
             Log error status or write to target table
             with NOT NULL / CHECK / required constraints
```

**`CAST` changes types, not data validity or safety against information loss.** Try-conversion functions handle bad inputs more gracefully, yet a `NULL` result can stem from multiple causes. For monetary amounts, dates/times, identifiers, and external imports, define target types, formats, precision, valid ranges, and error-logging rules before implementation.

Practical rule: **choose mechanisms matching your actual DBMS and version, convert intentionally, enforce both technical and business checks, and never silently turn invalid data into 0 or empty strings**. That makes SQL queries both more resilient in production and faithful to the data semantics your system protects.
