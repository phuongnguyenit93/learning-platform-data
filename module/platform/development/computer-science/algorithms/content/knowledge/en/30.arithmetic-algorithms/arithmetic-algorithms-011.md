# Miller–Rabin Primality Test and Base Selection

**Miller–Rabin** is a very fast primality testing algorithm for large integers using **modular exponentiation and repeated squaring**. Instead of trial-dividing by all divisors up to the square root, it searches for **a base `a` that proves `n` is composite**. One test round with a single base is rarely enough to conclude `n` is prime, because a composite number can **fool certain bases**. Therefore **base selection** is just as important as the Miller–Rabin loop itself.

This lesson belongs to **Number-Theoretic Algorithms** in Computer Science Algorithms. We clarify prime/composite definitions, distinguish the Fermat test from Miller–Rabin, analyze the decomposition `n−1=2^s·d`, explain *witnesses* and *strong pseudoprimes*, cover **randomized** vs. **deterministic base selection for 64-bit integers**, prevent overflow in Java 17, write a standalone program, and verify results against trial division.

**Practical goal:** given any Java `long n`, determine accurately whether it is prime **across all positive integers representable by signed `long`**; and understand when a probabilistic variant is only allowed to say *probably prime* instead of giving a deterministic guarantee.

## 1. Primes, Composites, and Value Domain

An integer `n>1` is **prime** if its only positive divisors are `1` and `n`. Examples: `2,3,5,7,11,13,17,19`.

- `0`, `1`, and all negative integers **are not prime**.
- `2` is the **only even** prime.
- All even integers greater than `2` are composite.
- Any `n>1` that is not prime is called **composite**.

For example, `21=3×7`, `561=3×11×17`, and `2047=23×89` are all composite.

### Why Trial Division Can Be Too Slow

Testing divisibility by integers from `2` to `⌊√n⌋` takes `O(√n)` trial divisions in the worst case. For `n` around `10^{18}`, `√n` is around `10^9`, infeasible when handling many queries.

Trial division can be improved by testing only primes or using a sieve for many small `n`, yet for **a few very large integers**, Miller–Rabin is vastly faster.

The program at the end of this lesson uses **two distinct paths**:
- **Miller–Rabin with a base set known sufficient for 64-bit**: tests positive numbers in signed `long`.
- **Trial division up to the square root**: used solely as a **reference oracle** on small `n`, never run on `n≈10^{18}`.

## 2. Starting from Fermat's Little Theorem

If `n` is **prime** and `a` is not divisible by `n`:

\[
a^{n-1}\equiv 1\pmod n.
\]

If we find a base `a` such that `a^{n-1} mod n ≠ 1`, then `n` is **definitely composite**. However, the converse is **false**: some composite numbers still satisfy that congruence for one or many bases.

### Carmichael Number Counterexample

`561=3×11×17` is a Carmichael number: for every `a` coprime to `561`, `a^{560}≡1 (mod 561)`. Thus the simple Fermat test can be fooled even though `n` is clearly composite.

Specifically:

~~~text
n = 561
a = 2
2^560 mod 561 = 1
~~~

Checking only `a^{n-1} mod n == 1` **cannot conclude `561` is prime**. Miller–Rabin imposes an extra condition on the **chain of squarings**, making it strictly stronger than the basic Fermat test.

## 3. Mathematical Idea Behind Miller–Rabin

Assume `n>2` is odd. Factor out powers of 2:

\[
\boxed{n-1=2^s d,\qquad d\text{ odd},\quad s\ge1.}
\]

Extract every factor of `2` from `n−1`:
- `s` = number of times `n−1` can be divided by `2`;
- `d` = remaining odd part.

Given base `a`, consider:

\[
x_0=a^d\bmod n,
\quad x_1=x_0^2\bmod n,
\quad x_2=x_1^2\bmod n,\ldots,
\quad x_s=a^{n-1}\bmod n.
\]

We get the sequence:

\[
a^d,\;a^{2d},\;a^{4d},\ldots,a^{2^s d}
\quad(\bmod n).
\]

### Why the `1` and `−1` Conditions?

If `n` is prime, in the finite field modulo `n`, the equation:

\[
x^2\equiv1\pmod n
\]

has only two solutions: `x≡1` and `x≡−1`. Indeed:

\[
(x-1)(x+1)\equiv0\pmod n.
\]

When `n` is prime, if the product is divisible by `n`, then `n` must divide one of the two factors; hence `x` must be congruent to `1` or `−1`.

On the other hand, by Fermat, the end of the sequence `a^{n−1} mod n` must equal `1` for any `a` not divisible by `n`. If `x_0≠1`, then **just before the squaring sequence first hits `1`**, the preceding term must be `−1`; there can be no "nontrivial" square root of `1`.

Therefore, for **prime `n`** and base `a` not congruent to `0 mod n`, at least one of the following must hold:
1. `a^d mod n = 1`, or
2. There exists `r` with `0≤r<s` such that `a^{2^r d} mod n = n−1`.

If **neither** occurs, `n` **cannot be prime**. We have found a **proof of compositeness**, called a *Miller–Rabin witness*.

### Key Terminology

- **Witness:** a base `a` causing the Miller–Rabin check to reject `n`. The **composite** verdict is certain.
- **Passing base / non-witness:** a base `a` that fails to reject `n`. The conclusion is only that **`n` has not been proved composite by this base**.
- **Strong probable prime (SPRP) to base `a`:** an odd `n` that passes the strong test for base `a`.
- **Strong pseudoprime to base `a`:** an `n` that is actually **composite** yet passes Miller–Rabin for base `a`.
- **Probably prime:** label for a number that passed several random rounds when **no** guaranteed base set covers the domain.
- **Deterministic primality for a bounded domain:** a **theorem/proven finite base set** covers all allowed `n`. Passing every base in that set implies **guaranteed primality within that domain**.

