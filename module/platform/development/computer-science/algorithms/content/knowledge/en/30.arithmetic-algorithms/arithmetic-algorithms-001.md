# Euclid's Algorithm for Greatest Common Divisor

## 1. Problem and Definition

Given two integers `a` and `b`, the **greatest common divisor** (GCD) is the largest positive integer that divides both `a` and `b`, provided at least one of them is nonzero. The notation `d | a` means `a = d*k` for some integer `k`.

```text
Positive divisors of 48: 1, 2, 3, 4, 6, 8, 12, 16, 24, 48
Positive divisors of 18: 1, 2, 3, 6, 9, 18
Common divisors: 1, 2, 3, 6
gcd(48,18) = 6
```

Testing all divisors works for small numbers, but is too slow for large inputs. **Euclid's algorithm** uses division with remainder and solves the problem in very few iterations.

### 1.1. Signs and Zero

The returned GCD is **nonnegative**. Changing signs does not change positive divisors, so `gcd(a,b)=gcd(|a|,|b|)`. For example, `gcd(-54,24)=6`.

If `a` is nonzero: `gcd(a,0)=gcd(0,a)=|a|`. For example, `gcd(0,-54)=54`.

Specifically, `gcd(0,0)` is **undefined** under the mathematical definition of the greatest positive common divisor, because every positive integer divides `0`. Many programming libraries adopt the convention `gcd(0,0)=0` to make GCD folding convenient. **The code in this lesson uses that convention**, without claiming that `0` is the greatest positive divisor.

### 1.2. Coprime Numbers

Two numbers are called coprime when `gcd(a,b)=1`. For example, `gcd(8,15)=1` even though both `8` and `15` are composite. This condition is a relation between the two numbers, not a requirement that both be prime.

## 2. Euclid's Theorem from Division with Remainder

For nonnegative `a` and positive `b`, there exist a unique quotient `q` and remainder `r` such that `a=q*b+r` and `0<=r<b`.

```text
48 = 2 * 18 + 12
18 = 1 * 12 + 6
12 = 2 * 6  + 0
```

**Core theorem:** `gcd(a,b)=gcd(b,a%b)`, for `b>0` and `a,b` nonnegative.

### 2.1. Proof That the Set of Common Divisors Is Preserved

Let `r=a-q*b`. If `d` divides both `a` and `b`, `d` also divides the difference `a-q*b`, meaning `d` divides `r`. Conversely, if `d` divides both `b` and `r`, `d` divides the sum `q*b+r=a`. Therefore, the set of common divisors of `(a,b)` equals the set of common divisors of `(b,r)`; the two pairs have the same GCD.

This is the **invariant**: each iteration replaces the current pair with a smaller pair without changing the GCD.

### 2.2. Proof of Termination

When `b>0` and the inputs are nonnegative, `r=a%b` always satisfies `0<=r<b`. After the step `(a,b) -> (b,r)`, the second component strictly decreases within the nonnegative integers. No infinite strictly decreasing sequence of nonnegative integers exists, so the algorithm terminates at `b=0`; at that point, the GCD is `a`.

A complete correctness proof consists of: **the invariant preserving the GCD**, **termination**, and **returning the right value when `b=0`**.

## 3. Iterative Euclid's Algorithm

```text
gcdNonnegative(a,b):
    while b != 0:
        r = a % b
        a = b
        b = r
    return a
```

Trace of `gcd(48,18)`:

| Iter | a | b | r=a%b | New pair |
|---:|---:|---:|---:|---|
| 1 | 48 | 18 | 12 | (18,12) |
| 2 | 18 | 12 | 6 | (12,6) |
| 3 | 12 | 6 | 0 | (6,0) |

Returns `6`. If `a<b`, the algorithm automatically swaps their roles in the first iteration: `(18,48) -> (48,18)`. If `b=0` initially, zero iterations run and `a` is returned.

### 3.1. Do Not Update in the Wrong Order

```java
// Wrong: loses the old value of a before computing the remainder
a = b;
b = a % b;

// Right: preserve the old a during the modulo operation
long r = a % b;
a = b;
b = r;
```

