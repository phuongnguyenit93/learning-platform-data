# Safe Absolute-Value Checks with `Math.absExact` (Java 15+)

This **Hands-on** exercise focuses on a subtle but dangerous bug in Java integer handling: `Math.abs(x)` can return a **negative value** when `x` is the most negative integer. `Math.absExact`, introduced in Java 15 and present in current JDKs, solves this case by **throwing `ArithmeticException` when the absolute value cannot be represented in the result type**. The content below uses supported APIs with standalone examples runnable on Java 17+.

## 1. Objectives and Real-World Problem

After this lesson, you will be able to:

- Explain why `Math.abs(Integer.MIN_VALUE)` and `Math.abs(Long.MIN_VALUE)` do not return a positive number.
- Choose the right `Math.absExact(int)` or `Math.absExact(long)` overload and determine exactly when it throws an exception.
- Write programs that accept boundary values, handle exceptions cleanly, and test outcomes without depending on JVM error message wording.
- Recognize when subtraction/multiplication can **overflow before** `absExact` runs, and know when to widen to `long` or `BigInteger`.
- Distinguish **computing magnitude** from **computing an array/hash bucket index** so `absExact` is not misused.

### Opening Scenario

Suppose a developer wants to convert any signed offset into a non-negative number:

~~~java
int difference = Integer.MIN_VALUE;
int magnitude = Math.abs(difference);
System.out.println(magnitude); // -2147483648: still negative!
~~~

If `magnitude` is then used as an index, length, or time offset, the program can violate invariants the code assumed were guaranteed. The bug is not that `Math.abs` violates its documentation; the cause is that **the mathematical absolute value does not fit in `int`**.

## 2. Why Is There Only One Special Value?

Java's `int` and `long` types use two's-complement signed integer representation. Their ranges are **asymmetric**:

| Type | Minimum Value | Maximum Value | Absolute Value of Minimum |
| --- | ---: | ---: | ---: |
| `int` (32-bit) | -2,147,483,648 (`Integer.MIN_VALUE`) | 2,147,483,647 | 2,147,483,648, **does not fit in `int`** |
| `long` (64-bit) | -9,223,372,036,854,775,808 (`Long.MIN_VALUE`) | 9,223,372,036,854,775,807 | 9,223,372,036,854,775,808, **does not fit in `long`** |

Mathematical example: `|-7| = 7`, `|0| = 0`, but `|-2³¹| = 2³¹` is greater than `Integer.MAX_VALUE = 2³¹ - 1`. When negation overflows, `-Integer.MIN_VALUE` remains `Integer.MIN_VALUE` under Java's fixed-width integer rules. The same applies to `long`.

For **every** `int` other than `Integer.MIN_VALUE`, and **every** `long` other than `Long.MIN_VALUE`, the absolute value fits within the type's representable range. Therefore `absExact` only needs to report overflow at that exact boundary case for each type.

## 3. How Do `Math.abs` and `Math.absExact` Differ?

Standard API in `java.lang.Math` (no import needed):

~~~java
public static int absExact(int a);
public static long absExact(long a);
~~~

*The two lines above are illustrative API signatures only; do not place them inside a class and compile them as custom implementations.*

Rules:

- `a > 0`: returns `a`.
- `a == 0`: returns `0`.
- `a < 0` and not `MIN_VALUE`: returns `-a`.
- `a == Integer.MIN_VALUE` in the `int` overload, or `a == Long.MIN_VALUE` in the `long` overload: throws **`ArithmeticException`**. Returns no value and does not implicitly widen to a larger type.

Comparison table:

| Expression | Result |
| --- | --- |
| `Math.abs(-12)` | `12` |
| `Math.absExact(-12)` | `12` |
| `Math.absExact(0)` | `0` |
| `Math.absExact(Integer.MAX_VALUE)` | `2147483647` |
| `Math.abs(Integer.MIN_VALUE)` | `-2147483648` |
| `Math.absExact(Integer.MIN_VALUE)` | **`ArithmeticException`** |
| `Math.abs(Long.MIN_VALUE)` | `-9223372036854775808L` |
| `Math.absExact(Long.MIN_VALUE)` | **`ArithmeticException`** |
| `Math.absExact((long) Integer.MIN_VALUE)` | `2147483648L`: uses the `long` overload |

