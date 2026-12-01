# Precision, Scale, Rounding, and Overflow

A column storing monetary amounts might accept `123.45` yet reject `100000.00`; an expression like `0.1 + 0.2` might not equal `0.3` exactly; and a value like `999.995` can raise an error when inserted into a column that keeps two decimal places. Understanding these behaviors requires distinguishing between **numeric type**, **precision**, **scale**, **rounding rules**, and **representable value range**.

This lesson belongs to **Database SQL – Data Types**, focusing on integers, exact decimals, and floating-point numbers. Executable examples primarily use **PostgreSQL**; behaviors that may differ in MySQL, SQL Server, Oracle, and SQLite are noted separately.

## 1. Four Commonly Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Precision** | For `DECIMAL(p,s)`/`NUMERIC(p,s)`, `p` is the total number of significant decimal digits allowed in a value | `NUMERIC(7,2)` has `p = 7` |
| **Scale** | For exact decimals, `s` defines the number of digits retained after the decimal point | `NUMERIC(7,2)` has `s = 2` |
| **Rounding** | Replacing a value with a nearby value according to a defined rule | `12.345 → 12.35` when rounding to two digits half away from zero |
| **Overflow** | A value or operation result exceeds the range representable by the data type or target type | `1000.00` does not fit into `NUMERIC(5,2)` |

An expression can have **enough precision but the wrong scale**, **be rounded without overflowing**, or **overflow after rounding**. These are distinct situations.

Two uses of the word "precision" must be distinguished:

- **Decimal precision** of `NUMERIC(p,s)`: the declared number of decimal digits describing the storable set of values.
- **Floating-point precision**: the approximate number of significant digits that `REAL`/`DOUBLE PRECISION` can represent; it is not equivalent to `DECIMAL(p,s)` and does not guarantee exact storage of individual decimal digits.

## 2. Understanding `DECIMAL(p,s)` and `NUMERIC(p,s)` Correctly

Two common declarations:

```sql
price  DECIMAL(7, 2)
weight NUMERIC(9, 3)
```

In many DBMSs, `DECIMAL` and `NUMERIC` provide **exact** numeric decimals, though limit details and enforcement vary. With the standard declaration `0 ≤ s ≤ p`:

- `p`: total number of digits allocated for the number.
- `s`: number of digits after the decimal point.
- `p - s`: maximum number of digits in the integer part.
- A minus sign is not counted as a digit in `p`; neither is the decimal point.

Example of `NUMERIC(5,2)`:

```text
                    NUMERIC(5,2)
                          │ │
             precision = 5 │ scale = 2
                          │ │
                  1 2 3 . 4 5
                  └─3─┘   └2┘
                    ↑      ↑
              integer part  fractional part
```

Under this interpretation, the storable range is **`-999.99` to `999.99`**. There are three digits in the integer part and two digits in the fractional part.

| Declaration | Max Integer Digits | Fractional Digits | Maximum Positive Value by Format |
| --- | ---: | ---: | ---: |
| `NUMERIC(5,2)` | 3 | 2 | `999.99` |
| `NUMERIC(7,2)` | 5 | 2 | `99999.99` |
| `NUMERIC(10,0)` | 10 | 0 | `9999999999` |
| `NUMERIC(12,4)` | 8 | 4 | `99999999.9999` |
| `NUMERIC(12,2)` | 10 | 2 | `9999999999.99` |

Some DBMSs support special declarations such as negative scale or scale larger than precision. Examples in this lesson use only the standard `0 ≤ s ≤ p` case so learners master the core principles.

### Valid Values, Rounded Values, and Rejected Values

With a PostgreSQL `NUMERIC(5,2)` column:

| Input Value | Stored Result | Explanation |
| --- | --- | --- |
| `12.34` | `12.34` | Already has two decimal places |
| `12.345` | `12.35` | Rounded to scale 2 |
| `-12.345` | `-12.35` | With PostgreSQL `numeric`, exact midpoints round away from 0 |
| `0.004` | `0.00` | Very small value rounded down to 0 |
| `999.994` | `999.99` | Still within range after rounding |
| `999.995` | **Overflow error** | Rounds to `1000.00`, exceeding three integer digits |
| `1234.56` | **Overflow error** | Integer part has four digits |