And never evaluate `a%b` when `b` is `0`, because Java throws `ArithmeticException` on integer division/remainder by zero.

### 3.2. Recursive Form

```java
static long gcdRecursiveNonnegative(long a, long b) {
    if (b == 0) return a;
    return gcdRecursiveNonnegative(b, a % b);
}
```

This is a **non-standalone** snippet assuming `a,b` are nonnegative `long` values. The recursive form closely follows the mathematical formula but allocates an extra stack frame per step; the iterative form uses constant auxiliary memory.

## 4. Why Use Modulo Instead of Repeated Subtraction?

For `a>=b>0`, we also have `gcd(a,b)=gcd(a-b,b)`. However, repeatedly subtracting the smaller number from the larger one can be extremely slow. For instance, `a=1_000_000_000, b=1` would take nearly one billion subtractions, whereas `a%1=0` in the very first iteration.

The subtraction variant is also prone to infinite loops if one input is `0` without a special guard. Division with remainder collapses many subtractions into a single operation.

## 5. Complexity and Fibonacci Numbers

For positive `a,b` and `M=min(a,b)`, Euclid's algorithm performs **O(log M) divisions with remainder**. Intuition: for `a>=b`, if `r=a%b` is greater than `b/2`, then the next remainder `b-r` is less than `b/2`; if `r` is already at most `b/2`, halving occurs immediately. Thus, at most two steps reduce the second argument by at least half.

Inputs consisting of two consecutive Fibonacci numbers typically require many steps:

```text
gcd(13,8):
13 % 8 = 5
 8 % 5 = 3
 5 % 3 = 2
 3 % 2 = 1
 2 % 1 = 0
```

In the RAM model with fixed-width machine words, each remainder operation is `O(1)`, so time complexity is `O(log M)` and iterative auxiliary space is `O(1)`. With **`BigInteger`**, however, dividing multi-bit numbers is not `O(1)`; a logarithmic number of iterations does not mean total bit complexity is `O(log M)`. When `a=0` or `b=0`, the algorithm stops immediately or after one iteration, without `log(0)`.

## 6. Negative Numbers and the `Long.MIN_VALUE` Trap

Java `long` spans `[-2^63, 2^63-1]`. The minimum value `Long.MIN_VALUE=-9223372036854775808` has absolute value `9223372036854775808`, which **cannot be represented as a positive `long`**. Consequently, `Math.abs(Long.MIN_VALUE)` remains negative.

```java
long x = Long.MIN_VALUE;
long y = Math.abs(x); // y is still Long.MIN_VALUE!
```

In particular, `gcd(Long.MIN_VALUE,0) = 2^63`, a result that **actually exceeds `Long.MAX_VALUE`**. No `long gcd(long,long)` function can promise to always return the exact nonnegative GCD for every signed `long`.

Solutions: either **restrict inputs to nonnegative values**, or convert integers to `BigInteger` before calling `abs()`. The standalone program below provides two methods: `gcdLongNonnegative` accepts nonnegative `long`s; `gcd(BigInteger,BigInteger)` accepts signed values and handles the `Long.MIN_VALUE` boundary.

Java's `%` operator on negative numbers is a remainder that can be negative (e.g., `-7 % 3 == -1`). The decreasing proof above applies to two **nonnegative** numbers; the `BigInteger` implementation normalizes signs before the Euclidean loop.

## 7. Multi-Argument GCD, LCM, and Fraction Reduction

### 7.1. GCD of an Array

GCD is associative: `gcd(gcd(a,b),c)=gcd(a,gcd(b,c))`. Since `gcd(0,x)=|x|`, we can fold starting from `g=0`:

```text
Sequence: [0,18,-24,30]
g=0
g=gcd(0,0)=0
g=gcd(0,18)=18
g=gcd(18,-24)=6
g=gcd(6,30)=6
```

The GCD of the entire sequence is `6`. For an empty array, the program returns `0` by fold convention. Associativity also enables building a **GCD segment tree** for range queries.

### 7.2. LCM

When at least one number is nonzero: `gcd(a,b) * lcm(a,b) = |a*b|`. By convention, `lcm(a,0)=0`, including `lcm(0,0)=0`.

