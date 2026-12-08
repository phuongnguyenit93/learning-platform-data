# NTT and Requirements on the Modulus and Roots of Unity

**NTT (Number Theoretic Transform)** is a Fourier-like transform computed entirely in **modular arithmetic**. Rather than using complex numbers and tolerating floating-point rounding error as in real/complex FFT, NTT uses **roots of unity** of exact order in a finite field to turn **polynomial multiplication** from quadratic convolution into near-linear transforms.

The most important takeaway in **"NTT and Requirements on the Modulus and Roots of Unity"** (part of **Polynomials and Transforms** in Computer Science Algorithms) is not memorizing a butterfly snippet. The core issue is understanding **why you cannot pick an arbitrary modulus**: there must exist a root of unity whose order equals the transform length, and division by the transform length in the inverse transform must be valid. Only when these algebraic conditions hold do the forward NTT, inverse NTT, and convolution theorem work.

This lesson progresses from polynomial definitions, convolution, finite fields, n-th primitive roots of unity, primitive-root checks, the famous modulus **`998244353 = 119·2^23+1`**, radix-2 NTT with bit-reversal, the inverse formula, length limits, correctness proofs, handling negative/`long` coefficients, up to **CRT for recovering exact integer convolution**. The Java 17+ program at the end has been tested across 14,641 exhaustive polynomial pairs, 1,500 seeded pairs, and 500 direct DFT cross-checks.

## 1. The Polynomial Multiplication Problem

Given two polynomials:

~~~text
A(x) = a[0] + a[1]x + ... + a[n-1]x^(n-1).
B(x) = b[0] + b[1]x + ... + b[m-1]x^(m-1).
~~~

The product `C(x)=A(x)B(x)` has coefficients:

~~~text
c[k] = sum of a[i]*b[j] over all i+j=k.

If both coefficient arrays are non-empty:
number of result coefficients = n+m-1.
~~~

This is **linear convolution**. A naive implementation uses two loops over `i` and `j`, updating `c[i+j]`, taking **O(nm)** modular multiplications and additions.

When n and m are around one million, direct multiplication evaluates a massive number of pairs. NTT converts polynomials into **point-values at special points**, multiplies corresponding values pointwise, and transforms back to recover coefficients.

## 2. A Small Convolution Example

With:

~~~text
A(x)=1+2x+3x².
B(x)=4+5x.

c[0]=1*4=4.
c[1]=1*5+2*4=13.
c[2]=2*5+3*4=22.
c[3]=3*5=15.

C=[4,13,22,15].
~~~

Modulo `998244353`, all these coefficients are smaller than the modulus, so modular representation leaves them unchanged. NTT and schoolbook multiplication must yield **the exact same `[4,13,22,15]`**.

However, if negative coefficients are present—e.g., `A=[1,−2,3]`, `B=[−4,5]`—the exact integer result is `[−4,13,−22,15]`. Modulo `998244353`, the canonical non-negative result is:

~~~text
[998244349, 13, 998244331, 15].
~~~

**Modular NTT does not return original negative integers directly**; it returns representatives in `[0,p−1]`. When exact unreduced integers are needed, you need magnitude bounds or multiple moduli via CRT, covered later.

## 3. Finite Fields Are the Foundational Requirement

When `p` is **prime**, the set of residues:

~~~text
F_p = {0,1,2,...,p-1}
~~~

forms a **finite field**: addition, subtraction, and multiplication are defined modulo p, and every non-zero element has a multiplicative inverse.

The multiplicative group of non-zero elements, denoted `F_p^×`, has **p−1 elements** and is **cyclic**. Hence there exists a **generator (primitive root modulo p)** `g` such that every non-zero element is a power of `g`.

Because of this structure, we can construct roots of unity of exact order n, divide by n via modular inversion modulo p, and prove the orthogonality identity required for NTT.

Distinguish an **arbitrary modulus** from a **prime modulus**. Modulo a composite number m, residues generally **do not form a field**; non-zero elements may lack inverses, and merely checking that a number has multiplicative order n is insufficient to validate standard inverse DFT formulas.

## 4. What Is an n-th Root of Unity?

In `F_p`, an element `ω` is an **n-th root of unity** if:

~~~text
ω^n ≡ 1 (mod p).
~~~

That condition alone is **insufficient**. For example, `ω=1` satisfies `ω^n=1` for all n, yet carries no information to distinguish the n transform positions.

We require `ω` to be a **primitive n-th root of unity**: its multiplicative order must be **exactly n**. That is:

~~~text
ω^n = 1 (mod p),
and ω^k != 1 (mod p) for all 1 <= k < n.
~~~

When n is a power of 2 and `n>1`, given `ω^n=1` it suffices to verify `ω^(n/2) != 1` to prove exact order n. For general n, check `ω^(n/q) != 1` for every distinct prime divisor `q` of n.

**A primitive n-th root of unity differs from a primitive root (generator) g**: `g` has order `p−1`, whereas `ω` typically has smaller order n derived from `g`. Do not treat the two terms as interchangeable.

## 5. Condition for a Primitive n-th Root of Unity to Exist

Because `F_p^×` is cyclic of order `p−1`, an element of exact order n exists **if and only if**:

~~~text
Does n divide p−1? Check carefully:
Correct condition: (p−1) % n == 0.
i.e.: n | (p−1).
~~~

In other words, **n must be a divisor of `p−1`**, not `p−1` dividing n.

