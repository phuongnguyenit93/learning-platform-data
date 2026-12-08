# Modular Multiplication and Exponentiation with Overflow Control

In **Number-Theoretic Algorithms** under Computer Science Algorithms, **modular multiplication** and **modular exponentiation** are foundational operations. We need the remainder of the product `a·b` or power `a^e` modulo a positive integer `m`. These operations appear in modular combinatorics, matrix arithmetic, big-number algorithms, cryptography, arithmetic hashing, and many other areas.

The challenge is **intermediate overflow**: even though the final result always lies in `[0,m−1]`, the product `a·b` can exceed Java's `long` range **before the remainder operation executes**. Writing `(a*b)%m` does not perform multiplication on unbounded integers. Similarly, in fast exponentiation, computing `base*base` in `long` before taking `%m` can corrupt an intermediate value even though the algorithm on paper is completely sound.

This lesson, **“Modular Multiplication and Exponentiation with Overflow Control”**, builds a pipeline that stays safe even when `modulus` reaches **`Long.MAX_VALUE`** and `a,b` take values as extreme as **`Long.MIN_VALUE`**. The steps are: normalizing negative remainders, **overflow-safe modular addition**, **bitwise multiplication via double-and-add**, and **binary exponentiation by repeated squaring**. It includes invariant proofs, execution traces, time analysis, boundary cases, and a Java 17+ program verified against an independent `BigInteger` oracle.

## 1. Problem Statement and Data Contract

In this lesson, `a,b` are integers that may be negative, `m` is a **positive** modulus, and `e` is a **nonnegative** exponent. Two operations:

~~~text
multiply(a,b,m) = canonical remainder of a*b modulo m.
power(a,e,m)    = canonical remainder of a^e modulo m.
~~~

The result is always the nonnegative representative in **`[0,m−1]`**. This convention matters for negative operands because Java's `%` operator does not automatically return a nonnegative remainder.

~~~text
long range:
Long.MIN_VALUE = -9223372036854775808.
Long.MAX_VALUE =  9223372036854775807.

a,b may be any signed long.
1 <= m <= Long.MAX_VALUE.
0 <= e <= Long.MAX_VALUE.
~~~

If `modulus≤0` or `exponent<0`, the program throws **`IllegalArgumentException`**. When `m=1`, every modular result is `0`. When `e=0`, this lesson adopts the convention `a^0=1`, including `a=0`; the returned value is then `1 mod m`. These cases are checked explicitly rather than left to accidental behavior.

## 2. What Is Congruence?

We write `a≡b(mod m)` when `m` divides `a−b`. For `m>0`, every integer has a unique representative `r` in `[0,m−1]` within its congruence class.

Basic identities:

~~~text
(a+b) mod m
 = ((a mod m)+(b mod m)) mod m.

(a*b) mod m
 = ((a mod m)*(b mod m)) mod m.

a^e mod m
 = ((a mod m)^e) mod m, for e>=0.
~~~

These transformations hold in **exact mathematical integer arithmetic** of unbounded width. On Java `long`, however, every intermediate addition or multiplication must fit in range. Reducing `a,b` modulo `m` first only guarantees `x,y<m`; the product `x*y` can still be roughly `m²`. Thus **congruence properties alone do not prevent overflow**.

## 3. Java `%` with Negative Numbers and `Math.floorMod`

Java's `%` operator returns a remainder carrying the sign of the dividend. For example:

~~~text
-2 % 7 == -2.
-9 % 7 == -2.

Math.floorMod(-2,7) == 5.
Math.floorMod(-9,7) == 5.
~~~

In modular arithmetic, `−2≡5(mod 7)`, so the canonical value is `5`. You can normalize manually when `m>0`:

~~~text
r = a % m.
if (r < 0):
    r += m.
~~~

If `r` is negative, then `−m<r<0`, so `r+m` lies in `(0,m)`, which is safe for a positive `long` `m`. **`Math.floorMod(a,m)`** expresses this convention directly, so the program uses it after checking `m>0`.

**The `Long.MIN_VALUE` trap:** `Math.abs(Long.MIN_VALUE)` still returns a negative value because its mathematical absolute value `9223372036854775808` does not fit in `long`. Therefore never use `Math.abs` to normalize negative `a/b` before scanning bits or taking remainders.

## 4. Overflow Counterexample: A Wrong Result That Is Still Positive

Choose:

~~~text
m = Long.MAX_VALUE = 9223372036854775807.
a = b = m-1 = 9223372036854775806.
~~~

Since `a≡−1(mod m)`:

