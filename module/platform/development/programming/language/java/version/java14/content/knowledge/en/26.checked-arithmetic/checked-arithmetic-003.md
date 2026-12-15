# `StrictMath` `negateExact` Additions — Integer Negation and Overflow Detection (Java 14+)

## 1. The problem: negating a value without silent corruption

Negating an integer means turning `x` into `-x`. In Java, the usual way is the unary `-` operator:

```java
int delta = -125;
int reversed = -delta;   // 125
```

This works in most cases. However, for fixed-width signed integer types `int` and `long`, there is **a single negative value that cannot be negated to a positive number of the same type**: `MIN_VALUE`. Java's `-` operator **does not automatically throw an exception when the result is out of range**; the result overflows under signed integer arithmetic.

Example:

```java
int x = Integer.MIN_VALUE;
int wrong = -x;
System.out.println(wrong == Integer.MIN_VALUE); // true
```

`wrong` remains negative even though the code intended to flip it to positive. If this data represents money, quantities, deltas, or sequence numbers, the bug can propagate through many subsequent calculations.

To detect rather than silently accept an overflowed result, Java provides:

```java
int safe = StrictMath.negateExact(x); // ArithmeticException if x = MIN_VALUE
```

**Main topic:** the two overloads `StrictMath.negateExact(int)` and `StrictMath.negateExact(long)` were **added to `StrictMath` in Java 14**. They **still exist in modern Java APIs** and are neither preview nor legacy features. This lesson explains the mechanism, boundary cases, differences from `Math.negateExact` and the `-` operator, data-type issues, testing, and business usage.

### Learning objectives

- Know when **negation can overflow**, and why it only overflows at `MIN_VALUE`.
- Use both signatures `StrictMath.negateExact(int)` and `StrictMath.negateExact(long)` properly.
- Understand `ArithmeticException` and how to handle it at the appropriate layer.
- Distinguish `-x`, `Math.negateExact(x)`, `StrictMath.negateExact(x)`, and `Math.subtractExact(0, x)`.
- Understand why **casting before** vs. **casting after** negation can produce completely different results.
- Know when to switch to `long` or `BigInteger` because the result is not representable in the original type.
- Work through a standalone Java 17+ example that has been compiled and verified.

## 2. Why do signed integers have one value that cannot be negated?

Java uses **two's complement** representation for signed integer types. Their range is asymmetric:

| Type | Bits | Minimum value | Maximum value |
| --- | ---: | ---: | ---: |
| `int` | 32 | `-2_147_483_648` (`Integer.MIN_VALUE`) | `2_147_483_647` (`Integer.MAX_VALUE`) |
| `long` | 64 | `-9_223_372_036_854_775_808L` (`Long.MIN_VALUE`) | `9_223_372_036_854_775_807L` (`Long.MAX_VALUE`) |

For `int`, the mathematical opposite of `-2_147_483_648` is `+2_147_483_648`. However, `+2_147_483_648` is **one greater than `Integer.MAX_VALUE`**, so no `int` value can represent the result.

Similarly, the opposite of `Long.MIN_VALUE` is `9_223_372_036_854_775_808`, exceeding the `long` limit. Every other negative number has an opposite within the representable range. Therefore:

> **For `int` and `long`, `negateExact` only throws `ArithmeticException` when the argument equals the `MIN_VALUE` of that type.**

### Testing with the ordinary `-` operator

```java
int smallest = Integer.MIN_VALUE;
int wrapped = -smallest;

// Still equals -2_147_483_648 due to overflow in int arithmetic.
System.out.println(wrapped == smallest); // true
```

This is Java arithmetic semantics, not a JVM bug. Java **does not automatically enable "checked arithmetic" for the `-` operator** at runtime. If application logic requires exact results within `int`/`long` bounds, use `negateExact` instead of expecting `-` to catch errors automatically.

### Values that do not overflow