Never turn "no witness found for base 2" into "`n` is prime."

## 4. A Single Miller–Rabin Test Round

Given odd `n≥3` and a base `a`:

1. Decompose `n−1=2^s d` with `d` odd.
2. Normalize `a mod n`. If `0`, this base **provides no information**; skip it rather than treating it as evidence of primality.
3. Compute `x=a^d mod n` using **modular binary exponentiation**.
4. If `x=1` or `x=n−1`, this base **does not reject `n`**.
5. Otherwise, perform up to `s−1` squarings:
   - `x=(x×x) mod n`;
   - if `x=n−1`, this base **does not reject `n`**;
   - if `x=1` before ever seeing `n−1`, we found a nontrivial square root of `1`, so **`n` is composite**.
6. If the loop finishes without starting at `1` or hitting `−1`, base `a` **proves `n` composite**.

Pseudocode:

~~~text
isCompositeWitness(n, a):         // odd n >= 3
    a = a mod n
    if a == 0: return false       // uninformative base

    n-1 = 2^s * d  (d odd)
    x = powMod(a, d, n)

    if x == 1 or x == n-1:
        return false               // composite not detected

    repeat s-1 times:
        x = (x*x) mod n
        if x == n-1:
            return false           // composite not detected
        if x == 1:
            return true            // nontrivial square root of 1

    return true                    // base proves compositeness
~~~

**Function naming convention:** in this lesson, `isCompositeWitness(n,a)=true` means **a definitive proof of compositeness was found**, not "`n` is prime." `false` means **this base did not reject `n`**; a composite can still return `false` for some bases.

Handle negative `n`, `0, 1, 2`, and even integers **before** calling the algorithm for odd `n≥3`.

### Fast Modular Exponentiation

Never compute the full integer `a^d` before taking modulo when `d` is large: digit counts explode. Use *binary exponentiation*:
- Start with `r=1`.
- Scan bits of `d`.
- When the lowest bit is `1`, multiply `r` by `a` modulo `n`.
- Square `a` modulo `n`, shift `d`.
- Keep only remainders below `n` after each step.

The number of modular multiplications is `O(log d)` instead of `O(d)`. In Java, `BigInteger.modPow` already performs modular exponentiation while avoiding `long` overflow.

## 5. Hand Trace for `n=21` and `a=2`

We know `21=3×7` is composite, so let us trace the mechanism.

\[
21-1=20=2^2\cdot5.
\]

Thus `s=2`, `d=5`. Compute:

\[
x_0=2^5\bmod21=32\bmod21=11.
\]

`11` is neither `1` nor `n−1=20`. Square once since `s−1=1`:

\[
x_1=11^2\bmod21=121\bmod21=16.
\]

`16` is also not `20`. **Base `2` is a witness**, so the algorithm returns "composite."

~~~text
n=21, a=2
n-1=20=2^2*5
x0=2^5 mod 21 = 11
x1=11^2 mod 21 = 16
Neither x0=1 nor x0/x1=20 appeared
=> n is composite
~~~

For a prime number, the test can never falsely reject a valid base, because the sequence must either begin at `1` or hit `−1` before squaring to `1`.

## 6. One Base Can Be Fooled

### Composite `2047`: Base `2` Is Not Enough

`2047=23×89` is composite yet passes Miller–Rabin with base `2`: it is a **strong pseudoprime to base `2`**.

~~~text
n=2047
isCompositeWitness(n, 2) = false
isCompositeWitness(n, 3) = true
~~~

Testing only base `2` misses the composite; testing base `3` finds a witness.

### Composite `1,373,653`: Both Bases `2` and `3` Are Fooled

`1,373,653=829×1657`. Results:

~~~text
n=1373653
isCompositeWitness(n, 2) = false
isCompositeWitness(n, 3) = false
isCompositeWitness(n, 5) = true
~~~

So checking **the first two small bases** is not guaranteed for large `n`.

### A Composite That Fools the First Seven Small Primes

Consider:

\[
n=341550071728321=10670053\times32010157.
\]

This composite passes Miller–Rabin for the first seven prime bases `2,3,5,7,11,13,17` (and several other small primes). Yet one base in **the specialized 7-element 64-bit base set** below catches it immediately.

**Lesson:** never write "testing primes `2,3,5,7,11,13,17` works for all 64-bit numbers" without citing the exact bound on `n`. **Iteration count** does not validate an arbitrarily chosen fixed base list.

## 7. Two Base-Selection Strategies: Probabilistic vs. Deterministic

### A. Independent Random Bases

For an odd composite `n`, a Miller–Rabin theorem states that **at most 1/4 of valid bases** under uniform sampling can fool the strong test.

If each round chooses a base **independently and uniformly** from the valid range, the probability a composite passes `k` rounds is bounded by:

\[
\boxed{P(\text{composite passes }k\text{ rounds})\le(1/4)^k.}
\]

Examples:

| Independent rounds `k` | Error probability bound for a composite |
| ---: | --- |
| 1 | `≤1/4` |
| 2 | `≤1/16` |
| 5 | `≤1/1,024` |
| 10 | `≤1/1,048,576` |
| 20 | `≤1/1,099,511,627,776` |
| 32 | `≤2^{-64}` |

This probability is **over the random choice of bases**, not a posterior claim that after `20` rounds `n` has a "99.999...% chance of being prime" without assumptions on the input distribution.

