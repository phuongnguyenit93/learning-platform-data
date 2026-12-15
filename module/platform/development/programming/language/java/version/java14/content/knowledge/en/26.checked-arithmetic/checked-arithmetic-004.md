# `int` and `long` Overloads and Minimum/Maximum Boundaries in Checked Arithmetic

## Objectives

In Java, `int` and `long` are two fixed-size signed integer types. If addition, subtraction, multiplication, or negation causes the mathematical result to exceed the target type's range, ordinary integer operators **do not automatically throw an overflow exception**; the value is computed under two's complement rules, potentially flipping from a large positive number to a negative one or vice versa. This is dangerous for quantities, indices, lengths, deadlines, and monetary calculations in smallest units.

The **checked arithmetic** methods in `java.lang.Math` and `java.lang.StrictMath`—such as `addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, and `negateExact`—return the result when representable, or throw **`ArithmeticException`** if out of range. **Choosing the right `int` or `long` overload is part of correctness**: the same multiplication `50_000 × 50_000` overflows `int` while fitting comfortably in `long`.

After this lesson, you will:

1. Know the exact `MIN_VALUE` and `MAX_VALUE` bounds of `int` and `long`.
2. Distinguish mathematical values from post-overflow results of `+`, `-`, `*`, `++`, `--`, and negation.
3. Understand the `int` and `long` overloads of `Math.*Exact` methods, especially `multiplyExact(long,int)`.
4. Understand **method overload resolution**, numeric promotion, the `L` suffix, and why **casting after a calculation is too late**.
5. Handle asymmetries: `MIN_VALUE` has no matching absolute value or opposite in the same type, while `MAX_VALUE` cannot be incremented by 1.
6. Correctly read the behavior of `Math.absExact` (since Java 15), `Math.toIntExact`, division `MIN_VALUE / -1`, and `Math.divideExact` (since Java 18).
7. Choose `Math.multiplyFull` or `BigInteger` when the target must be wider than an `*Exact` overload's return type.
8. Compile and run a Java 17+ example verifying both valid results and boundary exceptions.

**Java 14 context:** `Math.addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, `negateExact`, and `toIntExact` already existed before Java 14. In `StrictMath`, `incrementExact`, `decrementExact`, and `negateExact` carry **Since: 14**, whereas `StrictMath.addExact/subtractExact/multiplyExact` were not all new in Java 14. These APIs **remain valid in modern Java**. The exercises choose **Java 17** as the baseline, without preview features and without accidentally calling APIs introduced only in JDK 18.

## 1. Ranges of int and long

Java uses signed integers in two's complement representation:

| Type | Bits | Minimum value | Maximum value | Java constants |
|---|---:|---:|---:|---|
| `int` | 32 | −2,147,483,648 | 2,147,483,647 | `Integer.MIN_VALUE` and `Integer.MAX_VALUE` |
| `long` | 64 | −9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 | `Long.MIN_VALUE` and `Long.MAX_VALUE` |

With `n` bits, the range is:

~~~text
MIN = -(2^(n-1))
MAX =  (2^(n-1)) - 1
~~~

**Asymmetric range**: the magnitude of `MIN_VALUE` is greater than `MAX_VALUE` by exactly 1. Example:

~~~java
int min = Integer.MIN_VALUE;  // -2147483648
int max = Integer.MAX_VALUE;  //  2147483647
long bigMin = Long.MIN_VALUE;
long bigMax = Long.MAX_VALUE;
~~~

This leads to two easily overlooked failure cases:

- `Math.negateExact(Integer.MIN_VALUE)` must throw because `+2_147_483_648` **cannot fit in `int`**.
- `Math.absExact(Long.MIN_VALUE)` must throw because the absolute value `+9_223_372_036_854_775_808` **cannot fit in `long`**.

Do not think of `Integer.MIN_VALUE` as "the smallest negative number in magnitude." In integer ordering terminology, it is the **least — most negative — value**.

### 1.1. The L suffix and literals with thousands separators

~~~java
int count = 2_000_000_000;
long quantity = 2_000_000_000L;
long max = Long.MAX_VALUE;
~~~

Underscores make literals easier to read and **do not change the value**. The `L` suffix indicates a `long` literal; always use uppercase `L` to avoid confusion with the digit `1`.

Do not write `9_223_372_036_854_775_808L` as a positive `long` literal: it exceeds `Long.MAX_VALUE`. Use `Long.MIN_VALUE` for the negative bound or `BigInteger` to represent magnitudes beyond `long`.

