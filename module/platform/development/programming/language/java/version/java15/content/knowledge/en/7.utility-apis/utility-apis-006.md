# Integer.MIN_VALUE, Long.MIN_VALUE, and Asymmetric Integer Ranges in Java 15+

## 1. Objectives and Context

`Integer.MIN_VALUE` and `Long.MIN_VALUE` are constants representing the smallest negative integers of Java's `int` and `long` types. Their minimum values have an absolute magnitude **exactly one unit larger** than their maximum positive values. The easily overlooked consequence: `Math.abs(Integer.MIN_VALUE)` remains negative, `-Integer.MIN_VALUE` does not produce a positive number, and a seemingly simple addition or subtraction can overflow.

This is core Java SE knowledge that **still applies in current JDKs**. Java 15 added `Math.absExact(int)` and `Math.absExact(long)` to throw an error instead of silently returning a negative value in this case.

After this lesson, you will be able to:

- Read the exact bounds and two's complement representation of `int`/`long`.
- Explain why signed integer ranges are asymmetric.
- Predict overflow results for negation, `Math.abs`, `MAX_VALUE + 1`, and `MIN_VALUE / -1`.
- Choose among `Math.absExact`, `Math.negateExact`, casting to `long`, or `BigInteger` when needed.
- Write comparators, bucket indexing, range size counting, and safe boundary tests.

## 2. Signed Integer Ranges and Standard Constants

Java defines `int` as **32-bit signed** and `long` as **64-bit signed** using **two's complement** representation, regardless of whether the JVM runs on a 32-bit or 64-bit OS.

| Type | Bits | `MIN_VALUE` | `MAX_VALUE` | Total values |
| --- | ---: | ---: | ---: | ---: |
| `int` | 32 | `-2147483648` (`-2^31`) | `2147483647` (`2^31 - 1`) | `2^32` |
| `long` | 64 | `-9223372036854775808` (`-2^63`) | `9223372036854775807` (`2^63 - 1`) | `2^64` |

In code, use the primitive `public static final` constants:

```java
int minInt = Integer.MIN_VALUE;
int maxInt = Integer.MAX_VALUE;
long minLong = Long.MIN_VALUE;
long maxLong = Long.MAX_VALUE;
```

These constants belong to the `Integer` / `Long` wrapper classes but hold primitive `int` / `long` values. No wrapper objects need to be allocated. When referencing them at runtime, print the constants directly instead of retyping long numbers prone to digit typos.

For a signed integer of width `w` bits:

- Full range: `[-2^(w-1), 2^(w-1)-1]`.
- Negative numbers: `2^(w-1)` values, from `-2^(w-1)` to `-1`.
- Positive numbers: `2^(w-1)-1` values, from `1` to `2^(w-1)-1`.
- Zero: a single value `0`, with no separate negative zero.

Hence **there is one more negative value than positive values**. Two identities describe the boundaries:

```text
Integer.MIN_VALUE = -Integer.MAX_VALUE - 1
Long.MIN_VALUE    = -Long.MAX_VALUE - 1
```

Representation reason: 32 bits have `2^32` patterns; among them, patterns whose highest bit is 1 represent negative numbers in two's complement, while the other half represent 0 and positive numbers. Some `int` patterns:

| Value | Bit pattern in hexadecimal |
| --- | --- |
| `0` | `0x00000000` |
| `1` | `0x00000001` |
| `Integer.MAX_VALUE` | `0x7fffffff` |
| `-1` | `0xffffffff` |
| `Integer.MIN_VALUE` | `0x80000000` |

Corresponding `long` patterns: `Long.MIN_VALUE` = `0x8000000000000000` and `Long.MAX_VALUE` = `0x7fffffffffffffff`. Positive `2147483648` does not fit in `int`; positive `9223372036854775808` does not fit in `long`.

## 3. Overflow on Negation and Ordinary Operations

Try the following Java code:

```java
int a = Integer.MIN_VALUE;
long b = Long.MIN_VALUE;

System.out.println(-a); // -2147483648
System.out.println(-b); // -9223372036854775808
```

Mathematically, `-(-2147483648) = +2147483648`. However, that positive result **exceeds `Integer.MAX_VALUE`**. Negating an `int`/`long` does not automatically widen to a larger type; Java's ordinary integer arithmetic **does not throw an exception on overflow**, and the result wraps around modulo bit width. Therefore, `-Integer.MIN_VALUE == Integer.MIN_VALUE` and `-Long.MIN_VALUE == Long.MIN_VALUE`.

Two more memorable cases:

```java
System.out.println(Integer.MAX_VALUE + 1); // -2147483648
System.out.println(Integer.MIN_VALUE / -1); // -2147483648
```

`MAX_VALUE + 1` crosses the positive boundary and wraps around to the extreme negative. `MIN_VALUE / -1` has a mathematical quotient exceeding `int`, so integer division returns the extreme negative rather than reporting overflow. **Division by 0** is the case where `/` throws `ArithmeticException`.

This does not mean all operations involving `MIN_VALUE` fail; for example, `Integer.MIN_VALUE + 1` and `Integer.MIN_VALUE / 2` are both representable. Evaluate the **result of the specific operation**, rather than treating `MIN_VALUE` as an invalid value.

## 4. The `Math.abs` Trap: Absolute Value of MIN_VALUE Stays Negative

Normally `Math.abs(-5) == 5`. However, the Javadoc specifies:

```java
System.out.println(Math.abs(Integer.MIN_VALUE));
// -2147483648

System.out.println(Math.abs(Long.MIN_VALUE));
// -9223372036854775808
```

Because `2^31` cannot be represented as an `int` and `2^63` cannot be represented as a `long`, `Math.abs` returns **the extreme negative value itself**. That is guaranteed standard behavior, independent of JVM implementation.

| Expression | Result |
| --- | --- |
| `Math.abs(-1)` | `1` |
| `Math.abs(Integer.MAX_VALUE)` | `2147483647` |
| `Math.abs(Integer.MIN_VALUE + 1)` | `2147483647` |
| `Math.abs(Integer.MIN_VALUE)` | `-2147483648` |
| `Math.abs(Long.MIN_VALUE)` | `-9223372036854775808` |

Consequently, for an arbitrary `int x`, the assertion `Math.abs(x) >= 0` is **not always true**. The same applies to `long`. Do not use `Math.abs` as a "non-negative guarantee" when the input can be `MIN_VALUE`.

Note that `Float.MIN_VALUE`/`Double.MIN_VALUE` have a different meaning (the smallest positive non-zero value of a floating-point type). Do not apply this conclusion directly to all floating-point overloads of `Math.abs`.

## 5. Current APIs for Handling This Properly: `Math.absExact` and `Math.negateExact`

**`Math.absExact(int)` and `Math.absExact(long)` were added in Java 15** and remain in modern JDKs. They return the absolute value when representable in the same type; for `MIN_VALUE`, they **throw `ArithmeticException`**.

```java
int valid = Math.absExact(-7); // 7
long alsoValid = Math.absExact(-7L); // 7L

// The following two lines intentionally throw ArithmeticException:
Math.absExact(Integer.MIN_VALUE);
Math.absExact(Long.MIN_VALUE);
```

This snippet illustrates standalone calls where the latter two intentionally throw exceptions; in an application, handle the exception or let it propagate to an error boundary.

To **negate and report overflow**, `Math.negateExact` is an explicit choice:

```java
int ok = Math.negateExact(9); // -9

// Throws ArithmeticException:
Math.negateExact(Integer.MIN_VALUE);
```