**Critical conditions:**
- Bases must be drawn uniformly and independently as required by the theorem.
- Repeating **the same base** `k` times does not earn the `4^{-k}` bound of `k` independent trials.
- Sampling randomly from a tiny fixed subset (such as `{2,3}`) cannot invoke the general `4^{-k}` bound.
- If inputs are chosen by an adversary, the RNG **must be unpredictable** to prevent crafting inputs that evade a predictable base schedule. Java's `SecureRandom` is far better than `Random`/`SplittableRandom` in adversarial settings.

For sufficiently large `n` after filtering small primes, the program samples uniformly in:

\[
2\le a\le n-2.
\]

`uniformBase` uses `SecureRandom` and **rejection sampling** on `BigInteger` to avoid modulo bias when the random range is not a multiple of the interval size.

**Proper output of the probabilistic version:** if a witness is found → **definitely composite**. If none is found after `k` rounds → **probably prime**, with the error bound above for any fixed composite when sampling assumptions hold.

### B. Deterministic Base Set for 64-Bit Integers

When `n` is bounded within the **64-bit integer domain**, you can use a **base set proven sufficient for the entire range**, instead of random bases. A widely used 7-base set is:

~~~text
2
325
9375
28178
450775
9780504
1795265022
~~~

These 7 bases are established as sufficient to separate primes from composites for all integers **`0≤n<2^64`** when Miller–Rabin and small cases are implemented properly. Entries like `325` and `9375` **do not need to be prime**; Miller–Rabin imposes no primality requirement on bases.

In Java:
- `long` is a signed 64-bit integer: from `−2^63` to `2^63−1`.
- `isPrimeDeterministic(long n)` below returns `false` for `n<2` and uses this base set across **all positive integers representable by signed `long`**.
- The range `2^63 ≤ n < 2^64` is **unsigned 64-bit**; a method taking positive signed `long` **does not** directly cover that range. Covering full unsigned 64-bit requires unsigned arithmetic/comparisons or `BigInteger` done **correctly**.
- For **`n≥2^64`**, do not apply "these seven bases suffice" as a theorem; a different base set/bound or verification algorithm is required.

**Why are bases larger than `n` allowed?** In the modular test, we reduce `a mod n`. If the result is `0`, that base yields no witness and is skipped. The remaining bases in **the proven domain-covering set** still certify correctness. We never rely on a single arbitrarily chosen base.

**Deterministic vs. probabilistic:** this is not "7 rounds give error probability `≤4^{-7}`." The reason there are zero false positives in the 64-bit range is **the proven coverage of this specific base set**, not an assumption of independent random draws.

### C. Integers Larger Than 64-Bit

When `n` exceeds signed `long` or unsigned 64-bit:
- Use `BigInteger` for `n, d, a`, multiplication, and modular exponentiation.
- Draw truly random bases over the valid range for enough rounds to meet your confidence target, or use a primality proving mechanism if a **certificate** is required.
- Never extrapolate the 7-base set by "keeping it and hoping."

In Java applications, `BigInteger.isProbablePrime(certainty)` offers a **probabilistic primality** API; `certainty` should not be interpreted simply as **the number of Miller–Rabin bases** because its implementation may run additional tests. When a "provable prime" is required, a *probable prime* API alone does not constitute a mathematical certificate.

## 8. Overflow in Java: The Most Serious Implementation Bug

A programmer can write the math accurately on paper yet fail in code because of:

~~~text
long x = (a * b) % n;      // can overflow long BEFORE modulo
long y = (x * x) % n;      // can also overflow long
~~~

For `n` near `9×10^{18}`, two residues near `n` can have a product around `10^{37}`, vastly exceeding `Long.MAX_VALUE≈9.22×10^{18}`. In Java, `long` multiplication wraps silently without throwing; taking `%` afterward **does not recover the true modular product**.

**Three solutions:**
1. **`BigInteger`** for `modPow` and modular squaring: clean, exact, ideal for teaching; the program uses this approach.
2. **Overflow-safe modular multiplication via controlled addition/doubling**: avoids overflow if coded right, at the cost of extra additions/branches, sign care, and slower speed.
3. **Wide multiplication / Montgomery / Barrett / 128-bit or unsigned multiplication**: suitable for heavy optimization, requiring separate proofs and tests—never plain `(a*b)%n` on signed `long`.

This Java 17 program uses:
- `BigInteger.valueOf(n)` to store the modulus exactly;
- `BigInteger.modPow(BigInteger.valueOf(d), N)` to compute `a^d mod n`;
- `x.multiply(x).mod(N)` for safe squaring.

Consequently no modular multiplication ever **overflows `long` before `mod`**. Comparisons against `1` and `n−1` happen strictly in `BigInteger`.

### Safe Decomposition of `n−1`

For odd `n>2`, `n−1` is positive and even. Java provides:

~~~text
int s = Long.numberOfTrailingZeros(n - 1);
long d = (n - 1) >>> s;
~~~

This gives the exponent `s` of `2` in `n−1` and the odd factor `d`. Since `n` is a **positive `long`**, `n−1` is nonnegative and unsigned right shift `>>>` works accurately; `n=1` must be excluded beforehand. For `n=2`, `n−1=1` gives `s=0`, yet the loop expects odd `n` so `n=2` is handled separately.

## 9. Filtering Small Primes Before the Strong Test

The program checks a list of small primes first:

~~~text
2,3,5,7,11,13,17,19,23,29,31,37
~~~

For each `p`:
- If `n == p`, return **`true`** immediately (prime).
- If `n` is divisible by `p` and larger than `p`, return **`false`** immediately (composite).

This step:
- Handles `n=2` and small primes accurately.
- Rapidly eliminates evens and many small composites without invoking `modPow`.
- Avoids meaningless base sampling in the randomized version.

**Note:** passing all small prime filters **does not prove `n` is prime**. It is only a fast pre-filter; surviving numbers must still pass Miller–Rabin or another decisive test.

