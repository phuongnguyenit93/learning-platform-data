# Addition, Subtraction, Multiplication, and Division with MathContext

## 1. Why Is MathContext Needed?

`BigDecimal` represents decimal numbers with arbitrary precision and supports operations not based on the binary error of `double`. However, calculations can produce results with more digits than the application wants to retain. Division can also produce an infinite decimal expansion, such as 1 divided by 3.

`MathContext` allows specifying **precision** (number of significant digits) and **rounding mode** (rounding rule) when performing `add`, `subtract`, `multiply`, and `divide` operations. These APIs were introduced in Java 5 and remain the standard foundation for controlling BigDecimal calculation precision.

MathContext precision is not the number of digits after the decimal point. It limits the number of significant digits of the result. If the business requirement is to always keep exactly two digits after the decimal point, `setScale()` or the `divide()` overload taking scale must be used.

After this lesson, you will be able to:

- Create a MathContext with appropriate precision and RoundingMode.
- Use the same context for addition, subtraction, multiplication, and division.
- Distinguish exact operations from operations rounded by context.
- Handle division with an infinite decimal expansion and division by zero.
- Distinguish precision, scale, and the number of displayed digits.
- Choose a rounding method matching business rules.

## 2. MathContext Consists of Precision and Rounding Mode

`MathContext` is an immutable object containing two pieces of information:

- **precision**: maximum number of significant digits in the result.
- **roundingMode**: how to handle cases where digits exceeding precision must be discarded.

Example of creating a context with four significant digits and half-up rounding:

```java
import java.math.MathContext;
import java.math.RoundingMode;

MathContext mc = new MathContext(4, RoundingMode.HALF_UP);
```

With this context:

- `123.456` is rounded to `123.5`.
- `0.0123456` is rounded to `0.01235`.
- `98765` is rounded to `9.877E+4` in value.

Leading zeros in the fractional part are not significant digits. Precision counts from the first significant digit, not the number of digits after the decimal point.

### 2.1. Precision Equal to Zero

`new MathContext(0, roundingMode)` denotes unlimited precision. In that case, operations do not round by significant digit count:

```java
MathContext unlimited = MathContext.UNLIMITED;

BigDecimal result = new BigDecimal("1.25")
        .add(new BigDecimal("2.75"), unlimited);

System.out.println(result); // 4.00
```

With unlimited precision, the operation requires an exact result. Division with a non-terminating decimal expansion such as `1 / 3` will be unable to produce an exact finite result and will throw `ArithmeticException`.

## 3. Constructing BigDecimal from Decimal Data

Before calculating, construct BigDecimal from an appropriate data source. For decimal numbers written in configuration, JSON, or business data, strings should be used:

```java
BigDecimal price = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");
```

Do not construct business decimal numbers using the constructor taking double:

```java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal exactDecimal = new BigDecimal("0.1");
BigDecimal alsoSuitable = BigDecimal.valueOf(0.1);
```

`new BigDecimal(0.1)` converts the exact approximate binary value stored in double into the exact decimal number of that binary value. The result is therefore not exact decimal `0.1`. Use strings, or `BigDecimal.valueOf(double)` when the initial input is a double value and its canonical decimal representation is desired.

## 4. Addition with add()

`add()` has two commonly used forms:

- `add(BigDecimal augend)`: exact addition, without applying MathContext.
- `add(BigDecimal augend, MathContext mc)`: adds and then rounds the result according to the context.

Example:

```java
BigDecimal a = new BigDecimal("12.345");
BigDecimal b = new BigDecimal("6.789");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal exactSum = a.add(b);
BigDecimal roundedSum = a.add(b, mc);

System.out.println(exactSum);   // 19.134
System.out.println(roundedSum); // 19.13
```

The exact sum is `19.134`. The four-significant-digit context keeps `1`, `9`, `1`, `3`; the next digit is `4`, so the result is `19.13`.

### 4.1. Adding Multiple Numbers

A context can be applied at each step:

```java
BigDecimal total = BigDecimal.ZERO;
MathContext mc = new MathContext(6, RoundingMode.HALF_EVEN);

total = total.add(new BigDecimal("12.35"), mc);
total = total.add(new BigDecimal("8.40"), mc);
total = total.add(new BigDecimal("0.25"), mc);
```

`BigDecimal` is immutable: every operation returns a new object. The result must be assigned back to the variable if the new value is to be kept.

