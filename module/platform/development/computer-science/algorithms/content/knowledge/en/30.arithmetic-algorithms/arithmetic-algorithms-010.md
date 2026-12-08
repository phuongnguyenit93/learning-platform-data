# Prime Factorization by Trial Division

**Prime factorization** expresses an integer with absolute value greater than `1` as a product of **prime numbers** with **exponents**. The most direct method to find these factors is **trial division**: test candidate divisors from smallest to largest, dividing repeatedly whenever a divisor divides evenly to extract its full exponent, and continuing until the remaining value can have no divisor smaller than its square root.

This lesson belongs to **Number-Theoretic Algorithms** under Computer Science Algorithms. We clarify definitions and edge cases, progress from naive trial division to the **square-root** optimization, explain why testing `2` and then odd numbers suffices, prove correctness and complexity, handle **negative numbers, `0`, `1`, large primes, powers, and Java `long` limits**, compute the divisor count from the factorization, and build a **complete Java 17+ program** with sample output and independent verification.

## 1. Definition, Notation, and Fundamental Theorem

A **prime number** is an integer `p>1` with exactly two positive divisors: `1` and itself. Examples: `2, 3, 5, 7, 11, 13` are prime; `1` is **not** prime; `4=2×2` and `9=3×3` are composite.

For any integer `n>1`, the **Fundamental Theorem of Arithmetic** guarantees a representation:

`n = p₁^e₁ · p₂^e₂ · … · pₖ^eₖ`,

where:

- `p₁<p₂<…<pₖ` are **distinct** prime numbers.
- `eᵢ≥1` are integer exponents.
- The list of pairs `(pᵢ,eᵢ)` is **unique** up to the order of factors.

**Example:**

`360 = 2³ · 3² · 5`.

There are three **distinct prime factors** `2, 3, 5`; the total number of prime factors **counting multiplicity** is `3+2+1=6`.

Distinguish these notions clearly:

| Requirement | For `n=360` | Representation |
| --- | --- | --- |
| Set of distinct primes | `2, 3, 5` | `[2,3,5]` |
| Factorization with exponents | `2³·3²·5` | `[(2,3),(3,2),(5,1)]` |
| List with multiplicity | `2,2,2,3,3,5` | `[2,2,2,3,3,5]` |
| Smallest prime factor | `2` | Single integer |
| Largest prime factor | `5` | Single integer |
| Total positive divisors | `24` | Computed from exponents |

The Java program stores **prime–exponent pairs** sorted in ascending prime order. This is more compact than a flat repeated list and convenient for downstream arithmetic problems.

### Negative Integers

We can write:

`n = (−1) · p₁^e₁ · … · pₖ^eₖ`

when `n<−1`. Here `−1` is a **unit**, **not** a prime; it simply records the negative sign. For example:

`−360 = −1 · 2³ · 3² · 5`.

The program represents the sign as a leading pair `(-1,1)`, followed by ascending **positive** prime factors. Formulas counting **positive divisors of `|n|`** will **skip** the `−1` pair.

## 2. Special Cases to Establish Upfront

- **`n=0`:** `0` is divisible by every nonzero integer, so it **has no finite prime factorization under the theorem above**. The program explicitly **rejects `0`** with `IllegalArgumentException`. Never return an empty list and implicitly treat `0=1`.
- **`n=1`:** the empty product of primes equals `1`. The program returns an **empty list of pairs** and prints `1`. The number of positive divisors of `1` is `1`.
- **`n=−1`:** returns one pair `(−1,1)`, i.e., sign only, with no positive prime factors. The number of positive divisors of `|−1|` is also `1`.
- **`n=2`:** has a single prime factor `2` with exponent `1`.
- **`n=p` prime:** factorization is `p¹`; never include `1` as a prime factor.
- **`n=p^e` prime power:** has just one pair `(p,e)`, e.g., `49=7²`.
- **Negative numbers other than `−1`:** extract `−1` before working on the magnitude, while guarding against the minimum signed integer value.

**Output contract:** for `n>0`, the product of printed terms must equal `n`; for `n<0`, the product including `−1` must equal `n`. Every factor other than `−1` must be genuinely **prime**.

## 3. From Naive Search to Early-Stopping Trial Division

The simplest trial division tests all integers from `2` to `n`:

~~~text
FACTORS_SLOW(n), n >= 2:
    factorization = []
    d = 2
    while d <= n:
        exponent = 0
        while n % d == 0:
            n = n / d
            exponent = exponent + 1
        if exponent > 0:
            append (d, exponent)
        d = d + 1
    return factorization
~~~

In the pseudocode above, `n` is the **remaining unfactored value**, shrinking after each division. This works but is very slow when `n` is **prime**: if `n` has no divisors from `2` to `n−1`, the outer loop checks nearly `n` values. Never use this for large inputs.

### Why Can We Stop at the Square Root?

If a positive integer `r>1` is composite, then `r=a·b` with `1<a≤b<r`. Hence:

`a² ≤ a·b=r`, so `a≤√r`.

Therefore **every composite `r` has at least one nontrivial divisor not exceeding `√r`**. Once all candidates up to `√r` are tested with no match, **`r` is prime**.

