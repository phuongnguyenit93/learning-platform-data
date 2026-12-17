# Currency, Units of Measurement, and Rules for Storing Numeric Values

> **Chapter:** Data Types  
> **Module:** DATABASE_FUNDAMENTALS

In a retail system, the value `12500` could mean **12,500 VND**, **12,500 USD**, **12.5 kg** under another notation convention, or **12,500 pieces**. A standalone number does not define its meaning. In particular, a small mistake in **numeric type, unit, rounding, or conversion** can cause invoices, inventory, and reports to disagree.

Therefore, database design goes beyond naming a column `amount` or `quantity` and picking an arbitrary numeric type. We must answer: **what does this value measure, in what unit, to what precision, within what valid range, and how will it be calculated?**

This lesson focuses on currency, units of measurement, and storing numeric values in databases. These principles connect directly to relational and non-relational models, column types, keys and constraints, SQL, transactions, concurrent access, indexes, as well as data integration and data warehouse operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **integers**, **exact decimals**, and **approximate floating-point numbers**, and pick the right type for storage.
2. Describe two common approaches for storing money: **integer minor units** and **exact decimals**.
3. Design fields with explicit **currency codes** and **units of measurement**, avoiding adding or comparing values with incompatible units.
4. Explain **precision**, **scale**, **rounding rules**, and **order of operations**.
5. Write tables and SQL queries illustrating monetary calculation, constraint validation, and accurate aggregation.
6. Identify pitfalls in currency conversion, unit conversion, API data exchange, and reporting.

## 1. Numeric Values Must Be Understood in Context

Consider a line item for a rice purchase order:

| Field | Value | Meaning |
|---|---|---|
| `quantity` | `1.250` | Quantity in **kilograms** of rice |
| `unit_code` | `kg` | Unit of `quantity` |
| `unit_price_vnd` | `20000` | Price of **20,000 VND per kg** |
| `line_total_vnd` | `25000` | Line total per system calculation rules |

The business formula is:

\[
\text{Line Total (VND)}
= \text{Quantity (kg)} \times \text{Unit Price (VND/kg)}
= 1.250 \times 20\,000
= 25\,000\ \text{VND}.
\]

Units make the calculation meaningful: **kg × VND/kg = VND**. If a quantity measured in **grams** is multiplied directly by a unit price in **VND/kg**, the result will be off by a factor of **1,000** unless a conversion step is applied.

When defining a numeric field, clarify at least five aspects:

| Aspect | Question | Example |
|---|---|---|
| **Quantity / Dimension** | What does the number describe? | Mass, piece count, monetary amount, ratio |
| **Unit** | What unit is used to measure or price it? | kg, g, VND, USD, % |
| **Resolution** | What is the smallest distinction needed? | 0.001 kg; 1 VND; 0.01 USD |
| **Range** | How large can it get, and can it be negative? | Positive quantities; refunds may carry a negative sign by design |
| **Calculation Rules** | How are conversion, addition, multiplication, division, and rounding done? | Round each invoice line to whole VND |

**Data types** are one part of the design. Numeric meaning also depends on units and business rules.

## 2. Three Common Numeric Type Groups in DBMSs

### 2.1. Integers: `SMALLINT`, `INTEGER`, `BIGINT`

**Integers** accurately represent whole numbers without fractional parts within a defined range.

Examples:

- `quantity_pieces INTEGER`: 4 pieces, rejecting 4.5 pieces when products are sold in whole units.
- `amount_minor BIGINT`: count of minor currency units, such as 1,234 cents.
- `weight_g BIGINT`: mass stored in whole grams when 1-gram resolution suffices.

In PostgreSQL, typical signed integer ranges are:

| Type | Bytes | Range |
|---|---:|---|
| `SMALLINT` | 2 | −32,768 to 32,767 |
| `INTEGER` | 4 | −2,147,483,648 to 2,147,483,647 |
| `BIGINT` | 8 | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Select the range according to the **maximum producible value**, including multi-transaction aggregates. Using `BIGINT` does not automatically prevent overflow in every application language; you also need to check arithmetic types, driver limits, and API formats.

