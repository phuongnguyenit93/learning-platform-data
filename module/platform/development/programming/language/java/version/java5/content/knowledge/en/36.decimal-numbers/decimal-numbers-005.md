# Semantics of HALF_UP, HALF_DOWN, and HALF_EVEN

## 1. Why Must a Rounding Mode Be Chosen?

Decimal numbers often have more digits than a business process needs to store or display. For example, a system may compute internal values with four digits after the decimal point, while an invoice records only two digits. When reducing the number of digits, the program must decide how the discarded portion affects the result.

Java provides the `RoundingMode` enum to represent rounding policies. Three modes that commonly need to be distinguished are:

- `HALF_UP`: at the exact midpoint between the two nearest results, round away from 0.
- `HALF_DOWN`: at the exact midpoint, round toward 0.
- `HALF_EVEN`: at the exact midpoint, choose the result whose last retained digit is even.

All three modes choose the nearest number when the discarded portion is less than or greater than half a unit. The difference only appears in tie cases, i.e., values lying exactly halfway between two representable results at the target scale or precision.

The code snippets in this lesson focus on the rule being illustrated. When compiling standalone, add the appropriate imports; commonly used types include `java.math.BigDecimal`, `java.math.MathContext`, `java.math.RoundingMode`, and `java.util.Locale`.

## 2. At What Precision Does Rounding Occur?

Before choosing a mode, determine whether rounding is by:

- **Scale:** the number of digits after the decimal point, e.g., keeping two digits.
- **Precision:** the total number of significant digits, e.g., keeping four significant digits.

For example, rounding `123.456` to scale 2 produces a result with two digits after the decimal point. Rounding by precision 4 keeps four significant digits, so the decimal point position depends on the magnitude of the number.

`BigDecimal.setScale(...)` uses scale. `BigDecimal.round(MathContext)` uses precision. Both can accept a `RoundingMode`, but the meaning of the rounding position differs.

Do not choose HALF_UP/HALF_DOWN/HALF_EVEN before knowing the target rule: two decimal places, three significant digits, or another business unit.

## 3. General Rule of the HALF Modes

Suppose we round to a target position. There are three cases:

| Discarded portion | Result with HALF modes |
| --- | --- |
| Less than half a target unit | Choose the closer value toward 0 |
| Greater than half a target unit | Choose the closer value away from 0 |
| Exactly half a target unit | Apply the specific rule of HALF_UP, HALF_DOWN, or HALF_EVEN |

Example rounding to an integer:

- 2.4 is closer to 2 than 3, so all three modes give 2.
- 2.6 is closer to 3 than 2, so all three modes give 3.
- 2.5 is exactly halfway between 2 and 3, so the three modes can differ.

For negative numbers, "away from 0" and "toward 0" retain the same meaning. Do not interpret UP as always increasing the number in the positive direction or DOWN as always decreasing the number in the negative direction.

## 4. HALF_UP: Exact Midpoint Rounds Away from 0

`RoundingMode.HALF_UP` chooses the nearest number. If the discarded portion is exactly half a unit, it rounds up in magnitude, i.e., away from 0.

Example rounding to an integer:

| Value | HALF_UP result |
| ---: | ---: |
| 2.4 | 2 |
| 2.5 | 3 |
| 2.6 | 3 |
| -2.4 | -2 |
| -2.5 | -3 |
| -2.6 | -3 |

For negative numbers, the result -3 has a greater magnitude than -2, so this is still rounding away from 0. HALF_UP is generally understood as "tie away from zero", not "always add 1".

Example with BigDecimal:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("2.5");

BigDecimal rounded =
        value.setScale(0, RoundingMode.HALF_UP);

System.out.println(rounded); // 3
~~~

## 5. HALF_DOWN: Exact Midpoint Rounds Toward 0

`RoundingMode.HALF_DOWN` also chooses the nearest number. If the discarded portion is exactly half a unit, it chooses the result closer to 0.

| Value | HALF_DOWN result |
| ---: | ---: |
| 2.4 | 2 |
| 2.5 | 2 |
| 2.6 | 3 |
| -2.4 | -2 |
| -2.5 | -2 |
| -2.6 | -3 |

