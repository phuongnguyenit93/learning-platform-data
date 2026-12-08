# Modular Combinations and Modulus Assumptions

**Topic:** Computer Science Algorithms · Number-Theoretic Algorithms

## 1. Why the Modulus Determines the Algorithm

The binomial coefficient "n choose k," written `C(n,k)` or \(\binom{n}{k}\), counts unordered ways to choose `k` items from `n` distinct items. For `0≤k≤n`:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

Programming problems ask for **`C(n,k) mod m`**, where `m` is a positive integer. `C(n,k)` itself can exceed every fixed-width integer type; taking a remainder keeps the answer compact. However, that **does not mean you can take every factorial modulo `m` and then divide like ordinary division**.

Before selecting a formula, check:
1. **Is `m` prime?** Fermat-based inverses require a prime modulus.
2. **If `m=p` is prime, is `n` smaller than `p`?** For `n≥p`, `n!≡0 (mod p)`, which has no inverse.
3. **Is the denominator invertible?** `a` has an inverse mod `m` if and only if `gcd(a,m)=1`.
4. **How many queries and how large are `n,k`?** A factorial table works well for many queries up to bounded `n`, whereas Pascal DP or `BigInteger` can be easier to verify for small query counts and composite moduli.

This lesson covers **Pascal DP for any positive modulus**, **factorial/inverse factorial for prime `p` with `n<p`**, **Lucas's theorem for large `n` when `p` is prime**, and **`BigInteger`/prime powers/CRT for composite moduli**. The Java 17 code explicitly validates assumptions that would otherwise corrupt answers.

## 2. Definitions and Boundary Cases

For `n≥0`, we adopt the conventions:

\[
C(n,0)=C(n,n)=1,
\qquad C(n,k)=0\text{ if }k<0\text{ or }k>n.
\]

Symmetry identity:

\[
C(n,k)=C(n,n-k).
\]

This lets product computations pick `r=min(k,n−k)`, shrinking the loop count.

**Pascal's identity** for `0<k<n`:

\[
\boxed{C(n,k)=C(n-1,k-1)+C(n-1,k)}.
\]

Proof: pick one distinguished element `x`. A `k`-element subset either contains `x` (pick `k−1` more from the remaining `n−1` elements) or excludes `x` (pick `k` from the remaining `n−1` elements). These two disjoint cases cover all combinations.

### Modulus `1` Is Not Like a Prime Modulus

For `m=1`, every integer has remainder `0`:

~~~text
C(0,0) = 1, yet C(0,0) mod 1 = 0
C(5,2) = 10, yet C(5,2) mod 1 = 0
~~~

Modulus `1` is a valid positive integer for Pascal DP and `BigInteger`-then-mod, yet **it is not prime** and must never be used with Fermat's inverse formula.

In the Java APIs of this lesson:
- `n<0`: rejected with `IllegalArgumentException`.
- `k<0` or `k>n`: returns `0` by combinatorial convention.
- `m≤0`: rejected as invalid modulus.
- Precomputed table up to `N`: rejects queries with `n>N` rather than silently accessing out of bounds.

## 3. Does Modular Division Actually Exist?

In ordinary integers:

\[
C(6,2)=\frac{6\cdot5}{2}=15.
\]

Modulo `12`, however, division by `2` **is not defined via a modular inverse**, because no `x` satisfies `2x≡1 (mod 12)`.

To divide by `b` modulo `m`, you need `b^−1` satisfying:

\[
b\cdot b^{-1}\equiv1\pmod m.
\]

Necessary and sufficient condition:

\[
\boxed{\gcd(b,m)=1}.
\]

Examples:
- `b=3, m=8`: inverse exists and equals `3`, since `3×3≡1 (mod 8)`.
- `b=2, m=12`: no inverse exists because `gcd(2,12)=2`.

The congruence `2x≡6 (mod 12)` has two solution classes `x≡3` and `x≡9 (mod 12)`. There is no uniquely defined "division of `6` by `2` modulo `12`." Nevertheless, **`C(6,2) mod 12` still equals `3`**, as the remainder of the integer `15`. The error lies in invoking a nonexistent inverse, not in the definition of the answer.

### Fermat's Little Theorem Is Not Magic for Every Modulus

If `p` is **prime** and `a` is not divisible by `p`, Fermat's little theorem states:

