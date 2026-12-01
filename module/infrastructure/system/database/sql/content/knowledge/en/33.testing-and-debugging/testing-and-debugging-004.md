# Covering NULLs, Empty Strings, Negative Numbers, and Boundary Values

An SQL query can work properly on normal data yet fail when encountering **NULLs, empty strings, negative numbers, zero, values near data type limits, or specially formatted inputs**. Sample datasets typically contain only non-empty names, small positive numbers, mid-month dates, and valid keys, allowing boundary bugs to go unnoticed.

This lesson explains how to build a boundary test suite for databases: defining valid domains, building input matrices, verifying NULL, string, numeric, and datetime semantics, and validating constraints, transactions, and behavior across different DBMSs.

Categories to cover:

- **NULL:** missing/unknown values, three-valued logic, aggregates, JOINs, `UNIQUE`, and `CHECK`.
- **Empty strings:** empty strings, whitespace-only strings, tabs, newlines, Unicode, and length limits.
- **Negative numbers and boundary values:** smallest negative, zero, smallest positive, type `MIN`/`MAX`, out-of-range, overflow, scale, and rounding.
- **Dates and times:** supported domain start/end, timestamps right on boundaries, sub-second precision, timezones, and intervals.
- **Integrity:** `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, `DEFAULT`, and triggers.
- **Execution testing:** bind parameters, rollbacks, concurrency, property-based testing, and fuzzing.

This lesson belongs to **Database SQL → Testing and Debugging → Covering NULLs, Empty Strings, Negative Numbers, and Boundary Values**. Main examples use PostgreSQL for illustration; important differences for SQL Server, MySQL, Oracle, and SQLite are noted separately. Run tests against the exact DBMS and version your application uses.

---

## 1. Why Test Boundary Values?

Suppose an application calculates line totals:

```sql
SELECT quantity * unit_price AS line_total
FROM order_items;
```

With `quantity = 2` and `unit_price = 10.00`, the result is `20.00`. But what happens when `quantity` is NULL, `0`, `-2`, when `unit_price` has scale exceeding the `DECIMAL` column, when multiplication overflows the result type, or when the application passes an empty string into a numeric column?

If you only test a typical positive number, none of those rules are verified.

### 1.1. Boundary Value Analysis

A boundary value lies on or immediately adjacent to the edge of a valid domain. For an integer domain from 1 to 100, a basic test set should include:

| Group | Value | Goal |
| --- | ---: | --- |
| Below min | 0 | Must be rejected if domain is 1..100 |
| Min | 1 | Smallest valid value |
| Just above min | 2 | Neighbor check |
| Mid value | 50 | Normal behavior |
| Just below max | 99 | Neighbor check |
| Max | 100 | Largest valid value |
| Above max | 101 | Must be rejected |
| Negative | -1 | Sign check |
| NULL | NULL | Optional/required check |
| Invalid format | abc | Type conversion check |

### 1.2. Business Boundaries vs. Data-Type Boundaries

There are two kinds of limits:

- **Business boundaries:** e.g., age must be 0 to 120, `quantity` must be greater than 0, discount cannot exceed 50%.
- **Technical boundaries:** e.g., `SMALLINT`, `DECIMAL(8,2)`, `VARCHAR(30)`, or DBMS timestamp limits.

A value can be valid for the SQL type while violating business rules. For instance, `quantity = -1` fits inside `INTEGER` yet may be rejected by `CHECK`.

Conversely, a business value can be valid yet unrepresentable by the chosen type—for instance, an amount with more fractional digits than the `DECIMAL` scale permits.

### 1.3. Four Outcomes to Verify

Every boundary test should specify:

1. Is the input accepted or rejected?
2. Is the value stored accurately or converted/rounded?
3. How many rows are affected?
4. Are the transaction and related data in the right state after success or failure?

Merely checking "the query threw no exception" is insufficient. A DBMS can silently coerce data depending on SQL mode or data type.

---

## 2. Creating a Lab Table for Practice

Create an isolated test table in a lab database/schema:

```sql
CREATE TABLE lab_boundary_417 (
    test_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    required_text VARCHAR(20) NOT NULL,
    optional_text VARCHAR(20),
    quantity      INTEGER NOT NULL CHECK (quantity BETWEEN 0 AND 100),
    amount        NUMERIC(8, 2) NOT NULL CHECK (amount >= 0),
    note          TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This table enforces these rules:

- `required_text`: cannot be SQL NULL.
- `optional_text`: allows SQL NULL.
- `quantity`: required, from 0 to 100.
- `amount`: required, non-negative, at most 8 total digits and 2 decimal places.
- `note`: allows NULL and empty strings.
- `created_at`: receives `DEFAULT` if omitted from `INSERT`.

A valid `INSERT`:

```sql
INSERT INTO lab_boundary_417 (
    required_text, optional_text, quantity, amount, note
)
VALUES (
    'valid', NULL, 0, 0.00, ''
);
```

In PostgreSQL, this row is valid: `optional_text` is SQL NULL; `quantity` and `amount` are 0; `note` is an empty string distinct from NULL.

A violating `INSERT`:

```sql
INSERT INTO lab_boundary_417 (
    required_text, optional_text, quantity, amount
)
VALUES (
    'bad', NULL, -1, 10.00
);
```

The statement is rejected by `CHECK` because `quantity` is negative. Never silently coerce invalid input to 0 if the business rule demands rejection.

The DDL above uses PostgreSQL identity and `TIMESTAMPTZ` types. When practicing on another engine, create an equivalent table using that DBMS's types and syntax.

---

## 3. NULL Is Not Empty String, Zero, or DEFAULT

NULL in SQL represents a missing or unknown value per column semantics. It differs from:

| Value | Meaning |
| --- | --- |
| SQL NULL | Null marker |
| Empty string | String of length 0, if the DBMS distinguishes it |
| Single space | String containing one space character |
| 0 | Numeric zero |
| FALSE | Boolean false |
| DEFAULT | Default value supplied by schema or statement |

Never treat these values as interchangeable automatically.

### 3.1. Comparing NULL with IS NULL

Do not write:

```sql
SELECT *
FROM lab_boundary_417
WHERE optional_text = NULL;
```

Comparisons against NULL yield UNKNOWN, not TRUE. Use:

```sql
SELECT *
FROM lab_boundary_417
WHERE optional_text IS NULL;
```

And to find non-NULL values:

```sql
WHERE optional_text IS NOT NULL
```

### 3.2. SQL Uses Three-Valued Logic

An SQL predicate evaluates to TRUE, FALSE, or UNKNOWN.

```sql
SELECT
    NULL = NULL AS equal_null,
    NULL <> 5 AS not_equal_five,
    NULL IS NULL AS is_null;
```

The first two expressions yield UNKNOWN; the last yields TRUE.

In `WHERE`, only rows where the condition evaluates to TRUE are retained. Both FALSE and UNKNOWN are filtered out.

| Expression | Logic Result | Kept by WHERE? |
| --- | --- | --- |
| 5 = 5 | TRUE | Yes |
| 5 = 6 | FALSE | No |
| NULL = 5 | UNKNOWN | No |
| NULL <> 5 | UNKNOWN | No |
| NULL IS NULL | TRUE | Yes |
| NULL IS NOT NULL | FALSE | No |

This is why NULL tests must cover comparisons, `IS NULL`, `IS NOT NULL`, `AND`, `OR`, and `NOT`.

### 3.3. NOT Can Produce Surprising Results

```sql
SELECT *
FROM lab_boundary_417
WHERE NOT (optional_text = 'blocked');
```

If `optional_text` is NULL, the inner expression is UNKNOWN; `NOT UNKNOWN` remains UNKNOWN, so the row is not returned.

If the requirement is "fetch every row except rows whose text equals `'blocked'`, including NULLs," write explicitly:

```sql
WHERE optional_text IS NULL
   OR optional_text <> 'blocked';
```

Never assume `NOT` turns UNKNOWN into TRUE.

### 3.4. NULL in AND and OR

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Example:

```sql
SELECT *
FROM lab_boundary_417
WHERE quantity > 0
  AND optional_text <> 'blocked';
```

If `quantity > 0` is TRUE while `optional_text` is NULL, the overall condition is UNKNOWN and the row is dropped. Whether that is right or wrong depends on business rules; write a test to confirm.

---

## 4. COALESCE, NULLIF, and DEFAULT

### 4.1. COALESCE

`COALESCE(a, b, c)` returns the first non-NULL expression:

```sql
SELECT COALESCE(optional_text, '(not provided)')
FROM lab_boundary_417;
```

`COALESCE` handles NULL, not empty strings, in PostgreSQL, SQL Server, MySQL, and SQLite. If `optional_text` is an empty string, the result remains an empty string.

### 4.2. NULLIF

`NULLIF(a, b)` returns NULL if the two expressions are equal:

```sql
SELECT NULLIF(optional_text, '')
FROM lab_boundary_417;
```

This converts empty strings to NULL on engines that distinguish them. It does not automatically convert whitespace-only strings to NULL.

You can normalize whitespace according to policy:

```sql
NULLIF(TRIM(optional_text), '')
```

However, verify whether `TRIM` strips every character you intend. Tabs, newlines, non-breaking spaces, and Unicode whitespace are not always handled identically to ASCII spaces across all DBMSs.

### 4.3. DEFAULT Is Not the Same as NULL

```sql
INSERT INTO lab_boundary_417 (
    required_text, quantity, amount
)
VALUES ('created', 1, 10.00);
```

The `created_at` column receives its `DEFAULT`. However, if you specify explicitly:

```sql
INSERT INTO lab_boundary_417 (
    required_text, quantity, amount, created_at
)
VALUES ('created', 1, 10.00, NULL);
```

`DEFAULT` is not applied automatically; the statement attempts to write SQL NULL and violates `NOT NULL`.

To request the default explicitly, use the `DEFAULT` keyword in `VALUES` where supported by the DBMS:

```sql
INSERT INTO lab_boundary_417 (
    required_text, quantity, amount, created_at
)
VALUES ('created', 1, 10.00, DEFAULT);
```

### 4.4. Test All Three Cases Separately

For a nullable column, include at least tests for:

1. Omitting the column from `INSERT`.
2. Passing SQL NULL.
3. Passing an empty string (if it is a string column).

These three cases can produce three distinct stored states.

---

## 5. Empty Strings and Whitespace

### 5.1. Empty String

In PostgreSQL:

```sql
SELECT
    '' = '' AS same_empty,
    LENGTH('') AS empty_length,
    '' IS NULL AS empty_is_null;
```

An empty string is distinct from SQL NULL and has length 0.

```sql
SELECT *
FROM lab_boundary_417
WHERE optional_text = '';
```

This finds empty strings, not SQL NULLs.

### 5.2. Whitespace-Only Strings

These values are distinct:

```text
''
' '
'  '
tab
newline
'  text  '
```

A field can be non-empty yet hold no useful content after normalization.

```sql
SELECT
    LENGTH('') AS len_empty,
    LENGTH(' ') AS len_one_space,
    LENGTH('  ') AS len_two_spaces,
    LENGTH(TRIM('  ')) AS len_trimmed;
```

### 5.3. TRIM Does Not Normalize All Whitespace

`TRIM` usually strips leading/trailing ASCII spaces according to DBMS rules. Do not assume it strips tabs, newlines, carriage returns, non-breaking spaces, or Unicode whitespace automatically.

If the business requires normalization, define explicitly:

- Which characters count as whitespace?
- Strip only leading/trailing or also collapse internal whitespace runs?
- Is Unicode normalization (NFC/NFKC) applied?
- Is comparison case-sensitive or case-insensitive?
- Is the raw user input preserved for display?

Perform normalization in a clearly designated layer and test it with Unicode fixtures.

### 5.4. Oracle Treats Empty Strings as NULL

Oracle SQL treats zero-length character strings in character types as NULL. Therefore:

```sql
INSERT INTO some_table (text_col) VALUES ('');
```

does not store a distinct empty string as PostgreSQL does. Comparing `text_col = ''` also does not find empty strings in Oracle; use `IS NULL`.

This is a critical difference when migrating applications between Oracle and engines that distinguish empty strings. If the business must separate "not provided" from "submitted empty string," store an explicit flag/status or distinct representation when persisting to Oracle.

### 5.5. Empty String Comparison Table

| DBMS | Empty String in Character Types |
| --- | --- |
| PostgreSQL | Distinct from NULL; length 0 |
| SQL Server | Distinct from NULL; empty string stored |
| MySQL | Distinct from NULL; empty string stored |
| Oracle | Treated as NULL in SQL character types |
| SQLite | Distinct from NULL; empty text value |

Migration tests must validate empty values before and after DBMS conversion, not just compare row counts.

---

## 6. Testing NULL in Aggregate Functions

Aggregate functions generally ignore SQL NULL arguments, with key differences between `COUNT(*)`, `COUNT(column)`, and other functions.

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(optional_text) AS non_null_text_count,
    COUNT(quantity) AS non_null_quantity_count,
    SUM(quantity) AS quantity_sum,
    AVG(quantity) AS quantity_avg,
    MIN(quantity) AS min_quantity,
    MAX(quantity) AS max_quantity
FROM lab_boundary_417;
```

- `COUNT(*)` counts rows.
- `COUNT(column)` counts non-NULL values.
- `SUM`/`AVG`/`MIN`/`MAX` generally ignore NULL.
- If there are no matching non-NULL values, `SUM`/`AVG`/`MIN`/`MAX` return NULL.

### 6.1. SUM and COALESCE

```sql
SELECT COALESCE(SUM(quantity), 0)
FROM lab_boundary_417
WHERE test_id = -1;
```

No matching rows: `SUM` returns NULL; `COALESCE` turns it into 0.

However, 0 and "no data" are not always equivalent. When a report must tell them apart, return both `COUNT(*)` and `SUM` instead of `COALESCE` alone.

### 6.2. AVG and NULL Data

Suppose `quantity` values are 10, 20, and NULL. `AVG` is 15, not 10, because NULL is excluded from the denominator. If the application treats NULL as 0, write:

```sql
AVG(COALESCE(quantity, 0))
```

These two calculations carry different semantics. This test is essential when computing scores, ratios, or statistics.

### 6.3. COUNT DISTINCT

`COUNT(DISTINCT column)` typically excludes NULL. If a report needs to count "unspecified" as a distinct group, represent that group explicitly rather than assuming aggregates count NULL.

---

## 7. NULL in JOIN, NOT IN, and EXISTS

### 7.1. Outer Join and WHERE Filter

```sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

The `WHERE` filter drops customers without orders because `o.status` is NULL and the comparison evaluates to UNKNOWN. Effectively, the query acts like an inner join for that predicate.

To preserve all customers and join only PAID orders:

```sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

Tests must include a customer with no orders, a customer with a pending order, and a customer with a paid order.

### 7.2. NOT IN with NULL

Suppose a subquery returns 1, 2, NULL:

```sql
SELECT *
FROM accounts a
WHERE a.account_id NOT IN (
    SELECT blocked_id
    FROM blocked_accounts
);
```

Because the list contains NULL, `NOT IN` evaluates to UNKNOWN for non-matching values, causing the query to return no rows unexpectedly.

When the intent is "no matching row exists," use `NOT EXISTS`:

```sql
SELECT *
FROM accounts a
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_accounts b
    WHERE b.blocked_id = a.account_id
);
```

If `account_id` itself can be NULL, specify explicitly whether it should be kept. `NOT EXISTS` does not magically equate NULL to a concrete value.

### 7.3. Null-Safe Comparisons

| DBMS | Null-Safe Comparison Approach |
| --- | --- |
| PostgreSQL | IS NOT DISTINCT FROM and IS DISTINCT FROM |
| SQL Server | IS NULL; IS [NOT] DISTINCT FROM starting SQL Server 2022 |
| MySQL | <=> is null-safe equality |
| Oracle | Explicit conditions or DECODE in certain contexts |
| SQLite | IS/IS NOT; IS handles NULL safely |

PostgreSQL example:

```sql
SELECT
    NULL IS NOT DISTINCT FROM NULL AS same_null,
    NULL IS DISTINCT FROM 0 AS different;
