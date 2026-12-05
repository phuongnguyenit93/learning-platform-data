# setScale vs. round

## 1. Two Rounding Approaches Serving Two Different Goals

`BigDecimal` provides both `setScale()` and `round(MathContext)`. Both can round, yet they answer two different questions:

- `setScale(newScale, roundingMode)` controls the number of digits to the right of the decimal point.
- `round(mathContext)` controls the number of significant digits of the result.

Start from the business requirement:

- "Store or display exactly two digits after the decimal point" → use `setScale(2, mode)`.
- "Keep at most four significant digits in the calculation result" → use `round(new MathContext(4, mode))`.
- "Divide money to two decimal places" → use the `divide(divisor, scale, mode)` overload.
- "Do not round silently" → use `RoundingMode.UNNECESSARY` to require the conversion to be exact.

This lesson belongs to the **Decimal Numbers** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes foundations introduced in Java 5 that remain valuable in modern Java. `BigDecimal`, `RoundingMode`, and `MathContext` are standard APIs; examples in this lesson use Java 5-compatible syntax, focusing on how to choose the right rounding operation in financial, measurement, and data-processing calculations.

## 2. Reviewing the Scale and Precision Model

A `BigDecimal` can be described by `unscaledValue` and `scale`:

```text
value = unscaledValue × 10^(-scale)
```

- `scale` indicates the number of digits to the right of the decimal point in the current representation; scale can be negative.
- `precision` is the number of digits in the unscaled value, i.e., the number of significant digits of the representation.

Example:

```java
BigDecimal value = new BigDecimal("123.4500");

System.out.println(value.scale());     // 4
System.out.println(value.precision()); // 7
```

The value has four digits after the decimal point and seven digits in the unscaled value `1234500`.

This is the basis for understanding the two APIs:

- `setScale` changes scale to a target value. Precision can increase or decrease per the new representation.
- `round(MathContext)` limits precision by the number of significant digits. The result's scale is calculated from the required decimal point position and can be negative.

## 3. setScale: Rounding by Number of Decimal Places

### 3.1. Syntax

Two commonly used overloads:

```java
BigDecimal result = value.setScale(newScale);
BigDecimal rounded = value.setScale(newScale, roundingMode);
```

`newScale` is the number of digits to the right of the decimal point that the result must have.

Example:

```java
BigDecimal price = new BigDecimal("19.9876");

BigDecimal cents = price.setScale(
        2,
        RoundingMode.HALF_UP
);

System.out.println(cents);        // 19.99
System.out.println(cents.scale()); // 2
```

The result always has scale 2, even if the fractional part after rounding ends in zero.

### 3.2. Increasing Scale

When increasing scale, BigDecimal appends the necessary 0 digits to the unscaled value to preserve the numerical value. No rounding mode is needed because no information is lost:

```java
BigDecimal value = new BigDecimal("12.3");
BigDecimal result = value.setScale(4);

System.out.println(result);        // 12.3000
System.out.println(result.scale()); // 4
```

The value remains 12.3. The new representation has four digits after the decimal point.

### 3.3. Decreasing Scale When the Discarded Part Consists Only of Zeros

If only zero digits are discarded, the overload without a rounding mode still succeeds:

```java
BigDecimal value = new BigDecimal("12.3400");
BigDecimal result = value.setScale(2);

System.out.println(result); // 12.34
```

There is no change in numerical value. Trailing zeros are merely dropped from the representation.

### 3.4. Decreasing Scale When Non-Zero Digits Must Be Discarded

If decreasing scale loses numerical information and no rounding mode is specified, `setScale(int)` throws `ArithmeticException`:

```java
BigDecimal value = new BigDecimal("12.345");

BigDecimal exact = value.setScale(2); // ArithmeticException
```

When rounding is needed, an explicit mode must be chosen:

```java
BigDecimal rounded = value.setScale(
        2,
        RoundingMode.HALF_UP
);

System.out.println(rounded); // 12.35
```

This makes clear that the application intentionally accepts rounding to two decimal places.

## 4. round(MathContext): Rounding by Significant Digits

### 4.1. Syntax

`round` takes a `MathContext`:

```java
MathContext context = new MathContext(
        precision,
        roundingMode
);

BigDecimal result = value.round(context);
```

The `precision` parameter of MathContext is the maximum number of significant digits. It is not the number of digits after the decimal point.

Example:

```java
BigDecimal value = new BigDecimal("12345.6789");

BigDecimal result = value.round(
        new MathContext(4, RoundingMode.HALF_UP)
);

System.out.println(result);             // 1.235E+4
System.out.println(result.precision()); // 4
System.out.println(result.scale());     // -1
```