Never run divisibility checks on `n=0,1` and conclude "prime" because no divisor was found. Primality always requires `n>1`.

## 10. Standalone Java 17 Program

**MillerRabinBasesDemo.java** provides:
- `isCompositeWitness(n,a)`: returns `true` **only when** base `a` proves `n` composite; skips bases with `a mod n=0`.
- `isPrimeDeterministic(n)`: **exact check for positive signed `long`** using the proven 7-base set for 64-bit integers.
- `isProbablePrimeRandom(n,rounds,SecureRandom)`: draws **uniform random bases via rejection sampling**, returning *probably prime* if no witness is found.
- `trialPrime(n)`: independent trial-division oracle, **used only on small `n`**.
- `verify()`: checks all **20,001 integers from `0` to `20,000`** plus **3,000 large odd composites** built as products of two factors `>1`.
- Examples showing how **Fermat and small arbitrary base sets can be fooled**.

~~~java
import java.math.BigInteger;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;

public class MillerRabinBasesDemo {
    private static final BigInteger ONE = BigInteger.ONE;

    private static final int[] SMALL_PRIMES = {
        2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37
    };

    // 7-witness set SUFFICIENT for deterministic check of n < 2^64.
    // This code accepts POSITIVE n in signed long only.
    private static final long[] BASES_64 = {
        2L, 325L, 9375L, 28178L,
        450775L, 9780504L, 1795265022L
    };

    // True = proof found that n is COMPOSITE.
    // False = this base did NOT reject n (does not prove n prime).
    // Call only with odd n >= 3 and rawBase >= 2.
    static boolean isCompositeWitness(long n, long rawBase) {
        if (n < 3 || (n & 1L) == 0L) {
            throw new IllegalArgumentException(
                    "Odd n >= 3 required");
        }
        if (rawBase < 2) {
            throw new IllegalArgumentException(
                    "Base >= 2 required");
        }

        long a = rawBase % n;
        if (a == 0L) {
            // Base is a multiple of n: provides no witness.
            return false;
        }

        long even = n - 1L;
        int s = Long.numberOfTrailingZeros(even);
        long d = even >>> s;     // n-1 = (2^s)*d, d odd

        BigInteger N = BigInteger.valueOf(n);
        BigInteger minusOne = N.subtract(ONE);

        BigInteger x = BigInteger.valueOf(a).modPow(
                BigInteger.valueOf(d), N);

        if (x.equals(ONE) || x.equals(minusOne)) {
            return false;       // Composite not detected.
        }

        for (int r = 1; r < s; r++) {
            // Use BigInteger, NEVER overflowing long multiplication.
            x = x.multiply(x).mod(N);

            if (x.equals(minusOne)) {
                return false;   // Base has not rejected n.
            }
            if (x.equals(ONE)) {
                return true;    // Nontrivial square root of 1.
            }
        }

        return true;            // No -1 appeared in the chain.
    }

    // DETERMINISTIC result for 0 <= n <= Long.MAX_VALUE.
    static boolean isPrimeDeterministic(long n) {
        if (n < 2L) return false;

        for (int p : SMALL_PRIMES) {
            if (n == p) return true;
            if (n % p == 0L) return false;
        }

        // After filtering, n is odd and n >= 41.
        for (long base : BASES_64) {
            if (isCompositeWitness(n, base)) {
                return false;
            }
        }
        return true;
    }

    // Uniformly sample a in [2, n-2], n >= 5.
    // Rejection sampling avoids modulo bias.
    static long uniformBase(long n, SecureRandom random) {
        if (n < 5L) {
            throw new IllegalArgumentException("n >= 5");
        }
        Objects.requireNonNull(random, "random");

        BigInteger choices = BigInteger.valueOf(n - 3L);
        BigInteger candidate;
        do {
            candidate = new BigInteger(
                    choices.bitLength(), random);
        } while (candidate.compareTo(choices) >= 0);

        // candidate: 0..n-4 => base: 2..n-2.
        return candidate.longValueExact() + 2L;
    }

    // PROBABILISTIC result (probable prime) with uniform,
    // independent random bases via SecureRandom.
    static boolean isProbablePrimeRandom(
            long n, int rounds, SecureRandom random) {
        if (rounds <= 0) {
            throw new IllegalArgumentException(
                    "rounds must be positive");
        }
        Objects.requireNonNull(random, "random");
        if (n < 2L) return false;

        for (int p : SMALL_PRIMES) {
            if (n == p) return true;
            if (n % p == 0L) return false;
        }

        for (int r = 0; r < rounds; r++) {
            long a = uniformBase(n, random);
            if (isCompositeWitness(n, a)) {
                return false;
            }
        }
        return true;
    }

    // Oracle: trial division up to square root, for SMALL n only.
    static boolean trialPrime(long n) {
        if (n < 2L) return false;
        if (n % 2L == 0L) return n == 2L;

        for (long divisor = 3L;
                divisor <= n / divisor;
                divisor += 2L) {
            if (n % divisor == 0L) return false;
        }
        return true;
    }

    static void assertPrime(long n, boolean expected) {
        boolean actual = isPrimeDeterministic(n);
        if (actual != expected) {
            throw new AssertionError(
                    "Wrong primality: n=" + n);
        }
    }

    record Stats(long checkedRange,
                 int constructedComposites) {}