With 2.5, the result is 2; with -2.5, the result is -2. Both move toward 0 at the tie point.

Example:

~~~java
BigDecimal value = new BigDecimal("-2.5");

BigDecimal rounded =
        value.setScale(0, RoundingMode.HALF_DOWN);

System.out.println(rounded); // -2
~~~

HALF_DOWN does not mean every fractional part is truncated toward 0. With 2.6, the nearest number is still 3; with -2.6, the nearest number is still -3. The rule toward 0 only applies on an exact tie.

## 6. HALF_EVEN: Exact Midpoint Chooses Even Last Digit

`RoundingMode.HALF_EVEN` chooses the nearest number. If the discarded portion is exactly half a unit, it chooses the result whose last retained digit is even.

Example rounding to an integer:

| Value | Two choices at the tie point | HALF_EVEN result |
| ---: | ---: | ---: |
| 2.5 | 2 or 3 | 2 |
| 3.5 | 3 or 4 | 4 |
| -2.5 | -2 or -3 | -2 |
| -3.5 | -3 or -4 | -4 |

At 2.5, 2 is chosen because the retained last digit is even. At 3.5, 4 is chosen because 4 is even. The same rule applies to negative numbers.

~~~java
BigDecimal first = new BigDecimal("2.5");
BigDecimal second = new BigDecimal("3.5");

System.out.println(first.setScale(0, RoundingMode.HALF_EVEN));  // 2
System.out.println(second.setScale(0, RoundingMode.HALF_EVEN)); // 4
~~~

HALF_EVEN is often called "banker's rounding", but that name does not mean every bank, accounting system, or monetary regulation mandates this mode. Actual policy must come from business contracts and applicable regulations.

## 7. Comparison Table of the Three Modes at Tie Points

The table below rounds to an integer. All values lie exactly halfway between two integers:

| Input | HALF_UP | HALF_DOWN | HALF_EVEN |
| ---: | ---: | ---: | ---: |
| 1.5 | 2 | 1 | 2 |
| 2.5 | 3 | 2 | 2 |
| 3.5 | 4 | 3 | 4 |
| 4.5 | 5 | 4 | 4 |
| -1.5 | -2 | -1 | -2 |
| -2.5 | -3 | -2 | -2 |
| -3.5 | -4 | -3 | -4 |
| -4.5 | -5 | -4 | -4 |

It can be observed that:

- HALF_UP chooses the result farther from 0 at every tie.
- HALF_DOWN chooses the result closer to 0 at every tie.
- HALF_EVEN chooses the even result, so the rounding direction changes depending on the last retained digit.

This is the core difference. For values not lying exactly halfway, all three choose the exact same nearest number.

## 8. Example Rounding to Two Decimal Places

In monetary or rate logic, it is often necessary to keep two digits after the decimal point. The following examples show that ties depend on the last retained digit:

| Input | HALF_UP | HALF_DOWN | HALF_EVEN | HALF_EVEN explanation |
| ---: | ---: | ---: | ---: | --- |
| 1.245 | 1.25 | 1.24 | 1.24 | Retained digit is 4, even |
| 1.255 | 1.26 | 1.25 | 1.26 | Retained digit is 5, odd so incremented to 6 |
| 1.265 | 1.27 | 1.26 | 1.26 | Retained digit is 6, even |
| 1.275 | 1.28 | 1.27 | 1.28 | Retained digit is 7, odd so incremented to 8 |
| -1.245 | -1.25 | -1.24 | -1.24 | Retained digit is 4, even |
| -1.255 | -1.26 | -1.25 | -1.26 | Retained digit is 5, odd so magnitude incremented to 6 |

A tie point is when the discarded portion is exactly half a unit at the target scale. For example, 1.245 rounded to two decimal places lies between 1.24 and 1.25.

If the input is 1.2451, the discarded portion is greater than half a unit, so all HALF modes choose 1.25. If the input is 1.2449, all three choose 1.24.