\[
a^{p-1}\equiv1\pmod p.
\]

Hence:

\[
\boxed{a^{-1}\equiv a^{p-2}\pmod p}
\]

under **both conditions simultaneously**: `p` is prime and `a mod p != 0`.

For example, modulo `7`, `inverse(3)=5` because `3×5=15≡1 (mod 7)`. The power `3^(7−2)=3^5` also gives `5` modulo `7`.

Counterexample with composite `m=8`: `3` still has inverse `3`, yet `3^(8−2)=3^6≡1 (mod 8)`, **not the inverse**. Substituting composite `m` for `p` in `m−2` is mathematically wrong.

For composite `m`, **Extended Euclid** finds the inverse whenever `gcd(a,m)=1`. If `gcd` is not `1`, no inverse exists under either Euclid or exponentiation.

## 4. Pascal DP Method: Never Needs Division

From Pascal's identity modulo `m`:

\[
C(n,k)\bmod m=
(C(n-1,k-1)+C(n-1,k))\bmod m.
\]

This method works for **every `m≥1`**, whether prime or composite.

Using array `dp[0..r]` with `r=min(k,n−k)`:
1. `dp[0]=1 mod m`.
2. For each row `i` from `1` to `n`, update `j` from `min(i,r)` **downward** to `1`:
   \[
   dp[j]=(dp[j]+dp[j-1])\bmod m.
   \]
3. Return `dp[r]`.

**Why iterate right-to-left:** both `dp[j]` and `dp[j−1]` must come from the previous Pascal row. Iterating left-to-right overwrites `dp[j−1]` with the new row's value, corrupting the formula.

Examples:

~~~text
C(6,2) = 15; 15 mod 12 = 3
C(10,3) = 120; 120 mod 8 = 0
C(0,0) = 1; 1 mod 1 = 0
~~~

None of these require a prime modulus.

**Complexity:** `O(nr)` modular additions and `O(r)` space, where `r=min(k,n−k)`. When `n` reaches billions, even `r=1` has too many `n` iterations, so Pascal is suited only to moderate `n`.

### Avoiding Overflow Even in Addition

If `a,b` lie in `[0,m−1]` and `m` is near `Long.MAX_VALUE`, `a+b` can overflow `long` **before taking the remainder**. Use:

~~~text
if a >= m-b:
    answer = a - (m-b)
else:
    answer = a+b
~~~

In the first branch, the result equals `a+b−m` without forming an overflowing sum. In the second branch, `a+b<m`, so addition is safe. The code uses this rule for every positive `long` modulus.

## 5. When `p` Is Prime and `n<p`: Factorial / Inverse Factorial

When `p` is prime and **`n<p`**, all integers `1,2,...,n` are nonzero modulo `p`. Therefore `n!`, `k!`, and `(n−k)!` are all **invertible**.

Define:
- `fact[i] = i! mod p`.
- `invFact[i] = (i!)^−1 mod p`.

For `0≤k≤n<p`:

\[
\boxed{C(n,k)\equiv fact[n]\cdot invFact[k]\cdot invFact[n-k]\pmod p}.
\]

### Precomputing One Table for Many Queries

Given limit `N`, require **`N<p`**.

- `fact[0]=1` and `fact[i]=fact[i−1]×i mod p`.
- Compute `invFact[N]=fact[N]^(p−2) mod p` via binary exponentiation.
- For `i=N,N−1,...,1`, compute `invFact[i−1]=invFact[i]×i mod p`.

Because `i! = (i−1)!×i`, multiplying the inverse of `i!` by `i` recovers the inverse of `(i−1)!`.

Costs:
- `O(N)` multiplications to build factorials.
- `O(log p)` multiplications for a single modular inverse.
- `O(N)` multiplications to derive all remaining inverse factorials.
- `O(N)` space.
- After preprocessing, each in-range query takes `O(1)` modular multiplications.

These upper bounds count high-level operations; if using `BigInteger` for overflow-safe multiplication, each operation also scales with the bit length of `p`.

### Example `p=7`

We can build the table up to `N=6` since `6<7`.

~~~text
C(5,2)=10 => 3 mod 7
C(6,3)=20 => 6 mod 7
~~~

### Why Cannot `N≥p`?

When `n≥p`, `n!` contains the factor `p`, so:

\[
n!\equiv0\pmod p.
\]

**Zero has no inverse modulo `p`.**

Counterexample:

\[
C(8,7)=8\equiv1\pmod7.
\]

Yet `8!` and `7!` are both `0` modulo `7`, so any formula invoking `invFact[8]` or `invFact[7]` is completely invalid. A buggy program computing a bogus inverse of `0` might output `0`, while the true answer is `1`.

Subtle note: if `n≥p` yet **`k<p`**, the ratio of the `k`-factor numerator product divided by `k!` can still be computed modulo `p` directly because `k!` is invertible. The `n<p` constraint applies specifically to **a factorial table up to `n`**; it does not mean every method for `C(n,k)` fails when `n≥p`.

## 6. Lucas's Theorem When `n` Can Exceed `p`

For prime `p`, write `n` and `k` in base `p`:

\[
n=n_0+n_1p+n_2p^2+\cdots,
\qquad
k=k_0+k_1p+k_2p^2+\cdots.
\]

**Lucas's Theorem**:

\[
\boxed{C(n,k)\equiv\prod_{i\ge0}C(n_i,k_i)\pmod p}.
\]

Each digit `n_i,k_i` is strictly less than `p`. If any digit has `k_i>n_i`, then `C(n_i,k_i)=0` and the entire product becomes `0`.

### Example 1: `C(8,7) mod 7`

In base `7`:

~~~text
8 = (11) base 7: digits [1,1] from low to high
7 = (10) base 7: digits [0,1] from low to high
~~~

Thus `C(8,7)≡C(1,0)×C(1,1)=1` modulo `7`.

### Example 2: `C(10,3) mod 7`

~~~text
10 = (13) base 7: digits [3,1]
 3 = (03) base 7: digits [3,0]
~~~

Thus `C(10,3)≡C(3,3)×C(1,0)=1` modulo `7`. Indeed, `C(10,3)=120` and `120 mod 7=1`.

### Example 3: `C(100,30) mod 7`

~~~text
100 = (202) base 7: digits [2,0,2]
 30 = (042) base 7: digits [2,4,0]
~~~

The second digit from the right has `k_i=4>n_i=0`, so `C(100,30)≡0` (mod `7`).

### Cost of Lucas

There are `O(log_p(n+1))` digit pairs. If `p` is small, you can precompute a factorial/`invFact` table up to `p−1` to evaluate each `C(n_i,k_i)` quickly. For very large `p`, however, an `O(p)` table is infeasible.

The Java code in this lesson computes each `C(n_i,k_i)` via products:
- `r_i=min(k_i,n_i−k_i)`.
- Numerator product from `n_i−r_i+1` to `n_i` modulo `p`.
- Denominator product from `1` to `r_i` modulo `p`.
- Invert the denominator using Fermat.

Because `r_i<p`, the denominator contains no factor of `p` and is invertible. Total cost scales with **the sum of `r_i`**, which can be large if `p≈10^9` and digits `k_i` sit near `p/2`. **Lucas being mathematically true does not make every implementation of Lucas fast.**

Lucas **requires prime `p`**; never plug in `p=8` or `12` and expect the base-digit product to hold.

## 7. Composite Modulus: Pascal, `BigInteger`, or Prime Powers + CRT?

When `m` is composite, denominator factorials may lack inverses. There are three common approaches.

### 7.1. Pascal DP

Needs no division, so it works for every `m≥1`. Well suited for moderate `n,k`.

### 7.2. Exact Integer `C(n,k)` with `BigInteger` Then `mod`

Let `r=min(k,n−k)` and `result=1`. For `i` from `1` to `r`:

\[
result\gets result\cdot\frac{n-r+i}{i}.
\]

Operations execute as **`BigInteger` multiply followed by exact `BigInteger` divide**, **before taking modulo**. After step `i`, `result=C(n−r+i,i)`, which is always an integer; therefore every division is exact with zero remainder.

~~~text
result = 1
for i=1..r:
    result = (result * (n-r+i)) / i   // exact integer division
return result mod m
~~~

This is **not division in the ring modulo `m`**, so `inverse(i,m)` is not required.

Examples:
- `C(6,2)=15`, modulo `12` gives `3`.
- `C(10,3)=120`, modulo `8` gives `0`.
- `C(200,100)` modulo `1,000,000,006` gives **`98,670,600`**.