~~~text
a*b ≡ (-1)*(-1) ≡ 1 (mod m).
Canonical answer = 1.
~~~

However, multiplying `a*b` in Java `long` **overflows**, producing `long` value **`4`**, and `4%m` remains `4`. This is dangerous: the wrong answer is nonnegative, smaller than `m`, and easily mistaken for valid.

~~~java
long m = Long.MAX_VALUE;
long near = m - 1;
long raw = near * near;  // 4 due to overflow.
long wrong = raw % m;    // 4 (wrong).
~~~

The full program below clearly prints **Near-long-max naive remainder: 4** alongside **Near-long-max safe product: 1**. Taking `%m` at the end cannot recover information already lost to overflow.

## 5. Why Reducing Modulo Before Multiplying Still Fails

Even when `x=a mod m` and `y=b mod m`, both values can be up to `m−1`. Writing either:

~~~text
(a*b)%m
((a%m)*(b%m))%m
~~~

still risks overflow in the multiplication. Direct multiplication is only valid when you prove `x*y≤Long.MAX_VALUE`. For normalized nonnegative `x,y`, a sufficient check is `y=0` or `x≤Long.MAX_VALUE/y`, **tested before multiplying**.

When `m` is near `Long.MAX_VALUE`, no safe direct-product bound holds for arbitrary operands. We will build multiplication from **bit shifts and modular addition**. Yet `x+y` itself can exceed `Long.MAX_VALUE`, so we must solve **modular addition** first.

## 6. Adding Two Normalized Remainders Without Overflow

Assume:

~~~text
m>0.
0<=x<m.
0<=y<m.
~~~

We want `(x+y) mod m` without computing `x+y` when the sum could overflow. Formula:

~~~text
addNormalized(x,y,m):
    if x >= m-y:
        return x-(m-y).
    else:
        return x+y.
~~~

**Safety proof:** since `0≤y<m`, `m−y` lies in `[1,m]` and never overflows. If `x≥m−y`, we know `x+y≥m`; instead of adding and subtracting `m`, we compute `x−(m−y)=x+y−m`, which does not overflow and stays in `[0,m)`. If `x<m−y`, then `x+y<m≤Long.MAX_VALUE`, so direct addition fits in `long`.

**Extreme example:** `m=Long.MAX_VALUE, x=y=m−1`. Here `m−y=1`, so `addNormalized=(m−1)−1=m−2`, matching `−1−1≡−2(mod m)`. For `y=0`, `x≥m` is false and the result is `x`; for `m=1`, `x=y=0`, giving `0`.

This helper assumes `x,y` are **already in canonical range**. In the code it is `private`; a `public` version would need to normalize or validate inputs.

## 7. Modular Multiplication via Double-and-Add

Every nonnegative integer `b` has a binary representation. For example, `13=(1101)₂=8+4+1`. Thus `a·13=a·8+a·4+a`, and we can generate multiples `a,2a,4a,8a` by **doubling with addition**, avoiding direct multiplication.

~~~text
multiply(a,b,m):
    x = normalize(a,m).
    bits = normalize(b,m).
    result = 0.

    while bits>0:
        if lowest bit of bits is 1:
            result = addNormalized(result,x,m).

        bits = bits >>> 1.
        if bits>0:
            x = addNormalized(x,x,m).

    return result.
~~~

Reducing `b` modulo `m` before scanning bits is valid because `a*b≡a*(b mod m)(mod m)`. After normalization, `bits` is nonnegative, and an unsigned right shift discards the processed lowest bit. Every addition and doubling goes through `addNormalized`, so **no large product is ever formed**.

If normalized `b` is `0`, the loop runs zero times and returns `0`. If `modulus=1`, both `x` and `bits` are `0`, so the answer is also `0`.

## 8. Trace of Multiplying `11·9` Modulo `13`

Exact integer product `11·9=99`, `99 mod 13=8`. Bitwise trace:

~~~text
x=11, bits=9=(1001)₂, result=0.
~~~

| Iter | `bits` | Lowest bit | `x` | `result` after step | `x` after doubling |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 9 | 1 | 11 | 11 | 9 |
| 2 | 4 | 0 | 9 | 11 | 5 |
| 3 | 2 | 0 | 5 | 11 | 10 |
| 4 | 1 | 1 | 10 | 8 | Not needed |

Doublings:

~~~text
11+11=22 ≡ 9 (mod13).
9+9=18 ≡ 5 (mod13).
5+5=10 (mod13).
final result = 11+10=21 ≡ 8.
~~~

Each step uses conditional subtraction/addition to prevent overflow. The logic is unchanged even if `x` is near `Long.MAX_VALUE`; it still operates strictly on safe remainders.

