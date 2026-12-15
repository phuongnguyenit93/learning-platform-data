# BigDecimal, Scale, and Rounding Policies

In Java 27, `BigDecimal` in the `java.math` package is an arbitrary-precision decimal number type suited when exact values and **rounding rules** must be controlled: pricing, taxes, discounts, measured quantities, or reconciliation. Unlike `double`, `BigDecimal` represents a number as an **unscaled integer value** (*unscaled value*) and a **scale**, enabling decimal arithmetic to produce exact results whenever the mathematical result has a finite decimal representation.

However, merely switching from `double` to `BigDecimal` **does not automatically guarantee business correctness**. A system can still be wrong if it rounds too early, picks the wrong `RoundingMode`, uses `scale` inconsistently, adds amounts in different currencies, or confuses numerical value comparison with `equals()`.

This lesson explains how to use `BigDecimal`, `MathContext`, and `RoundingMode` as supported in Java 27, and builds a transparent calculation policy verifiable through exercises and a complete example.

## 1. When to Choose `BigDecimal` Over `double`?

`float` and `double` use IEEE 754 binary floating-point representation. Familiar decimal fractions such as `0.1` **have no finite binary representation**, so arithmetic can introduce precision errors:

```java
double result = 0.1 + 0.2;
System.out.println(result);        // 0.30000000000000004
System.out.println(result == 0.3); // false
```

For values created from decimal strings, `BigDecimal` avoids this binary conversion error:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

BigDecimal sum = a.add(b);

System.out.println(sum.toPlainString()); // 0.3
System.out.println(sum.compareTo(new BigDecimal("0.3")) == 0); // true
```

| Criterion | `double` | `BigDecimal` |
|---|---|---|
| Representation mechanism | Binary floating-point, finite precision | Unscaled integer + decimal scale |
| Exact storage of `0.1` | No, in binary form | Yes, when constructed from `"0.1"` |
| Speed and overhead | Generally fast, low memory | Extra allocation and processing cost |
| Operations | Operators `+`, `-`, `*`, `/` | Methods `add`, `subtract`, `multiply`, `divide` |
| Rounding policy | Per floating-point arithmetic and specific APIs | Explicit `RoundingMode` and `MathContext` |
| Typically suited for | Science, graphics, simulations tolerating error | Finance, decimal measurements, policy-driven reconciliation |

`BigDecimal` is not the default choice for every calculation. For sensor readings or simulations where performance and binary error models fit, `double` remains a reasonable choice. For monetary amounts requiring decimal places governed by business contracts, `BigDecimal` is usually more appropriate.

## 2. `BigDecimal` Stores Values Using `unscaledValue` and `scale`

A `BigDecimal` is defined as:

```text
value = unscaledValue × 10^(-scale)
```

- `unscaledValue()` returns a `BigInteger`.
- `scale()` is an `int` describing the number of digits to the right of the decimal point when `scale` is non-negative.
- `precision()` is the total number of decimal digits in the unscaled value, **not** synonymous with `scale`.

Example:

```java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.unscaledValue()); // 1234500
System.out.println(amount.scale());         // 4
System.out.println(amount.precision());     // 7
System.out.println(amount.toPlainString()); // 123.4500
```

The same numerical value can have multiple representations:

| Construction expression | Unscaled value | Scale | Precision | Value |
|---|---:|---:|---:|---|
| `new BigDecimal("12.3")` | 123 | 1 | 3 | 12.3 |
| `new BigDecimal("12.30")` | 1230 | 2 | 4 | 12.30 |
| `new BigDecimal("0.005")` | 5 | 3 | 1 | 0.005 |
| `BigDecimal.valueOf(12345, 2)` | 12345 | 2 | 5 | 123.45 |
| `new BigDecimal("1E+3")` | 1 | -3 | 1 | 1000 |

**Scale can be negative.** For example, `1E+3` means `1 × 10³`, corresponding to a scale of `-3`. Do not treat scale as always meaning "number of digits after the decimal point" intuitively when scientific notation or trailing-zero stripping is involved.

### Precision and Scale Are Distinct Concepts

- `scale = 2` refers to **decimal point position**: `123.45` has scale 2.
- `precision = 5` refers to **significant digits retained**: `123.45` has precision 5.
- A number can have high precision and small scale, or high scale and very low precision: `0.00001` has scale 5 and precision 1.

These two concepts correspond to two different kinds of rounding: **`setScale`** fixes the number of decimal places; **`MathContext`** caps the total number of significant digits.

## 3. Constructing `BigDecimal` Safely

How you construct a `BigDecimal` directly affects the stored value.

### Prefer Decimal Strings When the Source Is Decimal

```java
BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.10");
BigDecimal quantity = BigDecimal.valueOf(3);

