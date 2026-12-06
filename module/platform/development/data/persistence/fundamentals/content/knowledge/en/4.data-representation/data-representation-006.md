# Representing Currency, Units of Measurement, and Semantic Values

> **Chapter:** Data Representation  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Scope:** Designing representation, validation, computation, and durable persistence for business-meaningful values in Java applications; from monetary amounts, currencies, and physical quantities to schemas, queries, transactions, security, recovery, and data evolution.

## 1. The Problem: Same Number, Different Meaning

In a database, both values below may be stored using numeric types:

~~~text
amount = 100
quantity = 100
~~~

Yet they **lack enough information to be interpreted**:

- Is `amount = 100` 100 VND, 100 USD, or 100 cents?
- Is `quantity = 100` 100 grams, 100 kilograms, 100 meters, or 100 items?
- Is the unit price **50,000 VND/kg** or **50,000 VND/item**?
- Does `rate = 5` mean 5%, 5x, or an exchange rate of 5 target currency units per source currency unit?
- Is `temperature = 25` 25°C or 25°F?

If you store a bare number and leave every API, batch job, or report to guess the unit, data can be **written successfully yet carry the wrong meaning**. Adding `10 USD + 10 VND` or `2 kg + 3 m` is semantically invalid, even if raw numeric types permit it.

Lesson objectives:

1. Distinguish **numeric value**, **unit**, **dimension**, **context**, and **rounding rules**.
2. Design safe representations for **Money**, exchange rates, percentages, quantities, and units of measure.
3. Use `BigDecimal` and Java value objects to guard arithmetic operations.
4. Design JSON contracts and database schemas that retain full semantics and support constraints, queries, and indexes.
5. Recognize impacts on transactions, concurrency control, migrations, auditing, and data recovery.

## 2. What Is a Semantic Value?

A **semantic value** is not merely a primitive like `int`, `double`, or `String`. It carries rules specifying **what the value measures or represents**, **which operations are valid**, **what bounds apply**, and **what information is needed to reinterpret it later**.

You can think of it as:

~~~text
Semantic value =
    numeric magnitude
    + unit or classification code
    + context / interpretation rules when needed
~~~

Examples:

| Raw Data | Semantic Representation | What Is Clarified |
| --- | --- | --- |
| `100` | `Money(100, "USD")` | 100 US dollars |
| `2500` | `Quantity(2500, "g")` | Mass of 2,500 grams |
| `25` | `Temperature(25, "°C")` | Temperature on the Celsius scale |
| `0.15` | `TaxRate(0.15)` | 15% tax rate under internal convention |
| `1.07` | `ExchangeRate(EUR → USD, 1.07, at=...)` | Directed exchange rate with effective timestamp |
| `3600` | `Duration(3600, "s")` | Duration of 3,600 seconds |

Some values also carry **temporal semantics** (price at purchase time), **data source** (which provider quoted the rate), **confidence** (measured vs. estimated), or **status** (confirmed vs. unconfirmed).

You do not necessarily need a separate Java class for every number. However, whenever a value affects **money, inventory, entitlements, or reporting**, explicit modeling is far cheaper than repairing corrupted data already persisted.

## 3. Representing Money: Amounts Always Travel with Currency

**Money** comprises at least two components:

~~~text
Money = (amount, currency)

Example:
  amount   = 1250.75
  currency = USD
~~~

`amount` is the numeric value. `currency` specifies the currency; three-letter ISO 4217 codes like `USD`, `VND`, and `JPY` generally work well for cross-system exchange.

### 3.1. Currency Codes Are Not Display Symbols

The `$` symbol is used by multiple distinct currencies. Data containing only `"$100"` cannot distinguish 100 USD from other dollar currencies. By contrast, `USD` is a clear identifier in a data contract.

| Component | Purpose | Example |
| --- | --- | --- |
| Currency code | Stable identifier in data and APIs | `USD`, `VND`, `JPY` |
| Amount | Monetary value in agreed major or minor units | `123.45` |
| Minor unit | Fractional subdivision per currency convention | 100 cents = 1 USD |
| Display locale | Rules for number formatting, separators, symbol placement | `vi-VN`, `en-US` |

**Currency codes and locales are independent.** An account in Vietnam can hold a USD balance; locale `vi-VN` does not dictate which currency to store.

### 3.2. There Is No Single Fixed Decimal Count for All Currencies

Some currencies commonly use two decimal places (e.g., USD), while others commonly use zero (e.g., JPY, VND as standardized minor units in ISO 4217). Still other currencies use different decimal counts.

Therefore, never assume "every currency has 2 decimal places" or always multiply amounts by 100. For historical currencies, minor-unit rules can also change over time, or business logic may use **internal calculation precision** finer than settlement precision.

**Practical rule:** explicitly store the currency, precision level, and rounding policy. If storing integer minor units, specify **each currency's minor unit** and the rule version used.