## 9. Invariant Proof for Modular Multiplication

Let `a0=normalize(a,m)`, `b0=normalize(b,m)`. At the start of each iteration, maintain:

~~~text
result + x*bits ≡ a0*b0 (mod m).
~~~

**Initialization:** `result=0, x=a0, bits=b0`, so it holds.

**Even `bits`:** `bits=2q`. Set `bits←q` and `x←2x(mod m)`. The new sum `result+(2x)q` is congruent to the old sum `result+x(2q)`.

**Odd `bits`:** `bits=2q+1`. Add `x` to `result`; set `bits←q`, `x←2x`. The new sum `(result+x)+(2x)q` is congruent to `result+x(2q+1)`.

All additions and doublings in the proof are performed modulo `m` via `addNormalized` in the implementation. Thus the congruence invariant is preserved while every variable stays in `[0,m)`.

**Termination:** `bits=0`, yielding `result≡a0*b0≡a*b(mod m)`. Since `result` is the unique canonical representative, it is exact. `bits` decreases by at least half each iteration, so the algorithm finishes in `O(log m)` steps using `O(1)` auxiliary space. For positive `b0` in `long`, there are at most 63 bits.

## 10. Normalizing Negatives and `Long.MIN_VALUE`

When `b` is negative, do not negate `b=−b` and fix the sign at the end: for `b=Long.MIN_VALUE`, negation itself overflows. The approach in this lesson is:

~~~text
x    = Math.floorMod(a,m).
bits = Math.floorMod(b,m).
~~~

Then both `x` and `bits` lie in `[0,m)`, allowing standard bit shifting.

With `m=1,000,000,007`:

~~~text
-2 ≡ 1000000005 (mod m).
(-2)*3 ≡ -6 ≡ 1000000001 (mod m).
(-2)^5 ≡ -32 ≡ 999999975 (mod m).
~~~

With `m=Long.MAX_VALUE`:

~~~text
Long.MIN_VALUE ≡ -1 (mod m).
Long.MIN_VALUE * (-1) ≡ 1 (mod m).
~~~

The Java code includes these calculations in `main` and checks against `BigInteger` in the test suite. Every modulus from `1` to `Long.MAX_VALUE` is accepted; the modulus does not need to be prime.

## 11. Modular Exponentiation via Repeated Squaring

The naive approach computes `a^e mod m` via `e` multiplications: it is correct if each modular multiplication is safe, but takes `O(e log m)` time, far too slow when `e` reaches `10^18`.

We use:

~~~text
a^(2q) = (a²)^q.
a^(2q+1) = a*(a²)^q.
~~~

Scan each bit of `e`, squaring the base every iteration and multiplying into the result whenever the lowest bit is `1`.

~~~text
power(a,e,m):
    require m>0 and e>=0.

    base=normalize(a,m).
    result=1 mod m.
    bits=e.

    while bits>0:
        if bits is odd:
            result=multiply(result,base,m).

        bits = bits >>> 1.
        if bits>0:
            base=multiply(base,base,m).

    return result.
~~~

**Important:** you must call the **safe** `multiply` for both multiplications. Squaring directly via `base*base%m` reintroduces the overflow hazard.

## 12. Exponentiation Trace for `7^13` Modulo `23`

We know `13=(1101)₂=8+4+1`:

~~~text
7² mod23 = 49 mod23 = 3.
7⁴ mod23 = 3² mod23 = 9.
7⁸ mod23 = 9² mod23 = 12.
~~~

| Iter | `bits` | Lowest bit | `base` | `result` after step |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 13 | 1 | 7 | 7 |
| 2 | 6 | 0 | 3 | 7 |
| 3 | 3 | 1 | 9 | 17 |
| 4 | 1 | 1 | 12 | 20 |

In iteration 3, `7·9=63≡17(mod 23)`; in the final iteration, `17·12=204≡20(mod 23)`. Thus **`7^13 mod 23=20`**.

The advantage of this method is never forming the integer `7^13` before taking modulo. If `m` is replaced by a number close to `Long.MAX_VALUE`, the exact same method works with safe multiplication.

## 13. Invariant Proof for Binary Exponentiation

Let `base0=normalize(a,m)` and `exp0` be the initial exponent. Invariant at the start of each iteration:

~~~text
result * base^bits ≡ base0^exp0 (mod m).
~~~

**Initialization:** `result=1 mod m, base=base0, bits=exp0`, so it holds.

