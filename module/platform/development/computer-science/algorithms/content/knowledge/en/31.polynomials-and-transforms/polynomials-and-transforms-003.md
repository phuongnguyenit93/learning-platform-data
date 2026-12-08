# Large Integer Multiplication via Karatsuba Divide and Conquer

**Karatsuba** is a **divide-and-conquer** algorithm for **multiplying two large integers** that reduces the number of half-sized sub-multiplications from **four to three**. In standard schoolbook multiplication of two n-digit numbers, every digit of one number is paired with every digit of the other, yielding roughly **O(n²)** digit operations. Karatsuba splits each number into a **high part and a low part**, applies an algebraic identity to compute the result using only **three multiplications of roughly half size**, and combines them with additions, subtractions, and positional shifts. As a result, its asymptotic running time is **O(n^{log₂3}) ≈ O(n^{1.585})**, beating quadratic scaling for sufficiently large n.

This lesson belongs to **Polynomials and Transforms** in Computer Science Algorithms, focusing directly on **Large Integer Multiplication via Karatsuba Divide and Conquer**. The goal goes beyond memorizing the formula. We start from column multiplication, model big integers as digit arrays and connect them to **polynomial multiplication / convolution**, derive Karatsuba's three products, trace **1234 × 5678**, prove correctness and complexity, contrast decimal splitting with **bit** splitting, handle negative numbers, zero, and unbalanced lengths, and implement a **runnable Java 17+ program**. The code uses `BigInteger` **for addition, subtraction, bit shifting, and large-integer representation**, while large multiplications are carried out via **Karatsuba recursion** without calling `BigInteger.multiply` inside the algorithm itself. `BigInteger.multiply` appears only as an **independent test oracle**, alongside a digit-by-digit schoolbook multiplier for cross-verification.

**Key takeaways:** explain why `z₁=(a+b)(c+d)−z₂−z₀` gives the middle term, apply `T(n)=3T(n/2)+O(n)`, handle base and shift positions accurately, know when `long` multiplication in the base case cannot overflow, design test strategies against digit-wise schoolbook and standard `BigInteger` multiplication, and evaluate whether Karatsuba actually pays off at a given input size.

## 1. The Problem: Why Does Multiplying Very Large Numbers Need a Dedicated Algorithm?

Computers provide fixed-width integer types such as `int` and `long` in Java. A signed `long` has a maximum value of:

**9,223,372,036,854,775,807**.

When multiplying two numbers with hundreds, thousands, or millions of digits, we **cannot** store the operands or their product in a single `long`. Instead, a large integer must be represented as an array of **digits in base B** or an arbitrary-precision integer object such as `BigInteger`.

A non-negative integer with digits `d₀,d₁,...,d_{n−1}` in **least-significant-first order** is written:

**`X=d₀+d₁B+d₂B²+...+d_{n−1}B^{n−1}`**, with `0≤dᵢ<B`.

Choosing B=10 gives decimal digits `dᵢ`. Choosing B=10⁴ packs four decimal digits per array element. Choosing B=2³⁰ stores 30 bits per element; in practice these fit in `int` or `long` depending on intermediate arithmetic.

In `X·Y`, the coefficient of `B^k` before carry propagation is the sum:

**`c_k=Σ_{i+j=k}d_i e_j`**.

This is precisely the **convolution** of two digit sequences, as well as **multiplying two polynomials evaluated at B**. Thus Karatsuba connects naturally to **Polynomials and Transforms**, even though our immediate goal is computing exact products of large integers.

### Two Distinct Requirements

- **Correctness:** the product must be exact down to every digit; you cannot use `double` and round when numbers grow large.
- **Efficiency:** when numbers have thousands of digits, avoid multiplying every pair of digits if an algebraic transformation can reduce the work.

Karatsuba addresses the second requirement **without sacrificing accuracy**: it relies solely on exact additions, subtractions, and smaller multiplications, yielding an exact integer product.

## 2. Why Is Schoolbook Multiplication Slow?

Consider X with n digits and Y with m digits in the same base B. Column (schoolbook) multiplication pairs **every digit of X with every digit of Y**, producing `n·m` single-digit products, then sums them into their corresponding columns and propagates carries.

Example:

~~~text
      1234
   ×  5678
   --------
      9872     = 1234 × 8
     86380     = 1234 × 70
    740400     = 1234 × 600
   6170000     = 1234 × 5000
   --------
   7006652
~~~

For two n-digit numbers, time complexity is **O(n²)**. For unequal lengths n and m, time complexity is **O(nm)**. Auxiliary space for result columns is typically O(n+m) when carries are handled in place.

Schoolbook multiplication remains valuable for short numbers:

- Simple to implement and test.
- Low operation count and contiguous memory access give good cache locality.
- Zero recursion or object-allocation overhead.
- Serves as the **base case** for Karatsuba and even faster algorithms.

**Karatsuba does not eliminate schoolbook multiplication.** It splits large inputs until subproblems become small enough, then hands them off to direct multiplication at the recursion leaves. It is a **hybrid algorithm**: divide-and-conquer at the top, direct multiplication at the bottom.

## 3. Splitting Two Numbers into High and Low Parts

Choose a base B and a split count m of digits (or k bits). Set **`M=B^m`**. Any non-negative integers X and Y can be split as:

**`X=aM+b`**, with `0≤b<M`,  
**`Y=cM+d`**, with `0≤d<M`.

Here:

- `a`: high part of X.
- `b`: low part of X.
- `c`: high part of Y.
- `d`: low part of Y.
- `M`: positional weight where the high part begins, e.g., 100 when splitting off the last two decimal digits.

By distributivity:

**`XY=(aM+b)(cM+d)=acM²+(ad+bc)M+bd`**.

Define the components:

- **`z₂=ac`**, product of the two high parts.
- **`z₀=bd`**, product of the two low parts.
- **`z₁=ad+bc`**, the middle cross term.

A naive split computes **four products**: `ac`, `ad`, `bc`, `bd`. If each subproblem has roughly `n/2` digits, we get the recurrence:

**`T(n)=4T(n/2)+O(n)=O(n²)`**.

Merely halving the numbers while keeping four recursive multiplications **does not improve the asymptotic exponent** over schoolbook multiplication. Karatsuba's breakthrough is **computing the middle term via a single combined product**, rather than multiplying `ad` and `bc` separately.

## 4. Karatsuba's Identity: Three Multiplications Instead of Four

We already need two sub-multiplications:

**`z₂=ac`**,  
**`z₀=bd`**.

Compute **just one additional product**:

**`z_S=(a+b)(c+d)`**.

Expanding it:

**`z_S=ac+ad+bc+bd=z₂+(ad+bc)+z₀`**.

Rearranging:

**`z₁=ad+bc=z_S−z₂−z₀`**.

Therefore:

**`XY=z₂M²+z₁M+z₀`**.

We need only **three large multiplications**:

