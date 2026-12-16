# Java Integer Semantics Differ from Mathematical Integers

## Learning Objectives

In mathematics, the set of integers `ℤ` has no upper or lower bound. In Java, integer types such as `int` and `long` have a **finite bit width**, so a syntactically valid calculation does not necessarily yield the same result as arithmetic over `ℤ`. Overflow, integer division, remainder sign rules, type conversions, and bit shifts all have specific semantics.

This difference is critical in source and bytecode static analysis: to detect bugs, prove invariants, or check security risks, an analyzer must reason accurately about **the values Java actually computes**, rather than mechanically applying mathematical integer rules.

After this lesson, you will be able to:

1. State the value ranges and representation rules of Java's integer types.
2. Compute results of overflowing addition/subtraction/multiplication, division, and remainder with negative numbers.
3. Distinguish widening types before an operation from casting after an operation; spot bugs in casts, compound assignment operators, and literals.
4. Explain why certain algebraic deductions and comparisons that hold on `ℤ` fail for `int`/`long`.
5. Read static analysis warnings accurately and choose justified overflow checks in Java.

## 1. Value Ranges: `ℤ` vs. Java Integer Types

| Java type | Bit width | Value range | Notes |
| --- | ---: | --- | --- |
| `byte` | 8 | -128 to 127 | Signed |
| `short` | 16 | -32,768 to 32,767 | Signed |
| `char` | 16 | 0 to 65,535 | Unsigned; represents one UTF-16 code unit, not necessarily a full Unicode character |
| `int` | 32 | -2,147,483,648 to 2,147,483,647 | Signed, commonly used in general arithmetic |
| `long` | 64 | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | Signed, literal suffix `L` when needed |

Mathematical integers can grow without bound; `int` has only **2³² bit patterns**. Java interprets `int` bit patterns using **two's complement** representation: the highest bit participates in representing the sign. Similarly, `long` has 2⁶⁴ bit patterns and a 64-bit signed integer range.

A few handy boundaries:

```java
int max = Integer.MAX_VALUE; //  2_147_483_647
int min = Integer.MIN_VALUE; // -2_147_483_648
long big = 3_000_000_000L;  // Exceeds int range but fits in long
```

An `int` **does not turn into a `long` simply because the mathematical result is too large**. Expression type is fixed by Java's typing and numeric conversion rules before the expression is evaluated.

### Viewing `int` as a 32-Bit Pattern

When integer addition, subtraction, or multiplication executes via its opcodes, the result keeps the low 32 bits and reinterprets them as a signed value. We can describe the bit pattern using modular arithmetic:

```text
int result bit pattern = (mathematical integer result) mod 2^32
```

Example:

```text
2_147_483_647 + 1 = 2_147_483_648     (over ℤ)
32-bit pattern    = 0x80000000
Java int value    = -2_147_483_648
```

**Caution:** This modulo model accurately describes addition/subtraction/multiplication and bit patterns. It **does not mean all Java operations are modular arithmetic**; division, remainder, signed comparisons, and exception throwing follow different rules.

## 2. Integer Overflow: Deterministic Results, No Automatic Exception

Consider:

```java
int a = Integer.MAX_VALUE;
int b = a + 1;
System.out.println(b); // -2147483648

int c = Integer.MIN_VALUE;
int d = c - 1;
System.out.println(d); // 2147483647

int e = 1_500_000_000 + 1_500_000_000;
System.out.println(e); // -1294967296
```

For `int` and `long`, addition, subtraction, and multiplication **wrap around within their bit width** on overflow without throwing `ArithmeticException`. This is defined Java semantics; never treat it as undefined behavior and arbitrarily deduce otherwise.

This breaks many propositions that hold over mathematical integers:

```java
int x = Integer.MAX_VALUE;
System.out.println(x + 1 > x); // false

int left  = 1_500_000_000;
int right = 1_500_000_000;
System.out.println(left + right >= 0); // false
```

The statement "`x + 1 > x` for all `x`" holds over `ℤ` but **is false for all `int`**. Likewise, "the sum of two non-negative numbers is non-negative" is not an invariant of `int` addition when overflow is possible.

