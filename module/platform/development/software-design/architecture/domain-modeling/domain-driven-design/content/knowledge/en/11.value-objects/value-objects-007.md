# Rounding Rules, Units of Measure, and Compatibility Checks in Calculations

In a sales system, the calculation `100000 + 50000` looks simple. Yet if the two values represent money in different currencies, addition is no longer valid. If `100000` is Vietnamese Dong and `50000` is US Dollars, adding the two numbers directly produces a meaningless result. Likewise, you cannot add 2 meters to 3 kilograms, nor can you arbitrarily round every result to two decimal places.

In Domain-Driven Design (DDD), **Value Objects** represent values with distinct meaning and rules, such as `Money`, `Length`, `Weight`, `Quantity`, `Percentage`, or `Temperature`. When calculations live on these value types, the model can verify units, currencies, precision, and rounding policies before producing a result.

Precision is not purely a technical concern. How taxes, fees, prices, billable weights, or durations are rounded can affect customer fairness and financial outcomes. Therefore, rules must originate from the domain, be confirmed with experts, and be enforced consistently.

After this lesson, you will be able to:

- Distinguish between *precision* and *scale*.
- Select and explain common rounding modes.
- Determine when and where rounding applies in a business workflow.
- Represent monetary amounts and measured quantities using Value Objects.
- Validate currency, unit, and dimension compatibility before computing.
- Design unit conversions and currency exchanges with explicit rules.

## 1. Why Must Calculations Understand Value Semantics?

A numeric type such as `int`, `long`, `double`, or `BigDecimal` only represents a numeric value. By itself, it does not tell you whether that number is money, product quantity, length, percentage, or time. When all quantities are passed as raw numbers, a program can perform operations that are syntactically valid yet wrong in business terms.

Example:

```java
BigDecimal total = price.add(weight);
```

If `price` is money and `weight` is kilograms, the compiler still accepts the addition because both are `BigDecimal`. Yet the result is meaningless. Similarly, adding two monetary amounts in different currencies cannot be performed directly.

Value Objects bring semantics into the type system:

```text
Money(100000, VND) + Money(50000, USD)  -> incompatible
Length(2, METER) + Mass(3, KILOGRAM)    -> incompatible
Length(2, METER) + Length(30, CM)       -> computable after converting to the same unit
Money(100000, VND) + Money(50000, VND)  -> valid if policy permits
```

A valid calculation must verify at least three things:

1. **Value kind:** do both operands share compatible domain meaning or a valid mathematical relationship?
2. **Units:** are currencies, units of measure, or dimensions compatible?
3. **Arithmetic rules:** do precision, rounding, bounds, and timing of application follow policy?

## 2. How Do Precision and Scale Differ?

Two concepts frequently confused when working with decimals are *precision* and *scale*.

- **Precision** is the total number of significant digits represented.
- **Scale** is the number of digits to the right of the decimal point in a `BigDecimal` representation.

In `BigDecimal`, scale can also be negative, such as a value represented as a multiple of 10. Therefore, describing scale as "the number of digits to the right of the decimal point" is the common interpretation when scale is non-negative, not the full expressive capability of the type.

Example with `123.450`:

| Value | Precision | Scale |
|---|---:|---:|
| `123.450` | 6 | 3 |
| `123.45` | 5 | 2 |
| `123` | 3 | 0 |
| `0.0012` | 2 | 4 |

Scale does not indicate the number of significant digits. `0.0012` has scale 4 yet precision is only 2. Precision and scale are also not synonymous with business accuracy: a number may be stored to 8 decimal places while the input data is accurate to only 2 decimal places.

In Java, `BigDecimal` tracks both numeric value and scale. Example:

```java
BigDecimal a = new BigDecimal("12.5");
BigDecimal b = new BigDecimal("12.50");

System.out.println(a.compareTo(b) == 0); // true: same numeric value
System.out.println(a.equals(b));         // false: different scale
```

`compareTo()` compares numeric values, whereas `equals()` checks both value and scale. This matters when using `BigDecimal` inside Value Objects. If the domain treats `12.5` and `12.50` as the same monetary amount, the model must normalize scale or define equality consistent with that rule.

### Do Not Use One Fixed Scale for Every Quantity