## 2. Ordinary operators do not report overflow

Look at:

~~~java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;
System.out.println(wrapped);  // -2147483648
~~~

When `int` addition produces a mathematical result outside the range, Java does not throw `ArithmeticException` for **overflow**. The result is truncated to 32 bits and interpreted in two's complement. Similarly:

~~~java
int min = Integer.MIN_VALUE;
System.out.println(min - 1);  // 2147483647
System.out.println(-min);     // -2147483648
~~~

`-Integer.MIN_VALUE` remains `Integer.MIN_VALUE`, not a positive number. For `long`, `Long.MAX_VALUE + 1L` likewise wraps around to `Long.MIN_VALUE`.

This differs from **integer division by zero**, where `/` and `%` throw `ArithmeticException`. Do not assume from division-by-zero exceptions that `+`, `-`, and `*` automatically check for overflow.

### 2.1. An int expression stays int even when assigned to long

~~~java
int a = 50_000;
int b = 50_000;
long wrong = a * b;          // -1794967296 (int overflowed first)
long correct = (long) a * b; // 2500000000
~~~

Both variables have type `long`, yet they are not equivalent:

1. `a * b` uses two `int` operands, so multiplication executes in **`int`** first.
2. Only after the `int` result overflows does assignment widen that wrong value to `long`.
3. `(long) a * b` widens **one operand before multiplication**, so the entire multiplication runs in `long`.

This is **numeric promotion**, not a checked arithmetic mechanism. If the result can also exceed `long`, you still need `Math.multiplyExact(...)` or `BigInteger`.

## 3. The *Exact overloads of Math

Main signatures in `java.lang.Math`:

| Group | `int` overload | `long` overload | Error condition |
|---|---|---|---|
| Add | `int addExact(int,int)` | `long addExact(long,long)` | Sum exceeds return type range |
| Subtract | `int subtractExact(int,int)` | `long subtractExact(long,long)` | Difference exceeds return type range |
| Multiply | `int multiplyExact(int,int)` | `long multiplyExact(long,long)` | Product exceeds return type range |
| Mixed multiply | — | `long multiplyExact(long,int)` | Product exceeds `long` |
| Increment by 1 | `int incrementExact(int)` | `long incrementExact(long)` | Current value is `MAX_VALUE` |
| Decrement by 1 | `int decrementExact(int)` | `long decrementExact(long)` | Current value is `MIN_VALUE` |
| Negate | `int negateExact(int)` | `long negateExact(long)` | Current value is `MIN_VALUE` |
| Absolute value | `int absExact(int)` | `long absExact(long)` | Argument is `MIN_VALUE`; API since JDK 15 |

Converting from `long` to `int` has its own method:

~~~java
int small = Math.toIntExact(1_000L);
~~~

`Math.toIntExact(long)` is **not** an overload of `addExact`; it verifies that a `long` value fits in `int` before converting.

There is **no separate `addExact(int,long)` overload** and no separate `multiplyExact(int,long)` overload. When needed, Java picks the overload that can accept the parameters after primitive widening per overload resolution rules.

### 3.1. When do exceptions occur?

~~~java
Math.addExact(100, 200);                    // int 300
Math.addExact(100L, 200L);                  // long 300
Math.subtractExact(-10, 5);                // int -15
Math.multiplyExact(1_000L, 3);             // long 3000
Math.incrementExact(9);                    // int 10
Math.decrementExact(9L);                   // long 8
Math.negateExact(-9);                      // int 9
Math.toIntExact(2_147_483_647L);           // int MAX_VALUE
~~~

These lines are **illustrative snippets** to place inside a method if you want to run them.

If the result is representable, no exception is thrown. If out of bounds, the method throws `ArithmeticException` **right at the calculation**: it never returns a bad value first.

### 3.2. APIs not to confuse with these

- `Math.max(a,b)` and `Math.min(a,b)` select the **larger/smaller** value; they **do not check for overflow**.
- `Integer.MAX_VALUE`/`Long.MIN_VALUE` are **boundary constants**, not methods.
- `Math.multiplyFull(int,int)` returns a **`long`** holding the full product of two `int`s, because the product of two 32-bit numbers always fits in `long`. It **does not** throw an `int` overflow error because its return type is wider.
- `Math.multiplyHigh(long,long)` returns the upper 64 bits of a 128-bit product; it does **not** replace `Math.multiplyExact` when an unoverflowed `long` result is required.
- `BigInteger` handles arbitrary-precision integers, suitable when the mathematical result can exceed even `long`.
- `Math.divideExact` only exists since **JDK 18**; do not put it in code that must compile with `--release 17`.