System.out.println(price.multiply(quantity)); // 59.97
```

Use `new BigDecimal("19.99")` when input is a decimal string, or `BigDecimal.valueOf(long)` for integers.

### Do Not Construct Decimal Values Using `new BigDecimal(double)`

```java
BigDecimal fromBinary = new BigDecimal(0.1);
BigDecimal fromDoubleString = BigDecimal.valueOf(0.1);
BigDecimal fromText = new BigDecimal("0.1");

System.out.println(fromBinary);
// 0.1000000000000000055511151231257827021181583404541015625
System.out.println(fromDoubleString); // 0.1
System.out.println(fromText);         // 0.1
```

`new BigDecimal(0.1)` takes the **actual binary value of the `double`** and converts it to its exact decimal representation, exposing the long fractional residue. `BigDecimal.valueOf(double)` uses the canonical string form of `Double.toString(double)`, so it usually yields a shorter, expected representation.

However, `valueOf(double)` **cannot recover** data already corrupted by prior `double` arithmetic:

```java
double calculated = 0.1 + 0.2;

BigDecimal afterBinaryMath = BigDecimal.valueOf(calculated);
System.out.println(afterBinaryMath); // 0.30000000000000004
```

If the source is prices or decimal numbers from an API or file, keep the original string or convert directly to a decimal type at the input boundary instead of passing through `double`.

### Constants and Naming

`BigDecimal.ZERO`, `BigDecimal.ONE`, `BigDecimal.TWO`, and `BigDecimal.TEN` are convenient constants. Place business rates in clearly named constants:

```java
private static final BigDecimal VAT_RATE = new BigDecimal("0.10");
private static final BigDecimal DISCOUNT_RATE = new BigDecimal("0.05");
```

These rates are **illustrative assumptions for the example**. Never assume `0.10` is the default tax rate for any country, product, date, or transaction type.

## 4. `BigDecimal` Immutability and Basic Operations

`BigDecimal` is **immutable**. Every operation returns a result object; it never mutates the original value.

```java
BigDecimal balance = new BigDecimal("100.00");

balance.add(new BigDecimal("25.00"));
System.out.println(balance); // 100.00

balance = balance.add(new BigDecimal("25.00"));
System.out.println(balance); // 125.00
```

Common methods:

| Method | Role |
|---|---|
| `add(other)` | Addition |
| `subtract(other)` | Subtraction |
| `multiply(other)` | Multiplication |
| `divide(other, scale, roundingMode)` | Division with target scale and rounding policy |
| `remainder(other)` | Remainder according to `BigDecimal` rules |
| `abs()`, `negate()` | Absolute value and sign negation |
| `pow(int)` | Non-negative integer exponentiation in the basic overload |
| `compareTo(other)` | Numerical value ordering comparison |
| `signum()` | Returns `-1`, `0`, or `1` by sign |

Example:

```java
BigDecimal a = new BigDecimal("10.50");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.add(b));      // 12.50
System.out.println(a.subtract(b)); // 8.50
System.out.println(a.multiply(b)); // 21.0000
System.out.println(a.negate());    // -10.50
```

The value `21.0000` is exact and has scale 4. This is not a bug: exact multiplication by default has a preferred scale equal to the **sum** of the two operands' scales.

### Preferred Scale of Operations

Without a `MathContext`, arithmetic operations return exact results whenever possible:

| Operation | Preferred scale |
|---|---|
| `add` | `max(scale(a), scale(b))` |
| `subtract` | `max(scale(a), scale(b))` |
| `multiply` | `scale(a) + scale(b)` |
| `divide` | `scale(a) - scale(b)`, though a larger scale may be needed to represent the exact quotient |

Example:

```java
BigDecimal one = new BigDecimal("1.20");
BigDecimal two = new BigDecimal("2.0");

System.out.println(one.add(two));      // 3.20
System.out.println(one.multiply(two)); // 2.400
```

When displaying currency with two decimal places, do not silently assume every multiplication yields the desired scale. **Scale policies must be applied at the business-defined points**, not merely judged by the printed string form.

## 5. `setScale`: Fixing Decimal Places

`setScale(newScale, roundingMode)` returns a value with the **requested scale**. When decreasing scale requires discarding non-zero digits, `roundingMode` determines how to round.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("12.345");

System.out.println(value.setScale(2, RoundingMode.HALF_UP)); // 12.35
System.out.println(value.setScale(2, RoundingMode.DOWN));    // 12.34
System.out.println(value.setScale(4, RoundingMode.UNNECESSARY)); // 12.3450
```

Increasing scale does not alter numerical value; it only pads trailing zeros in the representation. Decreasing scale may require rounding.

### Using `UNNECESSARY` to Validate Input Data

If a system requires an amount to be exactly representable with at most two decimal places, you can use:

```java
static BigDecimal requireTwoDecimalPlaces(BigDecimal amount) {
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}
```

```java
System.out.println(requireTwoDecimalPlaces(
    new BigDecimal("5.5")
)); // 5.50

System.out.println(requireTwoDecimalPlaces(
    new BigDecimal("5.500")
)); // 5.50

// ArithmeticException: non-zero digits would be discarded.
// requireTwoDecimalPlaces(new BigDecimal("5.555"));
```