| Input | Call | Result |
| --- | --- | --- |
| `-125` as `int` | `StrictMath.negateExact(-125)` | `125` |
| `125` as `int` | `StrictMath.negateExact(125)` | `-125` |
| `0` as `int` | `StrictMath.negateExact(0)` | `0` |
| `Integer.MAX_VALUE` | `StrictMath.negateExact(Integer.MAX_VALUE)` | `-2_147_483_647` |
| `Integer.MIN_VALUE` | `StrictMath.negateExact(Integer.MIN_VALUE)` | Throws `ArithmeticException` |
| `-9_000_000_000L` | `StrictMath.negateExact(-9_000_000_000L)` | `9_000_000_000L` |
| `Long.MAX_VALUE` | `StrictMath.negateExact(Long.MAX_VALUE)` | `-9_223_372_036_854_775_807L` |
| `Long.MIN_VALUE` | `StrictMath.negateExact(Long.MIN_VALUE)` | Throws `ArithmeticException` |

**No "negative zero" in `int`/`long`:** `StrictMath.negateExact(0)` remains `0`. The signed zero concept from `float`/`double` does not apply to this API.

## 3. Signatures and contract of the two methods

In current `java.lang.StrictMath`:

```java
public static int negateExact(int a)
public static long negateExact(long a)
```

**Characteristics:**

1. Both are **`static` methods**, called via the `StrictMath` class; do not instantiate `new StrictMath()`.
2. `negateExact(int)` takes `int` and returns **`int`**.
3. `negateExact(long)` takes `long` and returns **`long`**.
4. The result is the **exact negation** of the argument if it fits within that type's range.
5. If the result is out of range, the method **throws `java.lang.ArithmeticException`**.
6. There is no special fallback or sentinel value on overflow.
7. There are no overloads accepting `float`, `double`, or `BigInteger`; use an appropriate API if the data has those types.
8. Both methods are marked **`Since: 14`** in Oracle Java 14 documentation and newer Java releases.

Example:

```java
int a = StrictMath.negateExact(-12);    // 12
long b = StrictMath.negateExact(-12L); // 12L
```

Overload selection depends on the **type of the expression passed in**. The `L` suffix in `-12L` gives the argument type `long`. In simple examples the values match; for values beyond `int` range, the type distinction is essential.

### Why add new methods in `StrictMath` when `Math.negateExact` already existed?

`java.lang.Math.negateExact(int/long)` has existed since **Java 8**. Java 14 added the corresponding methods to **`StrictMath`**—including `negateExact`, `incrementExact`, and `decrementExact`—to make the checked arithmetic API more consistent between the two classes.

For **exact integer negation**, `Math.negateExact(x)` and `StrictMath.negateExact(x)` have the **same result and exception requirements**. There is no special "strict floating-point" benefit to choosing `StrictMath.negateExact`, because these operate on `int`/`long`, not floating-point math.

**Which API should you use?**

- In codebases already using `StrictMath` or following a project library convention: `StrictMath.negateExact` is an official API and completely appropriate.
- In ordinary code already using `Math`: `Math.negateExact` is also valid; there is no need to migrate all code to `StrictMath` just for overflow checking.
- More important than the class name is **using a checked arithmetic method when data requires exact results**.

Do not attribute "safer overflow handling" to `StrictMath.negateExact` over `Math.negateExact`; both satisfy the exact same integer arithmetic contract.

## 4. Direct comparison with similar operations

| Expression | Behavior when `x = Integer.MIN_VALUE` | Meaning |
| --- | --- | --- |
| `-x` | Does not throw; wraps to `Integer.MIN_VALUE` | Ordinary unary minus operator, **unchecked** |
| `StrictMath.negateExact(x)` | Throws `ArithmeticException` | **Overflow-checked** negation, Java 14+ for StrictMath |
| `Math.negateExact(x)` | Throws `ArithmeticException` | Same semantics, in Math since Java 8 |
| `Math.subtractExact(0, x)` | Throws `ArithmeticException` | Overflow-checked subtraction; mathematically `0 - x` |
| `Math.abs(x)` | Returns `Integer.MIN_VALUE` | Absolute value is **not** negation; still has overflow edge case |
| `~x + 1` | Wraps to `Integer.MIN_VALUE` | Two's complement identity, **does not** replace checked arithmetic |

**Do not write `-x` followed by `if (result < 0)`** to detect overflow. For example, if `x` is positive, a negative result is normal; if `x` is negative, a positive result is normal except at MIN. A simple sign comparison is not a general overflow check.