`Math.addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, and `toIntExact` also help guard operations or narrow types without silently accepting overflow. They **do not automatically produce a wider type** to hold every result.

| Requirement | Which approach? | Behavior at `MIN_VALUE` |
| --- | --- | --- |
| Take absolute value in the same type and accept wrapping | `Math.abs` | Returns negative `MIN_VALUE` |
| Need exact value **in the same type** or fail | `Math.absExact` | Throws `ArithmeticException` |
| Exact negation in the same type or fail | `Math.negateExact` | Throws `ArithmeticException` |
| Need absolute value of any `int` | `Math.abs((long) x)` | Returns `2147483648L` |
| Need absolute value of any `long` | `BigInteger.valueOf(x).abs()` | Returns `9223372036854775808` |

The choice depends on the **data contract**: if out-of-range results must be rejected, use `Exact` APIs. If the mathematical value is valid and must be preserved in full, choose a result type with an adequate range.

## 6. Widening Before Computing: `long` and `BigInteger`

### 6.1. Why Casting After `Math.abs` Is Too Late

```java
int x = Integer.MIN_VALUE;

long wrong = (long) Math.abs(x); // -2147483648
long right = Math.abs((long) x); // 2147483648
```

- `(long) Math.abs(x)` evaluates `abs(int)` **first**, when the result has already overflowed negative; casting afterward cannot restore the absolute value.
- `Math.abs((long) x)` widens the input to `long` **first**, so Java selects the `abs(long)` overload; `2147483648L` is representable, giving the exact result.

Similarly, subtracting two `int` values can overflow before being assigned to `long`:

```java
int min = Integer.MIN_VALUE;
int max = Integer.MAX_VALUE;

long bad = max - min;          // -1L: overflowed at the int step
long good = (long) max - min;  // 4294967295L
```

A key principle is that **intermediate types determine how an operation is performed**. Do not look only at the destination variable's type.

### 6.2. `Long.MIN_VALUE` Needs `BigInteger` for an Exact Absolute Value

There is no signed Java primitive type wider than `long`. Casting to `double` is also not a solution for exact integer arithmetic in general because `double` cannot represent every `long` precisely.

```java
import java.math.BigInteger;

long x = Long.MIN_VALUE;
BigInteger magnitude = BigInteger.valueOf(x).abs();
System.out.println(magnitude); // 9223372036854775808
```

`BigInteger.valueOf(x)` preserves the `long` input exactly; `abs()` operates on an arbitrary-precision integer. Attempting to convert back to `long` via `magnitude.longValueExact()` will throw `ArithmeticException` because that magnitude exceeds `Long.MAX_VALUE`.

For `int`, casting to `long` suffices for the absolute value of **every** `int`. For `long`, use `BigInteger` when you genuinely need results beyond the 64-bit range.

## 7. Standalone Java Program

Save the full program as **`MinValueDemo.java`**:

```java
import java.math.BigInteger;

public final class MinValueDemo {
    public static void main(String[] args) {
        int i = Integer.MIN_VALUE;
        long l = Long.MIN_VALUE;

        System.out.println("int range: " + i + ".." + Integer.MAX_VALUE);
        System.out.println("long range: " + l + ".." + Long.MAX_VALUE);
        System.out.println("Math.abs(int MIN): " + Math.abs(i));
        System.out.println("Math.abs(long MIN): " + Math.abs(l));
        System.out.println("Math.absExact(int MIN): " + absExactInt(i));
        System.out.println("Math.absExact(long MIN): " + absExactLong(l));
        System.out.println("Math.negateExact(int MIN): " + negateExactInt(i));
        System.out.println("Math.abs((long) int MIN): " + Math.abs((long) i));
        System.out.println("BigInteger abs(long MIN): " + BigInteger.valueOf(l).abs());
        System.out.println("int MAX + 1: " + (Integer.MAX_VALUE + 1));
        System.out.println("int MIN / -1: " + (i / -1));
        System.out.println("Integer.compare(MAX, MIN): "
                + Integer.compare(Integer.MAX_VALUE, i));
        System.out.println("Math.floorMod(int MIN, 7): " + Math.floorMod(i, 7));
        System.out.println("count int values: " + ((long) Integer.MAX_VALUE - i + 1));
        System.out.println("count long values: "
                + BigInteger.valueOf(Long.MAX_VALUE)
                    .subtract(BigInteger.valueOf(l))
                    .add(BigInteger.ONE));
    }

