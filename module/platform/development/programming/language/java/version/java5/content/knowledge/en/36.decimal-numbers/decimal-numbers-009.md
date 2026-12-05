# Non-Terminating Division and Choosing Rounding Policies

## 1. Why Does BigDecimal Division Need a Rounding Policy?

`BigDecimal` represents decimal numbers with arbitrary precision, making it suitable for currency, taxes, rates, and calculations requiring decimal digit control. However, not every division result has a finite decimal representation.

Example:

- 1 divided by 8 has a finite result of 0.125.
- 1 divided by 3 has an infinitely repeating decimal expansion of 0.3333...
- 10 divided by 6 also has an infinitely repeating decimal expansion.

When calling `divide(BigDecimal)` and the quotient has no exact finite decimal representation, BigDecimal throws `ArithmeticException`. This is intentional behavior: the API does not guess the number of digits to keep or the rounding rule on behalf of the application.

To perform a division with an infinite result, the program must choose an appropriate policy:

- Specify scale (digits after the decimal point) along with `RoundingMode`.
- Or specify `MathContext` to limit precision (significant digits) along with a rounding rule.

These APIs belong to the Java 5 foundation and still apply in modern Java. This lesson focuses on choosing rounding policies that can be explained, tested, and audited; obsolete int-based rounding constants are not used.

After this lesson, you will be able to:

- Explain why BigDecimal division can throw ArithmeticException.
- Distinguish scale from precision.
- Choose the divide overload according to business requirements.
- Fully understand RoundingMode values, including when rounding negative numbers.
- Distinguish rounding by decimal places from significant digits.
- Determine the timing of rounding in a calculation chain.
- Build rounding policies for currencies, taxes, and rates.
- Check calculations requiring absolute exactness using UNNECESSARY.

## 2. Exact Division and Infinite Decimal Expansion

A rational number has a finite decimal representation when the denominator in lowest terms contains only prime factors 2 and 5. Other cases have infinitely repeating decimal expansions.

| Division | Result | Finite decimal representation? |
| --- | --- | --- |
| 1 / 2 | 0.5 | Yes |
| 1 / 8 | 0.125 | Yes |
| 1 / 20 | 0.05 | Yes |
| 1 / 3 | 0.3333... | No |
| 1 / 6 | 0.1666... | No |
| 7 / 12 | 0.58333... | No |

BigDecimal stores finite decimal values, so it can represent 0.125 or 0.05 exactly. It cannot store all digits of an infinite expansion in a finite BigDecimal number.

This does not mean BigDecimal has a fixed precision limit like float or double. It can store as many decimal digits as needed, yet an infinitely repeating digit sequence still requires a truncation/rounding rule when it must be stored as a finite value.

## 3. divide Without Specifying Rounding Requires an Exact Result

The `divide(BigDecimal divisor)` overload performs exact division. If the quotient has a finite decimal representation, the method returns the exact result. If the quotient has an infinite expansion, the method throws ArithmeticException instead of choosing a scale itself.

~~~java
import java.math.BigDecimal;

BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");
BigDecimal three = new BigDecimal("3");

BigDecimal finite = one.divide(eight);
System.out.println(finite); // 0.125

BigDecimal repeating = one.divide(three); // ArithmeticException
~~~

Do not treat ArithmeticException on 1/3 division as a random library bug. It indicates the code is requesting an exact result, but the math problem has no finite decimal representation.

Division by 0 also throws ArithmeticException. Two cases must be distinguished in error handling: a zero denominator is invalid data or an invalid calculation condition; an infinite quotient needs a scale/precision policy if business logic permits rounding.

## 4. Specifying Scale and RoundingMode for divide

When business logic specifies the number of digits after the decimal point, use the `divide(divisor, scale, roundingMode)` overload.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(
        three, 2, RoundingMode.HALF_UP);

System.out.println(result); // 0.33
~~~

In the example, scale equals 2, so the result has two digits after the decimal point. HALF_UP chooses the nearest value; if the discarded part is exactly halfway between two choices, it rounds away from zero.

Scale must be understood as the number of digits to the right of the decimal point, not the total number of digits in the result. For example, 123.456 rounded to scale 2 becomes 123.46; 0.00123 rounded to scale 2 becomes 0.00 under HALF_UP.