## 9. How to Use setScale with RoundingMode

`BigDecimal.setScale(newScale, roundingMode)` returns a BigDecimal with the requested scale. BigDecimal is immutable, so the original value is not modified.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("1.255");

BigDecimal up = amount.setScale(2, RoundingMode.HALF_UP);
BigDecimal down = amount.setScale(2, RoundingMode.HALF_DOWN);
BigDecimal even = amount.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(up);   // 1.26
System.out.println(down); // 1.25
System.out.println(even); // 1.26
System.out.println(amount); // 1.255, không thay đổi
~~~

When increasing scale, for example from 2 to 4, BigDecimal can add 0 digits without needing to round. When decreasing scale and non-zero digits must be removed, the mode decides the result.

If calling `setScale(2)` when decreasing scale requires rounding, the overload without a mode requires an exact result and can throw ArithmeticException. When business logic allows rounding, pass the mode explicitly.

## 10. HALF_EVEN Relies on the Retained Digit at Target Scale

To apply HALF_EVEN, do not look at the discarded digit 5 and always increment or always keep. Look at the two nearest results at the target scale:

- 1.245 to scale 2 lies between 1.24 and 1.25; the last digit of 1.24 is 4 so 1.24 is chosen.
- 1.255 to scale 2 lies between 1.25 and 1.26; the last digit of 1.25 is 5 so 1.26 is chosen.
- 1.265 to scale 2 lies between 1.26 and 1.27; the last digit of 1.26 is 6 so 1.26 is chosen.

"Even" here means the last digit retained in the representation at the target precision, not checking whether the entire number is an even number.

Trailing zeros and BigDecimal's scale can also affect how digit positions are interpreted. Determine the target scale before applying the rule.

## 11. The Discarded Portion Is Not Always an Exact Tie

Only when the discarded portion is exactly half a unit do HALF_UP, HALF_DOWN, and HALF_EVEN differ. A digit 5 appearing in the middle of a string is not enough to conclude a tie if there are non-zero digits after it.

~~~java
BigDecimal tie = new BigDecimal("1.2450");
BigDecimal above = new BigDecimal("1.2451");
BigDecimal below = new BigDecimal("1.2449");

System.out.println(tie.setScale(2, RoundingMode.HALF_EVEN));   // 1.24
System.out.println(above.setScale(2, RoundingMode.HALF_EVEN)); // 1.25
System.out.println(below.setScale(2, RoundingMode.HALF_EVEN)); // 1.24
~~~

1.2450 is still an exact tie because the part after digit 5 only has zeros. 1.2451 is greater than a tie so it rounds up; 1.2449 is less than a tie so it rounds down.

When checking test cases, construct exact decimal data and distinguish true ties from values only close to a tie.

## 12. Rounding Negative Numbers

The HALF modes are symmetric in magnitude around 0:

- HALF_UP: ties away from 0.
- HALF_DOWN: ties toward 0.
- HALF_EVEN: ties choose even last digit, regardless of sign.

Example:

~~~java
BigDecimal negative = new BigDecimal("-1.255");

System.out.println(negative.setScale(2, RoundingMode.HALF_UP));   // -1.26
System.out.println(negative.setScale(2, RoundingMode.HALF_DOWN)); // -1.25
System.out.println(negative.setScale(2, RoundingMode.HALF_EVEN)); // -1.26
~~~

Do not use "round up" reasoning on the arithmetic number line while forgetting the sign. For negative numbers, moving away from 0 means a smaller arithmetic value, such as -1.26 instead of -1.25.

Negative cases must be included in unit tests, especially refunds, adjustment balances, and variances.

## 13. Distinguishing HALF Modes from UP, DOWN, CEILING, and FLOOR

Modes outside the HALF group have different rules:

| Mode | Rule |
| --- | --- |
| UP | When digits must be discarded, always round away from 0 |
| DOWN | When digits must be discarded, always round toward 0 |
| CEILING | Round toward positive infinity |
| FLOOR | Round toward negative infinity |
| HALF_UP | Nearest; ties away from 0 |
| HALF_DOWN | Nearest; ties toward 0 |
| HALF_EVEN | Nearest; ties choose even last digit |
| UNNECESSARY | Rounding not allowed; throw error if rounding is required |