### 2.2. Exact Decimals: `DECIMAL` / `NUMERIC`

**`DECIMAL` or `NUMERIC`** fits when **exact base-10 representation and arithmetic** within declared limits are required. Example:

```sql
price_amount NUMERIC(18, 2)
```

Under the standard interpretation of `NUMERIC(p, s)`:

- `p` (**precision**) is the **total number of decimal digits** allowed.
- `s` (**scale**) is the declared **number of fractional digits**.
- `NUMERIC(18, 2)` allows up to **16 digits before the decimal point** and **2 digits after**; e.g., the maximum positive value is `9999999999999999.99`.

In PostgreSQL, inserting a value with more fractional digits than the declared `scale` typically **rounds on storage**. Therefore, the data type must be paired with application checks: if business rules **forbid** inputs with more than two decimal places, do not rely entirely on automatic DBMS rounding.

Exact decimal example in PostgreSQL:

```sql
SELECT
    CAST(0.1 AS NUMERIC) + CAST(0.2 AS NUMERIC) AS tong_chinh_xac,
    CAST(0.1 AS NUMERIC) + CAST(0.2 AS NUMERIC)
        = CAST(0.3 AS NUMERIC) AS bang_0_3;
-- tong_chinh_xac = 0.3; bang_0_3 = true
```

`NUMERIC` generally suits **currency, ratios, unit prices, fractional masses**, and calculations requiring controlled rounding rules. In return, it can consume more resources than integers or floats depending on the DBMS and workload.

### 2.3. Approximate Floating-Point: `REAL` / `DOUBLE PRECISION`

**Floating-point** types represent numbers in binary with finite precision. Many simple decimal fractions like `0.1` and `0.2` **have no finite binary representation**, so arithmetic can exhibit tiny discrepancies.

Example in PostgreSQL:

```sql
SELECT
    0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
        AS ket_qua_float,
    (0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION)
        = 0.3::DOUBLE PRECISION AS so_sanh_bang;
-- Typically: 0.30000000000000004 and false
```

This is a consequence of approximate representation, not an SQL bug. Floating-point remains very useful for **scientific measurements, simulations, signals, statistical computations**, or quantities that already contain measurement error and allow tolerance comparisons.

**Do not store settlement monetary amounts in `REAL` or `DOUBLE PRECISION`** when exact decimal addition, reconciliation, and rounding are required. Likewise, do not test exact equality on floating-point outputs when a tolerance is warranted.

### Quick Selection Table

| Data | Starting Choice | Notes |
|---|---|---|
| Pieces, visit counts | `INTEGER` / `BIGINT` | Clarify whether negative values are allowed |
| Money in minor currency units | `BIGINT` | Must track currency code and minor-unit conversion rule |
| Money, unit prices, taxes needing exact decimals | `NUMERIC(p,s)` | Specify `precision`, `scale`, and rounding point |
| Mass accurate to 0.001 kg | `NUMERIC(18,3)` or integer grams | Specify unit and resolution explicitly |
| Percentage rates in billing | `NUMERIC` | Standardize storing `8` vs. `0.08` |
| Sensor readings with measurement noise | `DOUBLE PRECISION` or `NUMERIC` per requirements | Specify error bounds, resolution, and comparison method |

## 3. Two Common Strategies for Storing Money

Suppose an invoice is **12.34 USD**. Two common strategies exist:

### Approach A — Store Minor Units as Integers

If the contract specifies **1 USD = 100 cents**, we can store:

```json
{
  "currency": "USD",
  "amount_minor": 1234
}
```

By that convention, `1234` means **1,234 cents = 12.34 USD**. Integer addition of amounts sharing the same minor unit is exact as long as it stays within type bounds.

Advantages:

- Avoids decimal representation errors in minor-unit addition/subtraction.
- Easy to verify that all values are **settled to payment granularity**.
- Matches many payment APIs whose contracts also use integers.

Limitations:

- Requires explicitly knowing the **minor unit** or **decimal places per currency** under contract.
- Some **unit prices per weight**, **exchange rates**, or **unrounded taxes** require finer precision than cents; compute at intermediate precision before settling to minor units.
- Must guard against overflow on large totals and avoid passing through numeric types that lose integer precision.

Illustrative representation examples:

| Currency | Displayed Amount | Illustrative Scale Convention | `amount_minor` Value |
|---|---:|---:|---:|
| USD | 12.34 USD | 2 | 1234 |
| EUR | 9.50 EUR | 2 | 950 |
| VND | 125,000 VND | 0 | 125000 |
| JPY | 800 JPY | 0 | 800 |

**This table illustrates common conventions only.** Never guess `scale` solely from a three-letter currency code: minor-unit definitions and payment provider conventions can vary and must be verified at integration time. If the system stores both `currency` and `scale`, define them as a **verifiable data contract** so the same sum cannot be interpreted two ways.

### Approach B — Store Exact Decimals

If a system manages USD or EUR accounts with two decimal places, it can use:

```sql
CREATE TABLE payment_amounts (
    payment_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    currency_code CHAR(3) NOT NULL
                  CHECK (currency_code IN ('USD', 'EUR')),
    amount       NUMERIC(18, 2) NOT NULL
);
```

The value `12.34` is stored directly in the major currency unit (USD), rather than `1234` cents. This is convenient when multiplying/dividing by unit prices or taxes in exact decimal form.

**Limitation of this example:** it illustrates only two currencies sharing two-decimal granularity under this contract. If one table holds multiple currencies with different scale rules, `NUMERIC(18,2)` **does not automatically validate** which fractional values are valid per currency; currency-specific rules, data modeling, or application checks are needed.

### Which One Should You Choose?

- Choose **integer minor units** when data represents **settled** amounts, granularity is fixed, and integrated systems share the same convention.
- Choose **`NUMERIC/DECIMAL`** when exact decimal calculations are needed involving **fractional unit prices, exchange rates, or intermediate values** before rounding.
- **Both can be used at different boundaries**: e.g., compute pricing in `NUMERIC`, apply rounding policy, and store the final payment in integer minor units.

Do not implicitly convert back and forth between the two approaches. Field names, units, and rounding points must be documented in the data contract.

### Be Cautious with the `MONEY` Type

Some DBMSs offer a dedicated money type, such as `MONEY` in PostgreSQL. However, formatting behavior, granularity, arithmetic, and portability can depend on the product or locale settings. For systems storing and exchanging data transparently across services, `NUMERIC` or integers with an **explicit currency code** are usually easier to control.

## 4. Currency Codes: Never Add Numbers Without Matching Units

Given these amounts:

- `100 USD`;
- `100 EUR`;
- `100000 VND`;

you cannot write `100 + 100 + 100000 = 100200` and call the result a valid "total." Those quantities have **different units**.

A storage model should pair every amount with its currency code:

```text
(amount, currency_code)
(100.00, USD)
(100.00, EUR)
(100000, VND)
```

Currency codes are typically represented as three-letter codes (such as ISO 4217). Business systems should maintain an **accepted code list**, authoritative source, and update workflow. Do not allow arbitrary strings like `ABC` merely because they are three letters long.

### Summing and Aggregating Monetary Data

If a table stores multiple currencies, aggregate **by currency code**:

```sql
SELECT
    currency_code,
    SUM(amount) AS tong_tien
FROM payment_amounts
GROUP BY currency_code;
```

The result is a **separate total per currency**. Producing a single converted total in VND requires explicit exchange-rate rules, effective dates, and data sources.

### Exchange Rates Are Quantities with Units

Consider an **illustrative** example, not a market rate:

> 1 USD = 25,000 VND at the specified time and rate type.

This rate has units `VND/USD`. When converting:

\[
12.34\ \mathrm{USD} \times 25\,000\ \mathrm{VND/USD}
= 308\,500\ \mathrm{VND}.
\]

Storing an exchange rate merely as `25000` without the currency pair, conversion direction, and timestamp risks someone applying the inverse or wrong period. An exchange rate record should specify:

