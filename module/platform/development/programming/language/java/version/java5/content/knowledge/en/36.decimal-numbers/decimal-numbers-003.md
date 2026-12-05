# Rounding Modes with RoundingMode

When calculating with decimal numbers, results sometimes have more digits than the precision allowed by business logic or the interface. Java provides the `RoundingMode` enum to specify how excess digits are discarded when an operation requires rounding. These modes are used directly with `BigDecimal.setScale()`, `BigDecimal.divide()` overloads, and `MathContext`.

There is no single rounding mode that is right for every problem. `UP` and `DOWN` control direction away from/toward 0; `CEILING` and `FLOOR` control direction toward positive/negative infinity; the three `HALF_*` modes choose the nearest number and then handle exact midpoints; `UNNECESSARY` requires the operation to be completely exact. Choose a mode according to the data contract and business rules, not simply because of a familiar name.

This lesson belongs to the **Decimal Numbers** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 APIs still applicable in modern Java; the lesson focuses on the eight values of `RoundingMode`, tie cases, negative numbers, scale, division, precision, and how to test results.

## 1. Why Must a Rounding Mode Be Specified?

A decimal value may need to be represented at a fixed number of decimal places. For example, dividing `10 / 3` produces an infinitely repeating decimal sequence. If a result with two digits after the decimal point is desired, the program must decide which part to keep and which part to discard.

`RoundingMode` defines the policy for handling discarded digits:

```java
BigDecimal value = new BigDecimal("10")
    .divide(new BigDecimal("3"), 2, RoundingMode.HALF_UP);

System.out.println(value); // 3.33
```

The rounding mode is part of the meaning of a calculation. With the same input value and the same scale, choosing a different mode can produce a different result, especially in exact midpoint cases or when rounding negative numbers.

## 2. The Eight Values of RoundingMode

Java provides eight enum constants:

| Mode | Rule |
| --- | --- |
| `UP` | Round away from 0 if there is a non-zero discarded part |
| `DOWN` | Round toward 0; drop the excess part |
| `CEILING` | Round toward positive infinity |
| `FLOOR` | Round toward negative infinity |
| `HALF_UP` | Choose the nearest number; exact midpoint rounds away from 0 |
| `HALF_DOWN` | Choose the nearest number; exact midpoint rounds toward 0 |
| `HALF_EVEN` | Choose the nearest number; exact midpoint chooses the result whose last retained digit is even |
| `UNNECESSARY` | Require an exact result; if rounding is needed, throw ArithmeticException |

The modes are defined in `java.math.RoundingMode` and remain the current standard API.

## 3. Distinguishing Rounding Directions

Three pairs of names often cause confusion:

- `UP` and `DOWN` consider direction relative to 0.
- `CEILING` and `FLOOR` consider direction relative to the number line: positive infinity or negative infinity.
- `HALF_UP`, `HALF_DOWN`, and `HALF_EVEN` first choose the nearest value; only when two values are equidistant is the tie rule applied.

Example with positive value `2.341` and scale 2:

```java
BigDecimal value = new BigDecimal("2.341");

System.out.println(value.setScale(2, RoundingMode.UP));      // 2.35
System.out.println(value.setScale(2, RoundingMode.DOWN));    // 2.34
System.out.println(value.setScale(2, RoundingMode.CEILING)); // 2.35
System.out.println(value.setScale(2, RoundingMode.FLOOR));   // 2.34
```

With negative value `-2.341`:

```java
BigDecimal value = new BigDecimal("-2.341");

System.out.println(value.setScale(2, RoundingMode.UP));      // -2.35
System.out.println(value.setScale(2, RoundingMode.DOWN));    // -2.34
System.out.println(value.setScale(2, RoundingMode.CEILING)); // -2.34
System.out.println(value.setScale(2, RoundingMode.FLOOR));   // -2.35
```

The results show that `UP` does not mean the number always increases in the positive direction. It means moving away from 0. Similarly, `CEILING` does not mean always increasing magnitude; it chooses the value greater than or equal to the exact value on the number line.

## 4. UP: Round Away from 0

`UP` increases the absolute magnitude if any non-zero remainder is discarded. It does not apply only when the remainder is 5 or greater.

```java
System.out.println(new BigDecimal("1.21")
    .setScale(1, RoundingMode.UP)); // 1.3

System.out.println(new BigDecimal("-1.21")
    .setScale(1, RoundingMode.UP)); // -1.3
```