Not every currency has the same number of decimal places; nor should every monetary calculation immediately round to the display precision. Some currencies have a smallest unit of 1, while others have 0.01 or 0.001. Furthermore, rate calculations, taxes, discount allocations, or currency conversions may need to retain extra intermediate digits before rounding the final result.

Therefore, distinguish between:

- **Storage scale:** the number of decimal digits the data structure can hold.
- **Calculation scale:** the precision required during intermediate steps.
- **Settlement/recording scale:** the final precision mandated by business rules or regulations.
- **Display scale:** the number of digits presented in the UI or on documents.

These four levels may coincide in a simple use case, but you should not assume they are always identical.

In databases, `DECIMAL(p, s)` or `NUMERIC(p, s)` typically uses `p` for precision and `s` for scale. For example, `DECIMAL(19, 4)` allows up to 19 total digits, including 4 digits in the fractional part. This is a storage constraint; it does not determine how taxes are computed, settlements are rounded, or UI values are formatted.

## 3. Rounding Is a Business Decision

Rounding converts a value with many digits into a value at a chosen precision. Multiple rounding modes exist and produce different results at boundary cases.

For example, rounding `2.5` to an integer can yield 3 or 2 depending on the mode. With negative numbers, differences are even easier to miss if you only test positive numbers.

### Common Rounding Modes

| Mode | Meaning | Example Rounding to Integer |
|---|---|---|
| `UP` | Rounds away from zero whenever non-zero digits are discarded | `2.1 -> 3`, `-2.1 -> -3` |
| `DOWN` | Truncates remainder, moving toward zero | `2.9 -> 2`, `-2.9 -> -2` |
| `CEILING` | Rounds toward positive infinity | `2.1 -> 3`, `-2.1 -> -2` |
| `FLOOR` | Rounds toward negative infinity | `2.1 -> 2`, `-2.1 -> -3` |
| `HALF_UP` | Nearest neighbor; ties round away from zero | `2.5 -> 3`, `-2.5 -> -3` |
| `HALF_DOWN` | Nearest neighbor; ties round toward zero | `2.5 -> 2`, `-2.5 -> -2` |
| `HALF_EVEN` | Nearest neighbor; ties round toward the even last digit | `2.5 -> 2`, `3.5 -> 4` |
| `UNNECESSARY` | Disallows loss of precision; throws an error if rounding is required | `2.5 -> error` when rounding to integer |

In Java, these modes are represented by `java.math.RoundingMode`.

### Examples with HALF_UP and HALF_EVEN

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");

a.setScale(0, RoundingMode.HALF_UP);   // 3
b.setScale(0, RoundingMode.HALF_UP);   // 4

