# Integers, Exact Decimals, and Floating-Point Numbers in SQL

## 1. Why Is Choosing a Numeric Type a Business Decision?

Suppose a sales system stores product quantity, unit price, and shipping weight:

- Inventory quantity is `12` units; `12.7` units makes no sense.
- A unit price of `12500.25` VND must be calculated and reconciled under explicit currency rules.
- Weight measured by a sensor might be `0.137482` kg, carrying instrument error and typically processed using approximate arithmetic.

All three quantities are "numbers," yet they should not default to the same data type. SQL distinguishes three major numeric type families:

| Type Family | Common Type Name Examples | Nature | Typically Used For |
| --- | --- | --- | --- |
| **Integers** | `SMALLINT`, `INTEGER` / `INT`, `BIGINT` | Whole values within a finite domain, represented exactly | Quantities, sequence numbers, counters, IDs |
| **Exact Decimals** | `DECIMAL(p, s)`, `NUMERIC(p, s)` | Decimal values with explicit precision and scale | Money, tax rates requiring a defined scale, accounting figures |
| **Floating-Point Numbers** | `REAL`, `FLOAT`, `DOUBLE PRECISION` | Approximate representation of real numbers, typically binary floating point | Measurements, simulations, scientific statistics |

The biggest difference is **whether values are stored accurately in base-10**, along with the representable range, overflow risk, and rounding rules. Choosing the right type during design prevents silent discrepancies when summing, comparing, or transferring data between SQL and the application.

## 2. Integers: SMALLINT, INTEGER, and BIGINT

### 2.1. Values and Representable Ranges

Integer types store numbers without a fractional part. In PostgreSQL and many common DBMSs, the ranges for **signed** integers are:

| SQL Type | Common Bit Width | Signed Value Range | Examples |
| --- | ---: | --- | --- |
| `SMALLINT` | 16 | −32,768 to 32,767 | Small sequence numbers, numerically encoded statuses |
| `INTEGER` or `INT` | 32 | −2,147,483,648 to 2,147,483,647 | Quantities, moderate counters |
| `BIGINT` | 64 | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | IDs or counters that may grow very large |

These bit widths are characteristics of many current DBMSs and **should not be treated as a universal guarantee across every SQL dialect**. Some systems, such as MySQL, also offer `UNSIGNED` variants with a wider non-negative range; `UNSIGNED` is not portable across all DBMSs.

When defining columns:

~~~sql
CREATE TABLE warehouse_stock (
    product_id   BIGINT PRIMARY KEY,
    quantity     INTEGER NOT NULL,
    rack_number  SMALLINT,
    CONSTRAINT ck_quantity_nonnegative CHECK (quantity >= 0)
);
~~~

`quantity` is an integer because there is no "half product" in this business domain. The constraint `CHECK (quantity >= 0)` expresses the **non-negative** rule; `INTEGER` itself still allows negative numbers. `NOT NULL` prevents unknown values, while `PRIMARY KEY` uniquely identifies each product.

### 2.2. Overflow and Type Limits

An integer type cannot store a value beyond its range. For example, a 32-bit `INTEGER` cannot hold `2147483648`:

~~~sql
-- PostgreSQL: the value 2147483648 exceeds the INTEGER range.
SELECT CAST(2147483648 AS INTEGER);

-- Switch to BIGINT for sufficient representable range:
SELECT CAST(2147483648 AS BIGINT) AS large_count;
~~~

Addition can also overflow if the **expression's type** is not wide enough, even when the target column receiving the result is `BIGINT`:

~~~sql
-- Cast before adding so the operation runs in the BIGINT range.
SELECT CAST(2147483647 AS BIGINT) + 1 AS next_value;
~~~

Across common DBMSs, out-of-range operations may raise an error or behave according to configuration mode. Do not rely on specific overflow behavior when writing cross-platform SQL.

### 2.3. Integer Division Does Not Always Return a Decimal

In PostgreSQL:

~~~sql
SELECT
    5 / 2 AS integer_division,
    5.0 / 2 AS decimal_division;
~~~

The logical results are `integer_division = 2` and `decimal_division = 2.5`. In the first expression, both operands undergo integer division and the fractional part is truncated. In the second, `5.0` is treated as an appropriate decimal type. **Other SQL dialects may infer and convert types differently**, so when you want a ratio, make your intent explicit:

~~~sql
SELECT CAST(5 AS DECIMAL(10, 2)) / 2 AS ratio;
~~~