```

Result: TRUE, TRUE.

Do not replace every equality check with null-safe equality. Use it only when business requirements genuinely treat two NULLs as "matching."

---

## 8. NULL in UNIQUE, PRIMARY KEY, and CHECK

### 8.1. PRIMARY KEY

`PRIMARY KEY` implies `NOT NULL` and uniqueness. You cannot insert NULL into a primary key column.

### 8.2. UNIQUE and NULL Differ Across DBMSs

Unique constraints control duplicate values, though NULL handling is not identical across engines:

| DBMS | Common UNIQUE Behavior with NULL |
| --- | --- |
| PostgreSQL | Default allows multiple NULLs; PostgreSQL 15+ supports NULLS NOT DISTINCT in appropriate unique indexes/constraints |
| MySQL | UNIQUE index allows multiple NULLs |
| SQL Server | Single-column UNIQUE index typically allows only one NULL |
| Oracle | UNIQUE allows multiple NULLs; composite keys have specific rules when a component is NULL |
| SQLite | UNIQUE allows multiple NULLs |

This discrepancy can break migrations or permit duplicate data after conversion.

### 8.3. CHECK and NULL

An easily missed rule:

```sql
CHECK (quantity >= 0)
```

If `quantity` is NULL, `quantity >= 0` evaluates to UNKNOWN. In SQL, `CHECK` typically rejects only when the expression evaluates to FALSE; UNKNOWN is not FALSE. Thus this `CHECK` alone does not prevent NULL.

If the column is required, declare both:

```sql
quantity INTEGER NOT NULL CHECK (quantity >= 0)
```

### 8.4. Testing Constraints

| Input | NOT NULL | CHECK quantity >= 0 | Expected If Both Present |
| --- | --- | --- | --- |
| NULL | Violated | UNKNOWN | Rejected by NOT NULL |
| -1 | Valid alone | FALSE | Rejected by CHECK |
| 0 | Valid | TRUE | Accepted |
| 1 | Valid | TRUE | Accepted |
| Type out-of-range | Conversion/overflow error | Does not reach normal CHECK | Rejected |

Test constraints individually and in combination to know where errors originate.

---

## 9. Negative Numbers, Zero, and Integer Domains

### 9.1. Do Not Assume Every Number Must Be Positive

Negative numbers can be valid for account balances, adjustment entries, temperatures, deltas, refund amounts, or variance values.

Negative numbers may be invalid for physical stock quantities, retry counts, ages, reserved seats, or cart item counts.

Rules must come from the domain, not an assumption that "negative numbers are always wrong."

### 9.2. Testing Boundary Points for Quantity

With `CHECK` 0..100:

| Input | Result |
| ---: | --- |
| -1 | Reject |
| 0 | Accept |
| 1 | Accept |
| 99 | Accept |
| 100 | Accept |
| 101 | Reject |
| NULL | Reject if NOT NULL |

SQL testing valid values:

```sql
INSERT INTO lab_boundary_417 (
    required_text, quantity, amount
)
VALUES ('q-min', 0, 0.00);