**If `bits` is even:** `bits=2q`. Keep `result` unchanged; set `bits←q, base←base²`. We have `result*(base²)^q=result*base^(2q)`, preserving congruence.

**If `bits` is odd:** `bits=2q+1`. Set `result←result*base, bits←q, base←base²`. We have `(result*base)*(base²)^q=result*base^(2q+1)`, preserving congruence.

Every multiplication in the actual program goes through safe modular `multiply`, so values stay congruent and within `[0,m)`. When `bits=0`, the invariant gives `result≡base0^exp0(mod m)`, so `result` is exact. There are `O(log(e+1))` iterations, each making at most two `O(log m)` multiplication calls, giving total time **`O(log(e+1)·log(m+1))`** and `O(1)` auxiliary space.

## 14. Modulus 1, Exponent 0, and `0^0`

Boundary cases:

| Input | Output / behavior |
| --- | --- |
| `multiply(a,b,1)` | `0` |
| `power(a,e,1)` with `e≥0` | `0` |
| `power(a,0,m)`, `m>1` | `1` |
| `power(0,0,m)`, `m>1` | `1` by lesson convention |
| `power(0,e,m)`, `e>0` | `0` |
| `multiply(a,0,m)` | `0` |
| `multiply(0,b,m)` | `0` |
| `power(a,-1,m)` | Invalid input error |
| `multiply(a,b,0)` | Invalid input error |
| `power(a,e,-7)` | Invalid input error |

Exponent `0` represents the empty product, so the initial `result` in `power` must be **`1 mod m`**. When `m=1`, `1 mod 1=0`; hence the code uses **`1L % modulus`** rather than returning raw `1`.

The expression `0^0` is interpreted differently depending on context; in arithmetic libraries and many combinatorics problems, the convention `0^0=1` aligns with the empty product. This lesson states this convention explicitly rather than claiming it is the only mathematical meaning.

## 15. Overflow Bounds and `Math.multiplyExact`

`Math.multiplyExact` detects `long` multiplication overflow by throwing `ArithmeticException`. It does not compute the correct remainder when the product exceeds `long`.

If a fast path is desired, you can normalize `x,y≥0` and check:

~~~text
If y==0 or x<=Long.MAX_VALUE/y:
    compute (x*y)%m directly.
Else:
    use double-and-add.
~~~

The check must happen **before multiplying**. You cannot multiply first and use `Math.abs` or the sign of the result to detect overflow, because overflow can yield a positive value, as in `raw=4`.

The demo code favors a unified double-and-add path so there is a single clear proof and test path.

## 16. `BigInteger` as a Safe Alternative

When an application does not require the core algorithm to stick to primitive `long`, Java's `BigInteger` is a reliable choice:

~~~java
BigInteger m = BigInteger.valueOf(modulus);

BigInteger product = BigInteger.valueOf(a).mod(m)
    .multiply(BigInteger.valueOf(b).mod(m))
    .mod(m);

BigInteger power = BigInteger.valueOf(a).mod(m)
    .modPow(BigInteger.valueOf(exponent), m);
~~~

With `modulus>0, exponent≥0`, the values above are canonical remainders. `BigInteger` performs exact multiplication whose precision grows with the data, never overflowing `long`. `BigInteger.modPow` computes modular powers efficiently without materializing a huge `a^e`.

In the practice program, **`oracleMultiply`** and **`oraclePower`** use `BigInteger` to verify **two separate `long` algorithms**. This cross-checks two independent mechanisms, preventing a bug in double-and-add from repeating on both sides of a comparison.

## 17. Negative Exponents and Modular Inverses

This API does not accept `e<0`. To define `a^(−e) mod m`, we need the modular inverse of `a` modulo `m`, which exists when:

~~~text
gcd(a,m) = 1.
~~~

For example, `3` has inverse `4` modulo `11` because `3·4=12≡1(mod 11)`. Conversely, `2` has no inverse modulo `4`. Dividing modulo `m` without checking existence produces meaningless results.

An extended API can compute the inverse using Extended Euclid or `BigInteger.modInverse`, then exponentiate with a positive exponent. For `exponent=Long.MIN_VALUE`, `−exponent` also overflows `long`; a wider representation or `BigInteger` is needed. Therefore the code in this lesson **rejects all negative exponents** to keep the contract consistent.

## 18. Complexity and Method Selection

| Method | Time | Space |
| --- | --- | --- |
| Normalization via `Math.floorMod` | `O(1)` word RAM | `O(1)` |
| `addNormalized` | `O(1)` | `O(1)` |
| `multiply` via double-and-add | `O(log m)` | `O(1)` |
| `power` via `multiply` and repeated squaring | `O(log(e+1)·log(m+1))` | `O(1)` |
| `power` via `e` sequential multiplications | `O(e·log m)` | `O(1)` |