**Key characteristic:** `Math.absExact` checks whether **the result can be represented in the input type itself**. It is not arbitrary-precision arithmetic, does not saturate at `MAX_VALUE`, and does not automatically promote `int` to `long`.

## 4. Exercise 1: Running and Comparing at Boundary Values

Create **`AbsExactPractice.java`**:

~~~java
import java.math.BigInteger;

public final class AbsExactPractice {
    private static void printInt(int value) {
        try {
            System.out.printf("int %d -> %d%n", value, Math.absExact(value));
        } catch (ArithmeticException e) {
            System.out.printf("int %d -> OVERFLOW%n", value);
        }
    }

    private static void printLong(long value) {
        try {
            System.out.printf("long %d -> %d%n", value, Math.absExact(value));
        } catch (ArithmeticException e) {
            System.out.printf("long %d -> OVERFLOW%n", value);
        }
    }

    public static void main(String[] args) {
        printInt(0);
        printInt(-27);
        printInt(Integer.MAX_VALUE);
        printInt(Integer.MIN_VALUE);
        printLong(-27L);
        printLong(Long.MIN_VALUE);

        System.out.println("Math.abs(MIN_INT) = "
                + Math.abs(Integer.MIN_VALUE));
        System.out.println("widen int MIN to long = "
                + Math.absExact((long) Integer.MIN_VALUE));
        System.out.println("BigInteger long MIN = "
                + BigInteger.valueOf(Long.MIN_VALUE).abs());
    }
}
~~~

Compile and run with JDK 17 or later (same commands on Linux/macOS and PowerShell):

~~~bash
javac --release 17 AbsExactPractice.java
java AbsExactPractice
~~~

**Exact stdout:**

~~~text
int 0 -> 0
int -27 -> 27
int 2147483647 -> 2147483647
int -2147483648 -> OVERFLOW
long -27 -> 27
long -9223372036854775808 -> OVERFLOW
Math.abs(MIN_INT) = -2147483648
widen int MIN to long = 2147483648
BigInteger long MIN = 9223372036854775808
~~~

This output has been verified by compiling with `--release 17` and running on a modern JDK.

**Reading the output:**

1. `Math.absExact(-27)` computes the same result as `Math.abs(-27)` because `27` fits in both `int` and `long`.
2. On `Integer.MIN_VALUE`/`Long.MIN_VALUE`, `absExact` signals overflow instead of silently returning a negative number.
3. `Math.abs(Integer.MIN_VALUE)` still returns a negative number per the `Math.abs(int)` contract.
4. Casting **before** taking the absolute value: `Math.absExact((long) Integer.MIN_VALUE)` produces `2147483648L`. That value does not fit in `int`, but fits in `long`.
5. `BigInteger.valueOf(Long.MIN_VALUE).abs()` computes the exact absolute value independent of `long` bounds.

Catch `ArithmeticException` at the layer where a meaningful error-handling decision can be made. Do not catch overly broad `Exception` and do not silently return `0` or `Integer.MAX_VALUE` when the business contract requires exact results.

## 5. Choosing Handling Strategy Based on Data Contract

### 5.1. When Results Must Stay Within `int`/`long`

Use `absExact` to **fail fast**:

~~~java
static int requireIntMagnitude(int delta) {
    return Math.absExact(delta);
}

static long requireLongMagnitude(long delta) {
    return Math.absExact(delta);
}
~~~

These two methods are **illustrative snippets** to place inside a class; they are not two standalone programs. If `delta` equals the corresponding `MIN_VALUE`, the call throws `ArithmeticException` to the caller.

When the failure represents invalid business input, you can translate the exception at the API boundary:

~~~java
static int validatedMagnitude(int delta) {
    try {
        return Math.absExact(delta);
    } catch (ArithmeticException cause) {
        throw new IllegalArgumentException(
                "Magnitude does not fit in int range", cause);
    }
}
~~~