Point to understand: this check validates that the value **is exactly representable at scale 2**, rather than rejecting every input whose *textual form* has more than two fractional digits. `5.500` is still accepted because dropping trailing zeros loses no value. If the contract must restrict the **exact number of digits the user typed**, validate the input string separately.

Do not use `setScale(2, HALF_UP)` to silently fix invalid inputs when business rules require rejection rather than rounding. **Input validation** and **rounding computed results** are two separate responsibilities.

## 6. `RoundingMode`: Eight Current Policies

In Java 27, use the `java.math.RoundingMode` enum instead of the deprecated `int` constants `BigDecimal.ROUND_*`.

| RoundingMode | Rule |
|---|---|
| `UP` | Away from zero whenever non-zero digits are discarded |
| `DOWN` | Toward zero (truncate, never round up in magnitude) |
| `CEILING` | Toward positive infinity |
| `FLOOR` | Toward negative infinity |
| `HALF_UP` | Nearest neighbor; ties round away from zero |
| `HALF_DOWN` | Nearest neighbor; ties round toward zero |
| `HALF_EVEN` | Nearest neighbor; ties round to make the last retained digit even |
| `UNNECESSARY` | Accepts only exact results; throws `ArithmeticException` if rounding is needed |

### `HALF_UP` vs. `HALF_EVEN` on Exact Ties

```java
BigDecimal a = new BigDecimal("2.345");
BigDecimal b = new BigDecimal("2.355");

System.out.println(a.setScale(2, RoundingMode.HALF_UP));   // 2.35
System.out.println(a.setScale(2, RoundingMode.HALF_EVEN)); // 2.34

System.out.println(b.setScale(2, RoundingMode.HALF_UP));   // 2.36
System.out.println(b.setScale(2, RoundingMode.HALF_EVEN)); // 2.36
```

`HALF_EVEN` is also known as *round half to even* or *banker's rounding*: when equidistant between two representable values, it favors the value whose last retained digit is even. This property can reduce cumulative bias across many rounding operations in certain data distributions, yet **no single policy is automatically right for all financial contracts**.

### Negative Signs Change the Effect of `CEILING`/`FLOOR`

```java
BigDecimal negative = new BigDecimal("-1.231");

System.out.println(negative.setScale(2, RoundingMode.CEILING)); // -1.23
System.out.println(negative.setScale(2, RoundingMode.FLOOR));   // -1.24
System.out.println(negative.setScale(2, RoundingMode.DOWN));    // -1.23
System.out.println(negative.setScale(2, RoundingMode.UP));      // -1.24
```

`CEILING` does not mean "always increase magnitude", and `FLOOR` does not mean "always truncate digits". They point toward opposite ends of the number line. For refunds or negative adjustments, this distinction can change the business outcome.

### Choose Rounding Modes by Contract, Not Habit

Examples of decisions that must be codified as policy:

- Can unit list prices be entered with more than two decimal places?
- Is tax rounded **per line**, **per tax category**, or **on the invoice total**?
- Is a discount rounded before calculating tax?
- Do negative amounts (refunds, credits) follow the same rounding rule as positive amounts?
- Which currency is used and how many fractional digits does it require?
- Must the system comply with statutory regulations, payment provider rules, or partner contracts?

Document rules in both code and business specifications, complete with boundary examples like `x.xx5` and negative cases.

## 7. `MathContext`: Limiting Significant Digits

`MathContext` combines two settings:

- `precision`: total **number of significant digits** in the result.
- `roundingMode`: how to choose a value when precision is exceeded.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("123.456");

BigDecimal bySignificantDigits = input.round(
    new MathContext(4, RoundingMode.HALF_EVEN)
);

BigDecimal byDecimalPlaces = input.setScale(
    2, RoundingMode.HALF_EVEN
);

System.out.println(bySignificantDigits); // 123.5
System.out.println(byDecimalPlaces);     // 123.46
```

`new MathContext(4, HALF_EVEN)` keeps **4 significant digits**; `setScale(2, HALF_EVEN)` keeps **2 digits after the decimal point**. They are not interchangeable.

Standard `MathContext` constants:

| Constant | Precision | RoundingMode |
|---|---:|---|
| `MathContext.UNLIMITED` | 0 (unlimited precision) | No rounding effect when precision = 0 |
| `MathContext.DECIMAL32` | 7 | HALF_EVEN |
| `MathContext.DECIMAL64` | 16 | HALF_EVEN |
| `MathContext.DECIMAL128` | 34 | HALF_EVEN |

`DECIMAL32/64/128` reflect the precision levels of the corresponding IEEE 754 decimal formats; they do not enforce IEEE exponent bounds and **do not** enforce currency-specific decimal-place rules.

Without a `MathContext`, `BigDecimal` addition, subtraction, and multiplication are performed exactly (within memory and scale limits). When passing a finite-precision context, **the operation may round right at that step**:

```java
var context = new MathContext(4, RoundingMode.HALF_EVEN);

