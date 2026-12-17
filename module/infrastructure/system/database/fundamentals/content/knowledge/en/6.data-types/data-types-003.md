# Exact Decimals and Floating-Point Numbers

Suppose a sales system stores a unit price of **19.99** and a purchase quantity of **3**. When calculating the bill, the application needs the exact result **59.97** under an agreed rounding policy. Meanwhile, a temperature monitoring system might record **23.687514°C** from a sensor and tolerate a certain measurement error. Both problems use "numbers with fractional parts," yet their representation and calculation requirements differ greatly.

In databases, the common choice is between:

- **Exact decimal:** `DECIMAL` or `NUMERIC` types; suitable for prices, taxes, unit prices, fixed-granularity quantities, and values needing explicit rounding rules.
- **Floating-point:** types like `REAL`, `DOUBLE PRECISION`, or `FLOAT` depending on the DBMS; better suited for measurements, simulations, scientific calculations, and wide-ranging quantities where representation error is acceptable.

This lesson belongs to the **Data Types** chapter in the **DATABASE_FUNDAMENTALS** module. Choosing the right numeric type is foundational for designing tables and integrity constraints, writing reliable SQL, handling transactions, and avoiding discrepancies when aggregating data in operational systems or data warehouses.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **exact decimal** and **binary floating-point** representations.
2. Correctly read the two parameters **precision** and **scale** in `DECIMAL(p, s)` / `NUMERIC(p, s)`.
3. Understand why `0.1 + 0.2` may not equal `0.3` in floating-point arithmetic.
4. Select appropriate data types for currency, quantities, measurements, exchange rates, and analytical data.
5. Recognize common pitfalls in numeric comparisons, rounding, casting, and data transfer between applications and the DBMS.
6. Write SQL queries demonstrating these behaviors and explain their results.

## 2. "Has a Decimal Point" Does Not Mean "Stored Exactly"

In base-10 (decimal), we write:

\[
0.1 = \frac{1}{10},\qquad
0.2 = \frac{2}{10},\qquad
0.1+0.2=0.3.
\]

Computers store numbers using a finite number of bits or digits. The difference lies in the **base** and **how precision is allocated**:

- **Exact decimal:** stores numbers based on base-10 digits or an equivalent representation, allowing finite decimal values like `0.1` and `19.99` to be represented exactly within the type's limits.
- **Binary floating-point:** uses bits for the *significand/mantissa* and exponent to approximate a real number. Many common decimal fractions cannot be represented exactly as a finite sum of powers of `1/2`.

For instance, `0.125 = 1/8` has a finite binary representation `0.001₂`. However, `0.1 = 1/10` has an infinitely repeating binary expansion; a floating-point number with finite bits must **round to an approximate value**.

This does not mean floating-point is "wrong" or useless. It is a very efficient representation when minor inaccuracies are acceptable and fast computation across a wide dynamic range is required.

## 3. Exact Decimals: DECIMAL and NUMERIC

### 3.1. Structure of `DECIMAL(p, s)`

In many SQL systems, `DECIMAL` and `NUMERIC` are used for exact decimal data. Common declarations:

~~~sql
amount NUMERIC(12, 2)
-- or
amount DECIMAL(12, 2)
~~~

Where:

- **`p` – precision:** total number of significant decimal digits allowed, on both sides of the decimal point.
- **`s` – scale:** declared number of digits after the decimal point.
- When `0 <= s <= p`, the maximum number of digits before the decimal point is typically **`p - s`**.

For example, `NUMERIC(12, 2)` holds at most **12 digits**: up to **10 integer digits** and **2 fractional digits**. The largest positive representable value is `9,999,999,999.99`, not `999,999,999,999.99`.

| Declaration | Max Integer Digits | Declared Fractional Digits | Illustrative Valid Values |
|---|---:|---:|---|
| `NUMERIC(5, 2)` | 3 | 2 | `999.99`, `-12.34` |
| `DECIMAL(12, 2)` | 10 | 2 | `199999.99`, `0.01` |
| `NUMERIC(14, 4)` | 10 | 4 | `19.9950`, `0.0001` |
| `NUMERIC(7, 6)` | 1 | 6 | `0.075000`, `1.000000` |

**Precision is not the number of digits before the decimal point.** For instance, `NUMERIC(7, 6)` fits ratios needing up to six decimal places, though a `CHECK` is still required if the ratio must stay within `[0, 1]`.

### 3.2. Within What Scope Is It Exact?