INSERT INTO lab_boundary_417 (
    required_text, quantity, amount
)
VALUES ('q-max', 100, 1.00);
```

Run tests for -1, 101, and NULL separately in transactions/test cases to verify rejection.

### 9.3. Integer Type Boundaries

Common signed integer ranges:

| Type | Range |
| --- | --- |
| SMALLINT / INT2 | -32,768 to 32,767 |
| INTEGER / INT | -2,147,483,648 to 2,147,483,647 |
| BIGINT / INT8 | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Exact limits depend on DBMS and signed/unsigned attributes. MySQL has `UNSIGNED` integer types; SQL Server has unsigned `TINYINT` 0..255; never copy ranges blindly from one engine to another.

For a `SMALLINT` column, test valid MIN, MIN - 1 (overflow), -1, 0, 1, valid MAX, and MAX + 1 (overflow).

### 9.4. Testing Signed vs. Unsigned

When migrating a MySQL `UNSIGNED` column to PostgreSQL signed integers, the representable range changes. Values above the target signed maximum cannot be stored as-is.

Migration tests must scan for out-of-range values before converting.

---

## 10. DECIMAL/NUMERIC: Precision, Scale, and Rounding

`DECIMAL(p,s)` or `NUMERIC(p,s)` defines:

- `p`: maximum total number of digits.
- `s`: number of digits after the decimal point.
- Maximum integer digits is `p - s`.

Example `NUMERIC(8,2)`:

- Up to 8 total digits.
- 2 decimal places.
- Up to 6 integer digits.
- Largest positive value is `999999.99`.
- Corresponding smallest negative value is `-999999.99`.

### 10.1. NUMERIC(8,2) Test Matrix

| Value | Expected Outcome to Verify |
| --- | --- |
| 0 | Valid |
| -0.01 | Type allows; business CHECK may reject |
| 0.01 | Valid |
| 1.234 | May be rounded per DBMS/type; verify policy |
| 999999.99 | Valid positive boundary |
| -999999.99 | Type negative boundary; CHECK may reject |
| 1000000.00 | Exceeds precision |
| NULL | Rejected by NOT NULL if required |
| abc | Type conversion error |

### 10.2. Excess Scale Is Not Always Rejected

When inserting `1.239` into `NUMERIC(8,2)`, a DBMS may round it to `1.24` rather than rejecting the extra decimal digit. Therefore, tests must verify **the actual persisted value**, not merely that the query succeeded.

PostgreSQL `numeric` rounds to the declared scale upon storage; `numeric` rounding differs from binary floating point. Other DBMSs and SQL modes may differ on rounding, truncation, warnings, or errors.

### 10.3. Arithmetic Overflow

Two individual inputs may be valid while their sum or product overflows the result type:

```sql
SELECT CAST(999999.99 AS NUMERIC(8,2))
     * CAST(999999.99 AS NUMERIC(8,2));