BigDecimal result = new BigDecimal("123.456")
    .add(new BigDecimal("0.001"), context);

System.out.println(result); // 123.5
```

If the business model requires retaining full precision throughout intermediate calculations and rounding only at the end, do not pass a low-precision `MathContext` into every operation just to make numbers "look neat".

## 8. Division: When Rounding Must Be Thought Through

A quotient may or may not have a finite decimal representation:

```java
BigDecimal one = BigDecimal.ONE;

System.out.println(one.divide(new BigDecimal("8"))); // 0.125

// ArithmeticException: non-terminating decimal expansion.
// System.out.println(one.divide(new BigDecimal("3")));
```

`divide(divisor)` requires an exact result; when division produces a repeating decimal (such as `1/3`), it throws `ArithmeticException`. Division by `0` also throws an exception.

### Dividing with Explicit Scale and Rounding Mode

```java
BigDecimal ratio = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    2,
    RoundingMode.HALF_UP
);

System.out.println(ratio); // 0.33
```

The `divide(divisor, int scale, RoundingMode roundingMode)` overload fixes the **number of decimal places in the result**. This is a clear choice for display or allocation by decimal places.

### Dividing with `MathContext`

```java
var context = new MathContext(4, RoundingMode.HALF_EVEN);

BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    context
);

System.out.println(result); // 0.3333
```

Here `4` specifies **precision**, not "always 4 digits after the decimal point". For large numbers, the same precision can yield a low or even negative `scale`.

Be careful with the `divide(divisor, RoundingMode)` overload, which uses the **dividend's scale** as the result scale. For instance, `BigDecimal.ONE.divide(new BigDecimal("8"), HALF_UP)` can round to `0` because `BigDecimal.ONE` has scale 0. Because this is error-prone, prefer overloads with an explicit `scale` or a policy-matched `MathContext`.

### Do Not Round Division Results Too Early

Consider splitting `1` monetary unit into three parts at `scale = 2`:

```java
BigDecimal oneUnit = new BigDecimal("1.00");

BigDecimal share = oneUnit.divide(
    BigDecimal.valueOf(3),
    2,
    RoundingMode.HALF_UP
);

System.out.println(share);                             // 0.33
System.out.println(share.multiply(BigDecimal.valueOf(3))); // 0.99
```

The sum of the three shares is only `0.99`, missing `0.01`. If the business requires **preserving the sum**, you need a **remainder allocation algorithm**: for example, two shares of `0.33` and the last receiving `0.34`, rather than simply calling `divide`, multiplying back, and assuming the sum matches the original total.

## 9. `equals`, `compareTo`, and Collection Consequences

This is an essential difference between `BigDecimal` and many other value types:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));       // false
System.out.println(a.compareTo(b));    // 0
System.out.println(a.hashCode() == b.hashCode()); // false in this example
```

- `equals()` compares both **numerical value and representation/scale**.
- `compareTo()` compares **numerical value only**; numbers with the same value and different scales are equivalent under natural ordering.
- `hashCode()` is consistent with `equals()`, so two `BigDecimal`s with the same numerical value but different scales **can have different hash codes**.

This affects using them as keys:

```java
import java.util.HashSet;
import java.util.TreeSet;

var hashValues = new HashSet<BigDecimal>();
hashValues.add(new BigDecimal("2.0"));
hashValues.add(new BigDecimal("2.00"));

var sortedValues = new TreeSet<BigDecimal>();
sortedValues.add(new BigDecimal("2.0"));
sortedValues.add(new BigDecimal("2.00"));

System.out.println(hashValues.size());   // 2
System.out.println(sortedValues.size()); // 1
```

`HashSet` relies on `equals/hashCode`; `TreeSet` relies on `compareTo` ordering to determine uniqueness. Because `BigDecimal`'s natural ordering is **inconsistent with `equals`**, the two collections have different notions of "duplicate".

### Comparing Numerical Values Properly

```java
BigDecimal amount = new BigDecimal("0.00");

boolean isZero = amount.signum() == 0;
boolean isPositive = amount.compareTo(BigDecimal.ZERO) > 0;
boolean isNegative = amount.signum() < 0;

System.out.println(isZero);     // true
System.out.println(isPositive); // false
```

Avoid `amount.equals(BigDecimal.ZERO)` to test for zero, because `0.00` has scale 2 while `BigDecimal.ZERO` has scale 0.

If a domain requires equality by numerical value, normalize representation at the boundary when constructing value objects. For currencies requiring two decimal places, `setScale(2, UNNECESSARY)` is clearer than arbitrarily stripping all trailing zeros.

## 10. `stripTrailingZeros` and Scientific Notation