If the discarded part equals 0, the value does not need to change:

```java
System.out.println(new BigDecimal("1.20")
    .setScale(1, RoundingMode.UP)); // 1.2
```

Choose `UP` when the rule requires any non-zero remainder to increase magnitude away from 0. Do not interpret it as "round up" in the ordinary arithmetic sense.

## 5. DOWN: Round Toward 0

`DOWN` discards the excess part without increasing the absolute magnitude:

```java
System.out.println(new BigDecimal("1.29")
    .setScale(1, RoundingMode.DOWN)); // 1.2

System.out.println(new BigDecimal("-1.29")
    .setScale(1, RoundingMode.DOWN)); // -1.2
```

`DOWN` is equivalent to truncating fractional digits exceeding scale in the direction toward 0. For negative numbers, the result is less negative in magnitude; do not confuse it with `FLOOR`.

## 6. CEILING: Toward Positive Infinity

`CEILING` chooses the smallest rounded value that is still greater than or equal to the exact value. In other words, it rounds in the positive direction on the number line:

```java
System.out.println(new BigDecimal("1.21")
    .setScale(1, RoundingMode.CEILING)); // 1.3

System.out.println(new BigDecimal("-1.21")
    .setScale(1, RoundingMode.CEILING)); // -1.2
```

For negative numbers, `CEILING` moves closer to 0. It is not synonymous with `UP`.

## 7. FLOOR: Toward Negative Infinity

`FLOOR` chooses the largest rounded value that is still less than or equal to the exact value. It rounds in the negative direction on the number line:

```java
System.out.println(new BigDecimal("1.21")
    .setScale(1, RoundingMode.FLOOR)); // 1.2

System.out.println(new BigDecimal("-1.21")
    .setScale(1, RoundingMode.FLOOR)); // -1.3
```

For negative numbers, `FLOOR` moves farther from 0. Do not confuse `FLOOR` with `DOWN`: the two modes differ when negative numbers have a remainder.

## 8. The HALF Modes and Tie Cases

The `HALF_*` modes choose the nearest value. If the discarded part is less than half a unit at the rounding position, the candidate closer to 0 is chosen; if greater than half, the candidate farther from 0 is chosen. If it is exactly half, the specific tie rule is applied.

Example rounding to an integer:

| Value | HALF_UP | HALF_DOWN | HALF_EVEN |
| --- | --- | --- | --- |
| 2.4 | 2 | 2 | 2 |
| 2.5 | 3 | 2 | 2 |
| 2.6 | 3 | 3 | 3 |
| 3.5 | 4 | 3 | 4 |
| -2.5 | -3 | -2 | -2 |
| -3.5 | -4 | -3 | -4 |

Only exact midpoint values make the three modes differ. For non-tie values, all three choose the same nearest number.

## 9. HALF_UP: Ties Away from 0

`HALF_UP` rounds to the nearest number; if at the exact midpoint, it chooses the result farther from 0:

```java
System.out.println(new BigDecimal("2.5")
    .setScale(0, RoundingMode.HALF_UP)); // 3

System.out.println(new BigDecimal("-2.5")
    .setScale(0, RoundingMode.HALF_UP)); // -3
```

The name `HALF_UP` is often misunderstood as always moving toward a larger positive number. In fact, for a negative tie, the result is more negative because the tie rule moves away from 0.

## 10. HALF_DOWN: Ties Toward 0

`HALF_DOWN` chooses the nearest number; if at the exact midpoint, it chooses the result closer to 0:

```java
System.out.println(new BigDecimal("2.5")
    .setScale(0, RoundingMode.HALF_DOWN)); // 2

System.out.println(new BigDecimal("-2.5")
    .setScale(0, RoundingMode.HALF_DOWN)); // -2
```

This mode differs from `DOWN`. `DOWN` always moves toward 0 if there is a remainder; `HALF_DOWN` only favors the direction toward 0 in tie cases, while other cases still choose the nearest number.

## 11. HALF_EVEN: Ties to Even Digit

`HALF_EVEN` chooses the nearest number; if at the exact midpoint, it chooses the result whose last retained digit is even. This is commonly called rounding to nearest, ties to even.