The result has four significant digits: 1, 2, 3, and 5. Scale is -1 because the result is equivalent to 12350.

### 4.2. Precision Does Not Fix the Decimal Point Position

For large numbers, keeping three significant digits can make scale negative:

```java
BigDecimal large = new BigDecimal("987654.321");

BigDecimal rounded = large.round(
        new MathContext(3, RoundingMode.HALF_UP)
);

System.out.println(rounded);                 // 9.88E+5
System.out.println(rounded.toPlainString()); // 988000
System.out.println(rounded.precision());     // 3
System.out.println(rounded.scale());         // -3
```

For small numbers, the same precision can give a positive scale:

```java
BigDecimal small = new BigDecimal("0.000987654");

BigDecimal rounded = small.round(
        new MathContext(3, RoundingMode.HALF_UP)
);

System.out.println(rounded);             // 0.000988
System.out.println(rounded.precision()); // 3
System.out.println(rounded.scale());     // 6
```

The decimal point position changes with the magnitude of the number; the number of significant digits retained is what MathContext controls.

## 5. Direct Comparison on the Same Value

Consider the value `1234.5678`:

```java
BigDecimal value = new BigDecimal("1234.5678");

BigDecimal byScale = value.setScale(
        2,
        RoundingMode.HALF_UP
);

BigDecimal byPrecision = value.round(
        new MathContext(2, RoundingMode.HALF_UP)
);

System.out.println(byScale);      // 1234.57
System.out.println(byPrecision);  // 1.2E+3
```

The two results differ because the requirements differ:

| Call | Rule | Result |
| --- | --- | --- |
| `setScale(2, HALF_UP)` | Keep two digits after the decimal point | `1234.57` |
| `round(MathContext(2, HALF_UP))` | Keep two significant digits | `1.2E+3` |

For the small number `0.0012345678`, the difference is even clearer:

```java
BigDecimal value = new BigDecimal("0.0012345678");

BigDecimal byScale = value.setScale(
        2,
        RoundingMode.HALF_UP
);

BigDecimal byPrecision = value.round(
        new MathContext(2, RoundingMode.HALF_UP)
);

System.out.println(byScale.toPlainString());     // 0.00
System.out.println(byPrecision.toPlainString()); // 0.0012
```

`setScale(2)` rounds to the hundredths place, so the very small value becomes 0.00. `round(precision=2)` keeps two significant digits, so the result still retains the magnitude of the number.

## 6. RoundingMode Applies to Both APIs

`RoundingMode` specifies how discarded digits are handled. The modes work with both `setScale` and `MathContext`.

| Mode | Rule |
| --- | --- |
| `UP` | Round away from zero if there is a discarded part |
| `DOWN` | Drop the excess part, moving toward zero |
| `CEILING` | Round toward positive infinity |
| `FLOOR` | Round toward negative infinity |
| `HALF_UP` | Nearest; ties go away from zero |
| `HALF_DOWN` | Nearest; ties go toward zero |
| `HALF_EVEN` | Nearest; ties choose even last retained digit |
| `UNNECESSARY` | Rounding not allowed; if rounding is needed, throw ArithmeticException |

### 6.1. Modes Are Not All "Round Up" or "Round Down"

With positive number 2.5 and scale 0:

```java
BigDecimal value = new BigDecimal("2.5");

System.out.println(value.setScale(0, RoundingMode.UP));         // 3
System.out.println(value.setScale(0, RoundingMode.DOWN));       // 2
System.out.println(value.setScale(0, RoundingMode.CEILING));    // 3
System.out.println(value.setScale(0, RoundingMode.FLOOR));      // 2
System.out.println(value.setScale(0, RoundingMode.HALF_UP));    // 3
System.out.println(value.setScale(0, RoundingMode.HALF_DOWN));  // 2
System.out.println(value.setScale(0, RoundingMode.HALF_EVEN));  // 2
```

`UP` means away from zero, not always upward on the number line. For negative numbers, UP moves toward more negative values.

### 6.2. Be Careful with Negative Numbers

`CEILING` and `FLOOR` are defined by upward/downward direction on the number line, whereas `UP` and `DOWN` are defined by distance to zero.

```java
BigDecimal value = new BigDecimal("-2.5");

System.out.println(value.setScale(0, RoundingMode.UP));        // -3
System.out.println(value.setScale(0, RoundingMode.DOWN));      // -2
System.out.println(value.setScale(0, RoundingMode.CEILING));   // -2
System.out.println(value.setScale(0, RoundingMode.FLOOR));     // -3
System.out.println(value.setScale(0, RoundingMode.HALF_UP));   // -3
System.out.println(value.setScale(0, RoundingMode.HALF_DOWN)); // -2
System.out.println(value.setScale(0, RoundingMode.HALF_EVEN)); // -2
```