To reduce overflow risk, compute `(|a| / gcd(a,b)) * |b|` after checking that `a` and `b` are nonzero, rather than multiplying `a*b` before dividing. Even the final multiplication can still overflow `long`: when exact results are needed, use `BigInteger`.

For example, `gcd(21,6)=3`, `lcm(21,6)=42`, and `3*42=126=|21*6|`.

### 7.3. Fraction Reduction

For a fraction `p/q`, require `q != 0`, set `g=gcd(p,q)`, and reduce to `(p/g)/(q/g)`. For example, `-84/126=-2/3` since `g=42`. You can flip both numerator and denominator signs to keep the denominator positive. Never divide by `gcd(0,0)=0` to handle `0/0`; that fraction is invalid.

## 8. Extended Euclid and Bézout Coefficients

Extended Euclid additionally finds two coefficients `x,y` satisfying **`a*x + b*y = gcd(a,b)`**. For example, `240*(-9) + 46*47 = 2` and `(-54)*(-1) + 24*(-2) = 6`.

Let `A=|a|`, `B=|b|`. Maintain the invariants:

```text
oldR = A*oldS + B*oldT
r    = A*s    + B*t

Initialization:
oldR=A; r=B
oldS=1; s=0
oldT=0; t=1
```

With quotient `q=oldR/r`, compute **from old values**: `nextR=oldR-q*r`, `nextS=oldS-q*s`, `nextT=oldT-q*t`. Then shift `(oldR,r)=(r,nextR)`, `(oldS,s)=(s,nextS)`, `(oldT,t)=(t,nextT)`. Both invariants remain true because linear combinations are preserved.

When `r=0`, `oldR` is the GCD of `A,B`, and `oldS,oldT` are the coefficients. To return the identity for signed `a,b`, set `x=oldS*sign(a)`, `y=oldT*sign(b)`, with convention `sign(0)=0`.

For `(a,b)=(0,0)`, the sample returns `g=0, x=y=0`, satisfying `0=0`. Never overwrite `oldR` before computing `nextR`; otherwise, the Bézout coefficients can be wrong even if the GCD looks right.

## 9. Modular Inverse and Congruences

For modulus `m>1`, `x` is the **modular inverse** of `a` if `a*x ≡ 1 (mod m)`. Necessary and sufficient condition: **`gcd(a,m)=1`**.

If an inverse exists, then `a*x+m*y=1`, so every common divisor must divide `1`. If `gcd=1`, Bézout's identity gives `a*x+m*y=1`, and taking modulo `m` yields the inverse. Use `BigInteger`'s `x.mod(m)` to return a nonnegative result.

```text
inverse(3 mod 11) = 4       because 3*4 = 12 ≡ 1 (mod 11)
inverse(-3 mod 11) = 7      because -3*7 = -21 ≡ 1 (mod 11)
inverse(6 mod 9) = NONE     because gcd(6,9)=3
```

For the congruence `a*x ≡ b (mod m)`, `m>0`, let `d=gcd(a,m)`. The equation has integer solutions if and only if `d` divides `b`. For example, `6*x ≡ 8 (mod 14)` has `d=2`, equivalent to `3*x ≡ 4 (mod 7)`, yielding `x ≡ 6 (mod 7)`, corresponding to the two residue classes `6,13` modulo `14`.

Euclid's algorithm is an algorithm about **integer divisibility**: it does not automatically find all prime factors, does not apply directly to floating-point numbers with rounding error, and does not replace a general equation solver.


## 10. Complete Java 17+ Program

The program implements Euclid's algorithm, Extended Euclid, array GCD, LCM, and modular inverse; it tests GCD against **brute-force small divisor search** and **the standard library `BigInteger.gcd`**. Filename: `EuclidGcdDemo.java`.