"Exact" here means **finite decimal values within the representable range are stored accurately in base-10**, without introducing binary conversion error like standard floats.

For example, with `NUMERIC(12,2)`:

- `19.99` is represented exactly with two decimal places.
- `19.99 + 0.01 = 20.00` computes using exact decimal arithmetic.
- `19.999` has more fractional digits than the declared scale and may **be rounded on write** per DBMS policy.
- A value with more integer digits than `p - s` goes **out of range**, raising an error instead of storing the original number.

Even division between two exact numbers can produce a non-terminating decimal:

\[
\frac{1}{3}=0.333333\ldots
\]

A DBMS cannot store infinitely many digits; the result must be bounded or rounded according to implementation precision and arithmetic rules. Therefore, **"exact decimal" does not mean "every arithmetic operation yields an infinitely exact result."**

### 3.3. Testing Behavior in PostgreSQL

SQL examples in this lesson use **PostgreSQL**. Syntax, rounding rules, and `precision/scale` limits may differ in MySQL, SQL Server, SQLite, or other systems.

~~~sql
-- Exact decimal addition.
SELECT
    0.1::NUMERIC + 0.2::NUMERIC AS exact_sum,
    (0.1::NUMERIC + 0.2::NUMERIC = 0.3::NUMERIC) AS equal_to_03;
~~~

In PostgreSQL, `exact_sum` is `0.3` and `equal_to_03` is `true`.

~~~sql
-- Casting to scale 2 can round the value.
SELECT
    12.345::NUMERIC(6, 2) AS rounded_positive,
    (-12.345)::NUMERIC(6, 2) AS rounded_negative;
~~~

In PostgreSQL, the results are `12.35` and `-12.35`, respectively. On exact half-unit ties at the dropped digit, PostgreSQL `NUMERIC` typically rounds **away from zero**. Tie-breaking behavior must be verified against the actual DBMS and business rules.

A value can overflow **after rounding**:

~~~sql
-- Error example: NUMERIC(5, 2) holds at most 999.99.
SELECT 999.995::NUMERIC(5, 2);
~~~

PostgreSQL attempts to round to two decimal places (`1000.00`), which requires four integer digits and exceeds the three-digit limit; this statement raises a numeric overflow error.

### 3.4. Storage and Performance

`NUMERIC/DECIMAL` types can require more storage and more expensive arithmetic than fixed-width floating-point numbers. In return, they provide decimal semantics critical for money, taxes, unit prices, or quantities with fixed quantization rules.

Do not pick a type based solely on "which is faster." For critical data, **result correctness, rounding rules, and integrity checks** must be established first; performance is then evaluated against actual data volume and queries.

## 4. Floating-Point Numbers: REAL, FLOAT, and DOUBLE PRECISION

### 4.1. Representation Mechanism

Binary floating-point numbers can be approximated conceptually as:

\[
x=(-1)^{\text{sign}}\times \text{significand}\times 2^{\text{exponent}}
\]

Some bits represent the sign, some represent the **exponent**, and the rest provide **significand precision**. Because bits are finite, a computer stores only a discrete set of values; values falling between two representable numbers are rounded.

Common types:

| Common SQL Type | Typical Representation | Approximate Precision | Remarks |
|---|---|---|---|
| `REAL` | IEEE 754 binary32 (32-bit) | ~6–7 significant decimal digits | Smaller footprint, larger relative representation error. |
| `DOUBLE PRECISION` | IEEE 754 binary64 (64-bit) | ~15–17 significant decimal digits | Usually preferred for measurements/math needing higher precision than `REAL`. |
| `FLOAT(p)` | Varies by DBMS and `p` interpretation | Depends on configuration/implementation | **Do not** assume `FLOAT` is an exact decimal or always the same size across systems. |

These figures describe **common** IEEE 754 implementations; consult the specific DBMS documentation. Saying "15–17 digits" also does not guarantee that every 15-digit decimal is represented exactly.

### 4.2. Why Can `0.1 + 0.2 = 0.3` Return False?

Force PostgreSQL to compute using `DOUBLE PRECISION`:

~~~sql
SELECT
    0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
        AS approximate_sum,
    (
      0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
      = 0.3::DOUBLE PRECISION
    ) AS exact_float_comparison;
~~~

With standard 64-bit binary floating-point, the sum evaluates close to `0.30000000000000004`, and exact equality with the float representation of `0.3` returns **false**. How a DBMS *displays* numbers may round trailing digits, so seeing `0.3` printed does not prove two values have identical bits.