## 4. Choosing Numeric Types: Why Money Should Not Use `double`

`float` and `double` use IEEE 754 binary floating-point numbers. Many decimal fractions like 0.1 cannot be represented exactly in finite binary bits.

Example:

~~~java
double sum = 0.1 + 0.2;
System.out.println(sum); // 0.30000000000000004
~~~

In many scientific simulations, such tiny approximation error is acceptable when controlled. Yet for money used in **billing, reconciliation, and ledgers**, small errors accumulating or combining with poorly timed rounding produce wrong results.

### 4.1. Use `BigDecimal` with Explicit Decimal Values

~~~java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("12.50");
BigDecimal quantity = new BigDecimal("2.5");
BigDecimal total = price.multiply(quantity);

System.out.println(total); // 31.250
~~~

`BigDecimal` represents decimals with an unscaled value and scale, making it suitable for calculations needing exact decimal control. Construct it from **strings** or intentional conversion APIs:

~~~java
BigDecimal exact = new BigDecimal("0.1");
BigDecimal fromDoubleValue = BigDecimal.valueOf(0.1);

// Avoid this when intending the exact decimal 0.1:
BigDecimal notDecimalPointOne = new BigDecimal(0.1);
~~~

`new BigDecimal(0.1)` captures the exact **approximate `double` representation of 0.1**, introducing many unexpected decimal digits. `BigDecimal.valueOf(0.1)` uses `double`'s string representation to produce a value closer to intent, yet for business inputs, the **original numeric string** remains clearest.

### 4.2. `BigDecimal` Has Its Own Scale and Comparison Rules

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));    // false: different scales
System.out.println(a.compareTo(b)); // 0: numerically equal
~~~

`equals` checks both value and scale; `compareTo` compares numeric value only. If using `BigDecimal` as keys in sets or maps, establish a canonical scale. Never silently swap `equals` for `compareTo` when business rules care about input precision.

**`BigDecimal` knows nothing about currencies, units, or rounding policies.** It is an arithmetic tool; semantics must come from the domain model.

## 5. Representing `Money` as a Java Value Object

A value object is a type centered on **values and rules** rather than database record identity. Java records work nicely for simple cases:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount()), currency);
    }

    Money multiply(BigDecimal factor) {
        Objects.requireNonNull(factor, "factor");
        return new Money(amount.multiply(factor), currency);
    }

    Money roundTo(int scale, RoundingMode rule) {
        return new Money(amount.setScale(scale, rule), currency);
    }
}

class Example {
    public static void main(String[] args) {
        Money price = new Money(
                new BigDecimal("12.50"), Currency.getInstance("USD"));

        Money subtotal = price.multiply(new BigDecimal("2.5"));
        Money payable = subtotal.roundTo(2, RoundingMode.HALF_EVEN);

        System.out.println(payable.amount()); // 31.25
        System.out.println(payable.currency().getCurrencyCode()); // USD

        Money inVnd = new Money(
                new BigDecimal("10000"), Currency.getInstance("VND"));
        // price.add(inVnd) will throw because currencies differ.
    }
}
~~~

This example uses an immutable record, checks for nulls, and rejects cross-currency addition. Real systems also need:

- Rules for **negative** amounts: refunds or adjustments may be negative, whereas a "base selling price" usually cannot be.
- Specifications for **scale, precision, and rounding** per transaction type.
- Upper bounds before persisting to stay within schema ranges.
- For payments, settlement gateway precision may differ from internal calculation precision.

Do not block all negative values in `Money` if the system handles refunds or ledger adjustments. Create specialized types like `NonNegativePrice` or check invariants at the business boundary.

Libraries following **JSR 354 (Java Money)** also model monetary values, though library choice depends on project dependencies and conventions. The design foundation remains **amount + currency + business rules**.

## 6. Rounding Is a Business Rule, Not Cosmetics

Suppose tax is calculated as:

~~~text
tax = taxable_amount × tax_rate
~~~

You can compute at higher precision than settlement allows, then round **at the prescribed step**. Rounding per line item vs. rounding once on the order total can produce different outcomes.

### 6.1. Common Rounding Modes

| Mode | Meaning | Notes |
| --- | --- | --- |
| `HALF_UP` | At exact midpoint, round away from zero | Common in certain invoicing rules |
| `HALF_EVEN` | At exact midpoint, pick the even last digit | Reduces bias across repeated roundings |
| `DOWN` | Drop excess digits toward zero | Differs from `FLOOR` for negative numbers |
| `FLOOR` | Round toward negative infinity | Can differ from `DOWN` when negative |
| `UNNECESSARY` | Asserts no rounding is required | Throws an exception if digits exceed target scale |

Example:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal oneThird = BigDecimal.ONE
        .divide(new BigDecimal("3"), 4, RoundingMode.HALF_UP);
System.out.println(oneThird); // 0.3333