```java
import java.math.BigInteger;
import java.util.Objects;
import java.util.Random;

public final class EuclidGcdDemo {
    private EuclidGcdDemo() {}

    private static final BigInteger ZERO = BigInteger.ZERO;
    private static final BigInteger ONE = BigInteger.ONE;

    private static BigInteger bi(long x) {
        return BigInteger.valueOf(x);
    }

    public static long gcdLongNonnegative(long a, long b) {
        if (a < 0 || b < 0) {
            throw new IllegalArgumentException(
                "expected nonnegative long arguments"
            );
        }
        while (b != 0) {
            long r = a % b;
            a = b;
            b = r;
        }
        return a;
    }

    public static BigInteger gcd(
            BigInteger a, BigInteger b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        a = a.abs();
        b = b.abs();
        while (b.signum() != 0) {
            BigInteger r = a.remainder(b);
            a = b;
            b = r;
        }
        return a;
    }

    public static BigInteger gcdOf(long... values) {
        Objects.requireNonNull(values, "values");
        BigInteger result = ZERO;
        for (long x : values) result = gcd(result, bi(x));
        return result;
    }

    public static BigInteger lcm(
            BigInteger a, BigInteger b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (a.signum() == 0 || b.signum() == 0) return ZERO;
        return a.abs().divide(gcd(a, b)).multiply(b.abs());
    }

    public record Bezout(
            BigInteger g, BigInteger x, BigInteger y) {}

    public static Bezout extended(
            BigInteger a, BigInteger b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        BigInteger oldR = a.abs(), r = b.abs();
        BigInteger oldS = ONE, s = ZERO;
        BigInteger oldT = ZERO, t = ONE;

        while (r.signum() != 0) {
            BigInteger q = oldR.divide(r);
            BigInteger nextR = oldR.subtract(q.multiply(r));
            BigInteger nextS = oldS.subtract(q.multiply(s));
            BigInteger nextT = oldT.subtract(q.multiply(t));

            oldR = r; r = nextR;
            oldS = s; s = nextS;
            oldT = t; t = nextT;
        }

        BigInteger x = oldS.multiply(bi(a.signum()));
        BigInteger y = oldT.multiply(bi(b.signum()));
        return new Bezout(oldR, x, y);
    }

    public static BigInteger inverse(
            BigInteger a, BigInteger modulus) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(modulus, "modulus");
        if (modulus.compareTo(ONE) <= 0) {
            throw new IllegalArgumentException(
                "modulus must be greater than 1"
            );
        }
        Bezout z = extended(a, modulus);
        if (!z.g().equals(ONE)) {
            throw new ArithmeticException(
                "inverse does not exist"
            );
        }
        return z.x().mod(modulus);
    }

    // Oracle by definition; only call with |a|,|b| <= 1000.
    private static int bruteGcdSmall(int a, int b) {
        int x = Math.abs(a), y = Math.abs(b);
        if (x == 0) return y;
        if (y == 0) return x;
        int answer = 1;
        for (int d = 1; d <= Math.min(x, y); d++) {
            if (x % d == 0 && y % d == 0) answer = d;
        }
        return answer;
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        System.out.println(
            "gcdLong(48,18)="
            + gcdLongNonnegative(48, 18)
        );
        System.out.println(
            "gcd(48,18)=" + gcd(bi(48), bi(18))
        );

        System.out.println("Trace(48,18):");
        BigInteger a = bi(48), b = bi(18);
        while (b.signum() != 0) {
            BigInteger[] qr = a.divideAndRemainder(b);
            System.out.println(
                "  " + a + " = " + qr[0]
                + " * " + b + " + " + qr[1]
            );
            a = b; b = qr[1];
        }

        System.out.println(
            "gcd(-54,24)=" + gcd(bi(-54), bi(24))
        );
        System.out.println(
            "gcd(0,-54)=" + gcd(ZERO, bi(-54))
        );
        System.out.println(
            "gcd(0,0)=" + gcd(ZERO, ZERO)
        );
        System.out.println(
            "gcd(Long.MIN_VALUE,0)="
            + gcd(bi(Long.MIN_VALUE), ZERO)
        );
        System.out.println(
            "gcdOf[0,18,-24,30]="
            + gcdOf(0, 18, -24, 30)
        );
        System.out.println(
            "lcm(21,6)=" + lcm(bi(21), bi(6))
        );
        System.out.println(
            "lcm(0,7)=" + lcm(ZERO, bi(7))
        );

        Bezout z1 = extended(bi(240), bi(46));
        System.out.println(
            "Bezout(240,46): g=" + z1.g()
            + " x=" + z1.x() + " y=" + z1.y()
            + " check=" + bi(240).multiply(z1.x())
                .add(bi(46).multiply(z1.y()))
        );

        Bezout z2 = extended(bi(-54), bi(24));
        System.out.println(
            "Bezout(-54,24): g=" + z2.g()
            + " x=" + z2.x() + " y=" + z2.y()
            + " check=" + bi(-54).multiply(z2.x())
                .add(bi(24).multiply(z2.y()))
        );

        Bezout z0 = extended(ZERO, ZERO);
        System.out.println(
            "Bezout(0,0): g=" + z0.g()
            + " x=" + z0.x() + " y=" + z0.y()
        );

        System.out.println(
            "inverse(3 mod 11)="
            + inverse(bi(3), bi(11))
        );
        System.out.println(
            "inverse(-3 mod 11)="
            + inverse(bi(-3), bi(11))
        );
        try {
            inverse(bi(6), bi(9));
            throw new AssertionError("inverse must not exist");
        } catch (ArithmeticException expected) {
            System.out.println("inverse(6 mod 9)=NONE");
        }

        boolean rejected = false;
        try {
            gcdLongNonnegative(-3, 6);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Negative long rejected=" + rejected);

        Random random = new Random(392L);
        int small = 0, signed = 0, big = 0;
        int bezout = 0, lcmTests = 0;

        for (int i = 0; i < 3_000; i++) {
            int x = random.nextInt(2001) - 1000;
            int y = random.nextInt(2001) - 1000;
            check(gcd(bi(x), bi(y)).equals(
                bi(bruteGcdSmall(x, y))),
                "small GCD trial=" + i
            );
            small++;
        }

        for (int i = 0; i < 2_500; i++) {
            BigInteger x = bi(random.nextLong());
            BigInteger y = bi(random.nextLong());
            check(gcd(x, y).equals(x.gcd(y)),
                "signed GCD trial=" + i
            );
            signed++;
        }

        for (int i = 0; i < 1_500; i++) {
            BigInteger x = new BigInteger(256, random);
            BigInteger y = new BigInteger(256, random);
            if (random.nextBoolean()) x = x.negate();
            if (random.nextBoolean()) y = y.negate();
            check(gcd(x, y).equals(x.gcd(y)),
                "256-bit GCD trial=" + i
            );
            big++;
        }

        for (int i = 0; i < 2_000; i++) {
            BigInteger x = bi(
                random.nextInt(200001) - 100000
            );
            BigInteger y = bi(
                random.nextInt(200001) - 100000
            );
            Bezout z = extended(x, y);
            check(x.multiply(z.x())
                .add(y.multiply(z.y())).equals(z.g()),
                "Bezout identity trial=" + i
            );
            check(z.g().equals(x.gcd(y)),
                "Bezout gcd trial=" + i
            );
            bezout++;
        }

        for (int i = 0; i < 2_000; i++) {
            BigInteger x = bi(
                random.nextInt(200001) - 100000
            );
            BigInteger y = bi(
                random.nextInt(200001) - 100000
            );
            BigInteger g = gcd(x, y);
            BigInteger lc = lcm(x, y);
            check(g.multiply(lc).equals(
                x.multiply(y).abs()),
                "GCD-LCM trial=" + i
            );
            check(lc.signum() >= 0,
                "negative LCM trial=" + i
            );
            lcmTests++;
        }

        System.out.println("Random small GCD: " + small);
        System.out.println("Random signed long: " + signed);
        System.out.println("Random 256-bit: " + big);
        System.out.println("Random Bezout: " + bezout);
        System.out.println("Random GCD-LCM: " + lcmTests);
    }
}
```

