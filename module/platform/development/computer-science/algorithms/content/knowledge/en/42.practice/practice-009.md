# Handling Arithmetic Problems with Large Value Domains

Many algorithms are conceptually sound yet produce wrong results when data approaches numeric type limits. Sums can overflow `int`, products can overflow `long`, comparisons can flip order because subtraction wraps, `Math.abs(Long.MIN_VALUE)` stays negative, and `double` cannot distinguish every large integer. These bugs often appear only at **boundary values**, so small tests can make a broken solution look completely right.

This lesson belongs to **Integrated Practice** of **Computer Science Algorithms**, on **Handling Arithmetic Problems with Large Value Domains**. We learn how to choose numeric types from constraints, bound intermediate values, detect overflow, use `BigInteger`/`BigDecimal` when needed, handle modular arithmetic, and design tests with an independent arithmetic oracle.

The content covers Java numeric types, sums/products, prefix sums, path distances, binary search, comparators, GCD/LCM, combinations, modular arithmetic, decimals, and floating point. The practice section provides a **standalone Java 17 program** comparing checked arithmetic against `BigInteger`, exhaustively testing small pairs and values near `long` boundaries, with deterministic stdout.

## 1. Start from Constraints, Not Habitual Types

Before choosing `int`, `long`, or `BigInteger`, identify:

- Minimum/maximum values of each input;
- Maximum element count, step count, and update count;
- Whether formulas involve addition, multiplication, squaring, exponentiation, or multi-factor products;
- **Maximum intermediate value**, not just the final answer;
- Whether negatives, decimals, modulo, or exact precision are required;
- Time, memory, and result digit-length limits.

For instance, suppose there are at most \(n=200{,}000\) elements, each in \([-10^9,10^9]\). Then:

\[
\left|\sum_{i=1}^{n}a_i\right|
\le n\cdot10^9=2\cdot10^{14}.
\]

`int` is insufficient, while `long` easily holds this sum. If multiplying two values around \(10^{12}\), the product is around \(10^{24}\), exceeding `long`.

**Check operand types too.** The following snippet is wrong:

~~~java
int a = 2_000_000_000;
int b = 2_000_000_000;
long product = a * b; // multiplication already overflowed in int
~~~

A `long` target variable cannot recover bits already lost. To multiply in `long`:

~~~java
long product = (long) a * b;
~~~

To detect overflow:

~~~java
long product = Math.multiplyExact((long) a, b);
~~~

Practical rule: compute bounds with sufficiently wide arithmetic or `BigInteger`; never let the bound computation itself overflow.

## 2. Value Ranges of Java Numeric Types

| Type | Size | Range |
| --- | ---: | --- |
| `byte` | 8-bit | −128 to 127 |
| `short` | 16-bit | −32,768 to 32,767 |
| `int` | 32-bit | −2³¹ to 2³¹−1 |
| `long` | 64-bit | −2⁶³ to 2⁶³−1 |
| `float` | 32-bit IEEE 754 | Approximate floating point |
| `double` | 64-bit IEEE 754 | Approximate floating point, 53-bit significand |
| `BigInteger` | Arbitrary precision | Exact integers |
| `BigDecimal` | Arbitrary precision | Exact decimal with scale |

Two critical limits:

~~~java
Long.MIN_VALUE // -9223372036854775808
Long.MAX_VALUE //  9223372036854775807
~~~

`long` is a signed 64-bit integer. It does not automatically widen when operations exceed its range.

### 2.1. Literals and Casting

Use the `L` suffix for `long` literals:

~~~java
long x = 9_000_000_000L;
long y = 1L * 2_000_000_000 * 2_000_000_000;
~~~

Use uppercase `L` to avoid confusion with digit `1`. Underscores merely improve readability.

Casting is not checking:

~~~java
long x = (long) someInt; // widens int to long
int y = (int) someLong;  // can drop high bits
~~~

When narrowing, check bounds or use `Math.toIntExact(longValue)`. That method throws `ArithmeticException` if the value does not fit in `int`.

## 3. Overflow: Standard Integer Arithmetic Fails Silently

Standard `int`/`long` addition, subtraction, and multiplication retain only the low bits. If the mathematical result exceeds the type's range, the value **wraps in two's complement**.

~~~java
long x = Long.MAX_VALUE;
System.out.println(x + 1L);
// -9223372036854775808
~~~

No exception is thrown. The corrupted value remains type-valid and can break:
- Conditions like `sum > limit`;
- Comparators and priority queue ordering;
- Shortest paths;
- Binary search and termination checks;
- Buffer sizes;
- Prefix sums, DP values, and combinatorics counts.

Overflow can occur **before comparison**. Do not rely on tricks like `if (a+b<a)` for all signed cases; use checked arithmetic or explicit bounds.

## 4. Checked Arithmetic with `Math.*Exact`

Common methods:

| Method | Effect |
| --- | --- |
| `Math.addExact(a,b)` | Add, throw on overflow |
| `Math.subtractExact(a,b)` | Subtract, throw on overflow |
| `Math.multiplyExact(a,b)` | Multiply, throw on overflow |
| `Math.incrementExact(a)` | Increment by 1, throw on overflow |
| `Math.decrementExact(a)` | Decrement by 1, throw on overflow |
| `Math.negateExact(a)` | Negate, throw on overflow |
| `Math.toIntExact(a)` | Narrow `long` to `int` with check |

Example:

~~~java
long total = 0;
for (long value : values) {
    total = Math.addExact(total, value);
}
~~~