```

Result types are inferred per DBMS rules. Tests must cover intermediate expressions, `CAST`s, and target columns—not only whether raw inputs fit the source column.

### 10.4. Avoid FLOAT for Money

`FLOAT`/`REAL` are approximate binary floating-point numbers. For currency and exact comparisons, prefer `DECIMAL`/`NUMERIC` or integers storing the smallest currency unit (e.g., cents) per design. If floating point is used, test error margins and tolerances explicitly.

---

## 11. Strings: Length Limits, Unicode, and Collations

### 11.1. Testing Column Length Boundaries

For `VARCHAR(20)`, test 0, 1, 19, 20, and 21 characters; strings with emoji or supplementary characters; and strings with combining marks.

Do not assume application string length, Unicode character count, code point count, UTF-16 code unit count, and byte length are the same number.

### 11.2. DBMS Differences

| DBMS | String Notes |
| --- | --- |
| PostgreSQL | VARCHAR(n) limits character count per PostgreSQL rules, not UTF-8 byte count |
| SQL Server | VARCHAR(n) counts bytes; NVARCHAR(n) uses n UTF-16 byte-pairs, supplementary chars can take two pairs |
| MySQL | VARCHAR(n) limits character count; byte capacity depends on character set and row-size limits |
| Oracle | VARCHAR2 can use BYTE or CHAR length semantics per declaration/config |
| SQLite | Declared VARCHAR(n) does not enforce length n like other DBMSs; use CHECK or validation to enforce |

### 11.3. Unicode Testing

Example test set:

```text
ASCII:       hello
Vietnamese:  Tiếng Việt
Combining:   e + combining acute accent
Emoji:       🙂
Whitespace:  tab, newline, non-breaking space
```

Two visually identical strings can have different code point sequences. If comparisons must ignore Unicode representation differences, normalize in a clearly defined layer and test both pre- and post-normalization inputs.

### 11.4. Collations and Comparisons

String comparisons depend on collation:

- Case-sensitive or case-insensitive?
- Accent-sensitive or accent-insensitive?
- Are canonically equivalent Unicode forms treated equally?
- Does trailing whitespace affect equality?
- Does sort order match the business locale?

SQL Server, MySQL, and Oracle provide extensive collation/linguistic comparison options. PostgreSQL supports locale/ICU collations in appropriate configurations. SQLite depends on declared collations or extensions.

Do not write ASCII-only tests if a column stores Vietnamese names, international codes, or Unicode keys.

---

## 12. Dates, Times, and Time Boundaries

Datetime values commonly fail at boundaries: midnight, end of day, end of month, leap day Feb 29, year-end/year-start, DST transitions, sub-second precision, differing timezones, and values near DBMS min/max limits.

### 12.1. Use Half-Open Intervals

Instead of:

```sql
WHERE created_at BETWEEN
    TIMESTAMP '2026-05-01 00:00:00'
    AND TIMESTAMP '2026-05-31 23:59:59.999';
```

prefer a half-open interval:

```sql
WHERE created_at >= TIMESTAMP '2026-05-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-06-01 00:00:00';
```

This avoids depending on millisecond, microsecond, or finer precision and never misses late-day instants.

### 12.2. Testing Leap Days

| Date | Expected |
| --- | --- |
| 2024-02-28 | Valid |
| 2024-02-29 | Valid (leap year) |
| 2024-03-01 | Valid |
| 2025-02-29 | Invalid |
| 2025-03-01 | Valid |

DBMSs may reject or convert invalid dates depending on mode/parsing. Use typed parameters or standard literals, not locale-dependent date strings.

### 12.3. Timezones and DST

A local timestamp may not exist or may occur twice during Daylight Saving Time transitions in certain regions. Test instants before/after DST transitions, timestamps with explicit offsets, the same instant in two different timezones, timezone-aware vs. naive timestamps, and UTC-storage / local-display rules.

PostgreSQL `TIMESTAMP WITH TIME ZONE` normalizes instants and renders in the session timezone; SQL Server provides `datetimeoffset`; MySQL has `TIMESTAMP` and `DATETIME` with different semantics; Oracle provides `TIMESTAMP WITH TIME ZONE` / `LOCAL TIME ZONE`; SQLite has no enforced native timestamp type.

### 12.4. Sub-Second Precision

If a column stores only milliseconds or lower scale, microsecond inputs may be rounded or truncated. Test a timestamp right on the precision boundary and verify the value read back.

---

## 13. DEFAULT, NOT NULL, and Omitted Columns

`INSERT` tests should distinguish:

```sql
-- optional_text omitted
INSERT INTO lab_boundary_417 (required_text, quantity, amount)
VALUES ('A', 1, 1.00);

-- optional_text explicitly assigned SQL NULL
INSERT INTO lab_boundary_417 (
    required_text, optional_text, quantity, amount
)
VALUES ('B', NULL, 1, 1.00);

-- optional_text assigned an empty string
INSERT INTO lab_boundary_417 (
    required_text, optional_text, quantity, amount
)
VALUES ('C', '', 1, 1.00);
```

In PostgreSQL, the three states can be `DEFAULT`, SQL NULL, and empty string. In Oracle, empty strings in character columns are treated as NULL. Other engines generally keep them distinct.

### Testing DEFAULT

```sql
CREATE TABLE lab_defaults_417 (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'NEW',
    retry_count INTEGER NOT NULL DEFAULT 0
);

INSERT INTO lab_defaults_417 (id) VALUES (1);
INSERT INTO lab_defaults_417 (id, status, retry_count)
VALUES (2, DEFAULT, DEFAULT);

SELECT id, status, retry_count
FROM lab_defaults_417
ORDER BY id;
```

Also try passing an explicit NULL to confirm `NOT NULL` is enforced rather than mistakenly expecting `DEFAULT` to replace NULL.

---

## 14. Testing CHECK Constraints and Combined Conditions

```sql
CREATE TABLE lab_discount_417 (
    discount_pct NUMERIC(5,2) NOT NULL,
    CONSTRAINT ck_discount_range
        CHECK (discount_pct BETWEEN 0 AND 100)
);
```

Tests:

| Input | Expected |
| --- | --- |
| NULL | NOT NULL violation |
| -0.01 | CHECK violation |
| 0 | Valid |
| 0.01 | Valid |
| 50 | Valid |
| 100 | Valid |
| 100.01 | CHECK violation |
| Value exceeding precision | Type/overflow error |

### Multi-Column CHECK

```sql
CREATE TABLE lab_date_range_417 (
    starts_at TIMESTAMP NOT NULL,
    ends_at   TIMESTAMP NOT NULL,
    CHECK (ends_at >= starts_at)
);
```

Test equal timestamps, `end` one precision unit after `start`, `end` one precision unit before `start`, one column NULL, and both NULL.

`NOT NULL` must be declared separately because `CHECK` evaluating to UNKNOWN may not reject NULL.

Constraints are a database-level defense, though not every business rule can be expressed as a simple `CHECK`. Cross-row or cross-table rules require unique constraints, foreign keys, triggers, or transactional logic.

---

## 15. Foreign Keys and NULL

A nullable foreign key normally permits NULL: when the FK column is NULL, no parent row needs to match under standard rules.

```sql
CREATE TABLE lab_parent_417 (
    parent_id INTEGER PRIMARY KEY
);