Save the code in a UTF-8 file named `EuclidGcdDemo.java` and run with JDK 17+:

```bash
javac -encoding UTF-8 EuclidGcdDemo.java
java EuclidGcdDemo
```

**Standard output:**

```text
gcdLong(48,18)=6
gcd(48,18)=6
Trace(48,18):
  48 = 2 * 18 + 12
  18 = 1 * 12 + 6
  12 = 2 * 6 + 0
gcd(-54,24)=6
gcd(0,-54)=54
gcd(0,0)=0
gcd(Long.MIN_VALUE,0)=9223372036854775808
gcdOf[0,18,-24,30]=6
lcm(21,6)=42
lcm(0,7)=0
Bezout(240,46): g=2 x=-9 y=47 check=2
Bezout(-54,24): g=6 x=-1 y=-2 check=6
Bezout(0,0): g=0 x=0 y=0
inverse(3 mod 11)=4
inverse(-3 mod 11)=7
inverse(6 mod 9)=NONE
Negative long rejected=true
Random small GCD: 3000
Random signed long: 2500
Random 256-bit: 1500
Random Bezout: 2000
Random GCD-LCM: 2000
```


## 11. Independent Testing and Program Correctness

**Oracle 1 — trial division of positive divisors:** for small inputs, test every divisor from `1` to `min(|a|,|b|)` and pick the largest common divisor. This is definition-based and does not use Euclid's recurrence, making it effective at catching pair-update bugs.