Pros: easy to understand, valid for all `m≥1`, and great as a test oracle. Cons: intermediate exact binomial integers can grow huge; even with only `r` iterations, each `BigInteger` multiplication/division scales with intermediate bit width.

### 7.3. Factoring `m` into Prime Powers

For large composite `m` with many queries, factorize:

\[
m=\prod_i p_i^{e_i}.
\]

The factors \(p_i^{e_i}\) are pairwise coprime moduli. We:
1. Compute `C(n,k)` modulo each `p_i^{e_i}` using a suitable algorithm.
2. Combine the results via the **Chinese Remainder Theorem (CRT)** into the unique value in `[0,m−1]`.

Example `m=12=4×3` and `C(6,2)=15`:

~~~text
15 mod 4 = 3
15 mod 3 = 0
CRT: x ≡ 3 (mod 4), x ≡ 0 (mod 3)
=> x ≡ 3 (mod 12)
~~~

**Never apply raw Lucas modulo `4`**, since `4` is not prime.

### 7.4. Why Does Modulo `p^e` Require Extracting Factors of `p`?

Legendre's formula:

\[
v_p(n!)=\sum_{j\ge1}\left\lfloor\frac{n}{p^j}\right\rfloor.
\]

The exponent of `p` in the binomial coefficient is:

\[
v_p(C(n,k))=v_p(n!)-v_p(k!)-v_p((n-k)!).
\]

If this exponent is `≥e`, the binomial coefficient is `0` modulo `p^e`. If smaller than `e`, you must **strip out powers of `p`** from the factorials, invert only the parts **coprime to `p`**, and multiply back the remaining power of `p`.

A fast algorithm must handle products of integers not divisible by `p`, periodicity modulo prime powers, and CRT combination. This extension cannot be replaced by applying Fermat's formula to `p^e`.

### 7.5. Comparing Options

| Condition | Method | Pitfall to avoid |
|---|---|---|
| Any `m≥1`, moderate `n` | Pascal DP | `O(n min(k,n−k))` |
| Any `m≥1`, small `min(k,n−k)` | Exact `BigInteger` then `mod` | Intermediate integers explode if `k` is large |
| Prime `p`, `n≤N<p`, many queries | `fact/invFact` | Invalid if `N≥p` |
| Prime `p`, `n` may be `≥p` | Lucas | Per-digit product cost can still be high |
| Composite `m`, large `n,k`, many queries | Prime powers + CRT | Must compute modulo `p^e` accurately |
| Need to divide by `b` modulo `m` | Extended Euclid if `gcd(b,m)=1` | Never divide when `b` is non-invertible |

## 8. Avoiding Overflow in Java `long` Modular Multiplication

Even when the final answer is below the modulus, multiplication **before taking the remainder** can overflow `long`.

For example, if `a,b` are near `10^18`, `a×b` exceeds 64 bits. Evaluating `(a*b)%m` in `long` corrupts the mathematical product.

The Java program uses:
- `addMod` for modular addition without forming overflowing sums.
- `BigInteger.multiply` followed by `BigInteger.mod` for modular multiplication.
- `BigInteger.modPow` for Fermat inverses.
- Exact `BigInteger.divide` before modulo for exact integer binomials.

This prioritizes **correctness**. When millions of modular multiplications per second are needed, you can substitute a specialized overflow-safe modular multiplication after thorough testing and domain checks.

In Java, `%` on negative values can yield a negative remainder. If an API allows negative inputs, enforce a nonnegative remainder convention such as `Math.floorMod` or `BigInteger.mod`. This lesson keeps all internal residues nonnegative.

## 9. Standalone Java 17 Code with Assumption Checks

Four APIs:
- **`pascal(n,k,m)`:** any positive integer `m`.
- **`exactMod(n,k,m)`:** any positive integer `m`, using `BigInteger`.
- **`PrimeTable(N,p).choose(n,k)`:** requires prime `p` and `N<p`.
- **`lucas(n,k,p)`:** requires prime `p`, handles `n≥p`.

To avoid external dependencies, the code checks `long` primality via **trial division** up to the square root. This check is exact yet `O(√p)`, slow for huge `p`, suitable here for demonstration (`p=7` or `p=1,000,000,007`). In large-scale systems, use a fast primality test proven for the domain or rely on problem-guaranteed primality.