`stripTrailingZeros()` returns a `BigDecimal` with the same numerical value and unnecessary trailing zeros removed from its representation.

```java
BigDecimal raw = new BigDecimal("600.0");
BigDecimal stripped = raw.stripTrailingZeros();

System.out.println(stripped.toString());      // 6E+2
System.out.println(stripped.toPlainString()); // 600
System.out.println(stripped.scale());         // -2
```

`toString()` may use scientific notation; `toPlainString()` never uses exponent notation in its output string. Both are purely textual conversions and **do not apply rounding**.

`stripTrailingZeros()` is useful when canonicalizing numerical values, yet it can yield a negative scale and strip away the "2 decimal places" representation of currency. For money DTOs, receipts, or keys containing amounts, choose an explicit, consistent representation policy before serializing or comparing.

Also distinguish:

```java
BigDecimal amount = new BigDecimal("12.30");

System.out.println(amount.toString());      // 12.30
System.out.println(amount.toPlainString()); // 12.30
System.out.println(amount.setScale(2));     // 12.30
```

`toPlainString` changes neither the object nor its scale, only its textual formatting. `setScale` creates a new value with the chosen scale (when increasing scale or when no non-zero digits are dropped, the overload without a rounding mode can also be used).

## 11. Currency Policies: Scale Does Not Equal Monetary Unit

A `BigDecimal` holds only a **number**. It does not know whether `100.00` represents 100 USD, 100 VND, loyalty points, or product weight.

For money, also model:

- **Currency code** (for example `USD`, `VND`, `JPY`, `KWD`).
- **Scale per operation** (list price, fee, tax, settlement amount).
- **RoundingMode** and where it is applied.
- Input acceptance rules, currency conversion rules, and remainder-handling rules when allocating totals.

Do not assume every currency has two decimal places. `java.util.Currency.getDefaultFractionDigits()` supplies the **ISO default** fraction digits for currencies known to the JDK; for some codes, it returns `-1`. Even when ISO defaults exist, actual payment-system requirements or statutory policies may differ.

```java
import java.util.Currency;

System.out.println(Currency.getInstance("USD").getDefaultFractionDigits()); // 2
System.out.println(Currency.getInstance("JPY").getDefaultFractionDigits()); // 0
System.out.println(Currency.getInstance("KWD").getDefaultFractionDigits()); // 3
```

### Value Object Carrying Explicit Currency and Scale

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

record Money(Currency currency, BigDecimal amount) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(amount, "amount");

        int scale = currency.getDefaultFractionDigits();

        if (scale < 0) {
            throw new IllegalArgumentException(
                "Scale must be configured for this currency");
        }

        amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
    }

    Money add(Money other) {
        Objects.requireNonNull(other, "other");

        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Cannot add different currencies");
        }
        return new Money(currency, amount.add(other.amount()));
    }
}
```

Example:

```java
var usd = Currency.getInstance("USD");
var first = new Money(usd, new BigDecimal("12.5"));
var second = new Money(usd, new BigDecimal("2.25"));

System.out.println(first.add(second).amount()); // 14.75
```

This is an illustrative model. In real products, **inject the scale policy from the domain or business configuration**, rather than relying solely on `Currency` defaults for every operation. Controlled exchange-rate conversion must be performed before adding amounts in different currencies; simply adding two `BigDecimal`s is not currency conversion.

### Integers in Minor Units

When an external payment system provides values as integer *minor units*, you can use:

```java
long cents = 12345L;
BigDecimal dollars = BigDecimal.valueOf(cents, 2);

System.out.println(dollars); // 123.45
```

`BigDecimal.valueOf(long unscaledValue, int scale)` accurately represents integer data at a given scale, but the scale must accompany the currency unit contract. Never blindly assume scale 2 for every currency.

## 12. Where You Round Matters More Than How You Round

Even when every step uses `BigDecimal` and the same `RoundingMode`, rounding order can yield different results.

Suppose there are three lines, each with a taxable base of `0.05` and an illustrative `10%` tax rate:

```java
var base = new BigDecimal("0.05");
var rate = new BigDecimal("0.10");

BigDecimal taxPerLine = base.multiply(rate)
    .setScale(2, RoundingMode.HALF_UP); // 0.01

BigDecimal lineLevelTax = taxPerLine
    .multiply(BigDecimal.valueOf(3));   // 0.03

BigDecimal invoiceLevelTax = base
    .multiply(BigDecimal.valueOf(3))    // 0.15
    .multiply(rate)                     // 0.0150
    .setScale(2, RoundingMode.HALF_UP);  // 0.02