**Oracle 2 — library `BigInteger.gcd`:** for signed `long` and 256-bit numbers, compare our custom implementation against the standard library. Trial division up to the square root of numbers with hundreds of bits is infeasible in reasonable time.

**Oracle 3 — Bézout identity:** for each `(g,x,y)` result, verify `a*x+b*y=g` and that `g` matches the GCD oracle. Comparing `g` alone is insufficient to catch coefficient errors.

**Oracle 4 — GCD–LCM relation:** verify `gcd(a,b)*lcm(a,b)=|a*b|` and `lcm>=0`, including when one argument is `0`.

The program uses seed `Random(392L)`, testing 3,000 small pairs, 2,500 signed `long` pairs, 1,500 256-bit `BigInteger` pairs, 2,000 Bézout pairs, and 2,000 GCD–LCM pairs. These finite tests increase confidence in the implementation, but **do not replace the mathematical proof** in Section 2.

### 11.1. Boundary Cases to Test Yourself

```text
gcd(48,18)=6
gcd(18,48)=6
gcd(13,13)=13
gcd(-54,24)=6
gcd(-8,-12)=4
gcd(0,-54)=54
gcd(0,0)=0 (by convention)
gcd(8,15)=1
gcd(Long.MIN_VALUE,0)=9223372036854775808
gcdOf([0,18,-24,30])=6
lcm(21,6)=42
lcm(0,7)=0
inverse(3 mod 11)=4
inverse(6 mod 9)=NONE
```

## 12. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Returning remainder `0` instead of the last divisor | Positive GCD reported as `0` | Return `a` when `b=0` |
| Assigning `a=b` before computing `a%b` | Loses old value of `a` | Store `r` first |
| Computing `a%b` with `b=0` | Division by zero | Use `while(b!=0)` |
| Ignoring negative numbers | GCD may have wrong sign | Safely normalize absolute values |
| `Math.abs(Long.MIN_VALUE)` | Remains negative | Use `BigInteger` or nonnegative contract |
| `long` method accepting any signed `long` and promising nonnegative GCD | Cannot hold `2^63` | Return `BigInteger` |
| Leaving `gcd(0,0)` unspecified | Ambiguous result | State convention clearly in API |
| Repeated subtraction for large numbers | Too many iterations | Use modulo |
| Multiplying `a*b` before dividing by GCD for LCM | `long` overflow | Divide first or use `BigInteger` |
| LCM with `0` still dividing by GCD | Possible division by `0` | Handle `0` upfront |
| Confusing coprime with both numbers being prime | Wrong conclusion | Only check `GCD=1` |
| Overwriting variables in Extended Euclid | Wrong Bézout coefficients | Compute `nextR/nextS/nextT` before assigning |
| Forgetting signs of `a,b` when extracting coefficients | `a*x+b*y` does not equal `g` | Adjust using `signum` |
| Seeking inverse when `GCD>1` | Returns nonexistent inverse | Check `gcd(a,m)=1` |
| Calling `BigInteger.mod` with `modulus<=0` | API error | Require positive modulus; here `>1` |
| Stating `O(log M)` as `BigInteger` bit complexity | Underestimates cost | Distinguish iteration count from large division |
| Only testing `gcd(48,18)` | Misses zero, negative, boundary bugs | Use independent oracles and boundary cases |