a.setScale(0, RoundingMode.HALF_EVEN); // 2
b.setScale(0, RoundingMode.HALF_EVEN); // 4
```

`HALF_EVEN` is also known as *banker's rounding*. Across certain series of calculations, this approach reduces the bias of always pushing exact half-ties in one direction. However, you cannot conclude it always fits financial domains. Contracts, regulations, accounting standards, or company policies may mandate `HALF_UP`, `DOWN`, or a custom rule.

### Test Negative Numbers Too

Do not write tests solely for positive numbers. `CEILING` and `FLOOR` behave differently for negative values:

```java
new BigDecimal("-2.1").setScale(0, RoundingMode.CEILING); // -2
new BigDecimal("-2.1").setScale(0, RoundingMode.FLOOR);   // -3
```

For instance, negative numbers can appear in adjustment entries, refunds, or variance amounts. Choosing the wrong mode can skew results in an unintended direction.

## 4. Where in a Workflow Should Rounding Happen?

Not only the rounding mode, but also **when rounding happens** affects the outcome. A calculation may round per line item, per group, or once on the total.

Suppose there are three tax lines, each with an exact amount of `0.335`, needing to be rounded to two decimal places using `HALF_UP`:

- Round per line: `0.335 -> 0.34`; the sum of three lines is `1.02`.
- Sum first, then round: `0.335 × 3 = 1.005`; rounding the total yields `1.01`.

The two results differ by `0.01`. No universal mathematical choice can replace business policy. The business must specify whether tax is computed per line item, per invoice, per tax group, or per applicable regulation.

A monetary calculation workflow may include these milestones:

1. Retain sufficiently high precision when computing unit prices, rates, discounts, and taxes.
2. Apply allocation rules if a total must be split across multiple lines.
3. Round at the exact boundary specified by policy.
4. Persist the recorded amount so invoices, payments, and reports use the exact same figure.
5. Format according to display rules without arbitrarily altering the recorded value.

Do not round at every step just because the UI displays two decimal places. Premature rounding can accumulate errors; conversely, keeping too many digits until the very end is also wrong if regulations mandate per-line rounding.

### Settlement Rounding vs. Display Rounding

Suppose the system stores a computed result of `12.34567`, while the screen displays `12.35`. If it is purely for viewing, you can format on presentation without altering the underlying data. If this is an amount payable, you must apply the recording policy and persist the rounded result as prescribed.

Clearly distinguish:

- `roundForSettlement`: rounds to determine the amount to be settled.
- `formatForDisplay`: formats for human reading.

Do not use a single generic `round()` function for both purposes without expressing the policy.

## 5. Money as a Value Object with Currency and Rounding Policy

Money is not merely a decimal number. At minimum, a monetary amount requires:

- **Amount:** numeric value.
- **Currency:** currency type.

In some domains, `Money` also needs rules for scale, rounding, bounds, smallest unit, or conversion.

### Addition and Subtraction

Add or subtract two monetary amounts directly only when currencies are compatible:

```text
Money(100000, VND) + Money(50000, VND) = Money(150000, VND)
Money(100, USD) - Money(25, USD)       = Money(75, USD)
Money(100, USD) + Money(50, EUR)       = invalid
```

If cross-currency addition is needed, there must be an explicit conversion step with an exchange rate, rate source, effective timestamp, and rounding policy. Never silently pick one currency as the resulting currency.

### Multiplication and Division

You can multiply `Money` by a dimensionless factor, such as a tax rate or quantity. The result must be handled according to the use case's scale and rounding policy.

```text
Money(100000, VND) × Rate(0.10) = Money(10000, VND)
Money(120000, VND) ÷ 3         = value requiring allocation/rounding policy
```

Dividing an amount across multiple parts often produces a remainder. The domain must decide which line receives the remainder, which account retains it, or how it is resolved. Never let rounding errors or library division behavior decide business outcomes on their own.

### Currency Fraction Digits Are Not the Only Policy

Java's `Currency.getDefaultFractionDigits()` provides the default number of decimal places per currency metadata. This is useful information for formatting or validating certain transactions, but is insufficient to govern all calculations.

For example, VND is usually displayed and settled in whole units, yet a model may need to retain fractional digits during allocation or internal pricing before aggregation. A currency having 2 default fraction digits likewise does not mean every intermediate calculation must round at scale 2.

Let domain policies define the scale and rounding mode for each purpose: list price, tax, fees, settlement, refunds, conversion, and display.

## 6. Value Objects for Rates, Taxes, and Percentages

Percentages are a common source of confusion. `10%` can be represented as `10`, `0.10`, or `1000` basis points. Without a consistent convention, multiplication can be off by a factor of 100 or 10,000.

A clear representation is using `Rate` with a decimal convention:

```text
Rate(0.10) = 10%
Rate(0.075) = 7.5%
```

Or using basis points when the domain regularly works in 0.01% increments:

```text
100 basis points = 1%
750 basis points = 7.5%
```

Do not mix two conventions in the same data type. Type names and factory methods should indicate the input unit, such as `Rate.fromDecimal(0.10)` or `Rate.fromBasisPoints(1000)`.

### Calculating Tax

Suppose the taxable price is `250000 VND` and the tax rate is `8%`:

```text
Tax = 250000 × 0.08 = 20000 VND
```

If the result has fractional digits, policy must determine whether rounding is per line or on the total, at which scale, and with which mode. With multiple tax rates, exemptions, or effective dates, `TaxRate` and `TaxPolicy` may be separate domain concepts.

Do not scatter a literal `0.08` constant across the codebase. A named `Rate` Value Object or policy tells readers whether it is a tax rate, discount rate, or allocation ratio.

## 7. Units of Measure and Dimensions

A *unit of measure* indicates how a quantity is expressed. A *dimension* describes the kind of quantity, such as length, mass, time, volume, or temperature.

Examples:

| Quantity | Units | Example |
|---|---|---|
| Length | meter (m), centimeter (cm), inch (in) | `Length(2, METER)` |
| Mass | kilogram (kg), gram (g) | `Mass(1.5, KILOGRAM)` |
| Volume | liter (L), milliliter (mL) | `Volume(500, MILLILITER)` |
| Time | second (s), minute (min), hour (h) | `Duration(30, MINUTE)` |
| Temperature | degree Celsius (°C), Fahrenheit (°F), Kelvin (K) | `Temperature(25, CELSIUS)` |
| Area | square meter (m²), square centimeter (cm²) | `Area(12, SQUARE_METER)` |

A quantity can be expressed in multiple units sharing the same dimension. 2 meters and 30 centimeters are both lengths, so they can be converted to the same unit and added. 2 meters and 3 kilograms belong to two different dimensions and cannot be added.

### Compatibility Rules for Addition and Subtraction

Addition and subtraction normally require the same dimension and the same unit system after normalization:

```text
2 m + 30 cm = 2.30 m
1.5 kg + 250 g = 1.75 kg
2 m + 3 kg = invalid
```

Adding two different units can be permitted if they share the same dimension and have a well-defined conversion rule. However, do not automatically convert when units belong to different systems or conventions whose relationship is unclear.

### Multiplication and Division Produce New Dimensions

Not every operation requires identical dimensions:

- Length × Length → Area.
- Area × Length → Volume.
- Mass ÷ Volume → Density.
- Distance ÷ Time → Speed.
- Money ÷ Quantity → Unit price per unit.

These calculations require result types representing the new dimension accurately. If everything returns `BigDecimal`, code loses vital unit information.

## 8. Unit Conversions Must Be Explicit

To add or compare two quantities of the same dimension, they can be converted to a canonical unit in the domain. For example, length is normalized to meters, mass to kilograms, or time to seconds.

For linear conversions:

```text
1 m = 100 cm
1 km = 1000 m
1 kg = 1000 g
1 h = 60 min = 3600 s
```

If the source unit has value `v` and conversion factor to the base unit `f`, the canonical value is computed as `v × f`. When converting back, divide by the corresponding factor.

A conversion may be exact or produce a non-terminating decimal. For example, converting inches to centimeters via the factor 2.54 can be represented exactly as a finite decimal. Yet conversions like Fahrenheit to Celsius involve dividing by 9 and can produce repeating decimals. That requires a precision and rounding policy.

### Temperature Is an Example That Is Not Just a Multiplier

Converting Celsius to Fahrenheit requires both a factor and an offset:

\[
F = C \times \frac{9}{5} + 32
\]

Therefore, not every unit conversion can be modeled with a single multiplicative factor. Some units follow affine formulas or custom rules. Use converters tailored to the quantity kind and define precision when dividing.

### Do Not Round Too Early During Unit Conversion

If a conversion feeds into an exact decision, keep intermediate precision sufficiently high before applying the rounding policy at the domain-specified boundary. If a conversion is strictly for display, format the output without altering the canonical value.

## 9. Java Value Object for Money

The following example illustrates keeping `amount` and `currency` together, enforcing matching currencies on addition, and requiring an explicit policy when rounding.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount is required");
        Objects.requireNonNull(currency, "currency is required");
        // Normalize representation so 10.0 and 10.00 share the same numeric form.
        amount = amount.stripTrailingZeros();
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    public Money multiply(BigDecimal factor) {
        Objects.requireNonNull(factor, "factor is required");
        return new Money(amount.multiply(factor), currency);
    }

    public Money round(int scale, RoundingMode mode) {
        return new Money(amount.setScale(scale, mode), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other is required");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
```