If business logic wants to retain full precision of each item and only round the final total, add exactly using `add()` without a context and then apply the rounding rule at the specified boundary. Rounding after each step can produce a different result from rounding once at the end.

## 5. Subtraction with subtract()

`subtract()` has an overload taking MathContext similar to add():

```java
BigDecimal balance = new BigDecimal("12.345");
BigDecimal expense = new BigDecimal("6.789");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal exactDifference = balance.subtract(expense);
BigDecimal roundedDifference = balance.subtract(expense, mc);

System.out.println(exactDifference);   // 5.556
System.out.println(roundedDifference); // 5.556
```

In this example the exact result already has four significant digits, so the context does not need to discard any digits.

Negative results are also rounded with the same precision and rounding mode:

```java
BigDecimal a = new BigDecimal("-12.345");
BigDecimal b = new BigDecimal("0.006");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

System.out.println(a.subtract(b, mc)); // -12.35
```

When choosing a rounding mode for negative values, understand the rounding direction of each mode. `HALF_UP` rounds away from zero when the discarded portion is half or greater; `CEILING` and `FLOOR` tie to positive/negative infinity, not simply rounding up or down by absolute value.

## 6. Multiplication with multiply()

`multiply()` multiplies two BigDecimal values. The overload with context rounds the result according to precision and rounding mode:

```java
BigDecimal unitPrice = new BigDecimal("12.345");
BigDecimal quantity = new BigDecimal("6.789");
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);

BigDecimal exactProduct = unitPrice.multiply(quantity);
BigDecimal roundedProduct = unitPrice.multiply(quantity, mc);

System.out.println(exactProduct);   // 83.810205
System.out.println(roundedProduct); // 83.81
```

The exact result has eight significant digits. The four-significant-digit context rounds to `83.81`.

### 6.1. Scale of Multiplication

For exact multiplication, the scale of the result equals the sum of the scales of the two operands. For example, `1.20` has scale 2 and `3.0` has scale 1; the exact product has scale 3:

```java
BigDecimal product = new BigDecimal("1.20")
        .multiply(new BigDecimal("3.0"));

System.out.println(product);         // 3.600
System.out.println(product.scale()); // 3
```

If using the overload with MathContext, the result may be rounded and scale may change according to the result representation. Do not use scale to infer precision.

## 7. Division with divide()

Division is the case requiring the most attention. Some results have a finite decimal representation:

```java
BigDecimal exact = new BigDecimal("1")
        .divide(new BigDecimal("8"));

System.out.println(exact); // 0.125
```

However, some results have an infinite decimal expansion:

```java
BigDecimal result = new BigDecimal("1")
        .divide(new BigDecimal("3"));
```

The division above throws `ArithmeticException` because the overload without context requires an exact result, yet `1/3` has no finite decimal representation.

### 7.1. Dividing with MathContext

Use `divide(divisor, mc)` when wanting to limit precision and specify how to round:

```java
BigDecimal numerator = new BigDecimal("1");
BigDecimal denominator = new BigDecimal("3");
MathContext mc = new MathContext(6, RoundingMode.HALF_UP);

BigDecimal quotient = numerator.divide(denominator, mc);
System.out.println(quotient); // 0.333333
```

The result has six significant digits. For numbers less than one, zeros preceding the first non-zero digit are not counted toward precision.

Example with four significant digits:

```java
MathContext mc = new MathContext(4, RoundingMode.HALF_UP);
BigDecimal quotient = new BigDecimal("12.345")
        .divide(new BigDecimal("6.789"), mc);

System.out.println(quotient); // 1.818
```

### 7.2. Division by Zero

Even when passing MathContext, division by zero remains invalid:

```java
BigDecimal numerator = new BigDecimal("10");
BigDecimal zero = BigDecimal.ZERO;
MathContext mc = new MathContext(8, RoundingMode.HALF_UP);

BigDecimal quotient = numerator.divide(zero, mc);
// Ném ArithmeticException: Division by zero
```

The context only specifies precision and rounding; it does not change the mathematical rule of division by zero. If data can contain a zero denominator, check or handle the error per the business contract.

### 7.3. MathContext and Fixed Scale When Dividing

MathContext limits the number of significant digits; it does not guarantee a fixed number of digits after the decimal point. If exactly two digits after the decimal point are needed, use the overload taking scale and RoundingMode:

```java
BigDecimal amount = new BigDecimal("10");
BigDecimal divisor = new BigDecimal("3");

BigDecimal perItem = amount.divide(divisor, 2, RoundingMode.HALF_UP);
System.out.println(perItem); // 3.33
```