If `n | (p−1)` and `g` is a primitive root modulo p, set:

~~~text
ω_n = g^((p−1)/n) mod p.
~~~

Then `ω_n` has exact order n. Proof: `g` has order `p−1`, so `g^d` has order `(p−1)/gcd(p−1,d)`. Setting `d=(p−1)/n` gives exact order n.

Since `n≤p−1<p`, n is non-zero modulo p, so **n has a modular inverse modulo p**. This is essential for inverse NTT, which multiplies by `n^(−1)`.

## 6. Why Is `998244353` Ideal for NTT?

The standard competitive-programming / algorithmic modulus:

~~~text
p = 998244353 (prime).

p−1 = 998244352
    = 119 * 2^23
    = 7 * 17 * 2^23.
~~~

Therefore all sizes `n=1,2,4,8,...,2^23` divide `p−1`. Radix-2 NTT supports **lengths up to `2^23 = 8,388,608`** with this modulus.

A primitive root of `F_p^×` is:

~~~text
g = 3.
~~~

For radix-2 NTT of length `n=2^k`, set `ω_n=3^((p−1)/n) mod p`. Only use `n≤2^23`. You cannot run radix-2 NTT of length `2^24` with this modulus and standard formula, because `2^24` does not divide `p−1`.

Note that this is an **algebraic limit**, not a memory limit. On low-RAM systems, allocating two arrays of size `2^23` plus scratch arrays can be demanding; production code must enforce memory and input-length limits as well.

## 7. Proving `g=3` Is a Primitive Root

In a cyclic group of order `p−1`, an element `g` has order `p−1` when:

~~~text
g^(p−1) = 1 (mod p)

and for every prime divisor q of p−1:
g^((p−1)/q) != 1 (mod p).
~~~

Here:

~~~text
p−1=2^23*7*17.
Distinct prime divisors: {2,7,17}.
~~~

Hence it suffices to verify:

~~~text
3^((p−1)/2)  != 1 (mod p).
3^((p−1)/7)  != 1 (mod p).
3^((p−1)/17) != 1 (mod p).
3^(p−1)       = 1 (mod p).
~~~

The Java program verifies these exact checks via **`modPow`**. When validating a candidate generator `g` for another prime modulus, you must factor **`p−1` completely** and test every distinct prime factor. Never conclude `g` is a primitive root just because `g^n=1` for some n.

## 8. Can `1,000,000,007` Support Long Radix-2 NTT?

`1,000,000,007` is another ubiquitous prime in programming, yet:

~~~text
1,000,000,007 − 1 = 1,000,000,006
                  = 2 * 500,000,003.
~~~

The largest power of 2 dividing `p−1` is merely **`2^1`**. Thus for `p=1,000,000,007`, primitive roots of order 1 or 2 exist, **but no primitive roots of order 4, 8, 16, ... exist**.

If two polynomials require length-8 NTT, you cannot keep this modulus and merely pick a different `g`; the divisibility condition `n | (p−1)` **fails**.

Alternatives:

- Use one or more **NTT-friendly moduli**, then reconstruct modulo `10^9+7` via CRT or another proven method.
- Use naive polynomial multiplication if sizes are small.
- Choose another convolution technique matching precision and domain requirements.

Do not confuse a "nice, popular prime" with one that supports arbitrary power-of-2 NTT sizes.

## 9. Hand-Computable Primitive Root Example: Modulo 17

To see the mechanics before scaling up to large moduli, consider:

~~~text
p=17 (prime).
p−1=16.
g=3 is a primitive root modulo 17.

Choose n=8.
ω = 3^((17−1)/8) = 3² = 9 (mod 17).
~~~

Check:

~~~text
9^2 = 81 ≡ 13 (mod17).
9^4 ≡ 13² = 169 ≡ 16 (mod17).
9^8 ≡ 16² = 256 ≡ 1 (mod17).
~~~

Since `ω^8=1` and `ω^4=16≠1`, 9 has exact order 8. For `n=4`, `ω_4=3^4=13`; on `[1,2,3,4]`, DFT modulo 17 using `ω_4` gives:

~~~text
A[0]=10.
A[1]=6.
A[2]=15.
A[3]=7.
~~~

Every calculation uses addition/multiplication modulo 17, with zero complex numbers. `p=17` is convenient for learning, but `p−1` only has `2^4`, limiting radix-2 NTT to `n=16`—far too small for large polynomials.

## 10. Forward NTT Formula

Given an array `a` of length n and a primitive n-th root of unity `ω` modulo p, forward NTT is defined as:

~~~text
A[k] = Σ a[j] * ω^(j*k) (mod p)
       for j=0..n−1, k=0..n−1.
~~~

This is the DFT over `F_p`. The evaluation points are the powers of `ω`:

~~~text
A[k] = a(ω^k),
where a(x)=Σ a[j] x^j.
~~~

The sequence `[1,ω,ω²,...,ω^(n−1)]` contains **n distinct elements** because `ω` has exact order n. Picking `ω=1` collapses all evaluation points onto 1, making it impossible to recover the coefficients from those values.

Evaluating the definition directly costs O(n²) modular operations. The radix-2 butterfly algorithm exploits symmetries among powers of `ω` to reduce this to **O(n log n)**.

## 11. Inverse NTT and the `n^(−1)` Factor

Inverse NTT recovers coefficients `a[j]` from evaluations `A[k]`:

~~~text
a[j] = n^(-1) *
       Σ A[k] * ω^(-j*k) (mod p),
       for k=0..n−1.
~~~

In `F_p`, since `p ∤ n`, n has a modular multiplicative inverse modulo p. By Fermat's Little Theorem:

~~~text
n^(-1) ≡ n^(p−2) (mod p).
ω^(-1) ≡ ω^(p−2) (mod p).
~~~

That is why the program calls **`modPow(n, MOD−2)`** and, for inverse butterflies, **`modPow(omega, MOD−2)`**.

Forgetting **`n^(-1)`** at the end of inverse NTT scales the result by n instead of restoring the original coefficients. Reusing forward `ω` in both transforms without inverting it also fails to restore the input.

## 12. Proof of Invertibility via Orthogonality

Substitute the forward NTT formula into the inverse NTT:

~~~text
reconstructed[j]
 = n^(-1) * Σ_k A[k] * ω^(-j*k)
 = n^(-1) * Σ_t a[t] * Σ_k ω^((t−j)*k).
~~~

If `t=j`, the inner sum equals n because every term is 1.

If `t≠j`, set `z=ω^(t−j)`. Since `ω` has **exact order n**, `z≠1` while `z^n=1`. In the **field** `F_p`, `1−z≠0` is invertible. The geometric sum evaluates to:

~~~text
1+z+z²+...+z^(n−1)
 = (1−z^n)/(1−z)
 = 0.
~~~

Thus every coefficient `a[t]` with `t≠j` cancels out, while `a[j]` is multiplied by n and then `n^(-1)`, returning `a[j]` identically.

This proof clarifies **both requirements**: `ω` must have exact order n so coefficients don't mix, and n must be invertible to divide by n. Over a prime modulus with `n | (p−1)` and primitive `ω`, both hold automatically.

## 13. Composite Moduli Require Extra Care

Modulo a composite number, residues do not form a field, and non-zero elements can be **zero divisors**. Thus dividing by `1−z` in the geometric series argument is no longer automatically valid.

Example:

~~~text
m=15.
z=4 has exact multiplicative order 2 modulo 15:
4² ≡ 1 (mod15), 4 != 1.

Yet 1+4=5 != 0 (mod15).
~~~

Even though length 2 is invertible modulo 15 (since `gcd(2,15)=1`), orthogonality still fails if you only pick an arbitrary element of order 2. Over composite rings, one needs **principal roots of unity** and stronger ring conditions to guarantee orthogonal sums.

This lesson and its Java code deliberately use **field `F_p` for prime p**, where `n | (p−1)` with a primitive root resolves everything cleanly.

## 14. Convolution Theorem: Multiply Pointwise, Then Invert

For polynomials `A(x)` and `B(x)` with `C(x)=A(x)B(x)`, at every point `t`:

~~~text
C(t) = A(t) * B(t).
~~~

Because NTT is **polynomial evaluation** at `ω^k`, we get:

~~~text
NTT(C)[k] = NTT(A)[k] * NTT(B)[k] (mod p).
~~~

Multiply two polynomials via:

~~~text
1. Pad a and b to the same valid length N.
2. Fa = NTT(a).
3. Fb = NTT(b).
4. Fc[k] = Fa[k]*Fb[k] mod p.
5. c = INTT(Fc).
6. Return the first L coefficients of c.
~~~

When N is large enough to hold all product terms, circular wrap-around cannot occur. The output is **linear convolution modulo p**.

## 15. Why Zero-Pad to `N ≥ n+m−1`?

Length-N NTT on length-N vectors actually computes multiplication in the polynomial ring modulo **`x^N−1`**. If the product has degree `≥N`, high-degree terms **wrap around** to low indices:

~~~text
x^N ≡ 1 (mod x^N−1).
~~~

Therefore choose `N≥L`, where `L=n+m−1` for two non-empty polynomials, keeping the product degree strictly below N.

Simple selection rule:

~~~text
L = length(a)+length(b)-1.
N = smallest power of 2 such that N >= L.
~~~

If `L=4`, `N=4`; if `L=5`, `N=8`. Simply using `N=max(length(a),length(b))` is wrong.

The code computes L using **`long`** arithmetic before casting to `int`, and rejects `L>2^23`. If either array is empty, the API treats it as zero and returns an empty array rather than attempting size-0 NTT.

## 16. Radix-2 NTT Butterfly

Split the DFT sum into even and odd indices:

~~~text
E[k] = NTT of a[0],a[2],a[4],...
O[k] = NTT of a[1],a[3],a[5],...
~~~

For a primitive N-th root `ω`:

~~~text
A[k]       = E[k] + ω^k * O[k].
A[k+N/2]   = E[k] − ω^k * O[k].
~~~

A **butterfly** takes `u` and `v` scaled by twiddle factor `w`, producing:

~~~text
newLeft  = (u+v) mod p.
newRight = (u−v) mod p.
~~~

Both outputs share the `w*v` product. Because each stage costs O(N) across `log2 N` stages, total NTT runtime is **O(N log N)**.

For inverse NTT, use `ω^(−1)` and scale by `N^(−1)` at the end. The butterfly structure is identical, differing only in root direction. Never flip signs ad hoc; always follow the transform direction definition.

## 17. Bit-Reversal Before Butterfly Stages

Iterative **decimation-in-time** (DIT) radix-2 NTT uses **bit-reversal permutation** so butterfly groups at every stage update in place.