Do not choose a mode based on a positive number example. Test negative numbers as well, especially when calculating balances, adjustments, refunds, and variances.

### 6.3. HALF_EVEN and Tie Cases

`HALF_EVEN` only makes a difference when the value lies exactly halfway between two selectable results. It chooses the result whose last retained digit is even:

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");

System.out.println(a.setScale(0, RoundingMode.HALF_EVEN)); // 2
System.out.println(b.setScale(0, RoundingMode.HALF_EVEN)); // 4
```

In practice, input representation error can cause a value to no longer be an exact tie as expected if it passed through double. With BigDecimal, construct from decimal strings to test tie cases accurately.

### 6.4. UNNECESSARY to Detect Data Requiring Rounding

`UNNECESSARY` is useful when the contract requires data to fit the target scale without changing value:

```java
BigDecimal valid = new BigDecimal("12.340");
BigDecimal normalized = valid.setScale(
        2,
        RoundingMode.UNNECESSARY
);

System.out.println(normalized); // 12.34

BigDecimal invalid = new BigDecimal("12.345");
invalid.setScale(2, RoundingMode.UNNECESSARY); // ArithmeticException
```

This mode does not choose the nearest result. It confirms that no non-zero digits were removed.

## 7. setScale with Negative Scale

`setScale` is not only used for positive decimal place counts. Negative scale rounds to tens, hundreds, thousands...

Example rounding to hundreds:

```java
BigDecimal value = new BigDecimal("12345");

BigDecimal nearestHundred = value.setScale(
        -2,
        RoundingMode.HALF_UP
);

System.out.println(nearestHundred);                 // 1.23E+4
System.out.println(nearestHundred.toPlainString()); // 12300
System.out.println(nearestHundred.scale());         // -2
```

This is still an operation fixing the decimal point position by scale. `setScale(-2)` does not mean keeping two significant digits; it requires a result in multiples of 100.

Compare with MathContext:

```java
BigDecimal value = new BigDecimal("12345");

BigDecimal byScale = value.setScale(
        -2,
        RoundingMode.HALF_UP
);

BigDecimal byPrecision = value.round(
        new MathContext(3, RoundingMode.HALF_UP)
);

System.out.println(byScale.toPlainString());     // 12300
System.out.println(byPrecision.toPlainString()); // 12300
```

In this example the two arithmetic results coincide, yet the contracts differ: one requires scale -2, while the other requires three significant digits. Do not infer that two APIs are equivalent solely from one specific result.

## 8. MathContext and BigDecimal Operations

`MathContext` is not only used with `round()`. Many BigDecimal operations have overloads taking MathContext to round the result:

- `add(augend, mc)`.
- `subtract(subtrahend, mc)`.
- `multiply(multiplicand, mc)`.
- `divide(divisor, mc)`.
- `pow(n, mc)`.

Example:

```java
MathContext context = new MathContext(
        5,
        RoundingMode.HALF_EVEN
);

BigDecimal left = new BigDecimal("123.456");
BigDecimal right = new BigDecimal("7.89");

BigDecimal product = left.multiply(right, context);
BigDecimal sum = left.add(right, context);

System.out.println(product);
System.out.println(product.precision()); // không vượt quá 5
System.out.println(sum);
```

MathContext limits the precision of the result of each operation called with the context. If a calculation chain consists of multiple steps, rounding at each step can differ from keeping higher precision and only rounding at the end.

### 8.1. Deciding Rounding Points in a Calculation Chain

Two common strategies:

- Round after each operation per business rules.
- Retain intermediate precision and only round at a defined boundary, such as when recording the payable amount.

Do not choose a single strategy for every domain. Taxes, interest rates, exchange rates, and measurements may specify different rounding points. Write that rule as a contract and test it.

### 8.2. Dividing Numbers and Infinite Decimal Results

Division without MathContext or scale can throw `ArithmeticException` if the result has an infinite decimal expansion, such as 1/3:

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal exact = one.divide(three); // ArithmeticException
```

If business logic needs two decimal places:

```java
BigDecimal amount = one.divide(
        three,
        2,
        RoundingMode.HALF_UP
);

System.out.println(amount); // 0.33
```

If six significant digits are needed:

```java
BigDecimal ratio = one.divide(
        three,
        new MathContext(6, RoundingMode.HALF_UP)
);

System.out.println(ratio); // 0.333333
```

