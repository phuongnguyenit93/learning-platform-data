# Explicit Type Conversion, Implicit Coercion, and Data Loss

> **Chapter:** Data Types · **Module:** `DATABASE_FUNDAMENTALS`  
> **Context:** Learn safe data conversion across a DBMS—from input handling and SQL queries to API integrations, transactions, and data warehouses. SQL examples use **PostgreSQL**; conversion rules vary across DBMS engines.

A `quantity` column is declared `INTEGER`, yet an application sends the string `"2"`. A system receives order code `"000123"` and converts it to the number `123`. A UI stores `12.50` as a binary float and slight discrepancies appear after multiple calculations. A timestamp `09:00` is misinterpreted in the wrong time zone and shifts to `02:00`. All four involve **type conversion**, each carrying distinct risks and remedies.

In database design, the question does not stop at *"can the DBMS convert it?"* You must ask *"after conversion, does the value still preserve its business semantics, precision, original information, and constraints?"*

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **explicit conversion (cast)**, **implicit conversion (coercion)**, and **assignment coercion**.
2. Use `CAST(... AS ...)` and PostgreSQL `::` syntax, recognizing invalid conversions.
3. Explain why conversions can **round, truncate, overflow, alter representation, lose time zones, or lose precision**.
4. Identify the consequences of type conversion on addition, division, comparisons, `JOIN`s, indexes, `NULL`, and three-valued logic.
5. Design data validation pipelines prior to casting from APIs, CSV files, and external systems.
6. Apply safe conversion principles during schema changes and data warehouse ingestion.
7. Choose faithful representations for identifiers, money, quantities, and instants instead of letting systems guess.

## 2. Source Type, Target Type, and Business Semantics

Every type conversion involves at least three factors:

- **Source value:** e.g., `"000123"`.
- **Source and target types:** from `TEXT` to `INTEGER`.
- **Semantics to preserve:** is `"000123"` a customer code or a quantity?

If the source is a **customer code**, `CAST('000123' AS INTEGER)` runs cleanly yet strips leading zeros. If the source is a **six-digit quantity**, converting to an integer makes sense. Thus, **syntactically valid does not mean semantically correct**.

| Field | Raw Input | Suitable Type | Rationale |
|---|---|---|---|
| `customer_code` | `"000123"` | `TEXT` | Code must keep exact formatting and leading zeros. |
| `quantity` | `"2"` from form | `INTEGER` after validation | Count used in multiplication/addition and must be > 0. |
| `unit_price_vnd` | `"250000"` | `NUMERIC(14,0)` or integer VND | Money needs exact representation and rounding rules. |
| `discount_rate` | `"0.1250"` | `NUMERIC(5,4)` | Ratio needs defined precision, domain 0 to 1. |
| `placed_at` | `"2026-12-15T09:30:00+07:00"` | `TIMESTAMPTZ` | Absolute instant; input carries explicit offset. |
| `birth_date` | `"1997-06-15"` | `DATE` | Calendar date; no instant or time zone needed. |
| `phone` | `"+84901234567"` | `TEXT` | Contact identifier, never used for arithmetic. |

A data type defines **representational capability**, whereas business rules dictate **accepted values**. For instance, `INTEGER` allows negative numbers, while an order line `quantity` needs `CHECK (quantity > 0)`. During conversion, both layers of validation matter.

## 3. Three Conversion Mechanisms to Distinguish

### 3.1. Explicit Conversion: Developer-Requested

Explicit conversion occurs when the SQL statement names the target type. In PostgreSQL, the two common forms are `CAST` (standard SQL) and `::` (PostgreSQL shorthand):

```sql
SELECT CAST('42' AS INTEGER) AS quantity_a,
       '42'::INTEGER AS quantity_b;

SELECT CAST('12.50' AS NUMERIC(8,2)) AS exact_amount;

SELECT CAST('2026-12-15' AS DATE) AS order_date;

SELECT 'false'::BOOLEAN AS enabled;
```

`CAST('42' AS INTEGER)` and `'42'::INTEGER` are equivalent here. `CAST` is more portable across DBMS engines; `::` is concise but PostgreSQL-specific.

**Explicit casts are not automatically safe.** They only signal that the author requested the conversion. For example:

```sql
SELECT '000123'::INTEGER AS customer_code_as_integer;
-- Result: 123; three leading zeros are lost.
```

A customer code column should remain `TEXT` even though the cast raises no error.

### 3.2. Implicit Conversion: DBMS-Inferred

The DBMS must resolve types when evaluating operators, comparisons, or function calls. It may **select an allowed implicit conversion in that context**, such as combining two compatible numeric types.