1. `z₀=Karatsuba(b,d)`.
2. `z₂=Karatsuba(a,c)`.
3. `z_S=Karatsuba(a+b,c+d)`.

All remaining work consists of additions, subtractions, and positional shifts, costing linear time in the operand digit count at each recursion node.

### Decomposition Diagram

~~~text
                X * Y
                  |
    X = a*M + b,  Y = c*M + d
                  |
         +--------+--------+
         |        |        |
       b*d       a*c    (a+b)*(c+d)
        z0        z2         zS
         |        |        |
         +--------+--------+
                  |
           z1 = zS-z2-z0
                  |
       result = z2*M*M + z1*M + z0
~~~

**Remember accurately:** `z₁` is not `(a+b)(c+d)`, it is:

**`z₁=(a+b)(c+d)−ac−bd`**.

Forgetting the two subtractions leaves **duplicate** copies of `ac` and `bd` in the middle term, making the result too large.

### Why Is the Middle Term Non-Negative for Non-Negative Parts?

Because `z₁=ad+bc` and `a,b,c,d` are all non-negative, **z₁≥0**. In `z_S−z₂−z₀`, intermediate terms can be huge, yet the true mathematical difference is non-negative. If code uses fixed-width signed integers that overflow, a spurious negative `z₁` may appear; that is a numeric-representation bug, **not** an inherent negative middle term in Karatsuba.

Another Karatsuba variant uses differences like `(a−b)(d−c)`, which can legitimately produce negative intermediates. The basic version here uses sums to keep all three magnitude products non-negative, making proofs and implementation simpler.

## 5. Hand Trace of 1234 × 5678

Choose B=10, m=2 digits, so **M=10²=100**:

**`1234=12·100+34`**;  
**`5678=56·100+78`**.

Thus:

- `a=12`, `b=34`.
- `c=56`, `d=78`.

Compute the three products:

~~~text
z0 = b*d             = 34*78    = 2652
z2 = a*c             = 12*56    = 672
zS = (a+b)*(c+d)     = 46*134   = 6164
z1 = zS-z2-z0        = 6164-672-2652 = 2840
~~~

Combine by positional weights:

~~~text
result = z2*M*M + z1*M + z0
       = 672*10000 + 2840*100 + 2652
       = 6720000 + 284000 + 2652
       = 7006652
~~~

**`1234×5678=7,006,652`**.

Notice: **z₀=2652** is longer than the two low digits that were split off. That is completely normal. Do not truncate `z₀` to "52" or discard carries before adding. The terms `z₀,z₁,z₂` are **full integers** that may exceed half the original length. Shifting and adding **automatically handles carries** arithmetically.

### Cross-Check via Standard Multiplication

You can compute:

**`1234×(5000+600+70+8)`**, adding the shifted single-digit products to get the same 7,006,652. This check is **independent** of the three-product identity and is ideal for unit testing Karatsuba.

### Base-Mismatch Pitfall

If you split off `m=2` decimal digits, the shift factor is **M=100**, not 10. If you split off **k bits**, the shift factor is **M=2^k**, not `10^k`. Using the wrong M breaks every example outside special degenerate cases.

## 6. Why It Is Faster: Recurrence and the Master Theorem

Assume both numbers have n **digits in base B** and we split into roughly `n/2` low digits and `n/2` high digits. Each recursive level performs three multiplications of size approximately `n/2`:

**`T(n)=3T(n/2)+O(n)`**.

The O(n) term covers splitting high/low parts under an appropriate representation, adding/subtracting O(n)-digit numbers, and shifting/recombining by positional weights. In a `BigInteger` implementation, addition, subtraction, bitmasking, and shifting also take time proportional to bit length rather than O(1). The bound still holds as long as those operations take O(n) and sub-products are computed recursively.

By the Master Theorem:

- `a=3` subproblems.
- `b=2` size-reduction factor.
- `f(n)=O(n)`.
- `n^{log_b a}=n^{log₂3}≈n^{1.5849625}`.

Since `n^{log₂3}` dominates n polynomially, the recursion work dominates:

**`T(n)=Θ(n^{log₂3})≈Θ(n^{1.585})`**.

### Counting Multiplications Across Levels

Assume `n=2^k` and recursion bottoms out at single-digit leaves:

- Naive four-product halving: **`4^k=n²` single-digit multiplications**.
- Karatsuba: **`3^k=n^{log₂3}` single-digit multiplications**.

For example, when `n=1024=2¹⁰`:

- Four-way schoolbook model: `1024²=1,048,576` leaf products.
- Pure Karatsuba: `3¹⁰=59,049` leaf products.

The gap widens rapidly as n grows. However, **counting leaf multiplications alone does not predict wall-clock runtime**: additions/subtractions, temporary allocations, object overhead, cache behavior, splitting cost, and base-case threshold all play major roles.

### Not O(log n)

The recursion depth is O(log n), but each node spawns **three recursive calls**, not one. A common mistake is thinking "halving n means O(log n)" — that measures the depth of **a single path in the recursion tree**, not the total work across the whole tree.

### Not Always Faster Than Schoolbook

Karatsuba creates more intermediate objects and performs more additions/subtractions than schoolbook multiplication. For numbers spanning only a few digits or a few machine words, recursion overhead outweighs saving one out of four products. Therefore, practical bignum libraries typically:

- Use schoolbook for small sizes.
- Switch to Karatsuba above a **measured crossover threshold**.
- Optionally switch to Toom–Cook or FFT/NTT for very large inputs.

The exact threshold depends on hardware, data representation, limb layout, and implementation; **there is no single optimal threshold across all JVMs**.

## 7. Bit Splitting: The Natural Approach in Java

Decimal examples clarify the math, but in Java code using `BigInteger`, bitwise splitting is cleaner.

Given two **non-negative** integers x and y, set:

**`n=max(bitLength(x),bitLength(y))`**,  
**`k=⌊n/2⌋`**,  
**`M=2^k`**.

Then:

**`xHigh=x>>k`**,  
**`xLow=x mod 2^k`**,  
**`yHigh=y>>k`**,  
**`yLow=y mod 2^k`**.

In Java `BigInteger`:

~~~java
int half = n / 2;
BigInteger mask = BigInteger.ONE
        .shiftLeft(half)
        .subtract(BigInteger.ONE);

BigInteger xLow = x.and(mask);
BigInteger xHigh = x.shiftRight(half);
BigInteger yLow = y.and(mask);
BigInteger yHigh = y.shiftRight(half);
~~~

This snippet illustrates the split only and **is not a standalone Java program**. It assumes x and y are non-negative and n is large enough that `half≥1`. The full runnable code in Section 11 handles base cases first.

Since:

**`x=xHigh·2^k+xLow`** (and similarly for y), we recombine with:

~~~java
BigInteger result = z2.shiftLeft(2 * half)
        .add(cross.shiftLeft(half))
        .add(z0);
~~~

Here `shiftLeft(k)` multiplies by **2^k**, not **10^k**. That matches because this implementation splits by **bits**.