For `N=8`, indices have 3 bits:

~~~text
i    binary      3-bit rev    new index
0    000         000          0
1    001         100          4
2    010         010          2
3    011         110          6
4    100         001          1
5    101         101          5
6    110         011          3
7    111         111          7
~~~

The Java code swaps `a[i]` and `a[j]` only when `i<j` so pairs aren't swapped twice. It then runs stages for group lengths `len=2,4,8,...,N`.

Omitting bit-reversal while keeping this DIT butterfly loop breaks correspondence with the original-order DFT. A DIF (decimation-in-frequency) layout uses a different order, requiring consistent design across forward, inverse, and permutation placement.

## 18. Selecting `ω` for Each Stage

At each stage processing power-of-2 blocks of length `len`, we need a primitive root of **exact order `len`**:

~~~text
omegaLen = g^((p−1)/len) mod p.
~~~

Inside each block:

~~~text
w = 1.
for j=0..len/2−1:
    u = a[start+j].
    v = w*a[start+j+len/2] mod p.

    a[start+j]       = (u+v) mod p.
    a[start+j+len/2] = (u−v) mod p.

    w = w*omegaLen mod p.
~~~

For inverse NTT, replace `omegaLen` with its **modular inverse modulo p**, implemented via `modPow(omegaLen, p−2)`. Precomputing root/twiddle tables optimizes repeated calls for the same N, though this educational version favors clarity and correctness.

Across the transform, each stage has `N/len` blocks of `len/2` butterflies, totaling `N/2` butterflies per stage. Across `log2 N` stages, complexity is `O(N log N)`.

## 19. Java Arithmetic Safety with Modulus `998244353`

The chosen modulus is below `2^31`. For `u,v∈[0,p)`, their maximum sum is `2(p−1)`:

~~~text
2*(998244353−1)
 = 1996488704
 < Integer.MAX_VALUE = 2147483647.
~~~

Thus **`int sum=u+v`** cannot overflow, and subtracting p when `sum≥p` normalizes it. The difference `u−v` lies in `[−(p−1),p−1]`, fitting in `int`; adding p if negative normalizes it.

By contrast, **`w * a[right]`** approaches `10^18`, exceeding `int` yet **remaining well under `Long.MAX_VALUE ≈ 9.22·10^18`**. Therefore the code widens operands to `long` before multiplying, reduces `% MOD`, and casts back to `int`:

~~~java
int v = (int) (w * a[right] % MOD);
int sum = u + v;
if (sum >= MOD) sum -= MOD;
int diff = u - v;
if (diff < 0) diff += MOD;
~~~

Never multiply two `int`s before `% MOD`, as `int` overflows immediately. When changing `MOD` to another prime, **re-verify safety bounds** for both `int` addition and `long` multiplication rather than assuming these properties still hold.

## 20. Negative Coefficients, `long` Inputs, and Output Meaning

The API accepts **`long[]`** for both polynomials, including `Long.MIN_VALUE` and `Long.MAX_VALUE`. Before NTT, each coefficient is normalized:

~~~java
(int) Math.floorMod(coefficient, (long) MOD)
~~~

This never overflows on negative inputs, unlike `Math.abs(Long.MIN_VALUE)`. Internal working arrays use **`int[]`** because all residues stay in `[0,MOD)`.

Outputs are always **coefficients modulo 998244353** as canonical `int`s, not unreduced products of `long` coefficients.

Example:

~~~text
A=[1,-2,3], B=[-4,5].
Exact integer product=[-4,13,-22,15].
NTT modulo MOD returns:
[998244349,13,998244331,15].
~~~

If signed integer `c[k]` values are needed, never blindly treat every residue above `MOD/2` as negative **without a proven magnitude bound**. Full recovery requires enough information, especially if `c[k]` can exceed `MOD` multiple times.

## 21. Complete Java 17+ Program

**`NttRootsLesson.java`** implements the full workflow:

- **`modPow`:** modular exponentiation using `long` multiplication, safe for fixed modulus `998244353`.
- **`requireNttLength`:** checks N is a power of 2, `1≤N≤2^23`, and `N | (p−1)`.
- **`transform`:** in-place forward/inverse NTT with bit-reversal and `len=2..N` butterflies; inverse uses inverse `omega` and divides by N via `N^(p−2)`.
- **`convolution`:** takes two `long[]` arrays, normalizes coefficients, zero-pads, runs two forward NTTs, multiplies pointwise, runs inverse NTT, and returns `n+m−1` coefficients.
- **`schoolbookOracle`:** independent O(nm) multiplier for verification.
- **`directDft`:** computes O(N²) DFT by definition without butterflies to cross-check both forward and inverse NTT.
- **`checkPrimitiveRoots`:** verifies `998244353−1=119·2^23`, checks `g=3` is a primitive root via prime factors `{2,7,17}`, and confirms `ω` has exact order `2^k` for `k=0..23`.
- **`verify`:** tests exhaustive polynomial pairs, seeded `long` inputs, direct DFT, extreme values, and invalid inputs.

The code assumes the mathematical fact that **`998244353` is prime**; generator checks use the known factorization of `p−1` for this modulus. Do not treat `requireNttLength` as a primality test for arbitrary user-supplied moduli.

~~~java
import java.util.*;

public final class NttRootsLesson {
    public static final int MOD = 998244353;
    public static final int GENERATOR = 3;
    public static final int MAX_LOG = 23;
    public static final int MAX_SIZE = 1 << MAX_LOG;

