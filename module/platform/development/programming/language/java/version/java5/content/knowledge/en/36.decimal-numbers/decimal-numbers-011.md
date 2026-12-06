# MathContext.UNLIMITED, DECIMAL32, DECIMAL64, and DECIMAL128

## 1. MathContext Controls the Precision of BigDecimal Operations

`BigDecimal` represents decimal numbers with arbitrary precision. When calculating, an application may need to limit the number of significant digits and specify the rounding rule. `MathContext` serves as the configuration for that purpose.

A MathContext consists of two pieces of information:

- **precision:** maximum number of significant digits in the result.
- **roundingMode:** rounding rule when the result has more significant digits than precision permits.

Java provides four built-in contexts:

- `MathContext.UNLIMITED`: precision equal to 0, operations do not round by precision.
- `MathContext.DECIMAL32`: 7 significant digits, `RoundingMode.HALF_EVEN`.
- `MathContext.DECIMAL64`: 16 significant digits, `RoundingMode.HALF_EVEN`.
- `MathContext.DECIMAL128`: 34 significant digits, `RoundingMode.HALF_EVEN`.

This lesson belongs to the **Decimal Numbers** chapter of module **JAVA_VERSION_JAVA5**. The content focuses on how to choose a context, distinguish precision from scale, behavior of exact and infinite division, passing MathContext into BigDecimal operations, rounding timing, and limitations to understand when using the DECIMAL32/64/128 names in modern Java.

## 2. Precision Is Significant Digits, Not Digits After the Decimal Point

MathContext precision is the maximum number of significant digits. It does not specify how many digits appear after the decimal point.

Example with precision equal to 3:

~~~java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

System.out.println(new BigDecimal("12345.6789").round(mc));
System.out.println(new BigDecimal("0.00123456").round(mc));
~~~

Result:

~~~text
1.23E+4
0.00123
~~~

In the first number, the three significant digits are 1, 2, 3; in the second number, leading zeros before the first non-zero digit are not counted as significant digits.

Precision limits the number of significant digits of the result. It can cause BigDecimal to represent the result in scientific notation when printed with `toString()`, yet the numeric value is still preserved per BigDecimal rules.

Do not understand `new MathContext(2, ...)` as "keep two digits after the decimal point". To limit the number of decimal digits, use `setScale(2, roundingMode)`.

## 3. Distinguishing Precision and Scale of BigDecimal

`BigDecimal` stores values by unscaled value and scale. The value can be visualized as:

\[
value = unscaledValue \times 10^{-scale}
\]

Example:

~~~java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.precision()); // 7
System.out.println(amount.scale());     // 4
~~~

`123.4500` has seven digits in the unscaled value and four digits to the right of the decimal point.

The two concepts have different purposes:

| Property | Meaning | Example |
|---|---|---|
| Precision | Number of digits in unscaled value, used to limit significant digits when applying MathContext | `123.4500` has precision 7 |
| Scale | Number of decimal digits per BigDecimal representation | `123.4500` has scale 4 |
| `setScale(2, ...)` | Round/adjust the number of digits after the decimal point | `123.45` |
| `round(MathContext)` | Round by number of significant digits | Precision 3 can produce `1.23E+2` |

Scale can be negative. For example, the result `1.23E+4` has value 12300 and a negative scale. Therefore do not use scale as a count of significant digits.

A BigDecimal can represent the same numeric value with multiple different scales, such as `2.0` and `2.00`. `compareTo()` treats them as equal in value, whereas `equals()` distinguishes scale. MathContext does not change this comparison rule.

## 4. MathContext.UNLIMITED: Unlimited Precision

`MathContext.UNLIMITED` has precision equal to 0. This means the operation does not round the result by significant digit count.

~~~java
BigDecimal a = new BigDecimal("1.25");
BigDecimal b = new BigDecimal("2.75");