Note: in PostgreSQL, literals like `0.1` typically start out on the `numeric` decimal path; `::DOUBLE PRECISION` is needed to demonstrate floating-point arithmetic. Conversely:

~~~sql
SELECT
    0.1::NUMERIC + 0.2::NUMERIC = 0.3::NUMERIC
        AS exact_decimal_comparison;
~~~

returns `true` in the example.

**The takeaway is not "floats always calculate wrong."** Floats compute on **representable approximations** according to defined rounding rules. For measurements that already have input error, a tiny representation discrepancy may have no impact on practical conclusions.

### 4.3. Relative Precision and Value Magnitude

When values vary widely in magnitude, the gap between adjacent representable floats near them also changes. Under fixed significand precision, larger numbers have a larger **absolute resolution step**.

Example with standard `DOUBLE PRECISION`:

~~~sql
SELECT
    10000000000000000::DOUBLE PRECISION
      + 1::DOUBLE PRECISION AS result_with_one;
~~~

The returned value can remain `10000000000000000`: adding one unit to a sufficiently large number **makes no representable difference** at binary64 precision.

Compare this with `NUMERIC` when sufficient precision is available without overflow:

~~~sql
SELECT 10000000000000000::NUMERIC + 1::NUMERIC
    AS exact_result;
~~~

The exact decimal result is `10000000000000001`.

### 4.4. Operation Order Can Alter Results

For mathematical real numbers:

\[
(a+b)+c=a+(b+c)
\]

Because floating-point operations round after each step, addition is **not necessarily associative** in practice:

~~~sql
SELECT
    (
      (1e16::DOUBLE PRECISION + (-1e16)::DOUBLE PRECISION)
        + 1::DOUBLE PRECISION
    ) AS left_grouping,
    (
      1e16::DOUBLE PRECISION
        + ((-1e16)::DOUBLE PRECISION + 1::DOUBLE PRECISION)
    ) AS right_grouping;
~~~

On standard binary64 representation, `left_grouping` gives `1` whereas `right_grouping` gives `0`. Thus, changing execution plans, summation order, parallel aggregation, or intermediate steps can **slightly shift floating-point results**, especially when summing many large and small numbers or nearly cancelling terms.

### 4.5. Comparing Floats Using Tolerances

When checking whether two results are **numerically close**, use a tolerance rule chosen for the problem instead of exact `=`:

\[
|a-b|\ \leq\ \max\left(
\varepsilon_{\mathrm{abs}},
\varepsilon_{\mathrm{rel}}\times\max(|a|,|b|)
\right)
\]

Where:

- `ε_abs` (*absolute tolerance*) handles values near 0.
- `ε_rel` (*relative tolerance*) bounds error relative to value magnitude.
- Thresholds must be chosen based on **units, sensor resolution, and business requirements**; there is no single epsilon valid for every system.

Example using a very small absolute tolerance:

~~~sql
SELECT ABS(
         (0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION)
           - 0.3::DOUBLE PRECISION
       ) < 1e-12::DOUBLE PRECISION AS close_enough;
~~~

The result is typically `true`. However, **tolerances are inappropriate for primary keys, checking identifier equality, or patching monetary math**; those cases need numeric types and comparison rules that are exact per business requirements.

### 4.6. Additional Limitations

- **Overflow:** a result whose magnitude exceeds representable bounds; behavior may be an error or infinity depending on the DBMS and operation.
- **Underflow:** results very close to 0 can lose precision or round to 0.
- **`NaN` and infinity:** some floating-point implementations support special values; comparison, sorting, and storage rules are not completely uniform across products.
- **Casting to exact types after computation:** casting an already-skewed float result to `NUMERIC` cannot recover lost original information. Convert from the **original decimal source** if exact storage is required.

## 5. Summary Comparison

| Criterion | `DECIMAL` / `NUMERIC` | `REAL` / `DOUBLE PRECISION` |
|---|---|---|
| **Purpose** | Exact finite decimal representation within type bounds | Approximate representation across a wide magnitude range |
| **Common mechanism** | Decimal arithmetic with declared precision/scale or implementation limits | Binary floating-point arithmetic with finite significand precision |
| **Value `0.1`** | Can be stored exactly | Usually stored as a binary approximation |
| **`p, s`** | Meaningful via precision/scale declaration | Different meaning; float precision is typically in bits |
| **Operation results** | Finite add/sub/mul can be exact in range; division may require rounding | Subject to rounding error and evaluation order |
| **Equality comparison** | Suitable when values share a normalized decimal convention | Do not assume two nearly equal computed results satisfy `=` |
| **Storage & performance** | Often variable-sized, potentially higher compute cost | Common fixed sizes, efficient for heavy numerical math |
| **Best suited for** | Prices, money, taxes, ratios needing explicit decimal places | Temperatures, coordinates, simulations, measurements, scientific analytics |
| **Key risks** | Mis-sized `p,s`, post-rounding overflow, inconsistent rounding policies | Binary error, loss of significant digits, exact equality checks, aggregation order |