BigDecimal midpoint = new BigDecimal("2.345");
System.out.println(midpoint.setScale(2, RoundingMode.HALF_UP));   // 2.35
System.out.println(midpoint.setScale(2, RoundingMode.HALF_EVEN)); // 2.34
~~~

`BigDecimal.divide` without a scale or `MathContext` throws `ArithmeticException` when the quotient repeats infinitely. Therefore, design **precision and rounding mode** for division explicitly, not just at transaction close.

### 6.2. Avoid Arbitrary Step-by-Step Rounding Without Rules

Suppose each line incurs 0.005 USD in tax. Rounding each line up to 0.01 USD and summing two lines gives 0.02 USD; summing unrounded amounts first and rounding the total can give 0.01 USD. Those represent **two distinct policies**.

There is no single universally correct rounding order. The rule must follow legal/contractual terms and actual reconciliation practices, documented in business specifications and tested with boundary cases.

### 6.3. Integer Amounts in Minor Units

Another option is storing **integer minor units**:

~~~java
import java.math.BigDecimal;
import java.util.Currency;

static long toMinorUnits(BigDecimal major, Currency currency) {
    int digits = currency.getDefaultFractionDigits();
    if (digits < 0) {
        throw new IllegalArgumentException("No defined minor unit");
    }
    // No implicit rounding: throws if value cannot be represented exactly.
    return major.movePointRight(digits).longValueExact();
}
~~~

Inside a Java class with appropriate imports, this method converts major currency amounts to `long` minor units; for instance, `12.34 USD → 1234` cents and `125 VND → 125` units. `longValueExact()` throws if unrepresentable fractions exist or `long` overflows.

This works well when **subdivisions and transaction rules are fixed**, yet falls short if you assume all currencies use two decimal places or need intermediate precision finer than settlement units. For historical records, know **which minor-unit rule applied when written**.

## 7. Exchange Rates: Never Add, Compare, or Convert Currencies Arbitrarily

Suppose you have:

~~~text
100 USD
100 VND
~~~

These **cannot be directly added or compared** if the goal is total economic value. Conversion requires an **exchange rate** with an explicit direction:

~~~text
fromCurrency = USD
toCurrency   = VND
rate         = 25000 VND / USD   (illustrative example, not a live market rate)
validAt      = effective timestamp or window
source       = approved rate provider
~~~

Using the illustrative rate `1 USD = 25,000 VND`, `12.34 USD × 25,000 VND/USD = 308,500 VND` before fees or other settlement rules.

### 7.1. Exchange Rates Must Have Direction and Timestamp

A bare number `25000` does not tell whether it means `VND/USD` or `USD/VND`. The inverse rate may not equal the transaction rate due to spreads, fees, or quoting conventions. Store at least:

- Source currency and target currency.
- Rate value, exact digit count, and rounding rules.
- Effective timestamp, retrieval timestamp, and data source.
- Rate type if required by business rules (buy/sell, contract rate, accounting rate).
- Transaction/reconciliation ID and original amount if conversion occurred.

**Historical records should not be silently recalculated using today's exchange rate.** A settled order must retain the amount and rate actually used—or reproducible evidence/rules—for future refunds and reconciliation.

### 7.2. Exchange Rate Value Object

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.Currency;

record FxRate(
        Currency from,
        Currency to,
        BigDecimal targetPerSource,
        Instant validAt,
        String source) {

    FxRate {
        if (from == null || to == null || validAt == null || source == null
                || source.isBlank() || targetPerSource == null
                || targetPerSource.signum() <= 0) {
            throw new IllegalArgumentException("Invalid exchange rate");
        }
    }

    Money convert(Money original, int scale, RoundingMode rounding) {
        if (!original.currency().equals(from)) {
            throw new IllegalArgumentException("Source currency mismatch");
        }
        return new Money(
                original.amount().multiply(targetPerSource)
                        .setScale(scale, rounding),
                to);
    }
}
~~~

This snippet assumes the `Money` type defined in section 5. `source` and `validAt` are minimal fields; strict audit trails require provider publication identifiers and explicit rounding/fee policies.

## 8. Units of Measurement: Numeric Values Must Pair with Dimension and Unit

For measurements, distinguish:

- **Quantity value:** measured magnitude, such as `2500`.
- **Unit:** unit of expression, such as `g`.
- **Dimension:** physical kind, such as **mass**, **length**, **time**.
- **Measurement context:** source, precision, uncertainty, timestamp, conditions if needed by the business.

`2.5 kg` can convert to `2,500 g`, but cannot convert to `2,500 m` because the dimensions differ.

| Dimension | Example Units | Typical Conversions |
| --- | --- | --- |
| Mass | kg, g | 1 kg = 1,000 g |
| Length | m, cm | 1 m = 100 cm |
| Time | s, min, h | 1 h = 3,600 s |
| Data size | B, kB, KiB | 1 kB = 1,000 B; 1 KiB = 1,024 B |
| Volume | L, mL | 1 L = 1,000 mL |
| Temperature | °C, °F, K | Requires offset; not just a multiplicative factor |