    static Stats verify() {
        long checked = 0L;
        for (long n = 0L; n <= 20_000L; n++) {
            if (isPrimeDeterministic(n) != trialPrime(n)) {
                throw new AssertionError(
                        "Mismatch with trial division: " + n);
            }
            checked++;
        }

        int constructed = 0;
        for (int i = 0; i < 3000; i++) {
            // Product of two integers > 1 is guaranteed composite.
            // All products here are < Long.MAX_VALUE.
            long a = 1_500_000_001L + 2L * i;
            long b = 1_500_000_033L + 4L * i;
            long composite = Math.multiplyExact(a, b);
            if (isPrimeDeterministic(composite)) {
                throw new AssertionError(
                        "Odd product accepted: " + composite);
            }
            constructed++;
        }

        assertPrime(2L, true);
        assertPrime(97L, true);
        assertPrime(561L, false);            // Carmichael
        assertPrime(2047L, false);           // SPSP base 2
        assertPrime(1373653L, false);        // SPSP bases 2,3
        assertPrime(341550071728321L, false);
        assertPrime(3825123056546413051L, false);
        assertPrime(2305843009213693951L, true);
        assertPrime(Long.MAX_VALUE, false);

        return new Stats(checked, constructed);
    }

    public static void main(String[] args) {
        System.out.println("fixedBases="
                + Arrays.toString(BASES_64));

        long[] examples = {
            -17L, 0L, 1L, 2L, 3L, 4L, 17L,
            21L, 97L, 561L, 1105L, 1729L,
            2047L, 1373653L, 341550071728321L,
            3825123056546413051L,
            2305843009213693951L, Long.MAX_VALUE
        };
        for (long n : examples) {
            System.out.println("prime(" + n + ")="
                    + isPrimeDeterministic(n));
        }

        System.out.println("2047.base2.witness="
                + isCompositeWitness(2047L, 2L));
        System.out.println("2047.base3.witness="
                + isCompositeWitness(2047L, 3L));
        System.out.println("1373653.base2.witness="
                + isCompositeWitness(1373653L, 2L));
        System.out.println("1373653.base3.witness="
                + isCompositeWitness(1373653L, 3L));
        System.out.println("1373653.base5.witness="
                + isCompositeWitness(1373653L, 5L));

        long hardComposite = 341550071728321L;
        long[] firstSevenPrimes = {
            2L, 3L, 5L, 7L, 11L, 13L, 17L
        };
        boolean firstSevenMiss = true;
        for (long base : firstSevenPrimes) {
            if (isCompositeWitness(hardComposite, base)) {
                firstSevenMiss = false;
            }
        }
        boolean fixedSevenDetect = false;
        for (long base : BASES_64) {
            if (isCompositeWitness(hardComposite, base)) {
                fixedSevenDetect = true;
            }
        }
        System.out.println("firstSevenPrimesMiss="
                + firstSevenMiss);
        System.out.println("fixedSevenBasesDetect="
                + fixedSevenDetect);

        BigInteger fermat561 = BigInteger.valueOf(2L)
                .modPow(BigInteger.valueOf(560L),
                        BigInteger.valueOf(561L));
        System.out.println("fermat561base2=" + fermat561);
        System.out.println("MR561base2witness="
                + isCompositeWitness(561L, 2L));

        // The next two lines are ALWAYS deterministic in outcome:
        // 1e9+7 is prime, 561 is divisible by 3; randomness cannot change them.
        SecureRandom random = new SecureRandom();
        System.out.println("probablePrime1000000007="
                + isProbablePrimeRandom(
                    1_000_000_007L, 12, random));
        System.out.println("probablePrime561="
                + isProbablePrimeRandom(
                    561L, 12, random));

        Stats stats = verify();
        System.out.println("checkedRange="
                + stats.checkedRange());
        System.out.println("constructedOddComposites="
                + stats.constructedComposites());
    }
}
~~~

Save to **`MillerRabinBasesDemo.java`**. With **JDK 17 or later**, run:

~~~bash
javac MillerRabinBasesDemo.java
java MillerRabinBasesDemo
~~~

**Exact expected output:**

~~~text
fixedBases=[2, 325, 9375, 28178, 450775, 9780504, 1795265022]
prime(-17)=false
prime(0)=false
prime(1)=false
prime(2)=true
prime(3)=true
prime(4)=false
prime(17)=true
prime(21)=false
prime(97)=true
prime(561)=false
prime(1105)=false
prime(1729)=false
prime(2047)=false
prime(1373653)=false
prime(341550071728321)=false
prime(3825123056546413051)=false
prime(2305843009213693951)=true
prime(9223372036854775807)=false
2047.base2.witness=false
2047.base3.witness=true
1373653.base2.witness=false
1373653.base3.witness=false
1373653.base5.witness=true
firstSevenPrimesMiss=true
fixedSevenBasesDetect=true
fermat561base2=1
MR561base2witness=true
probablePrime1000000007=true
probablePrime561=false
checkedRange=20001
constructedOddComposites=3000
~~~

### Explaining Key Output Lines

- `prime(2)=true`, `prime(1)=false`, and `prime(-17)=false` confirm boundary cases.
- `prime(2047)=false` while `2047.base2.witness=false` shows **not every base catches a composite**.
- `1373653.base2.witness=false` and `1373653.base3.witness=false`, yet `base5.witness=true`. Picking the first couple fixed bases casually can still fail.
- `firstSevenPrimesMiss=true` means the seven **small prime bases** `2,3,5,7,11,13,17` all miss the composite `341550071728321`.
- `fixedSevenBasesDetect=true` means at least one base in **the specialized set `{2,325,9375,28178,450775,9780504,1795265022}`** proves it composite.
- `fermat561base2=1` yet `MR561base2witness=true` shows Miller–Rabin catches composites that fool the weaker Fermat test.
- `probablePrime1000000007=true` is deterministic because `1,000,000,007` is genuinely prime, so no valid base can reject it. `probablePrime561=false` is deterministic because `561` is caught immediately by the `3` filter. Other composites **can** vary randomly depending on sampled bases, as expected for a probabilistic algorithm.
- `checkedRange=20001` is the count of integers in `[0,20,000]` verified against the trial-division oracle.
- `constructedOddComposites=3000` is `3,000` large odd positive products; since each product has two factors `>1`, they are guaranteed composite without running `√n` trial division.

