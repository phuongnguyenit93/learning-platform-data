# StrictMath.absExact and Choosing Mathematical Contracts in Java 15+

## 1. Goal: Absolute Value Must Have a Clear Contract

When taking the absolute value of an integer, we usually expect a non-negative result: `|-7| = 7`, `|0| = 0`. However, Java's signed integer types `int` and `long` have **one more negative value than positive values**. Therefore, the absolute value of the smallest negative integer **cannot be represented** in the same data type.

Since **Java 15**, `StrictMath.absExact(int)` and `StrictMath.absExact(long)` address this situation with the contract: **return the exact absolute value if it lies within the representable range; if it exceeds the range, throw `ArithmeticException`**. Both methods remain present in current Java releases.

This is a decision about **computational contract**: when a value cannot be represented accurately, should the application detect an error, switch to a wider type, or accept the signed integer behavior of ordinary arithmetic? The class name `StrictMath` does not decide the answer automatically; your choice of method and data type does.

This lesson focuses on `StrictMath.absExact`, comparing `Math.abs`/`Math.absExact`, handling the `MIN_VALUE` boundary, and selecting an appropriate policy for practical calculations.

## 2. API and Exact Behavior

Two overloads (methods with the same name and different parameter types) are provided in `java.lang.StrictMath`:

```java
public static int absExact(int a)
public static long absExact(long a)
```

`StrictMath` belongs to `java.lang`, so it can be called directly as `StrictMath.absExact(value)` without an `import`. The method **returns the exact same type** as its argument:

- `StrictMath.absExact(7)` → `int` with value `7`.
- `StrictMath.absExact(-7)` → `int` with value `7`.
- `StrictMath.absExact(0)` → `int` with value `0`.
- `StrictMath.absExact(-7L)` → `long` with value `7L`.
- `StrictMath.absExact(Integer.MIN_VALUE)` → **throws `ArithmeticException`**.
- `StrictMath.absExact(Long.MIN_VALUE)` → **throws `ArithmeticException`**.

There are no `absExact(float)` or `absExact(double)` overloads. This is an API for checking representability of **`int`/`long` integer** absolute values, not a guarantee of decimal precision for floating-point numbers.

### Why Does Exactly One Special Value Fail?

Java uses two's complement signed integers:

| Type | Minimum value | Maximum value | Absolute value of MIN_VALUE |
|---|---:|---:|---:|
| `int` (32-bit) | −2,147,483,648 | 2,147,483,647 | **2,147,483,648**: greater than `Integer.MAX_VALUE` |
| `long` (64-bit) | −9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 | **9,223,372,036,854,775,808**: greater than `Long.MAX_VALUE` |

For example, `Integer.MIN_VALUE == -2147483648`, yet `2147483648` cannot be represented as an `int`. The exact same reason applies to `Long.MIN_VALUE`.

**Point to remember:** `absExact` does not widen the integer range; it merely **refuses to let the calculation silently return an incorrect result**.

## 3. Comparing `abs` and `absExact`

Set `x = Integer.MIN_VALUE`. Two statements look similar yet have very different contracts:

```java
int ordinary = Math.abs(x);             // -2147483648
int checked  = StrictMath.absExact(x);  // throws ArithmeticException
```

The snippet above **is only illustrative** and will not run standalone because `x` is not declared; the second statement will throw an exception when executed.

| Option | Supported types | On `MIN_VALUE` of `int`/`long` | Contract |
|---|---|---|---|
| `Math.abs(int/long)` | `int`, `long` | Returns the negative `MIN_VALUE` itself | Absolute value with silent integer overflow behavior |
| `StrictMath.abs(int/long)` | `int`, `long` | Also returns the negative `MIN_VALUE` itself | Same result on this boundary case |
| `Math.absExact(int/long)` | `int`, `long` | Throws `ArithmeticException` | Overflow-checked absolute value |
| **`StrictMath.absExact(int/long)`** | **`int`, `long`** | **Throws `ArithmeticException`** | **Same exact contract as `Math.absExact`** |
| Widen `int` to `long` before `abs` | Original value is `int` | Represents 2,147,483,648 in `long` | Preserves mathematical result when a wider range fits |
| `BigInteger.abs()` | `BigInteger` | Represents the absolute value even of `Long.MIN_VALUE` | Arbitrary-precision integer |

For values **other than** `MIN_VALUE`, `abs` and `absExact` on the same integer type return **the same non-negative absolute value**. Therefore, tests using only `-10`, `0`, `10` will not reveal the contract difference.

### Why Does `Math.abs(MIN_VALUE)` Still Return a Negative Number?

