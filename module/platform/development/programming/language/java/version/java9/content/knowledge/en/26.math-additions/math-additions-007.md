# Checking Negative Numbers, Type Bounds, NaN, and Infinity in Java

## Objective

When handling numeric data, simply checking whether a value is less than 0 is not enough. A program also has to determine whether a value falls within the data type's range, whether an operation overflows, whether floating-point data is NaN or infinity, and whether conversions lose information.

Java provides limit constants in wrapper classes, inspection methods in **Float** and **Double**, overflow-detecting operations in **Math**, along with **BigInteger** and **BigDecimal** for larger value ranges or higher precision.

This lesson focuses on APIs used in modern Java, with examples running on Java 17+.

## 1. Checking whether a value is negative

For integer types, ordinary comparison is sufficient:

```java
int balance = -25;

if (balance < 0) {
    System.out.println("Balance is negative");
}
```

For floating-point types, comparison also catches negative finite numbers and negative infinity:

```java
double temperature = -3.5;

if (temperature < 0.0) {
    System.out.println("Temperature is below zero");
}
```

However, before using a comparison result as input validation, you need to understand three special cases:

- **NaN** is neither less than 0, greater than 0, nor equal to 0. Therefore `value < 0.0` returns false if value is NaN.
- **Negative infinity** is less than 0, so the comparison returns true.
- **Negative zero (`-0.0`)** is treated as equal to 0 in ordinary numeric comparisons: `-0.0 < 0.0` is false.

If the requirement is a "negative finite number", check finiteness first:

```java
static boolean isNegativeFinite(double value) {
    return Double.isFinite(value) && value < 0.0;
}
```

If the requirement is a "value with a negative sign bit", including `-0.0` or negative infinity, that is a different rule. For double, you can check the sign bit:

```java
boolean hasNegativeSign = Double.doubleToRawLongBits(value) < 0;
```

Do not apply a single definition of "negative" to every business rule. For example, checking a non-negative balance usually wants to reject both NaN and infinity; checking the sign bit in floating-point arithmetic may need to distinguish `-0.0`.

### With BigInteger and BigDecimal

Both large-number classes provide the `signum()` method:

- Returns `-1` if the value is negative.
- Returns `0` if equal to 0.
- Returns `1` if positive.

```java
BigInteger count = new BigInteger("-100000000000000000000");
BigDecimal amount = new BigDecimal("-12.50");

boolean negativeCount = count.signum() < 0;
boolean negativeAmount = amount.signum() < 0;
```

`signum()` is useful when the value range exceeds `long` or when decimal precision must be preserved.

## 2. Limits of integer types

Primitive integer types have fixed value ranges:

| Type | Minimum value | Maximum value |
|---|---:|---:|
| `byte` | `Byte.MIN_VALUE` (-128) | `Byte.MAX_VALUE` (127) |
| `short` | `Short.MIN_VALUE` (-32,768) | `Short.MAX_VALUE` (32,767) |
| `int` | `Integer.MIN_VALUE` (-2³¹) | `Integer.MAX_VALUE` (2³¹ - 1) |
| `long` | `Long.MIN_VALUE` (-2⁶³) | `Long.MAX_VALUE` (2⁶³ - 1) |

You can use these constants to check a value before converting types:

```java
long input = 2_000_000_000L;

if (input >= Integer.MIN_VALUE && input <= Integer.MAX_VALUE) {
    int value = (int) input;
    System.out.println(value);
} else {
    System.out.println("Outside int range");
}
```

When checking a `long` value before casting to `int`, compare directly against both bounds. Do not subtract or add in the boundary check because the arithmetic inside the condition itself could overflow.

### Integer casting does not report overflow automatically

Casting a `long` larger than the `int` range to `int` does not throw an exception. The value is narrowed according to Java's binary conversion rules and can become a negative number or a different value:

```java
long original = (long) Integer.MAX_VALUE + 1;
int narrowed = (int) original;

System.out.println(narrowed);
```

With this conversion, the result is `-2147483648`. If checked conversion is needed, use `Math.toIntExact()` instead of direct casting.

## 3. Detecting overflow during operations

Ordinary integer operations in Java can overflow without throwing an exception. For example, adding past `Integer.MAX_VALUE` wraps around under fixed-width integer representation.

The `Math.*Exact` methods provide overflow-detection alternatives:

- `Math.addExact(a, b)`
- `Math.subtractExact(a, b)`
- `Math.multiplyExact(a, b)`
- `Math.incrementExact(value)`
- `Math.decrementExact(value)`
- `Math.negateExact(value)`
- `Math.toIntExact(longValue)`

Appropriate overloads exist for `int` and/or `long` depending on the operation. If the result cannot be represented in the return type, the method throws `ArithmeticException`.