During factorization, `r` shrinks as small factors are divided out. We can compare against **the square root of the current remaining `r`**, rather than keeping the square root of the original `n`.

Improved pseudocode:

~~~text
FACTORS_SQRT(n), n >= 2:
    result = []
    d = 2

    while d <= n / d:
        exponent = 0
        while n % d == 0:
            n = n / d
            exponent += 1

        if exponent > 0:
            append (d, exponent)
        d += 1

    if n > 1:
        append (n, 1)
    return result
~~~

**Note:** for `n>0` and `d>0`, `d <= n / d` uses integer division, equivalent to `d² <= n` **without multiplying `d·d`**.

For example, when initial `n=97` (prime), we only test `d=2,3,…,9`. At `d=10`, `10>97/10=9`, so the loop stops and records `97`. We never test up to `97`.

## 4. Practical Optimization: Handle 2 First, Then Odds Only

Every even integer greater than `2` is divisible by `2`. So we can:

1. Divide out all factors of `2`.
2. The remaining value is now **odd**.
3. Test only odd divisors `3,5,7,9,11,…` while `d<=r/d`.
4. If `r>1`, append `r` as the final prime factor.

Pseudocode used in Java:

~~~text
FACTOR_BY_TRIAL_DIVISION(value):
    if value == 0: reject

    result = []
    if value < 0:
        append (-1, 1)
        take positive magnitude safely

    if magnitude == 1: return result

    e = 0
    while magnitude % 2 == 0:
        magnitude /= 2
        e += 1
    if e > 0: append (2, e)

    d = 3
    while d <= magnitude / d:
        e = 0
        while magnitude % d == 0:
            magnitude /= d
            e += 1
        if e > 0: append (d, e)
        d += 2

    if magnitude > 1:
        append (magnitude, 1)

    return result
~~~

### Why Is Testing Only Odd Numbers After 2 Sufficient?

After dividing out all factors of `2`, the remaining `r` is **not divisible by 2**. Hence no even integer can divide `r`. If `r` is still composite, it has an **odd** prime factor not exceeding `√r`, which the loop `d=3,5,7,…` will hit.

The program still tests some **odd composites** such as `9` or `15`. That is a trade-off for simple code. Such numbers **can never be recorded as prime factors**: if a composite `d` divided `r`, a smaller prime factor of `d` would also divide `r`, contradicting the fact that all smaller factors were already divided out. Thus every recorded `d` is guaranteed prime.

### Dividing Out Full Exponents

You must use a **`while` loop**, not a single `if`:

~~~text
n = 360
divide by 2: 360 -> 180 -> 90 -> 45   (2 occurs 3 times)
divide by 3: 45 -> 15 -> 5            (3 occurs 2 times)
remaining 5 is prime                  (5 occurs 1 time)
~~~

Result:

`360 = 2³ · 3² · 5`.

Dividing each divisor only once fails on `8=2³`, `36=2²·3²`, and every integer with repeated factors.

## 5. Correctness Proof by Invariant

Let `N` be the initial magnitude (`N≥2`) and `r` be the **unfactored remainder**. Let `F` be the list of recorded prime–exponent pairs. Key invariant:

`N = (Π_{(p,e)∈F} p^e) · r`,

with `r≥1`.

**Initialization:** `F` is empty, `r=N`, equality holds.

**After dividing by a divisor `d`:** if `r` is divisible by `d`, replace `r` with `r/d` and increment `d`'s exponent by `1`. The right-hand product stays unchanged. Once `r` is no longer divisible by `d`, the list holds the exact maximum exponent of `d` in the prior `r`.

**Primality and order:** divisors are tested in ascending order; after removing `2`, only odd candidates are checked. If a composite `d` divided `r`, some prime `q<d` dividing `d` would also divide `r`; however, all primes smaller than `d` were already tested and removed, a contradiction. Hence every recorded `d` is prime, and ascending `d` ensures an ascending list of prime factors.

**Termination:** when `d>r/d`, meaning `d²>r`, if `r>1` were composite it would have a prime divisor `q≤√r<d`. That `q` would already have been tested and divided out, a contradiction. Therefore **`r>1` at loop exit is prime**. Appending `(r,1)` completes the factorization while preserving the invariant.

**Conclusion:** the output contains only primes (aside from `−1` for sign), all exponents are exact, and their product reconstructs `n`. By unique prime factorization, the result is exact.

### Why Can `r` Shrink Rapidly and Stop Early?

For `N=360`, after dividing out `2` and `3`, `r` drops to `5`. Entering `d=3`'s next step (at `d=5`? Actually at `d=5`, `5<=5/5` is `5<=1`), `5<=5/5` is immediately false, so `5` is not tested in the loop; `5` is recorded as prime at the end.

If `N` is a large prime, `r` never shrinks and the loop runs all the way to `√N` — the worst case for trial division.

## 6. Overflow Hazard in `d² ≤ r`

Common code:

~~~java
for (long d = 3; d * d <= remaining; d += 2) {
    // ...
}
~~~