With `long`, positive bit width is at most `63`, so the iteration count of each call is bounded. When analyzing across value ranges or moving to variable-width integers, `O(log m)` and `O(log e·log m)` more accurately express how cost scales with input size.

If a task requires millions of multiplications with the same modulus, consider a checked fast path, `BigInteger`, Montgomery, or Barrett reduction. Fast reduction methods have their own constraints and often require wide intermediate arithmetic, rather than dropping directly into a single operator. Double-and-add serves as a baseline that is easy to prove and exact across the entire `long` domain.

## 19. Complete Java 17+ Program with Oracle

Save the code below into **`SafeModularArithmetic.java`**. The two main study methods are:

- **`multiply(a,b,modulus)`**: normalizes `a,b`; multiplies bitwise using overflow-free `addNormalized`.
- **`power(base,exponent,modulus)`**: binary exponentiation; every squaring and multiplication goes through `multiply`.

Helper methods:

- **`normalize`** uses `Math.floorMod`.
- **`addNormalized`** adds two remainders by comparing `x≥m−y`.
- **`oracleMultiply/oraclePower`** compute using `BigInteger`.
- **`checkMultiply/checkPower`** compare against the oracle and assert range `[0,m)`.
- **`verify`** runs exhaustive small tests, seeded random tests, extreme `long` values, and invalid-input checks.

In `main`, a single direct **`near*near`** multiplication is included **solely as an intentional bad-overflow example**; it never appears inside the safe `multiply/power` core.

~~~java
import java.math.BigInteger;
import java.util.Random;

public final class SafeModularArithmetic {
    private SafeModularArithmetic() { }

    private static void checkModulus(long modulus) {
        if (modulus <= 0) {
            throw new IllegalArgumentException("modulus must be positive");
        }
    }

    public static long normalize(long value, long modulus) {
        checkModulus(modulus);
        return Math.floorMod(value, modulus);
    }

    private static long addNormalized(long x, long y, long modulus) {
        if (x >= modulus - y) {
            return x - (modulus - y);
        }
        return x + y;
    }

    public static long multiply(long a, long b, long modulus) {
        checkModulus(modulus);
        long x = normalize(a, modulus);
        long bits = normalize(b, modulus);
        long result = 0;
        while (bits > 0) {
            if ((bits & 1L) != 0L) {
                result = addNormalized(result, x, modulus);
            }
            bits >>>= 1;
            if (bits > 0) {
                x = addNormalized(x, x, modulus);
            }
        }
        return result;
    }

    public static long power(long base, long exponent, long modulus) {
        checkModulus(modulus);
        if (exponent < 0) {
            throw new IllegalArgumentException("negative exponent");
        }
        long x = normalize(base, modulus);
        long result = 1L % modulus;
        long bits = exponent;
        while (bits > 0) {
            if ((bits & 1L) != 0L) {
                result = multiply(result, x, modulus);
            }
            bits >>>= 1;
            if (bits > 0) {
                x = multiply(x, x, modulus);
            }
        }
        return result;
    }

    private static long oracleMultiply(long a, long b, long modulus) {
        BigInteger m = BigInteger.valueOf(modulus);
        return BigInteger.valueOf(a).mod(m)
                .multiply(BigInteger.valueOf(b).mod(m))
                .mod(m).longValueExact();
    }

    private static long oraclePower(long a, long exponent, long modulus) {
        BigInteger m = BigInteger.valueOf(modulus);
        return BigInteger.valueOf(a).mod(m)
                .modPow(BigInteger.valueOf(exponent), m)
                .longValueExact();
    }

    private static void checkMultiply(long a, long b, long modulus) {
        long actual = multiply(a, b, modulus);
        long expected = oracleMultiply(a, b, modulus);
        if (actual != expected || actual < 0 || actual >= modulus) {
            throw new AssertionError("multiply mismatch: a=" + a
                    + " b=" + b + " m=" + modulus
                    + " actual=" + actual + " expected=" + expected);
        }
    }

    private static void checkPower(long a, long exponent, long modulus) {
        long actual = power(a, exponent, modulus);
        long expected = oraclePower(a, exponent, modulus);
        if (actual != expected || actual < 0 || actual >= modulus) {
            throw new AssertionError("power mismatch: a=" + a
                    + " exponent=" + exponent + " m=" + modulus
                    + " actual=" + actual + " expected=" + expected);
        }
    }