Save as **`BinomialModuloDemo.java`**:

~~~java
import java.math.BigInteger;

public final class BinomialModuloDemo {
    private BinomialModuloDemo() {
    }

    private static void requireModulus(long m) {
        if (m <= 0) {
            throw new IllegalArgumentException(
                    "Modulus must be positive");
        }
    }

    private static void requireN(long n) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "n must be nonnegative");
        }
    }

    // 0 <= a,b < m; avoids long addition overflow.
    private static long addMod(long a, long b, long m) {
        long rest = m - b;
        return a >= rest ? a - rest : a + b;
    }

    private static long mulMod(long a, long b, long m) {
        return BigInteger.valueOf(a)
                .multiply(BigInteger.valueOf(b))
                .mod(BigInteger.valueOf(m))
                .longValueExact();
    }

    // Exact for positive long, O(sqrt(p)) worst case.
    private static boolean isPrime(long p) {
        if (p < 2) {
            return false;
        }
        if (p % 2 == 0) {
            return p == 2;
        }
        for (long d = 3; d <= p / d; d += 2) {
            if (p % d == 0) {
                return false;
            }
        }
        return true;
    }

    private static void requirePrime(long p) {
        if (!isPrime(p)) {
            throw new IllegalArgumentException(
                    "Modulus must be prime");
        }
    }

    // Caller guarantees p is prime, 1 <= a < p.
    private static long inversePrime(long a, long p) {
        if (a <= 0 || a >= p) {
            throw new IllegalArgumentException(
                    "Residue not invertible");
        }
        return BigInteger.valueOf(a)
                .modPow(BigInteger.valueOf(p - 2),
                        BigInteger.valueOf(p))
                .longValueExact();
    }

    // Pascal: n>=0, any m>=1; k outside [0,n] returns 0.
    public static long pascal(int n, int k, long m) {
        requireModulus(m);
        requireN(n);
        if (k < 0 || k > n) {
            return 0;
        }

        int r = Math.min(k, n - k);
        long[] dp = new long[r + 1];
        dp[0] = 1 % m;

        for (long row = 1; row <= n; row++) {
            int upto = (int) Math.min(row, (long) r);
            for (int j = upto; j >= 1; j--) {
                dp[j] = addMod(dp[j], dp[j - 1], m);
            }
        }
        return dp[r];
    }

    // Compute exact integer C(n,k) before taking mod.
    public static long exactMod(long n, long k, long m) {
        requireModulus(m);
        requireN(n);
        if (k < 0 || k > n) {
            return 0;
        }

        long r = Math.min(k, n - k);
        BigInteger result = BigInteger.ONE;

        if (r > 0) {
            for (long i = 1; ; i++) {
                // n-r+i <= n, does not overflow long.
                long factor = n - r + i;
                result = result
                        .multiply(BigInteger.valueOf(factor))
                        .divide(BigInteger.valueOf(i));

                if (i == r) {
                    break;
                }
            }
        }
        return result.mod(BigInteger.valueOf(m))
                .longValueExact();
    }

    // Factorial table valid only for N<p, prime p.
    public static final class PrimeTable {
        private final long prime;
        private final int maxN;
        private final long[] fact;
        private final long[] invFact;

        public PrimeTable(int maxN, long prime) {
            requirePrime(prime);
            if (maxN < 0 || maxN == Integer.MAX_VALUE
                    || (long) maxN >= prime) {
                throw new IllegalArgumentException(
                        "Require 0 <= N < p");
            }

            this.prime = prime;
            this.maxN = maxN;
            fact = new long[maxN + 1];
            invFact = new long[maxN + 1];

            fact[0] = 1;
            for (int i = 1; i <= maxN; i++) {
                fact[i] = mulMod(fact[i - 1], i, prime);
            }

            invFact[maxN] = inversePrime(
                    fact[maxN], prime);

            for (int i = maxN; i >= 1; i--) {
                invFact[i - 1] = mulMod(
                        invFact[i], i, prime);
            }
        }

        public long choose(int n, int k) {
            if (n < 0 || n > maxN) {
                throw new IllegalArgumentException(
                        "n outside precomputed range");
            }
            if (k < 0 || k > n) {
                return 0;
            }
            return mulMod(
                    mulMod(fact[n], invFact[k], prime),
                    invFact[n - k], prime);
        }
    }

    // Single Lucas digit, 0 <= k <= n < p.
    private static long digitChoose(
            long n, long k, long p) {
        long r = Math.min(k, n - k);
        if (r == 0) {
            return 1;
        }

        long numerator = 1;
        long denominator = 1;

        for (long i = 1; ; i++) {
            numerator = mulMod(
                    numerator, n - r + i, p);
            denominator = mulMod(
                    denominator, i, p);
            if (i == r) {
                break;
            }
        }
        return mulMod(
                numerator, inversePrime(denominator, p), p);
    }

    // Lucas for arbitrary n, prime p.
    public static long lucas(long n, long k, long p) {
        requireN(n);
        requirePrime(p);

        if (k < 0 || k > n) {
            return 0;
        }

        long answer = 1;
        while (n > 0 || k > 0) {
            long ni = n % p;
            long ki = k % p;

            if (ki > ni) {
                return 0;
            }

            answer = mulMod(
                    answer, digitChoose(ni, ki, p), p);
            n /= p;
            k /= p;
        }
        return answer;
    }

    public static void main(String[] args) {
        System.out.println("Pascal C(6,2) mod 12: "
                + pascal(6, 2, 12));
        System.out.println("Exact C(6,2) mod 12: "
                + exactMod(6, 2, 12));
        System.out.println("Pascal C(10,3) mod 8: "
                + pascal(10, 3, 8));
        System.out.println("Pascal C(0,0) mod 1: "
                + pascal(0, 0, 1));
        System.out.println("Exact C(0,0) mod 1: "
                + exactMod(0, 0, 1));

        PrimeTable table7 = new PrimeTable(6, 7);
        System.out.println("Prime C(5,2) mod 7: "
                + table7.choose(5, 2));
        System.out.println("Prime C(6,3) mod 7: "
                + table7.choose(6, 3));
        System.out.println("Prime invalid k: "
                + table7.choose(6, 7));

        PrimeTable tableLarge =
                new PrimeTable(5, 1_000_000_007L);
        System.out.println("Prime C(5,2) mod 1000000007: "
                + tableLarge.choose(5, 2));

        System.out.println("Lucas C(8,7) mod 7: "
                + lucas(8, 7, 7));
        System.out.println("Lucas C(10,3) mod 7: "
                + lucas(10, 3, 7));
        System.out.println("Lucas C(100,30) mod 7: "
                + lucas(100, 30, 7));
        System.out.println("Lucas C(14,7) mod 7: "
                + lucas(14, 7, 7));

        System.out.println("Exact C(200,100) mod 1000000006: "
                + exactMod(200, 100, 1_000_000_006L));
        System.out.println("Exact C(1000000000,2) mod 12: "
                + exactMod(1_000_000_000L, 2, 12));

        try {
            new PrimeTable(7, 7);
            System.out.println("Reject N >= p: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject N >= p: true");
        }

        try {
            new PrimeTable(5, 8);
            System.out.println("Reject composite: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject composite: true");
        }

        try {
            pascal(-1, 0, 7);
            System.out.println("Reject negative n: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject negative n: true");
        }

        try {
            exactMod(5, 2, 0);
            System.out.println("Reject modulus zero: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject modulus zero: true");
        }

        System.out.println("Invalid k mod 9: "
                + pascal(5, 8, 9));
    }
}
~~~