| Information | Illustrative Example |
|---|---|
| Source currency | `USD` |
| Target currency | `VND` |
| Rate | `25000 VND/USD` |
| Rate type | System-defined type: buy, sell, or reference rate |
| Effective timestamp | Applicable date/time with time zone rules |
| Source and version | Provider, record ID, or data version |
| Settlement rule | Precision and rounding method for converted VND |

Exchange rates often require more decimal places than monetary amounts, especially in the **inverse direction**. Do not use `NUMERIC(18,2)` for every exchange rate simply because the target amount has two decimal places.

**Historical reconciliation:** if a transaction used a specific exchange rate, you must usually store/reference the exact rate applied to that transaction. Recalculating later with the current rate can yield different numbers and corrupt historical reports.

## 5. Units of Measurement: Dimensions, Resolution, and Conversion

Mass, length, volume, time, and item counts are distinct dimensions. Numeric values can only be compared or added directly when they share **compatible units**.

### 5.1. Choose a Canonical Storage Unit

Suppose a retail system records weight down to **1 gram**. Two options:

**Option A:** store **integer grams** using `BIGINT`.

```text
weight_g = 1250          -- 1250 g
weight_kg = 1.250        -- equivalent display format
```

**Option B:** store **decimal kilograms** using `NUMERIC(18,3)`.

```text
weight_kg = 1.250        -- 1.250 kg
```

Both represent **1.25 kg** accurately to 1-gram resolution. Which to pick depends on measurement method, numeric limits, conversion frequency, and device/application contracts.

If scales measure accurately to **0.1 grams** and we store integer grams, resolution is lost; choose a smaller unit or `NUMERIC` with sufficient scale. **Never mix implicit units in the same column**: one row meaning `1.25 kg` and another meaning `1250 g` with no way to distinguish them.

### 5.2. Fixed Unit vs. Storing Alongside a Unit Code

| Design | Example | When Appropriate |
|---|---|---|
| **Unit fixed in column name** | `weight_g BIGINT` | All records are always stored in grams |
| **Unit declared in data contract** | `quantity NUMERIC(18,3)` always kg | System manages a single dimension with a fixed unit |
| **Value paired with unit code** | `quantity = 1.25`, `unit_code = 'kg'` | Different products use kg, liters, pieces; explicit conversion rules |
| **Raw value + normalized value** | `raw_value`, `raw_unit`, `weight_g` | Need input audit trail alongside unified querying |

If storing unit codes, use a **controlled code set** or lookup table to prevent the same unit from being recorded as `kg`, `Kg`, `kilogram`, and `kilo`. Apply `FOREIGN KEY` constraints and dimension-compatibility checks.

### 5.3. Unit Conversions Can Lose Precision

A few relationships:

- `1 kg = 1,000 g`;
- `1 m = 100 cm`;
- `1 L = 1,000 mL`.

These are deterministic conversion factors. However, **not every unit conversion is pure multiplication**: converting between Celsius and Kelvin requires an **offset shift** (e.g., `0 °C = 273.15 K`). For calendar time like "1 month," the number of days is not fixed; never treat a "month" as a constant number of seconds.

Beyond units, consider **source measurement accuracy**. Recording `1.250 kg` does not prove the physical scale is accurate to 1 gram. Software must distinguish **representation resolution** from **measurement uncertainty**.

## 6. Storing Quantity and Unit Price Under Consistent Unit Rules

In a sales transaction, **unit price** is the price per **one unit of goods**. Thus `unit_price_vnd` is incomplete unless we know whether the unit is `kg`, `piece`, or `liter`.

Example:

| Product | Quantity | Unit | Unit Price | Pre-Rounding Total |
|---|---:|---|---:|---:|
| Rice | 1.250 | kg | 20,000 VND/kg | 25,000 VND |
| Storage box | 2 | pcs | 12,990 VND/pc | 25,980 VND |