    private static void expectInvalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException correct) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    public static void verify() {
        int exhaustiveMultiply = 0;
        int exhaustivePower = 0;
        for (long modulus = 1; modulus <= 25; modulus++) {
            for (long a = -20; a <= 20; a++) {
                for (long b = -20; b <= 20; b++) {
                    checkMultiply(a, b, modulus);
                    exhaustiveMultiply++;
                }
                for (long exponent = 0; exponent <= 32; exponent++) {
                    checkPower(a, exponent, modulus);
                    exhaustivePower++;
                }
            }
        }

        Random random = new Random(3952026L);
        int seeded = 0;
        for (int i = 0; i < 1800; i++) {
            long a = random.nextLong();
            long b = random.nextLong();
            long modulus = random.nextLong() & Long.MAX_VALUE;
            if (modulus == 0) modulus = 1;
            long exponent = random.nextLong() & Long.MAX_VALUE;
            checkMultiply(a, b, modulus);
            checkPower(a, exponent, modulus);
            seeded++;
        }

        long[] moduli = {1, 2, 3, 97, 1_000_000_007L,
                Long.MAX_VALUE - 1, Long.MAX_VALUE};
        long[] values = {Long.MIN_VALUE, Long.MIN_VALUE + 1,
                -Long.MAX_VALUE, -1, 0, 1, 2,
                Long.MAX_VALUE - 1, Long.MAX_VALUE};
        long[] exponents = {0, 1, 2, 3, 63, 64,
                1_000_000_000L, Long.MAX_VALUE};
        int boundaryMultiply = 0, boundaryPower = 0;
        for (long modulus : moduli) {
            for (long a : values) {
                for (long b : values) {
                    checkMultiply(a, b, modulus);
                    boundaryMultiply++;
                }
                for (long exponent : exponents) {
                    checkPower(a, exponent, modulus);
                    boundaryPower++;
                }
            }
        }

        expectInvalid(() -> normalize(7, 0));
        expectInvalid(() -> multiply(1, 2, -7));
        expectInvalid(() -> power(2, 4, 0));
        expectInvalid(() -> power(2, -1, 7));
        expectInvalid(() -> power(2, Long.MIN_VALUE, 7));

        System.out.println("Exhaustive products: "
                + exhaustiveMultiply + " PASS");
        System.out.println("Exhaustive powers: "
                + exhaustivePower + " PASS");
        System.out.println("Seeded product/power pairs: "
                + seeded + " PASS");
        System.out.println("Boundary products: "
                + boundaryMultiply + " PASS");
        System.out.println("Boundary powers: "
                + boundaryPower + " PASS");
        System.out.println("Invalid-input checks: PASS");
    }

    public static void main(String[] args) {
        long large = Long.MAX_VALUE;
        long near = large - 1;
        long raw = near * near;
        System.out.println("normalize(-2,7): " + normalize(-2, 7));
        System.out.println("(-2 * 3) mod 1000000007: "
                + multiply(-2, 3, 1_000_000_007L));
        System.out.println("(-2)^5 mod 1000000007: "
                + power(-2, 5, 1_000_000_007L));
        System.out.println("2^10 mod 1000000007: "
                + power(2, 10, 1_000_000_007L));
        System.out.println("Near-long-max raw multiply: " + raw);
        System.out.println("Near-long-max naive remainder: " + raw % large);
        System.out.println("Near-long-max safe product: "
                + multiply(near, near, large));
        System.out.println("Long.MIN_VALUE * (-1) mod Long.MAX_VALUE: "
                + multiply(Long.MIN_VALUE, -1, large));
        System.out.println("0^0 mod 7 by convention: " + power(0, 0, 7));
        System.out.println("a^0 mod 1: " + power(999, 0, 1));
        verify();
    }
~~~

Compile and run with JDK 17 or later:

~~~bash
javac SafeModularArithmetic.java
java SafeModularArithmetic
~~~

**Exact observed stdout:**

~~~text
normalize(-2,7): 5
(-2 * 3) mod 1000000007: 1000000001
(-2)^5 mod 1000000007: 999999975
2^10 mod 1000000007: 1024
Near-long-max raw multiply: 4
Near-long-max naive remainder: 4
Near-long-max safe product: 1
Long.MIN_VALUE * (-1) mod Long.MAX_VALUE: 1
0^0 mod 7 by convention: 1
a^0 mod 1: 0
Exhaustive products: 42025 PASS
Exhaustive powers: 33825 PASS
Seeded product/power pairs: 1800 PASS
Boundary products: 567 PASS
Boundary powers: 504 PASS
Invalid-input checks: PASS
~~~