For currencies, scale is usually tied to the currency unit and business rules. Do not assume every currency has two decimal places; get scale from the business contract or the system's currency configuration.

## 5. divide with RoundingMode Without Passing Explicit Scale

BigDecimal also has the `divide(divisor, roundingMode)` overload. This overload uses the scale of the left-hand BigDecimal as the result scale.

~~~java
BigDecimal amount = new BigDecimal("10.00");
BigDecimal divisor = new BigDecimal("3");

BigDecimal result = amount.divide(
        divisor, RoundingMode.HALF_UP);

System.out.println(result); // 3.33
~~~

Because amount has scale 2, the result is rounded to scale 2. This is convenient in some cases, but the scale of the left operand might not be the scale business logic wants to apply.

If the rule needs clarity, especially when code is reused with BigDecimals of varying input scales, prefer the overload with explicit scale:

~~~java
BigDecimal result = amount.divide(
        divisor, 4, RoundingMode.HALF_EVEN);
~~~

The overload with explicit scale lets readers directly see the number of decimal digits to keep. Do not rely on the incidental scale of an operand to implicitly decide business policy.

## 6. Scale and Precision Are Two Different Quantities

| Concept | Meaning | Example |
| --- | --- | --- |
| Scale | Number of digits to the right of the decimal point in BigDecimal representation | 12.340 has scale 3 |
| Precision | Total number of significant digits | 12.340 has precision 5 |

For BigDecimal:

- `scale()` returns scale.
- `precision()` returns the number of significant digits.
- `setScale(n, mode)` adjusts the number of digits after the decimal point.
- `MathContext` limits significant precision in an operation.

Example:

~~~java
BigDecimal value = new BigDecimal("123.456");

System.out.println(value.scale());     // 3
System.out.println(value.precision()); // 6

BigDecimal byScale = value.setScale(
        2, RoundingMode.HALF_UP);       // 123.46
~~~

Scale fits when a result needs a specific number of decimal digits, such as a displayed unit price or posted monetary amount. Precision fits when needing to control the number of significant digits in a scientific calculation or intermediate ratio.

Do not use the word "precision" as a synonym for "number of digits after the decimal point". These are two different policies and can produce different results.

## 7. Using MathContext When Limiting Significant Digits

`MathContext` contains precision and RoundingMode. When passing MathContext into divide, precision is the maximum number of significant digits in the result, not the number of digits after the decimal point.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal seven = new BigDecimal("7");

MathContext context = new MathContext(
        4, RoundingMode.HALF_UP);

BigDecimal result = one.divide(seven, context);

System.out.println(result); // 0.1429
System.out.println(result.precision()); // 4
~~~

The result 0.1429 has four significant digits. The number of digits after the decimal point is four in this example, yet for large or small numbers, scale can differ considerably.

~~~java
BigDecimal large = new BigDecimal("123456");
BigDecimal rounded = large.round(
        new MathContext(3, RoundingMode.HALF_UP));

System.out.println(rounded); // 1.23E+5
~~~

MathContext controls significant precision. If the contract always needs exactly two digits after the decimal point, use scale instead of only using MathContext.

## 8. Choosing Between Scale and MathContext

| Requirement | Appropriate tool | Reason |
| --- | --- | --- |
| Monetary price has two decimal places | divide(divisor, 2, mode) | Scale is the currency unit rule |
| Ratio needs 8 significant digits | divide(divisor, MathContext) | Significant precision is bounded |
| Intermediate calculation with finite precision | MathContext | Controls significant digits in the operation |
| Verify result must be exact, rounding disallowed | divide(divisor) or UNNECESSARY | Detects when result needs rounding |
| Currency display formatting | setScale per policy and appropriate formatter | Distinguishes calculated value from display |

MathContext can be used in intermediate calculations and then setScale applied at the business boundary. It is necessary to clarify what each rounding step means; do not apply MathContext arbitrarily to every operation because premature rounding can accumulate error.
## 9. RoundingMode Values and Rounding Directions

`RoundingMode` determines how discarded digits are handled. Modes do not only differ on exact midpoints between two values; rounding direction also matters for negative numbers.