Exception translation must be consistent with the contract: if the layer provides a mathematical utility, keeping `ArithmeticException` may make more sense. **Do not assert on `e.getMessage()` of `ArithmeticException`**; the message text is not a stable API contract.

### 5.2. Want to Support `Integer.MIN_VALUE`? Widen to `long` First

~~~java
int x = Integer.MIN_VALUE;
long magnitude = Math.absExact((long) x);
System.out.println(magnitude); // 2147483648
~~~

`(long) x` runs **before** taking the absolute value, so the `absExact(long)` overload is selected. Every `int` has an absolute value that fits in `long`, including `MIN_VALUE`.

The following operations are **not** equivalent:

~~~java
// Wrong: abs(int) already overflowed before widening to long.
long wrong = (long) Math.abs(Integer.MIN_VALUE);

// Right: widen int to long before abs.
long correct = Math.absExact((long) Integer.MIN_VALUE);
~~~

`wrong` is still `-2147483648L`; `correct` is `2147483648L`. If you later narrow `correct` back to `int` via a cast, the value gets truncated incorrectly again. If checked narrowing is needed, use `Math.toIntExact(correct)` and accept the exception when it does not fit in `int`.

### 5.3. Want to Support `Long.MIN_VALUE`? Use `BigInteger`

Java has no wider signed primitive integer type than `long`. When the magnitude of every `long` value must be valid, use:

~~~java
import java.math.BigInteger;

// Inside a method:
long value = Long.MIN_VALUE;
BigInteger magnitude = BigInteger.valueOf(value).abs();
System.out.println(magnitude); // 9223372036854775808
~~~

Calling `magnitude.longValueExact()` will throw `ArithmeticException` because it does not fit in `long`. That is the **right** behavior: to stay exact, keep the result as `BigInteger` (or another suitable representation) rather than forcing it back down. `BigInteger` incurs higher allocation/computation cost than primitives, so use it only when the problem genuinely needs the wider range.

### 5.4. When Input Must Be Non-Negative, Validate the Business Rule First

`Math.absExact` is **not** a non-negativity validator: `Math.absExact(-3)` returns `3`. If `size`, `quantity`, or `timeout` must be non-negative, check the condition explicitly:

~~~java
static int requireNonNegative(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value must be >= 0");
    }
    return value;
}
~~~

For "get the magnitude of a signed offset", `absExact` makes sense; for "reject any negative input", use validation. The two contracts are different.

## 6. A More Dangerous Bug: Subtracting Before Calling `absExact`

`Math.absExact` only checks **the absolute-value operation**. If the inner expression already overflowed, it **cannot recover** the original operands.

Wrong example:

~~~java
int left = Integer.MIN_VALUE;
int right = Integer.MAX_VALUE;

// Wrong: left - right overflows int before Math.absExact receives the result.
int wrongDistance = Math.absExact(left - right);
System.out.println(wrongDistance); // 1, even though the real distance is 4294967295
~~~

Because this `int` subtraction wraps to `1`, `absExact(1)` is completely valid and throws no exception. **No exception thrown does not mean the entire calculation was safe.**

Right for two `int` inputs:

~~~java
int left = Integer.MIN_VALUE;
int right = Integer.MAX_VALUE;

long delta = (long) left - right;
long distance = Math.absExact(delta);

System.out.println(distance); // 4294967295
~~~

Reason: promote at least **one operand to `long` before subtraction**. The largest difference between two `int` values is `4294967295`, which still fits in `long`.

If you must keep the result as `int` and detect overflow:

~~~java
int delta = Math.subtractExact(left, right); // Throws ArithmeticException.
int distance = Math.absExact(delta);
~~~

`Math.subtractExact` prevents silent `int` subtraction overflow, though this approach **rejects** mathematically valid differences that exceed `int` range. Choose the result type based on business rules.

For two `long` inputs, even a `long` difference can overflow `long`. There are two options:

- If the contract restricts results to `long`: use `Math.subtractExact(a, b)` then `Math.absExact(delta)`; whichever step cannot be represented throws `ArithmeticException`.
- If exact distance for **any** pair of `long` values is needed: use `BigInteger.valueOf(a).subtract(BigInteger.valueOf(b)).abs()`.