The `naive remainder=4` line is **intentionally wrong** due to overflow, while `safe product=1` is the right answer. Every `PASS` line is printed after checking against `BigInteger`; any mismatch throws `AssertionError`.

## 20. Exhaustive Testing of 42,025 Multiplications

The code iterates over:

~~~text
m from 1 to 25: 25 moduli.
a from -20 to 20: 41 values.
b from -20 to 20: 41 values.

Total multiplications = 25*41*41 = 42025.
~~~

For each `(a,b,m)`, `expected` is computed exactly by `BigInteger` after normalization; `actual` is computed by the `long` `multiply` function. The test suite also asserts **`0≤actual<m`**.

Exhaustive testing covers `m=1`, negative numbers, `0`, opposite-sign pairs, and many cases where values equal or exceed `m`. It is especially effective at catching bit-scanning errors, negative remainders, modular addition branches, or bit-shift bugs. Small numbers do not overflow `long`, however; the random/boundary tests below target large values.

## 21. Exhaustive Testing of 33,825 Exponentiations

Keeping the same 25 moduli and 41 bases `a`, `exponent` runs from `0` to `32` (33 values):

~~~text
Total power calls = 25*41*33 = 33825.
~~~

The oracle uses `BigInteger.modPow` with nonnegative exponents. The test suite covers `e=0`, `a=0`, negative `a`, `m=1`, even/odd exponents, and bases congruent to `0`. It also verifies the result stays in `[0,m)`.

Because the `power` test does not rely on another `long` `multiply` function for its ground truth, even if both `multiply` and `power` shared an overflow bug, the `BigInteger` oracle can still catch it.

## 22. Random and 64-Bit Boundary Testing

With fixed seed **`Random(3952026L)`**, the program generates **1,800 cases**, each with `a,b` drawn from `random.nextLong()`, modulus `m` as a nonnegative `long` adjusted to be positive, and `exponent` as a nonnegative `long`. Each case checks one multiplication and one exponentiation against `BigInteger`.

The boundary suite uses:

~~~text
7 moduli:
1, 2, 3, 97, 1000000007,
Long.MAX_VALUE-1, Long.MAX_VALUE.

9 operands:
Long.MIN_VALUE, Long.MIN_VALUE+1,
-Long.MAX_VALUE, -1, 0, 1, 2,
Long.MAX_VALUE-1, Long.MAX_VALUE.

8 exponents:
0, 1, 2, 3, 63, 64,
1000000000, Long.MAX_VALUE.
~~~

This yields **`567=7·9·9`** boundary multiplications and **`504=7·9·8`** boundary exponentiations. These values proactively test potential overflows around `Long.MIN_VALUE` and `m` near `Long.MAX_VALUE`. Cases with modulus `0` or negative, or negative exponent, are also verified to be rejected per contract.

## 23. Common Pitfalls

1. **Writing `(a*b)%m`** on large numbers and thinking modulo prevents overflow.
2. **Normalizing first and still multiplying directly** without checking that the product fits in `long`.
3. **Using `(x+y)%m`** inside double-and-add, overflowing the addition.
4. **Computing `x+y` to compare against `m`** in the branch condition.
5. **Not ensuring `0≤x,y<m`** before calling `addNormalized`.
6. **Using `Math.abs(Long.MIN_VALUE)`** and getting a negative result.
7. **Negating `b=−b`** when `b=Long.MIN_VALUE`.
8. **Confusing Java `%` with the canonical nonnegative remainder**.
9. **Doubling `x*2` before taking modulo**, causing overflow.
10. **Forgetting to add `x` when the lowest bit of `bits` is `1`**.
11. **Shifting `bits` or doubling in the wrong order**, dropping terms.
12. **Using `base*base%m` inside `power`**, bypassing safe multiplication.
13. **Initializing `result=1` and forgetting `%m`**, failing on `m=1, e=0`.
14. **Leaving `0^0` unspecified** in the API.
15. **Passing `m=0` to `%` or `floorMod`**, triggering an uncontracted exception.
16. **Using `Math.pow(double)`** for exact large integer powers.
17. **Letting negative `exponent` enter the bit-scanning loop**, without a proof.
18. **Using modular division without checking `gcd` and inverse existence**.
19. **Assuming `m` is prime** when wanting to apply specialized theorems.
20. **Assuming overflow always yields a negative number**, whereas in `raw=4` it is positive yet wrong.
21. **Testing only small numbers**, skipping moduli near `Long.MAX_VALUE`.
22. **Testing only prime moduli**, skipping `m=1` and composites.
23. **Skipping an independent oracle** for arithmetic implementations.
24. **Analyzing `power` as only `O(log e)`**, forgetting each `multiply` takes `O(log m)`.
25. **Optimizing reduction before proving correctness**, easily introducing carry and sign bugs.