**Casing and prefixes matter greatly.** By standard convention, `m` is meter, `mm` is millimeter, and `M` is the mega prefix—not an "uppercase meter." `MB` (decimal) and `MiB` (binary) have different meanings when sizing storage.

### 8.1. Display Units vs. Canonical Storage Units

A system may let users enter `2500 g` or `2.5 kg`, while persisting values normalized to **kg** to support querying and comparison:

~~~text
Input A: 2500 g  → canonicalMass = 2.5 kg
Input B: 2.5 kg  → canonicalMass = 2.5 kg
~~~

If traceability is required, also retain the **original value and unit**. Keeping only the canonical value can erase apparent measurement resolution (e.g., `2.500 kg` may imply finer resolution than `2.5 kg` depending on context).

Canonical storage helps only if the **canonical unit and conversion rules are stable** and shared system-wide. If services follow conflicting conventions, an unqualified `mass` column remains error-prone.

## 9. `Quantity` Value Object and Dimension Checking in Java

The example below defines four units across two dimensions; conversion factors to base units are **kg** for mass and **m** for length:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.util.Objects;

enum Dimension {
    MASS, LENGTH
}

enum Unit {
    KG(Dimension.MASS, "1"),
    G(Dimension.MASS, "0.001"),
    M(Dimension.LENGTH, "1"),
    CM(Dimension.LENGTH, "0.01");

    final Dimension dimension;
    final BigDecimal factorToBase;

    Unit(Dimension dimension, String factor) {
        this.dimension = dimension;
        this.factorToBase = new BigDecimal(factor);
    }
}

record Quantity(BigDecimal value, Unit unit) {
    public Quantity {
        Objects.requireNonNull(value, "value");
        Objects.requireNonNull(unit, "unit");
    }

    Quantity to(Unit target) {
        Objects.requireNonNull(target, "target");
        if (unit.dimension != target.dimension) {
            throw new IllegalArgumentException("Dimension mismatch");
        }
        BigDecimal base = value.multiply(unit.factorToBase);
        BigDecimal converted = base.divide(
                target.factorToBase, MathContext.DECIMAL128);
        return new Quantity(converted, target);
    }

    Quantity add(Quantity other) {
        Objects.requireNonNull(other, "other");
        Quantity converted = other.to(unit);
        return new Quantity(value.add(converted.value()), unit);
    }
}

class QuantityExample {
    public static void main(String[] args) {
        Quantity input = new Quantity(new BigDecimal("2500"), Unit.G);
        Quantity kilograms = input.to(Unit.KG);
        System.out.println(kilograms.value()); // 2.500

        Quantity total = kilograms.add(
                new Quantity(new BigDecimal("0.5"), Unit.KG));
        System.out.println(total.value()); // 3.000

        // kilograms.add(new Quantity(BigDecimal.ONE, Unit.M));
        // -> IllegalArgumentException: different dimension.
    }
}
~~~

Here, dimension checks catch errors like "adding kg to meters." `MathContext.DECIMAL128` provides arithmetic precision for divisions that can yield long decimal expansions; it **does not automatically determine valid measurement resolution**. Business rules still govern scale, rounding, and bounds based on units/devices.

This is a simple example for **linear** conversions. Celsius/Fahrenheit temperatures require **affine conversions with offsets**; absolute temperature math also differs from temperature-difference math. Quantities of that nature need dedicated types and rules rather than mechanical `value × factor`.

### 9.1. Some Values Are Not "Physical Quantities"

Values like **percentages**, **credit scores**, **ratings**, **headcounts**, **region codes**, and **status codes** follow rules different from mass or length.

For instance, `0.15` may express a 15% rate as a **ratio**, while `15` may represent 15 percentage points or 15%. Contracts must be explicit:

~~~text
taxRate = 0.15         # ratio, equivalent to 15%
discountPercent = 15   # percentage points, not ratio
ratingScore = 4.5      # score on a defined scale
~~~

Mixing ratio and percent conventions causes 100x errors in multiplication. Name fields and domain types to reflect the convention, such as `taxRateRatio` and `discountPercentPoints`.

## 10. Unit Price Is Money per Unit of Quantity

Suppose a store sells coffee by weight:

~~~text
quantity           = 2500 g
unitPrice          = 12.50 USD/kg

canonical quantity = 2.5 kg
subtotal           = 2.5 kg × 12.50 USD/kg
                   = 31.25 USD
~~~

Unit price here is not merely `12.50 USD`. It carries the compound unit **USD/kg**. Dropping `/kg` lets another service misinterpret it as price per pack, causing huge discrepancies.

In the domain model, you can represent:

~~~text
UnitPrice {
  amount:   12.50
  currency: USD
  perUnit:  kg
}

Quantity {
  value: 2500
  unit:  g
}
~~~

Before multiplying, convert quantity to match the denominator unit of the unit price. Never multiply `2500 × 12.50` and attach USD if the unit price is quoted per kilogram.

### 10.1. Calculation Must Cross a Business Boundary

1. Validate positive quantity and ensure unit is in the supported set.
2. Verify quantity dimension matches the pricing unit.
3. Convert quantity to the unit used by `UnitPrice`.
4. Multiply using `BigDecimal` and keep intermediate precision sufficient.
5. Apply defined tax/discount rules.
6. Round per settlement rules and store final result alongside currency.

Goods sold **per piece** require integer counts. Medications or regulated goods may require specific resolution, step increments, and min/max limits.

## 11. Designing Database Schemas That Preserve Full Semantics

A schema containing `amount NUMERIC` and `weight NUMERIC` without currency/unit columns or a unified contract becomes very hard to maintain.

Illustrative PostgreSQL example using two independent tables:

~~~sql
CREATE TABLE payments (
    id UUID PRIMARY KEY,
    amount NUMERIC(20, 4) NOT NULL CHECK (amount >= 0),
    currency_code VARCHAR(3) NOT NULL CHECK (
        currency_code ~ '^[A-Z]{3}$'
    ),
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE parcel_measurements (
    id UUID PRIMARY KEY,
    mass_value NUMERIC(20, 6) NOT NULL CHECK (mass_value >= 0),
    mass_unit VARCHAR(8) NOT NULL CHECK (mass_unit IN ('g', 'kg')),
    measured_at TIMESTAMPTZ NOT NULL
);
~~~

Characteristics:

- `NUMERIC(20, 4)` and `NUMERIC(20, 6)` are **illustrative choices**. Precision/scale must be sized for business bounds, conversions, and largest expected values.
- `CHECK (amount >= 0)` fits this **incoming payment** example. A refund or ledger table may allow negative amounts or store a separate debit/credit sign.
- The regex `'^[A-Z]{3}$'` only checks currency code **shape**, not whether the code is real or supported. Use a currency reference table or domain check.
- `mass_unit` restricts to the two units supported in this example; real systems can use a unit code table, reference table, or a standard like UCUM depending on the domain.
- Timestamp columns capture context; for exchange rates or measurements, also consider source, method, and precision level.

### 11.1. Using Fixed-Unit Columns When the Business Standardizes

If the entire system standardizes mass storage in grams, a column `mass_grams` can be clearer than `(mass_value, mass_unit)`. However, if you still need to distinguish **2 kg** from **2000 g** entered by a specific device, record source metadata too.

Two approaches to weigh:

| Approach | Advantages | Limitations |
| --- | --- | --- |
| **Value + unit code** | Preserves exact user/source input | Comparison queries across units require conversion, easy to misuse |
| **Fixed canonical unit** | Simple comparisons, sorting, and indexing | May lose original context unless stored separately |
| **Both original and canonical** | Efficient querying plus auditability | Must keep conversion rules and both versions consistent |

For queries like "mass greater than 10 kg," a canonical column such as `mass_kg` simplifies indexing compared to mixing `g` and `kg`. When storing both forms, write and normalize **atomically** in the same transaction or under controlled invariants.

### 11.2. Storing Money as `NUMERIC` vs. `BIGINT` Minor Units?

| Model | Example | Suitable When | Notes |
| --- | --- | --- | --- |
| `NUMERIC + currency_code` | `amount=12.34, USD` | Clear decimal scale needed | Must define rounding, precision, and block mixed-currency math |
| `BIGINT minor_units + currency_code` | `minor=1234, USD` | Fixed minor unit per transaction | Watch overflow; track minor-unit rules per currency |
| Java `Money` value object + explicit mapping | `Money(BigDecimal, Currency)` | Keeping domain invariants tight | ORM/JDBC must map both fields together |

Never choose `DOUBLE PRECISION` for money columns just for speed or simplicity. For accounting data, provability and reconciliation outweigh micro-optimizations.

### 11.3. Constraints Do Not Replace All Business Guards

Databases enforce types, `CHECK`, `NOT NULL`, `UNIQUE`, and foreign keys. Yet a database does not know rules like "max price for this customer tier," "exchange rate must be approved," or "order must be paid before dispatch" unless explicitly modeled.

Place **guards** in domain/service logic and re-protect key invariants at write time. Especially under concurrent requests, use transactions, locks, or conditional updates to avoid saving individually valid rows that violate global invariants.

## 12. Designing JSON and API Contracts Without Losing Meaning

An API should pass amounts, units, and currencies in clearly named fields:

~~~json
{
  "lineId": "L-1001",
  "quantity": {
    "value": "2500",
    "unit": "g"
  },
  "unitPrice": {
    "amount": "12.50",
    "currency": "USD",
    "perUnit": "kg"
  }
}
~~~

Because JSON lacks a scaled decimal type equivalent to `BigDecimal`, transmitting **decimals as strings** is a common contract choice so JavaScript clients do not accidentally parse them as binary floats and alter values. If an API uses JSON numbers, specify precision, bounds, and parser behavior across every platform.

When data arrives in Java:

- Parse numeric strings with `new BigDecimal(value)` and reject invalid inputs.
- Validate currency/unit codes against supported lists; enforce case-sensitivity per contract.
- Never trust a client-computed `total` when the server owns pricing calculations.
- Clearly distinguish `0`, `null`, "unmeasured," "not applicable," and "not yet available."
- Enforce length, precision, scale, and item-count limits to prevent abnormal resource consumption.

**Never let the client dictate the exchange rate used for settlement.** Financially impactful values must be verified or retrieved by the server from trusted sources and bound to the transaction.

### 12.1. Distinguishing Unknown from Zero

Consider an unweighed parcel:

~~~json
{
  "mass": null,
  "measurementStatus": "NOT_MEASURED"
}
~~~

This is **not equivalent** to:

~~~json
{
  "mass": {"value": "0", "unit": "kg"},
  "measurementStatus": "MEASURED"
}
~~~

In SQL, `NULL` carries different semantics from 0; define when nulls are allowed and how they are checked and reported. A `NOT NULL DEFAULT 0` column for unmeasured weight can cause severe mistakes in shipping fee calculations.

## 13. Semantic Values in Queries and Indexes

### 13.1. Never Compare Different Currencies as If They Shared One Unit

The query below typically **fails to answer** "payments worth more than 100 USD":

~~~sql
SELECT id, amount, currency_code
FROM payments
WHERE amount > 100;
~~~

If the table holds USD, VND, and JPY, `100` means very different things. Instead, specify the currency:

~~~sql
SELECT id, amount, currency_code
FROM payments
WHERE currency_code = 'USD'
  AND amount > 100;
~~~

If ranking converted values in a reporting currency is needed, define exchange-rate rules and effective timestamps. Converted results can be persisted as derived data with provenance, or computed under control; never sum `amount` across mixed currencies.

### 13.2. Indexes Supporting Semantic Queries

If workloads frequently search USD transactions above a threshold, consider an index:

~~~sql
CREATE INDEX idx_payments_currency_amount
    ON payments (currency_code, amount);
~~~

Such an index fits equality on currency plus range on amount, though write overhead and real gains depend on data distribution, the query planner, and access frequency. Measure with `EXPLAIN` and representative data.

For measurements, normalizing to a `mass_kg` column makes range queries and indexing straightforward. If values remain in mixed units, never filter `mass_value > 10` without checking unit.

### 13.3. Avoid Overwriting Semantics in Aggregate Reports

Charts like "monthly revenue" or "daily shipped weight" must specify:

- Which groups can be summed together (same currency, same dimension).
- Reporting unit and conversion rules.
- Effective rate timestamp and rounding policy.
- How refunds, cancellations, corrections, or late-arriving records are treated.

A dashboard showing numbers accurate to four decimal places is still **semantically wrong** if it mixes currencies or sums grams with kilograms.

## 14. Transactions and Concurrency Control on Money and Quantities

When concurrent requests update balances or inventory, a condition true in RAM may no longer hold at write time.

Example deducting inventory stored in a **fixed unit of grams**:

~~~sql
UPDATE inventory
SET available_grams = available_grams - :requestedGrams,
    version = version + 1
WHERE product_id = :productId
  AND available_grams >= :requestedGrams
  AND version = :expectedVersion;
~~~

Here:

1. The server **normalizes quantity to grams** and validates `requestedGrams > 0` before binding parameters.
2. If exactly one row updates, stock and version conditions held at write time.
3. If zero rows update, handle conflict, missing product, or insufficient stock.
4. If order creation and inventory deduction form one business operation, wrap all related changes in an appropriate transaction and report success only after commit per contract.

Note: the type of `available_grams` must support the **finest resolution possible for real goods**. If inventory is measured to 0.1 g while the schema uses integer grams, rounding every request loses data. Use decimal grams or a finer canonical unit per business needs.

For operations like transfers, exact `Money` types alone are not enough: you must enforce **non-negative balance rules**, atomic ledger entries, duplicate-request handling, and reconciliation when commit outcomes are uncertain.

### 14.1. Preventing Duplicate Effects on Retry

Suppose a client submits a 100 USD payment and loses connection right at commit. Retrying in a new transaction without an idempotency key can create a second charge.

A sound design stores a unique `request_id`/`payment_id`, processing state, `Money`, and business result in the same transaction; on retry, look up by the stable key before executing again. `BigDecimal` precision alone does not solve **exactly-once effects**.

## 15. Raw Data, Canonical Data, and Auditability

For externally sourced measurements, you may need both the **original value** and the **calculation value**:

~~~text
sourceValue:       2500
sourceUnit:        g
canonicalValue:    2.500
canonicalUnit:     kg
measuredAt:        2026-11-01T08:00:00Z
sourceSystem:      scale-device-17
conversionRule:    mass-v1
~~~

Keeping only `canonicalValue` loses which unit and device produced the input. Keeping only the raw value forces row-by-row conversion during comparison queries and risks inconsistent rules across services.

Likewise for money:

~~~text
originalAmount:    12.34
originalCurrency:  USD
convertedAmount:   308500
targetCurrency:    VND
fxRate:            25000 VND/USD  (illustrative example)
rateValidAt:       2026-11-01T08:00:00Z
roundingRule:      HALF_EVEN, scale=0
~~~

Retain inputs, policies, and results only to the degree **needed for traceability and retention rules**. Extra columns add storage overhead yet dramatically reduce dispute investigation and error recovery costs.

## 16. Semantic Data Also Ties to Security and Access Control

Not every numeric field is harmless. Prices, discount rates, credit limits, stock levels, or negotiated FX rates can be sensitive and affect financial entitlements.

- **Write authorization:** only permitted operations may change prices, payment amounts, or conversion rules.
- **Never trust the client:** the server recomputes final totals or verifies values signed/attested by a trusted source.
- **Parameterized queries:** use `PreparedStatement` or framework parameter binding; never concatenate input into SQL.
- **Input bounds:** reject huge magnitudes, excessive scale/precision, unknown units, or unsupported currency codes.
- **Auditing:** record who changed prices, which FX source was used, and when refunds or adjustments happened.
- **Protect copies:** logs, events, backups, and exports may also hold monetary or sensitive business data.

For instance, an attacker could submit `discountPercent = 10000` or `quantity = -1`. If the backend only checks "is this a valid number," invalid orders can still be created. Range checks and authorization must execute **server-side**.

## 17. Schema Evolution and Representation Rules Over Time

Suppose version 1 sold items only **per piece**, storing `quantity INTEGER`. Version 2 adds items sold **by kg**. Changing `quantity` to `NUMERIC` without adding semantics leaves legacy records ambiguous.

A sound migration process:

1. **Verify historical meaning:** were all old quantities whole pieces, or are there exceptions?
2. **Add compatible new fields:** e.g., `quantity_value` and `quantity_unit`, while still reading old data during transition.
3. **Controlled backfill:** convert old rows to unit `piece` only when certain old rules meant piece counts.
4. **Update readers/writers:** adopt the new model, enforce validation, and reject unitless writes.
5. **Verify data and indexes:** monitor collisions, conversion errors, report totals, and query latency.
6. **Tighten constraints, remove old paths:** only once all running apps are compatible and migration is verified.

For money, changing minor units, display rules, rounding policies, or FX rates can affect historical records. Never rewrite old settlements under new rules without a business decision. Consider storing a **policy version** and distinguishing settled amounts from recalculated reporting figures.

### 17.1. Backups and Restores Must Preserve Semantics Too

Backing up numbers without currency/unit reference tables, FX history, or rule versions can **restore the bytes while losing how to interpret them**.

When planning restoration, verify:

- Primary data and reference tables restore to consistent points in time.
- Schemas and application versions can read all existing types and units.
- Ledger entries and transaction states are not re-applied twice on replay.
- Recomputed totals from restored data match reconciled totals within defined rounding bounds.

**Durability, backups, and semantic integrity complement one another.** Storing the wrong unit very durably does not make an application correct.

## 18. Performance: Choose Measurable and Query-Friendly Representations

`BigDecimal` generally uses more CPU and memory than `long` arithmetic, while `NUMERIC` has different DB overhead than `BIGINT`. Yet switching to `double` purely for speed can introduce unacceptable errors into business logic.

Consider these questions:

| Question | Design Implication |
| --- | --- |
| How high is monetary arithmetic throughput per second? | Weigh `BigDecimal` cost, batching, caching of derived results |
| Is a single fixed minor unit used? | `long` can work if overflow is guarded and minor units match |
| Do queries filter by monetary amount? | Must filter within one currency or verified converted values |
| Are range queries on measurements frequent? | Fixed canonical column and index may suit well |
| Do unit/FX fields change often? | Impacts indexes, cache invalidation, auditing |
| Are aggregate reports often needed? | Plan per-currency/dimension grouping, batching, rate timestamps |

Do not benchmark raw multiplication speed alone: measure **end-to-end latency**, p95/p99, query counts, contention, rounding discrepancies, and data scale. Fast operations producing wrong semantics bring no value to the system.

## 19. Common Pitfalls

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using `double` for money | Binary rounding error, hard reconciliation | `BigDecimal` or contracted integer minor units |
| Storing `100` without currency | Unknown which currency 100 belongs to | `Money = amount + currency` |
| Assuming all currencies have 2 decimals | Wrong for JPY, VND, and other currencies | Check minor-unit rules per currency |
| Storing `quantity=2500` without unit | Ambiguous whether 2500 g or kg | Pair unit with value or name canonical column explicitly |
| Adding two quantities of different dimensions | Meaningless result | Check dimension and convert before adding |
| Multiplying price/kg directly by grams | Off by 1,000x | Convert quantity to the price's unit |
| Mixing `15` and `0.15` for 15% | Off by 100x | Consistent field naming and rate conventions |
| Rounding at every step | Invoice total discrepancies | Specify rounding mode and rounding point |
| Converting old orders with today's FX rate | Corrupts historical transactions | Persist rate, timestamp, source, settled result |
| Treating `NULL` and `0` identically | Turns "unmeasured" into "measured 0" | Model unknown/not-applicable states explicitly |
| Sorting mixed-currency amounts together | Invalid aggregate reports | Filter by currency or convert under control |
| Using unversioned unit metadata on restore | Misinterprets old data | Version reference tables and policies |

## 20. Applied Exercises

### Exercise 1: Choosing the Right Representation

Given `productPrice = 19.99`, `stock = 500`, `temperature = 25`, and `discount = 10`. Add types, currency/unit, range semantics, scale, and appropriate rounding or update rules.

**Hint:** A price needs `Money` (explicit currency); stock can be whole pieces or a mass `Quantity`; temperature needs a scale; discount must specify `10%` vs. `0.10 ratio`.

### Exercise 2: Calculating Unit Price by Weight

A customer buys `2,500 g` of goods priced at `12.50 USD/kg`. Compute the pre-tax subtotal and explain why units must be converted before multiplying.

**Answer hint:** `2,500 g = 2.5 kg`; subtotal `2.5 × 12.50 = 31.25 USD`. Multiplying `2,500 × 12.50` treats grams as kilograms, producing a result 1,000x too large.

### Exercise 3: Comparing `BigDecimal`

Explain why `new BigDecimal("10.0").equals(new BigDecimal("10.00"))` returns `false`, while `compareTo` returns `0`. How would you define uniqueness for selling prices in the database regardless of input scale?

**Hint:** Numeric value matches while scale differs. Define a canonical scale for prices and enforce matching `NUMERIC` scale/constraints in the database where needed.

### Exercise 4: Data Lacking Semantics

A table stores `amount DECIMAL(18,2)` and `currency_code`, yet the application executes `SUM(amount)` across all rows. Propose how to fix the query/report when both USD and VND exist, and state what must be stored to compute a converted total.

**Hint:** Group by `currency_code`, or convert each item using an agreed FX rule and timestamp. Store source, rate, timestamp, and rounding policy for auditability.

### Exercise 5: Evolving the Data Model

An older application stored inventory in whole pieces; the new version supports kg and g. Plan a migration that preserves the meaning of old records, and state when both raw input and canonical values should be kept.

**Hint:** Verify old semantics, add unit and decimal columns, backfill by explicit rules, update readers/writers, inspect indexes/queries, and preserve raw inputs when precision auditing is required.

## 21. Checklist Before Persisting Semantic Values

- [ ] Numeric values are paired with currency, measurement unit, or classification code.
- [ ] Choice between `BigDecimal`/`NUMERIC` and integer minor units is decided and type bounds are enforced.
- [ ] Binary floating-point is never used for monetary math needing exact decimals.
- [ ] Scale, precision, rounding mode, and rounding point are specified by business rules.
- [ ] Additions/subtractions/comparisons check matching currency or dimension.
- [ ] Unit prices state **money per which unit**; quantities convert before multiplication.
- [ ] Exchange rates include direction, effective timestamp, source, and rounding policy.
- [ ] Schemas enforce non-negativity, valid unit/currency codes, and per-field bounds.
- [ ] APIs specify decimal representation and distinguish zero from unknown/null.
- [ ] Queries, indexes, and reports do not mix incompatible currencies/units meaninglessly.
- [ ] Transactions and concurrency controls guard critical writes.
- [ ] Historical data traces back to original units, rates, and rule versions where needed.
- [ ] Migrations, backups, and restores preserve both **values and how to interpret them**.

## 22. Remember

**A number does not carry its own meaning.** For money, you must know both amount and currency. For measurements, you must know quantity, unit, and dimension. For ratios, exchange rates, or contextual values, also specify direction, timestamp, source, and interpretation rules when needed.

In Java, `BigDecimal` and value objects guard arithmetic right inside the domain. At the persistence layer, schemas, constraints, transactions, queries, indexes, and recovery plans must preserve those semantics across writes, reads, and upgrades. **Persisting a value durably is only useful if the system continues to understand it accurately throughout the data lifecycle.**