## 4. Which overload does Java pick?

### 4.1. Two ints → int overload

~~~java
int result = Math.addExact(20, 30);     // addExact(int,int)
int product = Math.multiplyExact(6, 7); // multiplyExact(int,int)
~~~

The arguments are `int`, so the `int,int` overload matches best. **The receiving variable's type does not determine overload selection**:

~~~java
long stillIntComputation = Math.multiplyExact(50_000, 50_000);
~~~

This line **throws `ArithmeticException`**, even though the destination is `long`, because the compiler selects `multiplyExact(int,int)` **before** assignment.

### 4.2. At least one long → long overload

~~~java
long one = Math.addExact(20L, 30L);  // addExact(long,long)
long two = Math.addExact(20, 30L);   // int 20 widened to long
long three = Math.multiplyExact(3L, 7); // multiplyExact(long,int)
long four = Math.multiplyExact(3, 7L);  // multiplyExact(long,long)
~~~

Analysis:

- `Math.addExact(20,30L)`: there is no `(int,long)` overload; `20` is widened to `long` to use `addExact(long,long)`.
- `Math.multiplyExact(3L,7)`: an exact `(long,int)` overload exists and is chosen.
- `Math.multiplyExact(3,7L)`: the `(long,int)` overload **cannot accept a `long` second argument by narrowing it to `int`**; the compiler chooses `(long,long)` and widens `3`.
- `Math.multiplyExact(3,7)` picks `(int,int)`, **returning `int`**.

Both `(long,int)` and `(long,long)` return `long`. Overload selection depends on **argument types at compile time**, not on whether the eventual result "happens to be small."

### 4.3. Cast before the calculation, not after

~~~java
int a = 50_000;
int b = 50_000;

// Overflow int then cast: INCORRECT.
long wrong1 = (long) (a * b);

// Checked int will throw: right if business requires an int result.
long checkedIntFirst = Math.multiplyExact(a, b);

// Check in long, without losing intermediate data:
long safe = Math.multiplyExact((long) a, b);

// Or use the method producing the exact int*int product as long:
long full = Math.multiplyFull(a, b);
~~~

`checkedIntFirst` is an example that **intentionally throws `ArithmeticException`** for these values, so do not run the whole block as-is if you want to print `safe` afterward. In real applications, pick one policy:

- **Strictly require `int`:** use the `int,int` overload and **accept `ArithmeticException`** on overflow.
- **Need a result exceeding `int` but fitting in `long`:** widen **before** calling the exact operation or use `multiplyFull`.
- **Could exceed `long`:** use `BigInteger` and check separate business limits.

### 4.4. byte, short, char, and wrappers

`byte`, `short`, and `char` are normally **widened** to `int` when calling exact methods. Example:

~~~java
short a = 100;
short b = 200;
int total = Math.addExact(a, b); // int 300
~~~

For wrappers like `Integer` or `Long`, Java can **unbox** the argument when selecting a primitive overload. However, if the wrapper is `null`, unboxing throws **`NullPointerException`**, not `ArithmeticException`; validate for null at data boundaries.

Do not rely on overload resolution as a form of validation: data types and business value domains still need explicit checks.

## 5. Minimum/maximum boundary table

| Operation | Expected result | Explanation |
|---|---|---|
| `Math.addExact(Integer.MAX_VALUE, 0)` | `Integer.MAX_VALUE` | Still in range |
| `Math.addExact(Integer.MAX_VALUE, 1)` | `ArithmeticException` | Exceeds positive `int` bound |
| `Math.subtractExact(Integer.MIN_VALUE, 1)` | `ArithmeticException` | Exceeds negative `int` bound |
| `Math.incrementExact(Integer.MAX_VALUE)` | `ArithmeticException` | Cannot increment MAX |
| `Math.decrementExact(Integer.MIN_VALUE)` | `ArithmeticException` | Cannot decrement MIN |
| `Math.negateExact(Integer.MIN_VALUE)` | `ArithmeticException` | No positive opposite in `int` |
| `Math.multiplyExact(50_000, 50_000)` | `ArithmeticException` | Product 2.5 billion exceeds `int` MAX |
| `Math.multiplyExact(50_000L, 50_000)` | `2_500_000_000L` | Fits in `long` |
| `Math.addExact(Long.MAX_VALUE, 1L)` | `ArithmeticException` | Exceeds positive `long` bound |
| `Math.subtractExact(Long.MIN_VALUE, 1L)` | `ArithmeticException` | Exceeds negative `long` bound |
| `Math.multiplyExact(Long.MAX_VALUE, 2L)` | `ArithmeticException` | Exceeds `long` |
| `Math.negateExact(Long.MIN_VALUE)` | `ArithmeticException` | No opposite in `long` |
| `Math.absExact(Integer.MIN_VALUE)` | `ArithmeticException` | Absolute value exceeds `int` MAX |
| `Math.toIntExact(2_147_483_648L)` | `ArithmeticException` | `long` cannot narrow to `int` |
| `Math.multiplyFull(50_000,50_000)` | `2_500_000_000L` | Exact for target type `long` |