    private static String absExactInt(int x) {
        try {
            return Integer.toString(Math.absExact(x));
        } catch (ArithmeticException e) {
            return "ArithmeticException";
        }
    }

    private static String absExactLong(long x) {
        try {
            return Long.toString(Math.absExact(x));
        } catch (ArithmeticException e) {
            return "ArithmeticException";
        }
    }

    private static String negateExactInt(int x) {
        try {
            return Integer.toString(Math.negateExact(x));
        } catch (ArithmeticException e) {
            return "ArithmeticException";
        }
    }
}
```

Compile using a JDK supporting target Java 15:

```bash
javac --release 15 MinValueDemo.java
java MinValueDemo
```

**Exact stdout**, verified when run on a modern JDK:

```text
int range: -2147483648..2147483647
long range: -9223372036854775808..9223372036854775807
Math.abs(int MIN): -2147483648
Math.abs(long MIN): -9223372036854775808
Math.absExact(int MIN): ArithmeticException
Math.absExact(long MIN): ArithmeticException
Math.negateExact(int MIN): ArithmeticException
Math.abs((long) int MIN): 2147483648
BigInteger abs(long MIN): 9223372036854775808
int MAX + 1: -2147483648
int MIN / -1: -2147483648
Integer.compare(MAX, MIN): 1
Math.floorMod(int MIN, 7): 5
count int values: 4294967296
count long values: 18446744073709551616
```

The three helper methods merely turn `ArithmeticException` into a string to **demonstrate all cases without halting the program**. In real applications, when overflow is disallowed, handle the error explicitly or switch to a type capable of holding the result.

Explanation of three notable numbers:

- `Math.floorMod(Integer.MIN_VALUE, 7) == 5` because the ordinary negative remainder is `-2`, whereas `floorMod` with a positive divisor maps the remainder into `[0, 6]`.
- The entire `int` range has `4294967296` values, which is greater than `Integer.MAX_VALUE`; `long` can store this count.
- The entire `long` range has `18446744073709551616` values (`2^64`), which is greater than `Long.MAX_VALUE`; representing this count requires `BigInteger`.

## 8. Practical Mistakes to Avoid

### 8.1. Subtraction-Based Comparators

Wrong:

```java
int comparison = Integer.MAX_VALUE - Integer.MIN_VALUE;
// comparison == -1, opposite of the desired ordering
```

The subtraction has mathematical result `4294967295`, overflows `int`, and becomes `-1`, which can invert comparator ordering and violate sorting contracts.

Right:

```java
int comparison = Integer.compare(Integer.MAX_VALUE, Integer.MIN_VALUE);
// comparison == 1
```

If you use `Comparator<Integer>`, you can write `Integer::compare` (placed in a context with `import java.util.Comparator;`). For `long`, use `Long.compare(a, b)` rather than casting `(int) (a-b)`.

### 8.2. Choosing a Bucket Index from a Negative Hash

Do not assume `Math.abs(hash) % bucketCount` is always non-negative:

```java
int hash = Integer.MIN_VALUE;
int bucketCount = 7; // Must be > 0.

int invalid = Math.abs(hash) % bucketCount;  // -2
int index = Math.floorMod(hash, bucketCount); // 5
```

With `bucketCount > 0`, `Math.floorMod(hash, bucketCount)` lies in the range `0` to `bucketCount-1`. This is a useful API when a non-negative index is needed, though it does not by itself guarantee good hash distribution.

If you need to generate a random number in `[0, bound)`, instead of `Math.abs(random.nextInt()) % bound`, call a bounded API directly such as `ThreadLocalRandom.current().nextInt(bound)` (with `bound > 0`). Do not use ordinary random generators for security purposes.

### 8.3. Computing Differences and Element Counts Across Full Ranges

Wrong:

```java
int min = Integer.MIN_VALUE;
int max = Integer.MAX_VALUE;
long sizeWrong = max - min + 1; // 0L, because int overflows before assignment
```

Right:

```java
long sizeInt = (long) Integer.MAX_VALUE - Integer.MIN_VALUE + 1L;
// 4294967296