can fail when `d*d` exceeds `long` range. In Java, integer overflow does not throw by default; the wrapped value can turn negative or stop representing the true product, breaking loop termination.

When `remaining>0`, write:

~~~java
for (long d = 3; d <= remaining / d; d += 2) {
    // ...
}
~~~

This avoids squaring large values near the square root. Because `d` is always positive, `remaining/d` never divides by zero. It is **pure integer arithmetic**, independent of `double` `Math.sqrt`.

### Beware of Floating-Point Square Roots

`Math.sqrt((double)remaining)` can help estimate, yet `double` cannot represent every 64-bit integer near `Long.MAX_VALUE` exactly. Using `Math.sqrt` as the hard loop bound without exact integer verification can miss a divisor right on the boundary due to rounding. `d<=remaining/d` is simple and easy to prove.

### Bounds on `d+=2`

In this algorithm, `remaining≤Long.MAX_VALUE` and `d` never needs to exceed its square root (about `3.04` billion for the largest `long`). Because `d` is vastly smaller than `Long.MAX_VALUE`, `d+=2` never overflows `long` within the program's domain.

## 7. Negative Integers and the `Long.MIN_VALUE` Trap

Java `long` is a signed 64-bit integer:

- `Long.MAX_VALUE = 9 223 372 036 854 775 807`.
- `Long.MIN_VALUE = −9 223 372 036 854 775 808 = −2^63`.

Serious trap: `Math.abs(Long.MIN_VALUE)` **still equals `Long.MIN_VALUE`** because `2^63` cannot be represented as a positive `long`. Calling `remaining=Math.abs(value)` without guarding this edge case leaves `remaining` negative, breaking every division and root assumption.

The program handles this cleanly:

1. If `n=0`, reject.
2. If `n<0`, append `(−1,1)`.
3. If `n=Long.MIN_VALUE`, append `(2,63)` directly since `−2^63` is known; **never** compute `-n` or `Math.abs(n)`.
4. For other negative inputs, safely take `−n` and run trial division.
5. For positive inputs, use the value directly.

Example output:

`−9 223 372 036 854 775 808 = −1 · 2^63`.

**`−1` is not prime**; it is a sign unit. For `n=−1`, the result contains only `(−1,1)` with no positive prime pairs.

### What If a Problem Only Allows `n≥2`?

You can omit negative handling, provided you **validate and document the input contract**. Silently factoring negative values when the spec requires positive inputs, or returning a result for `0`, creates inconsistent behavior. The demo supports the entire nonzero `long` range to illustrate all boundary cases.

## 8. Complexity of Trial Division

Let `N=|n|` for nonzero `n`. After removing `2`, the algorithm tests odd candidates from `3` up to `√N`, though shrinking `r` often triggers early exit.

### Worst-Case Time

If `N` is a large prime, no division succeeds before `d` passes `√N`. Roughly `√N/2` odd candidates are tested, giving remainder-check count:

`O(√N)`.

For a family of large primes, testing nearly `√N` divisors is unavoidable in basic trial division, so this bound reflects the true worst case. Successful divisions by prime factors can happen at most `O(log N)` times, because each division by `≥2` halves `r`. Total time remains:

`O(√N + log N) = O(√N)` for `N≥2`.

**Not `O(log N)` for all inputs:** powers of `2` finish rapidly, whereas a large prime forces checking millions or billions of candidates.

### Space

- One `(p,e)` pair per **distinct prime**; at most `O(log N)` pairs.
- If only finding one factor or testing primality, auxiliary space is `O(1)`.
- The Java code uses `ArrayList<Factor>` for output ⇒ **`O(k)`** output space, where `k` is the distinct prime count of `|n|`, `k≤log₂N`.
- The `verify` helper uses `BigInteger` to reconstruct the product for testing; that is **validation memory**, not part of the core `factorize` algorithm.

### Why Not Trial-Divide a Prime Near `2^63`?

`√(2^63−1)` is roughly `3.04` billion. If a `long` near this limit is prime, trial division tests `2` and roughly **1.5 billion odd integers**. That practical cost is massive; never assume an algorithm is "fast" merely because it says `O(√N)`.

Conversely, `Long.MAX_VALUE` itself has several small factors, so the algorithm finishes relatively quickly on it. A **large** number is not always as hard as a **large number with no small factors**.

### Comparison with Other Methods

| Context | Suitable method | Limits / trade-offs |
| --- | --- | --- |
| Single small/medium integer, simplicity | Trial division: `2` then odds | Compact code, `O(√N)` worst case |
| Slightly faster candidate filtering | Check `2,3` then `6k±1` | Fewer candidates, still `O(√N)` |
| Many integers in `1..M` | **SPF (smallest prime factor) sieve** | `O(M)` preprocessing and space, fast per-query factorization |
| Prime list needed to divide many inputs | Sieve of Eratosthenes to `√N` | Tests primes only, pays sieve cost |
| Only primality check for huge integer | Miller–Rabin with right bases | Primality is a different problem from factorization |
| Factoring huge ~64-bit composites with large factors | Pollard's rho + primality test | More complex, much faster for large semiprimes |
| Arbitrary integers beyond `long` | `BigInteger` + advanced algorithms | Trial division on `BigInteger` can be extremely slow |