BigDecimal sum = a.add(b, MathContext.UNLIMITED);
BigDecimal product = a.multiply(b, MathContext.UNLIMITED);

System.out.println(sum);     // 4.00
System.out.println(product); // 3.4375
~~~

For addition and multiplication with finite decimal results, BigDecimal can preserve exact results.

`MathContext.UNLIMITED` has rounding mode `HALF_UP` in the constant's configuration, yet the rounding mode is not used when precision equals 0 because there is no precision limit for rounding.

### Division Is a Case Requiring Attention

Not every decimal division has a finite representation. Example:

- `1 / 2 = 0.5` has a finite decimal representation.
- `1 / 8 = 0.125` has a finite decimal representation.
- `1 / 3 = 0.3333...` has infinite decimal digits.

With the unlimited context:

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal eight = new BigDecimal("8");

System.out.println(
    one.divide(eight, MathContext.UNLIMITED)
); // 0.125
~~~

However, division `1 / 3` cannot return an exact finite BigDecimal:

~~~java
BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    MathContext.UNLIMITED
); // ArithmeticException
~~~

This is correct behavior: unlimited precision requires an exact result, whereas `1/3` has no finite decimal representation. When a controlled approximate result is needed, choose a finite precision context or the divide overload with scale and rounding mode.

## 5. DECIMAL32, DECIMAL64, and DECIMAL128

The three built-in contexts correspond to common decimal precision levels:

| Context | Precision | Rounding mode |
|---|---:|---|
| `MathContext.DECIMAL32` | 7 significant digits | `HALF_EVEN` |
| `MathContext.DECIMAL64` | 16 significant digits | `HALF_EVEN` |
| `MathContext.DECIMAL128` | 34 significant digits | `HALF_EVEN` |

Example of division `1 / 3`:

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

System.out.println(one.divide(three, MathContext.DECIMAL32));
System.out.println(one.divide(three, MathContext.DECIMAL64));
System.out.println(one.divide(three, MathContext.DECIMAL128));
~~~

The results respectively have 7, 16, and 34 significant digits:

~~~text
0.3333333
0.3333333333333333
0.3333333333333333333333333333333333
~~~

A context with higher precision preserves more digits in the operation. That does not mean the result is automatically "more correct" by business logic; the application still needs to choose precision and rounding fitting permissible error, measurement units, and domain rules.

## 6. The Names DECIMAL32/64/128 Do Not Turn BigDecimal into an IEEE Decimal Type

The names DECIMAL32, DECIMAL64, and DECIMAL128 correspond to precision levels and rounding modes in IEEE 754 decimal number formats. However, the constants in `MathContext` are only precision and rounding configurations for BigDecimal operations.

They do not turn `BigDecimal` into a decimal32, decimal64, or decimal128 storage type with corresponding exponent limits and bit encoding.

Distinguish:

| Component | Role |
|---|---|
| `MathContext.DECIMAL32` | Limits BigDecimal operations to 7 significant digits, `HALF_EVEN` |
| `MathContext.DECIMAL64` | Limits BigDecimal operations to 16 significant digits, `HALF_EVEN` |
| `MathContext.DECIMAL128` | Limits BigDecimal operations to 34 significant digits, `HALF_EVEN` |
| `BigDecimal` | Represents decimal numbers with flexible precision/scale |
| IEEE 754 decimal floating-point format | Number format with its own representation rules and value range |

Do not use these contexts to assume BigDecimal has the same exponent limits, value range, or bit storage as decimal floating-point hardware/formats.

## 7. How Does RoundingMode.HALF_EVEN Work?

The DECIMAL32/64/128 contexts use `RoundingMode.HALF_EVEN`. When a value lies exactly halfway between two roundable results, HALF_EVEN chooses the result whose last retained digit is even.

Example with one-digit precision:

~~~java
MathContext mc = new MathContext(1, RoundingMode.HALF_EVEN);