### 9.1. Compile and Run

With JDK 17 or later, save with matching filename and run:

~~~bash
javac -encoding UTF-8 BinomialModuloDemo.java
java BinomialModuloDemo
~~~

**Expected stdout:**

~~~text
Pascal C(6,2) mod 12: 3
Exact C(6,2) mod 12: 3
Pascal C(10,3) mod 8: 0
Pascal C(0,0) mod 1: 0
Exact C(0,0) mod 1: 0
Prime C(5,2) mod 7: 3
Prime C(6,3) mod 7: 6
Prime invalid k: 0
Prime C(5,2) mod 1000000007: 10
Lucas C(8,7) mod 7: 1
Lucas C(10,3) mod 7: 1
Lucas C(100,30) mod 7: 0
Lucas C(14,7) mod 7: 2
Exact C(200,100) mod 1000000006: 98670600
Exact C(1000000000,2) mod 12: 0
Reject N >= p: true
Reject composite: true
Reject negative n: true
Reject modulus zero: true
Invalid k mod 9: 0
~~~

### 9.2. Purpose of Each Method

**`pascal`:** uses no division, so it holds for every modulus `m≥1`, including composites and `m=1`. Iterates `j` right-to-left to avoid overwriting the prior Pascal row.

**`exactMod`:** uses `BigInteger` multiplication then exact integer division at each step, taking modulo only at the end. Needs no modular inverse, though intermediate values grow large if `k` is large.