## 6. Choosing Types Based on Business Semantics

Do not pick `FLOAT` just because you see a decimal point, nor does every number require `NUMERIC`. Examine **where the value comes from, what error is acceptable, and how it will be used**.

| Data Field | Typically Suitable Choice | Rationale |
|---|---|---|
| Product unit price | `NUMERIC(14, 4)` or business-defined scale | Prices and fractional pricing carry decimal meaning; may need >2 digits before invoice rounding. |
| Transaction total | `NUMERIC(18, 2)` when currency and rounding allow 2 decimals | Needs exact summing, validation, and reconciliation within defined bounds. |
| Money in minor units | `BIGINT` when unit is fixed and clearly bounded | Another exact option; e.g., storing **đồng** or **cents**, while tracking currency code. |
| Tax/discount rate | `NUMERIC(9, 6)` or suitable scale | Limits error prior to rounding monetary amounts; add range checks. |
| Foreign exchange rate | `NUMERIC(p, s)` with sufficient scale for the workflow | Intermediate calculations often need more digits than displayed amounts. |
| Sensor temperature | `DOUBLE PRECISION` or `REAL` per requirements | Measurements inherently carry sensor error; balance resolution, space, and speed. |
| Coordinates, simulations, numerical math | `DOUBLE PRECISION` in many applications | Value range and numerical operations dominate; define error thresholds. |
| Order IDs, record counts | `INTEGER` / `BIGINT` | Integers or identifiers; avoid floats that lose precision on large values. |

### 6.1. Decision Flowchart

~~~mermaid
flowchart TD
    A["Value to store"] --> B{"Is it an identifier<br/>or integer count?"}
    B -->|Yes| C["INTEGER / BIGINT<br/>with proper constraints"]
    B -->|No| D{"Needs exact decimal steps /<br/>reconciliation?"}
    D -->|Yes| E["DECIMAL / NUMERIC<br/>choose p, s and rounding rules"]
    D -->|No| F{"Measurement / computation<br/>tolerating approximation?"}
    F -->|Yes| G["REAL / DOUBLE PRECISION<br/>evaluate precision"]
    F -->|Unclear| H["Clarify unit, range,<br/>error tolerance, and usage"]
~~~

**Never choose a type before knowing the unit.** For instance, "total = 1500" does not tell you whether that is 1,500 đồng, 1,500 cents, or 1,500 of another currency. If the system supports multiple currencies, store the **currency code** and explicit conversion/rounding policies.

## 7. Practical Example: Invoices and Sensors

### 7.1. Designing an Invoice Table with NUMERIC

Suppose an invoice line permits three decimal places for quantity, needs four decimal places for unit price, and stores tax rate as a ratio from 0 to 1.

~~~sql
CREATE TABLE invoice_lines (
    line_id    BIGINT PRIMARY KEY,
    quantity   NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 4) NOT NULL CHECK (unit_price >= 0),
    tax_rate   NUMERIC(7, 6) NOT NULL
               CHECK (tax_rate BETWEEN 0 AND 1)
);

INSERT INTO invoice_lines (line_id, quantity, unit_price, tax_rate)
VALUES
    (1, 3.000, 19.9950, 0.080000),
    (2, 2.000, 10.1000, 0.100000);
~~~

Compute each line's total, rounding at the final step under an **illustrative convention** of two decimal places:

~~~sql
SELECT
    line_id,
    quantity,
    unit_price,
    tax_rate,
    quantity * unit_price AS subtotal_before_tax,
    ROUND(quantity * unit_price * (1 + tax_rate), 2)
        AS total_with_tax
FROM invoice_lines
ORDER BY line_id;
~~~

For line 1:

\[
\text{Subtotal}=3.000 \times 19.9950=59.9850
\]

\[
\text{With tax}=59.9850 \times 1.080000
=64.7838 \xrightarrow{\text{round to 2 digits}} 64.78
\]