**Key property:** overflow depends on the **range of the return type**. The same product of two `50_000` values is valid when stored as `long` yet invalid when `int` is required.

### 5.1. Overflow can also happen at the negative extreme

Do not check only `MAX_VALUE`. For subtraction:

~~~java
Math.subtractExact(Integer.MIN_VALUE, -1); // MIN_VALUE + 1, valid
Math.subtractExact(Integer.MIN_VALUE, 1);  // ArithmeticException
~~~

For negative addition:

~~~java
Math.addExact(Integer.MIN_VALUE, -1);   // ArithmeticException
Math.addExact(Integer.MIN_VALUE, 1);    // MIN_VALUE + 1, valid
~~~

For negative multiplication:

~~~java
Math.multiplyExact(Long.MIN_VALUE, -1L); // ArithmeticException
Math.multiplyExact(Long.MIN_VALUE, 1L);  // valid
~~~

There is no rule saying "overflow only happens with two positive numbers." Each operation must be tested in both negative and positive directions.

## 6. Special cases: MIN_VALUE, abs, negate, and division by -1

### 6.1. Negation

~~~java
int x = Integer.MIN_VALUE;
System.out.println(-x);                   // -2147483648
Math.negateExact(x);                      // ArithmeticException
~~~

Because `-x` under ordinary `int` arithmetic wraps around, it stays negative. `Math.negateExact(x)` actively rejects the unrepresentable result.

### 6.2. Absolute value

~~~java
int x = Integer.MIN_VALUE;
System.out.println(Math.abs(x));          // -2147483648
Math.absExact(x);                         // ArithmeticException
~~~

`Math.absExact(int)` and `Math.absExact(long)` have existed since **JDK 15** and are supported on JDK 17+. Thus, the main Java 17 example can call `absExact`, though **it must not be described as a new feature of Java 14**.

If you must run strictly on Java 14, check `x == Integer.MIN_VALUE` before calling `Math.abs(x)`, or widen to a larger domain where appropriate:

~~~java
long positiveMagnitude = Math.abs((long) Integer.MIN_VALUE);
// 2147483648L: int MIN is widened to long BEFORE abs.
~~~

There is no primitive integer type wider than `long` to cast `Long.MIN_VALUE` into; for an exact positive magnitude, use `BigInteger.valueOf(Long.MIN_VALUE).abs()`.

### 6.3. Integer division MIN_VALUE / -1

This is an **easily missed case** in Java:

~~~java
int q1 = Integer.MIN_VALUE / -1; // Integer.MIN_VALUE, NO error thrown
long q2 = Long.MIN_VALUE / -1L;  // Long.MIN_VALUE, NO error thrown
~~~

The positive mathematical quotient exceeds the respective range, yet Java's integer division operator returns `MIN_VALUE` **without throwing an exception** per the Java Language Specification. **Division by zero**, by contrast, still throws `ArithmeticException`.

Since **JDK 18**, `Math.divideExact(int,int)` and `Math.divideExact(long,long)` were added to detect `MIN_VALUE / -1` (and division by zero). They **do not exist in Java 17**, so do not place `Math.divideExact` in code compiled with `--release 17`.

If the application uses Java 17, you can check explicitly:

~~~java
static long divideChecked(long a, long b) {
    if (b == 0 || (a == Long.MIN_VALUE && b == -1)) {
        throw new ArithmeticException("division not representable");
    }
    return a / b;
}
~~~

This is an **illustrative method** (not a standalone program). On JDK 18+, consider `Math.divideExact` for the same semantics. Do not call `Math.floorDiv` expecting automatic overflow detection on `MIN/-1`; a different rounding mode does not substitute for exact division.

## 7. toIntExact and why casting can lose information

Example:

~~~java
long total = 2_147_483_648L;

int wrong = (int) total;          // -2147483648
int right = Math.toIntExact(total); // ArithmeticException
~~~