Example with scale 0:

| Input | UP | DOWN | CEILING | FLOOR |
| ---: | ---: | ---: | ---: | ---: |
| 2.1 | 3 | 2 | 3 | 2 |
| -2.1 | -3 | -2 | -2 | -3 |

UP and DOWN do not mean ceiling and floor. UP/DOWN are defined by distance from 0; CEILING/FLOOR are defined by the upward/downward direction on the number line.

## 14. HALF Modes with MathContext Precision

`MathContext` specifies precision and a rounding mode. When calling `BigDecimal.round(MathContext)`, precision is the total number of significant digits to retain.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("1.245");

MathContext halfUp =
        new MathContext(3, RoundingMode.HALF_UP);
MathContext halfDown =
        new MathContext(3, RoundingMode.HALF_DOWN);
MathContext halfEven =
        new MathContext(3, RoundingMode.HALF_EVEN);

System.out.println(value.round(halfUp));   // 1.25
System.out.println(value.round(halfDown)); // 1.24
System.out.println(value.round(halfEven)); // 1.24
~~~

With precision 3, 1.245 is rounded to three significant digits. The result coincidentally matches the scale 2 example, but the two concepts are not identical.

For example, the number 12345 with precision 3 will be rounded to three significant digits, while setScale(2) keeps two digits after the decimal point. Choose the API according to the business requirement.

## 15. Dividing Numbers Without a Finite Decimal Representation

A division like 1/3 has an infinitely repeating decimal result. `BigDecimal.divide(divisor)` without a mode will throw ArithmeticException if the exact result cannot be represented as a finite decimal.

Scale and mode can be specified:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal halfUp =
        one.divide(three, 4, RoundingMode.HALF_UP);
BigDecimal halfDown =
        one.divide(three, 4, RoundingMode.HALF_DOWN);
BigDecimal halfEven =
        one.divide(three, 4, RoundingMode.HALF_EVEN);

System.out.println(halfUp);   // 0.3333
System.out.println(halfDown); // 0.3333
System.out.println(halfEven); // 0.3333
~~~

In this example, the discarded digits are not a tie, so all three modes yield the same result. Differences between modes only appear if the discarded digits form an exact half-unit case.

For example, 1 divided by 8 gives an exact tie when keeping two decimal places:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");

System.out.println(one.divide(eight, 2, RoundingMode.HALF_UP));   // 0.13
System.out.println(one.divide(eight, 2, RoundingMode.HALF_DOWN)); // 0.12
System.out.println(one.divide(eight, 2, RoundingMode.HALF_EVEN)); // 0.12
~~~

0.125 lies between 0.12 and 0.13. HALF_EVEN chooses 0.12 because the last retained digit is 2, an even digit.

If precision is needed instead of fixed scale, use the `divide(divisor, MathContext)` overload with a clearly defined MathContext.

## 16. At Which Step in the Business Workflow Should Rounding Occur?

A rounding policy includes both the mode and the timing of application. The following two workflows can yield different results:

- Round each line and then sum the rounded lines.
- Sum the full values first, then round the total.

Example of two items both equal to 0.005, rounded to two digits:

~~~java
BigDecimal first = new BigDecimal("0.005");
BigDecimal second = new BigDecimal("0.005");

BigDecimal lineRounded =
        first.setScale(2, RoundingMode.HALF_UP)
             .add(second.setScale(2, RoundingMode.HALF_UP));

BigDecimal totalRounded =
        first.add(second).setScale(2, RoundingMode.HALF_UP);

System.out.println(lineRounded); // 0.02
System.out.println(totalRounded); // 0.01
~~~

The results differ because each line is rounded individually before summing. There is no single choice right for every system; the business contract must explicitly specify rounding per line, on total, on tax, or at the ledger posting boundary.

Do not round repeatedly across multiple layers without a business reason. Retain necessary precision in intermediate steps and round at the specified point.