System.out.println(lineLevelTax);    // 0.03
System.out.println(invoiceLevelTax); // 0.02
```

Both results **conform to the chosen rounding mode**, yet they answer **two different policies**:

- **Line-level rounding:** round tax per line, then sum.
- **Invoice-level rounding:** sum the taxable base, then round tax once.

Neither choice is universally right for every country or invoice type. Policy must be dictated by regulations and business contracts. When migrating systems or reconciling with partners, verify **rounding points too**, not just `RoundingMode`.

### Avoid Premature Intermediate Rounding

A calculation pipeline may include list price, quantity, discount, tax, and grand total. Distinguish:

1. **Validated source data** (units, input scale).
2. **Exact mathematical values** of intermediate operations, where possible.
3. **Business checkpoints** where policy mandates rounding.
4. **Display formatting** for users or third parties.

If every multiplication immediately calls `setScale(2, HALF_UP)` without justification, the final result can violate the contract.

## 13. Complete Example: Invoice Calculation with an Explicit Policy

The following example uses an **illustrative** policy, not the tax law of any jurisdiction:

- Input unit prices are monetary values exactly representable to 2 decimal places, without silent rounding.
- Line subtotal = unit price × quantity (computed exactly).
- Pre-discount subtotal = sum of line totals.
- A 5% discount is calculated on the subtotal, rounded to 2 decimal places with `HALF_UP`.
- An illustrative 10% tax is calculated on the post-discount taxable amount, rounded to 2 decimal places with `HALF_UP`.
- Grand total = taxable amount + tax.

Save all of the following code in `BigDecimalPolicyDemo.java`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Objects;

public class BigDecimalPolicyDemo {
    private static final int MONEY_SCALE = 2;
    private static final RoundingMode MONEY_ROUNDING = RoundingMode.HALF_UP;

    private static final BigDecimal DISCOUNT_RATE = new BigDecimal("0.05");
    private static final BigDecimal TAX_RATE = new BigDecimal("0.10");

    record Line(String sku, int quantity, BigDecimal unitPrice) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPrice, "unitPrice");

            if (sku.isBlank()) {
                throw new IllegalArgumentException("SKU must not be blank");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Unit price must not be negative");
            }

            // Validate exactness; do not silently round input.
            unitPrice = unitPrice.setScale(
                MONEY_SCALE, RoundingMode.UNNECESSARY);
        }

        BigDecimal lineTotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    record Invoice(List<Line> lines) {
        Invoice {
            lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Invoice must contain lines");
            }
        }
    }

    record Totals(
        BigDecimal subtotal,
        BigDecimal discount,
        BigDecimal taxableAmount,
        BigDecimal tax,
        BigDecimal grandTotal
    ) {}

    static Totals calculate(Invoice invoice) {
        Objects.requireNonNull(invoice, "invoice");

        BigDecimal subtotal = invoice.lines().stream()
            .map(Line::lineTotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add)
            .setScale(MONEY_SCALE, RoundingMode.UNNECESSARY);

        BigDecimal discount = subtotal
            .multiply(DISCOUNT_RATE)
            .setScale(MONEY_SCALE, MONEY_ROUNDING);

        BigDecimal taxable = subtotal.subtract(discount);

        BigDecimal tax = taxable
            .multiply(TAX_RATE)
            .setScale(MONEY_SCALE, MONEY_ROUNDING);

        BigDecimal grandTotal = taxable.add(tax);

        return new Totals(
            subtotal, discount, taxable, tax, grandTotal);
    }

    public static void main(String[] args) {
        var invoice = new Invoice(List.of(
            new Line("BOOK", 2, new BigDecimal("19.99")),
            new Line("PEN", 3, new BigDecimal("5.50"))
        ));

        Totals totals = calculate(invoice);

        System.out.println("Subtotal: " + totals.subtotal().toPlainString());
        System.out.println("Discount: " + totals.discount().toPlainString());
        System.out.println(
            "After discount: " + totals.taxableAmount().toPlainString());
        System.out.println("Tax: " + totals.tax().toPlainString());
        System.out.println("Grand total: " + totals.grandTotal().toPlainString());
    }
}
```

Compile and run with JDK 27:

```shell
javac BigDecimalPolicyDemo.java
java BigDecimalPolicyDemo
```

Expected output:

```text
Subtotal: 56.48
Discount: 2.82
After discount: 53.66
Tax: 5.37
Grand total: 59.03
```

You can verify step by step:

| Step | Calculation | Result |
|---|---|---|
| BOOK | 2 × 19.99 | 39.98 |
| PEN | 3 × 5.50 | 16.50 |
| Subtotal before discount | 39.98 + 16.50 | 56.48 |
| Discount | 56.48 × 0.05 = 2.8240 → rounded to 2 decimal places | 2.82 |
| After discount | 56.48 − 2.82 | 53.66 |
| Tax | 53.66 × 0.10 = 5.3660 → rounded to 2 decimal places | 5.37 |
| Grand total | 53.66 + 5.37 | 59.03 |

In the code, `setScale(2, UNNECESSARY)` on inputs performs **validation**; `setScale(2, HALF_UP)` for discount/tax performs **policy rounding**. Two distinct decisions are represented with two distinct modes rather than "rounding for convenience".