### Distinguishing `int` Operations from Storing into `long`

```java
int a = 1_500_000_000;
int b = 1_500_000_000;

long wrong = a + b;         // -1294967296: int addition already overflowed
long correct = (long) a + b; // 3000000000: widens a before adding
long alsoWrong = (long) (a + b); // -1294967296
```

Java **evaluates addition in the operands' type first**, then assigns or casts the result to `long`. Casting after an operation has already overflowed cannot recover the lost bits.

With two `long` operands, widening to `long` also fails to prevent overflow when the result exceeds 64 bits; in that case, bounds checks or larger numeric representations are required.

## 3. Division and Remainder: Not Floor Division

For signed integers in Java, division `/` **truncates toward zero**. Remainder `%` is defined so that, whenever division is defined:

```text
a = (a / b) * b + (a % b)       for b != 0
```

Aside from the special overflow case `MIN_VALUE / -1`, the formula aligns with ordinary mathematical integer results; in Java, the identity holds under integer-type semantics. The sign of a non-zero remainder follows the sign of the **dividend** (`a`).

| Java expression | Result | Contrast with mathematical intuition |
| --- | ---: | --- |
| `7 / 3` | `2` | Discards fractional part |
| `-7 / 3` | `-2` | Truncates toward 0, does not floor to `-3` |
| `7 / -3` | `-2` | Truncates toward 0 |
| `-7 / -3` | `2` | Positive quotient |
| `7 % 3` | `1` | Remainder shares sign with dividend |
| `-7 % 3` | `-1` | Not `2` |
| `7 % -3` | `1` | Divisor sign does not determine remainder sign |
| `-7 % -3` | `-1` | Negative remainder |

Example of an array-indexing bug:

```java
int index = -1;
int size = 5;
int slot = index % size; // -1, not within [0, 4]
```

If you want a non-negative remainder for a positive divisor, use:

```java
int slot = Math.floorMod(index, size); // 4, when index = -1, size = 5
```

`Math.floorDiv(a, b)` gives the **floor** quotient and `Math.floorMod(a, b)` gives the matching remainder, e.g.:

```java
System.out.println(-7 / 3);            // -2
System.out.println(-7 % 3);            // -1
System.out.println(Math.floorDiv(-7, 3)); // -3
System.out.println(Math.floorMod(-7, 3)); //  2
```

Do not blindly replace `%` with `floorMod`: they serve different contracts, especially when the divisor can be negative.

### Two Edge Cases You Must Remember

**Division by zero:** integer division and remainder operators throw `ArithmeticException` when the denominator is zero.

```java
int n = 42;
// int q = n / 0; // Throws ArithmeticException if executed
// int r = n % 0; // Also throws ArithmeticException
```

**Minimum value divided by `-1`:** the absolute value of `Integer.MIN_VALUE` cannot be represented as a positive `int`:

```java
int min = Integer.MIN_VALUE;
System.out.println(min / -1); // -2147483648 (overflow), throws no exception
System.out.println(min % -1); // 0
System.out.println(-min);     // -2147483648
System.out.println(Math.abs(min)); // -2147483648
```

The same applies to `Long.MIN_VALUE`. When taking an absolute value or negating, **`Math.abs` does not guarantee a non-negative result for every signed integer**.

## 4. Promotion, Casting, and Compound Assignment Operators

### 4.1. Binary Numeric Promotion

In most binary arithmetic operations, `byte`, `short`, and `char` are **promoted to `int`**; if `long` is present, integer arithmetic runs in `long`. This occurs before assigning the result:

```java
byte a = 100;
byte b = 100;
int sum = a + b;      // 200: a and b are promoted to int
byte narrowed = (byte) (a + b); // -56: cast to 8-bit after addition
```