## 17. Why Is HALF_EVEN Often Used to Reduce Bias at Ties?

If a system has many values falling exactly halfway between two levels, HALF_UP always pushes ties away from 0. Over many calculations, that can create bias toward increasing magnitude.

HALF_EVEN distributes ties according to the last retained digit: when that digit is even it keeps it, when odd it picks the next number with an even digit. This helps reduce systematic bias in some data distributions and sequences of rounding operations.

However, HALF_EVEN does not guarantee zero total error for every dataset. Nor is it automatically suitable for every financial regulation. Choose the mode according to business policy, data characteristics, and applicable legal requirements.

## 18. BigDecimal Must Be Constructed from an Exact Decimal Source

If you want to test ties, construct BigDecimal from a string:

~~~java
BigDecimal exact = new BigDecimal("1.245");
BigDecimal rounded =
        exact.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(rounded); // 1.24
~~~

Avoid using `new BigDecimal(1.245)` when desiring a decimal value equal to exactly 1.245. A double literal is represented in binary and may not lie exactly on the decimal tie.

If initial data is text or decimal from a database, preserve that decimal source. `BigDecimal.valueOf(double)` is usually more predictable than the constructor taking double because it uses the canonical decimal representation of the double, but it cannot recover information already lost if earlier calculations used double.

## 19. Rounding During Display Formatting Does Not Change the Original Value

Formatter or NumberFormat can round the displayed string portion. That does not mean the BigDecimal in memory has been normalized to the business scale.

~~~java
import java.util.Locale;

BigDecimal amount = new BigDecimal("1.245");

String display = String.format(Locale.US, "%.2f", amount);
BigDecimal stored = amount;

System.out.println(display); // Chuỗi hiển thị theo quy tắc Formatter
System.out.println(stored);  // 1.245, giá trị gốc vẫn giữ nguyên
~~~

If business logic requires storing two digits, call `setScale(2, mode)` and store the returned result. If only displaying two digits is needed, choose an appropriate formatter and an explicit locale.

Do not use the number of digits in a display string to infer the scale of the stored value.

## 20. UNNECESSARY to Detect Cases Where Rounding Is Disallowed

`RoundingMode.UNNECESSARY` requires the conversion to be exact. If non-zero digits must be discarded, Java throws ArithmeticException.

~~~java
BigDecimal exact = new BigDecimal("12.340");

System.out.println(exact.setScale(
        2, RoundingMode.UNNECESSARY)); // 12.34

BigDecimal needsRounding = new BigDecimal("12.345");

needsRounding.setScale(2, RoundingMode.UNNECESSARY);
// ArithmeticException
~~~

This mode is useful when input data is expected to already conform to the scale, such as a monetary field having at most two decimal places. It helps detect violating data rather than silently rounding.

If the target scale is larger than the current one, adding zeros does not change the value and requires no rounding. If the target scale is smaller but only removes trailing zeros, scale can still be reduced exactly.

## 21. Testing Tie and Non-Tie Cases

A test suite should include:

| Group | Example to scale 2 | What to verify |
| --- | --- | --- |
| Below tie | 1.2449 | All three choose 1.24 |
| Tie, even retained digit | 1.245 | HALF_EVEN keeps 1.24 |
| Tie, odd retained digit | 1.255 | HALF_EVEN chooses 1.26 |
| Above tie | 1.2451 | All three choose 1.25 |
| Negative tie | -1.255 | Verify direction by sign |
| Zeros after tie | 1.2450 | Still an exact tie |
| Negative integer | -2.5 | Distinguish toward 0 and away from 0 |
| No rounding needed | 12.340 to scale 2 | UNNECESSARY succeeds |
| Rounding required | 12.345 to scale 2 | UNNECESSARY throws error |

Tests should compare BigDecimal using `compareTo` if only numeric value matters. If scale is part of the contract, check `scale()` as well or use `equals` with explicit scale expectations.

Do not test only positive numbers ending in .5. Negative numbers and cases with different scales often reveal misunderstandings of the policy.