If you want to handle the error **before** negation, you can explicitly check `x == Integer.MIN_VALUE` or `x == Long.MIN_VALUE`, though `negateExact` expresses intent more concisely and avoids type mix-ups. Separate pre-checks are only needed when the application wants a custom business error message or needs a boundary condition for another API.

### Difference between `negateExact` and `abs`

`negateExact(x)` always flips the sign: positive becomes negative and negative becomes positive. `abs(x)` turns negative numbers positive but **keeps positive numbers unchanged**, so it is not an equivalent operation.

Example:

```java
int x = 5;
System.out.println(StrictMath.negateExact(x)); // -5
System.out.println(Math.abs(x));               // 5
```

If the goal is "reverse the sign of an amount," use `negateExact`. If the goal is "magnitude of an amount," that is an `abs` problem requiring an API chosen for its own overflow behavior; do not substitute `negateExact` mechanically.

## 5. Complete Java 17+ program and verified output

Create the file **`StrictNegateExactDemo.java`** as shown below. The program checks normal values, zero, MAX_VALUE, MIN_VALUE, wrapped `-` operator, widening issues, `BigInteger`, and `Math` parity.

```java
import java.math.BigInteger;

public class StrictNegateExactDemo {
    private static boolean rejectsIntMin() {
        try {
            StrictMath.negateExact(Integer.MIN_VALUE);
            return false;
        } catch (ArithmeticException expected) {
            return true;
        }
    }

    private static boolean rejectsLongMin() {
        try {
            StrictMath.negateExact(Long.MIN_VALUE);
            return false;
        } catch (ArithmeticException expected) {
            return true;
        }
    }

    private static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        int negative = -125;
        int positive = StrictMath.negateExact(negative);
        long reversed = StrictMath.negateExact(-9_000_000_000L);

        int overflowWrap = -Integer.MIN_VALUE;
        long widenedFirst =
                StrictMath.negateExact((long) Integer.MIN_VALUE);
        BigInteger widenedLong =
                BigInteger.valueOf(Long.MIN_VALUE).negate();

        check(positive == 125, "int negate");
        check(reversed == 9_000_000_000L, "long negate");
        check(StrictMath.negateExact(0) == 0, "zero int");
        check(StrictMath.negateExact(0L) == 0L, "zero long");

        check(StrictMath.negateExact(Integer.MAX_VALUE)
                == -Integer.MAX_VALUE, "int max");
        check(StrictMath.negateExact(Long.MAX_VALUE)
                == -Long.MAX_VALUE, "long max");

        check(rejectsIntMin(), "int min must throw");
        check(rejectsLongMin(), "long min must throw");
        check(overflowWrap == Integer.MIN_VALUE,
                "unary minus must wrap");

        check(widenedFirst == 2_147_483_648L,
                "widen before negate");
        check(widenedLong.toString()
                .equals("9223372036854775808"),
                "big integer");

        check(StrictMath.negateExact(negative)
                == Math.negateExact(negative),
                "Math equivalence");
        check(StrictMath.negateExact(-9_000_000_000L)
                == Math.negateExact(-9_000_000_000L),
                "Math long equivalence");
        check(StrictMath.negateExact(-125)
                == Math.subtractExact(0, -125),
                "subtract identity");

        System.out.println("intNegated=" + positive);
        System.out.println("longNegated=" + reversed);
        System.out.println("zero=" + StrictMath.negateExact(0));
        System.out.println("intMinThrows=" + rejectsIntMin());
        System.out.println("longMinThrows=" + rejectsLongMin());
        System.out.println("plainUnaryMinusWraps="
                + (overflowWrap == Integer.MIN_VALUE));
        System.out.println("widenBeforeNegate=" + widenedFirst);
        System.out.println("longMinBigIntegerNegated="
                + widenedLong);
        System.out.println("sameAsMath=true");
    }
}
```

**Compile and run:**

```bash
javac --release 17 -encoding UTF-8 StrictNegateExactDemo.java
java StrictNegateExactDemo
```

**Exact standard output verified on OpenJDK 21:**

```text
intNegated=125
longNegated=9000000000
zero=0
intMinThrows=true
longMinThrows=true
plainUnaryMinusWraps=true
widenBeforeNegate=2147483648
longMinBigIntegerNegated=9223372036854775808
sameAsMath=true
```

The program runs all `check(...)` assertions before printing results. Any failing condition throws `AssertionError` instead of continuing as if everything were valid.