    private NttRootsLesson() { }

    private static long modPow(long base, long exponent) {
        long x = Math.floorMod(base, (long) MOD);
        long answer = 1;
        while (exponent > 0) {
            if ((exponent & 1L) != 0) {
                answer = answer * x % MOD;
            }
            exponent >>>= 1;
            if (exponent > 0) {
                x = x * x % MOD;
            }
        }
        return answer;
    }

    private static void requireNttLength(int n) {
        if (n < 1 || n > MAX_SIZE || (n & (n - 1)) != 0
                || (MOD - 1) % n != 0) {
            throw new IllegalArgumentException(
                    "NTT length must be power of two <= 2^23");
        }
    }

    private static void transform(int[] a, boolean inverse) {
        int n = a.length;
        requireNttLength(n);

        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >>> 1;
            while ((j & bit) != 0) {
                j ^= bit;
                bit >>>= 1;
            }
            j ^= bit;
            if (i < j) {
                int t = a[i];
                a[i] = a[j];
                a[j] = t;
            }
        }

        for (int len = 2; len <= n; len <<= 1) {
            int half = len >>> 1;
            long omega = modPow(GENERATOR, (MOD - 1L) / len);
            if (inverse) {
                omega = modPow(omega, MOD - 2L);
            }
            for (int start = 0; start < n; start += len) {
                long w = 1;
                for (int j = 0; j < half; j++) {
                    int left = start + j;
                    int right = left + half;
                    int u = a[left];
                    int v = (int) (w * a[right] % MOD);

                    int sum = u + v;
                    if (sum >= MOD) sum -= MOD;
                    int difference = u - v;
                    if (difference < 0) difference += MOD;

                    a[left] = sum;
                    a[right] = difference;
                    w = w * omega % MOD;
                }
            }
        }