### Notes on `isCompositeWitness`

The function accepts `rawBase≥2` and **reduces modulo `n`** before exponentiating. If `rawBase mod n=0`, it returns `false` meaning **no witness found**, **never** meaning "this base proved primality." That makes it safe in a deterministic base set: uninformative bases are skipped while the remaining bases are checked.

`isPrimeDeterministic` operates on **signed `long`**; it does not accept unsigned `n≥2^63`. Its method name should not be taken as an unbounded proof for arbitrary `BigInteger`s.

### Random Base Sampling in the Code

`uniformBase` draws a random `BigInteger` in `[0,n−4]` via rejection sampling and adds `2`. Thus it spans `[2,n−2]` uniformly, avoiding the bias/sign bugs of `random.nextLong()%n` and staying safe near `Long.MAX_VALUE`.

`SecureRandom` provides an unpredictability guarantee suitable for security contexts compared to predictable seeded PRNGs; still, `rounds` must be positive and the probability bound rests on uniform, independent sampling. For numbers already caught by the small-prime filter, expensive random rounds are skipped.

## 11. Independent Verification and Its Limits

### Group 1 — Checking Every Number from `0` to `20,000`

`verify` checks:

~~~text
for n = 0 .. 20000:
    actual = isPrimeDeterministic(n)
    expected = trialPrime(n)
    assert actual == expected
~~~

`trialPrime` **never calls Miller–Rabin**, checking `2` and odd divisors up to `divisor ≤ n/divisor`. Using `divisor ≤ n/divisor` prevents `divisor×divisor` overflow if anyone expands the oracle range.

**20,001 numbers** are checked:
- **2,262 primes** in `[0,20,000]`.
- **17,739 non-primes** (including `0` and `1`).

If Miller–Rabin returns `false` for a prime or `true` for a small composite, `AssertionError` fires immediately.

### Group 2 — `3,000` Large Odd Composites

Construct:

\[
a_i=1\,500\,000\,001+2i,\qquad
b_i=1\,500\,000\,033+4i,\quad0\le i<3000.
\]

Each `a_i, b_i` is an odd integer **greater than 1**, so the product:

\[
n_i=a_ib_i
\]

is guaranteed to be an **odd composite**. Products sit around `2.25×10^{18}`, below `Long.MAX_VALUE`. The code uses `Math.multiplyExact` to **detect overflow** if test parameters are changed later.

On all `3,000` composites, deterministic Miller–Rabin **must return `false`**. This catches arithmetic bugs at large `n`; we don't even need `a_i, b_i` to be prime because any product of **two integers `>1`** is composite.

### Group 3 — Targeted Adversarial Cases

- `561`: Carmichael number passing Fermat base `2` yet caught by Miller–Rabin base `2`.
- `2047`: strong pseudoprime fooling base `2`.
- `1373653`: strong pseudoprime fooling bases `2` and `3`.
- `341550071728321`: composite fooling the seven **small prime bases**, yet caught by the specialized 7-base set.
- `3825123056546413051`: large composite challenging naive small base sets.
- `2305843009213693951 = 2^{61}−1`: a known Mersenne prime; must return `true`.
- `Long.MAX_VALUE = 2^{63}−1`: composite; must return `false`.

These tests play a different role from random sampling. They explicitly probe **common failure modes**: assuming a single base suffices, missing strong pseudoprimes, multiplication overflow, and behavior near `long` limits.

### QA Summary

The independent integer arithmetic model verified:
- All **20,001** small `n`;
- **3,000** structured large odd composites;
- The hard pseudoprimes and bases listed above;
- `2^{61}−1` and `Long.MAX_VALUE`.

Finite testing **does not by itself prove the base set covers all `n<2^64`**. Determinism on that range rests on **the established mathematical proof for the 7-base set**, not merely on passing test cases. In production systems requiring assurance, verify the base set/library against authoritative literature and benchmark in the target runtime.

## 12. Complexity and Performance

Let `n` have `b` bits, i.e., `b≈log_2(n)`.

### Single Round

- Decomposing `n−1=2^s d` counts trailing zeros, negligible cost.
- `modPow(a,d,n)` performs `O(b)` modular multiplications via binary exponentiation.
- The squaring loop performs at most `s−1≤b−1` additional modular multiplications.

Thus:

\[
\boxed{\text{One base uses }O(\log n)\text{ modular multiplications}.}
\]

For `k` bases, **`O(k log n)` modular multiplications**, excluding the small-prime trial filter.

**Do not equate "one modular multiplication" with an `O(1)` bit operation** when `n` is a huge `BigInteger`. Bit complexity depends on the cost of `b`-bit multiplication/division. Letting `M(b)` denote the cost of one `b`-bit modular multiplication, total bit complexity scales as:

\[
O(k\,b\,M(b)).
\]

For Java signed `long`, `b≤63` and the deterministic set has only **7 bases**, bounding the loop tightly; `BigInteger` adds constant overhead while preventing overflow bugs.

### Space

- `isCompositeWitness` holds a few `BigInteger` and `long/int` locals: `O(b)` bits for `b`-bit inputs.
- The probabilistic variant allocates `b`-bit random `BigInteger`s during base sampling.
- The deterministic variant stores no `√n` sieve or `O(√n)` table.

### Use-Case Comparison

