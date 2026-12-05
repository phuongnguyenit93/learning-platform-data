# Semantics of UP, DOWN, CEILING, and FLOOR

`BigDecimal` allows rounding decimal numbers according to an explicitly specified rule. The four values `RoundingMode.UP`, `DOWN`, `CEILING`, and `FLOOR` can all discard digits in the scale-reduced portion, but their rounding directions differ:

- `UP` always moves away from 0.
- `DOWN` always moves toward 0.
- `CEILING` moves toward positive infinity.
- `FLOOR` moves toward negative infinity.

An easy point of confusion is that `UP` does not mean always increasing the numeric value, and `DOWN` also does not mean always decreasing the numeric value. For negative numbers, the direction moving away from or closer to 0 differs from the direction of increasing or decreasing on the number line. Properly understanding this difference helps select consistent rules when rounding money, rates, measurements, or division results.

## 1. When Does Rounding Occur?

`BigDecimal` stores decimal values with precision and scale. Scale indicates the decimal point position: scale 2 usually represents two digits after the decimal point. When calling `setScale()` with a scale smaller than the current scale, some digits may be removed; if the removed portion has non-zero digits, a rounding rule is required.

Example:

```java
BigDecimal amount = new BigDecimal("12.345");
BigDecimal rounded = amount.setScale(2, RoundingMode.DOWN);

System.out.println(rounded); // 12.34
```

In the example, the digit in the thousandths place is discarded. `DOWN` directs the result toward 0, so 12.345 becomes 12.34.

If increasing scale, Java adds the necessary 0 digits and does not need to round:

```java
BigDecimal value = new BigDecimal("12.3");
System.out.println(value.setScale(2)); // 12.30
```

`setScale()` returns a new `BigDecimal` because BigDecimal is immutable; the original variable is not modified.

## 2. Four Rounding Directions

The four rules can be remembered by identifying direction on the number line:

| RoundingMode | Direction | Interpretation |
| --- | --- | --- |
| `UP` | Away from 0 | If non-zero digits must be discarded, increase the absolute magnitude of the result |
| `DOWN` | Toward 0 | Drop the remainder, decrease the absolute magnitude of the result |
| `CEILING` | Toward positive infinity | Choose the smallest result still greater than or equal to the exact value |
| `FLOOR` | Toward negative infinity | Choose the largest result still less than or equal to the exact value |

`UP` and `DOWN` are based on distance to 0. `CEILING` and `FLOOR` are based on arithmetic ordering. Therefore, these two pairs produce identical results for positive numbers in many cases, but can produce different results for negative numbers.

## 3. Comparing with Positive and Negative Numbers

Suppose we need to reduce scale to one decimal place:

```java
BigDecimal positive = new BigDecimal("2.13");
BigDecimal negative = new BigDecimal("-2.13");

System.out.println(positive.setScale(1, RoundingMode.UP));      // 2.2
System.out.println(positive.setScale(1, RoundingMode.DOWN));    // 2.1
System.out.println(positive.setScale(1, RoundingMode.CEILING)); // 2.2
System.out.println(positive.setScale(1, RoundingMode.FLOOR));   // 2.1

System.out.println(negative.setScale(1, RoundingMode.UP));      // -2.2
System.out.println(negative.setScale(1, RoundingMode.DOWN));    // -2.1
System.out.println(negative.setScale(1, RoundingMode.CEILING)); // -2.1
System.out.println(negative.setScale(1, RoundingMode.FLOOR));   // -2.2
```

The results can be summarized:

| Initial value | UP | DOWN | CEILING | FLOOR |
| --- | ---: | ---: | ---: | ---: |
| 2.13, scale 1 | 2.2 | 2.1 | 2.2 | 2.1 |
| -2.13, scale 1 | -2.2 | -2.1 | -2.1 | -2.2 |

For positive numbers, moving away from 0 is also moving up the number line, so `UP` matches `CEILING`; moving toward 0 is also moving down, so `DOWN` matches `FLOOR`.

For negative numbers, moving away from 0 is moving down the number line, so `UP` matches `FLOOR`; moving toward 0 is moving up, so `DOWN` matches `CEILING`.

## 4. UP: Always Moves Away from 0

`RoundingMode.UP` rounds away from 0 if there is a non-zero discarded part. It does not care whether the remainder is large or small; as long as there is a non-zero remainder, the absolute magnitude of the result increases at the retained scale unit.

```java
BigDecimal a = new BigDecimal("4.201");
BigDecimal b = new BigDecimal("-4.201");

System.out.println(a.setScale(2, RoundingMode.UP));  // 4.21
System.out.println(b.setScale(2, RoundingMode.UP));  // -4.21
```