The two overloads reflect two different goals: one is fixed scale and one is significant precision.

## 9. MathContext.UNLIMITED and Zero Precision

`MathContext.UNLIMITED` has precision equal to zero, meaning no precision limit is applied and no rounding occurs under that MathContext.

```java
BigDecimal value = new BigDecimal("123.456789");

BigDecimal result = value.round(MathContext.UNLIMITED);

System.out.println(result); // 123.456789
```

When precision equals zero, the rounding mode does not produce finite rounding. However, that does not make every operation always have a finite decimal result: dividing 1/3 still cannot be represented exactly by a finite BigDecimal and can throw ArithmeticException if scale or a MathContext with positive precision is not supplied.

Use precision zero when wanting to require the operation not to round by significant digit limits. For division, explicitly decide whether the result must be completely exact or requires a finite rounding rule.

## 10. Displaying Results After Rounding

Do not confuse rounding operations with formatting operations. `setScale` changes the scale of the BigDecimal value; `NumberFormat` or string conversion methods decide how to display it.

```java
BigDecimal amount = new BigDecimal("1234.5");

BigDecimal fixedScale = amount.setScale(
        2,
        RoundingMode.UNNECESSARY
);

System.out.println(fixedScale.toPlainString()); // 1234.50
```

`toPlainString()` does not use scientific notation. `toString()` may use scientific notation depending on representation. If grouping separators or currency symbols by locale are needed, use a number formatting API at the UI layer; do not alter business values just to add separators.

### 10.1. Do Not Use Display Format as a Calculation Source

A string such as `1,234.50` depends on locale and display goals. Do not re-parse a formatted string to continue calculating if the original BigDecimal still exists.

Keep BigDecimal in the business layer; only format when presenting or exporting under a protocol with explicit rules.

## 11. Business Example: Money and Ratios

Suppose a system needs to compute line total from unit price and quantity, then round tax to two decimal places. The payable total must also have scale 2.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class InvoiceRoundingDemo {

    public static void main(String[] args) {
        BigDecimal unitPrice = new BigDecimal("19.99");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal taxRate = new BigDecimal("0.075");

        BigDecimal subtotal = unitPrice.multiply(quantity);

        BigDecimal tax = subtotal.multiply(taxRate).setScale(
                2,
                RoundingMode.HALF_UP
        );

        BigDecimal total = subtotal.add(tax).setScale(
                2,
                RoundingMode.UNNECESSARY
        );

        System.out.println("subtotal=" + subtotal);
        System.out.println("tax=" + tax);
        System.out.println("total=" + total);
    }
}
```

Here `setScale(2, HALF_UP)` rounds tax to two decimal places per the example policy. `setScale(2, UNNECESSARY)` on total requires the result to already be representable exactly at scale 2; if non-zero digits would have to be dropped, the program reports an error instead of silently rounding again.

In a real system, it is necessary to determine whether tax is rounded per line or on the invoice total, how discounts are handled, the currency, and legal regulations. The example only illustrates BigDecimal techniques.

### 11.1. Ratio Example with Significant Precision

For a scientific ratio or intermediate factor, limiting significant digits may be needed:

```java
BigDecimal numerator = new BigDecimal("1234567");
BigDecimal denominator = new BigDecimal("81");

MathContext context = new MathContext(
        6,
        RoundingMode.HALF_EVEN
);

BigDecimal ratio = numerator.divide(denominator, context);