### Why Use a Bit Mask?

`mask=2^k−1` has exactly the lowest k bits set to 1. For `x≥0`:

**`x.and(mask)=x mod 2^k`**.

And `x.shiftRight(k)=⌊x/2^k⌋`, so high and low parts split cleanly.

**Warning on negative numbers:** `BigInteger` bitwise `and` and `shiftRight` on negative numbers operate on an infinite two's-complement sign-extended representation. Therefore, our code **strips signs to take absolute values before recursing**; do not apply simple bitmask formulas directly to negative integers and assume non-negative limbs.

## 8. Handling Special Cases

### 8.1. One Operand Is Zero

**`0×y=0`**. Checking immediately before recursing avoids building an entire three-way recursion tree when one factor is 0. For unbalanced lengths, this also prunes useless work.

### 8.2. Negative Numbers

Standard Karatsuba splits **non-negative magnitudes**. For signed x and y:

1. Take `a=|x|`, `b=|y|`.
2. Compute `p=KaratsubaPositive(a,b)`.
3. If the signs **differ**, return `−p`; otherwise return `p`.

Because Java `BigInteger` is not limited to 64 bits, `abs` handles arbitrarily negative numbers safely. With raw `long`, `Math.abs(Long.MIN_VALUE)` overflows and remains negative; that is another reason `BigInteger` is safer for general large integers.

Examples:

**`−12345×6789=−83810205`**,  
**`−1×−1=1`**,  
**`0×−999...=0`**.

### 8.3. Odd Lengths

If `n=65` bits, choose `k=⌊65/2⌋=32`. The low part has at most 32 bits and the high part at most 33 bits. Even n is not required; `xHigh·2^32+xLow` still holds.

The sum `xHigh+xLow` can be **one bit longer than the larger half**. Thus the `z_S` subproblem may have size `⌈n/2⌉+1` rather than exactly `n/2`. This O(1)-bit discrepancy per level **does not change the asymptotic exponent `O(n^{log₂3})`**, as long as the base-case threshold guarantees strict size reduction.

### 8.4. Severely Unbalanced Operand Lengths

If x has 1000 bits and y has only 10 bits, splitting by `n=1000` remains **correct**, but produces many zero high/low parts and extra overhead. A production implementation can:

- Multiply a large integer by **one small limb** directly in O(n).
- Split the long operand into chunks and multiply each by the short operand.
- Tune the schoolbook threshold to avoid zero-filled branches.
- Use the optimized library `BigInteger.multiply` when real-world throughput matters more than writing Karatsuba yourself.

The educational version prioritizes correctness and clarity. It checks for 0 at each recursive call, but **does not** claim peak speed for heavily skewed operand sizes.

### 8.5. One and Leading Zeros in Input Strings

Multiplying by 1 must return the other operand unchanged. When parsing decimal strings:

- `"00000120"` represents 120.
- `"-0030"` represents −30.
- Their product is −3600; there is no rule preserving leading zeros.

`BigInteger` stores **integer values**, not original formatting. If an application needs fixed-width leading zeros on display, that is an **output formatting concern**, outside arithmetic multiplication.

## 9. Base-Case Threshold: Why 30 Bits Is Safe with `long`

To terminate recursion, the code sets:

**`BASE_CASE_BITS=30`**.

When both non-negative operands have at most 30 bits:

**`0≤a,b≤2³⁰−1`**.

The largest possible product is:

**`(2³⁰−1)²<2⁶⁰<2⁶³−1`**.

Therefore we can convert both small operands to `long` and multiply using `Math.multiplyExact` **without overflowing `long`**. `BigInteger.valueOf` then converts the product back to `BigInteger`.

~~~java
if (n <= BASE_CASE_BITS) {
    long a = x.longValueExact();
    long b = y.longValueExact();
    return BigInteger.valueOf(Math.multiplyExact(a, b));
}
~~~

Raising the threshold to 64 bits while keeping `long * long` would fail because products of ~64-bit numbers **cannot fit in `long`**, causing wrong answers or `ArithmeticException`. Never raise the threshold arbitrarily without adapting base-case multiplication.

### Base Case on Limb Arrays

If you build a bignum library from scratch on `int[]` limbs, the cutoff can be a limb count (such as 16 or 32 limbs). The base case uses column multiplication over limbs, ensuring limb products plus carries fit in a wider accumulator type (usually `long` for a well-chosen base B).

Choose the threshold via **benchmarking on your target environment**, not by copying a constant blindly from another source.

## 10. Complete Karatsuba Pseudocode

Below is the mathematical procedure on **non-negative integers** in binary representation:

~~~text
KARATSUBA_POSITIVE(x, y):
    if x == 0 or y == 0:
        return 0

    n = max(bitLength(x), bitLength(y))
    if n <= BASE_CASE_BITS:
        return safeSmallMultiply(x, y)

    k = floor(n / 2)
    B = 2^k
    mask = B - 1

    xLow  = x & mask
    xHigh = x >> k
    yLow  = y & mask
    yHigh = y >> k

    z0 = KARATSUBA_POSITIVE(xLow, yLow)
    z2 = KARATSUBA_POSITIVE(xHigh, yHigh)
    zS = KARATSUBA_POSITIVE(xLow + xHigh,
                           yLow + yHigh)

    cross = zS - z0 - z2

    return (z2 << (2*k)) + (cross << k) + z0
~~~

Outer wrapper handling signs:

~~~text
MULTIPLY_SIGNED(x, y):
    if x == 0 or y == 0:
        return 0
    answer = KARATSUBA_POSITIVE(abs(x), abs(y))
    return -answer if exactly one of x,y is negative
           else answer
~~~

There are three recursive multiplications, not four. Because `xLow+xHigh` / `yLow+yHigh` can grow by one bit, termination requires strict size reduction. With a 30-bit base case and `k=⌊n/2⌋` for `n>30`, subproblem bit lengths strictly decrease, guaranteeing termination.

**Do not** use the built-in `BigInteger` multiply inside `z0`/`z2`/`zS` if you intend to demonstrate Karatsuba: call **the recursive function itself**. Using `BigInteger` for add, subtract, mask, and shift **does not collapse the three sub-products into a built-in multiply call**.

## 11. Standalone Java 17+: Karatsuba, Schoolbook, and Testing

The Java program below separates three components:

1. **`karatsuba` and `positiveKaratsuba`:** the core multiplier, splitting bits and making **three recursive calls**. `BigInteger` handles big-integer storage and add/subtract/shift; **`BigInteger.multiply` is never called inside these two methods**.
2. **`schoolbookDecimal`:** an independent oracle multiplying **decimal digits** via a `long[]` array with right-to-left carry propagation. Used strictly for testing/comparison, not inside Karatsuba recursion.
3. **`BigInteger.multiply`:** a second test oracle provided by the standard library. It is **not** used to compute intermediate products inside the Karatsuba algorithm being studied.

Java 17 provides `BigInteger`, `Random`, and `Math.multiplyExact` out of the box with no external dependencies.