This is an illustrative Value Object. In a real application, you may need amount bounds, custom scale policies, negative value controls, division definitions, and domain-specific equality rules. `stripTrailingZeros()` normalizes numeric representation for this example, but does not replace a rounding policy or persistence rules.

A policy can be represented separately:

```java
import java.math.RoundingMode;
import java.util.Objects;

public record MoneyRoundingPolicy(int scale, RoundingMode mode) {
    public MoneyRoundingPolicy {
        Objects.requireNonNull(mode);
    }
}
```

An application or domain service can select a policy per use case: tax calculation, payment, refund, or display. Do not let `Money` guess business rules from the currency name when the domain has its own policies.

### Constructing BigDecimal Properly

Do not construct `BigDecimal` from a `double` literal like this:

```java
new BigDecimal(0.1); // May retain the approximate binary representation of double
```

Construct it from a decimal string or exact decimal data:

```java
new BigDecimal("0.1");
BigDecimal.valueOf(0.1); // Converts from double's decimal string representation
```

For financial data, reading decimal strings from requests/databases is usually clearest. `BigDecimal` avoids binary floating-point errors from `double`, though it does not automatically choose the domain's scale or rounding policy.

Another point to watch is that division can yield non-terminating decimals. For example, `1 / 3` has no finite decimal representation. Calling `divide()` without specifying a scale or `MathContext` can throw `ArithmeticException`. Explicitly choose precision and rounding mode for division:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal third = BigDecimal.ONE.divide(
    new BigDecimal("3"), 8, RoundingMode.HALF_EVEN
); // 0.33333333
```

## 10. Java Value Object for Length and Units

The following example normalizes length to meters. Addition always happens on canonical values; displaying in another unit is handled via a conversion method.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

enum LengthUnit {
    METER("1"),
    CENTIMETER("0.01"),
    KILOMETER("1000"),
    INCH("0.0254");

    private final BigDecimal metersPerUnit;

    LengthUnit(String metersPerUnit) {
        this.metersPerUnit = new BigDecimal(metersPerUnit);
    }

    BigDecimal toMeters(BigDecimal value) {
        return value.multiply(metersPerUnit);
    }

    BigDecimal fromMeters(BigDecimal meters, int scale, RoundingMode mode) {
        return meters.divide(metersPerUnit, scale, mode);
    }
}

public record Length(BigDecimal meters) {
    public Length {
        Objects.requireNonNull(meters);
        meters = meters.stripTrailingZeros();
    }

    public static Length of(BigDecimal value, LengthUnit unit) {
        Objects.requireNonNull(unit);
        return new Length(unit.toMeters(value));
    }

    public Length add(Length other) {
        return new Length(meters.add(other.meters));
    }

    public Length subtract(Length other) {
        return new Length(meters.subtract(other.meters));
    }

    public BigDecimal in(LengthUnit unit, int scale, RoundingMode mode) {
        return unit.fromMeters(meters, scale, mode);
    }
}
```