`(int) total` performs a **narrowing primitive conversion**, keeping the low-order bits and potentially changing the value's meaning. `Math.toIntExact` checks the range before returning `int`.

Suitable uses:

- Converting a `long` length into an `int` size required by legacy code/formats.
- Converting a `long` total count to a bounded UI value.
- Converting byte counts/offsets when an API only accepts `int`.

**Important:** `Math.toIntExact` only checks the **numeric type's** range, not business constraints such as "quantity must be non-negative," "unit price must be positive," or "an order can have at most 10,000 items." Those conditions must be validated separately.

When multiplying two `int`s:

~~~java
int quantity = 50_000;
int price = 50_000;

long totalCents = Math.multiplyExact((long) quantity, price);
int limited = Math.toIntExact(totalCents); // Throws if int is required.
~~~

This separates **computing the exact mathematical result in `long`** from **checking whether that result fits in `int`**.

## 8. Verified complete Java 17 example

The program below prints **boundaries**, **correct overloads**, **expected overflows**, **wrapping ordinary operations**, and **widening options**. No libraries outside the JDK are needed.

### 8.1. Create ExactOverloadBoundsDemo.java

~~~java
import java.math.BigInteger;

public final class ExactOverloadBoundsDemo {
    private static void expectOverflow(String name, Runnable action) {
        try {
            action.run();
            System.out.println(name + "=NO_EXCEPTION");
        } catch (ArithmeticException ex) {
            System.out.println(name + "=ArithmeticException");
        }
    }

    public static void main(String[] args) {
        System.out.println("intRange=" + Integer.MIN_VALUE + ".." + Integer.MAX_VALUE);
        System.out.println("longRange=" + Long.MIN_VALUE + ".." + Long.MAX_VALUE);

        System.out.println("intLast=" + Math.addExact(Integer.MAX_VALUE, 0));
        System.out.println("longLast=" + Math.addExact(Long.MAX_VALUE, 0L));
        System.out.println("widenedAdd=" + Math.addExact((long) Integer.MAX_VALUE, 1L));
        System.out.println("mixedMultiply=" + Math.multiplyExact(3L, 2));
        System.out.println("intProductAsLong=" + Math.multiplyFull(50_000, 50_000));
        System.out.println("strict14=" + StrictMath.incrementExact(40L));

        expectOverflow("intMaxAdd", () -> Math.addExact(Integer.MAX_VALUE, 1));
        expectOverflow("intMinSubtract", () -> Math.subtractExact(Integer.MIN_VALUE, 1));
        expectOverflow("longMaxAdd", () -> Math.addExact(Long.MAX_VALUE, 1L));
        expectOverflow("longMinSubtract", () -> Math.subtractExact(Long.MIN_VALUE, 1L));
        expectOverflow("intMultiply", () -> Math.multiplyExact(50_000, 50_000));
        expectOverflow("longMultiply", () -> Math.multiplyExact(Long.MAX_VALUE, 2L));
        expectOverflow("incrementMax", () -> Math.incrementExact(Integer.MAX_VALUE));
        expectOverflow("decrementMin", () -> Math.decrementExact(Long.MIN_VALUE));
        expectOverflow("negateMin", () -> Math.negateExact(Integer.MIN_VALUE));
        expectOverflow("absMin", () -> Math.absExact(Integer.MIN_VALUE));
        expectOverflow("narrowLong", () -> Math.toIntExact(2_147_483_648L));

        System.out.println("plainWrap=" + (Integer.MAX_VALUE + 1));
        System.out.println("tooLateCast=" + (long) (50_000 * 50_000));
        System.out.println("safeLongProduct=" + Math.multiplyExact(50_000L, 50_000));
        System.out.println("plainDivideMin=" + (Long.MIN_VALUE / -1L));
        System.out.println("plainAbsMin=" + Math.abs(Integer.MIN_VALUE));
        System.out.println("bigBeyondLong=" +
                BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE));
    }
}
~~~

Run command with **JDK 17+**:

~~~bash
javac --release 17 -encoding UTF-8 ExactOverloadBoundsDemo.java
java ExactOverloadBoundsDemo
~~~

### 8.2. Actual output