```java
System.out.println(new BigDecimal("2.5")
    .setScale(0, RoundingMode.HALF_EVEN)); // 2

System.out.println(new BigDecimal("3.5")
    .setScale(0, RoundingMode.HALF_EVEN)); // 4

System.out.println(new BigDecimal("-2.5")
    .setScale(0, RoundingMode.HALF_EVEN)); // -2
```

When rounding to two decimal places, the digit to examine is the retained hundredths digit:

```java
System.out.println(new BigDecimal("2.345")
    .setScale(2, RoundingMode.HALF_EVEN)); // 2.34

System.out.println(new BigDecimal("2.355")
    .setScale(2, RoundingMode.HALF_EVEN)); // 2.36
```

In the first example, the last retained digit is 4 (even), so 2.34 is kept. In the second example, the last digit is 5 (odd), so it increases to 6 so the result has an even last digit.

`HALF_EVEN` can reduce cumulative bias in some sets of repeated rounding operations, but it is not automatically the right policy for every currency, tax, or business rule. Use the regulation that the system must comply with.

## 12. UNNECESSARY: Forbid Rounding

`UNNECESSARY` requires the result to be represented exactly at the target scale/precision. If non-zero digits must be discarded and change the value, Java throws `ArithmeticException`:

```java
BigDecimal exact = new BigDecimal("2.340");
System.out.println(exact.setScale(2, RoundingMode.UNNECESSARY)); // 2.34

BigDecimal inexact = new BigDecimal("2.341");
System.out.println(inexact.setScale(2, RoundingMode.UNNECESSARY));
// ArithmeticException: rounding necessary
```

This mode is useful to assert that an input must have the committed precision. For example, if monetary data is required to have at most two decimal places, `UNNECESSARY` helps detect input with a non-zero thousandths digit instead of silently rounding.

Increasing scale does not require rounding:

```java
System.out.println(new BigDecimal("2.34")
    .setScale(4, RoundingMode.UNNECESSARY)); // 2.3400
```

## 13. Using setScale() to Round the Number of Decimal Places

`setScale(newScale, roundingMode)` returns a `BigDecimal` with the requested scale. Since `BigDecimal` is immutable, the method returns a result object; it does not modify the original object.

```java
BigDecimal amount = new BigDecimal("123.4567");
BigDecimal rounded = amount.setScale(2, RoundingMode.HALF_UP);

System.out.println(amount);  // 123.4567
System.out.println(rounded); // 123.46
```

If only increasing scale, the value does not change and zeros are appended to the representation:

```java
BigDecimal value = new BigDecimal("12.3");
BigDecimal scaled = value.setScale(3, RoundingMode.UNNECESSARY);

System.out.println(scaled); // 12.300
```

Scale describes the number of digits to the right of the decimal point in the `BigDecimal` representation. Negative scale is also valid; for example, scale -2 rounds to multiples of 100.

## 14. Using divide() When the Result May Be Infinitely Repeating

Division `BigDecimal.divide(divisor)` without scale or MathContext succeeds only if the result has an exact finite decimal representation. If the result is infinitely repeating, it throws `ArithmeticException`.

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

// Không có kết quả decimal hữu hạn chính xác:
// one.divide(three) ném ArithmeticException.

BigDecimal result = one.divide(
    three,
    2,
    RoundingMode.HALF_UP
);
System.out.println(result); // 0.33
```

The overload taking scale and mode allows clearly specifying the number of decimal places and the rule for handling the remainder. Choose scale according to the output contract; do not assume every division needs two digits.

## 15. Using MathContext to Limit Significant Digits

Scale and precision are two different concepts:

- Scale controls the number of digits after the decimal point.
- Precision in `MathContext` controls the total number of significant digits.

Example:

```java
MathContext context = new MathContext(4, RoundingMode.HALF_UP);
BigDecimal value = new BigDecimal("123.456");

BigDecimal rounded = value.round(context);
System.out.println(rounded); // 123.5
```

Precision 4 keeps four significant digits, which does not mean keeping four digits after the decimal point. For very small or very large numbers, the decimal point position can differ.

MathContext can be used for division:

```java
MathContext context = new MathContext(5, RoundingMode.HALF_EVEN);
BigDecimal result = BigDecimal.ONE.divide(new BigDecimal("7"), context);