Negating `Integer.MIN_VALUE` in `int` arithmetic cannot represent the corresponding positive value; the result overflows and wraps back to `Integer.MIN_VALUE`. `Math.abs(int)` and `StrictMath.abs(int)` are specified to return that negative value at the boundary without throwing an exception. `absExact` actively rejects this case.

Thus, an assumption such as `Math.abs(x) >= 0` is **not true for every `int`**. The risk can propagate into array indices, modulo operations, difference magnitudes, or data bounds checks.

## 4. `StrictMath` vs. `Math`: Exactness Differs from Reproducibility

Many people interpret the name `StrictMath` as "every operation is more accurate than `Math`". That understanding is incorrect.

- **For `absExact(int/long)`**, `Math.absExact` and `StrictMath.absExact` share **the exact same contract for results and exceptions**. You can choose `Math.absExact` for general integer code or `StrictMath.absExact` if consistently using the `StrictMath` API; both detect the `MIN_VALUE` case.
- **For certain complex floating-point functions** such as `sin`, `cos`, `log`, and `pow`, the `StrictMath` specification constrains results to the `fdlibm` reference algorithms to support reproducibility. `Math` allows optimized implementations that may differ in the last few bits while still meeting specified error bounds.
- **`absExact` is not a floating-point operation**, so there is no reason to choose it expecting better floating-point precision or an `fdlibm` algorithm.

Separate the two questions:

1. **May integers overflow or must they fail?** → choose `abs` vs. `absExact`, and `int`/`long` vs. `BigInteger`.
2. **Does a floating-point function require bit-for-bit reproducibility per a specific spec?** → when actually computing `sin`, `log`, `pow`, examine the `StrictMath`/`Math` contract for that function.

Do not cite properties of `StrictMath.sin` to claim that `StrictMath.absExact` differs from `Math.absExact` in integer correctness.

## 5. Complete Java Example: Checking Both Boundaries and Intermediate Calculations

The following program compiles and runs on **Java 17+**; the APIs used have been available since Java 15 or earlier. Save under the exact name **`AbsExactDemo.java`**:

```java
import java.math.BigInteger;

public class AbsExactDemo {
    private static String absInt(int value) {
        try {
            return Integer.toString(StrictMath.absExact(value));
        } catch (ArithmeticException exception) {
            return "OVERFLOW";
        }
    }

    private static String absLong(long value) {
        try {
            return Long.toString(StrictMath.absExact(value));
        } catch (ArithmeticException exception) {
            return "OVERFLOW";
        }
    }

    public static void main(String[] args) {
        System.out.println("int -7=" + absInt(-7));
        System.out.println("int 0=" + absInt(0));
        System.out.println("int MIN=" + absInt(Integer.MIN_VALUE));
        System.out.println("long MIN=" + absLong(Long.MIN_VALUE));
        System.out.println("Math.abs(int MIN)=" + Math.abs(Integer.MIN_VALUE));
        System.out.println("widen int MIN=" + StrictMath.absExact((long) Integer.MIN_VALUE));
        System.out.println("BigInteger abs(long MIN)="
                + BigInteger.valueOf(Long.MIN_VALUE).abs());
        System.out.println("StrictMath vs Math="
                + (StrictMath.absExact(-11L) == Math.absExact(-11L)));

        int left = Integer.MIN_VALUE;
        int right = Integer.MAX_VALUE;
        System.out.println("int-pair distance="
                + Math.absExact((long) left - right));

        long wrapped = Long.MAX_VALUE - Long.MIN_VALUE;
        System.out.println("wrapped-before-abs=" + Math.absExact(wrapped));
        BigInteger exactDistance = BigInteger.valueOf(Long.MAX_VALUE)
                .subtract(BigInteger.valueOf(Long.MIN_VALUE)).abs();
        System.out.println("full-long distance=" + exactDistance);
    }
}
```

Run in the directory containing the file:

```bash
javac -encoding UTF-8 AbsExactDemo.java
java AbsExactDemo
```

**Exact stdout:**

```text
int -7=7
int 0=0
int MIN=OVERFLOW
long MIN=OVERFLOW
Math.abs(int MIN)=-2147483648
widen int MIN=2147483648
BigInteger abs(long MIN)=9223372036854775808
StrictMath vs Math=true
int-pair distance=4294967295
wrapped-before-abs=1
full-long distance=18446744073709551615
```

Output analysis:

- `absInt` and `absLong` catch the exception solely to **demonstrate an error-reporting policy**: returning the text `OVERFLOW`. In real applications, decide whether to return a business error, log an input error, or process with a wider type.
- `Math.abs(Integer.MIN_VALUE)` returns a negative number, matching the `abs` API; `StrictMath.absExact` proactively throws an exception.
- Casting `int` to `long` **before** taking the absolute value yields `2147483648`.
- `BigInteger.valueOf(Long.MIN_VALUE).abs()` yields the exact result `9223372036854775808`, which is larger than `Long.MAX_VALUE`.
- `int-pair distance` yields `4294967295` because the two `int` endpoints are subtracted in the `long` range.
- `wrapped-before-abs=1` is a **critical trap**: `Long.MAX_VALUE - Long.MIN_VALUE` already overflowed to `-1L` **before** `absExact` was called. `absExact(-1L)` is valid and returns `1`; it cannot detect that an earlier calculation overflowed.
- `full-long distance` uses `BigInteger` **before the subtraction step**, producing the true distance `18446744073709551615`.

**Do not draw the wrong conclusion from** `StrictMath vs Math=true`: that line checks only a single input. Concluding that both APIs share the `absExact` contract is based on the official specification, not on one sample test.

## 6. Choosing According to Business Contract

| Requirement / valid assumption | Choice | What must be ensured |
|---|---|---|
| `int` or `long` result **must** be exact, overflow must fail | `StrictMath.absExact(value)` or `Math.absExact(value)` | Handle `ArithmeticException` at an appropriate boundary; test `MIN_VALUE` |
| Original value is any `int`, want full non-negative absolute value | `StrictMath.absExact((long) value)` | Cast **before** the operation; result is `long` |
| Original value is any `long`, want full non-negative absolute value | `BigInteger.valueOf(value).abs()` | Result is `BigInteger`, which may exceed `Long.MAX_VALUE` |
| System explicitly accepts `abs` integer behavior at `MIN_VALUE` | `Math.abs(value)` or `StrictMath.abs(value)` | Never assume output is always non-negative; document this policy clearly |
| Want to return `MAX_VALUE` on overflow (*saturating*) | Explicitly check `MIN_VALUE` and return `MAX_VALUE`; otherwise call `abs` | This is an **application-defined policy**, not `absExact` behavior |
| Need magnitude of subtraction/addition/multiplication where intermediate steps may overflow | Use a sufficiently wide type, `BigInteger`, or `addExact`/`subtractExact`/`multiplyExact` | **Check starting from intermediate steps**, do not expect `absExact` to fix prior overflow |

Example of a saturating policy (placed inside a Java class) if business rules **genuinely specify** clamping out-of-range values to `Integer.MAX_VALUE`:

```java
static int saturatingAbs(int value) {
    return value == Integer.MIN_VALUE
            ? Integer.MAX_VALUE
            : Math.abs(value);
}
```

This method **does not return the true mathematical absolute value** for `Integer.MIN_VALUE`: it chooses `2147483647` per the saturating contract. Do not use it in financial or measurement reports when exact values are required. If `MIN_VALUE` is invalid input in the business domain, reject it explicitly instead of silently clamping.

## 7. Pitfalls with Type Casting and Intermediate Calculations

### 7.1. Casting Too Late

```java
int value = Integer.MIN_VALUE;
long wrong = Math.abs(value);           // -2147483648, only then converted to long
long correct = Math.abs((long) value);  // 2147483648
```

Writing `(long) Math.abs(value)` is also **wrong in cast timing**: `Math.abs(int)` has already produced the wrong negative value before widening to `long`. **Cast the input before calling the method**.

When an overflow-checking contract is needed on the wider type, `Math.absExact((long) value)` or `StrictMath.absExact((long) value)` are both valid and never overflow for any `int` value.

### 7.2. Subtraction Overflowing Before Taking the Absolute Value

```java
int a = Integer.MIN_VALUE;
int b = Integer.MAX_VALUE;

long wrong = Math.absExact((long) (a - b));
long correct = Math.absExact((long) a - b);
```

In `wrong`, `a - b` executes in `int`, overflowing before the cast to `long`. The specific wrapped result is `1`; `absExact(1L)` has no reason to throw. In `correct`, operand `a` is widened to `long` before subtracting, producing `-4294967295L`, whose absolute value is `4294967295L`.

For **any two `long` values**, even `long` subtraction can overflow. Depending on the contract:

- To **detect** overflow at each step while keeping the result constrained to `long`:

```java
long difference = Math.subtractExact(aLong, bLong);
long magnitude = Math.absExact(difference);
```

This is an **illustrative snippet inside a method with two `long` variables `aLong, bLong`**. `subtractExact` detects subtraction overflow; `absExact` detects whether the difference equals `Long.MIN_VALUE`.