**`PrimeTable`:** verifies primality, rejects `N≥p`, builds `fact` and `invFact`. One inverse for `fact[N]` uses Fermat; earlier `invFact` entries follow backward via multiplication. Out-of-range queries are rejected.

**`lucas`:** extracts base-`p` digits `n_i, k_i`. If `k_i>n_i`, returns `0`. For valid digits, the denominator `1×2×...×r<p` has no factor `p` and has a Fermat inverse.

**`mulMod`:** multiplies in `BigInteger` before taking `mod`, avoiding `long` overflow. When optimizing speed for a fixed `p`, you may swap in another overflow-safe modular multiplication after thorough testing.

**`isPrime`:** tests odd divisors from `3` up to `√p` via `d≤p/d`, preventing `d*d` overflow. Exact yet inefficient for huge `p`; used here so primality assumptions are never silently bypassed.

**No unconditional composite modular division.** Whenever `gcd` of the denominator and `m` differs from `1`, switch algorithms instead of calling `inverse`.

## 10. Testing with an Independent Oracle

For small `n`, compute `C(n,k)` **exactly** via `BigInteger` and take the remainder as the oracle. Testing steps:
1. Generate `n,k` and modulus `m≥1`.
2. Compute exact `C(n,k)` using the product/symmetry formula.
3. Cross-check against `pascal` for all `m`.
4. When `p` is prime and `N<p`, cross-check against `PrimeTable`.
5. When `p` is prime, cross-check `lucas`, including `n≥p`.
6. Verify exceptions when `N≥p`, `p` is composite, `n<0`, `m≤0`.
7. Verify symmetry `C(n,k)=C(n,n−k)` and Pascal's recurrence.

### Targeted Test Cases

| Case | Expected |
|---|---|
| `C(5,2) mod 7` | `3` |
| `C(6,3) mod 7` | `6` |
| `C(8,7) mod 7` | `1` even though `n≥p` |
| `C(10,3) mod 7` | `1` |
| `C(100,30) mod 7` | `0` due to an invalid Lucas digit |
| `C(14,7) mod 7` | `2` |
| `C(6,2) mod 12` | `3`, without inverting `2` |
| `C(10,3) mod 8` | `0` |
| `C(200,100) mod 1000000006` | `98670600` |
| `C(0,0) mod 1` | `0` |
| `k<0` or `k>n` | `0` by contract |
| Factorial table with `N≥p` | Rejected |
| Factorial table with composite `p` | Rejected |
| Negative `n` or `m≤0` | Rejected |

Random tests should include moduli `1, 2, 3, 4, 5, 6, 8, 9, 12, 97` plus a large prime to expose prime/composite assumptions. For Lucas, test small primes `2,3,5,7,11,13,17,97` with `n` crossing multiples of `p` to catch `n≥p` bugs.

Evaluate complexity too: Pascal `O(n min(k,n−k))` fails for huge `n`; Exact `BigInteger` needs space for the exact integer; factorial tables need `O(N)`; Lucas digit products can take many steps when `p` is large.

## 11. Common Pitfalls