        if (inverse) {
            long invN = modPow(n, MOD - 2L);
            for (int i = 0; i < n; i++) {
                a[i] = (int) (a[i] * invN % MOD);
            }
        }
    }

    public static int[] convolution(long[] a, long[] b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException("null coefficient array");
        }
        if (a.length == 0 || b.length == 0) {
            return new int[0];
        }

        long required = (long) a.length + b.length - 1;
        if (required > MAX_SIZE) {
            throw new IllegalArgumentException(
                    "convolution needs NTT length beyond 2^23");
        }
        int n = 1;
        while (n < required) n <<= 1;

        int[] fa = new int[n];
        int[] fb = new int[n];
        for (int i = 0; i < a.length; i++) {
            fa[i] = (int) Math.floorMod(a[i], (long) MOD);
        }
        for (int i = 0; i < b.length; i++) {
            fb[i] = (int) Math.floorMod(b[i], (long) MOD);
        }

        transform(fa, false);
        transform(fb, false);
        for (int i = 0; i < n; i++) {
            fa[i] = (int) ((long) fa[i] * fb[i] % MOD);
        }
        transform(fa, true);
        return Arrays.copyOf(fa, (int) required);
    }

    private static int[] schoolbookOracle(long[] a, long[] b) {
        if (a.length == 0 || b.length == 0) return new int[0];
        int[] result = new int[a.length + b.length - 1];
        for (int i = 0; i < a.length; i++) {
            long x = Math.floorMod(a[i], (long) MOD);
            for (int j = 0; j < b.length; j++) {
                long y = Math.floorMod(b[j], (long) MOD);
                long exactWithinLong = result[i + j] + x * y;
                result[i + j] = (int) (exactWithinLong % MOD);
            }
        }
        return result;
    }

    private static void checkConvolution(long[] a, long[] b) {
        int[] actual = convolution(a, b);
        int[] expected = schoolbookOracle(a, b);
        if (!Arrays.equals(actual, expected)) {
            throw new AssertionError("convolution mismatch: a="
                    + Arrays.toString(a) + " b=" + Arrays.toString(b)
                    + " actual=" + Arrays.toString(actual)
                    + " expected=" + Arrays.toString(expected));
        }
        for (int value : actual) {
            if (value < 0 || value >= MOD) {
                throw new AssertionError("coefficient not normalized");
            }
        }
    }

    private static long[] ternaryArray(int code, int length) {
        long[] values = {-1, 0, 2};
        long[] result = new long[length];
        for (int i = 0; i < length; i++) {
            result[i] = values[code % 3];
            code /= 3;
        }
        return result;
    }

    private static int[] directDft(int[] input, boolean inverse) {
        int n = input.length;
        long omega = modPow(GENERATOR, (MOD - 1L) / n);
        if (inverse) omega = modPow(omega, MOD - 2L);
        long invN = inverse ? modPow(n, MOD - 2L) : 1;
        int[] output = new int[n];
        for (int k = 0; k < n; k++) {
            long total = 0;
            for (int j = 0; j < n; j++) {
                long exponent = ((long) j * k) % n;
                long term = input[j] * modPow(omega, exponent) % MOD;
                total = (total + term) % MOD;
            }
            output[k] = (int) (total * invN % MOD);
        }
        return output;
    }

    private static void checkPrimitiveRoots() {
        if (MOD - 1L != 119L * (1L << MAX_LOG)) {
            throw new AssertionError("wrong modulus factorization");
        }
        if (modPow(GENERATOR, MOD - 1L) != 1) {
            throw new AssertionError("generator not in group");
        }
        for (int primeDivisor : new int[] {2, 7, 17}) {
            if (modPow(GENERATOR, (MOD - 1L) / primeDivisor) == 1) {
                throw new AssertionError("generator not primitive");
            }
        }
        for (int log = 0; log <= MAX_LOG; log++) {
            int n = 1 << log;
            long omega = modPow(GENERATOR, (MOD - 1L) / n);
            if (modPow(omega, n) != 1
                    || (n > 1 && modPow(omega, n / 2) == 1)) {
                throw new AssertionError("root has wrong order: n=" + n);
            }
        }
        if ((1_000_000_007 - 1) % 8 == 0) {
            throw new AssertionError("unexpected 8th root over 1e9+7");
        }
    }

    private static void expectInvalid(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input accepted");
    }

    private static void verify() {
        checkPrimitiveRoots();

        List<long[]> vectors = new ArrayList<>();
        for (int length = 0; length <= 4; length++) {
            int cases = 1;
            for (int i = 0; i < length; i++) cases *= 3;
            for (int code = 0; code < cases; code++) {
                vectors.add(ternaryArray(code, length));
            }
        }
        int exhaustive = 0;
        for (long[] a : vectors) {
            for (long[] b : vectors) {
                checkConvolution(a, b);
                exhaustive++;
            }
        }

        Random random = new Random(4142026L);
        int seeded = 0;
        for (int trial = 0; trial < 1500; trial++) {
            long[] a = new long[random.nextInt(61)];
            long[] b = new long[random.nextInt(61)];
            for (int i = 0; i < a.length; i++) a[i] = random.nextLong();
            for (int j = 0; j < b.length; j++) b[j] = random.nextLong();
            checkConvolution(a, b);
            seeded++;
        }

        int directChecks = 0;
        for (int n = 1; n <= 16; n <<= 1) {
            for (int trial = 0; trial < 100; trial++) {
                int[] array = new int[n];
                for (int i = 0; i < n; i++) {
                    array[i] = random.nextInt(MOD);
                }
                int[] transformed = array.clone();
                transform(transformed, false);
                if (!Arrays.equals(transformed, directDft(array, false))) {
                    throw new AssertionError("forward NTT disagrees with DFT");
                }
                int[] restored = transformed.clone();
                transform(restored, true);
                if (!Arrays.equals(restored, array)
                        || !Arrays.equals(restored,
                                          directDft(transformed, true))) {
                    throw new AssertionError("inverse NTT disagrees with DFT");
                }
                directChecks++;
            }
        }

        checkConvolution(new long[] {Long.MIN_VALUE, Long.MAX_VALUE},
                         new long[] {Long.MAX_VALUE, Long.MIN_VALUE});
        checkConvolution(new long[] {MOD - 1L, MOD - 1L},
                         new long[] {MOD - 1L, MOD - 1L});
        checkConvolution(new long[] {1, 2, 3}, new long[] {4, 5});
        checkConvolution(new long[0], new long[] {1});
        expectInvalid(() -> convolution(null, new long[] {1}));
        expectInvalid(() -> convolution(new long[] {1}, null));
        expectInvalid(() -> transform(new int[0], false));
        expectInvalid(() -> transform(new int[3], false));

        System.out.println("Primitive root and 2^0..2^23 orders: PASS");
        System.out.println("Exhaustive polynomial pairs: "
                           + exhaustive + " PASS");
        System.out.println("Seeded polynomial pairs: "
                           + seeded + " PASS");
        System.out.println("Direct DFT and inverse checks: "
                           + directChecks + " PASS");
        System.out.println("Long extremes and invalid inputs: PASS");
    }

    public static void main(String[] args) {
        System.out.println("Modulus: " + MOD);
        System.out.println("MOD-1 = 119 * 2^23: "
                           + (MOD - 1L == 119L * (1L << MAX_LOG)));
        System.out.println("Convolution [1,2,3] x [4,5]: "
                + Arrays.toString(convolution(
                        new long[] {1, 2, 3}, new long[] {4, 5})));
        System.out.println("Negative convolution: "
                + Arrays.toString(convolution(
                        new long[] {1, -2, 3}, new long[] {-4, 5})));
        int[] example = {1, 2, 3, 4};
        transform(example, false);
        System.out.println("NTT of [1,2,3,4]: "
                           + Arrays.toString(example));
        transform(example, true);
        System.out.println("Inverse restores: "
                           + Arrays.toString(example));
        System.out.println("Max supported transform length: " + MAX_SIZE);
        verify();
    }
}
~~~

Save as **`NttRootsLesson.java`** and run on JDK 17 or newer:

~~~bash
javac NttRootsLesson.java
java NttRootsLesson
~~~

**Exact stdout from verification run:**

~~~text
Modulus: 998244353
MOD-1 = 119 * 2^23: true
Convolution [1,2,3] x [4,5]: [4, 13, 22, 15]
Negative convolution: [998244349, 13, 998244331, 15]
NTT of [1,2,3,4]: [10, 173167434, 998244351, 825076915]
Inverse restores: [1, 2, 3, 4]
Max supported transform length: 8388608
Primitive root and 2^0..2^23 orders: PASS
Exhaustive polynomial pairs: 14641 PASS
Seeded polynomial pairs: 1500 PASS
Direct DFT and inverse checks: 500 PASS
Long extremes and invalid inputs: PASS
~~~