## 22. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking HALF_UP always increases value | Negative numbers are misinterpreted | Understand "up" as away from 0 at ties |
| Thinking HALF_DOWN always truncates fractional parts | Non-tie values are rounded wrongly | Only ties apply direction toward 0 |
| Thinking HALF_EVEN always rounds down | Ignoring the last retained digit | Choose the result with an even last digit |
| Seeing digit 5 and concluding a tie | Values with non-zero digits behind may exceed half | Examine the entire discarded portion |
| Confusing scale with precision | Rounding at the wrong position | Use setScale for decimal digits, MathContext for significant digits |
| Using double to create decimal tie tests | Binary value may deviate from the tie | Construct BigDecimal from strings |
| Only rounding when formatting while storing raw value | Stored data differs from business policy | setScale at the business boundary |
| Rounding lines and total using two different rules | Total may diverge | Explicitly specify rounding timing |
| Choosing HALF_EVEN just because of the name "banker's rounding" | Fails to meet actual policy | Follow contract and applicable regulations |
| Calling setScale without mode when non-zero digits must be dropped | Unexpected ArithmeticException | Pass RoundingMode explicitly |
| Using UNNECESSARY when data has excess fractional digits | Runtime error | Only use when absolute exactness is required |

## 23. Practice Exercises

**Exercise 1 — Integer tie table.** Compute the results of 1.5, 2.5, 3.5, -1.5, and -2.5 under HALF_UP, HALF_DOWN, HALF_EVEN. Explain the even digit chosen.

**Exercise 2 — Scale 2.** Use BigDecimal from strings to round 1.245, 1.255, 1.265, and 1.275 to scale 2. Compare the three modes.

**Exercise 3 — Discarded portion.** Compare 1.2450, 1.2451, and 1.2449. Determine which case is a true tie.

**Exercise 4 — Negative numbers.** Round -1.245 and -1.255 using the three modes. Explain how "away from 0" differs from "increasing arithmetic value".

**Exercise 5 — Scale and precision.** Compare setScale(2, mode) with round(new MathContext(3, mode)) on 12345.678. Explain the two target positions.

**Exercise 6 — Dividing 1/3.** Perform divide with scale 4 and each HALF mode. Create an additional division with a tie result at the target digit to observe the difference.

**Exercise 7 — Line-by-line rounding.** Calculate two items of 0.005, comparing rounding each item before adding versus adding first and then rounding. Determine which policy the business contract requires.

**Exercise 8 — UNNECESSARY.** Use setScale with UNNECESSARY for 12.340 and 12.345 at scale 2. Explain the succeeding case and the ArithmeticException-throwing case.

**Exercise 9 — Regression testing.** Create a test table containing positive numbers, negative numbers, ties, non-ties, different scales, and values with trailing zeros. Verify both value and scale.

## 24. Key Takeaways

- HALF_UP, HALF_DOWN, and HALF_EVEN all choose the nearest number; they only differ when the discarded portion is exactly half a unit.
- HALF_UP rounds ties away from 0; HALF_DOWN rounds ties toward 0.
- HALF_EVEN chooses the result whose last retained digit is even, applying to both positive and negative numbers.
- A digit 5 does not automatically mean a tie; the entire discarded portion and target scale/precision position must be considered.
- `setScale` rounds by the number of digits after the decimal point; `MathContext` and `round` round by the total number of significant digits.
- `BigDecimal` is immutable; retain the returned result from setScale/round instead of expecting the original object to be modified.
- Construct BigDecimal from strings to test exact decimal ties; avoid the double constructor for business literals.
- `divide` may require scale and rounding mode when the quotient has an infinite decimal representation.
- Rounding during display does not change the stored value; business rounding must be performed at the specified point.
- Timing of line-by-line rounding versus total rounding can change the result; an explicit policy and tests including negative numbers are needed.
- HALF_EVEN can reduce bias in many tie cases, but is not a mandatory rule for every domain; always follow the business contract and applicable regulations.
- Use UNNECESSARY when wanting to detect scale/precision reduction that forces rounding.