```sql
SELECT 10 + 2.5 AS total;
-- Result: 12.5 (integer expression combined with decimal literal).

SELECT pg_typeof(10 + 2.5) AS resolved_type;
-- In PostgreSQL: numeric.

SELECT 1 + '2' AS total_from_unknown_literal;
-- In PostgreSQL: 3; untyped literal '2' has not been fixed as TEXT,
-- so it can be resolved to match the addition operator.
```

Common pitfall: an **untyped SQL literal** like `'2'` behaves differently from a **column declared `TEXT`** or an application parameter bound as `TEXT`:

```sql
SELECT 1 + '2'::TEXT;
-- INTENTIONAL ERROR: PostgreSQL has no INTEGER + TEXT addition operator.
```

Therefore, never conclude "PostgreSQL auto-converts every string to a number" from `1 + '2'`. Operator resolution, function selection, and implicit casts depend on **DBMS, argument types, and expression context**.

### 3.3. Assignment Coercion

Another conversion occurs when storing a value into a column of a declared target type:

```sql
CREATE TEMP TABLE demo_assignment (
    quantity INTEGER NOT NULL
);

INSERT INTO demo_assignment(quantity) VALUES (1.6);

SELECT quantity FROM demo_assignment;
-- PostgreSQL stores INTEGER 2 (NUMERIC value is rounded on assignment).
```

If business rules forbid fractional quantities, storing `2` is **not correct handling**. The application must catch and reject `1.6` **before** assignment converts it to `INTEGER`.

Three mechanisms to remember in this lesson:

| Mechanism | Who Chooses Target Type? | Example | What to Control |
|---|---|---|---|
| **Explicit cast** | SQL author | `CAST(raw_value AS INTEGER)` | Silent data loss despite valid syntax. |
| **Implicit cast** | DBMS, from operator/expression | `10 + 2.5` | Type-resolution rules differ across DBMSs. |
| **Assignment cast** | Column/target type | Writing `1.6` into `INTEGER` | DBMS may round or error. |

**Note:** not every pair of types allows implicit or assignment casts; some require explicit casts, and some cannot be cast directly at all.

## 4. Tracing Conversions from API to Database

In a sales app, values cross multiple boundaries:

```mermaid
flowchart LR
    A["HTTP/CSV<br/>raw input strings"] --> B["Validate format and semantics"]
    B -->|Valid| C["Explicit conversion<br/>in app/SQL"]
    B -->|Out of domain| X["Return error with reason"]
    C --> D[("Database<br/>typed columns + constraints")]
    D --> E["SQL / API output"]
    E --> F["App or data warehouse<br/>with its own target types"]
```

Suppose an API receives:

```json
{
  "customerCode": "000123",
  "quantity": "2",
  "unitPriceVnd": "250000",
  "orderedAt": "2026-12-15T09:30:00+07:00"
}
```

A sound processing flow is:

1. Keep `customerCode` as a **string**; validate length and identifier format.
2. Validate `quantity` is formatted as a **positive integer**; parse into an integer type of suitable range.
3. Validate `unitPriceVnd` is a **non-negative whole VND amount** per the data contract; use an exact numeric representation.
4. Parse `orderedAt` as an instant with a valid offset; never guess missing time zones.
5. Pass validated values as **properly typed query parameters**, keeping database constraints as the last line of defense.

Type conversion and **domain validation** are two distinct logical steps. `'0'::INTEGER` succeeds as a conversion, yet `quantity = 0` may still violate business rules.

## 5. Data Loss Type 1: Precision Changes and Rounding

### 5.1. Converting Decimals to Integers

```sql
SELECT
    CAST(12.7 AS INTEGER) AS rounded_positive,
    CAST(-12.7 AS INTEGER) AS rounded_negative;
-- PostgreSQL: 13 and -13 when casting NUMERIC to INTEGER.
```

PostgreSQL rounds when casting `NUMERIC` decimals to integers here. Never build business logic assuming "casting decimals to integers always truncates"; different languages and DBMSs follow different rules.

When the true goal is **truncating fractional parts toward zero**, use an explicitly named function:

```sql
SELECT trunc(12.7::NUMERIC)  AS truncated_positive,
       trunc(-12.7::NUMERIC) AS truncated_negative;
-- Results: 12 and -12.
```

For rounding down or up, look at `floor` and `ceil`. For money and taxes, rounding policies must come from business requirements, not accidental cast defaults.

### 5.2. Changing Decimal Precision/Scale

In `NUMERIC(p,s)`, `p` is total significant digits and `s` is digits after the decimal point within the declared bounds.

```sql
SELECT
    CAST(123.456 AS NUMERIC(6,2)) AS price_rounded,
    CAST(123.456 AS NUMERIC(6,3)) AS price_preserved;
-- Results: 123.46 and 123.456, respectively.
```

