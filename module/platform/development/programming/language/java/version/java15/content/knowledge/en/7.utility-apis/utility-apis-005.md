# Math.absExact for int and long — Detecting Overflow When Taking Absolute Values

## 1. What Problem Does `Math.absExact` Solve?

In Java, the absolute value of an integer `x` is `|x|`: if `x` is negative, negate it; if non-negative, keep it as is. For `int` and `long`, negation **is not always representable** within that same data type.

Since **Java 15**, `java.lang.Math` provides two overloads that remain supported in current Java releases:

~~~java
public static int absExact(int a)
public static long absExact(long a)
~~~

- If the absolute value **is representable** in the input type, the method returns that value.
- If `a == Integer.MIN_VALUE` (for the `int` overload) or `a == Long.MIN_VALUE` (for the `long` overload), the method throws `ArithmeticException` because the positive result overflows the representable range.
- Aside from the overflow case, the result is a **non-negative** value of the same type as the parameter (`int` or `long`).

`Math.absExact` is a regular, stable API since Java 15 and requires no experimental flags. It is appropriate when business logic requires either receiving the **exact absolute value** or failing explicitly if the result cannot be represented.

## 2. Why Is the Minimum Integer Special?

Java uses **two's complement** signed integer representation:

| Type | Minimum value | Maximum value | Absolute value of MIN_VALUE |
| --- | ---: | ---: | ---: |
| `int`, 32-bit | `-2147483648` | `2147483647` | `2147483648` — exceeds `int` |
| `long`, 64-bit | `-9223372036854775808` | `9223372036854775807` | `9223372036854775808` — exceeds `long` |

The negative range has one more value than the positive range. Therefore:

~~~text
Integer.MIN_VALUE = -2^31
Integer.MAX_VALUE =  2^31 - 1

Long.MIN_VALUE    = -2^63
Long.MAX_VALUE    =  2^63 - 1
~~~

For instance, `|-2147483648| = 2147483648`, yet `int` only holds up to `2147483647`. With ordinary integer arithmetic, the result can **overflow** and wrap around to a negative value. `absExact` reports an error rather than returning a seemingly valid result that is mathematically wrong.

## 3. Comparing `Math.abs` and `Math.absExact`

Both methods produce identical results for every `int` and `long` **except the minimum value of each type**.

| Input | `Math.abs` | `Math.absExact` |
| --- | --- | --- |
| `23` (`int`) | `23` | `23` |
| `-23` (`int`) | `23` | `23` |
| `0` (`int`) | `0` | `0` |
| `Integer.MAX_VALUE` | `2147483647` | `2147483647` |
| `Integer.MIN_VALUE` | `-2147483648` (still negative) | Throws `ArithmeticException` |
| `-23L` (`long`) | `23L` | `23L` |
| `Long.MAX_VALUE` | `9223372036854775807L` | Same value |
| `Long.MIN_VALUE` | `-9223372036854775808L` (still negative) | Throws `ArithmeticException` |

Example:

~~~java
int n = Integer.MIN_VALUE;

System.out.println(Math.abs(n));      // -2147483648
// Math.absExact(n);                   // Throws ArithmeticException
~~~

Because `Math.abs(Integer.MIN_VALUE)` stays negative, never assume `Math.abs(n) >= 0` always holds for `int` or `long`. In algorithms requiring non-negative indices, distances, limits, or counts, this false assumption can cause downstream bugs.

**When to choose which method?**

- Choose `Math.absExact` if the result type must remain `int`/`long` and overflow must be detected explicitly.
- Choose `Math.abs` when you have proven the input cannot be `MIN_VALUE`, or that case is already handled by a specific rule.
- If the mathematical absolute value of `MIN_VALUE` must also be computed successfully, you need a **wider type**, covered in Section 5.

## 4. Syntax, Overloads, and Error Handling

### 4.1. `int`: Overload Returning `int`

~~~java
int a = -15;
int magnitude = Math.absExact(a); // 15
~~~

For the minimum `int`, the method throws an **unchecked exception**:

~~~java
try {
    int magnitude = Math.absExact(Integer.MIN_VALUE);
    System.out.println(magnitude);
} catch (ArithmeticException ex) {
    System.out.println("Cannot represent magnitude as int");
}
~~~

Output:

~~~text
Cannot represent magnitude as int
~~~

### 4.2. `long`: Overload Returning `long`

~~~java
long a = -15L;
long magnitude = Math.absExact(a); // 15L
~~~

For `Long.MIN_VALUE`, it also throws `ArithmeticException`. The `L` suffix makes it clear in source code that the literal is a `long`; a `long` variable or deliberate cast can also be used.

### 4.3. Easily Confused Details