**`6k±1` is merely a candidate filter**, not a primality criterion: `25=6·4+1` is still composite.

## 9. Small Optimizations Without Overcomplicating

### 9.1. Tighten the Bound to Remaining `r`

Always check `d <= remaining/d`, never fix the bound to `original n`. Once `r` shrinks after small factors are removed, `√r` drops and the loop terminates sooner.

### 9.2. Skip Even Numbers After Removing `2`

This roughly halves the candidates when the remaining factor is a large prime. Correctness holds because no even divisor can remain after dividing out all `2`s.

### 9.3. Skip Multiples of `2` and `3`

After extracting `2` and `3`, any prime `p>3` has the form `6k−1` or `6k+1`. You can test `d=5,7,11,13,17,19,…` instead of all odd integers. This leaves `O(√N)` unchanged asymptotically while reducing checks.

**Note:** messing up a candidate or step increment introduces subtle bugs. The main Java code uses **`d+=2`** to prioritize clarity and verifiability.

### 9.4. Skip Sieving for a Single Small Input

Running a full sieve up to `√N` just to factorize one small `n` adds unnecessary overhead. When factoring **many numbers** in the same range, SPF or a reusable prime list pays off.

## 10. Applications of Prime Factorization

### 10.1. Counting Positive Divisors

If `n=p₁^e₁···pₖ^eₖ`, each positive divisor picks an exponent for `pᵢ` independently from `0..eᵢ`. Thus:

`τ(n)=Πᵢ(eᵢ+1)` for `n≥1`.

Example:

`360 = 2³·3²·5¹` gives:

`τ(360)=(3+1)(2+1)(1+1)=4·3·2=24`.

The Java program provides `positiveDivisorCount`, using `Math.multiplyExact` and **skipping the `−1` sign pair**. For `n=±1`, the result is `1`; for `n=Long.MIN_VALUE`, `|n|=2^63` has **64 positive divisors**.

**Note:** this counts positive divisors of `|n|`. If a problem asks for all positive and negative integer divisors of `n≠0`, the standard count is `2τ(|n|)`.

### 10.2. Sum of Positive Divisors

For `n≥1`:

`σ(n)=Πᵢ (1+pᵢ+...+pᵢ^{eᵢ})`.

Example:

`σ(360)=(1+2+4+8)(1+3+9)(1+5)=15·13·6=1170`.

Equivalent geometric series formula:

`1+p+...+p^e=(p^{e+1}−1)/(p−1)`.

For large `n`, the product and `p^{e+1}` can overflow `long`; use `BigInteger` when exact results exceed native integer width.

### 10.3. Euler's Totient Function

For `n≥1`:

`φ(n)=n Π_{p|n}(1−1/p)`,

where the product runs over **distinct primes**. For `360`:

`φ(360)=360·(1−1/2)·(1−1/3)·(1−1/5)=96`.

In integer arithmetic, compute `φ = φ / p * (p−1)` for each distinct prime factor, dividing before multiplying to keep exactness while watching multiplication overflow.

### 10.4. GCD / LCM from Exponents

If:

`a=Πp^{α_p}`, `b=Πp^{β_p}`,

then:

`gcd(a,b)=Πp^{min(α_p,β_p)}`,

`lcm(a,b)=Πp^{max(α_p,β_p)}`.

Factorization helps when results are reused across many operations; if **only `gcd`** of two numbers is needed, Euclid's algorithm is simpler and faster.

### 10.5. Checking Perfect Squares and `k`-th Powers

A positive integer is a **perfect square** if and only if every exponent in its prime factorization is **even**. For example, `36=2²·3²` is a square, whereas `72=2³·3²` is not.

Similarly, `n≥2` is a `k`-th power of a positive integer iff every prime exponent is divisible by `k`. This is a direct consequence of unique prime factorization.

## 11. Java 17+: Complete Program, Safe with Signed Integers

The program below:

- Accepts any nonzero `long`, including negatives and both extremes `Long.MIN_VALUE`, `Long.MAX_VALUE`.
- Returns `List<Factor>`, each `Factor` holding `prime` and `exponent`.
- Separates sign `−1` (never treating it as prime), handling `Long.MIN_VALUE` without `Math.abs`.
- Extracts `2` first, then tests odd divisors only.
- Stops via `d <= remaining/d` to avoid overflowing `d*d`.
- Groups repeated divisions into **exponents**.
- Computes `positiveDivisorCount` as the product of `(e+1)`.
- Includes `verify` to reconstruct the product with `BigInteger` and check primality of each factor.
- Uses `slowFactorize` testing **every integer from `2` to `remaining`** as an independent oracle on small inputs, running **500 random cases** alongside deterministic examples.