- To **compute the mathematical result**, even when the distance exceeds `Long.MAX_VALUE`:

```java
BigInteger distance = BigInteger.valueOf(aLong)
        .subtract(BigInteger.valueOf(bLong))
        .abs();
```

The snippet above requires `import java.math.BigInteger;` and also assumes two `long` variables `aLong, bLong`. Convert to `BigInteger` **before subtracting**; do not take an already-overflowed `long` value and convert it afterward.

### 7.3. Converting `BigInteger` Back to an Integer Type Needs Checking

`BigInteger.valueOf(Long.MIN_VALUE).abs()` cannot fit in `long`. When forced to convert to `long`, `longValueExact()` throws `ArithmeticException` if out of range, while `longValue()` can silently lose data. Keep `BigInteger` or handle conversion errors intentionally.

## 8. `absExact` Is Not for Floating-Point Numbers

Java provides `Math.abs(float/double)` and `StrictMath.abs(float/double)`, but **does not** provide `absExact(float/double)`.

Floating-point cases must be handled according to their own contracts:

- `Math.abs(-0.0d)` yields `+0.0d` (negative sign on zero is cleared).
- `Math.abs(Double.NaN)` remains NaN; `Math.abs(Double.NEGATIVE_INFINITY)` yields positive infinity.
- With a "finite numbers only" constraint, check `Double.isFinite(value)`; taking the absolute value **does not automatically validate** that condition.
- For currency or rate calculations requiring controlled decimal representation, `BigDecimal` with explicit scale/rounding policies is more appropriate than assuming `StrictMath` turns `double` into an exact decimal.

Do not confuse **"exact" meaning integer overflow checking** with **"reproducible" meaning the contract of certain floating-point functions**. They are two different problems.

## 9. Boundary Testing and Exception Handling

For a method using `StrictMath.absExact`, the minimum test suite should include:

| Input | Expected |
|---|---|
| `0` | `0` |
| `1` and `-1` | `1` |
| `Integer.MAX_VALUE` | `2147483647` |
| `Integer.MIN_VALUE + 1` | `2147483647` |
| **`Integer.MIN_VALUE`** | **`ArithmeticException`** |
| `Long.MAX_VALUE` | `9223372036854775807L` |
| **`Long.MIN_VALUE`** | **`ArithmeticException`** |

In current JUnit tests, you can use `assertThrows(ArithmeticException.class, () -> StrictMath.absExact(Integer.MIN_VALUE))`; this snippet illustrates a test with `import static org.junit.jupiter.api.Assertions.assertThrows;`, not a standalone Java program. The test suite should check both **return type** `int`/`long` and **overflow semantics**, not only ordinary cases.

At the business layer, if `absExact` throws an exception, **do not arbitrarily catch it and return 0, -1, or `MAX_VALUE`**: those values can be mistaken for valid results. Handling should follow the chosen contract, such as returning a contextual input error, using a wider type, or returning a result object that explicitly represents an uncomputable case.

Also do not rely on `absExact` as the sole check for an entire complex expression. It inspects only **the argument received at the time of the call**. Preceding steps that may overflow must be designed and tested separately.

## 10. Short Decision Workflow

1. **Determine the input domain**: can it receive `Integer.MIN_VALUE`/`Long.MIN_VALUE`? Can subtractions before `abs` widen the range or overflow?
2. **Determine the result contract**: must it be strictly non-negative and exact, must it fail when unrepresentable, or may it saturate to a business-defined limit?
3. **Choose the type before computing**: `int` can widen to `long`; full-range `long` cases may require `BigInteger`. Cast **before** the operation.
4. **Choose the method**: `StrictMath.absExact`/`Math.absExact` to detect integer absolute-value overflow; `abs` when the `MIN_VALUE` rule is understood; `BigInteger.abs` when out-of-range results are needed.
5. **Test the exact boundaries**: `MIN_VALUE`, `MIN_VALUE + 1`, `MAX_VALUE`, `0`, positive/negative signs, and subtractions that may overflow.

**Technical conclusion:** `StrictMath.absExact` adds an overflow-checked contract option since Java 15 and remains relevant in current Java. Its practical value lies in **throwing an error when an integer absolute value cannot be represented**, not in automatically widening data types or improving the accuracy of an already-overflowed calculation.

**Official documentation:** [Oracle Java SE 26 — StrictMath](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StrictMath.html), [Oracle Java SE 26 — Math](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html), [Oracle Java SE 26 — BigInteger](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html), [JLS — Integer Types and Values §4.2.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.1).