Example:

```java
int total = Math.addExact(100, 200);

try {
    int overflow = Math.addExact(Integer.MAX_VALUE, 1);
} catch (ArithmeticException exception) {
    System.out.println("Addition overflow detected");
}
```

To convert `long` to `int` with checking:

```java
long id = 2_000_000_000L;
int intId = Math.toIntExact(id);
```

If `id` lies outside the `int` range, `Math.toIntExact()` throws `ArithmeticException`.

### Cases easily overlooked

`Math.abs()` cannot represent the absolute value of the minimum value for signed integer types. Thus:

```java
System.out.println(Math.abs(Integer.MIN_VALUE));
System.out.println(Math.abs(Long.MIN_VALUE));
```

Both results remain the corresponding negative numbers, because the required positive value exceeds the type's range. If you need to detect this case, check whether the value equals `MIN_VALUE` before calling `Math.abs()`, or use `BigInteger.abs()` for larger ranges.

Integer division by 0 throws `ArithmeticException`. Floating-point division by 0 follows different rules: it can produce infinity or NaN. Distinguish these two type categories when checking for errors.

## 4. Using BigInteger when the integer range is insufficient

`BigInteger` represents integers of arbitrary magnitude, limited in practice only by memory and resources. It is not constrained by `Long.MIN_VALUE` and `Long.MAX_VALUE`.

Example:

```java
BigInteger maxLong = BigInteger.valueOf(Long.MAX_VALUE);
BigInteger beyondLong = maxLong.add(BigInteger.ONE);

System.out.println(beyondLong);
System.out.println(beyondLong.compareTo(maxLong) > 0);
```

Output:

```text
9223372036854775808
true
```

Operations such as `add`, `subtract`, `multiply`, `divide`, `remainder`, `abs`, and `compareTo` are provided as methods. `BigInteger` is immutable: each operation returns a new result object.

When converting back to primitive types, use the exact methods:

- `intValueExact()`
- `longValueExact()`
- `shortValueExact()`
- `byteValueExact()`

These methods throw `ArithmeticException` if the value does not fall within the target type's range. Meanwhile, `intValue()` or `longValue()` can drop the upper bits when the value exceeds the range.

## 5. Using BigDecimal to check decimal values

`float` and `double` store floating-point numbers in binary format. Many finite decimal numbers, such as 0.1, have no exact binary representation. When exact decimal representation is needed, such as for currency or measurements following decimal rules, use `BigDecimal` with appropriate inputs.

Create `BigDecimal` from a string:

```java
BigDecimal price = new BigDecimal("19.95");
BigDecimal taxRate = new BigDecimal("0.08");

BigDecimal total = price.multiply(BigDecimal.ONE.add(taxRate));
System.out.println(total);
```

Avoid `new BigDecimal(0.1)` if you want the exact decimal value 0.1, because that constructor converts the actual binary double value. You can use `BigDecimal.valueOf(0.1)` when the existing input is a double and you want its canonical string form, though creating directly from a string is clearer when the source data is decimal text.

### Comparing BigDecimal

`compareTo()` compares numeric value and does not require identical scale. `equals()` checks both value and scale:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b) == 0);
System.out.println(a.equals(b));
```

Stdout:

```text
true
false
```

When checking decimal bounds, usually use `compareTo()`:

```java
BigDecimal amount = new BigDecimal("125.50");
BigDecimal lower = new BigDecimal("0.00");
BigDecimal upper = new BigDecimal("1000.00");

boolean inRange =
        amount.compareTo(lower) >= 0 &&
        amount.compareTo(upper) <= 0;
```

### Converting BigDecimal to primitive types with checks

`intValueExact()` and `longValueExact()` check both fractional parts and type limits:

```java
int whole = new BigDecimal("125.00").intValueExact();

try {
    int invalid = new BigDecimal("125.75").intValueExact();
} catch (ArithmeticException exception) {
    System.out.println("Fractional value rejected");
}

try {
    int tooLarge = new BigDecimal("2147483648").intValueExact();
} catch (ArithmeticException exception) {
    System.out.println("Out-of-range value rejected");
}
```

The value `125.00` converts cleanly because its fractional part is 0; `125.75` cannot convert to int without losing value, while `2147483648` exceeds the int range.

## 6. NaN and infinity in float and double

The `float` and `double` types have special values:

- `Float.NaN`, `Double.NaN`: Not-a-Number, typically arising from operations without a valid real numeric result such as `0.0 / 0.0`.
- `Float.POSITIVE_INFINITY`, `Double.POSITIVE_INFINITY`: positive infinity.
- `Float.NEGATIVE_INFINITY`, `Double.NEGATIVE_INFINITY`: negative infinity.

Java provides checking methods:

| Method | Meaning |
|---|---|
| `Double.isNaN(value)` / `Float.isNaN(value)` | Whether the value is NaN |
| `Double.isInfinite(value)` / `Float.isInfinite(value)` | Whether the value is infinity |
| `Double.isFinite(value)` / `Float.isFinite(value)` | Whether the value is a finite number |

Example:

```java
double invalid = Double.NaN;
double positiveInfinity = Double.POSITIVE_INFINITY;
double negativeInfinity = Double.NEGATIVE_INFINITY;
double normal = 12.5;