If the sum exceeds `long`, the program throws `ArithmeticException` instead of silently returning a wrong answer.

Checked arithmetic **does not make business decisions for you**. On overflow, the application must reject the input, report an error, switch to `BigInteger`, or use saturating arithmetic if permitted by the specification. Never catch the exception and arbitrarily substitute 0 or `Long.MAX_VALUE`.

If checking addition manually before computing: for b>0 positive overflow occurs when `a > Long.MAX_VALUE - b`; for b<0 negative overflow occurs when `a < Long.MIN_VALUE - b`. Multiplication has more sign cases, making `Math.multiplyExact` easier to verify.

## 5. `BigInteger`: Exact Large Integers

`BigInteger` represents arbitrary-precision integers. It is not capped at 64 bits, though still bounded by JVM memory, time, and allocation capacity.

~~~java
import java.math.BigInteger;

BigInteger a = new BigInteger("9223372036854775807");
BigInteger b = BigInteger.valueOf(17);
BigInteger sum = a.add(b);
BigInteger product = a.multiply(b);
~~~

`BigInteger` is immutable: `a.add(b)` returns a new object without mutating `a`. To update a variable:

~~~java
a = a.add(b);
~~~

Key methods:
- `add`, `subtract`, `multiply`;
- `divide`, `remainder`, `divideAndRemainder`;
- `mod`, `modPow`, `modInverse`;
- `gcd`, `abs`, `negate`;
- `pow`, `shiftLeft`, `shiftRight`;
- `compareTo`, `min`, `max`;
- `longValueExact`, `intValueExact`.

Construct from a `String` when values exceed `long`:

~~~java
BigInteger huge =
    new BigInteger("1234567890123456789012345678901234567890");
~~~

### 5.1. Narrowing Conversions Must Be Checked

`longValue()` and `intValue()` can truncate bits. To preserve exact values:

~~~java
long exact = huge.longValueExact();
int small = huge.intValueExact();
~~~

If out of range, these throw `ArithmeticException`. Never use `==` to compare values of two `BigInteger` objects; use `equals` or `compareTo`.

## 6. Intermediate Values: Multiply First, Divide Later

The formula:

\[
\frac{a\cdot b}{2}
\]

can have a final result fitting in `long` while `a*b` overflows before division. With integers, divide out the even factor before multiplying:

~~~java
static long triangular(long n) {
    if (n < 0) throw new IllegalArgumentException();
    long a = n, b = n - 1;
    if ((a & 1L) == 0) a /= 2;
    else b /= 2;
    return Math.multiplyExact(a, b);
}
~~~

This computes \(n(n-1)/2\). Dividing first reduces the intermediate value; `multiplyExact` is still required because the final result can also exceed `long`.

If a formula is complex or divisions cannot be safely reduced, use `BigInteger`:

~~~java
BigInteger result = BigInteger.valueOf(a)
    .multiply(BigInteger.valueOf(b))
    .divide(BigInteger.TWO);
~~~

Integer division discards remainders. If exact divisibility is required, prove it or inspect `divideAndRemainder`.

### 6.1. Prefix Sums and DP

Given n elements with absolute value at most M:

\[
|prefix[i]|\le iM\le nM.
\]

Choose `long[]` only after proving both positive and negative partial sums fit in `long`. Otherwise, use `BigInteger` or an appropriate structure.

In DP, a small table can still hold enormous counts, products of weights, or total costs. Index types do not dictate state value types. If the problem asks only for answers modulo M, storing residues saves memory, though modular additions/multiplications must still guard against overflow.

## 7. The `Long.MIN_VALUE` Trap

The `long` range is asymmetric:

\[
Long.MIN=-2^{63},\quad Long.MAX=2^{63}-1.
\]

The magnitude of MIN exceeds MAX by one:

~~~java
Math.abs(Long.MIN_VALUE) == Long.MIN_VALUE // true
Math.negateExact(Long.MIN_VALUE)            // ArithmeticException
~~~

To obtain the exact absolute value:

~~~java
BigInteger magnitude =
    BigInteger.valueOf(Long.MIN_VALUE).abs();
~~~

If an API must return `long`, reject this case or document an explicit convention.

Similarly, never write `Math.abs(a-b)` when subtraction can overflow. If only ordering is needed, use `Long.compare(a,b)`. If exact distance is needed:

~~~java
BigInteger distance = BigInteger.valueOf(a)
    .subtract(BigInteger.valueOf(b)).abs();
~~~

## 8. Comparators Must Never Subtract

Common broken comparator:

~~~java
(a, b) -> (int) (a - b)
~~~

When two values lie near opposite ends of `long`, subtraction overflows; casting to `int` drops bits further. The comparator can reverse order or violate transitivity.

Use:

~~~java
Long.compare(a, b)
Integer.compare(a, b)
Comparator.comparingLong(Item::weight)
~~~

Sort descending:

~~~java
Comparator<Long> descending =
    (a, b) -> Long.compare(b, a);
~~~

When comparing multiple fields, chain `thenComparingLong` instead of subtracting fields. Comparators must satisfy antisymmetry and transitivity; overflow can corrupt sorting or priority queues.

## 9. Binary Search and Safe Midpoints

`(left + right) / 2` can overflow. For non-negative array indexes:

~~~java
int mid = left + (right - left) / 2;
~~~

For `long` bounds satisfying `0 <= lo <= hi <= Long.MAX_VALUE`, use:

~~~java
long mid = lo + (hi - lo) / 2;
~~~