System.out.println(ratio);
System.out.println("precision=" + ratio.precision());
```

Here the requirement is at most six significant digits, not six digits after the decimal point. If the output requires a fixed scale, apply `setScale` per separate rules at the presentation or storage step.

## 12. How to Choose the API by Requirement

| Requirement | Appropriate API | Reason |
| --- | --- | --- |
| Keep exactly 2 digits after the decimal point | `setScale(2, mode)` | Controls scale |
| Round to hundreds | `setScale(-2, mode)` | Negative scale represents multiples of 100 |
| Keep 4 significant digits | `round(new MathContext(4, mode))` | Controls precision |
| Multiply two numbers and limit to 8 significant digits | `multiply(other, mathContext)` | Rounds result by MathContext |
| Divide money to cents | `divide(divisor, 2, mode)` | Explicit target scale |
| Divide ratio with 6 significant digits | `divide(divisor, mathContext)` | Explicit target precision |
| Ensure no non-zero digits are removed | `RoundingMode.UNNECESSARY` | Reports error if rounding is needed |
| Only append 0s to reach scale | `setScale(newScale)` | Does not change numerical value |

## 13. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using `round(MathContext(2))` to keep two decimal places | Leaves only two significant digits | Use `setScale(2, mode)` |
| Using `setScale(2)` to keep two significant digits | Forces number of digits after decimal point | Use MathContext |
| Calling `setScale(int)` when non-zero digits must be dropped | Throws ArithmeticException | Pass an explicit rounding mode |
| Thinking scale can only be positive | Missing rounding to tens/hundreds | Understand negative scale |
| Thinking `round` keeps original scale | Result can have a different or negative scale | Check precision and scale after operation |
| Choosing rounding mode only by positive numbers | Negative results may violate expectations | Test negative numbers too |
| Defaulting to `HALF_UP` for all business logic | May violate rounding regulations | Lock down mode in the business contract |
| Using `MathContext.UNLIMITED` for 1/3 expecting a finite result | Exact division has no finite representation | Specify precision or scale and mode |
| Rounding at every step without a rule | Cumulative discrepancy | Determine rounding points |
| Using formatted strings for further calculation | Locale-dependent and loses data | Keep BigDecimal in the business layer |
| Using double to create exact decimal data | Carries binary error | Initialize from String or exact decimal source |
| Treating same arithmetic result as meaning two APIs have the same contract | Hard-to-maintain code when requirements change | Choose API by whether scale or precision must be kept |

## 14. Checklist Before Rounding BigDecimal

Before calling `setScale` or `round`, determine:

1. Is the requirement the number of digits after the decimal point or the number of significant digits?
2. What is the target scale? Can it be negative?
3. What is the target precision in MathContext?
4. Can data be negative?
5. Is the tie rule HALF_UP, HALF_EVEN, or another mode?
6. Is rounding allowed or must UNNECESSARY be used?
7. Can division produce an infinite decimal expansion?
8. Round at each step or only at the business boundary?
9. Is it necessary to retain trailing zeros to express scale?
10. Is a display string being misused as calculation data?
11. Do tests include large numbers, small numbers, zero, negative numbers, and tie cases?
12. Does the result have scale/precision matching the storage schema?

## 15. Self-Check Exercises

1. What does `setScale(2, mode)` control?
2. What does `round(new MathContext(2, mode))` control?
3. Why can the two APIs give different results on the same BigDecimal?
4. When can `setScale(2)` throw ArithmeticException?
5. Does increasing scale from 1 to 3 necessarily change the numerical value?
6. What does negative scale in `setScale(-2, mode)` mean?
7. Is precision in MathContext the number of digits after the decimal point?
8. Why can `round()` return a result with negative scale?
9. How does `HALF_UP` handle ties of negative numbers?
10. How do `CEILING` and `UP` differ?
11. What type of contract does `UNNECESSARY` fit?
12. Why does `MathContext.UNLIMITED` not solve the 1/3 division?
13. When dividing money to two decimal places, which overload clearly expresses the goal?
14. When computing a ratio requiring six significant digits, which API is appropriate?
15. Why should BigDecimal not be formatted and re-parsed for calculation?
16. When should rounding occur at the end of a calculation chain instead of every step?

**Suggested answers:**

1. Number of digits to the right of the decimal point.
2. Maximum number of significant digits.
3. One keeps target scale; the other keeps the number of significant digits.
4. When decreasing scale must discard non-zero digits without a rounding mode.
5. No; it usually just appends zeros to the end of the representation.
6. Rounding to tens, hundreds, or the corresponding power of 10.
7. No, it is the number of significant digits.
8. Because the retained significant digits can lie to the left of the decimal point.
9. Ties are rounded away from zero.
10. CEILING points toward positive infinity; UP points away from zero.
11. When data must be represented exactly at the target scale and no digits may be lost.
12. Because 1/3 has an infinite decimal expansion, with no exact finite BigDecimal.
13. `divide(divisor, 2, roundingMode)`.
14. `divide(divisor, new MathContext(6, mode))`.
15. Because formatting can be locale-dependent and lose business representation.
16. When the business contract requires keeping intermediate precision and rounding only at the final boundary.

## 16. References

- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): `setScale`, `round`, arithmetic overloads, and precision/scale model.
- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): significant precision, rounding mode, and `UNLIMITED`.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): rounding rules and cases where rounding is disallowed.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): locale-based number formatting at the display layer.

**Key takeaway:** `setScale` rounds by decimal point position; `round(MathContext)` rounds by number of significant digits. The two APIs can use the same RoundingMode yet express two different contracts. For money and fixed decimal place counts, choose scale; for ratios or calculations needing significant precision, choose MathContext. Always specify rounding mode, handle negative numbers, define rounding points, and keep BigDecimal as calculation data up to the display layer.