**Version verification:** The file compiles cleanly with `javac --release 17`; the same source also compiles cleanly with `javac --release 14` on the test JDK. This matches the `Since: 14` documentation of `StrictMath.negateExact`. This guide uses Java 17+ as a current, stable environment; `--enable-preview` is not needed.

### 5.1. Lines `intNegated` and `longNegated`

- `StrictMath.negateExact(-125)` returns `125`.
- `StrictMath.negateExact(-9_000_000_000L)` returns `9_000_000_000L`.
- The `L` suffix on the second literal selects the `long` overload; this value exceeds `Integer.MAX_VALUE` and cannot be represented as `int`.

### 5.2. Lines `intMinThrows` and `longMinThrows`

The two helpers call `StrictMath.negateExact(Integer.MIN_VALUE)` and `StrictMath.negateExact(Long.MIN_VALUE)` inside a `try` block. If `ArithmeticException` is caught as expected, the helper returns `true`. Do not match `exception.getMessage()` verbatim because error messages can vary across implementations.

### 5.3. Line `plainUnaryMinusWraps`

`-Integer.MIN_VALUE` uses the `-` operator without calling any overflow-checked API. The result still equals `Integer.MIN_VALUE`, which the program confirms using `==`. This is the exact scenario where `negateExact` prevents silent corruption.

### 5.4. Lines `widenBeforeNegate` and `longMinBigIntegerNegated`

- Widening `Integer.MIN_VALUE` to `long` **before negating** produces `2_147_483_648L`, which fits within `long` and succeeds.
- For `Long.MIN_VALUE`, there is no signed primitive integer type wider than `long`; convert to `BigInteger` **before negating** to obtain `9_223_372_036_854_775_808` accurately.

### 5.5. `sameAsMath=true`

The program verifies that `StrictMath.negateExact` equals `Math.negateExact` for both `int` and `long`, and also checks `Math.subtractExact(0, x)` for the normal `int` case. This printed line is a conclusion after **the relevant assertions pass**, not proof that all library calls across all number types are identical.

## 6. Casting before or after: a difference that determines correctness

This is a very easy pitfall with operators and exact methods.

### Correct way when the result exceeds `int` but fits `long`

```java
int min = Integer.MIN_VALUE;

// Cast int to long BEFORE overload resolution.
long correct = StrictMath.negateExact((long) min);

// correct == 2147483648L.
```

Casting `(long) min` gives the expression type `long`; the compiler picks `StrictMath.negateExact(long)`. `-(-2_147_483_648L)` fits within `long`, so it succeeds.

### Wrong way: calling the `int` overload and casting to `long` afterward

```java
int min = Integer.MIN_VALUE;

// ArithmeticException occurs BEFORE the outer cast.
long impossible = (long) StrictMath.negateExact(min);
```

`StrictMath.negateExact(min)` must finish evaluating **before** casting its result to `long`. Because the `int` overload throws `ArithmeticException`, the cast is never executed.

### Cannot arbitrarily cast back to `int`

```java
long widened = StrictMath.negateExact(
        (long) Integer.MIN_VALUE); // 2147483648L

int wrappedAgain = (int) widened; // back to Integer.MIN_VALUE
```

Casting from `long` to `int` can **truncate high-order bits** without detecting overflow. To explicitly enforce "the result must fit in `int`," use:

```java
int checked = Math.toIntExact(widened);
// ArithmeticException because 2147483648L exceeds int.
```

**Rule:** If the domain requires storing in `int`, you cannot "fix" `Integer.MIN_VALUE` by widening and casting back. If the domain truly needs to hold a positive opposite larger than `int`, the **target data type must be `long`** or a wider type.

## 7. What is special about `byte`, `short`, and `char`?

`StrictMath` only provides overloads for **`int`** and **`long`**. In Java, `byte`, `short`, and `char` are normally **promoted** to `int` before arithmetic operations.

```java
byte b = Byte.MIN_VALUE;        // -128
int result = StrictMath.negateExact(b); // 128
```

This is a valid illustrative snippet inside a method body. There is no `StrictMath.negateExact(byte)`. The compiler selects `negateExact(int)`, and `-128` fits easily inside `int`, so `128` is the exact result.

If you then store the result back into a `byte`:

```java
byte again = (byte) result; // -128 due to narrowing cast
```

you lose the positive value `128`. **The exception check in `negateExact(int)` does not protect a subsequent narrowing cast.** If you need a range check for `byte`/`short`, use an explicit range condition before casting to that narrower type.

For `char`, the initial value is non-negative; `StrictMath.negateExact(charValue)` goes through the `int` overload and can return a negative number. Do not assume that result is representable as a `char`.

### What about `float` and `double`?

There is no `StrictMath.negateExact(float)` or `StrictMath.negateExact(double)`. Those types have their own sign, zero, and overflow rules; `-value` on `double` is not equivalent to the overflow-checking contract of `int`/`long`.

Do not cast a floating-point number to `int` just to use `negateExact`: converting floating-point to integer can drop fractional parts or trigger different conversion rules. Choose the API based on the **problem's data types and precision requirements**, not just the name "negate."

## 8. When should you switch to `BigInteger`?

If you need the exact negation of **`Long.MIN_VALUE`**, no `StrictMath.negateExact` overload can return a `long`. In that case, switch to `java.math.BigInteger`:

```java
import java.math.BigInteger;

// Snippet inside a method:
BigInteger value = BigInteger.valueOf(Long.MIN_VALUE);
BigInteger opposite = value.negate();
System.out.println(opposite); // 9223372036854775808
```

Be sure to **convert to `BigInteger` before negating**. If you write:

```java
long broken = -Long.MIN_VALUE;
BigInteger tooLate = BigInteger.valueOf(broken);
```

then `broken` has already wrapped to `Long.MIN_VALUE`. `BigInteger.valueOf(broken)` receives **the already corrupted value** and cannot guess that you wanted a number larger than `Long.MAX_VALUE`.

**How `BigInteger` differs from `negateExact` in result/contract:**

- `StrictMath.negateExact(long)` returns `long` or throws if the opposite exceeds range.
- `BigInteger.negate()` returns a new `BigInteger` representing the exact opposite, not limited to 64 bits.
- Memory/CPU cost and storage/serialization for `BigInteger` differ from primitive `long`.

If using `BigInteger` to handle edge cases, design the system's interfaces/contracts for the new type; do not just change one line while keeping `long` storage fields.

### Representing money with fractional parts

For monetary amounts in smallest integer units (e.g., cents), `long` and `negateExact` can work well when bounds are clearly designed. If the domain requires exact decimal money with scale/rounding, `BigDecimal.negate()` is a related choice for **a different problem**: it does not replace `int`/`long` range rules, and `double` should never be used as the default exact money type.

## 9. Practical application: reversing a transaction without hiding bad data

Suppose a system stores **monetary deltas as `long`**. Positive values represent credits, negative values represent debits. When creating a reversal entry, we need the exact opposite:

```java
// Snippet inside a service class.
static long reversedAmount(long originalMinorUnits) {
    return StrictMath.negateExact(originalMinorUnits);
}
```

If `originalMinorUnits == Long.MIN_VALUE`, the method throws `ArithmeticException` instead of returning a negative number as if it had "reversed" successfully.

When updating a balance, overflow-checked addition is also needed:

```java
// Snippet: oldBalance and originalAmount have type long.
long reversal = StrictMath.negateExact(originalAmount);
long newBalance = Math.addExact(oldBalance, reversal);

// Persist state only after both operations succeed.
saveBalance(newBalance);
```

`saveBalance` is a **hypothetical business method**; this snippet is not a standalone program. It illustrates placing exception-throwing operations **before** state-persisting operations.

**Important point:** `negateExact` only protects the **negation operation itself**; it does not automatically protect balance addition, database storage, or transactions. If addition can also overflow, use `Math.addExact` or `StrictMath.addExact` per project conventions. Database writes require separate transaction/rollback mechanisms—never treat `ArithmeticException` as a transaction manager.

### Do not write state before safe computation

A risky design pattern:

```java
// Anti-pattern pseudocode, not a complete class.
savePartialState();
long reversal = StrictMath.negateExact(originalAmount);
```

If `negateExact` throws, the application may leave previously mutated state behind. Compute/validate required values first, and only then initiate side effects or use transactions to ensure business-rule rollback.

### Returning errors appropriate for the application layer

Example:

```java
// Snippet inside a service.
try {
    long reversal = StrictMath.negateExact(originalAmount);
    persistReversal(reversal);
} catch (ArithmeticException failure) {
    throw new IllegalArgumentException(
            "Cannot negate transaction with current value",
            failure);
}
```

`persistReversal` and `originalAmount` are defined in the real service. Wrapping preserves the **cause** so logs remain traceable, but **do not catch `ArithmeticException` around an overly broad block** assuming every occurrence came from `negateExact`: across multiple operations, the error could originate elsewhere.

If invalid input arrives, the validation layer can reject early per contract. If an invariant-impossible state is reached, record it as a data quality issue or bug instead of silently substituting a fallback value.

## 10. Strategies for handling `ArithmeticException`

`ArithmeticException` is an **unchecked exception** (extending `RuntimeException`), so Java does not force `throws` or `catch`. However, not being required to catch it does not mean the error is unimportant.

Three common approaches:

### A. Let the exception propagate to a responsible handler

If negation is an invariant of the logic with no valid fallback, let `ArithmeticException` propagate. The request/job boundary can log safely with context, return an appropriate error code, and avoid committing incomplete state.

### B. Catch and translate to a domain error with cause

If an input can legitimately be rejected due to domain limits, catch and wrap with a clear message, **always preserving the cause**. Do not create a new exception using only `e.getMessage()`, which discards the original stack trace.

### C. Switch to a wider type as required

If `Integer.MIN_VALUE` is a valid input and its positive opposite must be stored, use `long` **before negation**. If `Long.MIN_VALUE` must also be negated, use `BigInteger`. This is a **domain decision** about result types, not a way to "suppress errors."

**Avoid:**

- Catching the exception and returning `0` as if a valid result were computed.
- Returning the `MIN_VALUE` input as if negation succeeded.
- Arbitrarily adding or subtracting 1 to dodge the threshold without a business rule.
- Logging a message string while dropping the `Throwable`/cause.
- Relying on fixed exception messages like `"integer overflow"` or `"long overflow"` for control flow. Message text is not a stable business interface; test the **exception type**.

## 11. How to write tests for `StrictMath.negateExact`

The crux of checked arithmetic is **boundary testing**, not just testing average values. A test suite should include:

| Test group | `int` | `long` | Expected |
| --- | --- | --- | --- |
| Normal negative | `-125` | `-9_000_000_000L` | Exact positive result |
| Normal positive | `125` | `9_000_000_000L` | Exact negative result |
| Zero | `0` | `0L` | Returns 0, no exception |
| MIN_VALUE | `Integer.MIN_VALUE` | `Long.MIN_VALUE` | Throws `ArithmeticException` |
| MAX_VALUE | `Integer.MAX_VALUE` | `Long.MAX_VALUE` | Returns negative, no exception |
| Compare `Math.negateExact` | A few valid values | A few valid values | Same results and semantics |
| Widen before negate | `(long) Integer.MIN_VALUE` | `BigInteger.valueOf(Long.MIN_VALUE)` | Produces wider result |
| Narrow after negate | Cast `long` to `int` | — | Must check range if exact result required |

### Useful properties for automation

For every `int x` other than `Integer.MIN_VALUE`:

```java
StrictMath.negateExact(
        StrictMath.negateExact(x)) == x
```

Because the first negation returns a valid value (other than `Integer.MIN_VALUE`), the second returns to the input. For `x = Integer.MIN_VALUE`, the very first call must **throw an exception** rather than entering the comparison.

The same holds for `long x` other than `Long.MIN_VALUE`.

You can test "double negation returns to the start" over many random inputs, but **you must test the boundary points explicitly**. Pure random testing is virtually guaranteed to miss `MIN_VALUE` in a 32/64-bit space.

### Ensure tests distinguish the operator from the API

A test that only checks:

```java
assert StrictMath.negateExact(-1) == 1;
```

cannot detect if a developer accidentally replaced it with `-x`, because both return 1 on normal inputs. The most critical test is that **`MIN_VALUE` must throw `ArithmeticException`**.

You can use JUnit if the project has a test framework, though the complete program in Section 5 needs no external dependencies and verifies the same core properties with `AssertionError`. `-ea` is not needed because `check(...)` is an explicit method call, not Java's `assert` keyword.