CREATE TABLE lab_child_417 (
    child_id INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES lab_parent_417(parent_id)
);
```

Tests:

1. `parent_id` NULL: accepted if FK is nullable.
2. `parent_id` pointing to existing parent: accepted.
3. `parent_id` pointing to nonexistent parent: rejected.
4. Deleting parent while child references it: behavior follows `ON DELETE`.
5. Updating parent key: behavior follows `ON UPDATE` if supported by DBMS.

If the business requires a parent, also add `NOT NULL`. A foreign key alone does not forbid NULL.

For multi-column composite foreign keys, semantics when one or more components are NULL vary with `MATCH SIMPLE`/`FULL` and DBMS support. Test NULL combinations for each component.

---

## 16. Testing with Transactions and Rollbacks

To test constraints and temporary fixtures safely, run inside a transaction and roll back:

```sql
BEGIN;

INSERT INTO lab_boundary_417 (
    required_text, optional_text, quantity, amount, note
)
VALUES (
    'boundary-test', '', 100, 999999.99, 'temporary'
);

SELECT *
FROM lab_boundary_417
WHERE required_text = 'boundary-test';

ROLLBACK;
```

Test data is not retained after `ROLLBACK` provided all operations stay inside the transaction with no external side effects.

### 16.1. Testing Errors Inside a Transaction

In PostgreSQL, a failing statement puts the transaction into an aborted state until `ROLLBACK` or rolling back to a savepoint. You cannot keep executing normal statements in an aborted transaction without recovering state.

You can isolate individual negative cases with savepoints:

```sql
BEGIN;
SAVEPOINT before_bad_insert;

INSERT INTO lab_boundary_417 (
    required_text, quantity, amount
)
VALUES ('bad', -1, 1.00);