## 13. Practice Exercises with Answers

**Exercise 1.** Compute `gcd(48,18)`. *Answer:* remainders `12,6,0`, so GCD is `6`.

**Exercise 2.** Compute `gcd(18,48)`. *Answer:* `6`; the first step turns the pair into `(48,18)`.

**Exercise 3.** Compute `gcd(-54,24)`. *Answer:* `6`.

**Exercise 4.** Compute `gcd(0,-54)`. *Answer:* `54`.

**Exercise 5.** What is `gcd(0,0)` in this lesson? *Answer:* `0` by programming convention; the greatest positive common divisor definition does not apply.

**Exercise 6.** Why does `gcd(a,b)=gcd(b,a%b)` hold? *Answer:* from `a=q*b+r`, the two pairs share the exact same set of common divisors.

**Exercise 7.** Why does Euclid's algorithm terminate? *Answer:* the new remainder is nonnegative and strictly smaller than the previous divisor.

**Exercise 8.** What is wrong with `a=b;b=a%b`? *Answer:* it loses the old value of `a`; `r` must be saved first.

**Exercise 9.** What is the GCD of `13` and `8`? *Answer:* `1`, with remainder sequence `5,3,2,1,0`.

**Exercise 10.** Why can consecutive Fibonacci numbers require many steps? *Answer:* the remainder sequence steps backward through previous Fibonacci numbers.

**Exercise 11.** What is the GCD of `[0,18,-24,30]`? *Answer:* `6`.

**Exercise 12.** Are `8` and `15` coprime? *Answer:* yes, their GCD is `1`.

**Exercise 13.** `lcm(21,6)`? *Answer:* `42`.

**Exercise 14.** `lcm(0,7)` by convention? *Answer:* `0`.

**Exercise 15.** Does `gcd(Long.MIN_VALUE,0)` fit in `long`? *Answer:* no, the result is `2^63`.

**Exercise 16.** Verify `240*(-9)+46*47`. *Answer:* `2`, which equals the GCD.

**Exercise 17.** Bézout coefficients for `(-54,24)`? *Answer:* `x=-1, y=-2`.

**Exercise 18.** Inverse of `3` modulo `11`? *Answer:* `4`.

**Exercise 19.** Inverse of `-3` modulo `11`? *Answer:* `7`.

**Exercise 20.** Why does the inverse of `6` modulo `9` not exist? *Answer:* their GCD is `3`.

**Exercise 21.** Reduce `-84/126`. *Answer:* `-2/3`.

**Exercise 22.** Solve `6*x ≡ 8 (mod 14)`. *Answer:* `x ≡ 6 (mod 7)`, giving residue classes `6,13` modulo `14`.

**Exercise 23.** Does `6*x ≡ 5 (mod 14)` have a solution? *Answer:* no, because `gcd(6,14)=2` does not divide `5`.

**Exercise 24.** Why is trial division a good oracle? *Answer:* it uses the definition of common divisors without reusing Euclid's algorithm itself.

## 14. Checklist and Takeaways

Before submitting, check: verify `b!=0` before modulo; save `r` before updating `a,b`; normalize negatives safely; state the `gcd(0,0)` policy; handle `Long.MIN_VALUE`; prove the invariant and termination; distinguish division count from bit cost; handle `0` in LCM; verify Bézout coefficients and inverse existence conditions; cross-check small inputs with an independent oracle.

**Core idea:** `gcd(a,b)=gcd(b,a%b)` for `b>0` and nonnegative `a,b`. Each remainder is smaller than the divisor, so the algorithm terminates. When `b=0`, return `a`.

```text
while b != 0:
    r = a % b
    a = b
    b = r
return a
```

Euclid's algorithm is a classic example of **transforming a problem while preserving the answer**, then using a strictly decreasing quantity to prove termination.