System.out.println(result); // 0.14286
```

Choose scale when the output requires a fixed number of decimal places; choose precision when the algorithm requires a fixed number of significant digits.

## 16. Distinguishing setScale, divide, and MathContext

| API | Controls | Example need |
| --- | --- | --- |
| `setScale(scale, mode)` | Number of decimal digits | Store or display values with two digits after the decimal point |
| `divide(divisor, scale, mode)` | Scale of division result | Divide a ratio and specify the number of decimal digits |
| `round(MathContext)` | Number of significant digits | Arithmetic calculation with bounded precision |
| `divide(divisor, MathContext)` | Precision of division result | Division requiring a fixed number of significant digits |

Do not replace scale with precision or vice versa. Choosing the right API makes the code clearly express the arithmetic contract.

## 17. Constructing BigDecimal Accurately Before Rounding

When needing a decimal representation matching the exact entered digits, construct `BigDecimal` from a string:

```java
BigDecimal amount = new BigDecimal("0.1");
BigDecimal result = amount.add(new BigDecimal("0.2"));

System.out.println(result); // 0.3
```

Do not use `new BigDecimal(0.1)` if the goal is to represent exact decimal 0.1. The constructor taking `double` records the nearest binary value of the double, not the decimal literal written by humans.

If the data source is originally a `double` and needs to be converted to BigDecimal using the canonical decimal representation of that value, `BigDecimal.valueOf(double)` is usually a more suitable choice than the direct constructor. For monetary or decimal data from files/APIs, prefer keeping the original decimal string and parsing with the String constructor.

Correct rounding cannot restore precision already lost during input construction. Choose the appropriate number representation before applying RoundingMode.

## 18. Rounding Negative Numbers: Summary Example

With `-1.25` rounded to one decimal place:

| Mode | Result | Reason |
| --- | --- | --- |
| UP | -1.3 | Away from 0 |
| DOWN | -1.2 | Toward 0 |
| CEILING | -1.2 | Toward positive infinity |
| FLOOR | -1.3 | Toward negative infinity |
| HALF_UP | -1.3 | Tie away from 0 |
| HALF_DOWN | -1.2 | Tie toward 0 |
| HALF_EVEN | -1.2 | Last retained digit is 2, even |

Code example:

```java
BigDecimal value = new BigDecimal("-1.25");
for (RoundingMode mode : RoundingMode.values()) {
    try {
        System.out.println(mode + ": " + value.setScale(1, mode));
    } catch (ArithmeticException e) {
        System.out.println(mode + ": cần làm tròn");
    }
}
```

`UNNECESSARY` throws an exception in the example because -1.25 cannot be represented exactly at scale 1.

## 19. Where to Round in the Calculation Pipeline?

Rounding too early can distort aggregated results. For example, summing individually rounded line values can differ from summing full values and then rounding the total:

```java
BigDecimal first = new BigDecimal("1.235");
BigDecimal second = new BigDecimal("1.235");

BigDecimal roundEach = first.setScale(2, RoundingMode.HALF_UP)
    .add(second.setScale(2, RoundingMode.HALF_UP));

BigDecimal roundTotal = first.add(second)
    .setScale(2, RoundingMode.HALF_UP);

System.out.println(roundEach);  // 2.48
System.out.println(roundTotal); // 2.47
```

The two results differ because the rounding locations differ. Business rules must specify whether to round per line, per step, or only at the final total. Do not arbitrarily move rounding points just to make code shorter.

## 20. Rounding for Calculation vs. Formatting for Display

Arithmetic rounding changes the BigDecimal value produced. Display formatting only creates a string representation. These two things should not be equated.

```java
BigDecimal amount = new BigDecimal("12.345");
BigDecimal roundedValue = amount.setScale(2, RoundingMode.HALF_UP);

