# MathContext and Precision-Bounded Arithmetic

## 1. Context and Objectives

`BigDecimal` represents decimal numbers with arbitrary precision. In many calculations, we do not want to retain all digits of intermediate results, but instead need to limit the number of significant digits and specify the rounding rule. Java provides `MathContext` to describe these two policies:

- `precision`: the number of significant digits to retain.
- `roundingMode`: the rule for selecting a result when digits must be discarded.

`MathContext` was introduced in Java 5 along with the platform's modern decimal APIs and remains a core tool when computing with `BigDecimal`. It is passed directly into operations such as `add`, `subtract`, `multiply`, `divide`, `pow`, and `round`; the context is not a global JVM configuration.

The key point is that `MathContext` precision counts significant digits, not the number of digits after the decimal point. When a fixed number of fractional digits is needed for currency or formatting, that is a scale and `setScale` problem, which has its own rules.

After this lesson, you will be able to:

- Distinguish `BigDecimal` precision from scale.
- Create a `MathContext` with precision and `RoundingMode`.
- Predict rounding results by significant digits.
- Choose between exact operations and operations with a context.
- Handle repeating division and the `UNLIMITED` context.
- Distinguish `MathContext` from `setScale` in monetary calculations.
- Design rounding points and test decimal results.

## 2. MathContext Consists of Precision and Rounding Mode

Example of creating a context with four significant digits, rounding with HALF_EVEN:

~~~java
import java.math.MathContext;
import java.math.RoundingMode;

MathContext context =
        new MathContext(4, RoundingMode.HALF_EVEN);
~~~

The two properties can be read via:

~~~java
int precision = context.getPrecision();
RoundingMode mode = context.getRoundingMode();
~~~

`MathContext` is an immutable object. To change precision or rounding mode, create another context and pass it to the next operation.

### 2.1. Precision Is the Number of Significant Digits

With precision equal to 4, the result retains at most four significant digits:

| Input value | Precision 4 | Explanation |
| --- | --- | --- |
| `12345.678` | `1.235E+4` | Four significant digits: 1, 2, 3, 5. |
| `0.001234567` | `0.001235` | Leading zeros before the first non-zero digit do not count as significant digits. |
| `98.7654` | `98.77` | Four significant digits. |
| `12.3` | `12.3` | Only has three significant digits, so no digits need to be discarded. |

Precision does not mean "keep four digits after the decimal point". For example, `12345.678` is rounded to the tens place when keeping four significant digits, whereas `0.001234567` is rounded at a different decimal position.

### 2.2. Precision Differs from Scale

For `BigDecimal`, this can be understood as:

- **Precision:** the number of significant digits in the number representation.
- **Scale:** the number of digits to the right of the decimal point in the current representation.

Example:

~~~java
BigDecimal amount = new BigDecimal("123.4500");

System.out.println(amount.precision()); // 7
System.out.println(amount.scale());     // 4
~~~

`MathContext(3, ...)` limits the number of significant digits when performing an operation. `setScale(2, ...)` requires the result to have a scale of 2, i.e., two digits after the decimal point. The two operations solve two different requirements.

## 3. Applying MathContext to BigDecimal

Operations have overloads that accept `MathContext`. Example:

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal a = new BigDecimal("12.345");
BigDecimal b = new BigDecimal("6.789");

BigDecimal sum = a.add(b, mc);
BigDecimal difference = a.subtract(b, mc);
BigDecimal product = a.multiply(b, mc);
BigDecimal quotient = a.divide(b, mc);
~~~

When a context is provided, the result is rounded according to the configured precision and rounding mode. The input `BigDecimal` objects are not modified; the operation returns a new object.

### 3.1. Rounding an Existing BigDecimal

`round(MathContext)` can be used when a value already exists and you want to limit significant digits:

~~~java
BigDecimal raw = new BigDecimal("12345.678");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal rounded = raw.round(mc);
System.out.println(rounded); // 1.235E+4
~~~

`round` does not modify the `raw` object. If the result needs to be kept, the return value must be assigned to a variable.

### 3.2. Rounding Directly in a Calculation

Pass the context directly into the operation:

~~~java
MathContext mc = new MathContext(4, RoundingMode.HALF_EVEN);

BigDecimal left = new BigDecimal("12.345");
BigDecimal right = new BigDecimal("6.789");