Shrinking scale from 3 to 2 **rounds** the data. Widening scale back from 2 to 3 cannot recover lost digits: `123.46` does not reveal whether the original was `123.455`, `123.456`, or another value rounded to the same number.

Integer-part bounds matter too:

```sql
SELECT CAST(1234.56 AS NUMERIC(5,2));
-- INTENTIONAL ERROR: NUMERIC(5,2) allows at most three
-- integer digits and cannot hold 1234.56.
```

**Precision overflow errors** differ from **precision loss due to scale rounding**. Write tests for both.

### 5.3. Floating-Point Numbers and Currency

`REAL` and `DOUBLE PRECISION` are **approximate** binary floating-point types. Many decimal fractions like 0.1 cannot be represented exactly in finitely many binary bits.

```sql
SELECT
    (0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION)
        = 0.3::DOUBLE PRECISION AS float_equal,
    (0.1::NUMERIC + 0.2::NUMERIC)
        = 0.3::NUMERIC AS numeric_equal;
-- Standard PostgreSQL: float_equal = false, numeric_equal = true.
```

Arithmetic on approximate floats can drift from ideal decimal results after repeated steps or fail exact equality checks. For prices, exchange rates, or reconcilable tax amounts, consider **`NUMERIC`/`DECIMAL`** or integer minor currency units alongside clear rounding rules.

That does not make `DOUBLE PRECISION` "wrong" everywhere: it is the natural choice for sensor readings or numerical math permitting bounded tolerances.

### 5.4. Large Integers Cast to Floats

64-bit integers can exceed the range over which `DOUBLE PRECISION` represents **every consecutive integer accurately**. For example:

```sql
SELECT
    9007199254740993::BIGINT AS original_id,
    (9007199254740993::BIGINT)
        ::DOUBLE PRECISION::BIGINT AS id_after_round_trip;
-- original_id = 9007199254740993
-- id_after_round_trip = 9007199254740992
```

This conversion **succeeds without error yet does not round-trip accurately**. For IDs, massive financial totals, or exact counters, avoid passing through imprecise floating-point types.

A similar risk hits when sending `BIGINT` in JSON parsed as JavaScript `Number`: integers above `2^53 - 1` lose precision. Where needed, API contracts should encode large IDs as **strings**.

## 6. Data Loss Type 2: Truncating Text and Identifiers

### 6.1. Digit-Only Codes Are Not Quantities

```sql
SELECT
    '000123'::INTEGER AS numeric_value,
    ('000123'::INTEGER)::TEXT AS round_trip_text;
-- Results: 123 and '123'.
```

Mathematically, 000123 and 123 have the same numeric value. In a sales system, however, customer codes `000123` and `123` can represent distinct identifier rules. Once cast to a number, **length and leading zeros are unrecoverable**.

Phone numbers, postal codes, SKUs, account numbers, tracking codes, and external transaction IDs generally belong in **string types**. Never pick a numeric type just because a value consists of digits.

### 6.2. Casting Strings to Length-Limited Types

In PostgreSQL, an **explicit cast** to `VARCHAR(n)` can **silently truncate** excess characters:

```sql
SELECT CAST('ABCDEFG' AS VARCHAR(4)) AS truncated_code;
-- Result: 'ABCD' ('EFG' is lost).
```

By contrast, inserting an oversized string into a `VARCHAR(4)` column normally **raises an error** (barring type rules such as excess characters being trailing spaces). Both behaviors differ because the **conversion context differs**.

```sql
CREATE TEMP TABLE demo_codes (code VARCHAR(4));

INSERT INTO demo_codes(code) VALUES ('ABCDEFG');
-- INTENTIONAL ERROR: exceeds column length.

INSERT INTO demo_codes(code)
VALUES (CAST('ABCDEFG' AS VARCHAR(4)));
-- Succeeds storing 'ABCD' because truncation happened before assignment.
```

The second example shows why applications must never "fix" oversized codes with a hasty cast. Define **business limits** and reject invalid inputs before data is lost.

### 6.3. Accented Text and Normalization

A transformation does not need to be `CAST` to lose information. **Stripping Vietnamese accents**, forcing lowercase, trimming spaces, or applying compatibility Unicode normalization alters representations and can collapse distinct identifiers.

- Display names: preserve original spelling; optionally maintain a separate normalized search field.
- Emails or partner-issued codes: establish clear rules on case, spaces, and Unicode characters.
- Legal/audit text: retain original input verbatim when traceability is required.

**Converting `TEXT` to `VARCHAR`, changing collations, or normalizing strings** must follow domain requirements rather than an urge to "uniformize" everything.

## 7. Data Loss Type 3: Instants, Calendar Dates, and Time Zones

Three concepts are routinely conflated:

- **`DATE`:** calendar date, e.g., birthday `1997-06-15`.
- **`TIMESTAMP WITHOUT TIME ZONE`:** local clock time without a specified time zone, e.g., a 09:00 meeting.
- **`TIMESTAMPTZ`:** an absolute instant, interpreted/displayed relative to a time zone.

### 7.1. Casting a Timestamp to Date Drops Time of Day

```sql
SELECT
    TIMESTAMP '2026-12-15 09:30:45'::DATE AS only_date;
-- Result: 2026-12-15; hours, minutes, seconds are gone from the new value.
```

This makes sense when reporting "which date was the order created?", yet **should never replace the original timestamp column** when precise audit trails are needed.

### 7.2. Converting `TIMESTAMP` to `TIMESTAMPTZ` Needs Context

`TIMESTAMP '2026-12-15 09:30:00'` does not state whether 09:30 is in Hanoi, Tokyo, or London. When cast to `TIMESTAMPTZ`, PostgreSQL assumes the **session's time zone** if none is provided.

When business semantics mean "09:30 in Vietnam," specify the time zone explicitly:

```sql
SELECT
    (TIMESTAMP '2026-12-15 09:30:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AT TIME ZONE 'UTC' AS utc_clock_time;
-- Result: 2026-12-15 02:30:00 (timezone-less TIMESTAMP).
```

The instant is single; clock displays vary. PostgreSQL `TIMESTAMPTZ` **does not preserve the original zone name**. If an appointment's region matters, store the IANA zone name separately.

### 7.3. Deriving a Date from an Instant Depends on Time Zone

Suppose an order was created at `2026-12-15 00:15:00+07:00`. In Vietnam time, that falls on December 15. In UTC, it is `2026-12-14 17:15:00`, falling on December 14.

```sql
SELECT
    (TIMESTAMPTZ '2026-12-15 00:15:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE AS date_in_vietnam,
    (TIMESTAMPTZ '2026-12-15 00:15:00+07'
        AT TIME ZONE 'UTC')::DATE AS date_in_utc;
-- Results: 2026-12-15 and 2026-12-14, respectively.
```

Never report "daily revenue" without specifying **whose time zone defines the day**. Truncating timestamps to dates too early in a pipeline prevents multi-region reports from reconstructing accurate dates once the time part is gone.

### 7.4. Parsing Date Strings Requires Explicit Formats

```sql
SELECT DATE '2026-12-15' AS unambiguous_date;
-- Unambiguous calendar date in ISO syntax.
```

`'15/12/2026'` may be interpreted or rejected differently depending on `DateStyle` and DBMS. Invalid dates like February 30 must be caught and rejected rather than silently "corrected." Use ISO 8601 formats with explicit offset/zone rules in APIs and ETL, validating real calendar dates prior to storage.

## 8. Data Loss Type 4: Numeric Strings and Regional Conventions

Numeric strings do not always mean the same thing across systems:

| Input String | Possible Interpretations | Risk |
|---|---|---|
| `"1,234"` | 1.234 or 1234, depending on locale | Confuses decimal separator and thousands grouping. |
| `"300.000"` | 300.000 or 300,000 VND in common Vietnamese formatting (three hundred thousand) | SQL numeric parser reads 300—off by 1,000×. |
| `"12,5%"` | 12.5 percent | Cannot cast directly to `NUMERIC` with `%` and comma decimals. |
| `" 42 "` | Whitespace padding around digits | Requires explicit trim policy. |
| `"N/A"` | Not applicable / no data | Not a number; never coerce to 0. |

PostgreSQL example:

```sql
SELECT
    '300.000'::NUMERIC AS sql_interpretation,
    '300000'::NUMERIC AS intended_vnd;
-- sql_interpretation = 300.000 (mathematical value 300)
-- intended_vnd = 300000.
```

Vietnamese displays often use dots as thousands separators for money, yet `'300.000'` in PostgreSQL decimal syntax means **three hundred**. This is a classic **syntactically valid, semantically wrong** data bug.

Solution: enforce a **machine-readable interchange contract** for APIs/CSVs (e.g., `300000` VND or `300000.00` where decimals apply), specify UI locales explicitly, and separate **formatting for display** from **parsing for storage**.

## 9. Conversions and Operators: Differences Without `CAST`

### 9.1. Integer Division

```sql
SELECT
    10 / 4 AS integer_division,
    10::NUMERIC / 4 AS decimal_division;
-- In PostgreSQL: 2 and 2.500000...
```

Two integer operands trigger integer division, discarding the fractional part before assignment. **Casting the result after division** is already too late:

```sql
SELECT (10 / 4)::NUMERIC(10,2) AS too_late,
       10::NUMERIC(10,2) / 4 AS correct_ratio;
-- too_late = 2.00; correct_ratio = 2.500000...
```

To retain decimals in a ratio, convert at least one operand to a decimal/fractional type **before dividing**.