1. **Using ordinary integer division after taking modulo** as if remainders were fractions.
2. **Using Fermat `a^(m−2)` with a composite `m`**.
3. **Not checking `gcd(a,m)=1`** before seeking an inverse.
4. **Using `invFact[n]` when `n≥p`**, where `fact[n]≡0`.
5. **Assuming prime `p` suffices for any factorial table**, forgetting `N<p`.
6. **Applying raw Lucas to `p^e` or composite `m`**.
7. **Precomputing factorials up to `p−1` when `p` is huge** without checking RAM.
8. **Claiming Lucas is always fast**, even when digit `r_i` approaches `p/2`.
9. **Updating Pascal DP left-to-right**, reading already-updated values from the new row.
10. **Forgetting `C(n,k)=C(n,n−k)`**, doing redundant iterations.
11. **Returning `1` for `C(0,0) mod 1`**, forgetting remainder modulo `1` is `0`.
12. **Forgetting `k` outside `[0,n]` returns `0`** per API contract.
13. **Multiplying or adding `long` before modulo after overflow has occurred**.
14. **Calling `BigInteger.divide` after taking modulo**, confusing integer division with modular inverse.
15. **Ignoring `k_i>n_i` digits in Lucas**, returning nonzero instead of `0`.
16. **Running CRT on non-coprime moduli** without compatibility checks.
17. **Ignoring prime powers in composite `m`**, applying Lucas to each prime `p` and thinking that suffices.
18. **Assuming every nonzero residue modulo a composite `m` is invertible**.
19. **Not testing composite moduli or `n≥p`**, letting invalid assumptions pass simple prime tests.
20. **Ignoring the cost of primality verification or factoring `m`** in performance budgeting.
21. **Forgetting to normalize negative remainders** if an API allows negative inputs.
22. **Checking only sample outputs**, skipping proofs of inverse existence conditions.

## 12. Self-Check Questions

**Question 1.** When does `b` have a modular inverse modulo `m`?

**Answer:** If and only if `gcd(b,m)=1`.

**Question 2.** Does `C(6,2) mod 12` equal `3`, even though `inverse(2,12)` does not exist?

**Answer:** Yes. `C(6,2)=15`, `15 mod 12=3`. Computing exactly and then taking the remainder is different from dividing inside modular arithmetic.

**Question 3.** Conditions for using `a^(p−2)` as an inverse?

**Answer:** `p` is prime and `a` is not divisible by `p`.

**Question 4.** What conditions does the `fact/invFact` table require?

**Answer:** `p` prime and limit `N<p`; if `N≥p`, `N!≡0` is non-invertible.

**Question 5.** Why is `C(8,7) mod 7` equal to `1` when a factorial table up to `8` cannot be used?

**Answer:** `8!` and `7!` are both divisible by `7`; Lucas computes `C(8,7)≡C(1,0)C(1,1)=1`.

**Question 6.** What moduli does Lucas's theorem support?

**Answer:** Prime `p`; it expands `n,k` into base-`p` digits.

**Question 7.** What if `k_i>n_i` at some Lucas digit?

**Answer:** The result is `0` modulo `p`.

**Question 8.** Does Pascal DP require `m` to be prime?

**Answer:** No. It uses only addition, valid for every positive integer `m`.

**Question 9.** Why must Pascal DP iterate `j` downward?

**Answer:** So both `dp[j]` and `dp[j−1]` still hold values from the previous Pascal row.

**Question 10.** Does `BigInteger exactMod` need a modular inverse?

**Answer:** No. It performs exact integer division and takes the remainder at the very end.

**Question 11.** How does CRT help when the modulus is composite?

**Answer:** It combines results modulo pairwise coprime prime-power factors into the result modulo `m`.

**Question 12.** Why must exponents of `p` be stripped out when working modulo `p^e`?

**Answer:** Because factors divisible by `p` are not invertible modulo `p^e` and must be tracked separately.

**Question 13.** Why can `(a*b)%m` in `long` still be wrong?

**Answer:** The product `a*b` can overflow before the remainder is taken.

**Question 14.** With many queries sharing prime `p` and `n<p`, what should you do?

**Answer:** Precompute `fact/invFact` up to `N<p`; each query afterward takes `O(1)` modular multiplications.

**Question 15.** If `p` is huge, is Lucas necessarily fast?

**Answer:** No. Evaluating a digit combination by direct products can take up to nearly `p/2` steps.

**Question 16.** What is `C(0,0) mod 1`?

**Answer:** `0`, even though `C(0,0)=1` before taking modulo.

**Key takeaway:** In modular combinatorics, **assumptions on the modulus are part of the algorithm**. Pascal DP and exact `BigInteger` work for all `m≥1`; `fact/invFact` requires **prime `p` and `N<p`**; Lucas handles `n≥p` for prime `p`; general composite moduli may require **prime-power factorization + CRT**. Never divide modulo `m` when the denominator has no inverse.