System.out.println(Double.isNaN(invalid));
System.out.println(Double.isInfinite(positiveInfinity));
System.out.println(Double.isFinite(normal));
```

Stdout:

```text
true
true
true
```

When receiving a double value from a calculation or input, if business logic only allows finite numbers, check `Double.isFinite(value)` before range checks or persistence. For float, use `Float.isFinite(value)`.

### NaN comparison rules

NaN behaves differently from ordinary numeric values:

- `NaN == NaN` is false.
- `NaN != NaN` is true.
- `NaN < value`, `NaN > value`, `NaN <= value`, and `NaN >= value` are all false.

Therefore, you cannot check for NaN using `value == Double.NaN`. Use `Double.isNaN(value)`.

NaN can propagate through calculations. For example, adding NaN to a finite number still yields NaN. Without checking, an aggregate calculation or comparison can produce unexpected results.

### Infinity and division by zero

For floating-point numbers:

- A positive finite number divided by `0.0` can produce positive infinity.
- A negative finite number divided by `0.0` can produce negative infinity.
- `0.0 / 0.0` produces NaN.

Unlike integers, these floating-point divisions do not throw `ArithmeticException`. Use `isFinite`, `isInfinite`, and `isNaN` to inspect results as required.

## 7. Distinguishing -0.0 and +0.0

IEEE 754 has two zero representations with different sign bits:

- `+0.0`
- `-0.0`

In ordinary comparisons, `-0.0 == +0.0` is true and neither is less than 0. However, some operations distinguish them—for example, `1.0 / +0.0` is positive infinity whereas `1.0 / -0.0` is negative infinity.

You can observe the sign of zero with `Double.doubleToRawLongBits()`:

```java
double negativeZero = -0.0;

boolean negativeByComparison = negativeZero < 0.0;
boolean hasNegativeSign = Double.doubleToRawLongBits(negativeZero) < 0;

System.out.println(negativeByComparison);
System.out.println(hasNegativeSign);
```

Stdout:

```text
false
true
```

Only inspect the sign bit when business logic genuinely needs to distinguish the two zeros. In most ordinary negative-number checks, `-0.0` is treated as equal to 0.

## 8. Input validation and safe conversion

Parsing methods such as `Integer.parseInt()`, `Long.parseLong()`, `Float.parseFloat()`, and `Double.parseDouble()` can throw `NumberFormatException` if the string is malformed or the value exceeds the target type's range.

Example:

```java
String text = "2147483648";

try {
    int value = Integer.parseInt(text);
    System.out.println(value);
} catch (NumberFormatException exception) {
    System.out.println("Invalid int input");
}
```

For floating-point strings, `Double.parseDouble("NaN")` and `Double.parseDouble("Infinity")` can return the corresponding special values. Thus, successful parsing does not mean the value is finite or valid for business rules. Follow up with `Double.isFinite()` when needed.

A typical numeric validation workflow includes:

1. Checking whether the string parses into the expected type.
2. Checking for NaN/infinity if the type is float or double.
3. Checking sign and range against business rules.
4. Using exact operations or BigInteger/BigDecimal if results can exceed bounds or require decimal precision.
5. Converting to a narrower type only after verifying the value is representable.

Do not merely catch generic `Exception` and treat input as valid. Handle expected failures such as `NumberFormatException` or `ArithmeticException` according to their actual meaning.

## 9. Complete Java example

Create the file `NumericChecksDemo.java`:

```java
import java.math.BigDecimal;
import java.math.BigInteger;

public class NumericChecksDemo {
    public static void main(String[] args) {
        int balance = -25;
        System.out.println("negative int: " + (balance < 0));

        System.out.println("int min: " + Integer.MIN_VALUE);
        System.out.println("int max: " + Integer.MAX_VALUE);

        try {
            Math.addExact(Integer.MAX_VALUE, 1);
        } catch (ArithmeticException exception) {
            System.out.println("int overflow detected");
        }

        try {
            Math.toIntExact((long) Integer.MAX_VALUE + 1L);
        } catch (ArithmeticException exception) {
            System.out.println("long to int overflow detected");
        }

        BigInteger beyondLong =
                BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE);
        System.out.println("beyond long: "
                + (beyondLong.compareTo(BigInteger.valueOf(Long.MAX_VALUE)) > 0));