### 9.2. String Comparison vs. Numeric Comparison

```sql
SELECT
    '10'::TEXT < '2'::TEXT AS text_order,
    10::INTEGER < 2::INTEGER AS number_order;
-- Typically text_order = true (lexicographical),
-- number_order = false.
```

Text comparison depends on database collation, so never rely on string sorting for numeric quantities. Store counts as numeric types and codes as string types.

### 9.3. Casting Columns Can Degrade Query Performance

Suppose `orders.order_id` is `BIGINT` with a primary-key index:

```sql
-- Avoid casting the column just to compare against string input:
SELECT *
FROM orders
WHERE order_id::TEXT = '1001';

-- Cast the input to match the column, keeping the column untouched:
SELECT *
FROM orders
WHERE order_id = 1001::BIGINT;
```

Wrapping an indexed column in a cast expression can prevent the DBMS from using a **standard B-tree index**, absent a matching expression index. Moreover, needing to cast columns in every query signals a mismatched schema or API contract.

Similarly, instead of `WHERE ordered_at::DATE = ...` on an indexed timestamp column, filter with a half-open **[start of day, start of next day)** interval in the business time zone:

```sql
SELECT *
FROM orders
WHERE ordered_at >= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND ordered_at <  TIMESTAMPTZ '2026-12-16 00:00:00+07';
```

### 9.4. `JOIN`s and Foreign Keys Need Matching Types

If `customers.customer_id` is `BIGINT` while partner imports bring `customer_id` as `TEXT`, **validate and normalize in a staging layer** and cast to the key type. Avoid solving mismatches with `customers.customer_id::TEXT = staging.customer_id` in ongoing queries.

Relational databases also rely on `FOREIGN KEY` constraints for referential integrity. Faulty automatic conversions can link rows to the wrong customer or fail to join—especially with leading zeros or alphanumeric codes.

## 10. Conversions with `NULL`, `CASE`, and `COALESCE`

### 10.1. `NULL` Is Not Zero or an Empty String

```sql
SELECT
    NULL::INTEGER + 1 AS unknown_sum,
    NULL::INTEGER IS NULL AS is_missing;
-- unknown_sum = NULL; is_missing = true.
```

`NULL` signals missing or unknown data. Never blindly convert all `NULL` values to 0 just to compute sums, because "amount unknown" and "amount is zero" lead to different business decisions.

`COALESCE` works well at display boundaries:

```sql
SELECT COALESCE(phone_e164, '(none)') AS phone_display
FROM customers;
```

That is a **display fallback**—never write `'(none)'` back into a phone column when `NULL` represents missing data.

### 10.2. Multi-Branch Expressions Must Resolve a Unified Output Type

`CASE` and `COALESCE` must determine one compatible result type across branches. If one branch returns `INTEGER` and another returns non-numeric text, the query can fail attempting to coerce text into a number.

```sql
SELECT CASE
           WHEN 2 > 1 THEN 200
           ELSE 'N/A'
       END;
-- INTENTIONAL ERROR in PostgreSQL:
-- text 'N/A' cannot convert to the inferred numeric type.
```

When **text presentation** is intended, cast to `TEXT` explicitly:

```sql
SELECT CASE
           WHEN 2 > 1 THEN 200::TEXT
           ELSE 'N/A'
       END AS display_value;
-- '200'
```

**Rule:** keep computational columns in proper numeric/temporal types; convert to text only at **presentation boundaries**. Never mix `'N/A'` and numbers in a single quantity or money column.

## 11. Using Constraints to Catch Errors at the Source

Proper types and constraints catch bad data, provided you understand **evaluation order**: the DBMS coerces the input to the column type **first**, and **then** evaluates column constraints on the coerced value.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL CHECK (unit_price_vnd >= 0),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);
```

What is protected?

- `quantity INTEGER NOT NULL CHECK(quantity > 0)`: non-null integer, positive **after conversion**.
- `unit_price_vnd NUMERIC(14,0)`: exact decimal within precision/scale; **does not reject fractional inputs before rounding**.
- `ordered_at TIMESTAMPTZ`: stores an instant; **assuming a default zone for offset-less strings** remains the pipeline's responsibility.
- `status CHECK`: restricts allowed status codes.
- `customer_code TEXT`: preserves identifier as text; add `UNIQUE`, `CHECK`, or `FOREIGN KEY` per actual model.

Suppose a caller sends `quantity = 1.6`: in PostgreSQL, assignment rounds it to `2`, which **passes `CHECK(quantity > 0)`**. To reject fractional quantities, validate **prior to casting** at ingestion.

**Likewise:** if an API receives `249999.9` VND under a whole-VND-only policy, do not expect `NUMERIC(14,0)` to raise an error on its own. Business validation must verify integrality before assignment.

## 12. Importing CSVs and External Data: Use Raw Staging Tables

When loading CSVs or vendor feeds, formats can be inconsistent. Casting directly into production tables inside one big `INSERT` risks **failing the entire transaction** on the first dirty row.

Instead, use a **staging table** to retain raw inputs and audit errors before converting:

```sql
CREATE TEMP TABLE raw_order_import (
    row_no INTEGER PRIMARY KEY,
    external_order_code TEXT,
    quantity_raw TEXT,
    unit_price_raw TEXT,
    ordered_at_raw TEXT
);