**Save as: `TrialDivisionFactorizationDemo.java`**

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class TrialDivisionFactorizationDemo {
    record Factor(long prime, int exponent) {
        Factor {
            if (exponent < 1 ||
                    (prime != -1 && prime < 2) ||
                    (prime == -1 && exponent != 1)) {
                throw new IllegalArgumentException("Invalid factor");
            }
        }

        @Override
        public String toString() {
            return Long.toString(prime)
                    + (exponent == 1 ? "" : "^" + exponent);
        }
    }

    static List<Factor> factorize(long value) {
        if (value == 0L) {
            throw new IllegalArgumentException(
                    "Zero has no finite prime factorization");
        }

        List<Factor> factors = new ArrayList<>();
        if (value < 0L) {
            factors.add(new Factor(-1L, 1));
        }

        // |-2^63| is not representable as a positive long.
        if (value == Long.MIN_VALUE) {
            factors.add(new Factor(2L, 63));
            return List.copyOf(factors);
        }

        long remaining = value < 0L ? -value : value;
        if (remaining == 1L) {
            return List.copyOf(factors);
        }

        int exponent = 0;
        while (remaining % 2L == 0L) {
            remaining /= 2L;
            exponent++;
        }
        if (exponent > 0) {
            factors.add(new Factor(2L, exponent));
        }

        for (long d = 3L; d <= remaining / d; d += 2L) {
            exponent = 0;
            while (remaining % d == 0L) {
                remaining /= d;
                exponent++;
            }
            if (exponent > 0) {
                factors.add(new Factor(d, exponent));
            }
        }

        // Every composite remaining number would have
        // a prime divisor <= sqrt(remaining).
        if (remaining > 1L) {
            factors.add(new Factor(remaining, 1));
        }

        return List.copyOf(factors);
    }

    static String format(List<Factor> factors) {
        if (factors.isEmpty()) return "1";
        StringBuilder out = new StringBuilder();
        for (Factor f : factors) {
            if (out.length() > 0) out.append(" * ");
            out.append(f);
        }
        return out.toString();
    }

    static long positiveDivisorCount(List<Factor> factors) {
        long count = 1L;
        for (Factor f : factors) {
            if (f.prime() == -1L) continue;
            count = Math.multiplyExact(
                    count, (long) f.exponent() + 1L);
        }
        return count;
    }

    // Only for validation: independent, slow primality check.
    static boolean isPrimeSlow(long p) {
        if (p < 2L) return false;
        for (long d = 2L; d <= p / d; d++) {
            if (p % d == 0L) return false;
        }
        return true;
    }

    static void verify(long original, List<Factor> factors) {
        BigInteger product = BigInteger.ONE;
        boolean signSeen = false;
        long lastPrime = 1L;

        for (int i = 0; i < factors.size(); i++) {
            Factor f = factors.get(i);
            long p = f.prime();

            if (p == -1L) {
                if (i != 0 || signSeen || original >= 0L
                        || f.exponent() != 1) {
                    throw new AssertionError("Invalid sign");
                }
                signSeen = true;
            } else {
                if (p <= lastPrime || !isPrimeSlow(p)) {
                    throw new AssertionError(
                            "Non-prime or unsorted factor");
                }
                lastPrime = p;
            }

            product = product.multiply(
                    BigInteger.valueOf(p).pow(f.exponent()));
        }

        if (signSeen != (original < 0L) ||
                !product.equals(BigInteger.valueOf(original))) {
            throw new AssertionError(
                    "Factors do not reconstruct input");
        }
    }

    // Deliberately slower oracle for the SMALL test range.
    // It tries all divisors, unlike the optimized odd/sqrt loop.
    static List<Factor> slowFactorize(long value) {
        if (value == 0L || value == Long.MIN_VALUE ||
                value < -100_000L || value > 100_000L) {
            throw new IllegalArgumentException(
                    "Oracle is for small nonzero values only");
        }

        List<Factor> answer = new ArrayList<>();
        if (value < 0L) answer.add(new Factor(-1L, 1));
        long remaining = value < 0L ? -value : value;

        for (long d = 2L; d <= remaining; d++) {
            int exponent = 0;
            while (remaining % d == 0L) {
                remaining /= d;
                exponent++;
            }
            if (exponent > 0) {
                answer.add(new Factor(d, exponent));
            }
        }
        return List.copyOf(answer);
    }

    static void show(long value) {
        List<Factor> factors = factorize(value);
        verify(value, factors);
        System.out.println(value + " = " + format(factors)
                + "; divisors=" + positiveDivisorCount(factors));
    }

    static void randomCheck() {
        Random random = new Random(2026L);

        for (int i = 0; i < 500; i++) {
            long x = random.nextInt(200_001) - 100_000L;
            if (x == 0L) x = 1L;

            List<Factor> fast = factorize(x);
            List<Factor> slow = slowFactorize(x);
            if (!fast.equals(slow)) {
                throw new AssertionError(
                        "Factor mismatch for " + x);
            }
            verify(x, fast);
        }
        System.out.println("randomCheck=PASS (500 values)");
    }

    public static void main(String[] args) {
        show(1L);
        show(-1L);
        show(2L);
        show(12L);
        show(360L);
        show(97L);
        show(-360L);
        show(49L);
        show(999_983L);
        show(1_000_000_007L);
        show(1_000_000_000_000L);
        show(999_966_000_289L); // 999983 squared.
        show(Long.MAX_VALUE);
        show(Long.MIN_VALUE);

        try {
            factorize(0L);
            throw new AssertionError(
                    "Expected rejection of zero");
        } catch (IllegalArgumentException expected) {
            System.out.println("zero=rejected");
        }

        randomCheck();
    }
}
~~~