System.out.println(new BigDecimal("2.5").round(mc)); // 2
System.out.println(new BigDecimal("3.5").round(mc)); // 4
~~~

`2.5` lies between 2 and 3; 2 is chosen because the last retained digit is even. `3.5` lies between 3 and 4; 4 is chosen.

Compare with `HALF_UP`:

~~~java
MathContext halfUp = new MathContext(1, RoundingMode.HALF_UP);

System.out.println(new BigDecimal("2.5").round(halfUp)); // 3
System.out.println(new BigDecimal("3.5").round(halfUp)); // 4
~~~

HALF_UP rounds exact midpoint cases in the direction of increasing absolute magnitude. HALF_EVEN helps reduce cumulative bias in some calculation chains, yet is not a mandatory rule for every financial business process.

Choose the rounding mode according to business contract, accounting regulations, measurement standards, or protocols. Do not assume HALF_EVEN is always suitable just because DECIMAL32/64/128 use it.

## 8. Creating a Custom MathContext

Besides built-in constants, a context can be created with custom precision and rounding mode:

~~~java
MathContext calculationContext =
    new MathContext(20, RoundingMode.HALF_EVEN);

MathContext displayContext =
    new MathContext(8, RoundingMode.HALF_UP);
~~~

The constructor takes precision and rounding mode. Precision must be non-negative; precision equal to 0 is equivalent to unlimited precision. Rounding mode must not be null.

Configuration can be read back:

~~~java
System.out.println(calculationContext.getPrecision());    // 20
System.out.println(calculationContext.getRoundingMode()); // HALF_EVEN
~~~

`MathContext` is immutable. After creation, configuration does not change; one instance can be reused for many calculations and shared across threads.

Name contexts by purpose such as `calculationContext`, `reportContext`, or `measurementContext`, rather than creating anonymous contexts scattered throughout the code. That clarifies the precision and rounding rules the domain is applying.

## 9. Passing MathContext into BigDecimal Operations

Many BigDecimal operations have overloads taking MathContext. The passed context determines the precision and rounding of the result:

~~~java
MathContext mc = MathContext.DECIMAL64;

BigDecimal price = new BigDecimal("19.995");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = price.multiply(quantity, mc);

System.out.println(total);
~~~

Operation groups commonly having overloads taking context include:

- `add` and `subtract`.
- `multiply`.
- `divide`.
- `pow` with conditions per the method contract.
- `round(MathContext)` to round an existing BigDecimal.

There is no global context automatically applied to all BigDecimal operations. If an operation should be rounded by a context, pass the context into the corresponding overload.

BigDecimal objects are immutable. The operation returns a new BigDecimal; it does not modify the original operands.

## 10. Rounding When Constructing BigDecimal or Calling round()

Context can be applied right when creating BigDecimal from a string:

~~~java
MathContext mc = new MathContext(5, RoundingMode.HALF_UP);

BigDecimal exact = new BigDecimal("12345.6789");
BigDecimal roundedAtCreation =
    new BigDecimal("12345.6789", mc);

System.out.println(exact);             // 12345.6789
System.out.println(roundedAtCreation); // 12346
~~~

The constructor with MathContext rounds the created value according to the context. The constructor without context preserves the decimal value written in the string.

An existing value can also be rounded:

~~~java
BigDecimal exact = new BigDecimal("12345.6789");

BigDecimal rounded = exact.round(
    new MathContext(5, RoundingMode.HALF_UP)
);

System.out.println(rounded); // 12346
~~~

Clearly decide the rounding point. If input data must be preserved for calculation or audit, construct the exact BigDecimal first and apply context at the appropriate calculation step.

## 11. MathContext and setScale Solve Two Different Needs

MathContext limits significant digits; `setScale` adjusts the number of digits after the decimal point.

~~~java
BigDecimal value = new BigDecimal("123.456789");

BigDecimal significant = value.round(
    new MathContext(4, RoundingMode.HALF_UP)
);