INSERT INTO raw_order_import
    (row_no, external_order_code, quantity_raw, unit_price_raw,
     ordered_at_raw)
VALUES
    (1, '000123', '2', '300000', '2026-12-15T09:30:00+07:00'),
    (2, '000124', '1.5', '300000', '2026-12-15T09:31:00+07:00'),
    (3, '000125', '1', '300.000', '2026-12-15T09:32:00+07:00'),
    (4, '000126', 'N/A', '250000', '2026-12-15T09:33:00+07:00');
```

**First step: validate numeric strings against the machine-readable data contract.** Here, quantity must be a positive integer of up to 9 digits, and VND price a non-negative integer of up to 12 digits:

```sql
SELECT row_no, quantity_raw, unit_price_raw
FROM raw_order_import
WHERE quantity_raw IS NULL
   OR quantity_raw !~ '^[1-9][0-9]{0,8}$'
   OR unit_price_raw IS NULL
   OR unit_price_raw !~ '^(0|[1-9][0-9]{0,11})$'
ORDER BY row_no;
```

This flags rows **2, 3, and 4**: fractional quantity, display-formatted thousands separator in price, and non-numeric `N/A`. These specific bounds are **lesson assumptions**, not universal rules for every store.

**Next step: convert rows with verified numeric strings.**

```sql
SELECT
    row_no,
    external_order_code,  -- stays TEXT, preserving leading zeros
    quantity_raw::INTEGER AS quantity,
    unit_price_raw::NUMERIC(14,0) AS unit_price_vnd
FROM raw_order_import
WHERE quantity_raw ~ '^[1-9][0-9]{0,8}$'
  AND unit_price_raw ~ '^(0|[1-9][0-9]{0,11})$'
ORDER BY row_no;
```

Only row 1 passes with code `000123`, quantity `2`, and price `300000` VND. For date-times, you must also **validate real calendar dates, offsets, and acceptable ranges**; a simple regex does not prove a calendar date exists. Use controlled parsing with error handling before casting to `TIMESTAMPTZ`.

### Why Keep Raw Data and Error Reports?

Raw staging records enable investigating silent data loss: if `"300.000"` were blindly cast to 300 and raw text discarded, you could never recover the original price reliably. Retain **row numbers, source IDs, import timestamps, raw values, and error details** subject to retention and security rules.

In a disciplined pipeline, the stages are **raw → validate → normalize → cast → load → reconcile**. Reconciling row counts, sums, and edge values before and after loading catches silent data loss even when SQL finishes without errors.

## 13. Conversions During Migrations and Schema Changes

A running system may need to alter `unit_price_text TEXT` to `NUMERIC(14,0)` or `quantity SMALLINT` to `INTEGER`. Changing a column type is more than one DDL statement.

### 13.1. Safe Migration Sequence

1. **Profile:** inspect row counts, `NULL`s, empty strings, malformed formats, outliers, and min/max values.
2. **Define conversion rules:** decimal separators, rounding rules, rejected records, leading-zero preservation, and time zones.
3. **Dry-run on a test copy:** capture failing rows, compute totals/counts for reconciliation.
4. **Choose rollout strategy:** direct `ALTER` if small and downtime/locking is acceptable; otherwise add a new column, backfill in batches, dual-write/dual-read, cut over readers, and drop the old column.
5. **Verify constraints and indexes:** ensure not only that casting succeeds, but also `PK`, `FK`, `CHECK`, selectivity, and query performance hold.
6. **Monitor post-deployment:** failed rows, latency, lock contention, cast errors, reporting outputs, and rollback readiness.

### 13.2. `ALTER ... TYPE ... USING` Example

```sql
-- Syntax example if data has already been thoroughly audited:
ALTER TABLE demo_prices
ALTER COLUMN price_text TYPE NUMERIC(14,0)
USING price_text::NUMERIC(14,0);
```

This is **illustrative syntax**, assuming `demo_prices` exists. Never run it blindly on uninspected data: `'N/A'` errors out; `'300.000'` turns into 300; fractional prices round. Depending on the DBMS, altering column types on large tables can rewrite the table under heavy locks.

When type changes alter formatting or domains, older services, APIs, workers, ETL jobs, and warehouses may still expect the old shape. Plan a **backward-compatible transition window** rather than just editing DDL.

### 13.3. Avoid Dangerous Roundabout Casts

Never adopt a blanket rule like "convert everything to `TEXT` and then to the target type." That detour can drop time zone info, precision, and formatting (such as intermediate rounding).

Never conflate **business data** with **display formatting**: `300000` VND may render as "300.000 ₫", yet that display string should not be treated as canonical data for re-ingestion.

## 14. Conversions Across Applications, JSON, and Data Warehouses

Data often flows along:

**Database → API/JSON → web/mobile app → message queue → ETL/ELT → data warehouse.**

Each boundary has its own type system, precision bounds, and temporal semantics:

| Boundary | Risk | Mitigation |
|---|---|---|
| DB `BIGINT` → JSON number → JS `Number` | Large IDs exceed safe integer range and get rounded | Serialize large IDs as strings per API contract or use big-integer types. |
| `NUMERIC(14,2)` → SDK `FLOAT` | Rounding errors in monetary arithmetic | Pass decimals as contracted strings or minor integer units; use decimal libraries. |
| `TIMESTAMPTZ` → local string without offset | Loses time zone, shifts reporting dates | Use ISO 8601 with offset/UTC and retain zone when needed. |
| Code `'000123'` → number in CSV/Excel → text | Strips leading zeros; long codes turn into scientific notation | Lock code columns as text; verify after export/import. |
| `NULL` → `0` in ETL | Turns "unknown" into "zero" | Document missing-data policy and attach quality flags. |
| `TEXT` → normalized/unaccented string | Original spelling cannot be reconstructed | Keep original text plus a separate search column if needed. |

JavaScript example showing large-ID corruption:

```javascript
const unsafe = JSON.parse('{"orderId":9007199254740993}');
console.log(unsafe.orderId); // 9007199254740992 in JavaScript Number