The forward NTT of `[1,2,3,4]` and its inverse restoration directly demonstrate transform invertibility. The `PASS` lines print only after all corresponding assertions pass; any mismatch throws `AssertionError`.

## 22. Exhaustive Testing on 14,641 Polynomial Pairs

The code generates all coefficient arrays over:

~~~text
alphabet = {-1,0,2}.
length = 0..4.
~~~

Number of distinct arrays:

~~~text
3^0 + 3^1 + 3^2 + 3^3 + 3^4
 = 1+3+9+27+81
 = 121.
~~~

Taking all ordered pairs from both sets gives:

~~~text
121*121 = 14641 polynomial pairs.
~~~

Each pair is multiplied two ways: via NTT and via independent O(nm) schoolbook multiplication. Coefficient lists must match **element-for-element**, not merely by sum, checksum, or length.

This exhaustive suite covers empty polynomials, singletons, all-zeros, multiple negatives, products accumulating many terms into the same `c[k]`, and small NTT lengths 1, 2, 4, and 8. It readily exposes padding, butterfly, inverse-root, and length-slicing errors.

## 23. Testing 1,500 Seeded Pairs and 64-Bit Values

The program uses `Random(4142026L)` to generate **1,500** array pairs:

~~~text
length(a), length(b) chosen from 0..60.
a[i], b[j] = random.nextLong().
~~~

Entries span huge positive and negative values; coefficients are reduced modulo p prior to NTT. The schoolbook oracle independently reduces and accumulates safely within `long` for the fixed modulus.

In addition to random pairs, the code explicitly tests:

~~~text
[Long.MIN_VALUE,Long.MAX_VALUE]
  times
[Long.MAX_VALUE,Long.MIN_VALUE];

[MOD−1,MOD−1] times [MOD−1,MOD−1];

[1,2,3] times [4,5].
~~~

These tests confirm no unreduced `long * long` multiplication sneaks into the convolution core. All NTT results must lie in `[0,MOD)`.

## 24. Verifying NTT Against Independent Direct DFT

Comparing NTT against schoolbook tests **convolution**, but does not directly check that forward/inverse NTT matches the DFT definition. Thus the code adds **`directDft`**:

~~~text
Random normalized input sequence.
Compute transform(...,false).
Compute direct DFT via Σ a[j]*ω^(j*k).
Compare element-by-element.

Compute transform(...,true) on the NTT output.
Compare against original sequence.
Compare against direct inverse DFT formula.
~~~

Tested at `N=1,2,4,8,16`, with **100 arrays per N**, yielding `5·100 = 500` checks covering both directions.

Having two structurally distinct oracles (schoolbook convolution and O(N²) direct DFT) catches bit-reversal errors, missing `n^(-1)`, wrong stage `ω`, or sign-convention mismatches.

## 25. Conditions for Exact Integer Polynomial Multiplication

Single-modulus NTT modulo p gives each `c[k]` only **modulo p**. Whenever true integer `c[k]` can exceed p, one modulus **cannot** distinguish `c[k]` from `c[k]+p`, `c[k]−p`, etc.

To recover exact integer coefficients, use **multiple pairwise-coprime NTT-friendly primes** `p1,p2,...,pr` and recombine residues via the **Chinese Remainder Theorem (CRT)**. Set:

~~~text
M = p1*p2*...*pr.
~~~

CRT uniquely recovers one residue class modulo M. If true coefficients are **non-negative** and bounded by `0≤c[k]<M`, `c[k]` is uniquely determined. If coefficients are signed and `|c[k]|≤B`, we need **`M>2B`** to pick the unique signed representative in `[−B,B]`.

A sufficient bound on `|c[k]|` is:

~~~text
B <= min(length(a),length(b))
     * maxAbs(a)
     * maxAbs(b).
~~~

This is a coarse upper bound, computable with `BigInteger` when coefficients approach `Long.MIN_VALUE`/`Long.MAX_VALUE` to avoid overflow while estimating B. Every modulus in CRT must **individually support the chosen transform length N**—you cannot pick arbitrary primes and assume the same N works for all of them.

The current program **does not implement CRT**: its API explicitly returns convolution **modulo `998244353`**. When exact unreduced integers are required, add CRT or switch to an appropriate big-integer multiplication algorithm.

## 26. Comparing NTT and FFT

| Criterion | Complex FFT | NTT over `F_p` |
| --- | --- | --- |
| Computed values | Real / complex numbers | Residues in a finite field |
| Error behavior | Floating-point rounding error | Exact modulo p when integer ops don't overflow |
| Evaluation points | Complex roots of unity | Roots of unity of exact order N mod p |
| Radix-2 N condition | Complex roots exist for all `2^k` | Requires `2^k | (p−1)` |
| Convolution result | Typically needs rounding/error analysis | Exact result modulo p |
| Recovering large integers | Requires precision control | Multi-modulus CRT with magnitude bound |
| Radix-2 implementation | Complex add/sub/multiply butterflies | Modular add/sub/multiply butterflies |

Do not conclude NTT is always faster than FFT: actual throughput depends on implementation, hardware, data types, modular multiplication cost, and size. NTT's main algorithmic benefit is **zero transform-induced floating-point error**, traded against algebraic restrictions on modulus and length.

## 27. Common Implementation Pitfalls