~~~text
intRange=-2147483648..2147483647
longRange=-9223372036854775808..9223372036854775807
intLast=2147483647
longLast=9223372036854775807
widenedAdd=2147483648
mixedMultiply=6
intProductAsLong=2500000000
strict14=41
intMaxAdd=ArithmeticException
intMinSubtract=ArithmeticException
longMaxAdd=ArithmeticException
longMinSubtract=ArithmeticException
intMultiply=ArithmeticException
longMultiply=ArithmeticException
incrementMax=ArithmeticException
decrementMin=ArithmeticException
negateMin=ArithmeticException
absMin=ArithmeticException
narrowLong=ArithmeticException
plainWrap=-2147483648
tooLateCast=-1794967296
safeLongProduct=2500000000
plainDivideMin=-9223372036854775808
plainAbsMin=-2147483648
bigBeyondLong=9223372036854775808
~~~

**This result was compiled with `javac --release 17` and executed.** The `expectOverflow` calls deliberately catch `ArithmeticException` so the program can continue testing subsequent operations. In production code, never catch and silently ignore exceptions; error policies and responses depend on the business domain.

### 8.3. Analysis of key lines

- `intLast` and `longLast`: adding 0 right at the positive boundary remains valid.
- `widenedAdd=2147483648`: widens `Integer.MAX_VALUE` to `long` **before adding 1**; the result exceeds `int` but fits in `long`.
- `mixedMultiply=6`: `multiplyExact(long,int)` returns `long` without throwing.
- `intProductAsLong=2500000000`: `multiplyFull(int,int)` returns a `long` holding the full product.
- `=ArithmeticException` lines: exact operations detect when the target type's bounds are exceeded.
- `plainWrap=-2147483648`: ordinary addition wraps from `Integer.MAX_VALUE`.
- `tooLateCast=-1794967296`: casting `(long)` **after** `int` multiplication cannot rescue the value.
- `safeLongProduct=2500000000`: widening an operand before multiplication selects the `long`-returning overload.
- `plainDivideMin`: `Long.MIN_VALUE / -1L` does not throw even though the mathematical quotient exceeds `long`.
- `plainAbsMin`: `Math.abs(Integer.MIN_VALUE)` still returns a negative number.
- `bigBeyondLong=9223372036854775808`: `BigInteger` represents positive values greater than `Long.MAX_VALUE`.

## 9. Math and StrictMath in the Java 14 context

Several exact methods appear in both `Math` and `StrictMath`, with equivalent overflow contracts for **integer operations**. `StrictMath` is commonly associated with standardized reproducible floating-point math, but that **does not make it "more exact" than `Math` for integer addition, subtraction, or multiplication**.

Version milestones relevant when studying the Java 14 module:

| API | Available since | Meaning |
|---|---|---|
| `Math.addExact`/`subtractExact`/`multiplyExact(int,int)`/`multiplyExact(long,long)` | Java 8 | Checked arithmetic already existed before Java 14 |
| `Math.multiplyExact(long,int)` | Java 9 | Mixed `long` and `int` multiplication overload |
| `Math.incrementExact`/`decrementExact`/`negateExact` | Java 8 | Overflow checks for increment/decrement/negation |
| `StrictMath.incrementExact`/`decrementExact`/`negateExact` | **Java 14** | Added corresponding methods to `StrictMath` |
| `Math.absExact(int/long)` | Java 15 | Detects absolute value overflow at MIN |
| `Math.divideExact(int/long)` | Java 18 | Detects overflow on MIN divided by -1 and division by 0 |

These milestones prevent inaccurate documentation: **a lesson belonging to "Java 14" does not mean every method mentioned first appeared in Java 14**. With a Java 17 baseline, `Math.absExact` works; `Math.divideExact` is not yet available. On newer current JDKs, both are supported.

**Choose Math or StrictMath?** For this checked integer arithmetic, `Math.*Exact` is typically used. If a codebase already uses `StrictMath` consistently, the corresponding exact methods are equally valid; the choice does not change `int`/`long` limits.

## 10. Practical applications: quantities, money, and indices

### 10.1. Computing subtotal in smallest monetary units

Suppose unit price and total are stored as **`long` cents** to avoid floating-point inaccuracies. Quantity is `int`:

~~~java
// Illustrative method, not a standalone program.
static long subtotalCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0 || quantity < 0) {
        throw new IllegalArgumentException("negative amount");
    }
    return Math.multiplyExact(unitPriceCents, quantity);
}
~~~

The `multiplyExact(long,int)` overload fits naturally: one `long` value, one `int`, returning `long`. If the product exceeds `long`, the method throws `ArithmeticException` instead of silently producing a negative total.

**However**, if the business involves discounts, taxes, rounding, or fractional rates, explicit domain rules are required; `BigDecimal` may be better suited for decimal arithmetic. Checked arithmetic only checks **type overflow**, not the overall validity of a financial formula.