`sum` equaling 200 does not mean `byte` can hold 200. Casting from a wider integer type to a narrower one keeps the low-order bits (interpreted within the target type's range); the sign may flip.

### 4.2. Compound Assignment Operators Include an Implicit Cast

```java
byte count = 127;
count += 1;
System.out.println(count); // -128
```

With respect to types, `E1 op= E2` is equivalent to computing the operation and **casting to `E1`'s type**, with `E1` evaluated only once. Thus:

```java
byte count = 127;
// count = count + 1; // Does not compile: expression count + 1 is int
count = (byte) (count + 1); // -128, matching += value effect
```

`++` and `--` on narrow integer variables can also wrap around. An analyzer must know both the expression type and the storage type to avoid wrong conclusions.

### 4.3. Constants and Literals

```java
int a = 2_147_483_647;    // Valid: Integer.MAX_VALUE
long b = 3_000_000_000L;  // L suffix marks a long literal
// long c = 3_000_000_000; // Invalid: decimal literal exceeds int range
```

Java has special rules for compile-time integer constants, including literals representing the absolute value of the minimum value right after a minus sign. Never guess numeric ranges solely from the receiving variable: **literals and intermediate calculations follow their own types**.

## 5. Bit Shifts and Signed Comparisons

Java has three bit-shift operators for integers:

- `<<`: left shift; shifted-out bits are discarded; new low bits are filled with 0.
- `>>`: signed right shift; fills left bits with the sign bit.
- `>>>`: unsigned right shift (*logical right shift*); fills left bits with 0.

```java
System.out.println(-8 >> 1);  // -4
System.out.println(-8 >>> 1); // 2147483644
System.out.println(1 << 31);  // -2147483648
```

An error-prone detail: the shift distance **is not used raw**. For `int`, Java uses only the low 5 bits of the shift count (equivalent to modulo 32); for `long`, it uses the low 6 bits (modulo 64).

```java
System.out.println(1 << 32);   // 1, because 32 & 0x1f = 0
System.out.println(1L << 64);  // 1, because 64 & 0x3f = 0
System.out.println(1 << 33);   // 2, same as shifting by 1 bit
```

In mathematical integers, "left-shifting by 32 bits" might be thought of as multiplying by 2³²; Java's `1 << 32` returns 1. For `int`, shifts are also bounded to 32 bits, so not every shift can be interpreted as mathematical integer multiplication/division.

### APIs That Treat `int` as Unsigned

`int` remains signed under ordinary comparisons like `<` or `>`. When you need to compare **unsigned bit patterns**, Java provides APIs such as:

```java
int bits = -1; // Bit pattern 0xffffffff
System.out.println(bits < 1); // true: signed comparison
System.out.println(Integer.compareUnsigned(bits, 1) > 0); // true
```

Both `true` results answer **two different questions**: `-1 < 1` is true as signed `int`; bit pattern `0xffffffff` represents 4,294,967,295, which is greater than 1 as unsigned. Tracking signedness is critical in bounds checks, binary protocols, and bit-manipulation code.

## 6. Why Algebraic Transformations Can Break a Program

A static analyzer or optimizer must use transformations that **preserve Java semantics**, including overflow, signs, and exceptions. You cannot apply all laws of `ℤ` to deduce invariants for Java programs.

| Inference or transformation | Over mathematical integers | When applied to Java |
| --- | --- | --- |
| If `x >= 0` then `x + 1 > x` | True | False for `x = Integer.MAX_VALUE` |
| If `a >= 0`, `b >= 0` then `a + b >= 0` | True | False when addition overflows |
| If `x != 0` then `abs(x) > 0` | True | False for `x = Integer.MIN_VALUE` and `Math.abs(int)` |
| `a / b` equals real division rounded down | Can define floor division | False for negative numbers with Java `/` |
| `(a + b) / 2` is always integer average truncated toward 0 | True if `a+b` is over `ℤ` | Can be wrong if `a+b` overflows first |
| `(long) (a + b)` avoids `int` overflow | Cast absent in math expressions | False; must widen **before** adding |

Example of averaging two large numbers:

```java
int a = 1_500_000_000;
int b = 1_500_000_000;

int wrongAverage = (a + b) / 2; // -647483648
int safeAverage = (int) (((long) a + b) / 2); // 1500000000
```

For **any two `int` values**, their sum fits within `long`, so the safe average above will not overflow. Division `/ 2` still truncates toward 0; if business logic wants another rounding mode, specify it explicitly.

Not every algebraic law fails. For instance, `int` addition and multiplication remain associative with respect to 32-bit modulo-2³² bit patterns, yet **signed comparisons, division, remainder, type conversions, exceptions, and interleaving other operations** can break seemingly obvious rewrites. Proofs must respect the exact Java operators and types.

## 7. Interpreting Opcodes and Static Analysis Rules Accurately

When analyzing class files, an analyzer encounters opcodes like `iadd`, `isub`, `imul`, `idiv`, `irem`, `ladd`, and `ishl`. The opcode name identifies the **bit width and operation kind**:

| Example opcode | Appropriate model | Warnings/checks to consider |
| --- | --- | --- |
| `iadd`, `imul` | 32-bit `int` add/multiply, can wrap | Integer overflow, flawed bounds checks |
| `ladd`, `lmul` | 64-bit `long` add/multiply, can wrap | Long overflow, large-calculation bugs |
| `idiv`, `ldiv` | Integer division truncating toward 0; 0 denominator throws | Division by zero, `MIN_VALUE / -1` edge case |
| `irem`, `lrem` | Remainder per Java semantics | Zero denominator, negative index if using `% size` |
| `i2b`, `i2s`, `i2c` | Narrowing `int` to `byte`, `short`, `char` | Narrowing conversion, bit loss / sign flip |
| `ishl`, `ishr`, `iushr` | `int` bit shift; masked shift count | Bad assumptions about shifting >31 bits or sign |

**An analyzer using only mathematical integer intervals** can falsely conclude a non-negative variable stays non-negative after addition. A sound analysis for Java must model wraparound or prove the operation cannot overflow along relevant paths.

### 7.1. Interval Abstraction Example

Suppose input has a constraint:

```java
static int addOne(int x) {
    if (x < 0) {
        throw new IllegalArgumentException();
    }
    return x + 1;
}
```

After the `if`, an **interval analysis** knows `x ∈ [0, Integer.MAX_VALUE]`. That is still insufficient to deduce `x + 1 ∈ [1, Integer.MAX_VALUE]`, because `x == Integer.MAX_VALUE` produces `Integer.MIN_VALUE`.

A sound analysis can:

- Maintain a bit-accurate **bit-vector** model, revealing the wraparound case.
- Split the `x == Integer.MAX_VALUE` path from `x < Integer.MAX_VALUE`.
- Use an abstract domain capable of representing `[-2147483648] ∪ [1, 2147483647]` or widening safely to a sound over-approximation.
- Add input contracts/checks to exclude overflow if business logic requires it.

Overly wide approximations can report **false positives**, whereas a `ℤ` model that forgets wraparound can produce **false negatives** on bugs triggered only by overflow. Conclusion quality depends on the rule's semantics and assumptions, not solely on whether the analyzer reads source or bytecode.

### 7.2. A Security Bug Path from Integer Overflow

Consider a data-size check:

```java
static boolean withinLimit(int records, int bytesPerRecord, int limit) {
    if (records < 0 || bytesPerRecord < 0 || limit < 0) {
        return false;
    }
    int total = records * bytesPerRecord;
    return total <= limit;
}
```

If callers use `withinLimit` to decide whether to accept a size, `int` multiplication can break the check:

```java
System.out.println(withinLimit(65_536, 65_537, 1_000_000));
// true: mathematical product = 4_295_032_832
// int result after wrap = 65_536, so it passes the limit check
```

From a business standpoint, the real size far exceeds one million; the check was **bypassed via overflow**. This poses risks for quotas, memory allocation, pricing, message lengths, or payload sizes, depending on how the system uses the result. It does not prove an exploitable vulnerability by itself: check input sources, constraints, and downstream usage.

A fix for non-negative `int` parameters:

```java
static boolean withinLimit(int records, int bytesPerRecord, int limit) {
    if (records < 0 || bytesPerRecord < 0 || limit < 0) {
        return false;
    }
    long total = (long) records * bytesPerRecord;
    return total <= limit;
}
```

The largest product of two non-negative `int`s fits within `long`, so casting **before multiplying** makes this check accurate for the stated parameter types. If inputs are already `long` or more factors are multiplied, prove result bounds or use overflow-checked math.

## 8. Ways to Handle Overflow in Java

### 8.1. Use `Math.*Exact` When Overflow Must Be Rejected

```java
int sum = Math.addExact(a, b);          // ArithmeticException on int overflow
int difference = Math.subtractExact(a, b);
int product = Math.multiplyExact(a, b);
int negated = Math.negateExact(a);      // Catches MIN_VALUE
long widened = Math.multiplyExact(xLong, yLong); // Checks long overflow
```

These APIs turn **silent wraparound** into a catchable exception. They are valuable for money, access limits, size calculations, and computations where silent overflow loss is unacceptable. Do not use them if the contract intentionally relies on modular arithmetic, such as specific bitwise algorithms.

Another option is **pre-operation checking**, especially when input ranges are already bounded:

```java
static int addNonNegative(int a, int b) {
    if (a < 0 || b < 0) {
        throw new IllegalArgumentException("Require nonnegative values");
    }
    if (a > Integer.MAX_VALUE - b) {
        throw new ArithmeticException("int overflow");
    }
    return a + b;
}
```

This check works because `b >= 0`, so `Integer.MAX_VALUE - b` cannot overflow. Never apply the exact same formula blindly to arbitrary signed numbers without proving preconditions.

### 8.2. Widen Before the Operation

When the result is guaranteed to fit in `long`:

```java
long sum = (long) a + b;   // a, b are int
long product = (long) a * b; // a, b are int
```

This is simple, fast, and easy for analyzers to track value ranges on. If you later need to return an `int`, check bounds:

```java
int result = Math.toIntExact(product);
```

`Math.toIntExact` throws `ArithmeticException` if the `long` falls outside `int` range; casting `(int) product` truncates bits and can flip the sign.

### 8.3. Use `BigInteger` When Exact Large Integers Are Needed

```java
java.math.BigInteger exactSum = java.math.BigInteger.valueOf(a)
        .add(java.math.BigInteger.valueOf(b));
```

`BigInteger` supports arbitrary-precision integers within system resource limits without `int`/`long` wraparound. The trade-off is higher computation and allocation overhead; when converting back to a primitive type, still use checked conversions like `intValueExact()`.

### 8.4. Choose Rules According to Business Contract

| Need | Usually suitable choice | What to verify |
| --- | --- | --- |
| Sum/product must fit in `int` | `Math.addExact`/`multiplyExact` | Where exceptions are handled |
| Two `int`s may exceed `int` | Cast one operand to `long` before operating | Does the result fit in `long`? |
| Result may exceed `long` | `BigInteger` | Resource limits and data conversions |
| Circular slot with potentially negative index | `Math.floorMod(index, positiveSize)` | `size > 0` |
| Bit-manipulation / modulo structure code | Standard integer ops with documented wraparound | Signed/unsigned comparisons and shift counts |
| Security: size limits, quotas, counts | Bounds checks and lossless arithmetic | Untrusted data origin and safe downstream use |

There can be no universal rule that "every overflow is a bug." For example, hashing algorithms intentionally rely on modulo-2³² arithmetic. Warning quality lies in understanding the **application contract** and separating intentional wraparound from accidental wraparound.

## 9. How to Read Static Analysis Warnings About Integers

When a tool reports `Integer overflow`, `Possible negative array size`, `Incorrect bounds check`, or `Division by zero`, follow this sequence:

1. **Determine the true expression type:** `int`, `long`, narrow types promoted to `int`, or casts to a narrow type? Check operands and intermediate results, not only the receiving variable.
2. **Determine operation semantics:** wrapping add/multiply, truncating division, dividend-signed remainder, masked bit shifts, or exception-throwing `*Exact` APIs.
3. **Trace input domains backward:** does data come from users, network, database, files, config, object fields, or constants? Do guards cover all entry points?
4. **Construct a feasible counterexample:** test boundary values like `0`, `-1`, `Integer.MAX_VALUE`, `Integer.MIN_VALUE`, `Long.MAX_VALUE`, and pairs whose sum/product overflows.
5. **Check paths and downstream uses:** can a negative/small overflowed value bypass a quota, miscompute an index, or misallocate memory?
6. **Check the tool's model:** does the analyzer know bit-vector rules, casts, and library contracts? A warning may be a false positive if constraints rule out overflow; conversely, a clean report does not guarantee zero bugs.
7. **Pick a contract-aligned fix:** convert types before operating, use exact APIs, check bounds beforehand, or retain intentional wraparound with tests documenting behavior.

### Short Boundary Test Example

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class IntegerSemanticsTest {
    @Test
    void integerOverflowWraps() {
        assertEquals(Integer.MIN_VALUE, Integer.MAX_VALUE + 1);
    }

    @Test
    void exactAdditionRejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> Math.addExact(Integer.MAX_VALUE, 1));
    }

    @Test
    void negativeDivisionTruncatesTowardZero() {
        assertEquals(-2, -7 / 3);
        assertEquals(-1, -7 % 3);
        assertEquals(2, Math.floorMod(-7, 3));
    }

    @Test
    void wideningMustHappenBeforeAddition() {
        int a = 1_500_000_000;
        int b = 1_500_000_000;
        assertEquals(3_000_000_000L, (long) a + b);
        assertEquals(-1_294_967_296L, (long) (a + b));
    }
}
```

In IDEs, builds, or CI, these tests provide **evidence for concrete cases**; they do not replace static analysis across large input domains. Combining them with source/bytecode analyzers helps verify type assumptions, data paths, and overflow handling across long call chains.

## 10. Self-Check

**Question 1.** Why doesn't `long result = Integer.MAX_VALUE + 1;` return `2147483648L`?

**Answer:** Both addition operands are `int`; addition is evaluated in `int` and already overflows to `Integer.MIN_VALUE` before converting the result to `long`.

**Question 2.** What are `-7 % 3` and `Math.floorMod(-7, 3)`, respectively?

**Answer:** `-1` and `2`. `%` pairs with truncation toward zero, whereas `floorMod` pairs with floor division when the divisor is positive.

**Question 3.** Is `Math.abs(Integer.MIN_VALUE) >= 0` true?

**Answer:** No. `Math.abs(Integer.MIN_VALUE)` remains negative `Integer.MIN_VALUE` because its mathematical absolute value exceeds `int` range.

**Question 4.** Why does `1 << 32` return 1 instead of 0?

**Answer:** For `int` shifts, only the low 5 bits of the shift count are used; `32 & 31 = 0`, so it shifts by 0 bits.

**Question 5.** An analyzer knows `x >= 0` before `return x + 1;`. Can it conclude the return value is always positive?

**Answer:** No. If `x = Integer.MAX_VALUE`, `x + 1` overflows to `Integer.MIN_VALUE`. You must add precondition `x < Integer.MAX_VALUE`, use exact arithmetic, or compute in a wider type.

**Question 6.** If multiplying quantity and size might overflow `int`, is `(long) (count * size)` enough?

**Answer:** No. The cast happens **after** multiplication. When `count` and `size` are `int`, use `(long) count * size` so multiplication executes in `long`; then verify the application's allowed value range.

## Takeaways

- `int` and `long` have finite ranges; add/subtract/multiply wrap at bit width and normally do not throw exceptions.
- Java integer division **truncates toward zero**, and remainder follows the dividend's sign; `/ 0` and `% 0` throw `ArithmeticException`.
- Casting after an operation has overflowed **cannot recover the result**. Widen operands beforehand or check with `Math.*Exact`.
- `Math.abs(MIN_VALUE)`, narrowing conversions, shifts exceeding bit width, and signed/unsigned comparisons are frequent traps for reasoning.
- Sound static analysis must model **real Java semantics** on source or bytecode and combine execution conditions to distinguish bug warnings from intentional wraparound.