**Easy-to-miss detail:** a number that does not exceed the limit before rounding can still overflow **after** rounding. In PostgreSQL, when casting to `NUMERIC(p,s)`, the value is rounded to the declared scale first and then checked to see if the integer digits fit.

## 3. How Do the Numeric Type Groups Differ?

### 3.1. Integers: `SMALLINT`, `INTEGER`, `BIGINT`

Integers have no fractional part. Their range is typically bounded by the bit width of the representation (the following values are for PostgreSQL):

| Type | Range |
| --- | --- |
| `SMALLINT` | `-32768` to `32767` |
| `INTEGER` / `INT` | `-2147483648` to `2147483647` |
| `BIGINT` | `-9223372036854775808` to `9223372036854775807` |

Declaring `BIGINT` does not make values infinite. Addition, multiplication, or casting can still exceed the limit and trigger errors. Some DBMSs allow unsigned integers or have different integer systems, so never assume identical ranges across all systems.

### 3.2. Exact Decimals: `DECIMAL` and `NUMERIC`

This is typically the right choice when **the number of decimal places has business meaning**, such as monetary amounts in minor units, percentage rates, or standardized measurements.

```sql
CREATE TABLE payment_example (
    payment_id BIGINT PRIMARY KEY,
    amount     NUMERIC(12, 2) NOT NULL,
    tax_rate   NUMERIC(7, 5) NOT NULL
);
```

`NUMERIC(12,2)` allows ten digits before the decimal point and two digits after. `NUMERIC(7,5)` allows two integer digits and five fractional digits, such as `0.08250`. **Scale reflects the storage unit and rule**, not merely how many digits the UI happens to display.

In PostgreSQL, `NUMERIC` without `(p,s)` is also supported, but it should not be mistaken for infinite precision; the DBMS still imposes practical limits on digit counts, storage, and arithmetic.

### 3.3. Floating-Point Numbers: `REAL`, `DOUBLE PRECISION`, `FLOAT`

Floating-point numbers store approximate values in binary representation. Many terminating decimal fractions like `0.1` **have no finite binary representation**, and thus are not stored with absolute decimal exactness.

In PostgreSQL:

- `REAL` is typically a 32-bit floating-point number, providing roughly 6 significant decimal digits of reliable precision.
- `DOUBLE PRECISION` is typically 64-bit, providing roughly 15 significant decimal digits of reliable precision.
- `FLOAT(p)` specifies precision in binary bits in PostgreSQL, **not** decimal digits after the decimal point like `NUMERIC(p,s)`.

Floating point is very useful for measurements, scientific computing, and approximate data. It is not a good default for financial calculations requiring exact matching down to the dollar/cent.

PostgreSQL example:

```sql
SELECT 0.1::DOUBLE PRECISION
     + 0.2::DOUBLE PRECISION
     = 0.3::DOUBLE PRECISION AS equal_as_float;

SELECT 0.1::NUMERIC
     + 0.2::NUMERIC
     = 0.3::NUMERIC AS equal_as_decimal;
```

In standard IEEE 754 floating-point arithmetic, the first comparison can evaluate to `false` due to representation error, whereas the `NUMERIC` calculation returns `true`. When comparing approximate numbers, an allowed error tolerance suited to the unit and range is typically used instead of demanding exact equality.

## 4. PostgreSQL Lab: Observing Precision and Scale

This section uses a **temporary table** in PostgreSQL. It exists only within the session and does not need a separate schema name. `CREATE TEMP TABLE` and `INSERT` statements should be run in a test connection, never on a production system.

### Step 1: Create a Temporary Table

```sql
CREATE TEMP TABLE precision_lab (
    id    INTEGER GENERATED ALWAYS AS IDENTITY,
    value NUMERIC(5, 2) NOT NULL
);
```