Usage example:

```java
Length total = Length.of(new BigDecimal("2"), LengthUnit.METER)
    .add(Length.of(new BigDecimal("30"), LengthUnit.CENTIMETER));

BigDecimal centimeters = total.in(
    LengthUnit.CENTIMETER, 2, RoundingMode.UNNECESSARY
); // 230.00
```

This example chooses meters as the canonical unit and rounds only upon conversion/display. In a real domain, determine value bounds, measurement precision, negative handling, and whether cross-system units are allowed.

Do not create a generic `Quantity` containing just `BigDecimal value` and `String unit` and let everywhere add them freely. Dedicated types like `Length`, `Mass`, `Volume`, or a dimension-checked generic type prevent unit mix-ups right at the API.

## 11. Compatibility Checks by Operation

Not every operation requires identical units. Rules must be defined according to dimension and the meaning of the result.

| Operation | Compatibility Condition | Example Result Type |
|---|---|---|
| Length + Length | Same dimension; convert to canonical unit | Length |
| Mass - Mass | Same dimension; convert to canonical unit | Mass |
| Money + Money | Same currency or explicit conversion | Money |
| Length × Length | Units multipliable according to dimension rules | Area |
| Mass ÷ Volume | Compatible conversion system | Density |
| Money ÷ Quantity | Non-zero quantity with defined unit | UnitPrice or MoneyPerUnit |
| Money × Rate | Dimensionless rate or clear ratio semantics | Money |
| Temperature + Temperature | Not a standard operation in most domains | Must clarify physical/business meaning |

Many operations look valid arithmetically yet are invalid in the domain. For instance, adding two absolute temperatures may make no sense, whereas adding a temperature delta to an absolute temperature does. If the domain works with temperatures, you may need to distinguish `Temperature` from `TemperatureDelta`.

### Checking Currency During Conversion

Do not write:

```java
Money total = usd.add(eur); // Invalid without conversion
```

A conversion operation needs explicit information:

- Source and target currencies.
- Exchange rate and direction of application.
- Source providing the rate.
- Effective timestamp or date.
- Intermediate precision and rounding policy.
- Purpose of conversion: reporting, quoting, payment, or settlement.

For example, converting `100 USD` to VND is not merely multiplying by an arbitrary number. Rates can vary by time, source, and transaction type. An `ExchangeRate` or domain service can represent this information.