- The two primitive overloads here accept only `int` and `long`. There is no `Math.absExact(float)` or `Math.absExact(double)`; floating-point types use `Math.abs(float/double)` with their own semantics.
- For `byte` or `short` expressions, Java can **widen to `int`** to invoke `absExact(int)`. For instance, `Math.absExact((byte) -128)` returns an `int` with value `128`: the minimum value of `byte` is not `Integer.MIN_VALUE`.
- There is no need to declare `throws ArithmeticException` on the calling method because `ArithmeticException` is unchecked. However, error handling at business boundaries should be in place when overflow can arise from input data.
- Avoid relying on exact wording of `ex.getMessage()`, as messages may vary across implementations. Checking the **exception type** and expected behavior is more reliable.

## 5. When You Need the True Magnitude of `MIN_VALUE`

`absExact` intentionally throws an error because it cannot return a positive result in the same type. If the application truly needs that number, choose an appropriate representation.

### 5.1. `int` Input: Widen to `long` **Before** Taking the Absolute Value

~~~java
int value = Integer.MIN_VALUE;
long magnitude = Math.abs((long) value);

System.out.println(magnitude); // 2147483648
~~~

Reason: `long` can represent every `int` value as well as the magnitude `2147483648`. Cast to `long` **before** calling `Math.abs`. Writing `(long) Math.abs(value)` instead is wrong in this case: `abs` already overflowed in `int`, and casting afterward cannot fix it.

You can also write `Math.absExact((long) value)` because `Integer.MIN_VALUE` lies safely within `long`; the key point remains **widening before the operation**.

### 5.2. `long` Input: Use `BigInteger` When Full Magnitude Is Required

~~~java
long value = Long.MIN_VALUE;
java.math.BigInteger magnitude =
        java.math.BigInteger.valueOf(value).abs();

System.out.println(magnitude); // 9223372036854775808
~~~

Java has no signed primitive integer type wider than `long`. `BigInteger` represents integers with arbitrary precision bounded by available memory, so it returns the exact absolute value of `Long.MIN_VALUE`.

**Do not use** `Math.abs((double) Long.MIN_VALUE)` as a substitute if you need **exact integer values** in general: `double` cannot represent all 64-bit integers accurately, so some inputs can suffer rounding.

## 6. Important Caveat: `absExact` Cannot Fix Prior Overflow

`Math.absExact(x)` only checks **the value `x` it receives**. If the argument expression already overflowed, the method cannot recover the original mathematical result.

For example, suppose you want to compute the absolute distance between two `int` values:

~~~java
int left = Integer.MAX_VALUE; //  2147483647
int right = -2;

// WRONG: left - right is computed as int first,
// overflows to -2147483647, and then absExact returns 2147483647.
int wrongDistance = Math.absExact(left - right);

// RIGHT: widen operands to long before subtracting.
long correctDistance = Math.abs((long) left - right);
// 2147483649
~~~

The mathematical value `2147483647 - (-2) = 2147483649` does not fit in `int`. `left - right` overflows to `-2147483647`; `absExact` sees a valid `int` different from `Integer.MIN_VALUE`, so it cannot know the prior subtraction was wrong.

If the application **must return `int`**, guard the subtraction as well:

~~~java
try {
    int distance = Math.absExact(Math.subtractExact(left, right));
    System.out.println(distance);
} catch (ArithmeticException ex) {
    System.out.println("Distance exceeds int range");
}
~~~

`Math.subtractExact(left, right)` fails immediately when the difference cannot be represented in `int`. `Math.absExact` then checks whether the absolute value is unrepresentable if subtraction succeeds. In this example, the error occurs at **`subtractExact`**.

**Rule for multi-step formulas:** an `Exact` method guarantees only the step it performs, not ordinary integer operations executed before it. For `long` inputs whose difference might exceed `long`, consider `BigInteger.valueOf(a).subtract(BigInteger.valueOf(b)).abs()` to compute the full mathematical magnitude.

## 7. Complete Java 17+ Program — Verified Output

Save the program under the exact name **`AbsExactDemo.java`**. The `try/catch` blocks are only to observe overflow cases; valid cases run normally.

~~~java
import java.math.BigInteger;

