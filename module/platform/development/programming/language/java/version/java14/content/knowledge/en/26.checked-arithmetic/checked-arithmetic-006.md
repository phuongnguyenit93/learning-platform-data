# Relationship Between Checked Arithmetic in `StrictMath` and Equivalent Operations in `Math`

## 1. Objectives and Java 14 context

Java has two familiar arithmetic utility classes in package `java.lang`: **`Math`** and **`StrictMath`**. Both provide **overflow-checked integer arithmetic (*exact arithmetic*)** methods, such as `addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, `negateExact`, and `toIntExact`.

For an integer operation representable in the target type, the corresponding `...Exact` methods in `Math` and `StrictMath` **return the same result**. If the mathematical calculation falls outside the target type's range, **both throw `ArithmeticException`** instead of silently returning a wrapped result like ordinary `+`, `-`, `*`, or `-x` operators.

This lesson directly answers **"Relationship with equivalent operations in Math"** under **"Checked arithmetic"**:

- Which `StrictMath` methods have counterparts in `Math`?
- Do **results, data types, or exception conditions** differ?
- Why is Java 14 notable: which version introduced `StrictMath.incrementExact`, `decrementExact`, and `negateExact`, and did `Math` only get them in Java 14?
- Why does checked arithmetic in `Math`/`StrictMath` differ from ordinary integer operators?
- How do you choose the right `int` or `long` overload and avoid overflowing **before** widening?
- How do you distinguish `multiplyExact` from `multiplyFull`, `multiplyHigh`, and ordinary division from newer checked division methods?
- When should you use `Math`, when `StrictMath`, and when `BigInteger`/`BigDecimal` instead of fixed-width integers?

### Current applicability

All APIs covered here remain supported on modern JDKs. The main program is **compiled with `javac --release 17`** and runs on **Java 17+**. Methods added in **Java 18** (`divideExact`/`floorDivExact`/`ceilDivExact`) are explained in a dedicated section with an example running on **JDK 21+**; do not mix those methods into programs requiring Java 17 compatibility.

**Useful historical note, not legacy usage:** Oracle documentation confirms that `StrictMath.incrementExact`, `StrictMath.decrementExact`, and `StrictMath.negateExact` were introduced in **Java 14**, while **`Math` already had the corresponding methods since Java 8**. This is an important link in the Java 14 module. These methods remain current and require no preview flags.

## 2. Foundation: Java integers have finite value ranges

The primitive type `int` is a **32-bit** signed integer; `long` is a **64-bit** signed integer:

| Type | Minimum value | Maximum value |
| --- | ---: | ---: |
| `int` | `-2_147_483_648` (`Integer.MIN_VALUE`) | `2_147_483_647` (`Integer.MAX_VALUE`) |
| `long` | `-9_223_372_036_854_775_808L` (`Long.MIN_VALUE`) | `9_223_372_036_854_775_807L` (`Long.MAX_VALUE`) |

When computing `int`/`long` with `+`, `-`, `*`, or `-x`, **integer overflow does not automatically throw an exception**; the result follows two's complement representation at that bit width.

~~~java
int max = Integer.MAX_VALUE;
System.out.println(max + 1);           // -2147483648
System.out.println(50_000 * 50_000);    // -1794967296
System.out.println(-Integer.MIN_VALUE); // -2147483648
~~~

These three lines are **illustrative snippets to place inside a method**. They do not "auto-widen" to `long` even when the mathematical result exceeds `int`. By using:

~~~java
int max = Integer.MAX_VALUE;
// int checked = Math.addExact(max, 1); // ArithmeticException.
// int checked2 = StrictMath.addExact(max, 1); // ArithmeticException.
~~~

instead of receiving a semantically wrong negative value, the application can **detect overflow right at the operation**.

### 2.1. Why "Exact"?

"Exact" in overflow-checked integer methods means: **if the mathematical result is exactly representable in the return type, return it; otherwise, report an error**. It is **not** a promise of arbitrary-magnitude integer arithmetic or floating-point precision.

Examples:

- `Math.addExact(40, 2)` → `42`.
- `Math.addExact(Integer.MAX_VALUE, 1)` → `ArithmeticException`.
- `Math.multiplyExact(50_000, 50_000)` (two `int`s) → `ArithmeticException` because `2_500_000_000` exceeds `int`.
- `Math.multiplyExact(50_000L, 50_000)` → `2_500_000_000L` because the `long`-returning overload is chosen.

## 3. Core relationship between Math and StrictMath

### 3.1. Same integer arithmetic contract, different enclosing class name

In the **exact integer operations** group, `Math.xxxExact(...)` and `StrictMath.xxxExact(...)` have the **same operation definition** and the **same overflow boundaries** for matching overloads.

~~~java
int a = Math.addExact(12, 30);        // 42
int b = StrictMath.addExact(12, 30);  // 42

// Both throw ArithmeticException if exceeding int:
// Math.addExact(Integer.MAX_VALUE, 1);
// StrictMath.addExact(Integer.MAX_VALUE, 1);
~~~

This is a **snippet**, not a standalone program. "Same behavior" here refers to **the return value type or overflow signaling via exception type**, and does not mean:
- Exception `getMessage()` strings must be identical on every JVM.
- Both calls necessarily execute the **same internal machine code/implementation**.
- Performance is guaranteed identical across all versions, CPUs, and JIT environments.
- Floating-point methods in `Math` and `StrictMath` share identical bit-level specifications in every scenario.

### 3.2. StrictMath's historical differences do not change integer overflow rules

`StrictMath` is known for special consistency requirements on **certain floating-point operations** (such as trigonometric and logarithmic functions). That distinction **must not be misread** to mean `Math.addExact` is "less accurate" than `StrictMath.addExact` for integers.

For `int` and `long`:
- The value domain is discrete and exact.
- The result of an exact operation is unique if within range.
- Same operation and same target type ⇒ same result or same `ArithmeticException`.

**There is no need to convert all `Math.*Exact` calls to `StrictMath.*Exact` for "better overflow protection."** Both provide contract-compliant overflow checking.

### 3.3. API portability

Both classes live in `java.lang`, module `java.base`; no import is required when using `Math` or `StrictMath`. They are **static utility methods**; call them directly on the class without instantiating an object.

~~~java
long total = Math.addExact(10L, 20L);
long totalStrict = StrictMath.addExact(10L, 20L);
~~~

These methods work in ordinary application code; on modern Java versions they need no preview flags or third-party libraries.

## 4. Comparison table of Exact methods in Math and StrictMath

The table focuses on **Java 17+** methods currently in use. Where `StrictMath` has a notable historical difference, the table notes it clearly.

| Operation | `Math` | `StrictMath` | Behavior on overflow |
| --- | --- | --- | --- |
| Add | `Math.addExact(x, y)` | `StrictMath.addExact(x, y)` | Throws `ArithmeticException` |
| Subtract | `Math.subtractExact(x, y)` | `StrictMath.subtractExact(x, y)` | Throws `ArithmeticException` |
| Multiply | `Math.multiplyExact(x, y)` | `StrictMath.multiplyExact(x, y)` | Throws `ArithmeticException` |
| Increment by 1 | `Math.incrementExact(x)` | `StrictMath.incrementExact(x)` | Throws if `x` is already at MAX |
| Decrement by 1 | `Math.decrementExact(x)` | `StrictMath.decrementExact(x)` | Throws if `x` is already at MIN |
| Negate | `Math.negateExact(x)` | `StrictMath.negateExact(x)` | Throws if `x` equals MIN |
| Convert `long` to `int` | `Math.toIntExact(value)` | `StrictMath.toIntExact(value)` | Throws if outside `int` range |
| Integer absolute value | `Math.absExact(x)` | `StrictMath.absExact(x)` | Throws if `x` equals MIN |

Except for `toIntExact` with signature `(long) → int`, the operations in the table have appropriate `int` and `long` overloads. `multiplyExact` also has the `(long, int) → long` overload (since Java 9).

### 4.1. Key version milestones

| API group | `Math` | `StrictMath` | Significance for Java 14 lesson |
| --- | --- | --- | --- |
| `addExact`, `subtractExact`, `multiplyExact(int,int)/(long,long)` | Java 8 | Java 8 | Existed prior to Java 14 and still widely used |
| `multiplyExact(long,int)` | Java 9 | Java 9 | Added mixed-argument `long` result option |
| `incrementExact`, `decrementExact`, `negateExact` | Java 8 | **Java 14** | Java 14 added the corresponding methods to `StrictMath` |
| `toIntExact` | Java 8 | Java 8 | Overflow-checked narrowing conversion |
| `absExact(int/long)` | **Java 15** | **Java 15** | Current method, **not present in Java 14** |
| `divideExact`, `floorDivExact`, `ceilDivExact` | **Java 18** | **Java 18** | Current methods, require building with a sufficiently new JDK |

**This is an API version table**, not advice to revert to older patterns. If a project sets `--release 17`, `absExact` compiles cleanly while the Java 18 exact division methods **do not**. For applications targeting original Java 14, `StrictMath.incrementExact`/`decrementExact`/`negateExact` are available, whereas `absExact` is not.

## 5. Addition: `addExact` equivalence between the two classes

Addition:

~~~java
int x = 20, y = 22;
int fromMath = Math.addExact(x, y);             // 42
int fromStrict = StrictMath.addExact(x, y);     // 42
~~~

**Relationship:** `Math.addExact(int,int)` and `StrictMath.addExact(int,int)` both return the mathematical sum if it fits in `int`, and both throw `ArithmeticException` on overflow. For `long`, use the `(long,long)` overload.

Boundary case:

~~~java
int x = Integer.MAX_VALUE;
int unchecked = x + 1; // -2147483648

// Both statements below cause ArithmeticException:
// Math.addExact(x, 1);
// StrictMath.addExact(x, 1);
~~~

If the business goal is a sum **that must never wrap around**, choose either `addExact` method. If the goal is intentional modular arithmetic (e.g., certain hashing algorithms), ordinary operators may be right; state the intent explicitly rather than treating every wraparound as a bug.

## 6. Subtraction: `subtractExact` and the lower bound of integer types

~~~java
int remainA = Math.subtractExact(40, 2);       // 38
int remainB = StrictMath.subtractExact(40, 2); // 38
~~~

Dangerous case:

~~~java
int x = Integer.MIN_VALUE;
int unchecked = x - 1; // 2147483647

// Throws ArithmeticException:
// Math.subtractExact(x, 1);
// StrictMath.subtractExact(x, 1);
~~~

**Relationship:** Both `subtractExact` variants detect overflow identically. Ordinary `-` in source code has no overflow checking, whereas `subtractExact` does.

A related misconception: `Math.abs(x)` (without `Exact`) **does not handle overflow** when `x` is `Integer.MIN_VALUE` or `Long.MIN_VALUE`. Use `absExact` from Java 15 onward when that boundary must be detected.

## 7. Multiplication: `multiplyExact` and overload selection traps

### 7.1. Multiplying two `int`s

~~~java
int a = 9, b = 7;
int p1 = Math.multiplyExact(a, b);             // 63
int p2 = StrictMath.multiplyExact(a, b);       // 63
~~~

When the product exceeds `int`:

~~~java
int a = 50_000, b = 50_000;
int wrapped = a * b; // -1794967296

// Throws ArithmeticException:
// Math.multiplyExact(a, b);
// StrictMath.multiplyExact(a, b);
~~~

### 7.2. Common mistake: assigning to `long` does not rescue an earlier overflow

~~~java
int a = 50_000;
int b = 50_000;

long wrong = a * b;           // -1794967296L: int overflowed before assignment.
long correct = (long) a * b;  // 2500000000L: multiplied in long.
long exact = Math.multiplyExact((long) a, b); // 2500000000L.
~~~

**Rule:** Operand types determine the arithmetic width during evaluation. Once `int * int` has overflowed, assigning to `long` only widens the **already wrong value**.

With `Math.multiplyExact(long,int)` or `StrictMath.multiplyExact(long,int)`, the return type is `long`. Those methods throw **if the product exceeds `long`**, not because it exceeds `int`.

### 7.3. Where should the cast go?

~~~java
int quantity = 50_000;
int unitPrice = 50_000;

long cents = Math.multiplyExact((long) quantity, unitPrice);
~~~

This guarantees **64-bit width before multiplication**. If the `long` value can still exceed bounds due to huge inputs, `multiplyExact(long,int)` reports overflow. For financial domains involving fractions, exchange rates, or rounding rules, `BigDecimal` with a scale/rounding policy is usually more suitable than `double`; integer overflow checking is only **one part of a data policy**.

## 8. Increment, decrement, and negate: the three Java 14 additions to StrictMath

This section is especially important when studying the Java 14 module.

### 8.1. `incrementExact`

~~~java
int nextMath = Math.incrementExact(41);           // 42
int nextStrict = StrictMath.incrementExact(41);   // 42
~~~

Both methods **throw `ArithmeticException` when the input equals `Integer.MAX_VALUE`** (or `Long.MAX_VALUE` for the `long` overload).

Compare with the ordinary operator:

~~~java
int x = Integer.MAX_VALUE;
int wrapped = ++x; // -2147483648, does not throw ArithmeticException.
~~~

If a variable is a sequence number that **must not repeat after MAX**, `incrementExact` detects when the type or design must change instead of silently turning IDs negative.

### 8.2. `decrementExact`

~~~java
int nextMath = Math.decrementExact(42);           // 41
int nextStrict = StrictMath.decrementExact(42);   // 41
~~~

Throws when the input is `Integer.MIN_VALUE` or `Long.MIN_VALUE`, respectively. Ordinary `--x` wraps around instead.

### 8.3. `negateExact`

~~~java
int negatedMath = Math.negateExact(-42);          // 42
int negatedStrict = StrictMath.negateExact(-42);  // 42
~~~

Why does negating `MIN_VALUE` overflow?

`int` has range `[-2^31, 2^31 - 1]`. Positive `2^31` **cannot be represented as `int`**. Therefore:

~~~java
int min = Integer.MIN_VALUE;
int wrapped = -min; // -2147483648, still negative.

// Both methods throw ArithmeticException:
// Math.negateExact(min);
// StrictMath.negateExact(min);
~~~

**Java 14 relationship:** `Math.incrementExact`/`decrementExact`/`negateExact` have existed since Java 8; their **counterparts in `StrictMath` were added in Java 14**. Never say "Java 14 invented checked arithmetic for Math"—that is historically inaccurate.

## 9. Overflow-checked narrowing: `toIntExact` and ordinary casting

### 9.1. Casting `(int)` can drop bits

~~~java
long value = (long) Integer.MAX_VALUE + 1L;
int narrowed = (int) value; // -2147483648.
~~~

Casting from `long` to `int` retains the low-order bits per Java conversion rules without range checking. Converting a large domain quantity that does not fit in `int` can yield a corrupted yet syntactically valid number.

### 9.2. `toIntExact` reports errors

~~~java
long safeValue = 42L;
int a = Math.toIntExact(safeValue);        // 42
int b = StrictMath.toIntExact(safeValue);  // 42
~~~

For `long value = (long) Integer.MAX_VALUE + 1L`, both throw `ArithmeticException`.

**Relationship:** Both methods share the signature `(long) → int` and identical success/failure conditions. They **do not** check prior `long` operations that produced `value`. If `value` already overflowed in an earlier `long` operation, `toIntExact` cannot recover the original mathematical value.

### 9.3. Operation bounds matter even more than conversion bounds

~~~java
long x = Long.MAX_VALUE;
long bad = x + 1L;      // Long.MIN_VALUE, already overflowed.
int narrowed = (int) bad; // 0, does not report the addition overflow.
~~~

To check **addition** in the `long` domain, use:

~~~java
long x = Long.MAX_VALUE;
// long safe = Math.addExact(x, 1L); // ArithmeticException at addition.
~~~

Then, if you need to convert the `long` result to `int`, call `toIntExact`. **No single trailing `toIntExact` call can replace overflow checks in earlier steps.**

## 10. Absolute value: `abs` vs `absExact` (Java 15+)

On modern JDKs there are two method families:

~~~java
Math.abs(intValue)
Math.absExact(intValue)

StrictMath.abs(intValue)
StrictMath.absExact(intValue)
~~~

For normal inputs, `abs` and `absExact` return identical results. However, at `Integer.MIN_VALUE` or `Long.MIN_VALUE`:
- `Math.abs(MIN_VALUE)` and `StrictMath.abs(MIN_VALUE)` return the **negative `MIN_VALUE` itself**, because no matching positive value exists in the type.
- `Math.absExact(MIN_VALUE)` and `StrictMath.absExact(MIN_VALUE)` throw **`ArithmeticException`**.

Example:

~~~java
int min = Integer.MIN_VALUE;
System.out.println(Math.abs(min)); // -2147483648.

// Throws ArithmeticException on Java 15+:
// Math.absExact(min);
// StrictMath.absExact(min);
~~~

**Version milestone:** `absExact` was added in **Java 15**, so **do not** use it in programs required to compile strictly on Java 14. This lesson recommends the API because it **remains supported**, while noting the historical boundary to avoid compilation errors.

## 11. Widening multiplication: `multiplyFull` and `multiplyHigh` are not `multiplyExact`

Not every method containing "multiply" in `Math`/`StrictMath` **checks overflow and throws an exception**.

### 11.1. `multiplyFull(int,int) → long`

~~~java
long fullA = Math.multiplyFull(50_000, 50_000);       // 2500000000L
long fullB = StrictMath.multiplyFull(50_000, 50_000); // 2500000000L
~~~

The product of two signed `int`s **is always completely representable in `long`**, because a 32-bit×32-bit product fits inside 64 bits. Therefore, `multiplyFull` returns the **full mathematical product as `long`**; it never needs to throw an `int` overflow exception.

Comparing the approaches:

| Expression | Result type | Example `50_000 × 50_000` |
| --- | --- | --- |
| `a * b` with two `int`s | `int` | `-1794967296` due to overflow |
| `Math.multiplyExact(a, b)` with two `int`s | `int` | Throws `ArithmeticException` |
| `Math.multiplyFull(a, b)` | `long` | `2500000000`, no result lost |
| `Math.multiplyExact((long) a, b)` | `long` | `2500000000`, reports error if `long` overflows later |

Both `Math.multiplyFull` and `StrictMath.multiplyFull` have existed since Java 9 and remain supported. This is a clean solution when multiplying two `int`s and **returning a wider result**, rather than forcing the result to fit in `int`.

### 11.2. `multiplyHigh(long,long) → long`

`Math.multiplyHigh(x, y)` and `StrictMath.multiplyHigh(x, y)` return the **upper 64 bits** of the signed 128-bit product of two `long`s. They **do not return the full 128-bit product**, nor do they **report overflow like `multiplyExact(long,long)`**.

Verification example:

~~~java
long highA = Math.multiplyHigh(Long.MIN_VALUE, -1L);       // 0.
long highB = StrictMath.multiplyHigh(Long.MIN_VALUE, -1L); // 0.
~~~

Why `0`? The mathematical product `(-2^63) × (-1) = 2^63` fits in 128 bits with upper 64 bits equal to 0, while the lower half holds the sign bit. Calling `multiplyExact(Long.MIN_VALUE, -1L)`, by contrast, makes both `Math` and `StrictMath` throw `ArithmeticException` because `2^63` exceeds signed `long`.

**Conclusion:** `multiplyFull` and `multiplyHigh` are tools for **widening/extracting bits of a product**; they do not replace each other or share the overflow-throwing policy of `multiplyExact`.

## 12. Division: `/` operator, `floorDiv`, and Java 18+ checked division

### 12.1. Ordinary integer division

The `/` operator on two integers divides by **truncating toward 0**:

~~~java
System.out.println(-7 / 3); // -2
~~~

Special case:

~~~java
int min = Integer.MIN_VALUE;
System.out.println(min / -1); // -2147483648, overflows without throwing.
~~~

Dividing by `0` with `/` on integers still **throws `ArithmeticException`**; failing to catch overflow does **not** mean this operator ignores all errors.

### 12.2. `floorDiv` is not `divideExact`

~~~java
System.out.println(Math.floorDiv(-7, 3));       // -3.
System.out.println(StrictMath.floorDiv(-7, 3)); // -3.
~~~

`floorDiv` rounds the algebraic quotient toward **negative infinity**, differing from `-2` produced by `-7 / 3`. Both `Math.floorDiv` and `StrictMath.floorDiv` have identical semantics and appropriate `int`/`long` overloads.

**Pitfall:** `floorDiv(Integer.MIN_VALUE, -1)` in current versions does not automatically check overflow the way `divideExact` does; the special case returns `Integer.MIN_VALUE`. Do not use `floorDiv` as an "all-overflow-checked division."

### 12.3. Java 18 added `...Exact` variants for division

On **Java 18 and newer**, both `Math` and `StrictMath` provide:

| Goal | `Math` | `StrictMath` |
| --- | --- | --- |
| Integer division, truncation, overflow check | `Math.divideExact(x, y)` | `StrictMath.divideExact(x, y)` |
| Floor division toward negative infinity, overflow check | `Math.floorDivExact(x, y)` | `StrictMath.floorDivExact(x, y)` |
| Ceiling division toward positive infinity, overflow check | `Math.ceilDivExact(x, y)` | `StrictMath.ceilDivExact(x, y)` |

All three groups **throw `ArithmeticException`** if the divisor is 0 or `MIN_VALUE / -1` overflows. Return values for normal inputs follow each method's rounding rule:

~~~java
// Available only on Java 18+:
int trunc = Math.divideExact(-7, 3);   // -2
int floor = Math.floorDivExact(-7, 3); // -3
int ceil = Math.ceilDivExact(-7, 3);   // -2
~~~

`floorDiv` and `floorMod`, `ceilDiv` and `ceilMod` also provide paired quotient/remainder rules. They are useful when dividing negative numbers or computing bucket indices. **Do not equate** "floor" or "ceil" with "exact"; the `Exact` suffix in this division family signals that **`MIN/-1` overflow is rejected**, while the rounding mode is determined by the method name.

**Compilation boundary:** When using `javac --release 17`, calls to `divideExact`/`floorDivExact`/`ceilDivExact` **are not recognized**, even if compiling with a JDK 24 compiler. Use `--release 21` (or a release supporting 18+) for the dedicated example in Section 15.

## 13. Complete Java 17+ example: Math and StrictMath share identical behavior

This example verifies:
- `...Exact` methods when the calculation is **valid**.
- `...Exact` methods when the calculation **overflows**.
- Differences from ordinary operators, widening, and `multiplyFull`.
- Boundaries of `floorDiv` and `abs`.
- The `multiplyHigh` relationship between `Math` and `StrictMath`.

For consistent stdout, the program converts **`ArithmeticException` into its exception name string** solely for the **demo/test**; catching and discarding exceptions in application logic is not recommended.

**Save as `MathStrictMathExactDemo.java`:**

~~~java
import java.util.function.IntSupplier;
import java.util.function.LongSupplier;

public final class MathStrictMathExactDemo {
    static String intResult(IntSupplier op) {
        try {
            return Integer.toString(op.getAsInt());
        } catch (ArithmeticException ex) {
            return "ArithmeticException";
        }
    }

    static String longResult(LongSupplier op) {
        try {
            return Long.toString(op.getAsLong());
        } catch (ArithmeticException ex) {
            return "ArithmeticException";
        }
    }

    static void pair(String label, IntSupplier mathOp, IntSupplier strictOp) {
        String m = intResult(mathOp);
        String s = intResult(strictOp);
        System.out.println(label + ": Math=" + m
                + ", StrictMath=" + s + ", same=" + m.equals(s));
    }

    public static void main(String[] args) {
        pair("add", () -> Math.addExact(40, 2),
                () -> StrictMath.addExact(40, 2));
        pair("add overflow", () -> Math.addExact(Integer.MAX_VALUE, 1),
                () -> StrictMath.addExact(Integer.MAX_VALUE, 1));
        pair("subtract", () -> Math.subtractExact(40, 2),
                () -> StrictMath.subtractExact(40, 2));
        pair("subtract overflow", () -> Math.subtractExact(Integer.MIN_VALUE, 1),
                () -> StrictMath.subtractExact(Integer.MIN_VALUE, 1));
        pair("multiply", () -> Math.multiplyExact(9, 7),
                () -> StrictMath.multiplyExact(9, 7));
        pair("multiply overflow", () -> Math.multiplyExact(50_000, 50_000),
                () -> StrictMath.multiplyExact(50_000, 50_000));
        pair("increment overflow", () -> Math.incrementExact(Integer.MAX_VALUE),
                () -> StrictMath.incrementExact(Integer.MAX_VALUE));
        pair("decrement overflow", () -> Math.decrementExact(Integer.MIN_VALUE),
                () -> StrictMath.decrementExact(Integer.MIN_VALUE));
        pair("negate overflow", () -> Math.negateExact(Integer.MIN_VALUE),
                () -> StrictMath.negateExact(Integer.MIN_VALUE));
        pair("toIntExact overflow",
                () -> Math.toIntExact((long) Integer.MAX_VALUE + 1L),
                () -> StrictMath.toIntExact((long) Integer.MAX_VALUE + 1L));
        pair("absExact overflow", () -> Math.absExact(Integer.MIN_VALUE),
                () -> StrictMath.absExact(Integer.MIN_VALUE));

        int max = Integer.MAX_VALUE;
        System.out.println("unchecked add=" + (max + 1));
        System.out.println("unchecked multiply=" + (50_000 * 50_000));
        System.out.println("widened multiply=" + (50_000L * 50_000));
        System.out.println("Math.multiplyFull=" + Math.multiplyFull(50_000, 50_000));
        System.out.println("StrictMath.multiplyFull="
                + StrictMath.multiplyFull(50_000, 50_000));
        System.out.println("Math.multiplyExact(long,int)="
                + longResult(() -> Math.multiplyExact(50_000L, 50_000)));
        System.out.println("unchecked division=" + (Integer.MIN_VALUE / -1));
        System.out.println("truncating -7/3=" + (-7 / 3));
        System.out.println("Math.floorDiv(-7,3)=" + Math.floorDiv(-7, 3));
        System.out.println("StrictMath.floorDiv(-7,3)="
                + StrictMath.floorDiv(-7, 3));
        System.out.println("Math.abs(MIN)=" + Math.abs(Integer.MIN_VALUE));
        System.out.println("Math.multiplyHigh(MIN,-1)="
                + Math.multiplyHigh(Long.MIN_VALUE, -1L));
        System.out.println("StrictMath.multiplyHigh(MIN,-1)="
                + StrictMath.multiplyHigh(Long.MIN_VALUE, -1L));
    }
}
~~~

### 13.1. Compile/run

~~~bash
javac -encoding UTF-8 --release 17 MathStrictMathExactDemo.java
java MathStrictMathExactDemo
~~~

### 13.2. Verified exact stdout

The program was **compiled with `--release 17` and run on modern OpenJDK**, yielding the following output:

~~~text
add: Math=42, StrictMath=42, same=true
add overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
subtract: Math=38, StrictMath=38, same=true
subtract overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
multiply: Math=63, StrictMath=63, same=true
multiply overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
increment overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
decrement overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
negate overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
toIntExact overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
absExact overflow: Math=ArithmeticException, StrictMath=ArithmeticException, same=true
unchecked add=-2147483648
unchecked multiply=-1794967296
widened multiply=2500000000
Math.multiplyFull=2500000000
StrictMath.multiplyFull=2500000000
Math.multiplyExact(long,int)=2500000000
unchecked division=-2147483648
truncating -7/3=-2
Math.floorDiv(-7,3)=-3
StrictMath.floorDiv(-7,3)=-3
Math.abs(MIN)=-2147483648
Math.multiplyHigh(MIN,-1)=0
StrictMath.multiplyHigh(MIN,-1)=0
~~~

### 13.3. Meaning of the output groups

**`same=true` lines:** In every demonstrated case, both `Math` and `StrictMath` return the **same number** or both report **`ArithmeticException`**. This lesson does not compare exception message strings, as those are not a contract to depend on across implementations.

**`unchecked add/multiply`:** `+` and `*` on `int` can overflow to negative numbers even when the mathematical result is positive.

**`widened multiply`:** Making one operand `long` **before** multiplying keeps the result in the wider range.

**`multiplyFull`:** When both operands are `int`, `multiplyFull` returns the full `long` product without requiring the result to fit in `int` as `multiplyExact(int,int)` does.

**`unchecked division`:** `Integer.MIN_VALUE / -1` overflows without throwing; a special integer division quirk to understand before choosing Java 18+ `divideExact`.

**`floorDiv`:** `-7/3` returns `-3` instead of `-2`; the difference stems from **rounding rules**, not overflow checking.

**`Math.abs(MIN)`:** Ordinary absolute value of `Integer.MIN_VALUE` stays negative; `absExact` prevents that via `ArithmeticException`.

**`multiplyHigh`:** Returns the high bits of a 128-bit product, not a replacement for `multiplyExact`.

## 14. Choosing the right operation based on business contracts

### 14.1. When to use `Math.*Exact` or `StrictMath.*Exact`?

**Use them** whenever exceeding the target integer type must be **detected**:
- Calculating monetary amounts in smallest integer units (cents, dong) under no-overflow rules.
- Incrementing counters/sequence numbers where wraparound is forbidden.
- Computing constrained byte counts, quantities, indices, or offsets.
- Narrowing `long` to `int` before passing to an API taking `int` sizes.

**Note:** Overflow exceptions still need meaningful handling—such as rejecting input, returning a validation error, or widening storage—never catching and substituting `0`.

### 14.2. When are ordinary operators appropriate?

Some algorithms intentionally use arithmetic modulo 2^32 or 2^64, such as certain hash functions or bit-level algorithms. In those cases, `+`/`*` with wraparound can be part of the design.

**However:** relying on wraparound must be a **documented decision**, not an accidental consequence of overflow.

### 14.3. When to use `BigInteger`?

If integers can exceed even `long` while the application must still compute an exact mathematical result:

~~~java
import java.math.BigInteger;

BigInteger a = BigInteger.valueOf(Long.MAX_VALUE);
BigInteger b = a.add(BigInteger.ONE); // 9223372036854775808
~~~

This is a **snippet** to place inside an appropriate class/method. `BigInteger` has arbitrary integer precision bounded by memory/resources, instead of stopping at 64 bits and throwing `ArithmeticException` at the `long` boundary. However, `BigInteger` **does not replace** validation on input size, resources, iteration counts, or business limits.

### 14.4. When to use `BigDecimal`?

Financial data with decimal fractions may require **`BigDecimal`** to manage scale, precision, and rounding. `Math.addExact` handles **fixed-width integer types** and does not solve `double` floating-point drift or currency rounding rules.

For example, storing smallest integer monetary units as `long` with `Math.addExact` fits many systems; if exchange rates or fractional parts are needed, use an appropriate decimal policy.

## 15. Separate example for newer division methods (Java 18+, run with JDK 21+)

**Do not merge this snippet into the Java 17 program in Section 13** if the build requires `--release 17`.

Save as **`MathDivExact21Demo.java`**:

~~~java
public final class MathDivExact21Demo {
    public static void main(String[] args) {
        System.out.println("divideExact=" + Math.divideExact(10, 2));
        System.out.println("StrictMath.divideExact="
                + StrictMath.divideExact(10, 2));
        System.out.println("floorDivExact(-7,3)="
                + Math.floorDivExact(-7, 3));
        System.out.println("ceilDivExact(-7,3)="
                + Math.ceilDivExact(-7, 3));
        System.out.println("StrictMath.floorDivExact(-7,3)="
                + StrictMath.floorDivExact(-7, 3));
        System.out.println("StrictMath.ceilDivExact(-7,3)="
                + StrictMath.ceilDivExact(-7, 3));

        try {
            Math.divideExact(Integer.MIN_VALUE, -1);
        } catch (ArithmeticException ex) {
            System.out.println("Math.divideExact(MIN,-1)=ArithmeticException");
        }
        try {
            StrictMath.divideExact(Integer.MIN_VALUE, -1);
        } catch (ArithmeticException ex) {
            System.out.println(
                    "StrictMath.divideExact(MIN,-1)=ArithmeticException");
        }
    }
}
~~~

Compile/run:

~~~bash
javac -encoding UTF-8 --release 21 MathDivExact21Demo.java
java MathDivExact21Demo
~~~

**Exact stdout verified with `--release 21` on a recent JDK:**

~~~text
divideExact=5
StrictMath.divideExact=5
floorDivExact(-7,3)=-3
ceilDivExact(-7,3)=-2
StrictMath.floorDivExact(-7,3)=-3
StrictMath.ceilDivExact(-7,3)=-2
Math.divideExact(MIN,-1)=ArithmeticException
StrictMath.divideExact(MIN,-1)=ArithmeticException
~~~

**Note:** The API milestone is **Java 18**, not Java 21. Using `--release 21` simply verifies it on a modern LTS release supporting those APIs. `ArithmeticException` is intentionally caught in the example so the program continues printing subsequent cases.

## 16. Pitfalls when comparing equivalent methods

| Misconception | Reality | How to avoid |
| --- | --- | --- |
| `StrictMath.addExact` detects overflow better than `Math.addExact` | Corresponding methods share identical integer semantics | Pick one class consistently with coding style |
| Replacing all `Math` with `StrictMath` fixes overflow | Ordinary `+`/`*` operators still lack overflow checks | Use `...Exact` at the computation site |
| Java 14 introduced `Math.incrementExact` | `Math.incrementExact` is from Java 8; `StrictMath.incrementExact` is from Java 14 | Check the `Since` tag on each class |
| `Math.abs` always returns a non-negative number | `Math.abs(Integer.MIN_VALUE)` stays negative | Use `absExact` on JDK ≥15 |
| `long result = a * b` with two `int`s cannot overflow | `int` multiplication can overflow **before assignment** | Cast beforehand or use `multiplyFull` |
| `multiplyFull` is just `multiplyExact` with another name | `multiplyFull(int,int)` returns the full `long` product | Choose based on desired return type |
| `multiplyHigh` returns a "safe" `long` product | It only returns the **upper 64 bits** of a 128-bit product | Choose `multiplyExact`/`BigInteger` as required |
| `toIntExact` checks every calculation that produced the number | It only checks the `long` value when narrowing to `int` | Check each addition/multiplication if needed |
| `floorDiv` always detects overflow | `MIN/-1` can still return MIN | Use Java 18+ `floorDivExact` if reporting is needed |
| `divideExact` exists in Java 17 | That API is from Java 18 | Use only with a matching release target |
| `ArithmeticException` is a checked exception | It is an **unchecked exception** extending `RuntimeException` | No mandatory `throws`, yet handle at business boundaries |
| Exception message is always `"integer overflow"` | Message text is not a stable contract | Check exception type and conditions; do not parse messages |
| `Math` and `StrictMath` house **exact** floating-point operations | Floating-point uses precision/rounding and can yield `Infinity`/`NaN` | Distinguish integer checked arithmetic from FP |
| `+` on `long` cannot overflow | `long` is also finite | Use `addExact(long,long)` or `BigInteger` |
| Using `Math.addExact` avoids null unboxing errors | A null `Integer` still throws NPE on unboxing | Validate null first, then choose overload |

## 17. Exception semantics and handling

### 17.1. No need for `try/catch` around every calculation

~~~java
static long total(long current, long delta) {
    return Math.addExact(current, delta);
}
~~~

This is an **illustrative method**. On overflow, `ArithmeticException` can propagate to callers so the API layer decides how to report the error. If a service contract specifies returning a validation error for out-of-range values, handle it at the proper boundary (e.g., HTTP handler or message processor).

### 17.2. Do not catch the exception and use a corrupted number

~~~java
// DO NOT do this:
static int badTotal(int a, int b) {
    try {
        return Math.addExact(a, b);
    } catch (ArithmeticException ex) {
        return a + b; // Falls back to wrapped number; defeats the check.
    }
}
~~~

This is an **anti-pattern example**, not advice. It hides failures behind out-of-contract results.

### 17.3. Alternative policies must be designed upfront

If an application explicitly requires **saturating arithmetic** (clamping at MIN/MAX on overflow), that is a **different contract** from `addExact`. Java does not turn `addExact` into saturating arithmetic. You can write your own bounds-checked clamping method, testing both signs, `MIN/MAX`, and evaluation order.

An application requiring exact large numbers should normally use `BigInteger` rather than misusing saturation when business semantics forbid clamping.

### 17.4. Checking null and wrapper types

~~~java
Integer quantity = null;
// int next = Math.incrementExact(quantity); // NPE when unboxing null.
~~~

This error is **not an overflow `ArithmeticException`**. Even though `Math` and `StrictMath` share the same overflow-checking contract, null wrappers must still be handled per input contracts.

## 18. Exercises with answers

### Exercise 1 — Do both calls share the same contract?

~~~java
int a = Math.subtractExact(100, 40);
int b = StrictMath.subtractExact(100, 40);
~~~

**Answer:** `a == b == 60`. For valid `int` values, both methods return identical results; for overflowing subtraction, both throw `ArithmeticException`.

### Exercise 2 — Java 14 historical milestone

**Question:** Did `Math.negateExact` only appear in Java 14?

**Answer:** **No**. `Math.negateExact` has existed since **Java 8**, while `StrictMath.negateExact` was added in **Java 14**. The `Exact` naming in both continues to mean overflow checking and is neither superseded nor legacy.

### Exercise 3 — Why is this multiplication wrong?

~~~java
int a = 50_000;
int b = 50_000;
long amount = a * b;
~~~

**Answer:** `a * b` is computed in `int` and **overflows before assignment**, leaving `amount == -1794967296L`. You can use `Math.multiplyFull(a,b)` or `Math.multiplyExact((long)a,b)` to obtain `2500000000L`.

### Exercise 4 — `MIN_VALUE` and unary minus

~~~java
int min = Integer.MIN_VALUE;
System.out.println(-min);
~~~

**Answer:** Prints `-2147483648` due to wraparound overflow. Both `Math.negateExact(min)` and `StrictMath.negateExact(min)` throw `ArithmeticException`.

### Exercise 5 — `abs` contract

**Question:** How do `Math.abs(Integer.MIN_VALUE)` and `Math.absExact(Integer.MIN_VALUE)` differ?

**Answer:** `Math.abs` returns the negative value `Integer.MIN_VALUE`; `Math.absExact` throws `ArithmeticException`. `absExact` has existed since Java 15.

### Exercise 6 — Conversion rules

~~~java
long n = 2_147_483_648L;
int x = (int) n;
~~~

**Answer:** `x == -2147483648`. Both `Math.toIntExact(n)` and `StrictMath.toIntExact(n)` throw `ArithmeticException` to prevent data loss.

### Exercise 7 — Three divisions

Given `x = -7`, `y = 3`, state the results of:
- `x / y`.
- `Math.floorDiv(x,y)`.
- `Math.ceilDivExact(x,y)` (JDK 18+).

**Answer:** Respectively: **-2, -3, -2**. The latter two differ in rounding direction; `Exact` in `ceilDivExact` also reports overflow.

### Exercise 8 — Choosing checked arithmetic vs. wider result

You want to multiply two `int`s allowing products larger than `Integer.MAX_VALUE`, **while keeping the result an exact integer**.

**Answer:** Choose `Math.multiplyFull(int,int)` returning `long` or cast one operand to `long` before multiplying. Do not use `Math.multiplyExact(int,int)` if exceeding `int` is completely valid in the domain.

### Exercise 9 — Generalizing identical outputs

**Question:** Do `Math.*Exact` and `StrictMath.*Exact` returning the same numbers/exceptions on all tested cases prove the JVM uses the same implementation?

**Answer:** **No**. It confirms **observable semantics** within tested cases; internal implementation, JIT intrinsics, and optimizations may differ and are not a contract applications may assume.

### Exercise 10 — Combining multiple checked operations

Compute `total = base + count * unit` where all inputs are `long`; no step may overflow.

**Reference answer:**

~~~java
static long total(long base, long count, long unit) {
    long product = Math.multiplyExact(count, unit);
    return Math.addExact(base, product);
}
~~~

If the product overflows `long`, the error arises right at `multiplyExact`. If the product is valid yet the sum overflows, `addExact` throws `ArithmeticException`. If the product must support even larger values, compute with `BigInteger` and validate result bounds per contract.

## 19. Checklist when choosing Math or StrictMath for exact arithmetic

- [ ] Know **each operand's type** (`int`, `long`) and the desired result type.
- [ ] Specify the right overload, **widening before computing** if `long` is needed.
- [ ] Use `Math/StrictMath.*Exact` when **overflow must be detected**.
- [ ] Do not confuse ordinary operators with checked arithmetic.
- [ ] Know `Math` and `StrictMath` share **equivalent overflow-checking behavior** for matching methods.
- [ ] Understand the Java 14 point: `StrictMath.incrementExact`/`decrementExact`/`negateExact` were added after their `Math` counterparts.
- [ ] Note that `absExact` is from Java 15 and exact division is from Java 18.
- [ ] Distinguish `multiplyFull`/`multiplyHigh` from `multiplyExact`.
- [ ] Distinguish `floorDiv`/`ceilDiv` from `floorDivExact`/`ceilDivExact`.
- [ ] Do not use `toIntExact` to "fix" overflow that occurred in an earlier addition/multiplication.
- [ ] Check for `null` if numbers arrive as `Integer`/`Long` wrappers.
- [ ] Consider `BigInteger` when magnitudes exceed `long`, and `BigDecimal` for exact decimal fractions.
- [ ] Test **MAX/MIN, 0, -1, near-boundary values, and mixed-type operands**.
- [ ] Do not parse `ArithmeticException` message strings in business logic.
- [ ] Verify `--release` before using APIs newer than the target JDK.

## 20. Key takeaways

1. **Corresponding `StrictMath.*Exact` and `Math.*Exact` methods share the same integer overflow-checking semantics**: returning exact results in the target type, and throwing `ArithmeticException` when out of bounds.
2. **The Java 14 connection** is that `StrictMath.incrementExact`, `StrictMath.decrementExact`, and `StrictMath.negateExact` were added to `StrictMath`, whereas `Math` already had the matching methods since Java 8.
3. **There is no extra overflow-safety advantage** merely from picking `StrictMath` over `Math` for exact integer methods.
4. Integer operators `+`, `-`, `*`, and unary `-` **wrap around** on overflow; `...Exact` detects overflow instead of continuing with wrong results.
5. **Widen before computing:** `(long) a * b`, `Math.multiplyExact((long)a,b)`, or `Math.multiplyFull(a,b)` when an `int*int` product must be preserved accurately in `long`.
6. `toIntExact` checks **narrowing `long → int`**, and cannot repair an operation that already overflowed earlier.
7. `absExact` (Java 15+) and `divideExact`/`floorDivExact`/`ceilDivExact` (Java 18+) remain valid modern APIs, though their version targets must be respected.
8. **Equivalence in results and exception types does not guarantee identical implementation, speed, or exception messages.** Choose the API by contract, readability, and project requirements.

**Current official references:**
- [Oracle Java SE 17 — StrictMath](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/StrictMath.html): exact methods, `Since` tags, and "See Also" links to `Math` equivalents.
- [Oracle Java SE 17 — Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): `addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, `negateExact`, `toIntExact`, `absExact`, `multiplyFull`, and `multiplyHigh`.
- [Oracle Java SE 21 — StrictMath](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StrictMath.html): newer methods for exact division and overflow conditions.
- [Oracle Java SE 21 — Math](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html): `divideExact`, `floorDivExact`, `ceilDivExact`, and related methods.
- [Java SE 17 JLS — `4.2.1 Integral Types and Values`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.2.1): `int`/`long` ranges.
- [Java SE 17 JLS — `15.17.2 Division Operator`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.17.2): integer division, division by 0, and `MIN/-1`.
- [Java SE 17 JLS — `15.18.2 Additive Operators for Numeric Types`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.18.2): integer overflow rules for addition/subtraction operators.