The combined total is **50,980 VND**. If `1.250` meant **1,250 grams** and was multiplied by 20,000 VND/kg, the calculation would be wrong. Convert to matching units before multiplying.

### PostgreSQL Table and Calculation Example

The following table has **one fixed currency (VND)** and supports two units (`kg`, `pcs`). Unit price keeps four decimal places for intermediate precision; each line total settles to **whole VND**.

```sql
CREATE TABLE sale_lines (
    line_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_name           VARCHAR(120) NOT NULL,
    quantity            NUMERIC(18,3) NOT NULL
                        CHECK (quantity > 0),
    unit_code           VARCHAR(10) NOT NULL
                        CHECK (unit_code IN ('kg', 'pcs')),
    unit_price_vnd      NUMERIC(18,4) NOT NULL
                        CHECK (unit_price_vnd >= 0),
    CHECK (unit_code <> 'pcs' OR quantity = TRUNC(quantity))
);

INSERT INTO sale_lines
    (item_name, quantity, unit_code, unit_price_vnd)
VALUES
    ('Gạo',      1.250, 'kg',  20000.0000),
    ('Hộp đựng', 2,     'pcs', 12990.0000);
```

Reading the schema:

- `quantity NUMERIC(18,3)` allows up to three fractional digits.
- `unit_code` defines whether `quantity` is in kg or pieces.
- `CHECK (unit_code <> 'pcs' OR quantity = TRUNC(quantity))` prevents quantities like **0.5 pieces** when the unit is `pcs`.
- `unit_price_vnd` represents **VND per `unit_code` unit**; no conversion is needed during multiplication because unit price matches quantity unit.
- `NUMERIC(18,4)` supports intermediate unit prices smaller than 1 VND; **it does not mean the invoice is paid in fractions of a VND**.

Compute line totals using the **illustrative rule**: round each line to whole VND.

```sql
SELECT
    line_id,
    item_name,
    quantity,
    unit_code,
    unit_price_vnd,
    ROUND(quantity * unit_price_vnd, 0) AS line_total_vnd
FROM sale_lines
ORDER BY line_id;
```

Corresponding results:

| item_name | quantity | unit_code | unit_price_vnd | line_total_vnd |
|---|---:|---|---:|---:|
| Gạo | 1.250 | kg | 20000.0000 | 25000 |
| Hộp đựng | 2.000 | pcs | 12990.0000 | 25980 |

Total under the **line-by-line** rounding policy:

```sql
SELECT
    SUM(ROUND(quantity * unit_price_vnd, 0)) AS total_vnd
FROM sale_lines;
-- 50980
```

**Scope of the example:** the table is simplified to practice numeric types and arithmetic. A real system also needs order relationships, product catalogs, pricing timestamps, taxes, discounts, price-change governance, and transaction control.

## 7. Rounding: An Explicit Business Decision

Exact decimal math does not mean the output is immediately suitable for collection. For example, `quantity × unit_price` can yield fractions smaller than the payment unit.

Clearly define:

1. **At which step to round?** Each unit price, each line item, each tax category, or the entire invoice?
2. **To what granularity?** Cents, whole VND, 0.001 kg, or a specific price tick?
3. **Which rounding method?** Half-up, half-even (banker's rounding), truncation, or another rule?
4. **How to handle negative numbers?** Refunds, adjustments, or reversal entries can be negative.
5. **What audit trail to keep?** Are original prices, rates, intermediate values, and settled results stored or reconstructible?

### Line-Level Rounding vs. Total-Level Rounding Can Differ

Consider an **arithmetic illustration** (not asserting statutory tax rules): two taxable line bases of **5 VND** each, at a **10%** tax rate, rounded to whole VND using **half-up**.

| Calculation Method | Expression | Tax Amount |
|---|---|---:|
| Round **each line** | `ROUND(5 × 0.10, 0) + ROUND(5 × 0.10, 0)` | 1 + 1 = **2 VND** |
| Sum bases then **round once** | `ROUND((5 + 5) × 0.10, 0)` | **1 VND** |

Both calculations use exact decimals; **the difference comes from rounding policy**, not floating-point error. Actual tax regulations, invoicing documents, and market rules must come from authoritative sources and applicable business rules.

In PostgreSQL, `ROUND(numeric, 0)` rounds exact halves **away from zero**; e.g., `ROUND(0.5::numeric,0) = 1` and `ROUND(-0.5::numeric,0) = -1`. Other programming languages and DBMSs may use different defaults. Therefore, if **half-even** or another policy is required, implement and test it explicitly rather than guessing from the function name `round`.

### Do Not Round Too Early

Suppose weight is `1.255 kg` and unit price is `19,995 VND/kg`. Rounding weight to `1.26 kg` before calculating the price produces a different answer than the original exact product. A common guideline is:

**Preserve sufficient precision in intermediate steps per the business contract, then round at the designated settlement point.**

The settlement point might be line price, invoice total, currency conversion, or an accounting journal entry; no single formula fits all domains.

## 8. Ratios, Percentages, and Intermediate Numbers

An `8%` rate can be stored under two conventions:

- `8` meaning **8 percent**.
- `0.08` meaning **a decimal ratio** equivalent to 8%.

If a service interprets `8` as a direct multiplier, it computes `8 ×` instead of `0.08 ×`, off by **100×**.

Choose explicit names and rules, for example:

```text
tax_rate_fraction = 0.080000  -- 8% as a multiplicative factor
discount_pct      = 8.00      -- 8 percent
```

`NUMERIC(9,6)` can be used for a ratio requiring six decimal places, paired with a `CHECK` matching the business domain. However, do not assume every ratio lies between 0 and 1: **growth rates, debt ratios, interest rates, or variance factors** can exceed 1 or be negative depending on meaning. Constraints must fit the specific field.

Representation example:

```sql
CREATE TABLE pricing_rules (
    rule_id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    discount_fraction  NUMERIC(9,6) NOT NULL
                       CHECK (discount_fraction BETWEEN 0 AND 1)
);
```

This table intentionally restricts **discount fraction** to 0%–100%. Never blindly copy this condition to every rate column without verifying business semantics.

## 9. Precision, Domains, and Integrity Constraints

Numeric type design must account for **maximum producible magnitudes** and **value validity**, not just sample rows.

### 9.1. Size and Overflow

- `NUMERIC(18,2)` has a digit limit; if aggregated amounts exceed the target column's capacity, writes fail.
- `BIGINT` has upper and lower limits; large multiplications can overflow if the application computes in 64-bit integers.
- Some languages or interchange formats do not guarantee exact representation across all `BIGINT` values. For instance, JavaScript `Number` only accurately represents integers up to **2^53 − 1**. Larger `BIGINT` values may need string serialization or big-integer handling.

Range sizing should not rely solely on "the max per single order"; consider **monthly, annual, and system-wide totals**, unit price × quantity products, and intermediate values.

### 9.2. Negative, Zero, and Missing Values Mean Different Things

Examples:

- `quantity > 0` on sales lines: zero or negative quantities are rejected.
- `refund_amount` might be a **positive number representing the refunded amount**, whereas an adjustment entry in a ledger might use **signed numbers**. Pick one consistent convention.
- `balance = 0` means the balance is zero.
- `balance IS NULL` may mean "not yet recorded" or "not applicable," depending on design; **never equate `NULL` with 0 automatically**.

In SQL, `NULL` is not a number, and most arithmetic involving `NULL` produces `NULL`. `SUM` ignores `NULL` values, yet if every value in the aggregated group is `NULL`, the sum is typically `NULL`, not 0 by default. Decide `NOT NULL` and defaults from business meaning.

### 9.3. Data Constraints Do Not Replace Business Logic

`CHECK (price >= 0)` cannot tell whether **the unit price is accurate** against the active price list at order time. Nor can the DBMS automatically detect that a scale sent grams while the application treated them as kilograms.

Useful constraints must be accompanied by:

- Input validation rules at system boundaries.
- Valid unit/currency codes, possibly referencing catalog tables.
- Cross-checks between quantity and unit price.
- Atomic transactions when finalizing invoices, updating stock, and recording payments.
- Reconciliation processes verifying amounts/quantities against originating sources.

When multiple processes update the same balance or inventory, proper transactions and concurrency control are essential. Choosing exact `NUMERIC` **does not prevent lost updates** between concurrent transactions.

## 10. Exchanging Numbers Across APIs, JSON, CSV, and Applications

Data can be exact inside the DBMS yet corrupted after passing through an application, CSV file, or API.

### Passing Money Over JSON

Example API contract using **integer minor units**:

```json
{
  "order_id": "DH101",
  "currency": "USD",
  "amount_minor": 1234
}
```

Another contract transmits **exact decimals as strings** to prevent parties from coercing to floating-point:

```json
{
  "order_id": "DH101",
  "currency": "USD",
  "amount": "12.34"
}
```

Both can be valid if **unit, scale, range, rounding rules, and parsing** are agreed upon. The string `"12.34"` is a transport format; the receiving service must validate and parse it into an exact decimal type, rather than concatenating strings or computing with `double` out of habit.

### Risks When Reading/Writing CSV or Excel

- Some locales display `1,25` as one point two five; others use `1.25`. Misconfigured parsers invert decimal meaning.
- The dot in `12.500` can be a thousands separator or a decimal point depending on convention.
- Spreadsheet software may auto-cast or reformat large numbers, losing digits or significant zeros.
- A value `1250` without column-name units or a unit column can still be misread as grams or kg.

Use **explicitly contracted interchange formats**, standardize the decimal separator for machine-to-machine transfers, and include units in field names or a dedicated unit code field. Before bulk imports, test a sample dataset covering **negative numbers, large numbers, decimals, zero, and missing values**.

### Storing Data in a Data Warehouse

Suppose source A stores `price_minor` in cents while source B stores `price_amount` in USD. Unioning both tables and running `SUM` directly yields wrong totals even though each source uses exact numeric types.

An analytical model should:

1. Define a **canonical unit** for each metric.
2. Convert under control, recording the source and rule used.
3. Group by currency code or apply a clearly defined exchange rate.
4. Reconcile aggregated totals against finalized detailed records.
5. Separate **original**, **converted**, and **rounded** amounts when reconciliation is required.

## 11. Design Workflow for a Numeric Field

For any new field, answer these questions before selecting its type:

| Step | Question | Example |
|---|---|---|
| **1. Name & define** | What quantity does the field represent? | `quantity_kg` is weight of goods sold in kg |
| **2. Fix unit** | Is the unit fixed or per-record? | kg; or `quantity + unit_code` |
| **3. Fix resolution** | What is the smallest distinction needed? | 0.001 kg |
| **4. Fix range** | Max/min values, are negatives allowed? | `0 < quantity ≤ 100000` per illustrative requirement |
| **5. Choose storage type** | Integer, decimal, or floating-point? | `NUMERIC(18,3)` |
| **6. Fix calculation rules** | When do conversion, multiplication, division, and rounding occur? | Match price unit, then round on settlement |
| **7. Attach constraints** | Which conditions can the DBMS enforce? | `CHECK (quantity > 0)` |
| **8. Verify integrations** | Do APIs, scales, CSVs, and warehouses interpret it identically? | JSON specifies kg and `.` decimal separator |
| **9. Test boundaries** | Maximum, tiny, negative, half-unit, missing data? | `0.001`, `1.255`, `NULL`, overflow values |

This workflow applies equally to relational tables and fields inside JSON documents or other formats. Non-relational DBMSs may allow flexible schemas, yet **currency and unit rules still require definition and testing**.

## 12. Common Confusions

| Confusion | Correct Understanding |
|---|---|
| "Money is a number so `FLOAT` works fine." | Settlement money generally needs exact decimal representation or integer minor units. |
| "`NUMERIC(18,2)` means 18 digits before the decimal point." | `18` is the **total** digit count; 2 digits follow the decimal point, leaving at most 16 before it. |
| "Storing `12500` is enough since everyone knows VND." | Units must be documented, via data contract or field names, to avoid integration errors. |
| "All currencies have two decimal places." | Minor units and handling rules vary by currency, system, and payment contract. |
| "Unit price and quantity are both numbers, so just multiply." | Check **units**: kg with VND/kg, pieces with VND/piece. |
| "Using `NUMERIC` means no rounding rules are needed." | You still must fix the **timing, granularity, and method of rounding**. |
| "Line-level rounding always equals total-level rounding." | Both approaches can produce different results. |
| "`0` and `NULL` both mean no money." | `0` is a zero amount; `NULL` indicates an absent or unknown value per defined semantics. |
| "Indexes or transactions fix wrongly entered units." | Indexes aid access; transactions ensure operation consistency. Neither infers the true unit of source data. |
| "Using decimal in the DB guarantees the API won't lose precision." | A receiver might parse into float or misconvert units. Contracts and end-to-end tests are needed. |

## 13. Self-Check Exercises

**Question 1.** An order has `amount_minor = 1234`, `currency = USD`, and the contract specifies two decimal places. What is the displayed amount in USD?

**Question 2.** Why should `DOUBLE PRECISION` not be the default type for settlement monetary amounts?

**Question 3.** How many digits before the decimal point does `NUMERIC(12,3)` allow at most? Is it suitable for storing weight in kg down to 0.001 kg?

**Question 4.** A scale sends `1250` grams; the software stores `quantity_kg`. What valid value must be recorded?

**Question 5.** Given `100 USD` and `100 EUR`, can you `SUM` them to report total revenue as one number? What additional information is needed?

**Question 6.** Two line items each incur 0.5 VND of tax. Under a half-up rounding policy to whole VND, compare line-by-line rounding against total-level rounding.

**Question 7.** A table has `quantity NUMERIC(18,3)` and `unit_code = 'pcs'`. Why is an extra constraint needed when selling by whole pieces?

**Question 8.** A system stores settled amounts in `BIGINT`. What must be watched when sending very large integers through a JavaScript application?

**Question 9.** Data from two sources both have a `price` field: source A uses cents, source B uses USD. How do you aggregate them correctly?

**Question 10.** Does `balance = NULL` necessarily mean the balance is 0? Why?

### Suggested Answers

1. **12.34 USD**: `1234 / 100`.
2. Because binary floating-point cannot represent many decimal fractions accurately; errors can accumulate and complicate reconciliation or rounding.
3. At most **9 digits before the decimal point**; suitable for representing down to 0.001 kg if the value range and measurement accuracy match.
4. `1250 / 1000 = 1.250 kg`.
5. **Do not sum directly into a single currency.** Convert using currency pair, direction, exchange rate, timestamp, and rounding rules, or report separately per currency.
6. Line-by-line rounding: **1 + 1 = 2 VND**. Total rounding: `ROUND(0.5 + 0.5) = 1 VND` under half-up.
7. Because `NUMERIC(18,3)` still allows `1.500`; an integer-quantity condition is needed when the unit is `pcs`.
8. `Number` loses exact integer precision above **2^53 − 1**; consider strings or big-integer types per the API contract.
9. Define a canonical unit, **divide the cent source by 100** when converting to USD (assuming source A's contract), then aggregate and reconcile.
10. **No.** `NULL` indicates no recorded value or unknown per convention, distinct from the numeric value `0`.

## Takeaways

- **Monetary amounts, quantities, and measurements must have explicit units and interpretation rules.**
- For reconcilable money, prefer **integer minor units** or **exact `NUMERIC/DECIMAL`**, per the specific data contract.
- `NUMERIC(p,s)` distinguishes **total digits** from **fractional digits**; numeric types must cover both range and resolution.
- **Unit price is always tied to quantity unit**; perform all unit conversions before adding or multiplying values of different units.
- **Rounding is a business rule**, requiring explicit timing, granularity, and method; line-level rounding can differ from total rounding.
- **Data types, constraints, transactions, APIs, and analytical models** must share a single contract for units, calculations, and traceability.