If the temporary table `precision_lab` already exists in the session, start a new practice session or pick another name before re-running.

### Step 2: Insert Values That Trigger Rounding

```sql
INSERT INTO precision_lab (value)
VALUES
    (12.34),
    (12.345),
    (-12.345),
    (0.004),
    (999.994);

SELECT id, value
FROM precision_lab
ORDER BY id;
```

Expected values in the `value` column are, in order:

```text
12.34
12.35
-12.35
0.00
999.99
```

The table stores only two digits after the decimal point per the declared scale, even when the input contains three digits.

### Step 3: Test an Out-of-Range Value

Run this statement **separately**, after successfully reading the data from Step 2:

```sql
INSERT INTO precision_lab (value) VALUES (999.995);
```

PostgreSQL rejects it because `1000.00` cannot fit in `NUMERIC(5,2)`. Inside an explicit transaction, an error puts the transaction into a state requiring `ROLLBACK` or handling via a savepoint; do not bundle a failing statement with subsequent steps in the same transaction while practicing.

Compare with a statement that remains valid:

```sql
INSERT INTO precision_lab (value) VALUES (999.994);
```

This value rounds to `999.99` and stays within the allowed range.

### Step 4: Cast Directly Without a Table

```sql
SELECT CAST(123.456 AS NUMERIC(5,2)) AS rounded_value;

SELECT 12.345::NUMERIC(5,2) AS rounded_value;

SELECT ROUND(12.345::NUMERIC, 2) AS explicitly_rounded;
```

The first two forms **cast to a target type with scale 2**; the third calls a function to **round a numeric value**. Although they often display the same output, their semantics differ: casting can raise precision/range errors; `ROUND` alone does not guarantee the result fits into a specific `NUMERIC(p,s)` column.

## 5. Rounding: Digits Kept and Tie-Breaking Rules

When rounding to two decimal places, the third digit and subsequent digits determine the outcome under a **rounding rule**. Several valid rules exist:

| Rule | Idea | Example Rounding `1.245` to 2 Digits |
| --- | --- | --- |
| Half away from zero | If exactly halfway, pick the value farther from 0 | `1.25` |
| Half to even (banker's rounding) | If exactly halfway, pick the value whose last digit is even | `1.24` |
| Truncate | Drop extra digits, moving toward 0 | `1.24` |
| Floor | Pick the lower integer/step toward negative infinity | `FLOOR(1.245) = 1` |
| Ceiling | Pick the higher integer/step toward positive infinity | `CEIL(1.245) = 2` |

These rules are not interchangeable. In particular, **truncation is not a form of nearest rounding**; it discards excess digits according to its own rule.

PostgreSQL provides these functions for `NUMERIC`:

```sql
SELECT ROUND(12.345::NUMERIC, 2) AS round_positive, -- 12.35
       TRUNC(12.345::NUMERIC, 2) AS trunc_positive; -- 12.34

SELECT ROUND(-12.345::NUMERIC, 2) AS round_negative, -- -12.35
       TRUNC(-12.345::NUMERIC, 2) AS trunc_negative; -- -12.34

SELECT FLOOR(-1.2::NUMERIC) AS floor_negative,  -- -2
       CEIL(-1.2::NUMERIC)  AS ceil_negative;   -- -1
```

For a `numeric` value exactly halfway between two steps, PostgreSQL rounds away from 0. Other DBMSs, numeric types, or libraries may apply different rules; floating-point rounding functions in particular can depend on the environment/implementation. **Never assume PostgreSQL `NUMERIC` rounding rules apply universally to every SQL system.**

### Rounding to Digits Left of the Decimal Point

In PostgreSQL, the second argument of `ROUND` can be negative to round to tens, hundreds, or thousands:

```sql
SELECT ROUND(1234.56::NUMERIC,  1) AS one_decimal,  -- 1234.6
       ROUND(1234.56::NUMERIC,  0) AS unit,         -- 1235
       ROUND(1234.56::NUMERIC, -1) AS ten,          -- 1230
       ROUND(1234.56::NUMERIC, -2) AS hundred;      -- 1200
```

This is a **`ROUND` function parameter**, not a guarantee that every DBMS allows declaring a column as `DECIMAL(p,-2)`.

## 6. Where Does Rounding Happen in the Data Lifecycle?

A value can be affected at several stages:

```text
Input value (literal/parameter)
           │
           ▼
Calculation in SQL expression
           │   ├─ intermediate type
           │   └─ operation may round or overflow
           ▼
Cast / column assignment
           │   ├─ target column scale
           │   └─ range check
           ▼
Value stored in database
           │
           ▼
SELECT, aggregation, or presentation
               ├─ may apply further ROUND
               └─ display formatting may alter appearance
```

Three activities must be kept distinct:

1. **Rounding inside a calculation:** `ROUND(expression, 2)` produces a result according to the function's rule.
2. **Rounding on column assignment:** casting to `NUMERIC(p,2)` can alter the value and check target type limits.
3. **Display formatting:** a UI may display `1.2` as `1.20` without changing the stored value; conversely, SQL `ROUND` actually changes the expression result.

Example:

```sql
SELECT 10.00::NUMERIC / 3::NUMERIC AS exact_division_result;

SELECT ROUND(10.00::NUMERIC / 3::NUMERIC, 2)
       AS rounded_for_business_rule;
```

Division can produce results with many decimal places. Which step performs rounding depends on business regulations; rounding too early can alter downstream totals.

## 7. Why Do Rounding Before vs. After Aggregation Yield Different Results?

Suppose there are two charges whose source values are both `0.335`:

```sql
WITH charges(amount) AS (
    VALUES (0.335::NUMERIC), (0.335::NUMERIC)
)
SELECT ROUND(SUM(amount), 2)       AS round_after_sum,
       SUM(ROUND(amount, 2))       AS sum_after_each_round
FROM charges;
```

In PostgreSQL:

| Strategy | Calculation | Result |
| --- | --- | --- |
| Sum first, round after | `ROUND(0.335 + 0.335, 2)` | `0.67` |
| Round each line, then sum | `ROUND(0.335, 2) + ROUND(0.335, 2)` | `0.68` |

Both results match the requested expressions, yet they represent **different business rules**. For instance, tax computed per invoice line versus tax computed on the invoice total can produce different rounded figures.

Therefore, when designing data and SQL queries, clarify:

- What is the currency or measurement unit?
- How many decimal places do input values have?
- Does rounding happen per line, per group, or on the grand total?
- What is the tie-breaking rule for exact midpoints?
- Is the rounded figure persisted or only used for display?

**Never add `ROUND(..., 2)` just to "hide errors" without knowing whether the discrepancy came from approximate math or a business rule.**

## 8. Overflow in Columns and Inside Expressions

### 8.1. Overflow When Storing into a `NUMERIC(p,s)` Column

`NUMERIC(5,2)` cannot hold `1234.56` because the integer part exceeds three digits. Even when rounded to `1000.00`, the number still does not fit the target type.

```sql
-- PostgreSQL: numeric field overflow error
SELECT CAST(1234.56 AS NUMERIC(5,2));

-- PostgreSQL: rounded result also exceeds range
SELECT CAST(999.995 AS NUMERIC(5,2));
```

If the data is valid for the business but the column is too narrow, revisit precision, scale, and expected range. If the data itself is invalid, widening the column only masks an upstream bug.

### 8.2. Integer Arithmetic Overflow Before Assignment

An expression can overflow **before** the final cast step:

```sql
-- PostgreSQL: 32-bit integer out of range
SELECT 2147483647::INTEGER + 1::INTEGER;

-- Cast operands to BIGINT before adding
SELECT 2147483647::INTEGER::BIGINT + 1::BIGINT;

-- Casting the result after addition cannot rescue an already-overflowed addition
SELECT (2147483647::INTEGER + 1::INTEGER)::BIGINT;
```

Because `INTEGER + INTEGER` evaluates with an `INTEGER` result, the first and third statements overflow. The middle statement widens the operands before computing, so it holds the result.

The same principle arises when multiplying two large integers or writing an aggregate result into a target type that is too small. **Intermediate expression types** matter just as much as the final storage column type.

### 8.3. Aggregations and Multiplication/Division Also Need Range Planning

The sum of multiple values can exceed the range of any single input value:

```sql
-- PostgreSQL: SUM over INTEGER returns BIGINT
SELECT SUM(x) AS total
FROM (VALUES (2000000000), (2000000000)) AS v(x);
```

In PostgreSQL, `SUM(integer)` is promoted to `bigint`, allowing the example above to return `4000000000`. However, do not conclude that every DBMS promotes aggregates identically, or that `SUM` can never overflow.

For multiplying money by quantity:

```sql
SELECT 99999.99::NUMERIC(7,2)
     * 1000::NUMERIC(7,0) AS line_amount;
```

The result is `99999990.00`, exceeding the range of the `NUMERIC(7,2)` unit price column alone. A column storing **line amount** therefore needs a range suited to the product, rather than blindly copying the width of the unit price column.

In some DBMSs, precision/scale inference rules for `+`, `-`, `*`, and `/` on `DECIMAL` have specific caps; results may lose scale or overflow in deeply nested operations. When porting SQL to another DBMS, check **expression result types**, not only source column types.

## 9. Casting, Integer Division, and Type Conversions Can Lose Information

`CAST` instructs the DBMS to convert an expression to another type. Converting from a wider range to a narrower one, from decimal to integer, or from exact numeric to floating point can cause rounding, data loss, or errors.

In PostgreSQL:

```sql
SELECT CAST(12.345 AS NUMERIC(5,2)) AS to_decimal; -- 12.35

SELECT 5::INTEGER / 2::INTEGER AS int_division;    -- 2

SELECT 5::NUMERIC / 2::NUMERIC AS decimal_division;
```

Dividing two integers in PostgreSQL discards the remainder; to obtain a decimal result, convert at least one operand to an appropriate type **before the division**. Integer division rules differ across DBMSs, so never assume `5 / 2` always returns the same type.

When converting a decimal value to an integer, how the fractional part is rounded or dropped depends on the DBMS and operation. If the business requires **truncation toward zero**, use an appropriate truncation function; if it requires **nearest rounding**, apply an explicit rounding rule first, then cast.

### Computing Through Floating-Point Numbers

Suppose a source column is an exact `DECIMAL`, but the application converts it to `DOUBLE`, performs arithmetic, and writes it back to `DECIMAL(12,2)`. Stepping through floating point can introduce approximation errors. Casting back to a two-decimal type **does not restore** the original exactness.

For money, use exact decimals consistently end-to-end (DBMS, driver, and application language) or use integers representing the smallest currency unit, depending on business rules. Avoid mixing exact decimals in SQL with binary floating point in the application tier for cent-sensitive calculations.

## 10. Designing Precision and Scale for Real-World Data

To choose `DECIMAL(p,s)`, start from the **data domain and business meaning**, not just a small current sample of data.

### Example 1: Unit Price with Two Decimal Places

Suppose the maximum allowed unit price is `9,999,999.99`:

- The integer part needs 7 digits.
- The fractional part needs 2 digits.
- Total precision needs at least `7 + 2 = 9`.

You can declare:

```sql
unit_price NUMERIC(9,2)
```

If policy permits prices up to `99,999,999.99`, at least `NUMERIC(10,2)` is required. If negative values are invalid, add a dedicated business constraint:

```sql
CREATE TABLE catalog_price_example (
    item_id BIGINT PRIMARY KEY,
    unit_price NUMERIC(10,2) NOT NULL
        CHECK (unit_price >= 0)
);
```

Restricting digit count **does not replace** sign, validity, and specific domain constraints.

### Example 2: Ratios and Percentages

`0.075` can represent a 7.5% rate, whereas `7.5` represents 7.5 percent if the system stores values in percentage points. The same business concept differs numerically by a factor of 100:

```text
7.5% rate:
  stored as fraction: 0.075
  stored as percentage: 7.5
```

Using `NUMERIC(7,5)` for fractions gives five digits after the decimal point. Explicitly document the unit and allowed domain, such as `0 ≤ rate ≤ 1`:

```sql
tax_rate NUMERIC(7,5) NOT NULL
    CHECK (tax_rate >= 0 AND tax_rate <= 1)
```

A larger scale does not prove a measurement is more accurate; it only allows storing more decimal digits. Reliability still depends on how the data was measured or calculated.

### Example 3: Totals Need More Headroom Than Unit Prices

If unit prices have seven integer digits and quantities can be large, multiplication can produce many more integer digits. Using the same `NUMERIC(9,2)` for both `unit_price` and `total_amount` may run out of range.

An illustrative design:

```sql
CREATE TABLE order_line_example (
    line_id      BIGINT PRIMARY KEY,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   NUMERIC(9,2) NOT NULL CHECK (unit_price >= 0),
    total_amount NUMERIC(18,2) NOT NULL CHECK (total_amount >= 0)
);
```

`NUMERIC(18,2)` in this example is merely an **illustrative choice**; real numbers must be sized from maximum quantity, maximum price, tax/discount rules, and rounding behavior.

### Type Selection Checklist

1. Determine **minimum and maximum values**, including negative values if applicable.
2. Determine the **unit and meaningful decimal places**.
3. Compute `p = max integer digits + s` for exact decimals.
4. Account for **intermediate values and aggregate results**, not just individual rows.
5. Specify **when and how rounding occurs**.
6. Add business constraints (non-negative, rate bounds, etc.) explicitly where needed.
7. Verify alignment between SQL types and application data types.

## 11. Notable Differences Across DBMSs

| DBMS | Key Points on Precision/Scale and Overflow |
| --- | --- |
| **PostgreSQL** | `NUMERIC(p,s)` stores exact decimals and rounds to scale when cast into a column; raises overflow if the integer part does not fit after rounding. `ROUND(numeric, s)` rounds exact midpoints away from 0. |
| **MySQL** | `DECIMAL(p,s)` is an exact fixed-point type; errors, warnings, or clamping for out-of-range values depend on SQL mode (especially strict mode), statement type, and conversion context. |
| **SQL Server** | `DECIMAL(p,s)` and `NUMERIC(p,s)` are synonyms here; maximum decimal precision is 38. Arithmetic precision/scale derivation rules can affect results; `ROUND` has its own rules, and overflow errors occur when values exceed the target type. |
| **Oracle Database** | `NUMBER(p,s)` controls digits and decimal position, supporting negative scale and special cases; consult Oracle's `NUMBER` semantics. |
| **SQLite** | Uses dynamic typing and **type affinity**. Declaring `DECIMAL(5,2)` does not make SQLite enforce precision/scale constraints like PostgreSQL; separate enforcement is needed if the app requires exact fixed decimals. |

Differences also appear in integer division, string-to-number conversion, result type inference for addition/multiplication, `NaN`/Infinity handling, max precision caps, and rounding/truncation syntax. When working on a specific DBMS, distinguish **general SQL concepts** from **that system's specific rules**.

## 12. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Inserting `999.995` into `NUMERIC(5,2)` raises overflow | Rounds to `1000.00`, exceeding three integer digits | Verify actual business domain; increase precision if valid |
| `0.1 + 0.2` does not equal `0.3` exactly | Binary floating point uses approximate representation | Use exact decimal if needed, or compare with a suitable tolerance |
| Total amount is off by one smallest unit | Different rounding point: per line vs. on total | Standardize rounding policy and apply consistently |
| `CAST` drops original digits | Target type has smaller scale/precision | Choose a wider type or round intentionally before casting |
| Adding two large integers fails even though target column is BIGINT | Intermediate addition overflows before assignment | Widen operands before the operation |
| Division yields an integer when a decimal was expected | Both operands are integers under DBMS rules | Cast an operand to `NUMERIC` before dividing |
| Query succeeds on system A but errors/warns on system B | Different SQL mode, scale/overflow rules, or result types | Check documentation and test boundary cases on target DBMS |
| Value displays as `1.20` but actually stores `1.2` | UI formatting or numeric type without fixed scale | Separate display formatting from stored value/type |

A helpful diagnostic principle: identify whether the discrepancy occurs **on data entry, during expression evaluation, when casting to the target type, or only during display**. Only when you know which step caused the mismatch can you pick the right fix.

## 13. Self-Practice Exercises

The exercises below follow PostgreSQL rules unless asking for a theoretical explanation. Predict the outcome before running them.

**Exercise 1 — Identifying Precision and Scale.** For each type `NUMERIC(8,3)`, `NUMERIC(6,0)`, and `NUMERIC(11,4)`, calculate the maximum integer digits and largest positive value matching that format.

**Exercise 2 — Rounding Before Storage.** Predict the results of:

```sql
SELECT 18.345::NUMERIC(6,2);
SELECT -18.345::NUMERIC(6,2);
SELECT 999.995::NUMERIC(5,2);
```

**Exercise 3 — Distinguishing Rounding and Truncation.**

```sql
SELECT ROUND(-2.675::NUMERIC, 2);
SELECT TRUNC(-2.675::NUMERIC, 2);
SELECT FLOOR(-2.675::NUMERIC);
```

**Exercise 4 — Why Doesn't Late Casting Save It?** Do these two expressions produce different results? Why?

```sql
SELECT (2147483647::INTEGER + 1::INTEGER)::BIGINT;
SELECT 2147483647::BIGINT + 1::BIGINT;
```

**Exercise 5 — Aggregation Rules.** Given charges of `0.335` and `0.335`, compare `ROUND(SUM(amount),2)` with `SUM(ROUND(amount,2))`. When calculating tax per invoice line, what should you clarify with the business stakeholder?

**Exercise 6 — Column Design.** A system has a maximum balance of `999,999,999.99`, may go negative when permitted, and requires storing exact two decimal places. Choose the smallest `NUMERIC(p,s)` with sufficient range under the standard formula. Explain why negative numbers do not increase `p`.

**Exercise 7 — Distinguishing Exact Decimals from Floating Point.** Why can converting the same input text `0.1` to `DOUBLE PRECISION` and computing differ from keeping `NUMERIC`? If an application must store money down to the cent, which numeric representation strategy should you choose?

### Reference Answers

- **Exercise 1:** `NUMERIC(8,3)` has 5 integer digits, max `99999.999`. `NUMERIC(6,0)` has 6 integer digits, max `999999`. `NUMERIC(11,4)` has 7 integer digits, max `9999999.9999`.
- **Exercise 2:** Respectively `18.35`, `-18.35`; the third expression raises a numeric overflow error because `999.995` rounds to `1000.00`.
- **Exercise 3:** Respectively `-2.68`, `-2.67`, and `-3`; `ROUND`, `TRUNC`, and `FLOOR` follow different rules.
- **Exercise 4:** The first expression overflows on integer addition before the cast; the second uses `BIGINT` during addition and returns `2147483648`.
- **Exercise 5:** The two results are `0.67` and `0.68`. You must clarify whether rounding happens per line or after summing; this rule must be explicitly defined in business requirements.
- **Exercise 6:** The maximum value has 9 integer digits plus 2 digits after the decimal point, so choose `NUMERIC(11,2)`. The minus sign does not consume a precision digit.
- **Exercise 7:** `DOUBLE PRECISION` uses approximate binary representation; `NUMERIC` stores exact decimal numbers within its supported range. You can use an exact decimal type end-to-end or integers representing the smallest currency unit, depending on system requirements.

In database design, **precision specifies room for digits; scale specifies decimal resolution; rounding determines the value after reducing resolution; overflow signals the result no longer fits the data type**. Understanding these four concepts alongside intermediate expression types helps prevent silent discrepancies and boundary-case data errors.