BigInteger sizeLong = BigInteger.valueOf(Long.MAX_VALUE)
        .subtract(BigInteger.valueOf(Long.MIN_VALUE))
        .add(BigInteger.ONE);
// 18446744073709551616
```

The formula `max - min + 1` is mathematically sound, but **the type of each intermediate calculation** must be able to hold the result. Do not cast after a subtraction that has already overflowed.

### 8.4. Loop with Condition `i <= MAX_VALUE`

```java
// This loop cannot terminate due to its condition:
for (int i = 0; i <= Integer.MAX_VALUE; i++) {
    // ...
}
```

Every `int` value is `<= Integer.MAX_VALUE`. When `i` equals `MAX_VALUE`, `i++` wraps to `MIN_VALUE`, so the condition remains true. To iterate up to an extreme endpoint, check the stop condition before incrementing:

```java
int i = Integer.MAX_VALUE - 1;
while (true) {
    System.out.println(i);
    if (i == Integer.MAX_VALUE) {
        break;
    }
    i++;
}
```

This prints `2147483646` and `2147483647` and then stops. Do not attempt to iterate over all `2^32` values if you only need the range size.

### 8.5. Parsing and Literals Near Boundaries

The following two parses are valid:

```java
int a = Integer.parseInt("-2147483648");
long b = Long.parseLong("-9223372036854775808");
```

However, `Integer.parseInt("2147483648")` and `Long.parseLong("9223372036854775808")` throw `NumberFormatException` because the positive values exceed the bounds of their respective types.

Java has a special syntax rule for the two decimal integer literals `2147483648` and `9223372036854775808L` when placed immediately after the unary minus operator, making `-2147483648` and `-9223372036854775808L` valid syntax. That does not mean those two positive numbers are valid `int`/`long` values. In code, prefer `Integer.MIN_VALUE` or `Long.MIN_VALUE` to avoid confusion.

## 9. Thorough Boundary Testing

Testing only `-1`, `0`, `1`, and `MAX_VALUE` misses the most dangerous bug. For an absolute value function, the minimum boundary suite should include:

| `int` input | `Math.abs(x)` | `Math.absExact(x)` |
| --- | --- | --- |
| `0` | `0` | `0` |
| `-1` | `1` | `1` |
| `1` | `1` | `1` |
| `Integer.MAX_VALUE` | `2147483647` | `2147483647` |
| `Integer.MIN_VALUE + 1` | `2147483647` | `2147483647` |
| `Integer.MIN_VALUE` | `-2147483648` | `ArithmeticException` |

Perform similar checks for `long`, especially `Long.MIN_VALUE + 1` and `Long.MIN_VALUE`. Write tests comparing against exact expected values or exceptions; do not use `Math.abs` itself to "normalize" expected values when the correctness of `abs` is what you are testing.

A simple test block that can be placed inside `main`:

```java
if (Math.abs(Integer.MIN_VALUE) >= 0) {
    throw new AssertionError("Expected negative abs result for MIN_VALUE");
}

if (Math.abs((long) Integer.MIN_VALUE) != 2147483648L) {
    throw new AssertionError("Widening before abs failed");
}