The two approaches have different goals:

| Call | Rule |
| --- | --- |
| `divide(divisor, mc)` | Limits the number of significant digits |
| `divide(divisor, scale, roundingMode)` | Specifies the number of digits after the decimal point |

Choose the overload according to business requirements; do not use precision in place of scale.

## 8. Commonly Used RoundingMode Values

`RoundingMode` specifies how to round when the result has more digits than precision:

| Mode | General rule | Characteristics |
| --- | --- | --- |
| `UP` | Round away from zero | Any discarded remainder increases absolute value |
| `DOWN` | Round toward zero | Truncates discarded remainder |
| `CEILING` | Round toward positive infinity | Result is not less than exact value |
| `FLOOR` | Round toward negative infinity | Result is not greater than exact value |
| `HALF_UP` | Nearest; exact half rounds away from zero | Common rule in commercial requirements |
| `HALF_DOWN` | Nearest; exact half rounds toward zero | Differs from HALF_UP at exact midpoint |
| `HALF_EVEN` | Nearest; exact half chooses even last digit | Reduces bias when rounding repeatedly |
| `UNNECESSARY` | Rounding not permitted | Throws ArithmeticException if non-zero digits must be discarded |

Comparison example:

```java
BigDecimal value = new BigDecimal("2.345");

System.out.println(value.round(
        new MathContext(3, RoundingMode.HALF_UP))); // 2.35
System.out.println(value.round(
        new MathContext(3, RoundingMode.HALF_EVEN))); // 2.34
```

In this case the last retained digit before rounding is 4 (even), so `HALF_EVEN` chooses 2.34; `HALF_UP` chooses 2.35.

There is no single right rounding mode for every system. The rule must come from the business contract, accounting standard, or protocol specification.

## 9. Precision Differs from Scale

Two concepts often confused:

- **Precision** is the number of significant digits of the value.
- **Scale** is the number of digits to the right of the decimal point in the BigDecimal representation.

Example:

| Value | Precision | Scale |
| --- | ---: | ---: |
| `123.45` | 5 | 2 |
| `0.00123` | 3 | 5 |
| `1.2300` | 5 | 4 |
| `1000` | 4 | 0 |

```java
BigDecimal value = new BigDecimal("0.0012300");

System.out.println(value.precision()); // 5
System.out.println(value.scale());     // 7
```

Leading zeros do not increase precision; trailing zeros in the fractional part can increase precision and scale. MathContext works by precision. `setScale()` works by the number of decimal digits.

## 10. Applying a Context Consistently in a Calculation

The same MathContext can be passed to each calculation step:

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

public class CalculationExample {
    public static void main(String[] args) {
        MathContext mc =
                new MathContext(8, RoundingMode.HALF_EVEN);

        BigDecimal unitPrice = new BigDecimal("19.95");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal discount = new BigDecimal("2.50");

        BigDecimal subtotal = unitPrice.multiply(quantity, mc);
        BigDecimal total = subtotal.subtract(discount, mc);
        BigDecimal tax = total.multiply(
                new BigDecimal("0.08"), mc);
        BigDecimal payable = total.add(tax, mc);

        System.out.println("Subtotal: " + subtotal);
        System.out.println("Total: " + total);
        System.out.println("Tax: " + tax);
        System.out.println("Payable: " + payable);
    }
}
```

The example illustrates passing context through operations. Real monetary applications must clearly define rounding points per regulation: rounding each line item, pre-tax total, per-line tax, or total tax can yield different results. Do not arbitrarily choose precision in place of business policy.

### 10.1. Rounding at Each Step vs. Rounding at the End

Because operations with a context round the result immediately after each operation, calculation order can affect the result:

```java
MathContext mc = new MathContext(3, RoundingMode.HALF_UP);

BigDecimal a = new BigDecimal("1.234");
BigDecimal b = new BigDecimal("5.678");
BigDecimal c = new BigDecimal("9.012");

BigDecimal roundedAtEachStep = a.add(b, mc).add(c, mc);
BigDecimal roundedAtEnd = a.add(b).add(c).round(mc);