Division by zero must be handled explicitly. For inputs where the denominator could be zero, writing `numerator / NULLIF(denominator, 0)` returns `NULL` when the denominator is zero on DBMSs supporting `NULLIF`, rather than attempting division by zero. The business layer must then decide whether to display "undefined," raise an error, or apply another rule.

### 2.4. Integers Used as IDs Do Not Always Imply Consecutive Sequence Numbers

`INTEGER` and `BIGINT` are commonly used for primary keys. Many DBMSs provide ID generation mechanisms such as `IDENTITY`, `AUTO_INCREMENT`, or sequences. These mechanisms can leave **gaps** due to transaction rollbacks, row deletions, or concurrent ID allocation. Therefore, never use an auto-incrementing key to infer "no numbers are missing" or as a business counter that must be gapless.

## 3. Exact Decimals: DECIMAL and NUMERIC

### 3.1. What Are Precision and Scale?

The `DECIMAL(p, s)` or `NUMERIC(p, s)` type declares:

- **`p` (precision):** total number of decimal digits allowed.
- **`s` (scale):** number of digits to the right of the decimal point.
- In the standard form `0 <= s <= p`, there are at most `p - s` digits to the left of the decimal point.

For example, `DECIMAL(7, 2)` has seven significant digits, two of which are after the decimal point; the value range based on digit limits is **−99,999.99 to 99,999.99**. The minus sign and decimal point do not count toward `precision`.

| Declaration | Max Integer Digits | Fractional Digits | A Valid Value |
| --- | ---: | ---: | ---: |
| `DECIMAL(5, 2)` | 3 | 2 | `999.99` |
| `DECIMAL(10, 2)` | 8 | 2 | `12345678.90` |
| `DECIMAL(12, 4)` | 8 | 4 | `1234.5678` |
| `NUMERIC(19, 4)` | 15 | 4 | `9876543210.1234` |

According to the SQL standard, both `DECIMAL` and `NUMERIC` belong to the exact decimal family with minor specification differences around minimum precision; in practice, PostgreSQL and many DBMSs treat the two names very similarly. Some systems allow `NUMERIC` without `p, s`, while others require explicit widths or enforce different limits. Extensions such as PostgreSQL's negative scale should be avoided if portable SQL is the goal.

### 3.2. Why Does DECIMAL Fit Money?

For monetary amounts written in base-10, an exact decimal type preserves values within the chosen range and scale intact:

~~~sql
CREATE TABLE order_lines (
    line_id        BIGINT PRIMARY KEY,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price     DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_rate  DECIMAL(7, 4) NOT NULL DEFAULT 0
        CHECK (discount_rate BETWEEN 0 AND 1)
);

INSERT INTO order_lines (line_id, quantity, unit_price, discount_rate)
VALUES
    (1, 3, 19.90, 0.1000),
    (2, 2, 0.10,  0.0000);
~~~

`19.90`, `0.10`, and `0.1000` are stored at the declared decimal scale. For unit prices and totals, accuracy in **decimal digits** usually outweighs the speed of approximate arithmetic.

~~~sql
SELECT
    line_id,
    quantity,
    unit_price,
    quantity * unit_price AS gross_amount
FROM order_lines
ORDER BY line_id;
~~~

With the data above, `gross_amount` is `59.70` for line 1 and `0.20` for line 2. However, "exact" does not mean "never needs rounding": taxes, discounts, and division can produce more fractional digits than the storage scale.

### 3.3. Rounding, Casting, and Precision Overflow

Consider `NUMERIC(5, 2)`, which holds at most three digits before the decimal point:

~~~sql
-- PostgreSQL: rounds to two decimal places.
SELECT CAST(12.345 AS NUMERIC(5, 2)) AS rounded_value;
-- Result: 12.35
~~~

In PostgreSQL, when casting to `NUMERIC(p, s)`, values with extra fractional digits are rounded to the target scale; if the integer part after rounding exceeds the limit, the statement fails:

~~~sql
-- PostgreSQL: the rounded result would be 1000.00,
-- but NUMERIC(5, 2) only accommodates up to 999 in the integer part.
SELECT CAST(999.995 AS NUMERIC(5, 2));
-- Numeric field overflow
~~~

Casting and rounding behavior during column assignment can differ across DBMSs and strict/non-strict modes; in monetary workflows, explicitly control rounding rules instead of assuming every system behaves identically.

When you need to specify the number of fractional digits in a calculation, you can use `ROUND`:

~~~sql
-- PostgreSQL, numeric argument: rounds half away from zero.
SELECT ROUND(CAST(10.005 AS NUMERIC), 2) AS amount;
-- 10.01
~~~