If the domain spans the entire signed `long` range, `hi-lo` can exceed MAX. Whenever `lo<=hi`, the following uses unsigned right shift:

~~~java
long mid = lo + ((hi - lo) >>> 1);
~~~

The mathematical difference lies in `[0,2⁶⁴−1]`; the `long` bit pattern may have the sign bit set, and `>>>1` divides that unsigned value by 2. The midpoint lies between the two bounds so the final addition fits cleanly.

A clearer but more expensive `BigInteger` approach:

~~~java
long mid = BigInteger.valueOf(lo)
    .add(BigInteger.valueOf(hi))
    .shiftRight(1)
    .longValueExact();
~~~

In binary search on the answer, also check `mid+1`, `mid-1`, and `hi-lo+1`; adjacent expressions can overflow too.

## 10. GCD, LCM, Exponentiation, and Combinations

### 10.1. GCD and LCM

`BigInteger.gcd` returns a non-negative GCD:

~~~java
BigInteger gcd = a.abs().gcd(b.abs());
~~~

For LCM:

\[
lcm(a,b)=\frac{|a|}{gcd(a,b)}\cdot|b|.
\]

Divide by GCD before multiplying to reduce intermediate size:

~~~java
static BigInteger lcm(BigInteger a, BigInteger b) {
    if (a.signum() == 0 || b.signum() == 0)
        return BigInteger.ZERO;
    return a.divide(a.gcd(b)).multiply(b).abs();
}
~~~

By convention `lcm(0,b)=0`. The LCM result can still exceed `long`; use `BigInteger` or `multiplyExact` after dividing out the GCD.

### 10.2. Exponentiation and Combinations

`Math.pow` returns `double`, unsuitable for exact large integers:

~~~java
BigInteger exact = BigInteger.valueOf(2).pow(1000);
~~~

If only the modulus is needed:

~~~java
BigInteger mod = BigInteger.valueOf(1_000_000_007L);
BigInteger answer = BigInteger.TWO.modPow(
    BigInteger.valueOf(1_000_000_000L), mod);
~~~

Combinations \(C(n,k)=n!/(k!(n-k)!)\) exceed `long` quickly. Never compute factorials in `long` and divide afterward; overflow occurs beforehand. Use `BigInteger` and multiply/divide step by step:

~~~java
static BigInteger choose(int n, int k) {
    if (n < 0 || k < 0 || k > n)
        throw new IllegalArgumentException();
    k = Math.min(k, n - k);
    BigInteger answer = BigInteger.ONE;
    for (int i = 1; i <= k; i++) {
        answer = answer.multiply(
            BigInteger.valueOf(n - k + (long) i));
        answer = answer.divide(BigInteger.valueOf(i));
    }
    return answer;
}
~~~

## 11. Modular Arithmetic and Safe Multiplication

The following can fail:

~~~java
long next = (a * b) % mod;
~~~

The product `a*b` can overflow before taking the remainder. Modulo cannot fix an already-wrapped value.

A simple, exact method when operands can be large:

~~~java
static long multiplyMod(long a, long b, long mod) {
    if (mod <= 0) throw new IllegalArgumentException();
    return BigInteger.valueOf(a)
        .multiply(BigInteger.valueOf(b))
        .mod(BigInteger.valueOf(mod))
        .longValueExact();
}
~~~

If high throughput is required across many `long` modular multiplications, consider add-and-double, Montgomery reduction, or wide multiplication, with an invariant proof and dedicated tests.

`%` and `Math.floorMod` differ for negative numbers. `%` keeps the sign of the left operand; `floorMod(x,m)` with positive m returns a non-negative remainder. `BigInteger.mod(m)` requires positive m; `remainder(m)` follows different sign rules.

## 12. Floating Point and Exact Decimals

`double` has a 53-bit significand. Consecutive integers are represented exactly up to \(2^{53}\); beyond that, distinct integers become indistinguishable:

~~~java
double a = 9_007_199_254_740_992d; // 2^53
double b = 9_007_199_254_740_993d;
System.out.println(a == b); // true
~~~

Never use `double` for IDs, counts, or exact integers.

### 12.1. BigDecimal

Binary floating point cannot represent many decimal fractions exactly. For money or exact decimals, construct from `String`:

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal total = a.add(b); // 0.30
~~~

`new BigDecimal(0.1)` imports the binary representation error of `double` into decimal. `BigDecimal.valueOf(0.1)` uses `double`'s canonical string, which is safer, yet the input still passed through `double`.

`BigDecimal("0.10")` and `BigDecimal("0.1")` have the same numerical value but different scales: `equals` returns false while `compareTo` returns 0. When dividing non-terminating decimals, specify scale and rounding mode:

~~~java
new BigDecimal("1")
    .divide(new BigDecimal("3"), 4, RoundingMode.HALF_UP);
// 0.3333
~~~

## 13. Integer Division, Distances, and Sentinel INF

Java integer `/` truncates toward zero:

~~~java
-7 / 3                // -2
Math.floorDiv(-7, 3)  // -3
~~~

Use `floorDiv` when floor semantics are required. Division by 0 throws `ArithmeticException`.

A special edge case: `Long.MIN_VALUE / -1` does not throw; it wraps back to `Long.MIN_VALUE` because \(2^{63}\) does not fit in `long`.

In Dijkstra, `dist[u] + weight` can overflow to a negative number. With non-negative weights, check first:

~~~java
if (dist[u] > Long.MAX_VALUE - weight) {
    // distance cannot be represented in long
} else {
    long candidate = dist[u] + weight;
}
~~~