BigDecimal twoDecimals = value.setScale(
    2,
    RoundingMode.HALF_UP
);

System.out.println(significant); // 123.5
System.out.println(twoDecimals); // 123.46
~~~

For the number `123.456789`:

- Precision 4 keeps four significant digits: `123.5`.
- Scale 2 keeps two digits after the decimal point: `123.46`.

For a very small number like `0.00123456`, precision 3 gives `0.00123`, while scale 3 gives `0.001`.

Do not replace `setScale(2, ...)` with `MathContext(2, ...)` when business logic requires monetary amounts to have exactly two decimal places. The two operations have different goals.

## 12. Choosing a Context for Division

Division is where context shows up most clearly:

~~~java
BigDecimal numerator = new BigDecimal("10");
BigDecimal denominator = new BigDecimal("3");

BigDecimal quotient32 =
    numerator.divide(denominator, MathContext.DECIMAL32);

BigDecimal quotient128 =
    numerator.divide(denominator, MathContext.DECIMAL128);
~~~

`DECIMAL32` gives 7 significant digits; `DECIMAL128` gives 34 significant digits. Both return finite results at the chosen precision.

If a specific number of digits after the decimal point is needed, use the overload taking scale and rounding mode:

~~~java
BigDecimal quotient = numerator.divide(
    denominator,
    4,
    RoundingMode.HALF_UP
);

System.out.println(quotient); // 3.3333
~~~

Use MathContext when limiting significant digits is the primary requirement. Use scale when a fixed number of digits after the decimal point is needed, such as currency formatting or a data field with a specified scale.

## 13. Choosing UNLIMITED or Finite Precision?

| Need | Usually appropriate choice |
|---|---|
| Keep addition/multiplication exact when result is finite | `UNLIMITED` or operations without passing context |
| Compute ratios with infinite decimal expansion | Finite context like `DECIMAL64`, `DECIMAL128`, or domain context |
| Scientific calculations needing error/length bounds | Precision context chosen per permissible error |
| Keep many intermediate digits then round at the end | Compute exactly when possible, round at business boundary |
| Display money with two decimal places | `setScale(2, roundingMode)` |
| Emulate 7/16/34 significant digit precision | `DECIMAL32`, `DECIMAL64`, `DECIMAL128` |

There is no single best context for every problem. High precision reduces rounding error but increases result size and processing cost. Low precision may fit a defined data contract or measurement model.

Document the rationale for choosing precision and rounding mode in domain documentation, especially when results are stored, sent to other systems, or used for decision-making.

## 14. Do Not Construct BigDecimal from double if Input Decimal Must Be Preserved

MathContext controls operation results; it cannot fix deviations already introduced when creating input values from binary floating point.

~~~java
BigDecimal a = new BigDecimal(0.1);
BigDecimal b = new BigDecimal("0.1");
BigDecimal c = BigDecimal.valueOf(0.1);

System.out.println(a);
System.out.println(b);
System.out.println(c);
~~~

`new BigDecimal(0.1)` converts the exact binary double value to BigDecimal, so it can produce many unexpected digits. The String constructor preserves the written decimal value. `BigDecimal.valueOf(double)` uses the canonical string representation of double and is usually better than the direct double constructor, yet if the input is originally a decimal string, construct directly from that string.

Do not use DECIMAL128 expecting it to turn an already skewed double input back into the original decimal number. Choose the accurate input data type first, then choose MathContext for calculations.

## 15. RoundingMode.UNNECESSARY to Detect Required Rounding

`RoundingMode.UNNECESSARY` requires the operation not to round. If the result needs to drop digits or round to fit precision, Java throws `ArithmeticException`.

~~~java
MathContext exactThreeDigits =
    new MathContext(3, RoundingMode.UNNECESSARY);

System.out.println(
    new BigDecimal("123").round(exactThreeDigits)
); // 123