## 12. Units in Real-World Business Rules

### Dimensional (Volumetric) Weight

A shipping carrier may charge based on actual weight or dimensional weight derived from package dimensions. A formula might be:

\[
\text{Volumetric Weight} = \frac{L \times W \times H}{\text{Divisor}}
\]

Here, length, width, and height must share the same unit system; the divisor carries matching units so the result comes out in kilograms or the prescribed mass unit. If one dimension is in centimeters and another is in meters, multiplying directly produces an error.

Policy may also require rounding up to the nearest 0.5 kg or 1 kg increment. This is a domain billing rule, not number formatting. For example, `2.1 kg` may be billed as `2.5 kg` if the shipping contract specifies rounding up in half-kilogram increments.

### Merchandise Quantities

Quantities may be integers for countable items such as shirts or books. However, weighed or measured goods such as rice, fabric, or fuel may require decimals and specific units.

`Quantity(1, PIECE)` and `Quantity(1, KILOGRAM)` are not interchangeable. For goods sold by weight, the domain must specify weighing precision, base unit, tolerance, and rounding when pricing.

### Duration and Time-Based Billing

A service may bill by the minute, hour, or day. `Duration(90, MINUTE)` is equivalent to `Duration(1.5, HOUR)` when domain rules use a 60-minute hour. However, billable time may round up in 15-minute increments or charge per whole calendar day. Physical unit conversion should not replace billing policy.

For example, an actual duration of 61 minutes might be billed as 2 hours if the contract specifies rounding up to the next hour. Another system may bill strictly by the minute. Both can be right in their respective domains.

## 13. Input Validation and Valid Bounds

Value Objects should protect the basic validity rules of the value. For example:

- `Money` requires a valid currency and may restrict negative values depending on context.
- `Quantity` may have to be greater than 0 when ordering, yet allow negative numbers in an adjustment entry.
- `Percentage` may fall between 0 and 1 or 0 and 100 depending on representation.
- `Length` may be non-negative in certain use cases.
- `Duration` may allow negative values if representing a signed time difference, but not if representing service duration.

Do not impose one global validation rule if different contexts have different rules. For example, `Money` used for refunds may allow negative amounts to represent credit entries, whereas `PaymentRequest` may require positive amounts. Rules should live on the Value Object or behavior matching its domain meaning, not be imposed arbitrarily across every use case.

## 14. Process for Designing a Safe Calculation

When adding a calculation to the domain model, walk through these steps:

**Step 1: Identify the meaning of each operand.** Is the value money, a rate, quantity, mass, length, or time?

**Step 2: Identify dimensions and units.** Do both values share the same dimension? If units differ, what is the conversion rule?

**Step 3: Identify valid value ranges.** Are negative values, zero, null, or out-of-bounds values permitted?

**Step 4: Determine intermediate precision.** Could multiplication/division produce repeating decimals? How many digits must be retained to avoid material error?

**Step 5: Determine rounding policy.** Which mode, which scale, and does rounding happen per line or on the total?

**Step 6: Determine the recording point.** Which result is persisted as business fact? Which value is strictly for display?

**Step 7: Place the calculation in the right spot.** The rule may belong in a Value Object, Entity/Aggregate, or Domain Service depending on responsibilities and required data.

**Step 8: Test edge cases.** Include negative numbers, exact half-ties, very small/large values, differing currencies, differing units, and non-terminating division.

## 15. Testing Rounding and Compatibility Rules

Do not test only one happy-path example. A useful test suite should cover:

| Category | Cases to Test |
|---|---|
| Rounding ties | `2.5`, `3.5`, `-2.5` with appropriate modes |
| Boundary-adjacent values | `2.499`, `2.500`, `2.501` when rounding to integer |
| Scale | `10`, `10.0`, `10.00` and Value Object equality |
| Currency | Same-currency addition, different-currency addition, conversion with exchange rate |
| Unit conversion | Meters–centimeters, kilograms–grams, incompatible units |
| Division | Exact division, infinite repeating decimals, division by zero |
| Negative values | Refunds, adjustments, and `CEILING`/`FLOOR` |
| Allocation | Per-line rounding vs. total rounding |
| Bounds | Maximum, minimum, zero or negative quantities |