Never assume `Long.MAX_VALUE` is unconditionally safe as `INF`: a valid path may have that exact cost. Use a separate `boolean[] reached` array, or prove all valid costs are strictly smaller than the sentinel. When a vertex is unreachable, never add edge weights to the sentinel.

## 14. Choosing Arithmetic Strategy and Costs

| Need | Choice | Notes |
| --- | --- | --- |
| Array indexes, sizes | `int` | Java array indexes use `int` |
| Sums/products proved within 64 bits | `long` | Check intermediates |
| Need overflow detection | `Math.*Exact` | Handle exceptions per contract |
| Integers beyond 64 bits | `BigInteger` | Exact, higher CPU/RAM cost |
| Exact decimals | `BigDecimal(String)` | Specify scale/rounding |
| Simulations allowing approximation | `double` | Account for rounding error |
| Large powers modulo M | `BigInteger.modPow` | Or proven modular exponentiation |
| Values that could equal INF | Separate `reached[]` | Avoid sentinel collisions |

Primitive `long` operations are generally O(1) under a fixed-word model. `BigInteger` cost depends on bit length:
- Addition/subtraction scales with word count;
- Multiplication depends on internal algorithm and operand sizes;
- Division, GCD, and modular exponentiation also scale with bit length;
- Immutability means operations allocate intermediate objects.

`BigInteger` is not needed everywhere. When constraints prove `long` is safe, primitives are cleaner and faster. When exact integers exceed 64 bits, `BigInteger` is the right choice. When only a modulus is needed, keeping residues saves work while still requiring safe modular multiplication.

## 15. Java 17 Program Testing Large-Value Arithmetic