In this example, 4.201 becomes 4.21 and -4.201 becomes -4.21. The negative result is smaller than the initial value on the number line, but its absolute magnitude is larger.

`UP` can be appropriate when business rules require not underestimating the magnitude of a quantity after reducing precision. However, rounding away from 0 can create bias if applied repeatedly to many small amounts; it must be chosen according to business policy, not simply because of its name.

## 5. DOWN: Always Moves Toward 0

`RoundingMode.DOWN` drops the remainder and moves toward 0. This is rounding in the direction of truncating excess fractional parts, not rounding to the nearest number:

```java
BigDecimal a = new BigDecimal("4.209");
BigDecimal b = new BigDecimal("-4.209");

System.out.println(a.setScale(2, RoundingMode.DOWN));  // 4.20
System.out.println(b.setScale(2, RoundingMode.DOWN));  // -4.20
```

Even when the discarded digit is 9, `DOWN` still does not increment the last retained digit. For negative numbers, the result -4.20 is greater than -4.209 on the number line because it is closer to 0.

`DOWN` is useful when the specification requires truncating remainders toward 0. It is necessary to check whether this causes values to be unintentionally underestimated, especially when handling quantities, taxes, fees, or resource limits.

## 6. CEILING: Toward Positive Infinity

`RoundingMode.CEILING` chooses the smallest rounded value that is still greater than or equal to the exact value. For positive numbers with a remainder, it increments to the retained unit; for negative numbers with a remainder, it moves toward 0:

```java
BigDecimal positive = new BigDecimal("4.201");
BigDecimal negative = new BigDecimal("-4.201");

System.out.println(positive.setScale(2, RoundingMode.CEILING)); // 4.21
System.out.println(negative.setScale(2, RoundingMode.CEILING)); // -4.20
```

`CEILING` can be understood as moving upward on the number line, not always increasing absolute magnitude. For example, -4.20 is greater than -4.201, so that is the correct ceiling result.

`CEILING` is often considered when needing to ensure the result is not lower than the exact value, such as computing the minimum whole number of units to allocate for a requested amount. Clearly define the scale unit and business meaning before using.

## 7. FLOOR: Toward Negative Infinity

`RoundingMode.FLOOR` chooses the largest rounded value that is still less than or equal to the exact value. For positive numbers with a remainder, it moves toward 0; for negative numbers with a remainder, it moves away from 0:

```java
BigDecimal positive = new BigDecimal("4.201");
BigDecimal negative = new BigDecimal("-4.201");

System.out.println(positive.setScale(2, RoundingMode.FLOOR)); // 4.20
System.out.println(negative.setScale(2, RoundingMode.FLOOR)); // -4.21
```

`FLOOR` always points downward on the number line. For negative numbers, this means the result is more negative, not closer to 0.

`FLOOR` can be appropriate when needing to ensure the result does not exceed the exact value. For example, if converting an available amount of a resource into the number of whole units usable without exceeding the limit, floor can be the rule to consider.

## 8. Do Not Confuse UP/DOWN with CEILING/FLOOR

The names easily cause misunderstanding if only tested with positive numbers. The following table shows directions by sign:

| Value | UP | DOWN | CEILING | FLOOR |
| --- | --- | --- | --- | --- |
| Positive number with remainder | Increases magnitude | Decreases magnitude | Increases value | Decreases value |
| Negative number with remainder | Increases negative magnitude | Decreases negative magnitude | Increases value toward 0 | Decreases value away from 0 |

A quick check:

- If the requirement is "not lower than the exact value", consider `CEILING`.
- If the requirement is "not higher than the exact value", consider `FLOOR`.
- If the requirement is "magnitude does not decrease", consider `UP`.
- If the requirement is "magnitude does not increase", consider `DOWN`.

This is the mathematical interpretation. Business rules must also determine scale, unit, sign of the quantity, and how remainders are handled.

## 9. Using setScale() to Round by Number of Decimal Places

`setScale(newScale, roundingMode)` creates a new BigDecimal with the requested scale:

```java
BigDecimal price = new BigDecimal("19.999");

BigDecimal up = price.setScale(2, RoundingMode.UP);
BigDecimal down = price.setScale(2, RoundingMode.DOWN);
BigDecimal ceiling = price.setScale(2, RoundingMode.CEILING);
BigDecimal floor = price.setScale(2, RoundingMode.FLOOR);

System.out.println(up);      // 20.00
System.out.println(down);    // 19.99
System.out.println(ceiling); // 20.00
System.out.println(floor);   // 19.99
```

With this positive number, `UP` and `CEILING` both give 20.00; `DOWN` and `FLOOR` both give 19.99. Try adding negative values in tests so you do not accidentally choose a rule based on a single case.

`setScale()` does not modify the original object:

```java
BigDecimal amount = new BigDecimal("12.345");
BigDecimal rounded = amount.setScale(2, RoundingMode.DOWN);

System.out.println(amount);  // 12.345
System.out.println(rounded); // 12.34
```

If you want the reference variable to continue pointing to the rounded result, it must be reassigned:

```java
amount = amount.setScale(2, RoundingMode.DOWN);
```

## 10. Using RoundingMode with Division

Decimal division can yield an infinitely repeating result. For example, 1 divided by 3 has no finite decimal representation. Use the overload taking scale and `RoundingMode` to specify the number of digits to retain:

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal down = one.divide(three, 2, RoundingMode.DOWN);
BigDecimal ceiling = one.divide(three, 2, RoundingMode.CEILING);

System.out.println(down);    // 0.33
System.out.println(ceiling); // 0.34
```

With the positive result 1/3, `DOWN` keeps 0.33 and `CEILING` chooses 0.34 so as not to be lower than the exact value.

The sign of the result still matters:

```java
BigDecimal minusOne = new BigDecimal("-1");
BigDecimal three = new BigDecimal("3");

System.out.println(minusOne.divide(three, 2, RoundingMode.UP));      // -0.34
System.out.println(minusOne.divide(three, 2, RoundingMode.DOWN));    // -0.33
System.out.println(minusOne.divide(three, 2, RoundingMode.CEILING)); // -0.33
System.out.println(minusOne.divide(three, 2, RoundingMode.FLOOR));   // -0.34
```

If division has a finite decimal result and the exact overload `divide(divisor)` is called, BigDecimal can return an exact result without needing a rounding mode. If the result cannot be represented exactly and finitely, this overload throws `ArithmeticException`. When business logic allows rounding, choose the overload with explicit scale and RoundingMode.

## 11. Distinguishing from Nearest-Value Rounding Modes

`UP`, `DOWN`, `CEILING`, and `FLOOR` do not choose the nearest number. They choose a fixed direction. The `HALF_UP`, `HALF_DOWN`, and `HALF_EVEN` modes choose the nearest number, only using a specific rule when the discarded part falls exactly halfway between two choices:

| Mode | Main rule |
| --- | --- |
| `UP` | Away from 0 if there is a remainder |
| `DOWN` | Toward 0 |
| `CEILING` | Toward positive infinity |
| `FLOOR` | Toward negative infinity |
| `HALF_UP` | Nearest; midpoint goes away from 0 |
| `HALF_DOWN` | Nearest; midpoint goes toward 0 |
| `HALF_EVEN` | Nearest; midpoint chooses even last digit |

Example reducing 2.11 to one decimal place:

```java
BigDecimal value = new BigDecimal("2.11");

System.out.println(value.setScale(1, RoundingMode.UP));       // 2.2
System.out.println(value.setScale(1, RoundingMode.DOWN));     // 2.1
System.out.println(value.setScale(1, RoundingMode.HALF_UP));  // 2.1
```

`UP` moves away from 0 as soon as there is a remainder; `HALF_UP` only goes up when the remainder reaches the midpoint threshold. Do not substitute the two rules for each other just because they produce the same result in some examples.

## 12. UNNECESSARY and Checking Whether Data Can Be Represented Exactly

`RoundingMode.UNNECESSARY` requires no rounding to occur. If reducing scale must discard non-zero digits, Java throws `ArithmeticException`:

```java
BigDecimal exact = new BigDecimal("12.340");
BigDecimal valid = exact.setScale(2, RoundingMode.UNNECESSARY);
System.out.println(valid); // 12.34