JUnit test example:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class RoundingPolicyTest {
    @Test
    void halfEvenRoundsTiesToEven() {
        assertEquals(new BigDecimal("2"),
            new BigDecimal("2.5").setScale(0, RoundingMode.HALF_EVEN));
        assertEquals(new BigDecimal("4"),
            new BigDecimal("3.5").setScale(0, RoundingMode.HALF_EVEN));
    }

    @Test
    void additionRejectsDifferentCurrencies() {
        Money usd = new Money(new BigDecimal("10"), Currency.getInstance("USD"));
        Money eur = new Money(new BigDecimal("5"), Currency.getInstance("EUR"));

        assertThrows(IllegalArgumentException.class, () -> usd.add(eur));
    }
}
```

The illustrative test requires the imports and JUnit configuration matching the project. In real test suites, verify both business outcomes and that incompatible operations are rejected.

## 16. Common Mistakes

**Using `double` for money or quantities needing exact decimals.** Binary floating-point numbers cannot represent many decimal fractions accurately. Use `BigDecimal` or an appropriate decimal type and specify how values are constructed.

**Rounding everything to two decimal places.** Currencies, taxes, rates, weights, and units of measure have different policies. Scale must come from the domain.

**Rounding after every calculation.** This can accumulate drift. Only round at boundaries specified by policy.

**Failing to distinguish rounding from truncation.** `DOWN` moves toward 0, whereas `FLOOR` moves toward negative infinity. The two modes differ for negative numbers.

**Adding different currencies.** Explicit conversion with an exchange rate and effective timestamp is required.

**Adding quantities of different dimensions.** `Length` and `Mass` cannot be added even if both are stored as `BigDecimal`.

**Using a unitless `Quantity` type.** The value `10` does not tell you whether it is 10 pieces, 10 kilograms, or 10 liters.

**Using a conversion factor while forgetting the offset.** Some conversions like Celsius–Fahrenheit are not a simple factor multiplication.

**Letting the UI decide calculation rules.** Display formatting should never alter monetary amounts or quantities recorded by the domain.

**Using `Currency.getDefaultFractionDigits()` as the sole policy.** Currency metadata is helpful but does not replace the calculation rules of each business domain.

## 17. Self-Check Exercise

A store sells coffee by the kilogram, charges shipping based on dimensional weight, and applies a percentage tax rate. An order has three line items. The system receives values from multiple sources and must generate an invoice.

Answer the following:

1. Which Value Objects should be used to represent money, tax rate, mass, and package dimensions?
2. Can `1.2 kg` be added to `300 g`? How should conversion happen?
3. Can `1.2 kg` be added to `300 ml`? Why or why not?
4. If each line item's tax has many decimal digits, which rounding policy must the business define?
5. If the total tax computed differs from the sum of rounded tax lines, how should the discrepancy be handled?
6. If shipping weight is rounded up in 0.5 kg increments, is that a display rule or a business rule?
7. If a customer pays in USD while prices are listed in VND, what information is needed to convert?

Hints:

- Use `Money(amount, currency)`, `Rate`, `Mass`, `Length`, and Value Objects with explicit units.
- `1.2 kg + 300 g` is valid after converting `300 g` to `0.3 kg`, yielding `1.5 kg`.
- `kg` and `ml` are mass and volume, so they cannot be added directly. If deriving mass from volume is needed, an appropriate density for the product type and measurement conditions is required.
- Per-line vs. total tax rounding must follow policy and applicable regulations. Tests are needed to avoid unexplained discrepancies.
- Rounding billable weight up in 0.5 kg increments is a pricing rule if it affects what the customer pays.
- USD/VND conversion requires exchange rate, source, effective timestamp, rate direction, intermediate scale, and rounding policy.

## Conclusion

Domain calculations must understand value semantics, units, and arithmetic rules. `BigDecimal` represents decimals more accurately than `double`, yet does not automatically decide precision, scale, or rounding mode. Those decisions must be modeled as policies aligned with the business.

Value Objects like `Money`, `Rate`, `Length`, `Mass`, and `Duration` bring currency, dimension, unit, and valid bounds into the type system. When adding, subtracting, multiplying, dividing, or converting, the system can verify compatibility before computing. Explicitly define where rounding occurs, retain sufficient intermediate precision, test edge cases, and persist recorded results per policy. As a result, calculations become understandable, consistent, and explainable throughout the system's lifecycle.