### Compile and Run

Requires **JDK 17 or later**; save source as UTF-8:

~~~bash
javac -encoding UTF-8 TrialDivisionFactorizationDemo.java
java TrialDivisionFactorizationDemo
~~~

**Exact expected output:**

~~~text
1 = 1; divisors=1
-1 = -1; divisors=1
2 = 2; divisors=2
12 = 2^2 * 3; divisors=6
360 = 2^3 * 3^2 * 5; divisors=24
97 = 97; divisors=2
-360 = -1 * 2^3 * 3^2 * 5; divisors=24
49 = 7^2; divisors=3
999983 = 999983; divisors=2
1000000007 = 1000000007; divisors=2
1000000000000 = 2^12 * 5^12; divisors=169
999966000289 = 999983^2; divisors=3
9223372036854775807 = 7^2 * 73 * 127 * 337 * 92737 * 649657; divisors=96
-9223372036854775808 = -1 * 2^63; divisors=64
zero=rejected
randomCheck=PASS (500 values)
~~~

### Detailed Output Explanation

**`1` and `−1`:** no positive prime factors; `1` is represented by the empty product, `−1` only has the sign pair.

**`2, 12, 360`:** tests extracting powers of `2`, combining multiple primes and exponents; `360` has exactly `24` positive divisors.

**`97, 999983, 1000000007`:** primes; after testing divisors up to the square root of the remaining value with no match, the algorithm records the remaining value with exponent `1`.

**`−360`:** negative sign sits separately and **does not** alter the positive divisor count of `|n|`.

**`49` and `999966000289`:** squares of primes; the algorithm merges both occurrences into `p²` rather than emitting two duplicate `(p,1)` pairs.

**`1000000000000`:** `10^12=2^12·5^12`, so positive divisor count is `13·13=169`.

**`Long.MAX_VALUE`:** requires no floating-point square root; result is `7²·73·127·337·92737·649657`, with positive divisor count `3·2^5=96`.

**`Long.MIN_VALUE`:** handled explicitly as `−2^63`, avoiding `Math.abs` overflow; `2^63` has `64` positive divisors.

**`zero`:** `n=0` is deliberately rejected; never treated as having a finite prime factorization.

**`randomCheck`:** generates **500 nonzero values** in `[−100000,100000]`, replacing `0` with `1`. Output from the optimized algorithm is compared against `slowFactorize` (testing every `d` from `2` to `remaining`) and further verified with `BigInteger`: the product reconstructs the original integer, each positive factor is prime, order is ascending, and sign matches. `PASS` is printed only when all tests succeed.

## 12. Why the Test Oracle Is Independent

A common trap is writing both "fast" and "reference" functions by copying the same `√n` loop condition. If both share an off-by-one stopping bug, tests can falsely report `PASS`.

In the demo:

- **Fast:** divides out `2`, then tests odd divisors using `d<=remaining/d`.
- **Slow oracle:** tests **every consecutive `d` from `2` to `remaining`**, without square-root bounds or skipping evens.
- **Product validation:** recomputes `Π p^e` via `BigInteger`, independent of the fast divisions.
- **Prime validation:** uses `isPrimeSlow` independently of the factor list, checking every `d` up to integer square root safely.
- **Output validation:** `List<Factor>.equals` compares both primes and exponents, catching errors where the product matches yet exponents or order are wrong.

These **decoupled** checks catch most common bugs, though finite testing does not replace mathematical proof for all `long` inputs.

**Scope note:** `slowFactorize` is usable only for `|n|≤100000` to avoid long runtimes; never call it on huge `n` or primes near `Long.MAX_VALUE`. `verify` also runs trial division to confirm primality, so it belongs to **demo/validation** code rather than production fast-factorization hot paths.

## 13. Counterexamples on Optimization and Complexity

### 13.1. Dividing Only Once per Divisor

~~~text
n = 72 = 2^3 * 3^2
Wrong: divide 2 once -> n=36, increment d -> misses remaining 2s
Right: while n%2==0 -> 72->36->18->9; exponent(2)=3
Next:  9->3->1; exponent(3)=2
~~~

Using `if` instead of `while` leaves an incomplete factorization or emits composite remainders.

### 13.2. Not Testing Divisors Above the Square Root After `r` Shrinks

~~~text
n=21
d=2: not divisible
d=3: divides 21/3=7
Next d=5, but 5>7/5, stop
Remaining 7>1 -> record (7,1)
~~~

There is no need to test `d=7`, because once all divisors `≤√7` are eliminated, the remaining `7` is guaranteed prime.

### 13.3. Factoring a Large Prime Can Be Very Slow

For a prime `N≈10^12`, there are roughly **500,000** odd candidates below `√N`. For a prime around `10^18`, there can be **hundreds of millions of candidates or more**. This explains why trial division is great for fundamentals and small/medium inputs, but is not a default solution for arbitrary 64-bit factorization under tight time limits.