**Contract:** takes two non-null signed `BigInteger`s and returns their exact product. The demo uses decimal strings as test inputs and produces canonical output (no leading zeros). `schoolbookDecimal` assumes **canonical decimal strings produced by `BigInteger.toString()`**, rather than arbitrary user-input parsing; user strings are parsed via `new BigInteger(text)`.

Save as **`KaratsubaDemo.java`**:

~~~java
import java.math.BigInteger;
import java.util.Random;

public final class KaratsubaDemo {
    private static final int BASE_CASE_BITS = 30;

    // Public entry: sign handling is OUTSIDE the
    // nonnegative bit-splitting recursion.
    public static BigInteger karatsuba(
            BigInteger left, BigInteger right) {
        if (left == null || right == null) {
            throw new IllegalArgumentException(
                    "Operands must not be null");
        }
        if (left.signum() == 0 || right.signum() == 0) {
            return BigInteger.ZERO;
        }

        BigInteger magnitude = positiveKaratsuba(
                left.abs(), right.abs());
        boolean negative = (left.signum() < 0)
                != (right.signum() < 0);

        return negative ? magnitude.negate() : magnitude;
    }

    private static BigInteger positiveKaratsuba(
            BigInteger x, BigInteger y) {
        // Invariant: x >= 0, y >= 0.
        if (x.signum() == 0 || y.signum() == 0) {
            return BigInteger.ZERO;
        }

        int n = Math.max(x.bitLength(), y.bitLength());
        if (n <= BASE_CASE_BITS) {
            // Each is < 2^30. The product is < 2^60,
            // so this *small* long multiplication is safe.
            long a = x.longValueExact();
            long b = y.longValueExact();
            return BigInteger.valueOf(Math.multiplyExact(a, b));
        }

        int half = n / 2;
        BigInteger mask = BigInteger.ONE
                .shiftLeft(half)
                .subtract(BigInteger.ONE);

        BigInteger xLow = x.and(mask);
        BigInteger xHigh = x.shiftRight(half);
        BigInteger yLow = y.and(mask);
        BigInteger yHigh = y.shiftRight(half);

        // Three, not four, recursive large products.
        BigInteger z0 = positiveKaratsuba(xLow, yLow);
        BigInteger z2 = positiveKaratsuba(xHigh, yHigh);
        BigInteger zSum = positiveKaratsuba(
                xLow.add(xHigh), yLow.add(yHigh));

        BigInteger cross = zSum.subtract(z0).subtract(z2);
        if (cross.signum() < 0) {
            throw new AssertionError(
                    "Nonnegative parts cannot give negative cross");
        }

        // Base = 2^half; combine by exact binary shifts.
        return z2.shiftLeft(2 * half)
                .add(cross.shiftLeft(half))
                .add(z0);
    }

    // Independent decimal schoolbook reference:
    // O(number of decimal digits of a * those of b).
    // Arguments are canonical signed decimal strings.
    private static String schoolbookDecimal(
            String left, String right) {
        boolean negLeft = left.startsWith("-");
        boolean negRight = right.startsWith("-");
        String a = negLeft ? left.substring(1) : left;
        String b = negRight ? right.substring(1) : right;

        if (a.equals("0") || b.equals("0")) {
            return "0";
        }

        // Long accumulator also holds intermediate sums.
        long[] columns = new long[a.length() + b.length()];

        for (int i = a.length() - 1; i >= 0; i--) {
            int digitA = a.charAt(i) - '0';
            for (int j = b.length() - 1; j >= 0; j--) {
                int digitB = b.charAt(j) - '0';
                columns[i + j + 1] += (long) digitA * digitB;
            }
        }

        // Propagate carries from least significant to most.
        for (int i = columns.length - 1; i >= 1; i--) {
            columns[i - 1] += columns[i] / 10;
            columns[i] %= 10;
        }

        int first = 0;
        while (first < columns.length - 1
                && columns[first] == 0) {
            first++;
        }

        StringBuilder digits = new StringBuilder();
        for (int i = first; i < columns.length; i++) {
            digits.append(columns[i]);
        }

        String answer = digits.toString();
        return negLeft != negRight ? "-" + answer : answer;
    }

    // Compare against TWO oracles: Java BigInteger and
    // independent decimal grade-school multiplication.
    private static void example(String left, String right) {
        BigInteger a = new BigInteger(left);
        BigInteger b = new BigInteger(right);
        BigInteger actual = karatsuba(a, b);

        BigInteger library = a.multiply(b); // Oracle only.
        String manual = schoolbookDecimal(
                a.toString(), b.toString());

        if (!actual.equals(library)
                || !actual.toString().equals(manual)) {
            throw new AssertionError(
                    "Mismatch for " + left + " and " + right);
        }

        System.out.println("multiply(" + left + ", "
                + right + ") = " + actual);
    }

    // Show the decimal B=100 example independently of
    // the binary split used inside positiveKaratsuba.
    private static void showDecimalTrace() {
        long a = 12, b = 34, c = 56, d = 78;
        long base = 100;

        long z0 = b * d;
        long z2 = a * c;
        long zSum = (a + b) * (c + d);
        long cross = zSum - z0 - z2;
        long result = z2 * base * base
                + cross * base + z0;

        System.out.println("Trace 1234 x 5678: z0=" + z0
                + ", z2=" + z2
                + ", zSum=" + zSum
                + ", cross=" + cross
                + ", result=" + result);
    }

    private static void randomizedChecks() {
        Random random = new Random(20261110L);

        for (int i = 0; i < 800; i++) {
            int aBits = random.nextInt(513);
            int bBits = random.nextInt(513);
            BigInteger a = new BigInteger(aBits, random);
            BigInteger b = new BigInteger(bBits, random);

            if (random.nextBoolean()) {
                a = a.negate();
            }
            if (random.nextBoolean()) {
                b = b.negate();
            }

            BigInteger actual = karatsuba(a, b);
            if (!actual.equals(a.multiply(b))) {
                throw new AssertionError(
                        "Random BigInteger cross-check failed");
            }

            if (i < 150 && !actual.toString().equals(
                    schoolbookDecimal(
                            a.toString(), b.toString()))) {
                throw new AssertionError(
                        "Random schoolbook cross-check failed");
            }
        }

        System.out.println(
                "Random comparisons: 800 PASS "
                + "(150 schoolbook cross-checks)");
    }

    private static void boundaryChecks() {
        int[] bitLengths = {
            1, 2, 29, 30, 31, 32,
            60, 61, 127, 128, 256, 512
        };

        for (int bits : bitLengths) {
            BigInteger a = BigInteger.ONE
                    .shiftLeft(bits)
                    .subtract(BigInteger.ONE);
            BigInteger b = BigInteger.ONE
                    .shiftLeft(bits)
                    .add(BigInteger.ONE);

            if (!karatsuba(a, b).equals(a.multiply(b))) {
                throw new AssertionError(
                        "Bit boundary failure at " + bits);
            }
        }

        System.out.println(
                "Power-of-two boundaries: 12 PASS");
    }