String display = String.format(Locale.ROOT, "%.2f", amount);
System.out.println(roundedValue); // 12.35
System.out.println(display);      // 12.35
```

The example has the same output, but `roundedValue` is a BigDecimal value with scale 2, while `display` is only a string. If the result is needed in subsequent calculations, round explicitly using BigDecimal instead of only formatting as a String.

## 21. Rules for Currency and Units

Do not assume every currency has two decimal places or the same rounding policy. The number of digits and mode depend on currency, regulations, contracts, and specific business rules.

Several points need to be determined in the system:

- Storage unit and permitted scale.
- Rounding per line, per transaction, or on total.
- Mode applied to taxes, discounts, exchange rates, and allocations.
- How to handle remainders when allocating a total across multiple objects.
- Policy when input has more digits than accepted.

`RoundingMode` only decides the rounding direction at a decimal position. It does not automatically decide the valid number of digits for a currency, nor does it define how to round to a multiple such as 0.05. Those rules must be modeled separately.

## 22. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Understanding UP as always increasing toward positive | Rounding negative numbers in the wrong direction | Remember UP is away from 0 |
| Confusing CEILING with UP | Negative results are rounded wrongly | CEILING is toward positive infinity; UP is away from 0 |
| Confusing FLOOR with DOWN | Negative results are rounded wrongly | FLOOR is toward negative infinity; DOWN is toward 0 |
| Thinking HALF_UP always picks the larger number | Negative ties produce wrong results | HALF_UP ties away from 0 |
| Thinking HALF_EVEN always rounds down | Ignoring the last retained digit | Choose the even last digit only on ties |
| Using UNNECESSARY as the default mode | Operations with a remainder throw ArithmeticException | Only use when exactness is required |
| Using divide() without mode for 1/3 | Throws ArithmeticException due to repeating decimal | Choose scale or MathContext and mode |
| Using precision instead of scale | Number of digits after decimal point does not meet requirements | Distinguish significant digits from decimal digits |
| Creating BigDecimal directly from double | Bringing binary representation error into calculations | Use String or BigDecimal.valueOf when appropriate |
| Rounding step by step without a rule | Final total may differ | Clearly define rounding points in the pipeline |
| Only formatting a string and using it as a calculation result | Actual numeric value is not updated per mode | Round BigDecimal before calculating further |

## 23. Practice Exercises

### Exercise 1: Distinguishing UP and CEILING

```java
BigDecimal value = new BigDecimal("-4.21");
```

**Question:** What results do rounding to one decimal place with UP and CEILING produce?

**Answer:** UP gives -4.3 because it moves away from 0; CEILING gives -4.2 because it moves toward positive infinity.

### Exercise 2: HALF_EVEN in Tie Cases

```java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");
```

**Question:** Round to an integer using HALF_EVEN?

**Answer:** a becomes 2 because the retained digit 2 is even; b becomes 4 because 3 must increase to 4 to keep an even digit.

### Exercise 3: UNNECESSARY

**Question:** Does `new BigDecimal("8.120").setScale(2, RoundingMode.UNNECESSARY)` throw an exception?

**Answer:** No. The discarded digit is 0, so the value is represented exactly as 8.12.

### Exercise 4: Repeating Division

**Question:** Why can `BigDecimal.ONE.divide(new BigDecimal("6"))` throw ArithmeticException?

**Answer:** 1/6 has an infinitely repeating decimal representation. Scale and RoundingMode or MathContext must be specified.

### Exercise 5: Scale and Precision

**Question:** How does `setScale(2, mode)` differ from `new MathContext(2, mode)`?

**Answer:** setScale keeps two digits after the decimal point; MathContext keeps two significant digits.

### Exercise 6: Rounding Point

Two lines both have value 1.235. Why can rounding each line and adding differ from adding first and then rounding?

**Answer:** Each rounding operation discards excess information. The sum of rounded values does not necessarily equal the full sum rounded once.

## 24. Rules for Application in Modern Java

1. Choose RoundingMode according to defined business rules; do not default to one mode for every calculation.
2. Remember UP/DOWN are directions away from/toward 0, while CEILING/FLOOR are toward positive/negative infinity.
3. For HALF_UP, HALF_DOWN, and HALF_EVEN, only exact midpoint cases apply the specific tie rule.
4. Use UNNECESSARY when you want the calculation to fail if rounding is required.
5. Use setScale when a fixed number of decimal places is needed; use MathContext when a number of significant digits is needed.
6. Use divide with scale/mode or MathContext for division without a finite decimal representation.
7. Create BigDecimal from decimal strings when exact input data must be preserved.
8. Clearly specify rounding points in the pipeline and test positive, negative, tie, zero, and scale boundary values.
9. Distinguish rounding numeric values from formatting strings for display.
10. Do not infer currency scale or mode solely from the fact that a currency is usually displayed with two digits.

`RoundingMode` turns rounding rules into an explicit choice in calculations. When understanding rounding direction, tie cases, scale, and precision, applications can produce consistent, testable results that conform to the data contract. For important decimal calculations, define inputs, rounding points, and modes together as part of business design.

## API References

- [RoundingMode — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html)
- [BigDecimal — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html)
- [MathContext — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html)