| Approach | Pros | Cons |
| --- | --- | --- |
| Trial division | Easy to understand; deterministic; great for small `n` | `O(√n)`, slow for large `n` |
| Sieve of Eratosthenes | Ideal when testing many `n` in a **small fixed** range | `O(N)` space to sieve up to `N` |
| Fermat test | Simple modular exponentiation | Fooled by Carmichael numbers and pseudoprimes |
| Randomized Miller–Rabin | Fast for large `n`; error bound shrinks exponentially with independent rounds | "Probably prime" without domain/base guarantees |
| 64-bit deterministic Miller–Rabin | Fast and exact within proven domain | Must stay within domain and base set; not unbounded |
| `BigInteger.isProbablePrime` | Standard Java API for huge integers | Probabilistic per API contract |
| Primality certificates (e.g., ECPP) | Produces verifiable proof for huge numbers | Harder to implement, verify, and optimize |

Sieves and Miller–Rabin are complementary: to classify millions of integers from `1` to `N` for moderate `N`, **a sieve** outperforms calling Miller–Rabin millions of times. For a handful of random numbers near `10^18`, a sieve up to `N` is impossible.

## 13. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `1` as prime | Wrong result on boundary | Reject `n<2` first |
| Forgetting `2` and even `n` | Runs odd-only loop on wrong domain | `2` is prime; evens `>2` are composite |
| Using `n−1` directly without extracting `2^s` | Skips required squaring chain | Compute odd `d` and `s` properly |
| Computing `a^d` before taking `mod` | Overflow / OOM | Use `modPow` |
| Using `(x*x)%n` in `long` | Overflows before modulo | Use `BigInteger` or proven `mulMod` |
| Using `%` on negatives for normalization | Can stay negative in Java | Keep raw bases positive; handle modulo safely |
| Treating `a=0 mod n` as a witness | Meaningless evidence | Skip uninformative bases |
| Reporting composite if `x=1` initially | Falsely rejects primes | `x=1` on the initial check is a **pass** |
| Reporting composite when squaring hits `n−1` | Inverts test logic | Hitting `−1` in time is a **pass** |
| Returning prime if loop ends without `−1` | Misses a witness | Return composite |
| Concluding prime after one passing base | Fooled by strong pseudoprimes | Use proven base set or multiple random rounds |
| Using `2,3,5,7,11,13,17` for all `long` | Fooled by adversarial composites | Use a base set certified for the domain |
| Thinking bases must be prime | Unnecessary restriction | Special base sets can include composites |
| Testing base `2` `k` times and claiming `4^-k` | Not independent | Sample bases independently |
| Generating random bases via `rnd.nextLong()%n` | Negative/biased/out-of-range | Use rejection sampling |
| Using predictable seeded `Random` against adversaries | Adversary predicts base schedule | Use `SecureRandom` |
| Calling probable prime a mathematical proof | Overstates probabilistic contract | Distinguish probable / deterministic / certificate |
| Applying 64-bit bases to `n>2^64` | No guarantee | Use another algorithm/base set |
| Forgetting signed `long` cannot hold `n≥2^63` | Mishandles domain | Use `BigInteger` or proper unsigned math |
| Using `Math.sqrt(n)` in floating-point comparisons | Boundary rounding bugs | Use `d≤n/d` in trial division |
| Trusting small tests to prove all inputs | Misses large counterexamples | Combine testing with proven base-set bounds |

## 14. Choosing Bases Based on Problem Requirements

### Scenario A — `n` Bounded by a Small Limit

If `n≤10^6` and queries are numerous over the same range, the **Sieve of Eratosthenes** is usually best: build `isPrime[x]` once and answer in `O(1)` per query. For just a few small `n`, trial division suffices and is easy to debug.

### Scenario B — Positive Signed `long`

Use Miller–Rabin with a base set sufficient for 64-bit numbers and overflow-free `mulMod` (or `BigInteger` as here). Conclusions are **deterministic prime/composite** across the supported domain, not merely probable prime.

For millions of high-throughput queries, benchmark `BigInteger` against optimized `mulMod`/Montgomery multiplication, while **never trading arithmetic correctness for speed**.

### Scenario C — Multi-Hundred/Thousand-Bit `BigInteger`

Use probabilistic testing with sufficient rounds and a strong RNG, or a trusted library. When **independently verifiable primality certificates** are required, use a certificate-generating algorithm/tool rather than just running Miller–Rabin.

### Scenario D — Security Requirements or Adversarial Inputs

Keep these distinctions sharp:
- A **composite rejected by a witness** is a certain conclusion.
- A number **passing `k` random bases** has only a probabilistic guarantee predicated on unpredictable, independent, uniform sampling.
- A number **within a domain with a certified deterministic base set** is proved prime upon passing that set.

Never use an uncertified fixed schedule like "the first `k` primes," and never claim independent error bounds when using a publicly seeded PRNG in adversarial scenarios.

## 15. Practice Exercises with Answers

**Exercise 1 — Definition.** Is `n=1` prime?

*Answer:* No. Primes must be greater than `1`.

**Exercise 2 — Even numbers.** Why is `2` a special case?

*Answer:* `2` is the only even prime; all even integers `>2` are divisible by `2`.

**Exercise 3 — Decomposition.** Write `n−1=2^s d` for `n=41`.

*Answer:* `40=2^3×5`, so `s=3, d=5`.

**Exercise 4 — Decomposition.** For `n=97`, what are `s` and `d`?

*Answer:* `96=2^5×3`, so `s=5, d=3`.

**Exercise 5 — Hand trace.** For `n=21, a=2`, what is `x_0=2^5 mod 21`?

*Answer:* `11`, followed by squaring `11² mod 21=16`. Neither `1` initially nor `20` appears, so `a=2` is a witness.

**Exercise 6 — Pass condition.** If `a^d mod n=1` on the first check, can we conclude `n` is prime?

*Answer:* Not yet. We only know this base does not reject `n`.