| Mode | Rule | Example rounding scale 0 |
| --- | --- | --- |
| `UP` | Away from zero if non-zero digits must be discarded | 2.1 → 3; -2.1 → -3 |
| `DOWN` | Toward zero | 2.9 → 2; -2.9 → -2 |
| `CEILING` | Toward positive infinity | 2.1 → 3; -2.1 → -2 |
| `FLOOR` | Toward negative infinity | 2.1 → 2; -2.1 → -3 |
| `HALF_UP` | Nearest; midpoint goes away from zero | 2.5 → 3; -2.5 → -3 |
| `HALF_DOWN` | Nearest; midpoint goes toward zero | 2.5 → 2; -2.5 → -2 |
| `HALF_EVEN` | Nearest; midpoint chooses even last digit | 2.5 → 2; 3.5 → 4 |
| `UNNECESSARY` | Rounding disallowed | Throws ArithmeticException if non-zero digits must be discarded |

Points to remember:

- UP does not mean always increasing the numeric value; for negative numbers, moving away from zero makes the value more negative.
- CEILING always points toward positive infinity; FLOOR always points toward negative infinity.
- DOWN always points toward zero, unlike FLOOR when handling negative numbers.
- HALF modes only differ at the exact midpoint between the two nearest results; if not a tie, they choose the nearest result.
- UNNECESSARY is a contract check: if the calculation needs rounding, the program must report an error.

## 10. Comparing UP, DOWN, CEILING, and FLOOR with Negative Numbers

Do not choose a mode only by testing with positive numbers. The four directional modes produce different results when values are negative.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal positive = new BigDecimal("1.21");
BigDecimal negative = new BigDecimal("-1.21");

System.out.println(positive.setScale(1, RoundingMode.UP));       // 1.3
System.out.println(negative.setScale(1, RoundingMode.UP));       // -1.3

System.out.println(positive.setScale(1, RoundingMode.DOWN));     // 1.2
System.out.println(negative.setScale(1, RoundingMode.DOWN));     // -1.2

System.out.println(positive.setScale(1, RoundingMode.CEILING));  // 1.3
System.out.println(negative.setScale(1, RoundingMode.CEILING));  // -1.2

System.out.println(positive.setScale(1, RoundingMode.FLOOR));    // 1.2
System.out.println(negative.setScale(1, RoundingMode.FLOOR));    // -1.3
~~~

The example shows CEILING and FLOOR are not "round up" and "round down" by absolute magnitude. They are directed along the real number line. With negative numbers, CEILING can produce a smaller absolute value; FLOOR can produce a larger absolute value.

If the application handles refunds, negative balances, accounting adjustments, or variances, both signs of values must be tested.

## 11. HALF_UP, HALF_DOWN, and HALF_EVEN at the Midpoint

When the discarded part equals exactly half a unit of the last retained digit, the three HALF modes give different results.

~~~java
BigDecimal a = new BigDecimal("2.5");
BigDecimal b = new BigDecimal("3.5");
BigDecimal c = new BigDecimal("-2.5");
BigDecimal d = new BigDecimal("-3.5");

System.out.println(a.setScale(0, RoundingMode.HALF_UP));   // 3
System.out.println(a.setScale(0, RoundingMode.HALF_DOWN)); // 2
System.out.println(a.setScale(0, RoundingMode.HALF_EVEN)); // 2

System.out.println(b.setScale(0, RoundingMode.HALF_EVEN)); // 4
System.out.println(c.setScale(0, RoundingMode.HALF_EVEN)); // -2
System.out.println(d.setScale(0, RoundingMode.HALF_EVEN)); // -4
~~~

HALF_EVEN chooses the result whose last retained digit is even. This reduces cumulative bias tendency when there are many tie roundings in a large dataset, but is not automatically the suitable policy for every business domain.

HALF_UP is often easy to explain and used in some display/billing rules; HALF_EVEN may be required by accounting regulations or statistical workflows. Rely on data contracts, industry standards, and applicable regulations instead of choosing a mode out of habit.

## 12. UNNECESSARY to Detect Calculations Requiring Rounding