-- After the error, the client must run:
ROLLBACK TO SAVEPOINT before_bad_insert;
ROLLBACK;
```

This requires a client capable of catching/continuing after errors; running the whole script in stop-on-error mode aborts before the rollback commands execute.

### 16.2. Keep Every Test Independent

A failing test must not corrupt state for subsequent tests. Use transactions, savepoints, temporary databases/schemas, or properly cleaned fixtures. Never run destructive tests on production tables.

---

## 17. Writing a Verifiable Test Matrix

| ID | Column | Input | Expected | What to Verify |
| --- | --- | --- | --- | --- |
| T01 | required_text | NULL | Reject | NOT NULL |
| T02 | optional_text | NULL | Accept | IS NULL |
| T03 | optional_text | empty | Accept on engines that distinguish | Empty distinct from NULL |
| T04 | optional_text | whitespace | Per policy | Trim/normalize |
| T05 | quantity | -1 | Reject | CHECK |
| T06 | quantity | 0 | Accept | Valid min |
| T07 | quantity | 100 | Accept | Valid max |
| T08 | quantity | 101 | Reject | Above max |
| T09 | amount | 1.239 | Per rounding policy | Scale |
| T10 | amount | 1000000.00 | Reject | Precision overflow |
| T11 | required_text | 21 chars | Reject/truncate per engine/schema | Length |
| T12 | text | Unicode/emoji | Per contract | Encoding/collation |
| T13 | created_at | period start midnight | Accept | Range inclusive |
| T14 | created_at | next period start midnight | Exclude | Range exclusive |
| T15 | FK | nonexistent key | Reject | Referential integrity |

Each row should define setup/fixture, SQL statement or API call, expected result, expected `SQLSTATE`/vendor error on rejection, expected row count, expected persisted value, and cleanup.

Avoid vague expectations like "runs fine" or "throws error." State the exact expected outcome.

---

## 18. SQLSTATE and Error Verification

When testing rejected boundary inputs, assert the exact error category:

- `NOT NULL` violation.
- `CHECK` violation.
- `UNIQUE` violation.
- `FOREIGN KEY` violation.
- Numeric out of range / overflow.
- String truncation.
- Invalid text representation / conversion.
- Invalid datetime.
- Deadlock / serialization failure.

Do not merely assert "an exception occurred," since a connection error or syntax error would also turn the test green without proving the constraint works.

Common PostgreSQL `SQLSTATE` codes:

| SQLSTATE | Meaning |
| --- | --- |
| 23502 | Not null violation |
| 23503 | Foreign key violation |
| 23505 | Unique violation |
| 23514 | Check violation |
| 22003 | Numeric value out of range |
| 22001 | String data right truncation |
| 22007 | Invalid datetime format |
| 22P02 | Invalid text representation |

Specific error codes and driver exception wrappers vary by DBMS. Cross-database tests should map vendor codes to domain error categories in a test adapter while retaining raw codes for diagnostics.

If a test expects a `CHECK` violation and gets a connection timeout, the test must fail. Accept only the expected `SQLSTATE`/vendor code.

---

## 19. Testing Prepared Statements and Input Type Conversion

Applications often accept inputs as strings and bind them to numeric or date parameters. Test valid numeric strings, empty strings, whitespace, non-numeric text, negative numbers, out-of-range numbers, locale decimal separators, plus signs, leading zeros, and scientific notation if allowed.

### 19.1. Binding the Proper Type

JDBC:

```java
String sql = """
    INSERT INTO lab_boundary_417
        (required_text, quantity, amount)
    VALUES (?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "test");
    ps.setInt(2, 0);
    ps.setBigDecimal(3, new BigDecimal("10.25"));
    ps.executeUpdate();
}
```

For optional NULL:

```java
ps.setNull(2, Types.INTEGER);
```

Use `setNull` with the matching SQL type, or `setObject` per driver/target type. Never bind the string `"NULL"` to represent SQL NULL.

### 19.2. Do Not Rely on Implicit Conversion

If you bind `"abc"` to an `INTEGER` column, the DBMS/driver may raise a conversion error. However, if the application parses `"abc"` into 0 or NULL before binding, the database never sees the original bad input.

Tests should clarify which layer owns validation and verify both API contracts and database constraints.

---

## 20. Property-Based Testing and Fuzzing

Manual boundary testing covers known edge points. Property-based testing complements it by generating many domain inputs and checking invariants.

Example properties:

- Persisted `quantity` is always in `0..100`.
- Persisted `amount` is always non-negative.
- Every SKU has at most one row.
- Repeated `UPSERT` with the same idempotency key creates no extra records.
- For valid inputs, reading back returns values conforming to the rounding policy.
- Rolled-back transactions leave no business changes behind.

### 20.1. Generating Near-Boundary Values

For a domain `[min, max]`, generate:

```text
min - 1
min
min + 1
random valid value
max - 1
max
max + 1
NULL
```

For decimals, add one more digit beyond scale, half-way rounding values, maximum representable precision, and just-over-precision values.

For strings, add lengths `n - 1`, `n`, `n + 1`; empty and whitespace; multi-byte Unicode; quotes, backslashes, delimiters; and control characters if permitted or forbidden.

### 20.2. Fuzzing Inputs Does Not Mean Fuzzing SQL Text

Fuzz **bind parameter values** to uncover type conversion, constraint, Unicode, and boundary bugs. Never concatenate fuzzed strings into raw SQL and execute them arbitrarily against real databases.

Injection tests belong in isolated environments with low-privilege accounts and dedicated test objects.

### 20.3. Fixed Seeds for Reproducibility

When a property-based test discovers a failure, record the seed and minimal counterexample. Non-reproducible random failures make regression debugging painful.

---

## 21. Concurrency Testing for Boundary Values

Boundary conditions can also trigger bugs only under concurrent transactions:

- Two sessions inserting the same unique key simultaneously.
- Two sessions incrementing a counter near `MAX`.
- Two transactions consuming inventory when stock is 1.
- One transaction updating status while another reads NULL.
- Two transactions updating the same version simultaneously.

Inventory invariant example:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BK-01'
  AND quantity > 0;
```

Check affected rows:

- 1 row: decremented successfully.
- 0 rows: SKU does not exist or `quantity` is no longer `> 0`; distinguish separately if the API needs to know why.

If `quantity` must remain non-negative, add `CHECK (quantity >= 0)`. The `UPDATE` predicate and `CHECK` constraint reinforce each other.

### Two-Session Test

1. Initialize `quantity = 1`.
2. Have two sessions simultaneously execute `UPDATE` subtracting 1 with `WHERE quantity > 0`.
3. Commit both.
4. Verify final `quantity` is 0, never negative.
5. Verify only one operation succeeded based on affected row counts.

This test requires two genuinely independent connections, not two sequential statements in one transaction.

---

## 22. Important Differences Across DBMSs

### 22.1. NULL and Empty Strings

| DBMS | Is Empty String Distinct from NULL? |
| --- | --- |
| PostgreSQL | Yes |
| SQL Server | Yes |
| MySQL | Yes |
| Oracle | No, empty strings in character types are treated as NULL |
| SQLite | Yes |

### 22.2. Comparing NULL

| DBMS | Common Syntax |
| --- | --- |
| PostgreSQL | IS NULL, IS DISTINCT FROM, IS NOT DISTINCT FROM |
| SQL Server | IS NULL; IS [NOT] DISTINCT FROM starting SQL Server 2022 |
| MySQL | IS NULL, <=> |
| Oracle | IS NULL; explicit conditions / DECODE where appropriate |
| SQLite | IS NULL, IS, IS NOT |

Never use `= NULL` in portable SQL.

### 22.3. UNIQUE with NULL

Engines differ on how many NULLs are allowed in a unique key. If a migration requires identical semantics, you may need filtered/partial unique indexes, expression indexes, `NULLS NOT DISTINCT`, or DBMS-specific data rules.

### 22.4. Numeric Types and Ranges

- MySQL provides `UNSIGNED` for several integer types.
- SQL Server has unsigned `TINYINT`.
- PostgreSQL `SMALLINT`/`INTEGER`/`BIGINT` are signed.
- Oracle commonly uses `NUMBER` with precision/scale.
- SQLite uses dynamic typing; `STRICT` tables and `CHECK` tighten enforcement without matching fixed numeric types of other engines.

### 22.5. String Lengths

- PostgreSQL `VARCHAR(n)` limits characters.
- SQL Server `VARCHAR` counts bytes; `NVARCHAR` uses UTF-16 byte-pairs.
- MySQL `VARCHAR(n)` limits characters, while storage depends on charset.
- Oracle `VARCHAR2` has `BYTE`/`CHAR` semantics.
- SQLite does not enforce `VARCHAR(n)` by default.

When switching DBMSs, test with realistic data—especially accented Vietnamese text and emoji.

---

## 23. Migration and Regression Testing

A schema change can turn previously valid boundary data into failures: shrinking `VARCHAR(100)` to `VARCHAR(50)`, changing nullable to `NOT NULL`, changing `DECIMAL(12,4)` to `DECIMAL(10,2)`, adding `CHECK`, changing collations, migrating Oracle to PostgreSQL, or migrating SQLite to a more strictly typed DBMS.

### Migration Checklist

1. Count existing NULLs.
2. Count empty strings and whitespace-only strings.
3. Find negative numbers and values outside the new range.
4. Find strings longer than the target limit.
5. Find decimals with scale exceeding the new limit.
6. Check for invalid or out-of-range datetime values.
7. Find duplicates under new unique keys.
8. Find orphan rows under new foreign keys.
9. Define data cleanup/conversion rules and log affected row counts.
10. Test rollback and recovery in staging.

PostgreSQL example finding out-of-range quantities:

```sql
SELECT COUNT(*) AS invalid_rows
FROM inventory
WHERE quantity IS NULL
   OR quantity < 0
   OR quantity > 100;
```

Finding empty/whitespace strings:

```sql
SELECT COUNT(*) AS blank_rows
FROM customers
WHERE name IS NULL
   OR BTRIM(name) = '';
```

`BTRIM` in this PostgreSQL example does not cover every Unicode whitespace character. If trimming rules are broader, normalize against a single explicit definition.

---

## 24. Common Pitfalls When Testing Boundary Values

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Testing only normal values | Misses NULL/overflow/empty bugs | Build min/max and invalid boundary matrix |
| Using = NULL | Never finds NULL rows | Use IS NULL |
| Treating empty string as NULL on every DBMS | Breaks on migration | Account for Oracle difference |
| Using COALESCE to mask every NULL | Loses distinction between "missing" and 0/empty | Define semantics first |
| Assuming CHECK blocks NULL | NULL makes CHECK UNKNOWN | Pair with NOT NULL |
| Using NOT IN with subquery containing NULL | Returns empty result unexpectedly | Use NOT EXISTS or filter NULL intentionally |
| Using COUNT(*) instead of COUNT(col) | Counts rows with NULL values | Pick aggregate matching goal |
| Assuming TRIM strips all whitespace | Tabs/Unicode spaces remain | Define characters to normalize |
| Testing string length in bytes on char-counted engine | Wrong VARCHAR limit | Account for charset and length semantics |
| Testing only decimals that fit the column | Misses rounding/overflow in calculations | Test scale, precision, and intermediate results |
| Using FLOAT for money | Floating-point inaccuracy | DECIMAL/NUMERIC or integer minor units |
| Using BETWEEN up to 23:59:59.999 | Misses higher-precision timestamps | Half-open intervals |
| Relying on locale date parsing | Session-dependent behavior | Typed parameters / ISO format |
| Catching any SQLException as PASS | Masks syntax/connection errors | Assert exact SQLSTATE/vendor code |
| Failing tests without rollback | Pollutes state for later tests | Transactions/savepoints/fixtures |
| Testing only one connection | Misses race conditions | Multi-session tests |
| Not reading back persisted data | Misses truncation/rounding | Assert persisted values |
| Testing Oracle empty string like PostgreSQL | Wrong semantics | Test NULL mapping on migration |
| Assuming SQLite VARCHAR(n) enforces length | Long strings still get stored | CHECK or application validation |
| Assuming unique NULL behaves identically everywhere | Migration rejects/allows different rows | Test unique keys with NULL on target engine |

---

## 25. Sample Application Test Cases

Write each test case like a contract.

Valid test:

```text
Name: quantity at minimum value
Given:
  inventory row does not exist yet
When:
  insert sku = "BK-01", quantity = 0
Then:
  statement succeeds
  exactly 1 row written
  reading back quantity returns 0
  no duplicate rows exist
```

Rejection test:

```text
Name: negative quantity
Given:
  schema has NOT NULL and CHECK quantity >= 0
When:
  insert quantity = -1
Then:
  database rejects
  error is a CHECK violation
  zero rows written
  transaction rolled back / recovered cleanly
```

NULL test:

```text
Name: optional_text is SQL NULL
Given:
  optional_text is nullable
When:
  bind SQL NULL
Then:
  insert succeeds
  SELECT ... IS NULL finds the row
  SELECT ... = '' does not find the row in PostgreSQL
```

Empty string test:

```text
Name: optional_text is empty string
Given:
  DBMS distinguishes empty string from NULL
When:
  bind string ""
Then:
  insert succeeds
  LENGTH = 0 per appropriate function
  IS NULL is false
```

On Oracle, the final test has different expected behavior: character-type empty strings are treated as NULL.

---

## 26. Practice Exercises

### Exercise 1. NULL vs. Empty

In PostgreSQL, distinguish NULL, an empty string, a single space, and 0. Write conditions to query each for string and numeric columns.

### Exercise 2. Three-Valued Logic

Predict the results of `NULL = 5`, `NULL <> 5`, `NULL IS NULL`, and `NOT (NULL = 5)`. Which expression retains rows in `WHERE`?

### Exercise 3. NOT IN

A subquery returns `1, 2, NULL`. Why might `x NOT IN (subquery)` fail to return non-matching `x` values? Rewrite it using `NOT EXISTS`.

### Exercise 4. COALESCE

If a text column holds an empty string, what does `COALESCE(text_col, 'N/A')` return in PostgreSQL? What expression converts empty strings to NULL as well?

### Exercise 5. Oracle Empty String

Why can't an empty string in Oracle be checked as a separate value like in PostgreSQL? What extra information must be stored if the business distinguishes empty from missing?

### Exercise 6. COUNT

A table has 5 rows, where `amount` has 2 NULLs. Compare `COUNT(*)`, `COUNT(amount)`, and `COUNT(DISTINCT amount)`.

### Exercise 7. CHECK and NULL

Why doesn't `CHECK (quantity >= 0)` replace `NOT NULL`? Write the column definition for a required, non-negative `quantity`.

### Exercise 8. UNIQUE NULL

State the key difference among default PostgreSQL, MySQL, and SQL Server when creating `UNIQUE` on a nullable column. Why must migrations re-test this?

### Exercise 9. Integer Boundaries

For signed `SMALLINT`, state `MIN`/`MAX` and two out-of-range values to test.

### Exercise 10. Domain-Driven Negative Numbers

A `balance` column allows negative numbers, while an `item_count` column does not. How should their `CHECK` constraints differ?

### Exercise 11. DECIMAL(8,2)

State the maximum integer digits and largest positive value. What tests are needed for scale and overflow?

### Exercise 12. Rounding

A `DECIMAL(8,2)` column receives `1.239`. Why must you read back the stored value instead of only asserting the `INSERT` succeeded?

### Exercise 13. Long Strings

For `VARCHAR(20)`, design tests for lengths 19, 20, 21, and an emoji string. Why can results differ across DBMSs?

### Exercise 14. Whitespace

Why doesn't `TRIM('  ')` prove that tabs and non-breaking spaces are also stripped? Describe how to define normalization.

### Exercise 15. Date Range

Write a condition selecting all timestamps in May 2026 using a half-open interval. Why should you avoid `23:59:59.999`?

### Exercise 16. Leap Days

In 2024 and 2025, is Feb 29 valid? Describe tests for date parsing.

### Exercise 17. DEFAULT and NULL

What is the difference between omitting a column from `INSERT`, specifying `NULL`, and specifying `DEFAULT`?

### Exercise 18. Nullable Foreign Key

A `child.parent_id` column is nullable and has a `FOREIGN KEY`. When `parent_id` is NULL, must a matching parent row exist? What should be added if the business requires a parent?

### Exercise 19. Outer Join

Why does placing `right_table.status = 'PAID'` in `WHERE` drop left-side rows without matching right-side rows? How do you fix it?

### Exercise 20. Binding NULL via JDBC

Write how to bind SQL NULL for an `INTEGER` column with `PreparedStatement`. Why should you never bind `"NULL"`?

### Exercise 21. SQLSTATE

A test expects a `CHECK` violation but gets a connection timeout. Why must you not treat any exception as a passing test?

### Exercise 22. Transaction Testing

Describe how to use transactions/rollbacks to run `INSERT` tests without leaving fixtures behind. What must you watch out for in PostgreSQL after a statement errors?

### Exercise 23. Inventory Concurrency

`quantity` is currently 1. Two sessions simultaneously run `UPDATE quantity = quantity - 1 WHERE quantity > 0`. What is the correct expected outcome?

### Exercise 24. Migrating Oracle to PostgreSQL

An Oracle column contains empty strings. After migrating to PostgreSQL, why might semantics change? Which data must be inventoried?

### Exercise 25. Designing a Matrix

Design a test matrix for `discount_pct NUMERIC(5,2) NOT NULL CHECK (discount_pct BETWEEN 0 AND 100)` covering NULL, negative, 0, 0.01, 100, 100.01, excess scale, and overflow.

---

## 27. Solution Hints

### Exercise 1

In PostgreSQL:

- SQL NULL: `col IS NULL`.
- Empty: `col = ''`.
- Single space: `col = ' '`.
- Zero: `number_col = 0`.

Values of different types must not be compared directly as if they share the same type.

### Exercise 2

- `NULL = 5`: UNKNOWN.
- `NULL <> 5`: UNKNOWN.
- `NULL IS NULL`: TRUE.
- `NOT (NULL = 5)`: UNKNOWN.

Only TRUE expressions retain rows in `WHERE`; `IS NULL` retains rows.

### Exercise 3

NULL in the list turns `NOT IN` into UNKNOWN for non-matching values. Use:

```sql
SELECT a.*
FROM accounts a
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_accounts b
    WHERE b.blocked_id = a.account_id
);
```

If `account_id` is nullable, specify its behavior explicitly.

### Exercise 4

In PostgreSQL, `COALESCE` returns the empty string because empty differs from NULL. Use:

```sql
COALESCE(NULLIF(text_col, ''), 'N/A')
```

if both NULL and empty should become `'N/A'`.

### Exercise 5

Oracle treats zero-length character strings as NULL in SQL. If you must separate empty from missing, store an extra flag like `was_provided`, source state, or a distinct normalized representation before writing.

### Exercise 6

- `COUNT(*)` = 5.
- `COUNT(amount)` = 3.
- `COUNT(DISTINCT amount)` depends on the number of distinct non-NULL values; NULL is excluded.

### Exercise 7

`CHECK(quantity >= 0)` with NULL evaluates to UNKNOWN, and `CHECK` normally does not reject UNKNOWN. Use:

```sql
quantity INTEGER NOT NULL CHECK (quantity >= 0)
```

### Exercise 8

Default PostgreSQL and MySQL allow multiple NULLs in a unique key; a single-column SQL Server unique index normally permits only one NULL. PostgreSQL 15+ adds `NULLS NOT DISTINCT` to alter semantics. Migrations must validate data and target indexes.

### Exercise 9

Signed `SMALLINT`: -32,768 to 32,767. Test -32,769 and 32,768 to verify overflow.

### Exercise 10

Balance:

```sql
balance NUMERIC(12,2) NOT NULL
```

Item count:

```sql
item_count INTEGER NOT NULL CHECK (item_count >= 0)
```

If `balance` has business bounds, add a matching `CHECK`.

### Exercise 11

`NUMERIC(8,2)` allows up to 6 integer digits; max positive value `999999.99`. Test `1.239`, maximum value, above max, negative values, NULL, and intermediate calculation results.

### Exercise 12

The DBMS may round or adjust scale when storing. A successful `INSERT` does not prove `1.239` was saved literally; read it back and compare against your rounding policy.

### Exercise 13

Test 19, 20, and 21 characters plus emoji. PostgreSQL counts characters by its rules; SQL Server `VARCHAR` counts bytes and `NVARCHAR` uses byte-pairs; MySQL/Oracle depend on charset/length semantics; SQLite does not enforce `VARCHAR(n)` by default.

### Exercise 14

Default `TRIM` does not necessarily strip tabs, newlines, or Unicode whitespace. Specify exact code points to strip, leading/trailing vs. full string, and Unicode normalization; apply the same rules in both application and tests.

### Exercise 15

```sql
WHERE created_at >= TIMESTAMP '2026-05-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-06-01 00:00:00'
```

Half-open intervals avoid depending on fractional-second precision and cover every timestamp in the month.

### Exercise 16

2024 is a leap year so Feb 29 is valid; 2025 is not a leap year so it is invalid. Test typed date inputs / ISO dates and assert the exact error without relying on locale.

### Exercise 17

- Omit column: DBMS applies `DEFAULT` if defined.
- Pass `NULL`: attempts to store SQL NULL; `NOT NULL` rejects it.
- Pass `DEFAULT`: explicitly requests the default value where syntax permits.

### Exercise 18

A nullable FK allows NULL without requiring a parent row. If the business requires a parent, add `NOT NULL`.

### Exercise 19

`WHERE` on right-table columns drops NULL-extended rows because the condition evaluates to UNKNOWN. Move the condition into `ON` to preserve left-side rows:

```sql
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
```

### Exercise 20

```java
ps.setNull(2, Types.INTEGER);
```

The string `"NULL"` is four text characters, not SQL NULL.

### Exercise 21

A connection timeout does not prove the `CHECK` constraint works. Tests must assert the expected `SQLSTATE`/vendor code; connection errors must fail the test.

### Exercise 22

Start a transaction, run `INSERT` and verification `SELECT`, then `ROLLBACK`. In PostgreSQL, after a statement errors, the transaction enters an aborted state; use `ROLLBACK` or `ROLLBACK TO SAVEPOINT` before continuing.

### Exercise 23

Only one session should decrement `quantity` from 1 to 0; the other updates 0 rows because `quantity > 0` no longer holds. The final value is non-negative. Verify affected row counts and `CHECK`.

### Exercise 24

Oracle treats empty strings as NULL, whereas PostgreSQL keeps them distinct. Inventory NULL, empty, and whitespace values based on how source data may represent them, then define migration mappings.

### Exercise 25

| Input | Expected |
| --- | --- |
| NULL | Rejected by NOT NULL |
| -0.01 | Rejected by CHECK |
| 0 | Accept |
| 0.01 | Accept |
| 100 | Accept |
| 100.01 | Rejected by CHECK |
| 1.239 | Verify rounding to scale 2 per DBMS |
| Value exceeding NUMERIC(5,2) precision | Reject/overflow |

`NUMERIC(5,2)` allows at most 3 integer digits; maximum positive type value is `999.99`. `CHECK` enforces the narrower business domain of `0..100`.

---

## 28. Pre-Release Testing Checklist

For every critical column, verify:

- [ ] Is NULL allowed? If so, what does it mean?
- [ ] Is an empty string distinct from NULL on the target DBMS?
- [ ] Are whitespace-only strings preserved, trimmed, or rejected?
- [ ] Is length measured in characters, bytes, or byte-pairs?
- [ ] Have Unicode and collations been tested?
- [ ] Are negative numbers valid in the domain?
- [ ] Is zero a valid value or does it carry special meaning?
- [ ] Have type min/max and business min/max been tested?
- [ ] Have decimal rounding, scale, and overflow been verified?
- [ ] Can intermediate calculations overflow?
- [ ] Have leap days, interval start/end, timezones, and precision been tested?
- [ ] Do `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` work properly?
- [ ] Has `DEFAULT` vs. explicit `NULL` been tested?
- [ ] Do aggregates, JOINs, `NOT IN`, and NULL logic have expected results?
- [ ] Are errors asserted via exact `SQLSTATE`/vendor codes?
- [ ] Do test rollbacks and cleanup leave no leftover data?
- [ ] Is concurrency tested across multiple connections?
- [ ] Do migrations have dedicated tests for DBMS differences?
- [ ] Are values bound with proper types without relying on implicit conversion?
- [ ] Do read-back values match stored policy?

## 29. Conclusion

Boundary value testing is testing the **data contract** between the application and the database. A solid test suite verifies accepted inputs, rejected inputs, actual persisted values, emitted errors, and post-error transaction state.

Key principles to remember:

1. **NULL differs from 0, empty string, and DEFAULT.** SQL uses three-valued logic; use `IS NULL` and test `AND`/`OR`/`NOT`.
2. **Empty strings depend on the DBMS.** Oracle treats character empty strings as NULL; PostgreSQL, SQL Server, MySQL, and SQLite keep them distinct.
3. **Negative numbers and zero follow business rules.** Never assume all negatives are invalid; add appropriate `CHECK` constraints and test min/max.
4. **DECIMAL requires testing precision, scale, and rounding.** Intermediate arithmetic can also overflow.
5. **Strings require testing length, Unicode, whitespace, and collations.** Length units vary across DBMSs.
6. **Dates and times require testing half-open intervals, leap days, timezones, and precision.**
7. **CHECK does not replace NOT NULL.** UNKNOWN is not FALSE; unique NULL semantics vary by engine.
8. **Assert exact errors and read-back data.** Any arbitrary exception does not prove constraints are enforced.
9. **Use transactions/rollbacks and multiple sessions.** Test atomicity, cleanup, and race conditions.
10. **Verify on the target DBMS/version.** Do not assume one dialect's semantics carry over intact during migrations.

Start from each column's domain, pick boundary-adjacent points, and document exact expected outcomes. Only when every test checks persisted values, errors, row counts, and transaction state can your test suite catch bugs that appear solely in real-world data.