System.out.println(
    new BigDecimal("1234").round(exactThreeDigits)
); // ArithmeticException
~~~

This mode is useful when the domain requires data to fit precision without loss of information. For example, a storage field with fixed precision can reject values exceeding the limit instead of rounding automatically.

Do not use UNNECESSARY if business logic accepts rounding. In that case, choose an allowed rounding mode.

## 16. Rounding Step by Step Can Change the Final Result

If passing context into every operation, intermediate results are rounded right at that step. Multiple roundings can produce a different result than keeping higher precision and rounding once at the end.

Example:

~~~java
MathContext shortContext =
    new MathContext(3, RoundingMode.HALF_UP);

BigDecimal first = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    shortContext
);

BigDecimal afterEachStep = first.multiply(
    new BigDecimal("3"),
    shortContext
);

BigDecimal morePrecision = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    MathContext.DECIMAL128
).multiply(
    new BigDecimal("3"),
    MathContext.DECIMAL128
);

System.out.println(afterEachStep);
System.out.println(morePrecision);
~~~

The intermediate result at precision 3 is `0.333`; multiplying back by 3 cannot restore the exact value 1. The DECIMAL128 context keeps more digits, yet is still finite precision.

In a calculation workflow, determine the rounding point per domain. Sufficiently large precision can be retained in intermediate steps and rounded only when posting, generating reports, or returning results per contract.

Do not delay rounding indefinitely in a mechanical way: precision needs justification from maximum error and the application's data bounds.

## 17. Properties and Comparing MathContext

Context configuration can be inspected with getters:

~~~java
MathContext mc = MathContext.DECIMAL128;

System.out.println(mc.getPrecision());    // 34
System.out.println(mc.getRoundingMode()); // HALF_EVEN
~~~

Two MathContexts are equal when their precision and rounding mode are equal:

~~~java
MathContext a = new MathContext(10, RoundingMode.HALF_EVEN);
MathContext b = new MathContext(10, RoundingMode.HALF_EVEN);

System.out.println(a.equals(b)); // true
~~~

`MathContext` is immutable so it can be used as shared configuration. Avoid recreating the same context in multiple places if the domain already has a clear precision policy.

Do not confuse two contexts being equal with two BigDecimal results being equal by `equals()`. Context is operation configuration; BigDecimal also has its own value and scale.

## 18. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking precision is digits after the decimal point | Rounding with the wrong goal | Use `setScale` for decimal places |
| Using UNLIMITED for `1 / 3` | `ArithmeticException` because result has no finite expansion | Choose finite precision or scale/rounding |
| Thinking DECIMAL128 is a BigDecimal with a 34-digit storage limit | Misunderstanding data model and value range | It is an operation rounding context |
| Thinking HALF_EVEN is always the business rule | Result may not fit financial policy | Choose rounding mode per domain |
| Constructing BigDecimal from double before applying context | Input skew still exists | Use String or `BigDecimal.valueOf` appropriately |
| Rounding every operation unintentionally | Cumulative error | Determine rounding boundaries |
| Using a 2-digit context to keep 2 decimal places | Result may lose desired fractional part | Distinguish precision and scale |
| Thinking MathContext applies globally automatically | Some operations are not rounded as intended | Pass context to the needed overloads |
| Using UNNECESSARY when data needs rounding | `ArithmeticException` | Choose an allowed rounding mode |
| Ignoring scale when comparing BigDecimals | `equals` and `compareTo` give different results | Choose comparison operation by goal |

## 19. Practical Example: Computing Ratios and Rounding Money at the Display Step

The following example uses high precision for division, then specifies display scale separately:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

public final class DecimalContextExample {