### Exercise 2: Computing Safe Distance

Create **`SafeDistance.java`**:

~~~java
import java.math.BigInteger;

public final class SafeDistance {
    public static long distance(int left, int right) {
        // Cast before subtraction to prevent int overflow.
        long delta = (long) left - right;
        return Math.absExact(delta);
    }

    public static boolean withinTolerance(
            int left, int right, long tolerance) {
        if (tolerance < 0) {
            throw new IllegalArgumentException("tolerance must be >= 0");
        }
        return distance(left, right) <= tolerance;
    }

    public static BigInteger distance(long left, long right) {
        return BigInteger.valueOf(left)
                .subtract(BigInteger.valueOf(right))
                .abs();
    }

    public static void main(String[] args) {
        System.out.println(distance(
                Integer.MIN_VALUE, Integer.MAX_VALUE));
        System.out.println(withinTolerance(7, 10, 3));
        System.out.println(withinTolerance(7, 10, 2));
        System.out.println(distance(
                Long.MIN_VALUE, Long.MAX_VALUE));
    }
}
~~~

Run:

~~~bash
javac --release 17 SafeDistance.java
java SafeDistance
~~~

Stdout:

~~~text
4294967295
true
false
18446744073709551615
~~~

The last output exceeds `Long.MAX_VALUE`, which is why the `long` overload returns `BigInteger`. This is an example of **two overloads having different return types corresponding to their parameter types**; Java distinguishes overloads by parameter types `(int,int)` and `(long,long)`, not by return type.

## 7. Easily Confused Use Cases

### 7.1. Hash Buckets and Array Indices: Use `floorMod` Instead of `absExact`

Bug-prone code:

~~~java
int index = Math.abs(hash) % bucketCount;
~~~

If `hash == Integer.MIN_VALUE`, `Math.abs(hash)` stays negative; Java's `%` operator can leave a negative remainder, producing a negative index. Replace with:

~~~java
static int bucketIndex(int hash, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException("bucketCount must be positive");
    }
    return Math.floorMod(hash, bucketCount);
}
~~~

With `bucketCount > 0`, the result is in `[0, bucketCount - 1]`, even when `hash` is `Integer.MIN_VALUE`. For example, `Math.floorMod(Integer.MIN_VALUE, 10)` returns `2`.

**Why not `absExact(hash) % bucketCount`?** That would throw an exception on a valid hash (`Integer.MIN_VALUE`), whereas selecting a bucket does not require a mathematical absolute value. `floorMod` expresses the problem accurately.

### 7.2. `byte` and `short` Are Widened to `int`

There is no `Math.absExact(byte)` or `Math.absExact(short)` overload. When passing either type, Java **widens** it to `int`:

~~~java
byte small = Byte.MIN_VALUE;       // -128
int magnitude = Math.absExact(small); // 128: valid in int
byte narrowed = (byte) magnitude;  // -128: narrowing loses value
~~~

Therefore, when your API must return `byte`/`short`, check the range of the **target type** before casting. `absExact` protects the selected overload's type, not every subsequent cast. For `long` to `int`, `Math.toIntExact` is a current option for checked narrowing.

### 7.3. `float` and `double`

`Math.absExact` **has only `int` and `long` overloads**, not `float`/`double`. Use `Math.abs(float)` or `Math.abs(double)` for floating-point absolute values; IEEE 754 `NaN`, infinity, and signed zero follow different contracts. Do not assume integer overflow mechanics apply identically to floating-point numbers.

### 7.4. Do Not Use Exceptions for Normal Control Flow

When `Integer.MIN_VALUE` is a **business error to reject**, `absExact` with a clear exception is appropriate. If `MIN_VALUE` can occur regularly and must be handled accurately, choose `long` or `BigInteger` **from the start** rather than frequently throwing and catching exceptions. Both cost and API semantics will be cleaner.

## 8. Framework-Free Boundary Testing

A good test verifies both *normal values* and *the right exception type*, while remaining independent of execution timing or exception message text.

Create **`AbsExactBoundaryTest.java`**:

~~~java
public final class AbsExactBoundaryTest {
    private static int passed;

    private static void equal(long expected, long actual) {
        if (expected != actual) {
            throw new AssertionError(
                    "expected " + expected + ", got " + actual);
        }
        passed++;
    }

    private static void overflow(Runnable action) {
        try {
            action.run();
        } catch (ArithmeticException expected) {
            passed++;
            return;
        }
        throw new AssertionError("Expected ArithmeticException");
    }

    public static void main(String[] args) {
        equal(0, Math.absExact(0));
        equal(27, Math.absExact(-27));
        equal(Integer.MAX_VALUE,
                Math.absExact(-Integer.MAX_VALUE));
        overflow(() -> Math.absExact(Integer.MIN_VALUE));

        equal(Long.MAX_VALUE,
                Math.absExact(-Long.MAX_VALUE));
        overflow(() -> Math.absExact(Long.MIN_VALUE));

        equal(2147483648L,
                Math.absExact((long) Integer.MIN_VALUE));
        equal(4294967295L,
                Math.absExact((long) Integer.MIN_VALUE
                        - Integer.MAX_VALUE));

        System.out.println(passed + " checks passed");
    }
}
~~~

Run:

~~~bash
javac --release 17 AbsExactBoundaryTest.java
java AbsExactBoundaryTest
~~~

Stdout:

~~~text
8 checks passed
~~~

If using **JUnit Jupiter** in an application with the appropriate test dependency, two key cases can be expressed with the snippet below (in a test class with `@Test` and static imports):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AbsExactJUnitTest {
    @Test
    void normalCases() {
        assertEquals(0, Math.absExact(0));
        assertEquals(27, Math.absExact(-27));
        assertEquals(Integer.MAX_VALUE,
                Math.absExact(-Integer.MAX_VALUE));
    }

    @Test
    void minimumValuesThrow() {
        assertThrows(ArithmeticException.class,
                () -> Math.absExact(Integer.MIN_VALUE));
        assertThrows(ArithmeticException.class,
                () -> Math.absExact(Long.MIN_VALUE));
    }

    @Test
    void wideningBeforeAbsSupportsIntMinimum() {
        assertEquals(2147483648L,
                Math.absExact((long) Integer.MIN_VALUE));
    }
}
~~~

This is **test source requiring JUnit Jupiter on the test classpath**, not standalone Java SE. When writing tests in real projects, include both `Math.absExact` and `Math.abs` variants in the same suite only when the task needs to compare the two contracts; avoid meaningless test duplication.

### Recommended Test Matrix

| Category | Input Value | Expectation |
| --- | --- | --- |
| Zero | `0` | `0` |
| Normal positive | `27` | `27` |
| Normal negative | `-27` | `27` |
| Positive `int` boundary | `Integer.MAX_VALUE` | Returns value unchanged |
| Near negative `int` boundary | `Integer.MIN_VALUE + 1` | `Integer.MAX_VALUE` |
| Minimum `int` | `Integer.MIN_VALUE` | `ArithmeticException` |
| Near negative `long` boundary | `Long.MIN_VALUE + 1` | `Long.MAX_VALUE` |
| Minimum `long` | `Long.MIN_VALUE` | `ArithmeticException` |
| Widen before operation | `(long) Integer.MIN_VALUE` | `2147483648L` |
| Extreme `int` pair difference | `(long) MIN_INT - MAX_INT` | Absolute value equals `4294967295L` |

When testing compound arithmetic, test both **overflow in operators preceding `absExact`** and **overflow at `absExact` itself**; they are two distinct failure modes.

## 9. Common Mistakes and Fixes