File **LargeValueArithmeticDemo.java** demonstrates:
- Checked addition/multiplication with `Math.addExact` and `Math.multiplyExact`;
- `BigInteger` oracle checking primitives;
- Exhaustive testing of 40,401 pairs `(a,b)` in `[-100,100]`;
- Testing 49 pairs over `Long.MIN_VALUE`, `Long.MAX_VALUE`, −1, 0, and 1;
- `BigInteger` sum/product, abs of MIN, modular multiply/modPow, GCD/LCM;
- Full signed `long` range midpoint and safe comparator;
- `BigDecimal`, `double` precision collision, negative division, prefix sums;
- Overflow and conversion checks.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class LargeValueArithmeticDemo {
    static final BigInteger BI_MIN =
        BigInteger.valueOf(Long.MIN_VALUE);
    static final BigInteger BI_MAX =
        BigInteger.valueOf(Long.MAX_VALUE);

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static boolean fitsLong(BigInteger x) {
        return x.compareTo(BI_MIN) >= 0
            && x.compareTo(BI_MAX) <= 0;
    }

    static long[] checkedPrefix(long[] values) {
        long[] prefix = new long[values.length + 1];
        for (int i = 0; i < values.length; i++)
            prefix[i + 1] =
                Math.addExact(prefix[i], values[i]);
        return prefix;
    }

    static BigInteger[] bigPrefix(long[] values) {
        BigInteger[] prefix =
            new BigInteger[values.length + 1];
        prefix[0] = BigInteger.ZERO;
        for (int i = 0; i < values.length; i++)
            prefix[i + 1] =
                prefix[i].add(BigInteger.valueOf(values[i]));
        return prefix;
    }

    static BigInteger rangeBig(
            BigInteger[] prefix, int left, int right) {
        if (left < 0 || left > right
            || right >= prefix.length)
            throw new IllegalArgumentException("Bad range");
        return prefix[right].subtract(prefix[left]);
    }

    static BigInteger lcm(BigInteger a, BigInteger b) {
        if (a.signum() == 0 || b.signum() == 0)
            return BigInteger.ZERO;
        return a.divide(a.gcd(b)).multiply(b).abs();
    }

    static long midpoint(long lo, long hi) {
        if (lo > hi)
            throw new IllegalArgumentException("lo > hi");
        return lo + ((hi - lo) >>> 1);
    }

    static long triangularChecked(long n) {
        if (n < 0) throw new IllegalArgumentException("n < 0");
        long a = n;
        long b = n - 1;
        if ((a & 1L) == 0) a /= 2;
        else b /= 2;
        return Math.multiplyExact(a, b);
    }

    static void verifyAdd(long a, long b) {
        BigInteger exact = BigInteger.valueOf(a)
            .add(BigInteger.valueOf(b));
        if (fitsLong(exact)) {
            long actual;
            try {
                actual = Math.addExact(a, b);
            } catch (ArithmeticException ex) {
                throw new AssertionError("Unexpected add overflow");
            }
            require(actual == exact.longValueExact(),
                "Wrong checked addition");
        } else {
            boolean overflow = false;
            try {
                Math.addExact(a, b);
            } catch (ArithmeticException expected) {
                overflow = true;
            }
            require(overflow, "Missing add overflow");
        }
    }

    static void verifyMultiply(long a, long b) {
        BigInteger exact = BigInteger.valueOf(a)
            .multiply(BigInteger.valueOf(b));
        if (fitsLong(exact)) {
            long actual;
            try {
                actual = Math.multiplyExact(a, b);
            } catch (ArithmeticException ex) {
                throw new AssertionError(
                    "Unexpected multiply overflow");
            }
            require(actual == exact.longValueExact(),
                "Wrong checked multiplication");
        } else {
            boolean overflow = false;
            try {
                Math.multiplyExact(a, b);
            } catch (ArithmeticException expected) {
                overflow = true;
            }
            require(overflow, "Missing multiply overflow");
        }
    }

    static int verifyPairs(long[] values) {
        int checked = 0;
        for (long a : values) {
            for (long b : values) {
                verifyAdd(a, b);
                verifyMultiply(a, b);
                checked++;
            }
        }
        return checked;
    }

    static int exhaustiveSmall() {
        int checked = 0;
        for (long a = -100; a <= 100; a++) {
            for (long b = -100; b <= 100; b++) {
                verifyAdd(a, b);
                verifyMultiply(a, b);
                checked++;
            }
        }
        return checked;
    }

    static BigInteger multiplyMod(
            long a, long b, long modulus) {
        if (modulus <= 0)
            throw new IllegalArgumentException(
                "Modulus must be positive");
        return BigInteger.valueOf(a)
            .multiply(BigInteger.valueOf(b))
            .mod(BigInteger.valueOf(modulus));
    }

    static void verifyModularArithmetic() {
        long modulus = 1_000_000_007L;
        for (long a = -20; a <= 20; a++) {
            for (long b = -20; b <= 20; b++) {
                long actual =
                    multiplyMod(a,b,modulus).longValueExact();
                long expected = Math.floorMod(
                    Math.floorMod(a,modulus)
                        * Math.floorMod(b,modulus),
                    modulus);
                require(actual == expected,
                    "Modular product mismatch");
            }
        }
    }

    static void verifyMidpoints() {
        require(midpoint(Long.MIN_VALUE, Long.MAX_VALUE) == -1,
            "Full-range midpoint");
        require(midpoint(-10, -3) == -7,
            "Negative midpoint");
        require(midpoint(0, Long.MAX_VALUE)
                == Long.MAX_VALUE / 2,
            "Nonnegative midpoint");
        boolean rejected = false;
        try {
            midpoint(2, 1);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        require(rejected, "Invalid midpoint bounds accepted");
    }

    static void verifyPrefixAndTriangular() {
        long[] input = {2, -1, 4, 3};
        long[] p = checkedPrefix(input);
        require(Arrays.equals(p,
            new long[]{0,2,1,5,8}), "Prefix mismatch");
        require(p[3] - p[1] == 3, "Range sum mismatch");

        BigInteger[] big = bigPrefix(new long[]{
            Long.MAX_VALUE, 1L
        });
        require(rangeBig(big,0,2).equals(
            BigInteger.valueOf(Long.MAX_VALUE).add(
                BigInteger.ONE)), "Big prefix mismatch");

        boolean overflow = false;
        try {
            checkedPrefix(new long[]{Long.MAX_VALUE,1L});
        } catch (ArithmeticException expected) {
            overflow = true;
        }
        require(overflow, "Prefix overflow not detected");

        require(triangularChecked(1_000_000_000L)
            == 499_999_999_500_000_000L,
            "Triangular mismatch");
    }

    static void verifyConversions() {
        boolean overflow = false;
        try {
            BI_MAX.add(BigInteger.ONE).longValueExact();
        } catch (ArithmeticException expected) {
            overflow = true;
        }
        require(overflow, "longValueExact did not reject overflow");
    }

    public static void main(String[] args) {
        long wrapped = Long.MAX_VALUE + 1L;
        boolean addOverflow = false;
        try {
            Math.addExact(Long.MAX_VALUE, 1L);
        } catch (ArithmeticException expected) {
            addOverflow = true;
        }

        boolean multiplyOverflow = false;
        try {
            Math.multiplyExact(4_000_000_000L,
                               4_000_000_000L);
        } catch (ArithmeticException expected) {
            multiplyOverflow = true;
        }

        BigInteger bigSum = BigInteger.valueOf(Long.MAX_VALUE)
            .add(BigInteger.valueOf(Long.MAX_VALUE))
            .add(BigInteger.valueOf(17));
        BigInteger bigProduct = BigInteger.valueOf(4_000_000_000L)
            .multiply(BigInteger.valueOf(4_000_000_000L));

        BigInteger minMagnitude =
            BigInteger.valueOf(Long.MIN_VALUE).abs();

        double d1 = 9_007_199_254_740_992d;
        double d2 = 9_007_199_254_740_993d;

        long badComparatorSign =
            Long.MIN_VALUE - Long.MAX_VALUE;
        List<Long> sorted = new ArrayList<>(List.of(
            Long.MAX_VALUE, 0L, Long.MIN_VALUE));
        sorted.sort(Long::compare);

        BigDecimal decimalSum =
            new BigDecimal("0.10").add(new BigDecimal("0.20"));
        BigDecimal decimalA = new BigDecimal("0.10");
        BigDecimal decimalB = new BigDecimal("0.1");
        BigDecimal decimalDivision = new BigDecimal("1")
            .divide(new BigDecimal("3"), 4, RoundingMode.HALF_UP);

        BigInteger a =
            new BigInteger("12345678901234567890");
        BigInteger b = new BigInteger("9876543210");
        BigInteger gcd = a.gcd(b);
        BigInteger lcm = lcm(a,b);

        long modulus = 1_000_000_007L;
        BigInteger modularProduct = multiplyMod(
            Long.MAX_VALUE, Long.MAX_VALUE, modulus);
        BigInteger modularPower = BigInteger.TWO.modPow(
            BigInteger.valueOf(100),
            BigInteger.valueOf(modulus));

        long[] prefix = checkedPrefix(new long[]{2,-1,4,3});

        require(addOverflow && multiplyOverflow,
            "Overflow checks did not trigger");
        verifyConversions();
        verifyPrefixAndTriangular();
        verifyMidpoints();
        verifyModularArithmetic();

        long[] boundary = {
            Long.MIN_VALUE, Long.MIN_VALUE + 1,
            -1, 0, 1, Long.MAX_VALUE - 1, Long.MAX_VALUE
        };
        int boundaryPairs = verifyPairs(boundary);
        int smallPairs = exhaustiveSmall();

        require(smallPairs == 40401, "Small-pair count");
        require(boundaryPairs == 49, "Boundary-pair count");
        require(wrapped == Long.MIN_VALUE, "Wrap example");
        require(badComparatorSign > 0,
            "Expected bad comparator overflow example");
        require(sorted.get(0) == Long.MIN_VALUE
            && sorted.get(2) == Long.MAX_VALUE,
            "Safe comparator order");
        require(d1 == d2, "Expected double precision collision");
        require(decimalSum.toPlainString().equals("0.30"),
            "BigDecimal addition");
        require(decimalA.compareTo(decimalB) == 0
            && !decimalA.equals(decimalB),
            "BigDecimal scale behavior");
        require(gcd.equals(BigInteger.valueOf(90)),
            "GCD mismatch");
        require(lcm.equals(
            new BigInteger("1354807012498094801236261410")),
            "LCM mismatch");
        require(modularProduct.equals(
            BigInteger.valueOf(737564071L)),
            "Modular product mismatch");
        require(modularPower.equals(
            BigInteger.valueOf(976371285L)),
            "Modular exponent mismatch");

        System.out.println("overflow.wrap=" + wrapped);
        System.out.println("overflow.addExact="
            + (addOverflow ? "DETECTED" : "MISSED"));
        System.out.println("overflow.multiplyExact="
            + (multiplyOverflow ? "DETECTED" : "MISSED"));
        System.out.println("big.sum=" + bigSum);
        System.out.println("big.product=" + bigProduct);
        System.out.println("long.minValue=" + Long.MIN_VALUE);
        System.out.println("abs.bigIntegerMin=" + minMagnitude);
        System.out.println("double.sameAt2Pow53=" + (d1 == d2));
        System.out.println("comparator.badSign="
            + Long.signum(badComparatorSign));
        System.out.println("comparator.safe=" + sorted);
        System.out.println("midpoint.fullSignedRange="
            + midpoint(Long.MIN_VALUE,Long.MAX_VALUE));
        System.out.println("division.truncating=" + (-7 / 3));
        System.out.println("division.floor="
            + Math.floorDiv(-7,3));
        System.out.println("bigDecimal.sum="
            + decimalSum.toPlainString());
        System.out.println("bigDecimal.equalsByScale="
            + decimalA.equals(decimalB));
        System.out.println("bigDecimal.compareToZero="
            + (decimalA.compareTo(decimalB) == 0));
        System.out.println("bigDecimal.divide="
            + decimalDivision.toPlainString());
        System.out.println("gcd=" + gcd);
        System.out.println("lcm=" + lcm);
        System.out.println("mod.multiply=" + modularProduct);
        System.out.println("mod.pow=" + modularPower);
        System.out.println("prefix="
            + Arrays.toString(prefix));
        System.out.println("prefix.range[1,3)="
            + (prefix[3]-prefix[1]));
        System.out.println("triangular.1e9="
            + triangularChecked(1_000_000_000L));
        System.out.println("verified.smallPairs=" + smallPairs);
        System.out.println("verified.boundaryPairs=" + boundaryPairs);
        System.out.println("verified.modular=PASS");
        System.out.println("verified.prefix=PASS");
        System.out.println("verified.midpoint=PASS");
        System.out.println("verified.conversion=PASS");
        System.out.println("verification=PASS");
    }
}
~~~

### 15.1. Compile, Run, and Expected Stdout

Save with exact name **LargeValueArithmeticDemo.java** and run with JDK 17+:

~~~bash
javac LargeValueArithmeticDemo.java
java LargeValueArithmeticDemo
~~~

Deterministic stdout:

~~~text
overflow.wrap=-9223372036854775808
overflow.addExact=DETECTED
overflow.multiplyExact=DETECTED
big.sum=18446744073709551631
big.product=16000000000000000000
long.minValue=-9223372036854775808
abs.bigIntegerMin=9223372036854775808
double.sameAt2Pow53=true
comparator.badSign=1
comparator.safe=[-9223372036854775808, 0, 9223372036854775807]
midpoint.fullSignedRange=-1
division.truncating=-2
division.floor=-3
bigDecimal.sum=0.30
bigDecimal.equalsByScale=false
bigDecimal.compareToZero=true
bigDecimal.divide=0.3333
gcd=90
lcm=1354807012498094801236261410
mod.multiply=737564071
mod.pow=976371285
prefix=[0, 2, 1, 5, 8]
prefix.range[1,3)=3
triangular.1e9=499999999500000000
verified.smallPairs=40401
verified.boundaryPairs=49
verified.modular=PASS
verified.prefix=PASS
verified.midpoint=PASS
verified.conversion=PASS
verification=PASS
~~~

In the program, `Math.abs(Long.MIN_VALUE)` is explained in theory; output prints `long.minValue` and the `BigInteger` magnitude to contrast the two representation ranges.

### 15.2. Reading the Tests

`smallPairs=40401` covers every pair `(a,b)` in `[-100,100]`. Every pair verifies both addition and multiplication. `boundaryPairs=49` is the Cartesian product of seven values: MIN, MIN+1, −1, 0, 1, MAX−1, MAX.

For every operation, `BigInteger` acts as the oracle:
- If the mathematical result fits in `long`, `Math.*Exact` must return the exact value.
- If the result does not fit in `long`, the checked primitive must throw `ArithmeticException`.

The program also checks prefix sum overflow, modulo, midpoints across the full signed `long` range, `BigInteger` conversions, decimal scales, GCD/LCM, and fixed outputs.

## 16. Common Mistakes and Fixes

| Mistake | Why it fails | Fix |
| --- | --- | --- |
| Assigning `int*int` to `long` | Multiplication already ran in `int` | Cast one operand before multiplying |
| Summing large values in `int` | Sum exceeds 2³¹−1 | Use `long` or `BigInteger` per bound |
| Trusting `long` never overflows | 64 bits still have a limit | Compute bounds, use `Math.*Exact` |
| `Math.abs(Long.MIN_VALUE)` | Magnitude does not fit in `long` | `BigInteger.abs` or reject |
| Comparator using `(int)(a-b)` | Subtraction overflows and cast loses bits | `Long.compare` |
| Binary search `(lo+hi)/2` | Boundary sum overflows | Safe midpoint |
| `a*b%mod` | Product overflows before modulo | `BigInteger` or proven modular multiply |
| `Math.pow` for large integers | Returns approximate `double` | `BigInteger.pow/modPow` |
| Factorial then divide | Factorial overflows before division | `BigInteger` or cancel factors |
| Using `double` for integer IDs | Loses precision above 2⁵³ | `long`/`BigInteger` |
| `new BigDecimal(0.1)` | Injects binary error into decimal | String constructor |
| Comparing `BigDecimal` with `equals` | Scales differ | `compareTo` for numeric equality |
| Using MAX as `INF` unconditionally | Can collide with valid values | `reached[]` or clear bound |
| Using `/` when floor is needed | Java truncates toward 0 | `Math.floorDiv` |
| Converting `BigInteger` via `longValue` | Truncates high bits | `longValueExact` |
| Ignoring `MIN / -1` | Special overflow case | Check beforehand or `BigInteger` |

## 17. Checklist for Handling Large Value Domains

1. Determine min/max of inputs and element count.
2. Bound **every intermediate expression**, not only the output.
3. Remember multiplying two `int`s runs in `int` before assigning to `long`.
4. Use uppercase `L` suffix for `long` literals.
5. Use `Math.addExact`, `subtractExact`, `multiplyExact`, `toIntExact` to catch overflow.
6. Use `BigInteger` if integer results can exceed 64 bits.
7. Never use `longValue()`/casts when exact large values must be preserved.
8. Avoid `Math.abs(Long.MIN_VALUE)` and `-Long.MIN_VALUE`.
9. Never write comparators via subtraction.
10. Pick a safe midpoint formula for the actual boundary domain.
11. Reduce by GCD before multiplying for LCM/fractions.
12. Never assume modulo rescues an already-overflowed multiplication.
13. Use `modPow` for large modular exponentiation.
14. Use `floorDiv` when negative division needs floor semantics.
15. Use `BigDecimal(String)` for exact decimals and specify rounding mode.
16. Never use `double` for exact large integers.
17. Check whether an `INF` sentinel can collide with valid values.
18. Handle distance, prefix sum, and DP overflow explicitly.
19. Account for bit-length and allocation cost when using `BigInteger`.
20. Verify against a `BigInteger` oracle on small ranges and boundary cases.
21. Verify overflow is actually detected, not just normal values.
22. Test negatives, 0, MIN, MAX, zero divisor, and invalid modulus.
23. Benchmark performance only after correctness is verified.
24. Distinguish exact integers, modular residues, and approximate floating point.

## 18. Exercises with Answers

**Exercise 1.** Why can `long x = a*b` fail when `a` and `b` are `int`?

*Answer:* The multiplication happens in `int` first before widening the already-overflowed result.

**Exercise 2.** When should `long` be chosen over `int`?

*Answer:* When bounds show values or intermediates can exceed `int` yet fit within `long`.

**Exercise 3.** Does Java automatically throw an exception on `long` addition overflow?

*Answer:* No. Standard addition wraps; use `Math.addExact`.

**Exercise 4.** What does `Math.multiplyExact` do?

*Answer:* Multiplies and throws `ArithmeticException` if the result cannot be represented.

**Exercise 5.** With 200,000 elements each of absolute value ≤10⁹, roughly how large can the absolute sum be?

*Answer:* 2×10¹⁴, fitting in `long`.

**Exercise 6.** Why must intermediates be checked in `n(n−1)/2`?

*Answer:* The product can overflow even when the post-division result fits in `long`.

**Exercise 7.** Is `BigInteger` mutable?

*Answer:* No, it is immutable; `add`/`multiply` return new objects.

**Exercise 8.** How do `longValue()` and `longValueExact()` differ?

*Answer:* `longValue` can truncate bits; `longValueExact` throws if the value does not fit in `long`.

**Exercise 9.** Why is `Math.abs(Long.MIN_VALUE)` still negative?

*Answer:* Its magnitude 2⁶³ exceeds `Long.MAX_VALUE` by one.

**Exercise 10.** How do you compute the exact absolute value of `Long.MIN_VALUE`?

*Answer:* `BigInteger.valueOf(x).abs()`.

**Exercise 11.** What is wrong with comparator `(a,b)->(int)(a-b)`?

*Answer:* Subtraction can overflow `long`, and casting to `int` drops information; use `Long.compare`.

**Exercise 12.** Why can `(lo+hi)/2` fail?

*Answer:* The sum of the two bounds can overflow before division.

**Exercise 13.** Safe midpoint across the full signed `long` range when `lo<=hi`?

*Answer:* `lo + ((hi-lo) >>> 1)` using unsigned right shift.

**Exercise 14.** When is `lo+(hi-lo)/2` safe?

*Answer:* When `hi-lo` is proved within `long` range, e.g., `0 <= lo <= hi <= MAX`.

**Exercise 15.** Why can `a*b%mod` fail even if `mod` is small?

*Answer:* `a*b` overflows before taking the remainder.

**Exercise 16.** What modulus does `BigInteger.mod` require?

*Answer:* A positive modulus, returning a non-negative result.

**Exercise 17.** Is `remainder` always identical to `mod`?

*Answer:* No. For negative numbers, sign rules differ.

**Exercise 18.** What should be used for large exponentiation needing only the modulus?

*Answer:* `BigInteger.modPow` or verified modular exponentiation.

**Exercise 19.** What is the GCD of 12345678901234567890 and 9876543210 in the example?

*Answer:* 90.

**Exercise 20.** Why divide by GCD before multiplying for LCM?

*Answer:* Reduces intermediate size and overflow risk.

**Exercise 21.** Does `Math.pow(2,1000)` return an exact integer?

*Answer:* No, it returns an approximate `double`; use `BigInteger`.

**Exercise 22.** Why can computing factorial then dividing fail?

*Answer:* Factorial can overflow before division occurs.

**Exercise 23.** Does `double` represent every integer up to `Long.MAX_VALUE` exactly?

*Answer:* No. The significand has 53 bits; consecutive integers become indistinguishable above 2⁵³.

**Exercise 24.** Why is `BigDecimal` from `String` better than from `double`?

*Answer:* `String` preserves the exact decimal specified; `double` already carries binary representation error.

**Exercise 25.** What does `BigDecimal("0.10").equals(BigDecimal("0.1"))` return?

*Answer:* `false` due to different scales; `compareTo` returns `0`.

**Exercise 26.** How do you divide 1 by 3 to four decimal places?

*Answer:* `divide(..., 4, RoundingMode.HALF_UP)` giving `0.3333`.

**Exercise 27.** How do `-7/3` and `Math.floorDiv(-7,3)` differ?

*Answer:* `/` gives −2, while `floorDiv` gives −3.

**Exercise 28.** Does `Long.MIN_VALUE / -1` throw `ArithmeticException`?

*Answer:* No; the result wraps to `Long.MIN_VALUE`.

**Exercise 29.** Why can `MAX` fail as a safe `INF` sentinel?

*Answer:* A valid path can have that exact cost.

**Exercise 30.** When should `boolean[] reached` accompany `long[] dist`?

*Answer:* When distinguishing unreachable states from every valid `long` distance.

**Exercise 31.** What is the prefix sum array of `[2,-1,4,3]`?

*Answer:* `[0,2,1,5,8]`.

**Exercise 32.** Sum of half-open range [1,3) in that array?

*Answer:* −1+4=3.

**Exercise 33.** What does `Math.toIntExact(longValue)` do?

*Answer:* Converts to `int` if in range, otherwise throws `ArithmeticException`.

**Exercise 34.** Are `BigInteger` operations O(1) for all sizes?

*Answer:* No. Cost scales with bit length and the addition/multiplication/division algorithm.

**Exercise 35.** If a problem only asks for counts modulo 1e9+7, is full `BigInteger` always necessary?

*Answer:* Not necessarily; you can keep residues, though modular multiplication still must avoid overflow.

**Exercise 36.** Can `Math.addExact` detect overflow that already happened in a preceding `int` multiplication?

*Answer:* No. You must widen types before multiplying.

**Exercise 37.** Why are tests with 0, −1, MIN, and MAX helpful?

*Answer:* They expose sign, wrapping, `abs`, comparator, division, and modulo bugs.

**Exercise 38.** If final output fits in `long` but an intermediate exceeds `long`, how should you handle it?

*Answer:* Algebraically cancel factors if provable, or use `BigInteger` for the intermediate.

**Exercise 39.** How were the 40,401 test pairs generated in the demo?

*Answer:* All pairs `(a,b)` in `−100..100`, i.e., 201×201 pairs; each verified addition and multiplication against a `BigInteger` oracle.

**Exercise 40.** Why do small tests not replace boundary tests?

*Answer:* Overflow usually appears only near type limits; small tests check normal logic without covering large value domains.

## Summary

**The value domain is part of the algorithm.** Bound inputs, outputs, and every intermediate value; use `int`/`long` when proved safe, `Math.*Exact` to detect overflow, `BigInteger` for integers past 64 bits, and `BigDecimal(String)` for exact decimals.

Dangerous bugs often hide in innocent-looking places: multiplying before widening, subtraction comparators, `abs(Long.MIN_VALUE)`, midpoints, `a*b%mod`, `INF` sentinels, negative division, and narrowing `BigInteger` via `longValue`. Testing with a `BigInteger` oracle, MIN/MAX extremes, negatives, zero, modulo, and intermediates catches bugs before they break algorithms. `BigInteger` is exact yet scales with operand bit length; optimize only after confirming the contract and correctness.