1. **Picking an arbitrary prime modulus** without checking `N | (p−1)`.
2. **Choosing `ω=1`** because `ω^N=1`, ignoring the **exact order N** requirement.
3. **Confusing primitive root `g` with root of unity `ω_N`**: `g` has order `p−1`, not N.
4. **Skipping factorization of `p−1`** when proving `g` is a primitive root.
5. **Using `p=1,000,000,007` for radix-2 `N=8`**, when `p−1` is divisible only by 2.
6. **Assuming an element of order N in a composite modulus suffices**, without checking orthogonality / principal roots.
7. **Omitting `N^(-1)` in inverse NTT**, scaling results by N.
8. **Using the same `ω` direction in forward and inverse**, failing to invert to `ω^(-1)`.
9. **Not padding to `N≥lenA+lenB−1`**, producing wrapped circular convolution.
10. **Passing non-power-of-2 N** into radix-2 code.
11. **Exceeding `2^23` with modulus `998244353`**, lacking the needed N-th root.
12. **Skipping bit-reversal** with an in-place DIT butterfly loop.
13. **Using wrong twiddle factors per `len` stage**, e.g., using an N-th root without scaling its exponent.
14. **Multiplying two `int`s before `%MOD`**, overflowing `int`.
15. **Changing `MOD` to a larger value without rechecking `int sum` overflow**.
16. **Not normalizing negative coefficients** before entering butterflies.
17. **Assuming NTT returns original negative/unreduced integers** instead of residues in `[0,p)`.
18. **Not validating lengths before allocation**, risking invalid sizes or negative arithmetic.
19. **Negating `Long.MIN_VALUE` directly**, overflowing before `%`.
20. **Checking only the sum of coefficients** in convolution tests, missing mispositioned `c[k]`.
21. **Testing only convolution without testing forward/inverse DFT directly**, missing an independent oracle layer.
22. **Treating one modulus as sufficient for unbounded integer convolution** without CRT bounds.
23. **Assuming modular division is always valid** when `n` or a denominator is non-invertible.
24. **Conflating linear and circular convolution**, which have distinct padding rules.
25. **Assuming memory is negligible**, forgetting `n=2^23` allocates multi-million-element arrays.
26. **Failing to specify an empty-polynomial convention**, leading to negative `n+m−1` calculations.

## 28. Exercises and Further Exploration

**Exercise 1 — Choosing a modulus:** Compute `v2(p−1)` for `p=17`, `p=998244353`, and `p=1,000,000,007`; determine the maximum radix-2 NTT size for each.

**Exercise 2 — Root order:** For `p=17, g=3, n=8`, compute `ω=9` and verify `ω^8=1` and `ω^4≠1`. Why can't `ω=1` be used?

**Exercise 3 — Deriving `ω` from `g`:** Prove that if `g` has order `p−1` and `n | (p−1)`, then `g^((p−1)/n)` has exact order n.

**Exercise 4 — Primitive root test:** Factor `998244352` into primes and explain why checking only exponents `(p−1)/2`, `(p−1)/7`, and `(p−1)/17` suffices.

**Exercise 5 — Manual DFT:** Modulo 17 with `n=4` and `ω=13`, compute the DFT of `[1,2,3,4]` and verify `[10,6,15,7]`.

**Exercise 6 — Inverse proof:** Prove `Σω^(k·d)` equals N when `d≡0 (mod N)` and 0 otherwise, then derive the inverse NTT formula.

**Exercise 7 — Butterflies:** List the paired indices for `N=8` at `len=2,4,8` and count butterflies per stage.

**Exercise 8 — Bit-reversal:** Write out the 3-bit reversal permutation for indices `0..7` and compare against the table in Section 17.

**Exercise 9 — Padding:** Multiply `[1,2,3]` by `[4,5]`. Why is `N=4` enough while `N=2` fails? Describe the effect modulo `x^N−1`.

**Exercise 10 — Negative coefficients:** Multiply `[1,−2,3]` and `[−4,5]`, verifying integer `[−4,13,−22,15]` and NTT residues `[998244349,13,998244331,15]`.

**Exercise 11 — Exhaustive testing:** Generate all arrays of length `0..4` over `{-1,0,2}` and compare NTT against schoolbook; derive the count 14,641 yourself.

**Exercise 12 — Independent DFT:** Write the O(N²) DFT formula to compare forward/inverse against butterflies for `N=1,2,4,8,16`. Why test both directions?

**Exercise 13 — CRT:** Suppose `c[k]` is signed with `|c[k]|≤B`. Prove `M>2B` suffices for unique CRT recovery, and explain why all moduli must support length N.

**Exercise 14 — Composite modulus:** For `m=15, z=4`, show `z` has order 2 yet `1+z≠0 (mod 15)`. Which assumption of inverse NTT breaks here?

**Exercise 15 — Performance:** Time schoolbook vs. NTT across multiple sizes, including very small inputs. Explain why setup/transform overhead can make NTT slower at small n.

**Conclusion:** **NTT is not merely FFT with `%` swapped in for complex numbers.** Its foundation rests on a finite field, roots of unity of **exact order N**, and invertibility of N. With `p=998244353`, `g=3`, and `N=2^k≤2^23`, all conditions hold; radix-2 butterflies, bit-reversal, and inverse NTT multiply polynomials in **O(N log N)** exact modulo p. Whenever choosing another modulus, re-verify `n | (p−1)`, root orders, and inverses; whenever exact integers beyond one modulus are required, use CRT with an explicit magnitude bound.