    public static void main(String[] args) {
        example("1234", "5678");
        example("-12345", "6789");
        example("0",
                "-999999999999999999999999999999999");
        example("999999999999999999",
                "999999999999999999");
        example("18446744073709551616",
                "18446744073709551616");
        example("1000000000000000000000000000000000000000",
                "12345");
        example("00000120", "-0030");

        showDecimalTrace();
        randomizedChecks();
        boundaryChecks();
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 KaratsubaDemo.java
java KaratsubaDemo
~~~

**Exact stdout** (in the exact order of `main`):

~~~text
multiply(1234, 5678) = 7006652
multiply(-12345, 6789) = -83810205
multiply(0, -999999999999999999999999999999999) = 0
multiply(999999999999999999, 999999999999999999) = 999999999999999998000000000000000001
multiply(18446744073709551616, 18446744073709551616) = 340282366920938463463374607431768211456
multiply(1000000000000000000000000000000000000000, 12345) = 12345000000000000000000000000000000000000000
multiply(00000120, -0030) = -3600
Trace 1234 x 5678: z0=2652, z2=672, zSum=6164, cross=2840, result=7006652
Random comparisons: 800 PASS (150 schoolbook cross-checks)
Power-of-two boundaries: 12 PASS
~~~

### Why Are These Output Lines Worth Verifying?

- **1234×5678:** forces the three-product identity and base recombination to be correct; the decimal trace confirms 7,006,652.
- **Negative sign:** `−12345×6789` must be negative; bitmasking must not be applied directly to negative values.
- **0:** returns immediately without spawning a useless recursion tree.
- **Eighteen 9s squared:** triggers multi-column carries; any error in recombining `z₁` or dropping carries shows up immediately.
- **2^64 squared:** both operands exceed signed `long`; the exact answer is **2^128**, proving true bignum multiplication.
- **Heavily skewed lengths:** a long number with many trailing zeros times 12345; still exact despite imbalance.
- **Leading zeros:** `"00000120"` has value 120 and `"-0030"` has value −30, giving canonical product −3600.
- **800 random + 12 boundary cases:** not an absolute proof, yet catches subtle bugs in splitting, signs, carries, base-case threshold, and bit lengths.

**The `a.multiply(b)` calls in `example` and `randomizedChecks` are test oracles, not part of `positiveKaratsuba`.** Removing all tests and printing leaves the core multiplier working strictly via its three recursive calls plus additions, subtractions, and shifts.

## 12. Proof of Correctness

We prove correctness by induction on the maximum bit length of the two non-negative magnitudes.

### Base Case

When either operand is 0, the method returns `0 = x·y`. When both have bit length `≤30`, they convert to `long` and multiply directly. Since the product is `<2^60`, multiplication cannot overflow `long`, returning exact `x·y`.

### Inductive Step

For `n>30`, the algorithm sets `k=⌊n/2⌋` and `M=2^k`, splitting:

**`x=aM+b`**, **`y=cM+d`**.

The operands `a,b,c,d` and sums `a+b,c+d` all have bit length strictly less than n when `n>30`, so all three recursive calls reduce strictly to smaller inputs. By the inductive hypothesis:

**`z₂=ac`**,  
**`z₀=bd`**,  
**`z_S=(a+b)(c+d)`**.

Therefore:

**`cross=z_S−z₂−z₀=ad+bc`**.

The algorithm combines:

**`z₂M²+cross·M+z₀=acM²+(ad+bc)M+bd=(aM+b)(cM+d)=xy`**.

Thus the result is exact for all non-negative integers at size n.

### Extension to Signed Integers

For arbitrary x and y, let `X=|x|, Y=|y|`. The recursive helper returns exact `X·Y`. The signed product `x·y` has magnitude `X·Y` and is negative when **exactly one** operand is negative. The outer wrapper applies this sign rule, while zero was handled upfront. Hence `karatsuba` computes the exact product for any valid pair of `BigInteger` inputs.

### Termination

If `n>30`, then `k≥15`. The high part has at most `n−k` bits and the low part at most `k` bits; `high+low` has at most `max(n−k,k)+1` bits. For `n>30`, that maximum bit length is **strictly less than n**, so subproblem sizes strictly shrink. Eventually every branch reaches `≤30` or 0. No infinite recursion can occur.

## 13. Independent Oracles and Property-Based Testing

When implementing divide-and-conquer algorithms, bugs often hide only in odd bit lengths, all-ones patterns, many zeros, or right around split boundaries. Relying on a single hand-computed example is unsafe; **independent oracles** are essential.

### 13.1. Comparing Against Standard `BigInteger`

In Java, `a.multiply(b)` is the standard library's big-integer multiplier. Even if its internals switch between multiple fast algorithms, its result serves as a **mathematical value oracle** for studying and testing Karatsuba.

Test pattern:

~~~text
for random signed BigInteger a,b:
    got = karatsuba(a,b)
    expected = a.multiply(b)
    assert got.equals(expected)
~~~

Generate numbers with `bitLength` 0..512, assign random signs, and compare many pairs. Important cases include 0, ±1, large primes, powers of two, values just above and below `2^k`, and pairs with wildly different lengths.

### 13.2. Comparing Against Independent Digit-by-Digit Multiplication

Relying exclusively on `BigInteger.multiply` might feel circular if both belong to the same runtime library. For that reason, the program also includes **`schoolbookDecimal`**, which uses zero Karatsuba logic:

- Iterate through decimal digits of a and b.
- Add digit products into column `i+j+1`.
- Propagate carries right-to-left.
- Format decimal string and attach sign.

On inputs small enough for fast checking, assert:

**`karatsuba(a,b).toString()==schoolbookDecimal(a,b)`**.

These are **two completely different algorithms**, reducing the risk that both share a bug in recombining `z₁`.

### 13.3. Local Invariants at Every Node

At any node with non-negative `x,y` and `k≥1`:

1. `x=xHigh·2^k+xLow`.
2. `y=yHigh·2^k+yLow`.
3. `0≤xLow,yLow<2^k`.
4. `z₀≥0`, `z₂≥0`, and `cross≥0`.
5. `cross=zSum−z0−z2`.
6. Return value equals `z₂·2^{2k}+cross·2^k+z₀`.
7. Every child recursive call is **strictly smaller** than its parent when `n>30`.
8. At the base case, both operands are `<2^30` and the product is `<2^60`.

These **local invariants** are invaluable when setting breakpoints or printing debug traces for a failing pair.

### 13.4. Boundary Test Families

- **0, 1, −1** and very small values.
- **`2^k`**, **`2^k−1`**, **`2^k+1`** near split boundaries, e.g., k=29, 30, 31, 32, 60, 61, 127, 128.
- All-ones bit patterns: `(2^k−1) × (2^k−1)`.
- Unbalanced lengths: 1024-bit × 4-bit.
- Both negative, one negative, and 0 times a negative number.
- Decimal equivalents: `999...9`, `1000...0`, `1010...01`.
- Strings with leading zeros in **input**, testing parsing/formatting.
- **Odd** bit lengths and inputs where either high or low half is 0.

An external reference model outside Java can mirror the arbitrary-precision recursion across broad datasets. Across **3,000 random signed pairs** up to roughly 700 bits, a three-product recursive model matched direct BigInt multiplication; **1,100 cases** simultaneously matched independent digit-by-digit decimal multiplication, and **400 bit-boundary cases** matched exact products. Such checks validate the implementation, though **they do not replace the inductive proof** in Section 12.

### 13.5. Proper Performance Benchmarking

To benchmark accurately, do not time a single multiplication:

1. Select length buckets n (e.g., 32, 64, 128, 256, 512, 1024, 4096 bits).
2. Generate multiple independent random pairs of the target **actual bit length**; avoid all-zeros or ones when measuring general branches.
3. **Warm up the JVM/JIT** before recording timings.
4. Do not print outputs or convert large numbers to strings inside the timed loop.
5. Verify correctness with an oracle **outside** the timed section.
6. Compare schoolbook, your Karatsuba, and standard `BigInteger.multiply` on the **exact same dataset**.
7. Run multiple iterations, report median/distribution, and record JDK version, heap, and CPU.
8. Separate **decimal parsing**, **multiplication**, and **decimal formatting** times.

Karatsuba's superior asymptotic complexity does not imply that a Java version allocating many temporary `BigInteger` objects will beat optimized native multiplication at every n.

## 14. Array-Based Divide and Conquer: Designing for From-Scratch Assignments

In some coding problems or when building a BigInt library from scratch, using `BigInteger.multiply` is prohibited or no bignum type exists. Instead, you represent numbers as arrays of **limbs** in base B.

For example, choosing **B=10⁴**, a large decimal integer is split into four-digit chunks stored in **little-endian** order:

~~~text
Number: 1234567890123

Groups from right:
0123 | 6789 | 2345 | 1

little-endian limbs = [123, 6789, 2345, 1]
B = 10000
~~~

This represents `123+6789·B+2345·B²+1·B³`.

A complete limb-based design needs:

- `trimLeadingZeros(limbs)`: drop high zero limbs to maintain a canonical 0 representation.
- `add(a,b)`: add two limb arrays with carry propagation.
- `subtractNonNegative(a,b)`: subtract when `a≥b`, handling borrows; general subtraction requires sign tracking.
- `schoolbook(a,b)`: multiply limb pairs into a sufficiently wide intermediate type, normalizing carries.
- `karatsubaLimbs(a,b)`: split by **limb count**, perform three recursive calls, and combine results at limb offsets corresponding to `B^k`.
- `normalizeResult`: ensure every final limb lies in `[0,B−1]` with no redundant leading zeros.

### Why Worry About Carry and Borrow?

In the `BigInteger` version, `add`/`subtract`/`shiftLeft` handle **carry, borrow, and sign** automatically. On raw limb arrays, `zS−z0−z2` can borrow across multiple limbs and `z₂B^{2k}+z₁B^k+z₀` can propagate carries. You cannot just add elements without normalizing.

If you temporarily keep **unnormalized limbs**, intermediate coefficients may exceed `B−1` or go negative before carries settle. A consistent carry-propagation rule is mandatory, especially for subtraction. One clean strategy is to make `add`/`subtract` **always return normalized limb arrays**, then shift and add them in order.

### Choosing B So Limb Products and Partial Sums Do Not Overflow

With `B=10⁴`, the product of two limbs is at most `(9999)²<10^8`; accumulating sums and carries in `long` provides huge headroom on normal sizes. Still, summing excessively many products into a single `int` before propagating carries **can overflow**. Never assume that because one limb product fits in `int`, a sum of hundreds or thousands of them also fits in `int`.

If choosing `B=2³²` with signed `int` limbs, unsigned 32×32 multiplication requires careful arithmetic; a signed `long` cannot represent all unsigned 32×32 products as **positive values**. Pick a smaller base B or use dedicated unsigned/high-part techniques.

### Limb-Array Pseudocode

~~~text
KARATSUBA_LIMBS(A, B):
    trim leading zeros
    if A or B is zero: return zero
    if min length is small: return SCHOOLBOOK(A, B)

    n = max(len(A), len(B))
    k = floor(n/2)

    A0 = lower k limbs of A
    A1 = remaining upper limbs of A
    B0 = lower k limbs of B
    B1 = remaining upper limbs of B

    Z0 = KARATSUBA_LIMBS(A0, B0)
    Z2 = KARATSUBA_LIMBS(A1, B1)
    ZS = KARATSUBA_LIMBS(ADD(A0,A1), ADD(B0,B1))

    CROSS = SUBTRACT(SUBTRACT(ZS,Z0),Z2)

    return ADD(
        ADD(SHIFT_LIMBS(Z2,2*k), SHIFT_LIMBS(CROSS,k)),
        Z0
    )
~~~

Here `SHIFT_LIMBS(X,k)` multiplies X by **B^k** by prepending k zero limbs at the **low end** of the little-endian array. That differs from `BigInteger.shiftLeft(k)` when base B is not 2.

**Why does this base case check `min length`?** When one operand has only a few limbs while the other is huge, schoolbook multiplication against the short operand is cheaper than decomposing the long one. This is an **implementation optimization** that preserves Karatsuba's algebraic identity; measure the optimal cutoff empirically. The Java reference in Section 11 uses max bit length and a zero check to keep invariants simpler.

## 15. Connection to Polynomials and Convolution

Representing an integer in base B is polynomial evaluation:

**`A(t)=a₀+a₁t+...+a_{n−1}t^{n−1}`**,  
**`X=A(B)`**.

Multiplying `X=A(B)` and `Y=C(B)` corresponds to:

**`X·Y=(A·C)(B)`**,

where the product polynomial's coefficients are the convolution of the digit arrays. Carry propagation then normalizes those unnormalized coefficients back into `[0,B−1]`.

Karatsuba itself can be viewed as **multiplying two degree-1 polynomials in M**:

**`(aM+b)(cM+d)`**.

We evaluate at three convenient points/combinations and recover the middle coefficient. This reduces the **bilinear rank (multiplication count)** from 4 to 3 and applies recursively to multi-digit coefficients.

### Is Karatsuba the Same as FFT?

**No.** Karatsuba is divide-and-conquer using a three-product identity over two halves. **FFT/NTT** computes convolution by transforming coefficients into point-values/frequency domain, multiplying pointwise, and transforming back. For polynomials or integers with huge limb counts, FFT/NTT-based methods achieve better asymptotic scaling than Karatsuba.

Karatsuba shines at **medium sizes** in many libraries because its formula is simple and carries much lower overhead than complex transforms. The exact crossover point is implementation-dependent.

### Conceptual Comparison with Toom–Cook

Toom–Cook splits each operand into **more than two parts**, treats them as polynomial coefficients, evaluates at multiple points, multiplies pointwise, and interpolates. For instance, Toom-3 achieves a lower asymptotic exponent than Karatsuba in the appropriate model, at the cost of more additions, subtractions, and interpolation overhead on small inputs.

Karatsuba is a **foundational special case of evaluation–interpolation thinking** in polynomial multiplication, though you should not conflate every Toom–Cook or FFT algorithm with "Karatsuba".

## 16. Comparing Large-Integer Multiplication Options

| Algorithm | Core idea | Typical stated complexity | When useful |
|---|---|---|---|
| Schoolbook digit-by-digit | Multiply all digit pairs | **O(n²)** | Small numbers, base cases, simple code |
| Karatsuba | Split in two, **3 sub-products** | **O(n^{log₂3})≈O(n^{1.585})** | Medium/large numbers where recursion pays off |
| Toom–Cook | Split into k parts and interpolate | Depends on k; better exponents than Karatsuba | Sizes above crossover threshold |
| FFT/NTT multiplication | Convolution in transform domain | Typically near **O(n log n)** in suitable models | Very long sequences, high-performance libraries |
| `BigInteger.multiply` | Standard library API, internally optimized | Depends on size/JDK/implementation | Real Java apps when custom implementation isn't required |

**Watch units in complexity bounds:** n is the length in **bits or limbs**, not the numeric value of the integer. If `x≈10^1000`, n in decimal digits is ~1001, not `10^1000`. Never write `O(x^{1.585})` when x denotes the numeric value.

Furthermore, **reading and printing** an n-digit number takes at least Ω(n) characters, and binary-to-decimal conversion adds its own practical cost. Always isolate parsing/formatting from core multiplication during benchmarks.

## 17. Memory, Recursion Depth, and `BigInteger` Allocation Overhead

### Depth and Result Size

Each split roughly halves operand bit length, so recursion depth along any branch is **O(log n)**. The product of two n-bit numbers can require up to **2n bits** to store exactly; never truncate results back to n bits and drop high bits.

In a recursive implementation storing `z0`, `z2`, `zSum`, and temporary `BigInteger`s, live memory along an active recursion path can remain linear in n under simple storage assumptions, alongside O(log n) stack frames. However, **total objects and buffers allocated across the full run** are substantially larger; Java garbage collection can make **actual peak heap usage** differ markedly from theoretical bounds.

**Do not treat the `BigInteger` version as RAM-optimal.** It is written for clarity so carries and borrows don't obscure the algorithm. Production bignum engines use flat limb arrays and preallocated scratch buffers to minimize allocations.

### Shift-Count Overflow

Although `BigInteger` handles huge integers, `shiftLeft(int n)` takes an **`int`**, and backing arrays must still fit in memory. For inputs so massive that `2*half` overflows `int` or exhausts RAM, this implementation **makes no guarantee**. Physical and API limits still apply even to "arbitrary-precision" types.

### Stack Overflow?

O(log n) depth is modest for practical input sizes, yet no recursive algorithm is immune to JVM stack limits. Production systems under strict constraints can convert to explicit stacks or enforce input/heap quotas. For learning-sized inputs of hundreds or thousands of bits, stack depth is rarely the bottleneck; allocation overhead and the base-case threshold matter much more.

### Untrusted Inputs

If a service accepts decimal strings millions of characters long from clients, enforce length caps and resource quotas. Never let an untrusted request spawn millions of intermediate `BigInteger` objects without CPU/heap limits. Input size is a system-protection parameter, not just a theoretical detail.

## 18. Common Mistakes When Implementing Karatsuba

1. **Computing four sub-products instead of three:** still multiplies correctly, but loses Karatsuba's asymptotic speedup.
2. **Setting `z₁ = (a+b)(c+d)`:** forgets to subtract `z0` and `z2`, double-counting high and low products.
3. **Mixing up `z0` with `ac` and `z2` with `bd` then shifting wrongly:** low×low belongs at `B^0` and high×high at `B^{2m}`.
4. **Splitting by `10^m` but recombining with bit shifts:** mismatched bases.
5. **Splitting by `2^k` but recombining via decimal string concatenation:** wrong positional weights.
6. **Shifting `z₂` by `k` instead of `2k`:** the high-part product needs `B^{2k}`.
7. **Dropping carries from `z0` assuming the low half stays k digits wide:** `z0` can reach 2k digits.
8. **Assuming `a+b` always fits in `n/2` digits:** sums can carry an extra digit or bit.
9. **Handling only even lengths:** odd n still works cleanly using floor/ceil splits.
10. **Non-shrinking recursion:** can hang or throw `StackOverflowError`, especially if the threshold is set too low.
11. **Missing base case:** Karatsuba recurses infinitely on small integers.
12. **Using `long` in the base case for 64-bit operands:** products overflow `long`, failing even though the rest uses `BigInteger`.
13. **Confusing 30 bits with 30 decimal digits:** completely different magnitudes.
14. **Assuming 0 has non-trivial bit length:** `BigInteger.ZERO.bitLength()==0`.
15. **Skipping early zero checks:** spawns pointless zero-multiplication subtrees on unbalanced inputs.
16. **Applying bitmasks directly to negative numbers:** two's-complement representation violates non-negative limb assumptions.
17. **Calling `Math.abs(Long.MIN_VALUE)` on signed `long` inputs:** overflows and stays negative.
18. **Forgetting the minus sign when operand signs differ:** product should be negative.
19. **Forgetting two negatives make a positive:** product should be positive.
20. **Letting `null` slip into the recursive helper:** causes confusing `NullPointerException`s instead of clear contract checks.
21. **Confusing `BigInteger.shiftLeft(k)` with multiplying by `10^k`:** it multiplies by `2^k`.
22. **Assuming `BigInteger` addition/subtraction is O(1) on n-bit numbers:** they traverse words, scaling with n.
23. **Writing `T(n)=3T(n/2)` without the O(n) combine step:** omits real linear work even though the exponent stays the same.
24. **Thinking halving implies O(log n) total time:** there are three recursive branches per node.
25. **Claiming Karatsuba is always faster than schoolbook:** overhead dominates at small n.
26. **Never benchmarking the crossover threshold:** an arbitrary threshold can hurt performance.
27. **Benchmarking Karatsuba against `BigInteger.multiply` without JVM warm-up:** JIT measurements will be unreliable.
28. **Including `toString`/`println` inside timed loops:** measures formatting instead of multiplication.
29. **Allocating fresh `BigInteger`s per digit and copying strings at every node:** adds massive overhead.
30. **Forgetting to trim leading zero limbs in array representations:** spawns zero subtrees and miscomputes lengths.
31. **Slicing string representations without checking the sign:** `'-'` is not a digit.
32. **Using `double`/`Math.pow` for large powers of 10:** loses precision.
33. **Accumulating digit products in `int[]` without bounding additions:** intermediates can overflow before carry propagation.
34. **Mishandling borrows in manual `zS−z0−z2` on arrays:** produces invalid negative limbs.
35. **Using too narrow a type for limb products:** single limb products can overflow.
36. **Confusing little-endian vs. big-endian limb shifts:** prepends zeros at the wrong end.
37. **Comparing two implementations using the same buggy formula:** pair with schoolbook and independent library oracles.
38. **Testing only numbers below the threshold:** Karatsuba recursion never executes, leaving `zS`/`cross` untested.
39. **Testing only even bit lengths:** misses odd-n and asymmetric high/low bugs.
40. **Testing only positive numbers:** misses sign bugs.
41. **Testing numbers full of 9s without checking carries:** masks carry bugs on other inputs.
42. **Printing every random test result:** creates massive I/O slowdown.
43. **Assuming the product fits in n bits:** risks truncation in fixed-size arrays instead of allowing `2n` bits.
44. **Confusing polynomial convolution with carry-free addition:** integer products require base carry normalization.
45. **Using `BigInteger.multiply` inside Karatsuba itself instead of just the oracle:** defeats implementing the algorithm.
46. **Claiming O(n^{1.585}) for the whole pipeline including decimal parsing/formatting:** core multiplication and string conversion have different costs.
47. **Using Karatsuba on ordinary 64-bit numbers unnecessarily:** `Math.multiplyExact` or direct `BigInteger` is simpler.
48. **Expecting Karatsuba to solve every large modular multiplication:** often direct modular algorithms are better than multiplying in full and reducing afterward.
49. **Failing to cap input sizes in services:** exposes CPU/heap denial-of-service.
50. **Skipping heavily unbalanced test lengths:** misses bugs when the shorter operand's high half is 0.

## 19. Applied Exercises

**Exercise 1 — Trace the three products.** For X=2468 and Y=1357, split with M=100, compute `z0`, `z2`, `zS`, `cross`, and recombine. Compare against column multiplication without multiplying `X·Y` directly as the main method.

**Exercise 2 — Change of base.** Write Karatsuba's formula when splitting at `M=2^16`. Pick an odd-bit-length example, show its high/low parts, and explain why `shiftLeft(16)` multiplies by M rather than `10^16`.

**Exercise 3 — Threshold experiment.** Test `BASE_CASE_BITS` at 15, 20, 25, and 30 across 64..4096-bit inputs, verify results against `BigInteger.multiply`, and measure median runtimes. Do not raise it to 64 without changing base-case `long` multiplication.

**Exercise 4 — Negative inputs.** Verify `−1×−1`, `−12345×6789`, `0×huge`, and `huge×−1`. Write out the proof that stripping signs before recursion and reapplying the sign afterward is sufficient.

**Exercise 5 — Call counters.** Add counters for recursive calls and base-case multiplications. Compare leaf growth against `n^{log₂3}` at `n=2^k` (stopping above 1). Explain why call counts aren't uniquely determined by n alone when some sub-parts evaluate to 0.

**Exercise 6 — Build a `B=10⁴` BigInt.** Implement decimal parsing into little-endian limbs, `add`/`subtract`/`shiftLimbs`, and schoolbook multiplication; then swap in Karatsuba for large inputs. Cross-check against `BigInteger.multiply` on thousands of random pairs.

**Exercise 7 — All-nines identity.** For `X=10^k−1`, `Y=10^k−1`, prove:

**`XY=10^{2k}−2·10^k+1`**.

Use this formula as a multiplication-free oracle to test `k=1..1000`.

**Exercise 8 — Karatsuba for polynomials.** Given `A(t)=a0+a1t` and `B(t)=b0+b1t`, compute the three coefficient products `a0b0`, `a1b1`, and `(a0+a1)(b0+b1)`, and deduce the `t^1` coefficient. Generalize to splitting polynomial arrays in half.

**Exercise 9 — Unbalanced threshold comparison.** Generate a 4096-bit number and a 16-bit number. Benchmark the default recursive multiplier against an O(n) big-by-small-limb multiplier. Explain why `O(n^{1.585})` does not automatically win on skewed shapes.

**Exercise 10 — Domain-based selection.** One app multiplies two `long`s, another multiplies one pair of 10,000-digit numbers, and a third multiplies 1,000 pairs of 100,000-digit numbers. Recommend `long`+overflow checks, `BigInteger.multiply`, or specialized fast multiplication, along with verification and benchmarking criteria.

## 20. Pre-Submission Checklist

- Are inputs clearly defined as signed integers, non-negative integers, or digit strings/arrays?
- Is `n` stated to be the **bit/limb length**, not the numeric value?
- Is the base case small enough to avoid overflow during direct multiplication?
- Does zero input return 0 immediately?
- Are negative inputs stripped via `abs` before bit masking, with the sign reapplied afterward?
- When n is odd, does the high/low split preserve `x=xHigh·2^k+xLow`?
- Is the shift factor `M=2^k` matched properly with `shiftLeft`?
- Are `z0=low×low` and `z2=high×high` assigned consistently?
- Is **`zS=(high+low)(high+low)`** computed via the third recursive call?
- Are both `z0` and `z2` subtracted to obtain `cross=zS−z0−z2`?
- Are terms recombined at the right weights in **`z2·M²+cross·M+z0`**?
- Are carries and borrows handled cleanly in custom limb-array implementations?
- Is the `zS` subproblem guaranteed smaller than the parent whenever `n>threshold`?
- Have you derived `T(n)=3T(n/2+O(1))+O(n)` and concluded `O(n^{log₂3})`?
- Have you accounted for allocation, shifting, and addition overhead in practical performance?
- Did you benchmark before claiming Karatsuba beats schoolbook?
- Is `BigInteger.multiply` isolated strictly to the **oracle**, never replacing the algorithm's three recursive calls?
- Have you cross-checked against at least one independent algorithm like schoolbook?
- Have you tested negative numbers, 0, 1, all-ones, near powers of 2, odd bit lengths, and heavily skewed lengths?
- Does the output accommodate up to **2n bits** without truncating high digits?
- For production services, are input length caps and heap/CPU limits enforced?
- For modular or polynomial variants, are the exact operation and base clearly specified?

**Conclusion:** Karatsuba turns large-integer multiplication into **three half-sized multiplications** via the identity:

**`(aM+b)(cM+d)=acM²+[(a+b)(c+d)−ac−bd]M+bd`**.

Compared to the four natural products of direct expansion, three products yield **O(n^{log₂3})≈O(n^{1.585})** instead of O(n²). The algorithm works for signed integers by separating magnitudes and restoring the sign, handles odd lengths by splitting and recombining in the same base, and relies on an overflow-safe base case. It is a classic demonstration of **reducing multiplications through an algebraic identity**, connecting directly to polynomial multiplication and convolution. In real applications, validate against independent multipliers, benchmark at realistic sizes, and prefer the optimized `BigInteger.multiply` library routine unless a custom implementation is required.