BigDecimal result = left.multiply(right, mc);
System.out.println(result); // 83.81
~~~

The exact product is `83.810205`; the context keeps four significant digits and returns `83.81`.

## 4. Rounding Modes and How to Choose

`RoundingMode` is an enum specifying how to handle discarded digits. Current values:

| RoundingMode | Rule |
| --- | --- |
| `UP` | Round away from 0; discarding non-zero digits increases the absolute value of the result. |
| `DOWN` | Truncate toward 0; does not increase the absolute value. |
| `CEILING` | Round toward positive infinity. |
| `FLOOR` | Round toward negative infinity. |
| `HALF_UP` | Nearest; ties round away from 0. |
| `HALF_DOWN` | Nearest; ties round toward 0. |
| `HALF_EVEN` | Nearest; ties choose the result whose last digit is even. |
| `UNNECESSARY` | Require no rounding; if non-zero digits must be discarded, throw `ArithmeticException`. |

Examples of exact tie cases at scale 0:

| Input | HALF_UP | HALF_DOWN | HALF_EVEN |
| --- | ---: | ---: | ---: |
| `2.5` | `3` | `2` | `2` |
| `3.5` | `4` | `3` | `4` |
| `-2.5` | `-3` | `-2` | `-2` |
| `-3.5` | `-4` | `-3` | `-4` |

`HALF_EVEN` reduces cumulative bias when many rounding operations have a suitable distribution, but it is not automatically the right rule for every business domain. Accounting, tax, contract, or payment system policies may require `HALF_UP` or another rule. Take the rule from the business requirement and apply it consistently.

### 4.1. Verifying with a Java Example

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("2.5");

BigDecimal halfUp = value.round(
        new MathContext(1, RoundingMode.HALF_UP));
BigDecimal halfEven = value.round(
        new MathContext(1, RoundingMode.HALF_EVEN));
~~~

In this example precision equal to 1 keeps one significant digit. For the value `2.5`, HALF_UP gives `3` and HALF_EVEN gives `2`.

### 4.2. UNNECESSARY to Detect Required Rounding

`UNNECESSARY` is useful when data must be exact at the declared precision:

~~~java
MathContext exactThreeDigits =
        new MathContext(3, RoundingMode.UNNECESSARY);

BigDecimal accepted =
        new BigDecimal("12.3").round(exactThreeDigits);

BigDecimal rejected =
        new BigDecimal("12.345").round(exactThreeDigits);
// Ném ArithmeticException vì phải bỏ chữ số khác 0.
~~~

This is a way to turn an assumption about precision into an executable check. Do not catch and ignore `ArithmeticException`; if precision is insufficient, explicitly decide whether to increase precision, reject the input, or report a business error.

## 5. Built-in Contexts

Java provides the following `MathContext` constants:

| Context | Precision | Rounding mode |
| --- | ---: | --- |
| `MathContext.UNLIMITED` | 0 (unlimited) | `HALF_UP` |
| `MathContext.DECIMAL32` | 7 | `HALF_EVEN` |
| `MathContext.DECIMAL64` | 16 | `HALF_EVEN` |
| `MathContext.DECIMAL128` | 34 | `HALF_EVEN` |

`DECIMAL32`, `DECIMAL64`, and `DECIMAL128` are named after the decimal formats in IEEE 754 and provide the corresponding precision/rounding. `BigDecimal` remains an arbitrary-precision decimal type; using these contexts does not turn it into a fixed-range and fixed-representation decimal floating-point type.

Example:

~~~java
BigDecimal value = new BigDecimal("1").divide(
        new BigDecimal("7"),
        MathContext.DECIMAL32);

System.out.println(value); // khoảng 0.1428571
~~~

Built-in contexts are convenient when a computational contract requires a defined number of significant digits. For custom business logic, create a `MathContext` with a specifically defined precision and rounding mode.

## 6. Division: Exact or Rounded?

Division is where `MathContext` is especially useful. Some quotients have a finite decimal representation, such as 1/8 = 0.125. Others have an infinite repeating cycle, such as 1/3 = 0.3333...

### 6.1. Dividing Without Passing a Context Requires an Exact Result

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal eight = new BigDecimal("8");
BigDecimal exact = one.divide(eight); // 0.125
~~~

If the result has no finite decimal representation, the `divide(divisor)` overload throws `ArithmeticException` because it cannot return an exact result:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(three);
// Ném ArithmeticException: decimal expansion không kết thúc.
~~~