try {
    Math.absExact(Integer.MIN_VALUE);
    throw new AssertionError("Expected ArithmeticException");
} catch (ArithmeticException expected) {
    // PASS: absExact reports the overflow.
}
```

The snippet above is **code inside a method**, not a standalone Java program. With JUnit or another testing framework, use equivalent assertions; understanding these fundamentals does not depend on any specific framework version.

## 10. Solution Selection Checklist

1. **Can the input reach `MIN_VALUE`?** If so, do not assume `-x` or `Math.abs(x)` is always non-negative.
2. **Do you need the full mathematical value or an error report?** `Math.absExact` to reject out-of-range cases; `Math.abs((long) x)` for `int` if the absolute value is needed; `BigInteger` for `long` if full precision is needed.
3. **Cast before computing:** `(long) a - b`, not `(long) (a - b)`.
4. **Do not subtract to compare:** use `Integer.compare`/`Long.compare`.
5. **Do not use `abs` to compute indices:** use `Math.floorMod(value, positiveBound)` or bounded random APIs.
6. **Do not let loops increment past `MAX_VALUE`:** stop before incrementing or use a wider type with a realistic exit condition.
7. **Narrow results with checks:** use `Math.toIntExact(long)` or `BigInteger.longValueExact()` when you must detect values outside the target type.
8. **Cover boundaries:** test `MIN_VALUE`, `MIN_VALUE + 1`, `-1`, `0`, `1`, and `MAX_VALUE`.

The `MIN_VALUE` constants, `Math` methods, `Integer.compare`, `Math.floorMod`, and `BigInteger` remain practical tools in current Java. This overflow behavior is not an obsolete Java 15 quirk.

## 11. Self-Check

**Question 1.** Is `Math.abs(Integer.MIN_VALUE)` equal to `2147483648`? **No**: the result is `-2147483648`, because `2147483648` does not fit in `int`.

**Question 2.** What does `Math.absExact(Integer.MIN_VALUE)` do? **Throws `ArithmeticException`**. This API appeared in Java 15 and remains in current JDKs.

**Question 3.** How do you obtain the exact absolute value of `Integer.MIN_VALUE` without using `BigInteger`? **`Math.abs((long) Integer.MIN_VALUE)`** returns `2147483648L`.

**Question 4.** How do you obtain the exact absolute value of `Long.MIN_VALUE`? **`BigInteger.valueOf(Long.MIN_VALUE).abs()`** returns `9223372036854775808` as a `BigInteger`.

**Question 5.** Why can comparator `(a, b) -> a - b` be wrong? **Subtraction overflows and flips the sign**. Use `Integer.compare(a,b)`.

**Question 6.** How many distinct `long` values exist? **`2^64 = 18446744073709551616`**; this count cannot be stored in a `long` and requires `BigInteger`.

**Passing criteria:** you can explain the one-value asymmetry between negative and positive ranges, predict overflow for both types, choose the proper handling according to the contract, and genuinely test `MIN_VALUE`.

## 12. Official Sources

- [Java SE 15 JLS §4.2.1 – Integral Types and Values](https://docs.oracle.com/javase/specs/jls/se15/html/jls-4.html#jls-4.2.1): value ranges and two's complement representation of `int`/`long`.
- [Java SE 15 JLS §4.2.2 – Integer Operations](https://docs.oracle.com/javase/specs/jls/se15/html/jls-4.html#jls-4.2.2): operator rules and integer overflow.
- [Java SE 27 Javadoc: Integer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Integer.html): `MIN_VALUE`, `MAX_VALUE`, and `compare`.
- [Java SE 27 Javadoc: Long](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Long.html): `long` range and `compare`.
- [Java SE 27 Javadoc: Math](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html): `abs`, `absExact` (Since 15), `negateExact`, `floorMod`, `toIntExact`.
- [Java SE 27 Javadoc: BigInteger](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigInteger.html): `valueOf`, `abs`, `subtract`, `add`, and checked conversions.

**Takeaway:** With signed two's complement integers, `MIN_VALUE` has an absolute magnitude exactly one unit greater than `MAX_VALUE`. If a calculation must exceed the range, use a type capable of holding the result; if overflow must be detected rather than silently accepted, use the `Exact` APIs.