`RoundingMode.UNNECESSARY` requires the operation not to drop non-zero digits. If the result cannot be represented exactly at the chosen scale/precision, BigDecimal throws ArithmeticException.

~~~java
BigDecimal exact = new BigDecimal("12.340");

System.out.println(exact.setScale(
        2, RoundingMode.UNNECESSARY)); // 12.34

BigDecimal needsRounding = new BigDecimal("12.345");

System.out.println(needsRounding.setScale(
        2, RoundingMode.UNNECESSARY)); // ArithmeticException
~~~

This mode is useful when input data is committed to already having a valid scale or when a processing step must not lose information. It turns the assumption "no rounding needed" into a verifiable condition.

It can be used similarly with division:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");
BigDecimal three = new BigDecimal("3");

BigDecimal exact = one.divide(
        eight, 3, RoundingMode.UNNECESSARY); // 0.125

BigDecimal invalid = one.divide(
        three, 2, RoundingMode.UNNECESSARY); // ArithmeticException
~~~

UNNECESSARY does not mean "skip rounding". It means accept only if no rounding is needed.

## 13. setScale and divide Solve Two Different Steps

`divide()` performs division; `setScale()` adjusts the number of decimal digits of an existing value. The two steps can be combined, but it is necessary to understand what each step does.

~~~java
BigDecimal numerator = new BigDecimal("10");
BigDecimal denominator = new BigDecimal("3");

BigDecimal quotient = numerator.divide(
        denominator, 8, RoundingMode.HALF_EVEN);

BigDecimal amountForDisplay = quotient.setScale(
        2, RoundingMode.HALF_UP);

System.out.println(quotient);          // 3.33333333
System.out.println(amountForDisplay);  // 3.33
~~~

Here, the intermediate division retains 8 decimal digits with HALF_EVEN. Then the result is rounded to two digits for display with HALF_UP. This is only a technical example; real business logic must determine whether two roundings are allowed or rounding should occur directly at a single boundary.

If calling `setScale(newScale)` when decreasing scale must drop non-zero digits, BigDecimal throws ArithmeticException because there is no mode to choose. Use the overload taking RoundingMode when rounding is intentional.

## 14. Choosing Scale by Business Unit

Scale must derive from the meaning of the quantity, not a default number for every BigDecimal.

| Quantity | Question to answer | Example choice |
| --- | --- | --- |
| Posted monetary amount | How many decimal places does the currency unit have? | Scale per currency and accounting rules |
| Unit price | Does unit price need higher precision than payable amount? | May keep more intermediate digits |
| Tax | Round per line or on invoice total? | Per applicable tax rules |
| Discount rate | How many significant digits or decimal places are needed? | Specified per contract |
| Interest rate | Published as percentage or used in interest calculation? | Separate calculation precision and display scale |
| Measurement quantity | What resolution does the measurement unit have? | Per device/process precision |

Do not infer scale from the number of digits currently present in an input. For example, BigDecimal("10.0") and BigDecimal("10.00") have the same numeric value but different scales. If using the divide overload that takes scale from the left operand, the result can differ in decimal digit count.

## 15. Round Per Line or After Summing the Total?

Rounding at different stages can yield different results. Rounding is not distributive and order cannot be arbitrarily swapped.

Example of three lines each having value 0.005, rounded to scale 2 with HALF_UP:

~~~java
BigDecimal line = new BigDecimal("0.005");

BigDecimal roundedLine = line.setScale(
        2, RoundingMode.HALF_UP);

BigDecimal sumOfRoundedLines =
        roundedLine.add(roundedLine).add(roundedLine);

BigDecimal rawTotal = line.add(line).add(line);
BigDecimal roundedTotal = rawTotal.setScale(
        2, RoundingMode.HALF_UP);

System.out.println(sumOfRoundedLines); // 0.03
System.out.println(roundedTotal);      // 0.02
~~~

Two different results:

- Round per line then sum: 0.01 + 0.01 + 0.01 = 0.03.
- Sum exact values then round total: 0.015 becomes 0.02.

No choice is automatically right for every system. The business contract or applicable regulations must specify the rounding point: per line, per tax group, per invoice, or only at posting/payment.

Explicitly recording the rounding point helps the system explain why the total amount differs from the sum of values displayed on each line.