BigDecimal inexact = new BigDecimal("12.345");
inexact.setScale(2, RoundingMode.UNNECESSARY); // ArithmeticException
```

This mode is useful when data must have a specified precision and the system wants to detect values that cannot be represented at the target scale instead of silently rounding.

## 13. Initializing BigDecimal so Rounding Is Meaningful

When working with business decimal numbers, construct BigDecimal from a decimal string:

```java
BigDecimal price = new BigDecimal("0.10");
```

Avoid constructing from a double literal when an exact decimal value is desired:

```java
BigDecimal risky = new BigDecimal(0.1);
BigDecimal decimal = new BigDecimal("0.1");
```

`double` stores binary floating-point numbers; many decimal fractions like 0.1 cannot be represented exactly in binary form. The constructor taking double preserves the actual binary value of that double, so the BigDecimal result may contain many unexpected digits. The constructor taking String interprets the supplied decimal string accurately.

If data comes from a source that is already BigDecimal, preserve that value until applying the scale rule per the business contract.

## 14. Choosing a Mode According to Business Requirements

There is no single mode that is right for every situation. Express the requirement using inequalities or error direction:

| Requirement | Mode to consider | Reason |
| --- | --- | --- |
| Result is not lower than exact value | `CEILING` | Rounded result is always greater than or equal to the original value |
| Result is not higher than exact value | `FLOOR` | Rounded result is always less than or equal to the original value |
| Magnitude is not reduced | `UP` | Result moves away from 0 |
| Magnitude is not increased | `DOWN` | Result moves toward 0 |
| Must be represented exactly at target scale | `UNNECESSARY` | Rejects if a non-zero part must be removed |

In finance, tax, discount, allocation, or fee calculation problems, rules are usually determined by accounting standards, contracts, or product regulations. Do not choose `UP` or `DOWN` based solely on the name; check negative numbers, positive numbers, boundary-adjacent values, and how multiple rounded results accumulate.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking `UP` always increases numeric value | For negative numbers, UP makes the result more negative | Remember UP moves away from 0 |
| Thinking `DOWN` always decreases numeric value | For negative numbers, DOWN brings the result closer to 0 | Remember DOWN moves toward 0 |
| Thinking `CEILING` always increases magnitude | For negative numbers, ceiling can move toward 0 | Consider the positive infinity direction on the number line |
| Thinking `FLOOR` always decreases magnitude | For positive numbers, floor can move toward 0 | Consider the negative infinity direction on the number line |
| Testing only positive numbers | Missing differences between UP/DOWN and CEILING/FLOOR | Test pairs of positive and negative values |
| Treating UP as HALF_UP | Rounding earlier than required | Distinguish fixed direction from nearest |
| Forgetting to assign the result of setScale() | Original BigDecimal variable does not change | Assign the returned result |
| Using exact divide() for repeating fractions | May receive ArithmeticException | Choose scale and RoundingMode per the contract |
| Using new BigDecimal(double) for decimal data | Introducing binary error into calculations | Create from String or an exact decimal source |
| Choosing scale without determining unit | Syntactically valid result but wrong business meaning | Specify scale and rounding mode together |
| Rounding step by step without a policy | Errors can accumulate across multiple calculations | Keep intermediate precision and round at business boundaries |

## 16. Practice Exercises

### Exercise 1 — Distinguishing Direction

What results do rounding -3.141 to scale 2 using UP and DOWN produce?

**Answer:** UP gives -3.15 because it moves away from 0; DOWN gives -3.14 because it moves toward 0.

### Exercise 2 — CEILING and FLOOR

What results do rounding -3.141 to scale 2 using CEILING and FLOOR produce?

**Answer:** CEILING gives -3.14 because it moves toward positive infinity; FLOOR gives -3.15 because it moves toward negative infinity.

### Exercise 3 — Positive Numbers

Round 3.141 to scale 2 using UP, DOWN, CEILING, and FLOOR.

**Answer:** UP = 3.15; DOWN = 3.14; CEILING = 3.15; FLOOR = 3.14.

### Exercise 4 — Remainder Equal to 0

The value 3.140 is reduced to scale 2. Do the four modes produce different results?

**Answer:** No. No non-zero digits are removed, so all four give 3.14.

### Exercise 5 — Dividing 1 by 3

Compute 1/3 with scale 2 using DOWN and CEILING.

**Answer:** DOWN = 0.33; CEILING = 0.34.

### Exercise 6 — Requiring No Rounding

The application needs to reject the value 12.345 when target scale is 2. Which mode is used?

**Answer:** UNNECESSARY; setScale(2, UNNECESSARY) throws ArithmeticException because a non-zero digit must be discarded.

### Exercise 7 — Choosing by Inequality

A calculation needs the rounded result not to exceed the exact value, even when the value is negative. Which mode is mathematically appropriate?

**Answer:** FLOOR, because the result is always less than or equal to the exact value on the number line.

## Key Takeaways

- UP moves away from 0; DOWN moves toward 0.
- CEILING moves toward positive infinity; FLOOR moves toward negative infinity.
- For positive numbers, UP usually matches CEILING and DOWN matches FLOOR; for negative numbers, UP matches FLOOR and DOWN matches CEILING when there is a remainder.
- setScale() decreasing scale may need a rounding mode; increasing scale only adds 0 digits. BigDecimal is immutable so the return value must be used.
- divide() with infinite decimal results needs scale and rounding mode; the exact division overload may throw ArithmeticException.
- UP/DOWN/CEILING/FLOOR are fixed directions, not nearest-number rounding modes.
- UNNECESSARY rejects rounding if non-zero digits must be discarded.
- Construct BigDecimal from decimal strings when exact decimal values are needed; avoid introducing double errors into calculations.
- Choose rounding mode according to scale, sign, unit, and business rules; always test both positive and negative numbers.