**Exercise 7 — `−1` condition.** If a squaring step in the chain hits `n−1` before `1`, does the base prove compositeness?

*Answer:* No; this matches prime behavior, so the base passes.

**Exercise 8 — Nontrivial square root.** If `x^2≡1 mod n` with `x≠±1 mod n`, what follows?

*Answer:* `n` cannot be prime, since modulo a prime only `±1` square to `1`.

**Exercise 9 — Carmichael.** Why doesn't `2^560 mod 561=1` prove `561` is prime?

*Answer:* `561` is a Carmichael composite; the Fermat test is weaker than Miller–Rabin.

**Exercise 10 — Strong pseudoprime.** `2047` passes base `2`, while base `3` proves it composite. Could you call `2047` a guaranteed prime after one base-2 round?

*Answer:* You can only say "not detected by base `2`"; you cannot conclude it is prime.

**Exercise 11 — Multiple bases.** Why aren't bases `2` and `3` enough for all `n`?

*Answer:* Composite `1,373,653` passes both bases yet is rejected by base `5`.

**Exercise 12 — Prime bases.** Must base `325` be prime to be used in the test?

*Answer:* No. What matters is the domain coverage of the base set, not primality of individual bases.

**Exercise 13 — Domain.** What is the largest `n` supported by a function taking positive signed `long n`?

*Answer:* `Long.MAX_VALUE=2^63−1=9223372036854775807`. Supporting unsigned `n≥2^63` requires different representation/arithmetic.

**Exercise 14 — Error bound.** If 10 valid bases are sampled independently and uniformly for an odd composite `n`, what is the bound on passing all of them?

*Answer:* At most `(1/4)^{10}=1/1,048,576` in the probabilistic model described.

**Exercise 15 — Repeated base.** Does testing base `2` ten times earn the `4^{-10}` bound?

*Answer:* No, ten runs of the same base are not independent.

**Exercise 16 — Base divisible by `n`.** If `a mod n=0`, is `a` a witness?

*Answer:* No. Skip this base; never interpret it as evidence of primality.

**Exercise 17 — Overflow.** Why can `(a*b)%n` fail in Java `long` even when `a,b<n`?

*Answer:* `a*b` can overflow `Long.MAX_VALUE` **before** taking modulo; `BigInteger` or safe `mulMod` is needed.

**Exercise 18 — API.** Does `BigInteger.isProbablePrime(certainty)` provide a mathematical certificate?

*Answer:* No. Its API name and contract specify probable primality with corresponding confidence.

**Exercise 19 — 64-bit.** Why aren't the seven bases `2,3,5,7,11,13,17` sufficient for all 64-bit integers?

*Answer:* Composite `341550071728321` passes all seven; a proven domain-covering base set is needed.

**Exercise 20 — Oracle.** Why isn't testing `20,001` small integers enough to prove there are no bugs at `10^18`?

*Answer:* Overflow and base-coverage bugs only surface at large values; adversarial tests and proven base-set bounds are essential.

**Exercise 21 — Production.** Should an application generating multi-hundred-bit RSA primes call `isPrimeDeterministic(long n)`?

*Answer:* No; signed `long` cannot hold `n`. Use `BigInteger`, large random generation, appropriate primality checks/certificates, and vetted cryptographic procedures. This lesson is not an RSA key generator.

**Exercise 22 — Choosing an algorithm.** If you need to mark all primes from `1` to one million, should you call Miller–Rabin one million times?

*Answer:* The Sieve of Eratosthenes is generally better for a contiguous range, building once for fast lookups.

## 16. Pre-Submission Checklist

1. **Determine the domain of `n`:** negative, `0,1,2`, even, signed `long`, or `BigInteger`.
2. **Decompose `n−1` accurately** into `2^s·d` with `d` odd; handle `n≤2` first.
3. **Use `modPow`**, never computing full integer powers.
4. **Never use direct `long` multiplication** when squaring modulo large `n`.
5. **Know witness semantics:** `true` = proved composite; `false` for one base = inconclusive.
6. **Never equate "passed one base" with "prime"**.
7. **Pick bases matching your goal:** independent random bases for probabilistic; certified set for bounded deterministic checks.
8. **Do not confuse the 7 specialized bases** with the first 7 primes.
9. **Watch out for `a mod n=0`**, which is an uninformative base.
10. **Never apply the 64-bit base set to out-of-range `BigInteger`s** without a proven guarantee.
11. **Pre-filter small primes** to save work and handle small boundaries.
12. **Label probabilistic results "probably prime"**; never advertise them as certificates.
13. **Test small integers with trial division**, plus structured large composites and strong pseudoprimes.
14. **In production needing strong assurance**, use vetted algorithms/libraries, verify domains, and benchmark before optimizing.

## Key Takeaways

- Miller–Rabin uses `n−1=2^s d` and the chain `a^d,a^{2d},...,a^{2^s d} (mod n)`.
- For prime `n`, either `a^d≡1` or some `a^{2^r d}≡−1` must appear before the chain reaches `1`. Any violating base is a **witness proving compositeness**.
- A composite can **fool one or more bases**, so base selection determines reliability.
- **`k` uniform, independent random bases** give an error bound of at most `4^{-k}` for an odd composite; this does **not** hold for arbitrary fixed base lists.
- The specialized set `{2,325,9375,28178,450775,9780504,1795265022}` suffices for **deterministic primality testing below `2^64`** with accurate modular arithmetic; the Java program covers **positive `n` in signed `long`**.
- `BigInteger.modPow` and `BigInteger.multiply(...).mod(...)` prevent `long` overflow.
- Independent verification covers **20,001 small values and 3,000 large odd composites**, plus strong pseudoprime counterexamples. It confirms implementation behavior on tested cases, **without replacing the mathematical proof of the base set**.