## 16. Distinguishing Calculated Values from Presentation Values

Do not force every intermediate value to display scale immediately after each operation. Necessary precision can be retained during computation and rounded only at defined business boundaries.

For example, a unit price might be stored with multiple digits to multiply by quantity; the final payable total is rounded to the currency's scale. However, if rules require each tax line to be rounded individually, it must be applied per line.

Good design usually separates:

- Input values and valid scale.
- Precision used in intermediate calculations.
- Scale and RoundingMode at each business boundary.
- Rounded values used for ledger posting or presentation.
- Locale-based display strings, separated from BigDecimal values.

Do not use display format as a data source for further calculation. Keep BigDecimal for operations and only convert to String at the presentation layer.
## 17. MathContext in an Operation Chain

MathContext can be passed into BigDecimal operations supporting the corresponding overload, such as add, subtract, multiply, divide, and round. When passing a context, the result is rounded according to the precision and RoundingMode of the context.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext calculationContext = new MathContext(
        12, RoundingMode.HALF_EVEN);

BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("7");

BigDecimal subtotal = unitPrice.multiply(
        quantity, calculationContext);

BigDecimal allocation = subtotal.divide(
        new BigDecimal("6"), calculationContext);

System.out.println(subtotal);
System.out.println(allocation);
~~~

The context limits the number of significant digits at each operation passed the context. If rounding multiple times in a calculation chain, deviations can accumulate. Choose precision sufficient for the value range and required accuracy, then specify the final business rounding point.

BigDecimal operations not taking MathContext usually try to retain exact results per operands. Division specifically may not be representable exactly and throws ArithmeticException without an appropriate scale or context.

## 18. Integral Part and Remainder Do Not Replace Rounding Policies

If the problem needs an integer quotient and remainder, BigDecimal has `divideToIntegralValue()` and `remainder()`. This is arithmetic decomposition, not a way to round a quotient to a number of decimal places.

~~~java
BigDecimal value = new BigDecimal("10");
BigDecimal divisor = new BigDecimal("3");

BigDecimal integralPart = value.divideToIntegralValue(divisor);
BigDecimal remainder = value.remainder(divisor);

System.out.println(integralPart); // 3
System.out.println(remainder);    // 1
~~~

The integral quotient is the integer part of division toward zero; the remainder satisfies the relation original value = integral quotient times divisor plus remainder. For negative numbers, test the sign and business meaning rather than inferring from integer division in another language.

If the goal is to allocate money down to the smallest unit, splitting into integral part and remainder can be a step in the allocation algorithm; a policy is still needed to determine which object receives the remainder so the final total is conserved.

## 19. Constructing BigDecimal Properly from Decimal Data

A rounding policy is only reliable if input values are constructed correctly. For decimal data such as user-entered prices or rates, prefer decimal strings:

~~~java
BigDecimal fromText = new BigDecimal("0.1");
BigDecimal another = new BigDecimal("12.345");

System.out.println(fromText); // 0.1
~~~

Avoid constructing BigDecimal from double literals when the goal is keeping the exact written decimal number:

~~~java
BigDecimal binaryArtifact = new BigDecimal(0.1);
BigDecimal decimalValue = BigDecimal.valueOf(0.1);

System.out.println(binaryArtifact);
System.out.println(decimalValue); // 0.1
~~~

`new BigDecimal(0.1)` converts the exact stored binary double value; that binary value does not represent decimal 0.1 exactly. `BigDecimal.valueOf(double)` uses the canonical decimal representation of double before creating BigDecimal, yet if the initial data is a string or decimal from an external system, using a string still expresses intent most clearly.

Do not use double as a monetary storage layer and hope final rounding will restore all original decimal digits. Once data loses precision at the conversion step, RoundingMode cannot recover that information.

## 20. Handling Zero Denominators and Data Conditions

Every BigDecimal division by zero throws ArithmeticException, even when scale or MathContext has been passed.

~~~java
BigDecimal numerator = new BigDecimal("10");
BigDecimal denominator = BigDecimal.ZERO;

if (denominator.compareTo(BigDecimal.ZERO) == 0) {
    throw new IllegalArgumentException("denominator must not be zero");
}