## 24. Practice Exercises

**Exercise 1 — Overflow counterexample:** set `m=Long.MAX_VALUE, a=b=m−1`. Prove the exact answer is `1` while direct `long` multiplication gives `raw=4`.

**Exercise 2 — Normalization:** compute `floorMod(−2,7)` and `floorMod(Long.MIN_VALUE,Long.MAX_VALUE)`. Compare with Java's `%` operator.

**Exercise 3 — Safe addition:** prove the `addNormalized` formula for `x≥m−y` and `x<m−y`; test `y=0`, `m=1`, `x=y=m−1`.

**Exercise 4 — Hand-trace multiplication:** build the double-and-add table for `11·9 mod 13` and verify the result `8`.

**Exercise 5 — Multiplication invariant:** explain why `result+x*bits≡a0*b0(mod m)` holds across every bit and why the algorithm terminates.

**Exercise 6 — Hand-trace power:** compute `7^13 mod 23` and verify `20` without forming the integer `7^13`.

**Exercise 7 — Power invariant:** prove `result*base^bits≡base0^exp0(mod m)` for both `0` and `1` lowest bits.

**Exercise 8 — `0^0` and modulus `1`:** determine `power(0,0,7)` and `power(0,0,1)` under the established conventions.

**Exercise 9 — Negative exponent:** find the inverse of `3` modulo `11`, and explain why `2` has no inverse modulo `4`.

**Exercise 10 — Oracle:** write a `BigInteger` program comparing all `a,b` in `[−20,20]`, `m` in `[1,25]`, `e` in `[0,32]`.

**Exercise 11 — Fast path:** check `x≤Long.MAX_VALUE/y` before multiplying directly, falling back to double-and-add otherwise. Re-run the boundary test suite.

**Exercise 12 — Modular matrices:** use `addNormalized` and `multiply` to multiply matrices with huge `long` entries, preventing overflow in both products and sums.

**Exercise 13 — Composite moduli:** test `m=8,9,10,12` and explain why multiplication/exponentiation remain valid without requiring a prime modulus.

**Exercise 14 — Faster methods:** study Montgomery reduction, stating its odd-modulus requirement, transformation invariant, and a `BigInteger` testing plan.

## 25. Applications in Larger Algorithms

**Accumulated products:** suppose you need the product of `n` numbers modulo `m`. Start with `result=1 mod m`, then replace every multiplication with `multiply(result,a[i],m)`. Every update stays safe; using direct multiplication then `%` means a single overflow corrupts the entire subsequent result.

**Fibonacci or matrix exponentiation:** each output entry is a sum of multiple products. Not only must modular multiplication be safe, **adding multiple modular products** also requires `addNormalized`; summing `long` values before taking `mod` still overflows. Applying this technique keeps the entire matrix within `[0,m)`.

**Modular combinatorics:** many formulas use factorials, products, or inverses. The multiplication/exponentiation in this lesson does not require a prime modulus; however, if a formula involves division, you must verify inverse existence or use a different algorithm suited to composite moduli.

**Cryptography and number theory:** when moduli are huge and operations are numerous, `BigInteger.modPow` or optimized reductions are usually faster. Even so, double-and-add is a solid learning step to understand why other implementations must carefully handle overflow, carries, and value domains.

## 26. Conclusion and Checklist

Before using modular multiplication or exponentiation on `long`, confirm:

- Modulus is **positive** and the `[0,m)` remainder convention is applied consistently.
- Negative operands and `Long.MIN_VALUE` are normalized **without using `Math.abs`**.
- No direct multiplication can exceed `Long.MAX_VALUE` before modulo.
- `addNormalized` only receives canonical remainders and never computes an unsafe sum first.
- Bitwise `multiply` uses `addNormalized` for **both addition and doubling**.
- `power` uses safe `multiply` for **both squaring and multiplying into `result`**.
- `exponent=0`, `modulus=1`, `base=0`, and negative exponents have well-defined behavior.
- Testing includes a `BigInteger` oracle, negative numbers, composite moduli, and near-64-bit boundary cases.

**Final takeaway:** *A small modular result does not mean intermediate computations are small*. Combining **overflow-safe modular addition → double-and-add → binary exponentiation** with congruence invariants yields an exact solution across the full `long` range; `BigInteger` testing catches cases where an overflowing calculation produces a number that looks completely normal.