    public static void main(String[] args) {
        MathContext calculation = MathContext.DECIMAL128;

        BigDecimal numerator = new BigDecimal("10");
        BigDecimal denominator = new BigDecimal("3");

        BigDecimal ratio = numerator.divide(
            denominator,
            calculation
        );

        BigDecimal displayRatio = ratio.setScale(
            4,
            RoundingMode.HALF_UP
        );

        BigDecimal unitPrice = new BigDecimal("19.995");
        BigDecimal quantity = new BigDecimal("3");

        BigDecimal total = unitPrice.multiply(
            quantity,
            MathContext.DECIMAL64
        );

        BigDecimal currencyTotal = total.setScale(
            2,
            RoundingMode.HALF_UP
        );

        System.out.println("ratio=" + displayRatio);
        System.out.println("total=" + currencyTotal);
    }
}
~~~

Output:

~~~text
ratio=3.3333
total=59.99
~~~

The example separates two decisions:

- DECIMAL128 keeps high precision for ratio calculation.
- `setScale(4, HALF_UP)` formats the ratio with four digits after the decimal point.
- DECIMAL64 sets precision for multiplying price by quantity.
- `setScale(2, HALF_UP)` produces a display monetary amount with two decimal places.

In real financial systems, rounding mode and timing must follow business rules, currency, smallest unit, and contracts with the accounting system. This example illustrates BigDecimal techniques, not a replacement for that policy.

## 20. Self-Check Exercises

### Exercise 1 — Precision of DECIMAL32

How many significant digits does `MathContext.DECIMAL32` limit to, and which rounding mode does it use?

**Answer:** 7 significant digits, `HALF_EVEN`.

### Exercise 2 — Precision of DECIMAL64 and DECIMAL128

What precision do these two contexts have?

**Answer:** DECIMAL64 has 16 significant digits; DECIMAL128 has 34 significant digits. Both use `HALF_EVEN`.

### Exercise 3 — UNLIMITED

Why does `BigDecimal.ONE.divide(new BigDecimal("3"), MathContext.UNLIMITED)` throw ArithmeticException?

**Answer:** Because 1/3 has an infinite decimal expansion; unlimited precision requires an exact result and cannot be represented by a finite BigDecimal.

### Exercise 4 — Precision and Scale

Is precision 3 equivalent to keeping three digits after the decimal point?

**Answer:** No. Precision is significant digits; scale relates to digits after the decimal point.

### Exercise 5 — HALF_EVEN

With precision 1, what does `2.5` round to using HALF_EVEN?

**Answer:** 2, because at the midpoint, the last retained digit is even.

### Exercise 6 — Custom Context

How do you create a context with 12 significant digits and rounding mode HALF_UP?

**Answer:** `new MathContext(12, RoundingMode.HALF_UP)`.

### Exercise 7 — Rounding by Scale

To have a result with exactly two digits after the decimal point, should MathContext precision 2 or `setScale(2, ...)` be used?

**Answer:** Use `setScale(2, roundingMode)`.

### Exercise 8 — BigDecimal from double

Why does using MathContext after creating `new BigDecimal(0.1)` not reliably restore the original decimal value `0.1`?

**Answer:** The constructor already received the binary double value and converted that representation to BigDecimal. Context only controls rounding of the result; it does not restore the original decimal string.

## 21. Takeaways When Applying in Modern Java

**MathContext controls the number of significant digits and rounding rules of BigDecimal operations.** UNLIMITED has precision 0, does not round by precision, and only works when the result has a finite decimal representation; divisions like 1/3 will throw ArithmeticException. DECIMAL32, DECIMAL64, and DECIMAL128 use 7, 16, and 34 significant digits respectively with HALF_EVEN.

Precision differs from scale: use MathContext when needing to limit significant digits; use `setScale` when needing a fixed number of digits after the decimal point. Pass context explicitly into operations requiring control, determine rounding points per domain, and construct BigDecimal from decimal strings when input must be kept exact. The DECIMAL contexts describe precision/rounding policies for BigDecimal, not turning it into an IEEE decimal storage type with separate exponent limits.