This illustrates why you **should not round unit prices too early**. Rounding `19.9950` to `20.00` before multiplying by quantity changes the result. In real systems, line-level vs. invoice-level tax rounding, discount timing, and currency units must follow **accounting/legal regulations and business contracts**; the example shows only one possible calculation.

### 7.2. Sensor Measurement Table with DOUBLE PRECISION

~~~sql
CREATE TABLE sensor_readings (
    reading_id    BIGINT PRIMARY KEY,
    measured_at   TIMESTAMPTZ NOT NULL,
    temperature_c DOUBLE PRECISION NOT NULL
);

INSERT INTO sensor_readings (reading_id, measured_at, temperature_c)
VALUES
    (1, '2026-12-01 08:00:00+07', 23.687514),
    (2, '2026-12-01 08:01:00+07', 23.687519),
    (3, '2026-12-01 08:02:00+07', 23.687510);

SELECT
    COUNT(*) AS readings_count,
    AVG(temperature_c) AS avg_temperature,
    MIN(temperature_c) AS min_temperature,
    MAX(temperature_c) AS max_temperature
FROM sensor_readings;
~~~

Measurements already carry sensor error before entering the DBMS. Thus `DOUBLE PRECISION` is typically appropriate, though **the number of stored digits does not prove instrument accuracy**. When displaying an average to `0.1°C`, rounding can be applied at the presentation layer as required.

### 7.3. Do Not Cast Arbitrarily

~~~sql
-- Keep calculations in the decimal domain before formatting the result.
SELECT ROUND(
    (19.9950::NUMERIC * 3::NUMERIC) * 1.08::NUMERIC,
    2
) AS total_decimal;

-- Casting intermediate values to DOUBLE PRECISION
-- introduces floating-point representation error.
SELECT (
    19.9950::DOUBLE PRECISION * 3::DOUBLE PRECISION
) * 1.08::DOUBLE PRECISION AS total_float;
~~~

The two queries may display nearly identical outputs, yet they **do not share the same representation guarantees**. Never use `total_float` for reconciliation as an exact monetary value.

## 8. Common Design and Query Mistakes

### 8.1. Using Exact Equality with Floats

~~~sql
-- Surprising due to binary representation error.
SELECT 0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
       = 0.3::DOUBLE PRECISION AS exactly_equal;
~~~

For measurements, choose an appropriate tolerance. For money, use exact decimal types or integer minor units **from the start**, rather than patching things with an arbitrary epsilon.

### 8.2. Misunderstanding `NUMERIC(p, s)` as "Stores Anything"

`NUMERIC(6, 2)` cannot hold arbitrarily many integer digits; it holds at most four digits before the decimal point. Moreover, extra fractional digits can be rounded. Estimate **maximum, minimum, fractional digits, and intermediate results**.

### 8.3. Inconsistent Rounding Across Layers

An application might calculate totals before writing to the DBMS, the DBMS might recalculate during aggregation, and reporting tools might round again. If each layer applies different rules, discrepancies appear.

Specify clearly:

1. **Storage unit:** đồng, cents, measurement unit, or ratio.
2. **Intermediate precision:** how many digits are preserved during multiplication/division.
3. **Rounding point:** per invoice line, per tax line, per invoice total, or at display time.
4. **Rounding rule:** half away from zero, half to even, floor/truncation, or another policy.
5. **Reconciliation rule:** both systems must compare in identical units at identical steps.

### 8.4. Losing Type Semantics Over APIs

An application reading monetary amounts from JSON using binary floating-point numbers can **corrupt the value before writing** `NUMERIC`. For example, standard JavaScript `Number` uses binary64, not exact decimal.

Common options include:

- Passing monetary amounts as **integer minor units** with currency code and unit conventions.
- Passing decimal values as **strings under an explicit format contract** (e.g., `"19.99"`), parsed by an exact decimal library/parser on the receiver.
- Using serializers/drivers that natively preserve decimal types without silently coercing to floats.

None of these options automatically enforces all business constraints. You still need checks on range, sign, currency code, and precision.

### 8.5. Using FLOAT for Keys, Counts, or UNIQUE Constraints

Identifiers and record counts should use integer types like `BIGINT` where appropriate. Floats cannot distinguish all distinct large integers; using floats for keys or counts causes lookup and reconciliation bugs.

### 8.6. Assuming Every DBMS Handles DECIMAL Like PostgreSQL

DBMS products differ in `p,s` limits, rounding modes, cast syntax, division semantics, literal handling, and return types of `SUM/AVG`. For example, SQLite uses *type affinity*, so writing `DECIMAL(10,2)` does not automatically confer the same fixed-decimal guarantees as PostgreSQL or a DBMS with a true DECIMAL type.