## 12. Reading and choosing overloads when type inference confuses

`StrictMath.negateExact` selects its overload based on the argument expression **before the method call**, not on the left-hand variable type receiving the result.

```java
int a = -10;
long resultA = StrictMath.negateExact(a);     // picks int, then widens to long
long resultB = StrictMath.negateExact((long) a); // picks long
```

Both produce 10 because `-10` is safe in both types. However, when `a = Integer.MIN_VALUE`, `resultA` throws while `resultB` returns `2_147_483_648L`.

### Literals and compound expressions

```java
int x = 3;
long y = StrictMath.negateExact(x + 1L); // x + 1L is long
```

The expression `x + 1L` has type `long` via *binary numeric promotion*, selecting the `long` overload. However, if `x + 1` **overflows in `int` before the call**, `negateExact` only sees the **already overflowed value** and has no way to recover the original operands.

Example:

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;        // Integer.MIN_VALUE
// StrictMath.negateExact(wrapped) throws ArithmeticException.
// It only catches badness at the negation step, not the prior overflowing addition.
```

To detect addition overflow right where it happens:

```java
int checkedSum = Math.addExact(max, 1); // ArithmeticException
```

**Rule:** check overflow on **every operation that must be exact**, not only at the final step. `negateExact` cannot "clean up" or detect errors that already occurred upstream.

## 13. `StrictMath.negateExact` does not solve every arithmetic requirement

| Problem | Appropriate choice | Why |
| --- | --- | --- |
| Negate `int`/`long` and throw on overflow | `StrictMath.negateExact` or `Math.negateExact` | Exact checked negation contract |
| Add/subtract/multiply integers and throw on overflow | `Math.addExact`, `subtractExact`, `multiplyExact` or `StrictMath` equivalents | Checks at each operation |
| Convert `long` to `int` and throw if out of range | `Math.toIntExact` | Checks narrowing conversion |
| Negate `Long.MIN_VALUE` into an exact positive number | `BigInteger.valueOf(x).negate()` | Result exceeds `long` range |
| Negate exact decimal money | `BigDecimal.negate()` when domain fits | Avoid floating-point for decimal-exact money |
| Intentional wraparound integer arithmetic | Ordinary integer operators per code contract | No need for `negateExact` if wrap is designed semantics |
| Clamping/saturating arithmetic | Explicitly defined saturating algorithm | `negateExact` throws, does not clamp |

**Avoid confusing "exact means BigInteger":** `negateExact` does not add storage bits. It either returns the exact opposite **in the same integer type** or throws an exception. If a mathematical value is valid but the type is too narrow, **changing the data/return type** is what solves it.

## 14. Common mistakes

| Mistake / misconception | Consequence | Correct approach |
| --- | --- | --- |
| Using `-x` when overflow must not happen | `MIN_VALUE` wraps to itself | `StrictMath.negateExact(x)` |
| Thinking every negative input has a positive opposite in the same type | `MIN_VALUE` has no representable positive opposite | Check overflow or widen type |
| Calling `StrictMath.negateExact(Integer.MIN_VALUE)` expecting a positive `int` | No such `int` result exists | Accept exception or compute in `long` |
| Casting result to `long` **after** calling the `int` overload | Exception occurs before cast | Cast input `(long) x` first |
| Casting a `long` holding `2_147_483_648L` back to `int` | Can wrap back to a negative number | `Math.toIntExact` if checked narrowing is needed |
| Computing `-Long.MIN_VALUE` before creating `BigInteger` | Value already wrapped, desired number lost | `BigInteger.valueOf(x).negate()` |
| Confusing `negateExact` with `abs` | Positive numbers become negative instead of staying positive | Choose according to intent |
| Thinking `StrictMath` does "more exact" integer math than `Math` | Identical exact integer negation contract | Choose style consistently |
| Assuming `negateExact` accepts `double` | No matching overload | Use appropriate floating-point APIs |
| Ignoring `byte`/`short` narrowing when casting back | Result 128 from `byte` -128 wraps on narrowing | Check target range before casting |
| Testing only `-1`, `1`, skipping `MIN_VALUE` | Misses the sole overflow point | Include boundary tests |
| Catching `ArithmeticException` and returning input or `0` | Hides errors, produces corrupt data | Fail/validate/domain exception with cause |
| Thinking `negateExact` detects prior overflowing additions | Only checks the negation call itself | Use `addExact` for the addition |
| Comparing `ArithmeticException` message strings | Test becomes runtime-dependent | Test exception type and results |
| Mutating state before a checked operation | Can leave partial side effects if an exception is thrown | Compute/validate first, use transactions when needed |

## 15. Application checklist

1. **Are input types right?** `int`/`long`, or promoted `byte`/`short`?
2. **Must the result fit in the same type?** If required, use `negateExact` and handle the `MIN_VALUE` case.
3. **If the domain allows a wider result, did you widen before negating?**
4. **If handling `Long.MIN_VALUE` and a true positive is required, did you choose `BigInteger`?**
5. **If there were prior additions/subtractions/multiplications, were they overflow-checked too?**
6. **Have you verified there is no silent narrowing cast after checked negation?**
7. **Do tests include 0, normal values, MAX_VALUE, and MIN_VALUE for both `int`/`long`?**
8. **Does the application handle `ArithmeticException` at the right layer without hiding errors?**
9. **If writing to a database or updating state, are computations done before side effects and wrapped in a transaction if needed?**
10. **Are you targeting Java 14+ with current official APIs, without relying on preview features?**

## 16. Short exercises with answers

**Exercise 1.** What do `StrictMath.negateExact(0)` and `StrictMath.negateExact(-7)` return?

**Answer:** `0` and `7`.

**Exercise 2.** Does `StrictMath.negateExact(Integer.MIN_VALUE)` return `Integer.MIN_VALUE` or throw?

**Answer:** It throws `ArithmeticException`; `Integer.MIN_VALUE` itself is the overflow case for `int` negation.

**Exercise 3.** What does `-Integer.MIN_VALUE` evaluate to?

**Answer:** Returns `Integer.MIN_VALUE` because unary minus on `int` overflows under two's complement without throwing an exception.

**Exercise 4.** Is `long x = StrictMath.negateExact((long) Integer.MIN_VALUE);` valid?

**Answer:** Yes, the result is `2_147_483_648L`. Casting before the operation causes the `long` overload to be called.

**Exercise 5.** Why is `long x = (long) StrictMath.negateExact(Integer.MIN_VALUE);` not equivalent to Exercise 4?

**Answer:** The `int` overload executes first and throws an exception; the outer cast is never reached.

**Exercise 6.** What should be used to compute the exact opposite of `Long.MIN_VALUE`?

**Answer:** `BigInteger.valueOf(Long.MIN_VALUE).negate()`; the result is `9223372036854775808`, which cannot fit in `long`.

**Exercise 7.** Do `Math.negateExact` and `StrictMath.negateExact` differ in how they handle `int` overflow?

**Answer:** No. Same value/`ArithmeticException` contract; they differ in the enclosing class and when the API was added (`Math` since Java 8, `StrictMath` since Java 14).

**Exercise 8.** If `int sum = a + b;` already overflowed before calling `StrictMath.negateExact(sum)`, will the method detect the error in the original addition?

**Answer:** Not guaranteed. `negateExact` only checks negation of the **received `sum` value**. Use `Math.addExact(a,b)` right at the addition when safety is needed.

## 17. Current official references

- [Oracle Java 25 API — `StrictMath`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html): `negateExact(int/long)` signatures, `Since: 14`, and overflow exception.
- [Oracle Java 14 API — `StrictMath`](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/lang/StrictMath.html): confirms when the methods were added in Java 14.
- [Oracle Java 25 API — `Math`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): `negateExact`, `subtractExact`, `addExact`, and `toIntExact`.
- [Oracle Java 25 API — `BigInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html): `valueOf(long)` and `negate()` for integers exceeding `long`.
- [Java Language Specification 25 — Unary Minus Operator](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.15.4): rules for `-` on integers and the `MIN_VALUE` case.

**Takeaway:** `StrictMath.negateExact` has existed since **Java 14** and remains useful in modern Java to **negate `int`/`long` without silently accepting overflow**. It **only throws `ArithmeticException` at `MIN_VALUE`** and does not widen the return type. If a result larger than the type limit is needed, **widen before negating** or use `BigInteger`; across consecutive operations, check overflow at **each operation that must be exact**.