### 10.2. Accumulating quantities over multiple items

~~~java
// Illustrative snippet; quantities is int[].
long total = 0L;
for (int quantity : quantities) {
    if (quantity < 0) {
        throw new IllegalArgumentException("negative quantity");
    }
    total = Math.addExact(total, quantity);
}
~~~

Because `total` is `long`, Java picks `addExact(long,long)`, widening each `int` `quantity` to `long`. The total can exceed `Integer.MAX_VALUE` without `int` overflow. If it exceeds `long` as well, the final call throws `ArithmeticException`.

If `total` were `int`, Java would pick `addExact(int,int)` and reject earlier—whether that is right or wrong depends on business requirements.

### 10.3. Computing buffer byte size

~~~java
// Illustrative snippet.
long items = 1_000_000L;
int bytesPerItem = 64;
long bytes = Math.multiplyExact(items, bytesPerItem);
~~~

If the target API only accepts an `int` size, call `Math.toIntExact(bytes)` **after** computing accurately in `long`. If the API supports `long` offsets, avoid narrowing unnecessarily.

### 10.4. Choosing data types before computing

A sound workflow:

1. Determine the **maximum domain range** of each business parameter.
2. Estimate the range of **intermediate results**, not just final results.
3. If `int` is insufficient, widen operands to `long` **before the operation**.
4. If `long` is insufficient, use `BigInteger` or adjust the algorithm.
5. Use checked arithmetic where overflow must be detected and handled.
6. Separately validate business conditions (non-negative, within quota, right precision).
7. Test at **MIN, MIN+1, -1, 0, 1, MAX-1, MAX** and crossover points across chained operations.

## 11. Common pitfalls

| Pitfall | Consequence | Correct approach |
|---|---|---|
| `long result = intA * intB;` assumed safe | Product is computed in `int` and can overflow before assignment | `(long)intA * intB` or `Math.multiplyExact((long)intA,intB)` |
| `long result = Math.multiplyExact(intA,intB);` | Picks `int,int` overload; may throw even though `long` fits | Widen argument first, or use `Math.multiplyFull` |
| Thinking `Math.addExact(1, 2L)` returns `int` | Compiler picks `long,long` | Check argument types and overloads |
| Thinking `Math.multiplyExact(1, 2L)` calls `long,int` | `long,int` cannot take a `long` second argument | Picks `long,long` |
| Using `Math.abs(Integer.MIN_VALUE)` to ensure non-negative | Result remains negative | Use `Math.absExact` (JDK 15+) or check MIN manually |
| Using `-Integer.MIN_VALUE` for a positive number | Overflows, still returns MIN | `Math.negateExact` or widen to `long` |
| Assuming `MIN_VALUE / -1` throws automatically | Ordinary integer division does not throw on overflow | Guard manually on JDK 17; `Math.divideExact` from JDK 18 |
| Using `(int) longValue` to check `int` range | Cast truncates bits, potentially producing wrong values | `Math.toIntExact(longValue)` |
| Using `Math.max/min` to "detect" overflow | Those methods only compare values | Use the proper exact arithmetic method |
| Using `Math.multiplyFull` and immediately casting to `int` | `long` value may exceed `int` | `Math.toIntExact(Math.multiplyFull(a,b))` if `int` is needed |
| Using `BigInteger` without checking business limits | No primitive overflow, yet result may violate domain | Validate min/max per domain |
| Catching `ArithmeticException` and silently returning 0 | Hides invalid data or design flaws | Propagate, log error, or apply explicit conversion policy |
| Testing only `MAX_VALUE`, skipping `MIN_VALUE` | Misses negative overflow, negate, abs, and division | Test both bounds |
| Calling `Math.divideExact` in a Java 17 program | API does not exist in JDK 17 | Write an explicit guard or require JDK 18+ |
| Assuming `StrictMath` introduced all checked arithmetic in Java 14 | Wrong version milestone | Distinguish Since 8/9 methods from Since 14 |

## 12. Exercises and solutions

**Question 1.** Which overload is selected?

~~~java
Math.addExact(1, 2);
Math.addExact(1, 2L);
Math.multiplyExact(3L, 4);
Math.multiplyExact(3, 4L);
~~~

**Answer:** Respectively `addExact(int,int)`, `addExact(long,long)`, `multiplyExact(long,int)`, and `multiplyExact(long,long)`.

**Question 2.** Why can the following still throw even though the target variable is `long`?

~~~java
long p = Math.multiplyExact(50_000, 50_000);
~~~