const safe = JSON.parse('{"orderId":"9007199254740993"}');
console.log(safe.orderId);   // "9007199254740993": identifier preserved
```

**Data warehouses** also require strict currency, time zone, late-data, and unit definitions. Precision already lost in an API or ETL step cannot be restored by loading it into a `DECIMAL` column in the warehouse.

## 15. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Correct Practice |
|---|---|---|
| Casting code `'000123'` to `INTEGER` | Loses leading zeros | Keep codes as `TEXT`; validate format. |
| Assuming `CAST` is safe because it raised no error | Silent rounding, truncation, or semantic shift | Verify losslessness and reconcile data. |
| Storing money in `DOUBLE PRECISION` with exact equality | Binary rounding drift | Use `NUMERIC`/`DECIMAL` or integer minor units. |
| Inserting `1.6` into `INTEGER` relying only on `CHECK(quantity > 0)` | Rounds to `2` instead of rejecting | Validate integrality before casting. |
| Casting `TIMESTAMPTZ` to `DATE` before fixing time zone | Off-by-one day reporting errors | Compute dates in the business time zone; retain raw timestamps. |
| Writing `WHERE numeric_col::TEXT = ...` | Blocks standard index usage | Cast the parameter to the column type; check query plans. |
| Hiding missing values with `COALESCE(x, 0)` at ingestion | "Unknown" becomes zero | Keep `NULL` if meaningful; substitute only at defined display/aggregation boundaries. |
| Casting `'300.000'` directly expecting 300,000 VND | 1,000× locale/unit error | Enforce machine-readable formats and locale-aware parsers. |
| Passing `BIGINT` IDs through `FLOAT` | Precision loss | Transmit large integers safely or as strings. |
| Altering column types in production without profiling | Mass errors, locks, silent corruption | Profile data, plan controlled migrations, backfill, and reconcile. |

A bad cast can produce **wrong data that still satisfies every database constraint**—often the most dangerous failure mode because the DBMS cannot know the original intent. Test normal cases alongside **boundary values, weird formats, and invalid inputs**.

## 16. Practice Exercises with Answers

### Exercise 1 — Identifying Explicit vs. Implicit

Examine:

```sql
SELECT CAST('25' AS INTEGER) + 5 AS a;
SELECT 25 + 5.5 AS b;
```

Which uses an explicit cast? Which relies on the DBMS resolving operand types?

**Answer:** `CAST('25' AS INTEGER)` is explicit. `25 + 5.5` requires PostgreSQL to resolve operand and result types; integer and decimal literals combine per operator rules, typically yielding `NUMERIC`.

### Exercise 2 — Fractional Quantity

A request sends `quantity = '1.8'` and the app converts it to `INTEGER` before saving. Why is seeing `2` in the database still a bug?

**Answer:** Business rules require **whole-piece integer input from the user**, making `1.8` invalid. Rounding to `2` alters the user's stated order. Reject it during input validation.

### Exercise 3 — Integer Division

What do these two PostgreSQL expressions return?

```sql
SELECT 7 / 2 AS a,
       7::NUMERIC / 2 AS b;