The sample does not yet cover multiple currencies, returns, tiered discounts, multi-rate taxes, exchange rates, unit conversions, or cash rounding. Those requirements call for extending the domain model and corresponding tests.

## 14. Summing `BigDecimal` with Streams and Handling Empty Lists

When aggregating multiple `BigDecimal` values, `reduce` expresses summation without a mutable accumulator:

```java
import java.math.BigDecimal;
import java.util.List;

List<BigDecimal> amounts = List.of(
    new BigDecimal("12.50"),
    new BigDecimal("7.25"),
    new BigDecimal("0.25")
);

BigDecimal total = amounts.stream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(total); // 20.00
```

`BigDecimal.ZERO` is the additive identity; an empty stream returns `ZERO` (scale 0), not `0.00` automatically:

```java
BigDecimal emptyTotal = List.<BigDecimal>of().stream()
    .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(emptyTotal);       // 0
System.out.println(emptyTotal.scale()); // 0

BigDecimal moneyTotal = emptyTotal.setScale(2, RoundingMode.UNNECESSARY);
System.out.println(moneyTotal); // 0.00
```

If output formatting always requires scale 2, normalize at the output boundary or use an identity with the desired scale and a consistent policy; do not let whether a list happens to be empty dictate display formatting.

`BigDecimal` is immutable, exact mathematical addition is associative, and there is no shared mutable state, making it convenient for `reduce`. However, **passing a finite-precision `MathContext` to each addition step** introduces intermediate rounding; the sum can then depend on evaluation order or grouping. For reconciliation requirements, carefully control rounding points and summation order.

## 15. Storage, Formatting, and Data Exchange

**Computation**, **storage**, and **display** are three separate steps:

- In Java, represent decimals using `BigDecimal` with explicit scale and policy.
- In relational databases, typically choose `DECIMAL(p,s)` or `NUMERIC(p,s)` matching business range and limits; never use `FLOAT`/`DOUBLE` for data requiring exact decimal arithmetic.
- With JDBC, `PreparedStatement.setBigDecimal` and `ResultSet.getBigDecimal` handle decimal types. Verify driver behavior, column definitions, and scale policies.
- For JSON and external services, specify the schema contract clearly: JSON number, decimal string, or integer *minor units*. Some ecosystems decode JSON numbers through `double`; avoid losing precision at the communication boundary.
- For locale-aware display, use `NumberFormat`/`DecimalFormat` or a dedicated formatting library after computing the exact value. Display formatting **never replaces** business rounding policies.

Example separating formatting from computation:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

BigDecimal value = new BigDecimal("1234.50");

var formatter = NumberFormat.getCurrencyInstance(Locale.US);
String displayed = formatter.format(value);