### 13.4. A Large Number Can Still Be Easy to Factor

`N=10^12=2^12·5^12`: simply divide out `2` repeatedly, then `5` repeatedly, leaving `1`. Although `N` has 13 digits, trial division finishes rapidly because it has small repeated factors.

**Conclusion:** difficulty depends not only on **the digit count of `N`**, but on **the size and distribution of its prime factors**.

## 14. Common Pitfalls

1. Treating `1` as prime and appending `(1,1)`.
2. Returning an empty list for `n=0` without defining semantics.
3. Ignoring negative `n` and running modulo/division as if positive.
4. Calling `Math.abs(Long.MIN_VALUE)` and assuming a positive value was returned.
5. Using `int` for inputs that can exceed `2.1` billion.
6. Writing `d*d<=n` on `long`, ignoring overflow.
7. Relying on `Math.sqrt` as an exact boundary check without rounding verification.
8. Testing `d=2` to `n` instead of `d≤√n`, making large primes crawl.
9. Keeping `√N` fixed to the initial input even after `r` shrinks.
10. Dividing once per divisor with `if` instead of `while`.
11. Not grouping repeated factors into exponents, emitting duplicate `(p,1)` pairs.
12. Forgetting to append `r>1` after the loop ends.
13. Appending `r=1` as a prime factor.
14. Misreading "only test odd divisors" as permission to skip `2` on even inputs.
15. Running `d+=2` starting from `d=2`, testing only evens and missing all odds.
16. Thinking a composite divisor like `9` could slip in as prime after smaller factors were removed.
17. Writing `d<n/d` instead of `d<=n/d`, missing the square-root divisor of a perfect square.
18. Using `d≤n/d` when `d=0` or `r` is negative, violating preconditions.
19. Failing to recognize large primes as the worst case of trial division.
20. Calling `O(√N)` fast for arbitrary `N` near `2^63`.
21. Labeling `−1` a "prime" rather than a sign unit.
22. Summing exponents instead of multiplying `(e+1)` for divisor count.
23. Forgetting to skip the `−1` pair when counting positive divisors.
24. Counting the divisors of `1` as `0` instead of `1`.
25. Computing divisor sum or powers in `long` when results can overflow.
26. Running an `O(n)` brute-force oracle on large inputs in production.
27. Not verifying that the product of factors equals the original input.
28. Not verifying that every emitted factor is genuinely prime in tests.
29. Confusing "distinct prime factors" with "total prime factors with multiplicity."
30. Omitting prime squares `p²` in tests, letting stopping-condition bugs hide.
31. Skipping `n=1`, `n=−1`, `n=0`, `Long.MIN_VALUE`, `Long.MAX_VALUE`.
32. Assuming large-integer factorization is always a fast primality test.
33. Deduplicating prime factors while discarding exponents.
34. Storing results as characters or `double`, losing integer division exactness.
35. Forgetting that an SPF sieve has preprocessing and memory costs, not free for a single query.
36. Testing only `n=12` or `n=360`, skipping large primes and odd squares.
37. Failing to increment `d` when `r` is not divisible by `d`, causing an infinite loop.
38. Mishandling negative sign factors, flipping the reconstructed product's sign.
39. Using `d<=original/d` while dividing `r`: preserves correctness, yet forfeits early termination as `r` shrinks.
40. Inferring "every `6k±1` is prime," overlooking counterexamples like `25, 35, 49`.

## 15. Exercises with Answers

**Exercise 1.** Factorize `12`. **Answer:** `12=2²·3`.

**Exercise 2.** Factorize `18`. **Answer:** `18=2·3²`.

**Exercise 3.** Factorize `36`. **Answer:** `36=2²·3²`.

**Exercise 4.** Factorize `72`. **Answer:** `72=2³·3²`.

**Exercise 5.** Factorize `360`. **Answer:** `360=2³·3²·5`.

**Exercise 6.** Factorize `1000`. **Answer:** `1000=2³·5³`.

**Exercise 7.** Factorize `97`. **Answer:** `97` is prime, result `97¹`.

**Exercise 8.** Factorize `49`. **Answer:** `49=7²`. Must test `d=7` right at the square-root boundary.

**Exercise 9.** Factorize `121`. **Answer:** `121=11²`.

**Exercise 10.** Factorize `2^10`. **Answer:** only `(2,10)`.

**Exercise 11.** Factorize `−360`. **Answer:** `−1·2³·3²·5`; `−1` is not prime.

**Exercise 12.** Factorize `1`. **Answer:** empty product, prints `1`; positive divisor count is `1`.

**Exercise 13.** Does `N=0` have a standard finite prime factorization? **Answer:** no; `n=0` is rejected in this lesson.

**Exercise 14.** Why does every composite `N` have a divisor `≤√N`? **Answer:** if `N=a·b` with `1<a≤b`, then `a²≤N`.

**Exercise 15.** After dividing out all `2`s, why test only odd numbers? **Answer:** the remainder is no longer divisible by `2`, so any remaining prime factors must be odd.

**Exercise 16.** Why divide by each divisor repeatedly? **Answer:** to extract its full exponent, e.g., `8=2³`.