### 6.2. Dividing with a Context to Limit Precision

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");
MathContext mc = new MathContext(6, RoundingMode.HALF_UP);

BigDecimal result = one.divide(three, mc);
System.out.println(result); // 0.333333
~~~

The context allows repeating division to produce an approximate result with six significant digits. The precision and rounding method are explicitly declared in the code.

### 6.3. UNLIMITED Does Not Solve Repeating Division

`MathContext.UNLIMITED` has precision 0, meaning an exact operation is requested. It does not automatically choose infinite fractional digits to represent 1/3. Therefore, repeating division without a finite decimal result still throws `ArithmeticException`.

If a finite result is needed, choose precision or scale and a rounding mode according to the business requirement:

- Use `divide(divisor, MathContext)` when limiting by significant digits.
- Use `divide(divisor, scale, roundingMode)` when a fixed number of digits after the decimal point is needed.

Do not confuse these two overloads: one limits significant digits, while the other limits scale.

## 7. MathContext Differs from setScale

Two requirements are often confused:

1. Keep at most 5 significant digits across any magnitude of number.
2. Keep exactly 2 digits after the decimal point for displaying or recording money.

The first requirement fits `MathContext`; the second requirement fits `setScale`.

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal value = new BigDecimal("1234.5678");

BigDecimal significant = value.round(
        new MathContext(5, RoundingMode.HALF_UP));

BigDecimal twoDecimals = value.setScale(
        2, RoundingMode.HALF_UP);
~~~

Result:

- `significant` keeps 5 significant digits.
- `twoDecimals` has scale equal to 2 and represents `1234.57`.

### 7.1. Currency Example

For monetary amounts, rounding rules are usually tied to the currency unit or business logic. You should not default to using `MathContext` precision to specify monetary fractional digits:

~~~java
BigDecimal price = new BigDecimal("19.995");
BigDecimal payable = price.setScale(2, RoundingMode.HALF_UP);
~~~

`setScale(2, ...)` clearly expresses the requirement of two digits after the decimal point. If calculating rates, taxes, or allocations before this step, larger intermediate precision may be needed before applying scale at the defined business boundary.

## 8. Choosing Precision and Rounding Timing

`BigDecimal` allows preserving exact results of many additions, subtractions, and multiplications. Passing `MathContext` into every operation rounds immediately after each step; doing so can produce differences compared to keeping more intermediate digits and rounding once at the end.

Example:

~~~java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

BigDecimal a = new BigDecimal("1.234");
BigDecimal b = new BigDecimal("0.005");
BigDecimal c = new BigDecimal("0.005");

BigDecimal roundedEachStep = a.add(b, mc).add(c, mc);
BigDecimal roundedAtEnd = a.add(b).add(c).round(mc);
~~~

The two strategies can produce different results. There is no "always round at each step" or "always round only at the end" rule that is right for every domain. It is necessary to determine:

- Working precision of each operation.
- Whether guard digits are needed for intermediate steps.
- At which point in the business flow the rounded result must be recorded.
- Rounding rules for intermediate results and the final result.

With the illustrative data above and precision 3/HALF_UP, rounding at each step gives `1.25`, whereas adding exactly and rounding at the end gives `1.24`. The discrepancy appears because the first addition step already rounded `1.239` to `1.24`; the digit discarded in that step affects the subsequent result.

For algorithms with many divisions or error-sensitive calculations, precision analysis and boundary-data testing are needed. Do not choose precision arbitrarily just to make printed results look neat.

## 9. Initializing BigDecimal Properly

`MathContext` cannot fix errors already present in the input data. For decimal numbers entered from text, `BigDecimal` should be created from a string:

~~~java
BigDecimal correct = new BigDecimal("0.1");
BigDecimal binaryApproximation = new BigDecimal(0.1);
BigDecimal fromCanonicalDouble = BigDecimal.valueOf(0.1);
~~~

- `new BigDecimal("0.1")` represents the exact decimal 0.1.
- `new BigDecimal(0.1)` converts the exact binary `double` value to BigDecimal; that value is not the exact decimal 0.1.
- `BigDecimal.valueOf(0.1)` uses the canonical string representation of double and usually yields a more expected result than the direct double constructor, but it does not restore precision lost earlier if the double was computed from other data.