| Pattern / Issue | Risk | Fix |
| --- | --- | --- |
| `Math.abs(Integer.MIN_VALUE)` assuming non-negative output | Receives negative number | `Math.absExact` if `int` is required, or widen to `long` to accept MIN |
| `Math.absExact(a - b)` when `a,b` are `int` | Subtraction already overflowed; wrong result with no exception | `Math.absExact((long) a - b)` |
| `Math.absExact(Math.subtractExact(a,b))` when all `int` distances are required | Throws on mathematical distance > MAX_INT | Change return type to `long` |
| `Math.absExact(leftLong - rightLong)` | `long` difference can overflow before `absExact` | `Math.subtractExact` to fail fast; `BigInteger` if all distances needed |
| `(long) Math.abs(intValue)` | Cast happens after overflow | `Math.absExact((long) intValue)` |
| `(byte) Math.absExact(byteValue)` | Narrowing corrupts result even though `absExact` succeeded | Keep `int` or check `byte` range before casting |
| `Math.absExact(hash) % n` | A valid hash can trigger an exception | `Math.floorMod(hash, n)` with `n > 0` |
| `catch (ArithmeticException e) { return 0; }` | Turns unrepresentable data into a valid zero | Propagate or map the error per API contract |
| Matching full exception message text | Message is not a stable contract | Assert **exception type** and throw conditions |
| Using `BigInteger` but calling `longValue()` unconditionally | Can silently lose high bits beyond `long` range | Keep `BigInteger`; if converting, use `longValueExact()` |
| Expecting `absExact` to clamp or saturate | API does not perform saturation | Implement explicit saturation separately, only when business rules allow |

## 10. Extended Exercises with Guided Answers

1. **Exercise 1 — Boundary Comparison.** Run `Math.abs(Integer.MIN_VALUE)` and `Math.absExact(Integer.MIN_VALUE)`. Explain why one returns a negative number while the other throws an exception. **Answer:** the absolute value `2³¹` lies outside `int` range; `abs` returns the overflowed result while `absExact` detects it.
2. **Exercise 2 — Lossless Magnitude.** Write `long magnitude(int x)` accepting every `int`. **Core answer:** `return Math.absExact((long) x);`. Verify `Integer.MIN_VALUE` returns `2147483648L`.
3. **Exercise 3 — Preventing Overflow Before `absExact`.** Compute the distance between `Integer.MIN_VALUE` and `Integer.MAX_VALUE`. **Answer:** cast one operand to `long` before subtraction, then take the absolute value to get `4294967295L`.
4. **Exercise 4 — General `long` Distance.** Write a function accepting any two `long` values without losing precision. **Core answer:** `BigInteger.valueOf(a).subtract(BigInteger.valueOf(b)).abs()`; the extreme boundary pair gives `18446744073709551615`.
5. **Exercise 5 — Bucket Index.** With `hash = Integer.MIN_VALUE` and `bucketCount = 10`, why is `Math.abs(hash) % 10` wrong? **Answer:** `Math.abs` returns a negative value; use `Math.floorMod(hash, 10)` to get index `2`.
6. **Exercise 6 — API Contract.** A system allows only an `int` magnitude. What should it do upon receiving `Integer.MIN_VALUE`? **Answer:** intentionally reject via `ArithmeticException`/domain error; do not return a negative number or silently substitute `MAX_INT`.

## 11. Takeaways for Production Systems

- `Math.absExact` is **overflow-checked absolute value** for `int` and `long`, available from Java 15 onward.
- The exception-triggering input is **exactly one value** per overload: `Integer.MIN_VALUE` or `Long.MIN_VALUE`.
- To return the magnitude of **any `int`**, widen to `long` **before** the operation.
- To compute the full magnitude/difference of **any `long`**, use `BigInteger`.
- To protect compound expressions, guard **all intermediate operations**; `absExact` cannot fix overflow that already occurred.
- For non-negative bucket indices, prefer `floorMod` and validate a positive bucket count.
- Test normal values, extremes, and exceptions; do not rely on exception message strings. When compiling with a newer JDK for a product targeting a lower Java baseline, use `javac --release <supported_version>` and run tests on the minimum runtime. The examples here use `--release 17`.

## 12. Authoritative References

- [Oracle Java SE 25 — `Math.absExact`, `abs`, `subtractExact`, and `floorMod`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html)
- [Oracle Java SE 17 — `Math.absExact`, noting `Since: 15`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html)
- [Java Language Specification — `4.2.1 Integral Types and Values`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.1)
- [Oracle Java SE 25 — `BigInteger.abs`, `valueOf`, `longValueExact`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html)