When migrating systems, test **actual column types, constraints, drivers, queries, and boundary arithmetic**, rather than merely keeping the DDL type text unchanged.

## 9. Pre-Production Verification Checklist

Before finalizing the type for a numeric attribute:

| Check Question | Why Ask It |
|---|---|
| What **quantity** and **unit** does the value represent? | Avoid storing money, percentages, or measurements as unitless numbers. |
| What are the minimum and maximum bounds? | Size type limits and `precision` sufficiently to prevent overflow. |
| How many digits after the decimal point are needed? | Choose suitable `scale` or float resolution. |
| Is **exact reconciliation** required or is approximation acceptable? | Decide between decimal, integer minor units, and float. |
| What calculations happen **before storage** and **before display**? | Prevent premature rounding and precision loss. |
| Which languages/APIs/drivers transport the data? | Verify type conversion and serialization at every boundary. |
| Will the number be filtered, grouped, JOINed, or `UNIQUE`-constrained? | Assess comparison semantics, consistency, and indexing. |
| Might you switch DBMS or run parallel aggregations? | Check operation portability and floating-point sensitivity. |

### Suggested SQL Test Cases

~~~sql
-- 1. Exact decimal
SELECT 0.1::NUMERIC + 0.2::NUMERIC = 0.3::NUMERIC AS decimal_ok;

-- 2. Approximate binary float
SELECT 0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
       = 0.3::DOUBLE PRECISION AS float_equal;

-- 3. Scale rounding
SELECT 12.345::NUMERIC(6, 2) AS scaled_value;

-- 4. Loss of unit resolution at large magnitude
SELECT 10000000000000000::DOUBLE PRECISION
       + 1::DOUBLE PRECISION AS large_plus_one;

-- 5. Inspect literal return type in PostgreSQL
SELECT pg_typeof(0.1) AS literal_type;
~~~

In standard PostgreSQL, the expected outputs are `true`, `false`, `12.35`, a float near `10000000000000000`, and type `numeric`, respectively. Run these on your actual DBMS rather than assuming all engines match.

## 10. Self-Check Questions

**Question 1.** How many integer digits can `unit_price NUMERIC(10, 2)` hold at most? Will `123456789.99` fit?

**Answer:** At most **8** integer digits; `123456789.99` has **9** integer digits and therefore overflows.

**Question 2.** Why can `0.1` be stored exactly in `NUMERIC` yet typically only approximately in `DOUBLE PRECISION`?

**Answer:** `0.1` is a finite decimal fraction but an infinitely repeating binary fraction. A finite-bit float must pick the nearest representable value.

**Question 3.** Which types should be chosen for an invoice total vs. a sensor temperature reading? Explain.

**Hint:** Invoice totals typically use `NUMERIC/DECIMAL` or integer minor units with explicit rounding rules; sensor measurements can usually use `REAL/DOUBLE PRECISION` based on resolution and error requirements.

**Question 4.** Is `ROUND(x, 2)` enough to guarantee correct monetary math in every case?

**Answer:** No. You also need the right representation type, unit definitions, rounding point, rounding policy, tax/discount rules, and safe data transport.

**Question 5.** Can two `SUM` aggregations over the same float dataset running in different orders differ in the last few digits?

**Answer:** Yes. Float addition rounds at each step and is not strictly associative; execution order can affect the result.

**Question 6.** An API sends `"19.995"` to compute a final price. Should it be cast immediately to float and rounded to two decimal places?

**Hint:** Keep exact decimal representation if the currency/unit price requires it; use a decimal parser and apply the agreed rounding policy at the designated step. Converting to float can introduce binary error.

## 11. Takeaways

1. **DECIMAL/NUMERIC** represents finite decimal values accurately **within type limits**; choose `precision`, `scale`, units, and rounding rules carefully.
2. **REAL/DOUBLE PRECISION** approximates real numbers using binary floating-point; ideal for measurements and scientific math, but unsuitable as an exact decimal type for reconciling money.
3. **0.1 + 0.2** may differ from 0.3 under exact float equality; summing many floats can depend on evaluation order.
4. For financial data, consistency must be enforced **end-to-end across input, API, application, DBMS, and reports**, not just via column declarations.
5. Choose types by **semantics and required precision**: integers for IDs/counts, decimal or integer minor units for money, and floats for error-tolerant measurements.