**Exercise 17.** When `d>remaining/d` and `remaining>1`, what can we conclude? **Answer:** the remaining value is prime.

**Exercise 18.** If `r=1` remains after division, do we append `(1,1)`? **Answer:** no; `1` is not prime.

**Exercise 19.** For `N=360`, how many distinct primes are there? **Answer:** `3` (`2,3,5`).

**Exercise 20.** For `N=360`, how many total prime factors counting multiplicity? **Answer:** `3+2+1=6`.

**Exercise 21.** For `N=360`, how many positive divisors? **Answer:** `(3+1)(2+1)(1+1)=24`.

**Exercise 22.** For `N=360`, what is the sum of positive divisors? **Answer:** `1170`.

**Exercise 23.** For `N=360`, what is `φ(N)`? **Answer:** `96`.

**Exercise 24.** For `N=10^12`, what is the prime factorization and positive divisor count? **Answer:** `2¹²·5¹²`, `(12+1)^2=169`.

**Exercise 25.** `Long.MIN_VALUE` equals `−2^63`; how is it factored? **Answer:** `−1·2^63`.

**Exercise 26.** Why does `Math.abs(Long.MIN_VALUE)` fail to produce a positive magnitude? **Answer:** `+2^63` is not representable in signed `long`.

**Exercise 27.** Why can `d*d<=n` be dangerous in `long`? **Answer:** `d*d` can overflow and corrupt the loop stopping condition.

**Exercise 28.** Write the overflow-safe stopping condition when `n,d>0`. **Answer:** `d<=n/d`.

**Exercise 29.** Should basic trial division be used in production to factor primes near `2^63`? **Answer:** usually no; the loop would have to check huge numbers of candidates up to the square root.

**Exercise 30.** How many positive divisors does `n=p^e` have? **Answer:** `e+1`.

**Exercise 31.** How can you recognize a perfect square from prime factorization? **Answer:** every prime exponent is even.

**Exercise 32.** Is `N=72` a perfect square? **Answer:** no, because the exponent of `2` is `3`, which is odd.

**Exercise 33.** If only `gcd(a,b)` is needed, should you factorize `a,b`? **Answer:** no; Euclid's algorithm is usually much faster and simpler.

**Exercise 34.** When factoring every integer up to `M`, what preprocessing helps? **Answer:** a **smallest prime factor (SPF)** sieve.

**Exercise 35.** Why is `25` of the form `6k+1` yet not prime? **Answer:** `25=5²`; `6k±1` is only a necessary condition for primes `>3`.

**Exercise 36.** Why should tests use an oracle trying all `d` on small `n`? **Answer:** an independent method without square-root stopping or odd-skipping catches bugs in the optimized code.

## 16. Trial Division Checklist

1. Did you clarify whether `n` must be **positive** or negatives are allowed?
2. Did you establish that **`0` has no finite prime factorization**?
3. Did you confirm **`1` is not prime** and handle the empty product properly?
4. For negative inputs, did you represent sign `−1` separately without counting it as prime?
5. For `Long.MIN_VALUE`, did you avoid calling `Math.abs` or `-n` directly?
6. Did you pick `long` or `BigInteger` matching the input domain?
7. Did you divide out **all powers of `2`** before trying odd divisors?
8. Did you increment `d` by **`2`** when checking `3,5,7,…`?
9. Did you use a `while` loop to extract the full exponent rather than dividing once?
10. Did you store `(p,e)` pairs with `e≥1`, never creating duplicate pairs for the same `p`?
11. Did you update **`remaining`** after every division?
12. Did you check `d <= remaining/d` instead of overflow-prone `d*d<=remaining`?
13. Did you record **`remaining>1`** as the final prime factor?
14. Did you omit **`remaining=1`** at the end?
15. Are prime factors kept in ascending order?
16. Did you test primes, perfect squares, and powers of `2`?
17. Did you test `n=1, −1, 0, Long.MIN_VALUE`, and `Long.MAX_VALUE`?
18. Did you verify that the product of factors equals the original input?
19. Did you verify that every returned positive factor is genuinely prime?
20. If counting positive divisors, did you compute `Π(e+1)` while ignoring the negative sign?
21. Did you account for worst-case **`O(√N)`** instead of guessing from digit count?
22. For many queries or huge `n`, did you consider SPF, sieves, Miller–Rabin, or Pollard rho?
23. Did you separate the complexity of **`factorize`** from validation/`verify` test code?
24. Did you return the exact format requested: prime list, exponent pairs, or formatted product?

**Key takeaway:** trial division works thanks to a short yet powerful theorem: **every composite number has a divisor not exceeding its square root**. By extracting all factors of `2` and testing odd candidates up to `d>remaining/d`, any remaining value greater than `1` is guaranteed prime. Correctness rests on **full exponent extraction, updating `remaining`, and the product invariant**, while Java safety rests on guarding **`0`, `1`, negatives, `Long.MIN_VALUE`, and overflow in the stopping condition**. This is a foundational method ideal for small/medium integers; for huge hard-to-factor numbers or high query volumes, select an appropriate advanced sieve or factorization algorithm.