        BigDecimal exactDecimal = new BigDecimal("123.00");
        System.out.println("exact decimal to int: "
                + exactDecimal.intValueExact());

        try {
            new BigDecimal("123.45").intValueExact();
        } catch (ArithmeticException exception) {
            System.out.println("fractional decimal rejected");
        }

        double nan = Double.NaN;
        double infinity = Double.POSITIVE_INFINITY;
        System.out.println("NaN detected: " + Double.isNaN(nan));
        System.out.println("NaN less than zero: " + (nan < 0.0));
        System.out.println("infinity detected: " + Double.isInfinite(infinity));
        System.out.println("finite value accepted: " + Double.isFinite(1.5));

        double negativeZero = -0.0;
        System.out.println("negative zero less than zero: "
                + (negativeZero < 0.0));
        System.out.println("negative zero sign bit: "
                + (Double.doubleToRawLongBits(negativeZero) < 0));

        try {
            Integer.parseInt("2147483648");
        } catch (NumberFormatException exception) {
            System.out.println("out-of-range int text rejected");
        }
    }
}
```

Compile and run with Java 17+:

```bash
javac --release 17 NumericChecksDemo.java
java NumericChecksDemo
```

Exact stdout:

```text
negative int: true
int min: -2147483648
int max: 2147483647
int overflow detected
long to int overflow detected
beyond long: true
exact decimal to int: 123
fractional decimal rejected
NaN detected: true
NaN less than zero: false
infinity detected: true
finite value accepted: true
negative zero less than zero: false
negative zero sign bit: true
out-of-range int text rejected
```

## 10. Common mistakes

1. **Using only `value < 0` to validate a double**: NaN is not caught and `-0.0` is not considered negative under ordinary comparison. Check finiteness and sign rules separately.
2. **Assuming casting reports overflow**: casting `long` to `int` can alter the value without throwing an exception. Use `Math.toIntExact()` or check bounds first.
3. **Assuming integer addition/subtraction automatically detects overflow**: ordinary operators do not throw exceptions on overflow. Use `Math.addExact()` and corresponding exact methods if detection is needed.
4. **Using `Math.abs(Integer.MIN_VALUE)` to get a positive magnitude**: the result remains negative because the absolute value exceeds the int range. Check separately or use BigInteger.
5. **Comparing NaN with `== Double.NaN`**: the comparison is always false. Use `Double.isNaN()`.
6. **Checking only whether parsing succeeded**: strings `"NaN"` or `"Infinity"` parse cleanly into double yet are not finite numbers. Check `Double.isFinite()` when needed.
7. **Using `new BigDecimal(0.1)` for exact decimal numbers**: the constructor takes a double and retains its actual binary value. Prefer decimal strings or `BigDecimal.valueOf()` when appropriate.
8. **Using `BigDecimal.equals()` to compare numeric values**: `2.0` and `2.00` are not equal because their scales differ. Use `compareTo() == 0` when only numeric value matters.
9. **Using `intValue()` or `longValue()` when data integrity must be preserved**: these conversions can drop fractional parts or high bits. Use `*ValueExact()` methods to validate.
10. **Confusing `Double.MIN_VALUE` with the most negative number**: `Double.MIN_VALUE` is the smallest positive non-zero value (subnormal), while the negative finite value with the largest magnitude is `-Double.MAX_VALUE`. Use the right constant for the purpose.

## 11. Choosing the right tool for the requirement

| Requirement | Appropriate approach |
|---|---|
| Checking a negative integer | `value < 0` |
| Checking a negative BigInteger/BigDecimal value | `signum() < 0` |
| Checking int/long bounds | `MIN_VALUE`, `MAX_VALUE` |
| Detecting overflow in integer arithmetic | `Math.*Exact()` |
| Converting long to int with validation | `Math.toIntExact()` |
| Integers exceeding the long range | `BigInteger` |
| Decimal numbers requiring precision | `BigDecimal` |
| Checking NaN | `Double.isNaN()` / `Float.isNaN()` |
| Checking infinity | `Double.isInfinite()` / `Float.isInfinite()` |
| Accepting only finite floating-point numbers | `Double.isFinite()` / `Float.isFinite()` |
| Distinguishing signed zero | `doubleToRawLongBits()` or `floatToRawIntBits()` |

Numeric checks should align with the data type and business contract. For integers, pay attention to value ranges and overflow; for floating-point numbers, also account for NaN, infinity, and signed zero; for exact decimals or large ranges, consider BigDecimal and BigInteger.