System.out.println(roundedAtEachStep);
System.out.println(roundedAtEnd);
```

The two approaches represent different rounding policies. If the requirement is to retain maximum precision in intermediate steps and round the final result, use overloads without context during computation and call `round(mc)` at the final boundary. If the requirement stipulates that each step must round, pass context into each operation.

## 11. Built-in Contexts and Custom Contexts

MathContext provides several built-in contexts:

| Context | Precision | Rounding mode |
| --- | ---: | --- |
| `MathContext.DECIMAL32` | 7 | `HALF_EVEN` |
| `MathContext.DECIMAL64` | 16 | `HALF_EVEN` |
| `MathContext.DECIMAL128` | 34 | `HALF_EVEN` |
| `MathContext.UNLIMITED` | Unlimited | HALF_UP is stored but unused when not rounding |

The DECIMAL32/64/128 contexts are suitable when precision rules matching IEEE 754 decimal formats are needed. They are not automatically the best choice for every financial application.

When business rules differ from built-in contexts, create an explicit context:

```java
MathContext calculationContext =
        new MathContext(12, RoundingMode.HALF_EVEN);
```

Placing the context in a clearly named location helps calculations within the same business flow share the rule and makes verification easier.

## 12. Common Mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Thinking precision is the number of digits after the decimal point | Precision counts significant digits | Use scale or `setScale()` when fixed decimal places are needed |
| Calling `divide()` without context for 1/3 | Result has an infinite decimal expansion | Pass MathContext or scale with RoundingMode |
| Using MathContext to divide by zero | Context does not change division rules | Check denominator and handle ArithmeticException |
| Using `new BigDecimal(0.1)` | Introduces binary representation error into BigDecimal | Use strings or `BigDecimal.valueOf()` |
| Forgetting to reassign the result | BigDecimal is immutable | Assign operation result to a variable |
| Rounding at every step without intention | Accumulated discrepancy or changed total | Determine rounding points per business rules |
| Choosing HALF_UP out of habit | Not suitable for every policy | Choose RoundingMode per specification |
| Confusing HALF_EVEN with always rounding down | Only exact midpoint cases consider even digit | Check both retained digit and discarded part |
| Using context precision to guarantee two decimal places | Precision does not fix scale | Use `divide(divisor, 2, roundingMode)` or `setScale(2, roundingMode)` |
| Using UNNECESSARY when result requires rounding | This mode forbids dropping non-zero digits | Choose an allowed business mode or check exactness |

## 13. Self-Check Exercises

1. Create a MathContext with precision 4 and HALF_UP. Compute `12.345 + 6.789`; compare the results with and without context.
2. Compute `12.345 - 6.789` with the same context. Why might the result not change?
3. Multiply `12.345` by `6.789`, recording both the exact result and the rounded result.
4. Why does `new BigDecimal("1").divide(new BigDecimal("3"))` throw ArithmeticException?
5. Divide 1 by 3 with precision 6 and HALF_UP. How many significant digits does the result have?
6. Compare `divide(divisor, mc)` with `divide(divisor, 2, RoundingMode.HALF_UP)`.
7. Use HALF_UP and HALF_EVEN to round `2.345` with precision 3. Explain the results.
8. For `0.0012300`, determine precision and scale.
9. Write a monetary calculation multiplying quantity, subtracting discount, and adding tax; clearly indicate the rounding step.
10. Why should BigDecimal be constructed from a string or valueOf() rather than the double constructor?
11. What happens if RoundingMode.UNNECESSARY is used when the operation needs to discard a non-zero digit?
12. Identify when MathContext.UNLIMITED should be used and when division requires a finite context.

## 14. Principles for Application in Modern Java

- Use BigDecimal for decimal numbers requiring exact rules; construct from strings or BigDecimal.valueOf().
- Use MathContext to specify precision by significant digits and rounding mode.
- Pass context to add, subtract, multiply, divide when policy requires rounding at each operation.
- Use overloads without context when needing to retain exact results in intermediate steps.
- For division with an infinite expansion, supply finite precision or scale with rounding mode.
- Check for zero denominators; context does not make division by zero valid.
- Distinguish precision from scale; use setScale() or the divide overload taking scale when fixed decimal places are needed.
- Clearly specify rounding at each step or only on the final result; the two policies can produce different results.
- Choose RoundingMode per business requirements; do not default one mode for every case.
- Use built-in contexts DECIMAL32/64/128 when matching semantics are needed; otherwise, declare an explicit context and use it consistently.

## References

- [Java SE 25 API – BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html) — arithmetic operations, overloads taking MathContext, scale, precision, and divide.
- [Java SE 25 API – MathContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/MathContext.html) — precision, rounding mode, and built-in contexts.
- [Java SE 25 API – RoundingMode](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/RoundingMode.html) — definition of rounding rules.