BigDecimal result = numerator.divide(
        denominator, 2, RoundingMode.HALF_EVEN);
~~~

The example checks beforehand to produce a meaningful business error. If the application chooses to let BigDecimal throw ArithmeticException, ensure the caller distinguishes zero-denominator errors from unfulfillable exact-division requests.

Do not convert a zero denominator into an arbitrary small epsilon. That changes the problem, can create huge values, and hides data errors.

## 21. Avoiding Obsolete int-Based Rounding APIs

When writing new code, use the `RoundingMode` enum instead of legacy integer constants like `BigDecimal.ROUND_HALF_UP` or overloads taking an int rounding mode.

Modern example:

~~~java
BigDecimal result = amount.divide(
        divisor, 2, RoundingMode.HALF_EVEN);
~~~

Int-based constants and overloads are deprecated in modern JDKs. They reduce readability because numeric values do not show the policy name, and make it easy to pick the wrong constant. RoundingMode is a type-safe API available since Java 5 and remains the standard choice.

For this module, examples use RoundingMode and MathContext; deprecated calls are not included in sample code.
## 22. Designing a Division Function with an Explicit Policy

Instead of letting each place in the application choose scale and mode independently, the policy can be encapsulated in a business-named method:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class DecimalPolicy {
    private DecimalPolicy() {
    }

    public static BigDecimal divideForSettlement(
            BigDecimal amount,
            BigDecimal divisor) {

        if (divisor.compareTo(BigDecimal.ZERO) == 0) {
            throw new IllegalArgumentException(
                    "divisor must not be zero");
        }

        return amount.divide(
                divisor, 2, RoundingMode.HALF_EVEN);
    }
}
~~~

This example illustrates grouping scale and mode into a named policy. HALF_EVEN and scale 2 are only illustrative choices; a real system must substitute the approved rules for the corresponding currency, business line, and market.

Do not let callers pass arbitrary RoundingMode everywhere if doing so allows components of the same business process to produce different results. Place the policy at the right boundary, test it, and reuse it.

## 23. Testing Boundary Cases of Rounding

A test suite should include more than a single typical positive value:

| Case group | Suggested values | What to verify |
| --- | --- | --- |
| Finite division | 1 / 8 | Exact result requiring no rounding |
| Infinite division | 1 / 3 | Exact divide throws ArithmeticException |
| Midpoint | 2.5, 3.5 | HALF_UP, HALF_DOWN, and HALF_EVEN |
| Negative numbers | -2.5, -3.5, -1.21 | Direction relative to zero vs. number line |
| Value already at scale | 12.340 → scale 2 | UNNECESSARY accepts |
| Non-zero digits must be dropped | 12.345 → scale 2 | UNNECESSARY throws exception |
| Zero denominator | 10 / 0 | Data condition handling |
| Different input scales | 10.0 and 10.00 | Does not accidentally depend on left operand's scale |
| Line/total rounding | Multiple lines of 0.005 | Verify exact rounding point |
| Very large/small values | Numbers with many digits | Sufficient precision and no primitive overflow |

Both numeric value and scale can be checked when scale is part of the contract. `compareTo()` compares numeric value, whereas `equals()` compares both value and scale; for example, 1.0 and 1.00 have compareTo equal to 0, yet equals returns false.

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
~~~

If tests require exactly two decimal places, check scale or compare against an expected BigDecimal with the right scale. Do not only check compareTo equal to 0 and overlook digit count formatting.

## 24. Common Mistakes When Dividing and Rounding

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Calling divide(divisor) with infinite quotient | ArithmeticException | Choose scale and RoundingMode or MathContext |
| Using scale like precision | Keeps wrong number of desired digits | Distinguish decimal places from significant digits |
| Using divide(divisor, mode) forgetting scale comes from left operand | Result depends on input scale | Pass explicit scale when policy requires |
| Treating UP as CEILING | Wrong for negative numbers | UP is away from zero, CEILING is toward positive infinity |
| Treating DOWN as FLOOR | Wrong for negative numbers | DOWN is toward zero, FLOOR is toward negative infinity |
| Using HALF_UP for every business process | Does not follow exact rounding contract | Choose mode per regulations and policy |
| Rounding every step unintentionally | Cumulative deviation | Define rounding boundaries |
| Using UNNECESSARY as an error-ignoring mode | ArithmeticException when rounding is needed | Only use when result must be represented exactly |
| Constructing BigDecimal from double for decimal data | Carries binary representation | Use String or exact decimal source |
| Passing money through double | Loss of precision | Maintain BigDecimal throughout |
| Using deprecated int rounding APIs | Hard-to-read and legacy code | Use RoundingMode |
| Not checking zero denominator | Hard-to-classify calculation error | Validate and report clear business error |
| Testing only positive numbers | Misses negative rounding direction | Test both signs and tie cases |