System.out.println(displayed); // $1,234.50 (under corresponding locale and defaults)
```

If the underlying value is not USD, specify the right currency and formatting rules; never attach a currency symbol merely from a locale regardless of the data's unit.

For caching or map keys, decide whether `2.0` and `2.00` represent the same business value. If so, normalize scale before using as keys or wrap in a value object enforcing an explicit equality contract.

## 16. Common Pitfalls and How to Avoid Them

| Mistake | Consequence | Solution |
|---|---|---|
| `new BigDecimal(0.1)` for decimal money values | Captures `double`'s exact binary error | Construct from decimal strings or decimal sources |
| Using `BigDecimal.valueOf(0.1 + 0.2)` assuming error is fixed | Error already occurred before conversion | Compute with `BigDecimal` from the start |
| Using `+` operator to add `BigDecimal`s | Not `BigDecimal` arithmetic | `add()`, `subtract()`, `multiply()` |
| Calling `add()` without assigning the return value | Original value remains unchanged | Capture the returned value |
| Calling `divide(3)` expecting automatic rounding | `ArithmeticException` on non-terminating quotients | Use overload with scale + `RoundingMode` |
| Using `MathContext(2)` to "keep 2 decimal places" | Precision is not scale | Use `setScale(2, mode)` for 2 decimal places |
| Always using `equals()` to compare numbers | `2.0` differs from `2.00` | Use `compareTo` or normalize scale |
| Calling `stripTrailingZeros()` to normalize money blindly | Can yield negative scale and scientific notation | Choose scale by currency policy |
| Rounding after every operation | Accumulates step-by-step drift | Round at defined business checkpoints |
| Assuming all currencies have 2 decimal places | Wrong monetary unit and settlement rules | Model currency, scale, and domain rules |
| Ignoring negatives under `CEILING`/`FLOOR` | Wrong refund or adjustment results | Test negative values and boundaries |
| Splitting a total without allocating remainder | Sum of parts differs from original | Use a sum-preserving allocation algorithm |
| Using `toString()` as a mandatory display format | Can emit scientific notation | Use `toPlainString` or a formatter |
| Comparing results via `doubleValue()` | Can lose precision | Use `compareTo` or `equals` per policy |

When applying rounding policies in financial software, also verify applicable statutory regulations and contracts in the target jurisdiction. Do not infer specific regulatory mandates solely from the names `HALF_UP` or `HALF_EVEN`.

## 17. Practice Exercises

### Exercise 1 — Scale and Precision

Given:

```java
BigDecimal value = new BigDecimal("123.4500");
```

Determine `unscaledValue()`, `scale()`, `precision()`, and `toPlainString()`. Then compare `value.stripTrailingZeros()` with `value` using `equals()` and `compareTo()`.

### Exercise 2 — `HALF_EVEN` vs. `HALF_UP`

Round `2.345` and `2.355` to scale 2 using `HALF_EVEN` and `HALF_UP`. Explain why the results differ for `2.345`.

### Exercise 3 — Division

Compute `1 / 3` with scale 4 and `HALF_UP`. Compare with `new MathContext(4, HALF_UP)` when computing `100 / 3`: why does the result not necessarily have 4 digits after the decimal point?

### Exercise 4 — Data Validation

Write a method accepting a monetary amount as a string and constructing a `BigDecimal` with at most two decimal places, **rejecting** numbers that actually require rounding. Is `"10.230"` valid? What about `"10.231"`?

### Exercise 5 — Invoice

With two items `19.99` × 2 and `5.50` × 3, calculate subtotal, 5% discount, 10% post-discount tax, and grand total using `HALF_UP` at both discount and tax steps, keeping scale 2.

### Exercise 6 — Different Currencies

A report receives two amounts: `100.00 USD` and `100 JPY`. Why must you never add the two `BigDecimal`s directly to get `200.00` and call it the total? What information is needed to convert them?

### Exercise 7 — Boundary Testing

Write test cases for:

- Division yielding a non-terminating decimal (`1/3`).
- `setScale(2, UNNECESSARY)` with `"1.230"` and `"1.231"`.
- `HALF_UP` with `-1.235`.
- `compareTo` and `equals` comparing `"0"` and `"0.00"`.
- Line-level tax rounding differing from invoice-level rounding.

### Suggested Solutions

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal a = new BigDecimal("123.4500");
System.out.println(a.unscaledValue()); // 1234500
System.out.println(a.scale());         // 4
System.out.println(a.precision());     // 7

BigDecimal normalized = a.stripTrailingZeros();
System.out.println(a.equals(normalized));          // false
System.out.println(a.compareTo(normalized) == 0); // true

System.out.println(
    new BigDecimal("2.345").setScale(2, RoundingMode.HALF_EVEN)
); // 2.34
System.out.println(
    new BigDecimal("2.345").setScale(2, RoundingMode.HALF_UP)
); // 2.35

System.out.println(
    BigDecimal.ONE.divide(new BigDecimal("3"), 4, RoundingMode.HALF_UP)
); // 0.3333

System.out.println(
    new BigDecimal("100").divide(
        new BigDecimal("3"),
        new MathContext(4, RoundingMode.HALF_UP))
); // 33.33

static BigDecimal parseTwoPlaces(String text) {
    return new BigDecimal(text).setScale(2, RoundingMode.UNNECESSARY);
}
```

`"10.230"` normalizes to `10.23` because the dropped digit is 0; `"10.231"` is rejected with `ArithmeticException`. `-1.235` rounded to scale 2 with `HALF_UP` yields `-1.24`. `0` and `0.00` are equal under `compareTo` but not under `equals`.

## 18. Summary

`BigDecimal` is an immutable decimal number type supporting arbitrary-precision exact arithmetic within resource limits. **Scale** describes decimal point placement, **precision** describes the number of significant digits, and **RoundingMode** defines the decision when not all digits can be kept.

Essential principles in Java 27:

1. Construct decimal values from strings or scaled integers; avoid passing monetary data through `double`.
2. Use `setScale` when fixing decimal places; use `MathContext` when limiting significant-digit precision.
3. Division producing repeating decimals requires an explicit rounding policy or context.
4. Remember `equals` checks scale as well while `compareTo` checks numerical value.
5. Round at **business-defined checkpoints**, separating input validation from result rounding.
6. Always model currency units, check remainder-allocation rules, and test boundary values, negative values, empty inputs, and division.

## References

- [Java SE 27 API — BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): unscaled value/scale model, arithmetic, precision, `divide`, `equals`, and `compareTo`.
- [Java SE 27 API — MathContext](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/MathContext.html): precision, roundingMode, and `DECIMAL32/64/128` constants.
- [Java SE 27 API — RoundingMode](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/RoundingMode.html): the eight current rounding modes.
- [Java SE 27 API — Currency](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Currency.html): currency codes and `getDefaultFractionDigits()`.
- [Java SE 27 API — NumberFormat](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html): locale-aware number and currency formatting.
- [Java SE 27 API — Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): `reduce` for immutable aggregation.
- [Java SE 27 API — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): `setBigDecimal` when writing decimal numbers via JDBC.