If the source data is decimal, keep it as a string or BigDecimal from the start.

## 10. Comparing BigDecimal After Calculation

`BigDecimal.equals()` considers both value and scale, whereas `compareTo()` compares numeric value:

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0); // true
~~~

Operations with `MathContext` can return results with a different precision and scale than exact operations. When checking arithmetic results by value, use `compareTo()` or normalize scale according to the contract before using `equals()`.

In tests, both value and scale can be checked if scale is part of the output requirement; if only checking numeric value, comparing with `compareTo() == 0` is clearer.

## 11. Common Mistakes

| False assumption | Reality |
| --- | --- |
| Precision is the number of digits after the decimal point. | Precision counts significant digits; scale describes the number of digits to the right of the decimal point. |
| `new MathContext(4)` keeps four fractional digits. | It keeps four significant digits and defaults to HALF_UP. |
| `MathContext` modifies the original BigDecimal. | BigDecimal is immutable; operations return a new object. |
| `UNLIMITED` automatically handles 1/3 with infinite digits. | Non-terminating division still throws ArithmeticException if an exact result is requested. |
| `divide(divisor, mc)` and `divide(divisor, scale, mode)` are the same. | One overload limits precision; the other limits scale. |
| `HALF_UP` and `HALF_EVEN` are the same. | They differ on exact ties; HALF_EVEN chooses the even last digit. |
| Passing context into every step is always better. | Rounding at each step can accumulate discrepancies; the rounding point must be chosen according to business logic. |
| `MathContext.DECIMAL128` turns BigDecimal into a fixed decimal floating-point type. | It only provides precision and rounding policy for BigDecimal operations. |
| `setScale(2)` is equivalent to `MathContext(2)`. | One sets two fractional digits; the other keeps two significant digits. |
| The `BigDecimal(double)` constructor keeps the exact decimal the user entered. | It keeps the exact binary double value, which may differ from the intended decimal. |
| `equals()` and `compareTo()` have the same rule. | equals considers scale; compareTo considers numeric value. |

## 12. Self-Check Exercises

**Question 1.** What does `new MathContext(4, HALF_UP)` limit?

**Answer:** It keeps at most four significant digits and rounds with HALF_UP when digits must be discarded.

**Question 2.** Why can `12345.678` with precision 4 be displayed in the form `1.235E+4`?

**Answer:** Because four significant digits are kept; the digit at the next place rounds 1234 to 1235 at the corresponding magnitude.

**Question 3.** When do you use `setScale(2, mode)` instead of `MathContext(2, mode)`?

**Answer:** When exactly two digits after the decimal point are required; MathContext(2) only keeps two significant digits.

**Question 4.** Why does `BigDecimal.ONE.divide(new BigDecimal("3"))` throw an exception?

**Answer:** A repeating decimal result cannot be represented exactly with a finite number of digits; the overload without context requires an exact result.

**Question 5.** Does `MathContext.UNLIMITED` help with repeating division?

**Answer:** No. Precision equal to 0 requires an exact operation; a non-terminating quotient still throws ArithmeticException.

**Question 6.** What is the difference between HALF_UP and HALF_EVEN at `2.5`?

**Answer:** HALF_UP gives 3; HALF_EVEN gives 2 because 2 is the nearest even integer in the exact tie case.

**Question 7.** Why should you not create BigDecimal from double when the initial input is a decimal string?

**Answer:** A double may already carry an approximate binary value; the BigDecimal(double) constructor keeps that exact double value rather than restoring the original decimal.

**Question 8.** Should equals or compareTo be used to check whether two BigDecimals have the same numeric value but different scale?

**Answer:** Use compareTo() == 0; equals() also considers scale.

## Key Takeaways

MathContext sets precision by significant digits and the rounding mode for BigDecimal operations. It differs from scale: use MathContext when you need to limit significant digits, and use setScale when you need a fixed number of digits after the decimal point. Repeating divisions require finite precision/scale and a rounding mode; MathContext.UNLIMITED cannot produce an exact infinite decimal quotient. Choose rounding timing according to business rules, keep decimal data from strings or BigDecimal, and use compareTo when only comparing numeric values.

### References

- [Java SE API — MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html): precision, rounding mode, and built-in contexts.
- [Java SE API — RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html): rounding rules and UNNECESSARY handling.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): operations with MathContext, divide, round, scale, and precision.