Accounting policies may mandate different rounding rules, such as *round half to even* (banker's rounding at exact midpoints). This policy must be defined and implemented consistently across the DB, application, and payment systems; never assume `ROUND` behaves identically across all DBMSs and data types.

### 3.4. "Exact Numbers" Still Have Limits

`DECIMAL(p, s)` stores decimal values accurately **within its configured precision and scale**. This does not mean every operation yields a finite decimal result. For instance, `1 / 3` has a non-terminating decimal expansion; the DBMS must choose a result precision/scale or round when casting back to a storage column. Multiplying several large values can also produce a result requiring more digits than the destination column.

Therefore, when designing monetary storage, decide on:

1. **Storage unit:** dollars, cents, VND, reward points, or micro-units.
2. **Storage scale:** e.g., `DECIMAL(19, 4)` if four decimal places are required.
3. **Rounding point:** per line item, per tax type, or after aggregation.
4. **Rounding rule:** according to legal/business requirements for each currency and transaction type.
5. **Maximum range:** maximum total amount and whether summing many lines could overflow precision.

In particular, not all currencies use the same number of decimal places in settlement. Do not apply a blanket assumption that "every currency has two decimal places."

## 4. Floating-Point Numbers: REAL, FLOAT, DOUBLE PRECISION

### 4.1. Approximate Storage Instead of Decimal Exactness

Floating-point types in many DBMSs are based on binary representations similar to IEEE 754. They store values using components corresponding to **sign, significand**, and **exponent**. This lets them represent very large or very small numbers in a usually fixed storage footprint, while retaining only a finite number of significant digits.

| Common Type | Typical Storage Size | Approximate Precision under IEEE 754 | Notes |
| --- | ---: | --- | --- |
| `REAL` | 4 bytes | About 6–7 significant decimal digits | Single-precision floating point |
| `DOUBLE PRECISION` | 8 bytes | About 15–16 significant decimal digits | Double-precision floating point |
| `FLOAT` or `FLOAT(p)` | DBMS-dependent | Depends on system and precision parameter | May map to REAL or DOUBLE |

Widths, ranges, `FLOAT(p)` mapping, and special values (`NaN`, infinity) vary across SQL dialects. Never assume `FLOAT` means "64-bit double" in every database.

### 4.2. Why Might 0.1 + 0.2 Not Equal 0.3?

The decimal fraction `0.1` has no finite binary representation, just as `1/3` has no finite decimal representation. When storing it in binary floating point, the DBMS picks the closest representable binary number within the type's precision.

In PostgreSQL, you can observe:

~~~sql
SELECT
    CAST(0.1 AS DOUBLE PRECISION)
      + CAST(0.2 AS DOUBLE PRECISION)
      = CAST(0.3 AS DOUBLE PRECISION) AS float_equal,
    CAST(0.1 AS NUMERIC(10, 2))
      + CAST(0.2 AS NUMERIC(10, 2))
      = CAST(0.3 AS NUMERIC(10, 2)) AS decimal_equal;
~~~

In a typical IEEE 754 binary environment, `float_equal` evaluates to `FALSE` while `decimal_equal` evaluates to `TRUE`. Client formatting of floating-point results may round the displayed text to `0.3`, hiding the underlying discrepancy. This is a property of binary numeric representation, **not a bug specific to SQL**.

To compare two approximate measurement results, pick a **tolerance** suited to the unit and value range:

~~~sql
-- Deliberate example using an absolute tolerance in a small value range.
SELECT
    ABS(
        CAST(0.1 AS DOUBLE PRECISION) +
        CAST(0.2 AS DOUBLE PRECISION) -
        CAST(0.3 AS DOUBLE PRECISION)
    ) < 1e-9 AS approximately_equal;
~~~

`1e-9` in the example is purely illustrative. With real data, choose an **absolute and/or relative tolerance** based on value magnitude, sensor accuracy, business requirements, and error accumulation risk. No single fixed epsilon fits every measurement.

### 4.3. Accumulated Error and Order of Operations

With floating-point numbers, adding and multiplying many values introduces rounding error. Even:

~~~text
(a + b) + c
~~~

and

~~~text
a + (b + c)
~~~

do not necessarily yield bit-for-bit identical results in finite-precision floating point. A DBMS may use parallel execution plans or different aggregation orders, leading to tiny differences when computing `SUM` over a float column in some cases.

This matters especially when:

- Comparing a computed result directly with a decimal literal using `=`.
- Summing many monetary amounts in `FLOAT` and expecting exact matches down to the smallest unit.
- Operating on very large and very small numbers together, where small values can be absorbed due to limited significant digits.
- Converting back and forth between `DECIMAL` and `FLOAT` while expecting every decimal digit to survive.

For measurements or science, error is an inherent part of the domain; model it and set tolerances. For ledgers and financial reconciliation, prefer exact decimals or an integer design in the smallest currency unit.

## 5. Practice with a Table Containing All Three Type Families

The following example uses PostgreSQL to make types explicit; when running on another DBMS you may need to adjust type names or boolean/literal syntax, though the classification principles remain identical.

~~~sql
CREATE TABLE catalog_items (
    item_id            BIGINT PRIMARY KEY,
    sku                VARCHAR(30) NOT NULL UNIQUE,
    stock_units        INTEGER NOT NULL CHECK (stock_units >= 0),
    unit_price         NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    shipping_weight_kg DOUBLE PRECISION
);

INSERT INTO catalog_items (
    item_id, sku, stock_units, unit_price, shipping_weight_kg
)
VALUES
    (1, 'PEN',     10,   12500.25, 0.015),
    (2, 'MONITOR',  3, 3450000.00, 4.830),
    (3, 'CABLE',    0,   59000.10, 0.075);
~~~

Column meanings:

- `item_id` uses `BIGINT` because it can grow substantially over time.
- `stock_units` uses `INTEGER`; `CHECK` prevents negative values, and `NOT NULL` prevents missing counts.
- `unit_price` uses `NUMERIC(12,2)` to hold monetary prices at a two-decimal scale for **this example**.
- `shipping_weight_kg` uses `DOUBLE PRECISION` to store approximate measurements; the column allows `NULL` if not yet weighed.

Compute total inventory value per item:

~~~sql
SELECT
    sku,
    stock_units,
    unit_price,
    stock_units * unit_price AS inventory_value
FROM catalog_items
ORDER BY item_id;
~~~

| sku | stock_units | unit_price | inventory_value |
| --- | ---: | ---: | ---: |
| PEN | 10 | 12500.25 | 125002.50 |
| MONITOR | 3 | 3450000.00 | 10350000.00 |
| CABLE | 0 | 59000.10 | 0.00 |

Total inventory value:

~~~sql
SELECT SUM(stock_units * unit_price) AS total_inventory_value
FROM catalog_items;
-- 10475002.50
~~~

Multiplying an integer quantity by a `NUMERIC` price produces an arithmetic result governed by the DBMS's type rules. When writing cross-DBMS queries or storing results into another column, verify the result type and scale rather than looking only at displayed text.

Calculate the average weight of products **that have measurements**:

~~~sql
SELECT AVG(shipping_weight_kg) AS average_weight_kg
FROM catalog_items
WHERE shipping_weight_kg IS NOT NULL;
~~~

`AVG` over `DOUBLE PRECISION` returns an approximate value; displayed digits may vary by SQL client. If no measurement exists, `NULL` does not mean the weight is `0`; automatically substituting `0` would skew the average downward.

## 6. Combining Multiple Types in One Expression

### 6.1. Explicit Casting with CAST

SQL can perform **implicit conversion** in certain operations, but each DBMS follows different rules. When you need consistent semantics, use `CAST(expression AS type)`.

~~~sql
-- PostgreSQL: integer division vs. decimal division
SELECT
    7 / 2 AS quotient_integer,
    CAST(7 AS NUMERIC(10, 2)) / 2 AS quotient_decimal;
~~~

The first result is `3` under PostgreSQL integer division; the second represents `3.5` as a decimal type. `CAST` runs **before** division, so it selects the desired arithmetic operation. If you cast **after** integer division, the fractional part is already lost:

~~~sql
SELECT CAST(7 / 2 AS NUMERIC(10, 2)) AS too_late;
-- PostgreSQL: 3.00, not 3.50
~~~

Note that casting from float to decimal does not restore decimal precision that was already lost. If the source is already approximate, casting only chooses how to represent or round the existing value.

### 6.2. Aggregations and Result Types

`SUM`, `AVG`, and `COUNT` may return a type different from the input column's type. For instance, PostgreSQL typically returns `BIGINT` when running `SUM` on an `INTEGER` column, and `NUMERIC` when running `SUM` on a `BIGINT` column; `AVG` on integers returns `NUMERIC`. This reduces overflow or truncation risk in certain operations, but it is not an identical rule across all DBMSs.

~~~sql
SELECT
    COUNT(*) AS number_of_items,
    SUM(stock_units) AS all_units,
    AVG(unit_price) AS average_price
FROM catalog_items;
~~~

Distinguish between **stored column type**, **intermediate expression type**, and **function return type**. When sums can grow very large, consult your DBMS documentation for value ranges and overflow rules.

### 6.3. Comparing and Filtering Numbers

For an exact decimal column:

~~~sql
SELECT sku, unit_price
FROM catalog_items
WHERE unit_price = 59000.10;
~~~

`59000.10` is a decimal literal in PostgreSQL and can be compared accurately against `unit_price NUMERIC(12,2)`. For a float column holding measurements, avoid assuming a computed expression will exactly equal a decimal literal:

~~~sql
-- Appropriate when the real requirement is falling within a weight range.
SELECT sku, shipping_weight_kg
FROM catalog_items
WHERE shipping_weight_kg >= 0.07
  AND shipping_weight_kg < 0.08;
~~~

The measurement range can be chosen from business meaning. Indexing and predicate structure also matter for large tables, but the primary decision remains data type selection and comparison correctness.

## 7. Common Pitfalls

| Pitfall | Cause | Mitigation |
| --- | --- | --- |
| Using `FLOAT` for unit prices and getting off-by-a-few-units totals | Decimal fractions do not always have exact binary representations | Use `DECIMAL/NUMERIC` at business scale or integer minor currency units |
| `5 / 2` evaluates to `2` instead of `2.5` in PostgreSQL | Division of two integers | `CAST` at least one operand to decimal before dividing |
| `NUMERIC(5,2)` cannot store `1000.00` | Only allows three integer digits | Increase precision or adjust the business domain |
| Casting `DOUBLE PRECISION` to `DECIMAL` expecting to recover original digits | The float source was already approximated | Store the original data as decimal if decimal exactness is needed upfront |
| Comparing `a + b = c` on float columns | Rounding errors across operations | Use a justified tolerance or range check |
| Using `SMALLINT` for an unbounded counter | Overflows the integer range | Estimate growth and choose `INTEGER/BIGINT` |
| Using `COALESCE(weight, 0)` without a business rule | Confuses "unmeasured" with "measured as 0" | Keep `NULL` and display an unmeasured status |
| Using scale-2 decimal for every currency | Minor unit digits vary by currency and business | Specify currency unit, currency code, precision/scale, and rounding policy |
| Trusting a float's printed output as its exact internal value | Drivers/tools may round when formatting | Use appropriate checks and understand storage types |

## 8. Choosing a Numeric Type from Requirements

Before creating a column, answer these questions:

1. Does the data allow a fractional part? If **no**, choose an integer family type.
2. If it has a fractional part, must it be **exact in decimal digits** or can it accept **representation error**? If reconciliation is required, choose decimal.
3. What are the expected min/max values, including after several years of growth? The domain must fit comfortably within the type.
4. How many digits after the decimal point are needed, and at which step does rounding occur? This determines `scale` and calculation policy.
5. Can values be unknown? Distinguish `NULL` from `0`, and add `CHECK` constraints where appropriate.
6. What types carry the data across JDBC, ORM, APIs, or external systems? Preserve value fidelity across every layer.

Selection guidelines:

| Data | Type to Consider | Rationale |
| --- | --- | --- |
| Item quantity | `INTEGER` + `CHECK (quantity >= 0)` | No fractional part; non-negative constraint |
| ID with potential for huge growth | `BIGINT` | Wide integer range |
| Product price | `DECIMAL(p, s)` / `NUMERIC(p, s)` | Exact decimal digits required within declared scale |
| Monetary amount in smallest unit, fixed rule | `BIGINT` (e.g., total cents) | Exact integer; must standardize unit and prevent overflow |
| Tax rate needing 4–6 decimal places | `DECIMAL(p, 4)` or `DECIMAL(p, 6)` | Controlled precision and rounding |
| Sensor reading | `DOUBLE PRECISION` | Approximate data, wide dynamic range |
| Statistical simulation output | `DOUBLE PRECISION` | Supports approximate double-precision computation |

**There is no rule that "DECIMAL is always better than FLOAT."** Exact decimals fit decimal quantities that must be preserved by convention, while floats fit measurements and approximate math. Decimal types can consume more CPU/storage than floats in some systems and workloads, yet decisions should prioritize correctness first and benchmark real performance second.

## 9. When a Java Application Exchanges Numeric Data with SQL

With Java and JDBC, application-layer numeric types must preserve the column's meaning:

- `INTEGER` is usually read/written via `int`, or `Integer` when nullable; `BIGINT` via `long`/`Long` within Java's range.
- `DECIMAL/NUMERIC` should usually be read/written via `java.math.BigDecimal` to preserve exact decimal digits; never route through `double` if preserving monetary amounts.
- `REAL/DOUBLE PRECISION` are typically read/written via `float/double` or their wrapper classes when aligned with JDBC types and business needs.

Example of passing a monetary input meaningfully:

~~~java
import java.math.BigDecimal;
import java.sql.PreparedStatement;

BigDecimal price = new BigDecimal("12500.25"); // Constructed from an exact decimal string

// PreparedStatement ps has been created for SQL with a placeholder (?):
ps.setBigDecimal(1, price);
~~~

When constructing `BigDecimal` from a `double` literal like `new BigDecimal(0.1)`, the `double` already carries binary approximation error. To represent the decimal value `0.1`, use `new BigDecimal("0.1")` or an API intentionally converting the display form like `BigDecimal.valueOf(0.1)` as appropriate. `BigDecimal` also has its own scale and rounding modes: align them with your SQL rules.

When passing numbers through JSON, JavaScript, or analytics pipelines, check whether any step converts decimals into binary floating-point numbers. Defining a SQL column as `DECIMAL` cannot guarantee exactness if an upstream layer already lost precision before writing to the DB.

## 10. Practice Exercises

These exercises use PostgreSQL and the `catalog_items` table from Section 5, without modifying data.

### Exercise 1 — Choosing Types for Three Columns

A table needs to store: the number of enrolled students, tuition fees in currency, and benchmark execution time measured in seconds with millisecond-level noise. Propose suitable type families.

**Hint:** student count is `INTEGER` or `BIGINT` depending on scale; tuition uses `DECIMAL/NUMERIC` per currency rules; measured duration is an approximate physical quantity so `DOUBLE PRECISION` fits (or decimal if product specifications mandate exact fixed millisecond storage).

### Exercise 2 — Division Before and After CAST

Predict the result of both columns in PostgreSQL:

~~~sql
SELECT
    CAST(9 / 4 AS NUMERIC(10, 2)) AS late_cast,
    CAST(9 AS NUMERIC(10, 2)) / 4 AS early_cast;
~~~

**Answer:** `late_cast = 2.00` because `9 / 4` performs integer division first; `early_cast` yields `2.25` because the operand is cast to decimal before dividing.

### Exercise 3 — Precision and Scale

How many digits does `DECIMAL(6,2)` allow in the integer part? Can it store `9999.99` and `10000.00`?

**Answer:** it allows at most four integer digits. `9999.99` fits; `10000.00` exceeds precision because the integer part has five digits.

### Exercise 4 — Total Inventory Value

Write a query to calculate the total value of inventory in stock (quantity multiplied by unit price). What is the result?

~~~sql
SELECT SUM(stock_units * unit_price) AS total_value
FROM catalog_items;
~~~

**Answer:** `10475002.50`. In this query, inventory value is computed from an integer quantity and a `NUMERIC` unit price, satisfying exact decimal requirements.

### Exercise 5 — Understanding Floating-Point Numbers

Why might the expression adding two `DOUBLE PRECISION` values representing `0.1` and `0.2` not equal the `DOUBLE PRECISION` representation of `0.3`?

**Hint:** all three are the closest representable binary approximations; the addition can round to a binary result different from the closest representation of `0.3`. Use exact decimals when decimal equality is required, or use an appropriate tolerance criterion for measurement data.

### Exercise 6 — Spotting Rounding Overflow Risks

A `NUMERIC(5,2)` column is about to receive the value `999.995` in PostgreSQL. Why does this value trigger an error even though it initially appears to have only three integer digits?

**Answer:** rounding to two decimal places produces `1000.00`, which requires four integer digits and overflows `NUMERIC(5,2)`. Increase precision if the business permits that value.

## 11. Summary

In SQL, **integers** store exact whole numbers within a bounded range; **`DECIMAL/NUMERIC`** store exact decimal values within their designed precision and scale; **`REAL/FLOAT/DOUBLE PRECISION`** store approximate values with floating-point error, suited for measurements and scientific computing. Choose types based on data meaning, value domain, required precision, rounding rules, and application interoperability. When writing expressions, always pay attention to **operand types before evaluation**, result types, `NULL` handling, and differences across DBMSs.