```

**Answer:** `a = 3` (integer division); `b = 3.5` (decimal division). Casting `a` to `NUMERIC` afterward cannot recover the lost `0.5`.

### Exercise 4 — Code with Leading Zeros

You receive `external_payment_id = '000045'`. Why should it not be cast to `BIGINT` even if syntax allows it?

**Answer:** It is a partner identifier, not a quantity. Numeric conversion strips leading zeros and breaks reconciliation against the payment gateway. Keep it `TEXT` preserving the contracted representation.

### Exercise 5 — Dates Across Time Zones

An order was placed at `2026-12-15T00:15:00+07:00`. Which day do UTC-day reports vs. Vietnam-day reports assign it to?

**Answer:** UTC date is **2026-12-14**, whereas Vietnam time is **2026-12-15**. There is no single "order date" without fixing the business time zone.

### Exercise 6 — Locale-Formatted Money Strings

A system receives `'300.000'` meaning three hundred thousand VND. What happens if you run `'300.000'::NUMERIC` directly in PostgreSQL?

**Answer:** The mathematical value becomes **300**, off by 1,000× from the intended 300,000 VND. Define and normalize source formats prior to casting.

### Exercise 7 — `NULL` and Missing Data

Why is replacing every `NULL` in `refund_amount_vnd` with `0` during data ingestion risky?

**Answer:** `NULL` may mean **refund not yet processed or outcome unknown**, whereas `0` means **explicitly confirmed zero refund**. Unconditional replacement hides missing-data states and skews reports.

### Exercise 8 — Casts and Indexes

Table `orders` has primary key `order_id BIGINT`. Write a query matching ID `1001` without casting the column to `TEXT`.

**Answer:**

```sql
SELECT *
FROM orders
WHERE order_id = 1001::BIGINT;
```

This keeps the column as `BIGINT` so the primary-key index can be used effectively.

### Exercise 9 — Migrating from Strings

A `price_text` column holds `'120000'`, `'120.000'`, and `'N/A'`. Should you immediately run `ALTER COLUMN price_text TYPE NUMERIC USING price_text::NUMERIC`?

**Answer:** No. `'120.000'` will be read as 120, `'N/A'` will raise an error, and only `'120000'` parses as intended. Profile the source, verify locale rules, handle missing values, normalize, and reconcile before altering the type.

### Exercise 10 — JSON and Large IDs

Why is `{"id":9007199254740993}` in JSON dangerous for JavaScript clients even though PostgreSQL stores the ID cleanly as `BIGINT`?

**Answer:** JavaScript `Number` only guarantees exact consecutive integers up to `2^53 - 1`; larger IDs get rounded during `JSON.parse`. Agree to serialize large IDs as strings or use big-integer representations end-to-end.

## 17. Pre-Cast Checklist in Production Systems

Before any conversion, answer:

1. **Semantics:** is this an arithmetic number, code, money, instant, or text?
2. **Source and target types:** do they differ in range, precision, scale, bytes/characters, or time zone?
3. **Conversion rules:** how are rounding, truncation, range caps, invalid strings, trimming, and `NULL` handled?
4. **Losslessness:** does the conversion preserve original info, or should raw values be retained for audit/reconciliation?
5. **Operation order:** cast before or after arithmetic? Casting after integer division is too late.
6. **Constraints:** can converted data be type-valid yet business-invalid?
7. **Performance:** does casting a column inside `WHERE`/`JOIN` prevent index usage?
8. **Integration:** do APIs, JSON, queues, reports, and warehouses share identical domains, currency units, and time zones?
9. **Boundary testing:** did you test 0, negatives, huge numbers, decimals, Unicode, invalid dates, offsets, empty strings, and `NULL`?
10. **Recovery:** if corruption is found, do you still have original values, conversion logs, and a remediation plan?

## 18. Core Takeaways

**Explicit conversion** specifies a target type via `CAST` or `::`; **implicit coercion** is chosen by the DBMS within expressions; **assignment coercion** runs when values enter typed columns. All three can alter values or fail, with exact rules varying across DBMSs.

The biggest danger is **silent data loss without errors**: rounded money, `BIGINT` coerced to imprecise floats, codes stripped of leading zeros, truncated text, dropped time zones, or misparsed locale numbers. Once corrupted values feed totals, order updates, settlements, or data warehouses, errors propagate widely.

In **DATABASE_FUNDAMENTALS**, treat type conversion as a **governed step backed by data contracts, domain validation, boundary tests, and reconciliation**. Accept a conversion only when proven to preserve required semantics, with explicit rules for any lossy cases and alignment across keys, constraints, SQL, transactions, indexes, and operations.