**Answer:** Both arguments are `int`, so the `int`-returning overload is chosen. The product `2_500_000_000` exceeds `int` MAX before assignment to `long`. To obtain `long`, use `Math.multiplyExact(50_000L, 50_000)` or `Math.multiplyFull(50_000,50_000)`.

**Question 3.** What are the results of `Math.incrementExact(Integer.MAX_VALUE)` and `Math.decrementExact(Integer.MIN_VALUE)`?

**Answer:** Both throw `ArithmeticException`; one exceeds the upper bound, the other exceeds the lower bound.

**Question 4.** Can `Math.negateExact(Long.MIN_VALUE)` return `Long.MAX_VALUE + 1`?

**Answer:** No. `Long.MAX_VALUE+1` does not fit in `long` either; `negateExact` must throw. For the mathematical opposite beyond `long`, use `BigInteger.valueOf(Long.MIN_VALUE).negate()`.

**Question 5.** Does `(long)(50_000 * 50_000)` have the same value as `(long)50_000 * 50_000`?

**Answer:** No. The first multiplies `int`s first and casts afterward (already overflowed); the second widens before multiplying, producing `2_500_000_000L`.

**Question 6.** Does `Long.MIN_VALUE / -1L` automatically throw overflow? Does Java 17 have `Math.divideExact`?

**Answer:** The ordinary division operator returns `Long.MIN_VALUE` and **does not throw** overflow; `Math.divideExact` exists only from JDK 18. Java 17 requires an explicit check or a different algorithm/result type.

**Question 7.** How do you check whether a `long` converts safely to `int`?

**Answer:** `Math.toIntExact(longValue)`. It throws if outside `Integer.MIN_VALUE..Integer.MAX_VALUE`.

**Question 8.** Why does `Math.absExact(Integer.MIN_VALUE)` throw an exception, while `Math.abs(Integer.MIN_VALUE)` does not?

**Answer:** The mathematical absolute value of `int` MIN is one larger than `int` MAX. `absExact` checks for overflow; ordinary `abs` returns MIN itself.

**Question 9.** Should you always use `BigInteger` to avoid all arithmetic errors?

**Answer:** Not necessarily. For properly bounded domains, `int`/`long` and exact methods are often simpler, faster, and express the contract clearly. `BigInteger` is useful when results can exceed `long`, though domain validation is still required.

**Question 10.** Which Java 14 milestone involves `StrictMath`, whereas `Math.absExact` and `Math.divideExact` appeared in which versions?

**Answer:** `StrictMath.incrementExact`, `decrementExact`, and `negateExact` have `Since` Java 14. `Math.absExact` is from Java 15, and `Math.divideExact` is from Java 18.

## 13. Official references

- [Oracle Java SE 14 — StrictMath](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/lang/StrictMath.html): overload table, `Since: 14` milestone for `incrementExact`, `decrementExact`, and `negateExact`.
- [Oracle Java SE 17 — Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): `addExact`, `subtractExact`, `multiplyExact`, `multiplyFull`, `toIntExact`, `absExact`, and the `ArithmeticException` contract.
- [Oracle Java SE 17 — StrictMath](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/StrictMath.html): integer overloads in `StrictMath`.
- [Oracle Java SE 25 — Math](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): current signature reference, including `divideExact` on modern JDKs.
- [Oracle Java SE 18 — Math](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/Math.html): `Since: 18` milestone for `divideExact`.
- [Java Language Specification 17 — `4.2.1 Integral Types and Values`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.2.1): `int`/`long` ranges, two's complement.
- [Java Language Specification 17 — `5.6 Numeric Contexts`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.6): numeric promotion.
- [Java Language Specification 17 — `15.12 Method Invocation Expressions`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12): compile-time overload selection.
- [Java Language Specification 17 — `15.17.2 Division Operator /`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.17.2): `MIN_VALUE / -1` case and division by zero.
- [Oracle Java SE 17 — BigInteger](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigInteger.html): integer results beyond primitive limits.

**Takeaway:** **Choose types and overloads before computing**, rather than hoping a `long` target variable will cure an overflowed `int` result. Use `Math.*Exact` to **detect** overflow, `Math.toIntExact` when narrowing, `Math.multiplyFull` for `int×int` products stored in `long`, and `BigInteger` if exceeding `long`. Test both `MIN_VALUE` and `MAX_VALUE`: one overflows on decrement/negate/abs, while the other overflows on increment. `ArithmeticException` is a signal of data or design bounds that must be handled intentionally, never silently discarded.