## 25. Practice Exercises

A service allocates 100 cost units across three groups in equal proportions. The system stores monetary amounts with two decimal places. Another group requires computing a ratio with six significant digits.

**Questions:**

1. Why can divide without passing scale or MathContext fail for 100 divided by 3?
2. Write a division giving a result with two decimal places using HALF_EVEN.
3. Write a division using MathContext with precision 6.
4. Which different quantities do the two rounding methods above control?
5. If three lines of 0.005 are rounded individually with HALF_UP and then summed, what is the result?
6. If the three lines are summed first and then rounded to scale 2 with HALF_UP, what is the result?
7. Why do UP and CEILING differ for -1.21?
8. Where does HALF_EVEN round -2.5 and -3.5 when scale is 0?
9. When is UNNECESSARY useful?
10. Why is new BigDecimal(0.1) not a good initialization for decimal values entered by users?
11. Why can divide(divisor, mode) produce different scales when the left operand is 10.0 versus 10.00?
12. Which policy must be determined before deciding to round tax per line or on the total?

### Guided Answers

1. 100/3 has an infinite decimal expansion, so exact divide cannot return a finite BigDecimal.
2. Use divide(new BigDecimal("3"), 2, RoundingMode.HALF_EVEN).
3. Use divide(new BigDecimal("3"), new MathContext(6, RoundingMode.HALF_EVEN)).
4. Scale specifies digits after the decimal point; MathContext specifies significant digits.
5. Each line 0.005 becomes 0.01; total is 0.03.
6. Exact total 0.015 is rounded to 0.02.
7. UP moves away from zero so -1.21 becomes -1.3; CEILING points toward positive infinity so it becomes -1.2 at scale 1.
8. -2.5 becomes -2; -3.5 becomes -4.
9. When needing to verify the calculation does not drop non-zero digits.
10. The constructor receives the stored binary double value, not the ideal decimal string the user entered.
11. That overload takes the result scale from the left operand.
12. Rely on the business contract, tax/accounting regulations, and the defined rounding point.

## 26. Checklist for Building a Rounding Policy

Before implementing division, confirm:

1. **Exactness:** must the result be strictly exact?
2. **Division:** can the quotient be an infinite decimal?
3. **Scale:** how many decimal places does business logic require?
4. **Precision:** or how many significant digits are needed?
5. **Rounding mode:** which mode is required by contract or regulation?
6. **Negative values:** have refunds, negative amounts, and adjustments been checked?
7. **Tie cases:** have exact midpoint values between two results been tested?
8. **Rounding stage:** round per line, per group, or final total?
9. **Intermediate values:** is sufficient precision kept in intermediate steps?
10. **Input:** is BigDecimal constructed from a string/exact decimal source?
11. **Zero divisor:** is a zero denominator handled explicitly?
12. **UNNECESSARY:** is there any step where rounding must be strictly forbidden?
13. **Scale contract:** is scale checked if the number of decimal digits is part of the contract?
14. **Legacy API:** does new code use RoundingMode instead of int rounding constants?
15. **Auditability:** can you explain why a value was rounded that way?

`BigDecimal.divide()` requires an exact result if no policy is specified; quotients with infinite decimal expansions will cause ArithmeticException. When business logic allows rounding, explicitly choose scale with RoundingMode or precision with MathContext. Distinguish rounding directions for negative numbers, determine rounding points in the calculation chain, and keep accurate BigDecimal data from input to posting. This remains a practical foundation when handling decimal numbers in modern Java.