public class AbsExactDemo {
    public static void main(String[] args) {
        System.out.println("intPositive=" + Math.absExact(23));
        System.out.println("intNegative=" + Math.absExact(-23));
        System.out.println("intZero=" + Math.absExact(0));
        System.out.println("intMax=" + Math.absExact(Integer.MAX_VALUE));
        System.out.println("longNegative=" + Math.absExact(-23L));
        System.out.println("longMax=" + Math.absExact(Long.MAX_VALUE));

        System.out.println("absIntMin=" + Math.abs(Integer.MIN_VALUE));
        System.out.println("absLongMin=" + Math.abs(Long.MIN_VALUE));

        try {
            Math.absExact(Integer.MIN_VALUE);
            System.out.println("intMin=unexpected");
        } catch (ArithmeticException expected) {
            System.out.println("intMin=ArithmeticException");
        }

        try {
            Math.absExact(Long.MIN_VALUE);
            System.out.println("longMin=unexpected");
        } catch (ArithmeticException expected) {
            System.out.println("longMin=ArithmeticException");
        }

        long intMinMagnitude = Math.abs((long) Integer.MIN_VALUE);
        BigInteger longMinMagnitude = BigInteger.valueOf(Long.MIN_VALUE).abs();
        System.out.println("intMinMagnitude=" + intMinMagnitude);
        System.out.println("longMinMagnitude=" + longMinMagnitude);

        int left = Integer.MAX_VALUE;
        int right = -2;
        int wrongDistance = Math.absExact(left - right);
        long correctDistance = Math.abs((long) left - right);
        System.out.println("wrongDistance=" + wrongDistance);
        System.out.println("correctDistance=" + correctDistance);

        try {
            Math.subtractExact(left, right);
            System.out.println("subtractExact=unexpected");
        } catch (ArithmeticException expected) {
            System.out.println("subtractExact=ArithmeticException");
        }

        System.out.println("checks=" + (
                Math.absExact(-23) == 23
                && Math.absExact(-23L) == 23L
                && intMinMagnitude == 2_147_483_648L
                && longMinMagnitude.equals(new BigInteger("9223372036854775808"))
                && wrongDistance == 2_147_483_647
                && correctDistance == 2_147_483_649L));
    }
}
~~~

Compile and run commands:

~~~bash
javac --release 17 -encoding UTF-8 AbsExactDemo.java
java AbsExactDemo
~~~

`Math.absExact` has been available since Java 15; the example compiled cleanly with both `--release 15` and `--release 17` on JDK 24. The **exact output** is:

~~~text
intPositive=23
intNegative=23
intZero=0
intMax=2147483647
longNegative=23
longMax=9223372036854775807
absIntMin=-2147483648
absLongMin=-9223372036854775808
intMin=ArithmeticException
longMin=ArithmeticException
intMinMagnitude=2147483648
longMinMagnitude=9223372036854775808
wrongDistance=2147483647
correctDistance=2147483649
subtractExact=ArithmeticException
checks=true
~~~

Notice that `wrongDistance` demonstrates an **incorrect result without throwing an exception**: subtraction overflowed before calling `absExact`. `checks=true` verifies the key values presented, including the intentionally wrong result for comparison.

## 8. Safe Usage and Common Mistakes

1. **Assuming `Math.abs(n)` is always non-negative:** false right at `Integer.MIN_VALUE` and `Long.MIN_VALUE`. When a negative result is invalid, use `Math.absExact` to detect it instead of silently keeping a negative number.
2. **Casting after computing:** `(long) Math.abs(Integer.MIN_VALUE)` is still negative. Cast beforehand: `Math.abs((long) value)`.
3. **Believing `absExact` protects the entire formula:** `Math.absExact(a - b)` can still return a wrong result if `a - b` already overflowed. Use `Math.subtractExact` when you want overflow detection in the original type, or widen beforehand to compute a larger result.
4. **Taking `Long.MIN_VALUE` and storing the magnitude back into `long`:** `9223372036854775808` cannot be represented accurately in a signed `long`. Use `BigInteger` if that value is strictly needed.
5. **Catching the exception and silently substituting 0:** this can hide business errors. Deciding whether to report an error, reject input, or use a wider type must be based on data semantics.
6. **Confusing `absExact` with `Math.abs` for floating-point numbers:** `Math.absExact` only has `int` and `long` overloads. `float` and `double` have separate concerns such as `NaN`, infinity, and negative zero.
7. **Skipping minimum-value boundaries in tests:** test suites should cover `0`, `-1`, `1`, `MIN_VALUE + 1`, `MIN_VALUE`, `MAX_VALUE`, as well as intermediate expressions that can overflow.

### Self-Check Rule

Given a `long n` from external data, if `|n|` **must fit in `long`**, call `Math.absExact(n)` and have a strategy to handle `ArithmeticException`. If you must always return the exact magnitude even for `Long.MIN_VALUE`, use `BigInteger.valueOf(n).abs()`.

## Official Documentation

- Oracle Java SE 26 API, `Math.absExact(int)` and `Math.absExact(long)` (`Since: 15`): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html
- Oracle Java SE 26 API, `BigInteger.abs()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html
- Java Language Specification, `4.2.1 Integral Types and Values`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.1
