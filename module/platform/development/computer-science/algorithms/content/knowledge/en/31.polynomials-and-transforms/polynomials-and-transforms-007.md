# Choosing Length, Zero-Padding, and Avoiding Unintended Circular Convolution

In **polynomial multiplication** or **sequence convolution**, using FFT (Fast Fourier Transform) or NTT (Number Theoretic Transform) takes more than getting the transform formula right. One seemingly minor detail — **choosing the transform length N and padding with enough zeros** — determines whether transform-domain multiplication recovers the desired **linear convolution** or not.

**The single most important rule:** given two non-empty sequences of lengths n and m, their linear convolution has **n+m−1 coefficients**. To recover the entire convolution using a length-N DFT/FFT/NTT, you must guarantee:

**N ≥ n+m−1**.

In a **radix-2** implementation, N must also be a **power of 2** supported by the transform. Choose:

**N = 2^ceil(log₂(n+m−1))**,

and **right-pad both sequences with zeros** to exactly N elements. After the forward transforms, pointwise multiplication, and inverse transform, keep only the **first n+m−1 coefficients**.

If N is **too short**, FFT/NTT multiplication does not return linear convolution; it returns **circular convolution**: higher-degree coefficients **wrap around** and add onto lower-degree coefficients. This is an **algebraic error**, not a floating-point rounding issue or an NTT bug.

This lesson belongs to **Polynomials and Transforms**, covering linear vs. circular convolution, coefficient wrap-around examples, choosing N, zero-padding, NTT constraints, modular precision, a **standalone runnable Java 17+ program**, and testing techniques.

## 1. Distinguishing Three Objects: Polynomials, Sequences, and Transforms

A polynomial:

**A(x) = a₀ + a₁x + ... + aₙ₋₁x^(n−1)**

can be stored as a coefficient array:

**a = [a₀,a₁,...,aₙ₋₁]**.

Similarly:

**B(x) = b₀ + b₁x + ... + bₘ₋₁x^(m−1)**.

When multiplying the two polynomials, the degree-k coefficient of `C(x)=A(x)B(x)` is:

**cₖ = Σ aᵢbⱼ, over i+j=k**.

Because `i` ranges over `0..n−1` and `j` over `0..m−1`, the maximum sum `i+j` is **n+m−2**. Thus C has at most **n+m−1 coefficients**, indexed `k=0..n+m−2`.

When using NTT or FFT, we temporarily embed A and B into two vectors of **length N**. Crucially, a length-N transform inherently performs index arithmetic **modulo N**. Only when **N is large enough** does modular index addition match ordinary index addition in linear convolution.

### Array Length vs. Actual Polynomial Degree

An array may have trailing zeros, e.g., `a=[1,2,0,0]` still represents `1+2x`. If optimizing, trailing zeros can be trimmed before picking N as long as the problem allows changing length conventions. However, **never drop non-zero coefficients** or shift coefficient positions.

A common code contract is: every input slot represents a coefficient position; for `n,m>0`, the output returns **exactly `n+m−1` elements**, including any trailing zeros.

## 2. Linear Convolution: Formula and Example

Given `a` of length n and `b` of length m, **linear convolution** is defined as:

**c[k] = Σ a[i]·b[k−i]**

summed over all indices where both `i` and `k−i` are in bounds.

Output length:

**R = n+m−1** when `n>0` and `m>0`.

If either array is empty, the code in this lesson defines linear convolution as an **empty array**. This is a convenient API convention, distinct from representations that track the zero polynomial's degree explicitly.

### Example A(x) and B(x)

~~~text
a = [1, 2, 3]           A(x) = 1 + 2x + 3x^2
b = [4, 5, 6]           B(x) = 4 + 5x + 6x^2
~~~

Multiply degree by degree:

- `c[0]=1·4=`**4**.
- `c[1]=1·5+2·4=`**13**.
- `c[2]=1·6+2·5+3·4=`**28**.
- `c[3]=2·6+3·5=`**27**.
- `c[4]=3·6=`**18**.

Thus:

**linear(a,b) = [4,13,28,27,18]**.

Here `n=3, m=3`, so **R=5**. The product has degree 4; allocating only 4 slots cannot hold the full result.

### Coefficient Layout

~~~text
C(x) = 4 + 13x + 28x^2 + 27x^3 + 18x^4

K=0:  4
K=1: 13
K=2: 28
K=3: 27
K=4: 18
~~~

This is the linear answer that must be recovered before considering rounding or modular reduction.

## 3. Circular Convolution: Indices Added Modulo N

For two sequences of length **N**, circular convolution is defined by:

**d[k] = Σ a[i]·b[j]**, where **(i+j) mod N = k**.

Written compactly:

**d[k] = Σ_{i=0}^{N−1} a[i]·b[(k−i) mod N]**.

Unlike linear convolution, pairs whose indices sum to N or more **are not discarded or kept separate**; they add into position `(i+j) mod N`.

If `c` is the linear convolution of the two sequences (each embedded into length N appropriately), then:

**d[k] = c[k] + c[k+N] + c[k+2N] + ...**

over valid indices of `c`.

This identity is called **folding / aliasing / wrap-around**. It reveals precisely which coefficients collide.

### Why Does FFT/NTT Produce Circular Convolution?

A length-N DFT evaluates at N-th roots of unity satisfying **ω^N=1**. In the frequency domain, every power `x^N` becomes indistinguishable from 1 upon returning to the coefficient domain.

In polynomial terms, multiplying via length-N DFT and inverting computes:

**A(x)·B(x) modulo (x^N−1)**.

Because `x^N≡1` modulo `x^N−1`, any `x^(N+t)` term contributes to `x^t`.

It is **not** the full `A(x)B(x)` whenever the product degree is `≥N`.

## 4. Wrap-Around Example: Choosing N=4 Fails for the Linear Product

Revisit:

~~~text
a = [1, 2, 3]
b = [4, 5, 6]
linear = [4, 13, 28, 27, 18]
~~~

If we choose transform length **N=4**, both `a` and `b` fit into length-4 vectors:

~~~text
a4 = [1, 2, 3, 0]
b4 = [4, 5, 6, 0]
~~~

Yet the linear product length `R=5` still **exceeds `N=4`**.

Coefficient `c[4]=18` wraps around to `4 mod 4 = 0`:

~~~text
Linear coefficients by degree:
k=0   4
k=1  13
k=2  28
k=3  27
k=4  18

Cyclic N=4:
d[0] = c[0] + c[4] = 4 + 18 = 22
d[1] = c[1]        = 13
d[2] = c[2]        = 28
d[3] = c[3]        = 27
~~~

Thus **circular N=4 = [22,13,28,27]**.

This is not minor floating-point noise near zero—it gives a **completely wrong degree-0 term** (22 instead of 4) while losing the degree-4 term.

### The Right Way: Choose N=8

With `R=5`, the smallest power of 2 at least R is **N=8**.

~~~text
a8 = [1, 2, 3, 0, 0, 0, 0, 0]
b8 = [4, 5, 6, 0, 0, 0, 0, 0]

NTT(a8) * NTT(b8) pointwise
then inverse NTT

Full vector size 8:
[4, 13, 28, 27, 18, 0, 0, 0]

Return first R=5:
[4, 13, 28, 27, 18]
~~~

No product index `i+j` reaches 8, so nothing wraps from high degrees down to low degrees.

**Remember:** N must be large enough to hold **the product**, not merely **the two inputs**.

## 5. Proof of the Condition N≥n+m−1

Suppose `a` occupies indices `0..n−1` and `b` occupies `0..m−1` with `n,m>0`.

In the product, every pair `(i,j)` satisfies:

**0 ≤ i+j ≤ (n−1)+(m−1) = n+m−2**.

If:

**N≥n+m−1**,

then **i+j<N** for every pair. Therefore:

**(i+j) mod N = i+j**.

Thus modular indexing causes zero index collisions, and length-N circular convolution equals the linear convolution **zero-padded to N elements**.

Conversely, if `N<n+m−1`, there exists at least one pair `(i,j)` with `i+j≥N`. Whenever non-zero coefficients appear at those positions, their contribution wraps into a lower index and can corrupt the output. Hence **no general correctness guarantee exists** when N is too small.

### Can Too-Short N Accidentally Succeed?

Yes: if all coefficients that would wrap happen to be 0, or if wrapped contributions cancel modulo p, a particular test case might pass by sheer luck.

That does not invalidate the general requirement **R=n+m−1**. A correct general-purpose implementation must never rely on test inputs happening not to wrap.

### What If Only the First Few Terms Are Needed?

If a problem asks for **polynomial product modulo `x^K`** (keeping degrees `<K`), that is **truncation of high degrees**, not circular convolution modulo `x^K−1`. To use a single standard FFT/NTT, you must still avoid wrap-around polluting the low terms, or else use a proven truncated-convolution algorithm.

## 6. Why Does Radix-2 Pick Powers of Two?

FFT/NTT has many variants, but the most common implementation uses **Cooley–Tukey radix-2**, splitting a length-N DFT into two length-`N/2` DFTs. That requires:

**N=2^k**, with `k≥0`.

Hence the standard choice:

**R=n+m−1**.

**N=smallestPowerOfTwoAtLeast(R)**.

Examples:

| n | m | R=n+m−1 | Radix-2 N |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 1 |
| 3 | 2 | 4 | 4 |
| 3 | 3 | 5 | 8 |
| 4 | 4 | 7 | 8 |
| 5 | 4 | 8 | 8 |
| 5 | 5 | 9 | 16 |
| 9 | 8 | 16 | 16 |
| 9 | 9 | 17 | 32 |

When R is already a power of 2, **N=R** is right; you do not need to double it further.

### Watch Out When Computing `nextPowerOfTwo`

A dangerous bug in Java:

~~~java
int needed = a.length + b.length - 1;
int n = 1;
while (n < needed) n <<= 1;
~~~

If n and m are huge, `int` addition **can overflow**, or `n <<= 1` can wrap negative and loop wrongly.

Safe approach:

1. Cast to **`long` before adding**.
2. Check against the maximum size supported by the transform.
3. Only then double N via left-shifts while knowing it stays within bounds.

In our NTT program, N must not exceed **2^23** due to the modulus, so bounds are validated prior to allocation.

### FFT Does Not Always Require Powers of Two

Libraries using mixed-radix, Bluestein's algorithm, or direct DFT can support non-power-of-2 N. The fundamental requirement remains unchanged: **N must be large enough to avoid wrap-around**, and **N must be supported by the chosen transform algorithm**.

## 7. What Exactly Is Zero-Padding?

**Zero-padding** means extending a sequence with **zeros at the right (high-degree) end**, preserving every original coefficient at its exact index.

Example:

~~~text
a = [2, 5, 1]
N = 8

Pad correctly:
[2, 5, 1, 0, 0, 0, 0, 0]
~~~

Never:

- Prepend zeros at the **front** if index 0 must stay the constant term.
- Insert zeros **between** coefficients, shifting exponents.
- Overwrite the last coefficient with 0.
- Truncate inputs to N if an input exceeds N.
- Pad only one array to N while leaving the other shorter in the transform API.

### Appending Zeros Does Not Change the Polynomial

Because:

**A(x) = a₀+a₁x+...+aₙ₋₁x^(n−1)+0·x^n+...**,

padding does not alter the polynomial's value; it only extends the vector length passed to the transform.

### Do Not Pad by Repeating the Sequence

Extending `a=[1,2,3]` to `[1,2,3,1,2,3,...]` creates a completely different polynomial. Padding with **0** is essential when using a transform to compute linear convolution.

### Which Zeros Are Dropped After the Inverse Transform?

The length-N inverse output contains the R needed coefficients, while the **last `N−R` entries** must be 0 in exact arithmetic when `N≥R`.

Return the **first R coefficients**, rather than all N; if an API contract specifically asks for a padded vector, document that N elements are kept.

## 8. Another Case: N=4 Is Just Enough

Given:

~~~text
a = [1, 2, 3]  (n=3)
b = [4, 5]     (m=2)
~~~

Then:

**R=3+2−1=4**.

Linear product:

~~~text
c0 = 1*4                  = 4
c1 = 1*5 + 2*4            = 13
c2 = 2*5 + 3*4            = 22
c3 = 3*5                  = 15

linear = [4, 13, 22, 15]
~~~

Choosing `N=4` is **exact** here; there is no degree `≥4` term to wrap around.

This shows the bug is never "`N=4` itself", but whether **`N=4` is large enough for the specific input's R**.

## 9. Example Where Multiple Coefficients Wrap to the Same Slots

Given:

~~~text
a = [1, 1, 1, 1]
b = [1, 1, 1, 1]
n = m = 4

Linear convolution:
[1, 2, 3, 4, 3, 2, 1]
R = 7
~~~

Using `N=4` (only enough for each individual input), multiple higher terms wrap:

~~~text
d[0] = c[0] + c[4] = 1+3 = 4
d[1] = c[1] + c[5] = 2+2 = 4
d[2] = c[2] + c[6] = 3+1 = 4
d[3] = c[3]        = 4

Cyclic N=4:
[4, 4, 4, 4]
~~~

With `N=8`, the inverse transform returns:

~~~text
[1, 2, 3, 4, 3, 2, 1, 0]
~~~

and slicing to `R=7` yields the exact linear result.

This example shows wrap-around can hit **multiple coefficients**, not just `c[4]` as in the opening example.

## 10. When Circular Convolution Is Actually What the Problem Wants

Circular convolution is not inherently wrong. It is the right operation whenever indices are genuinely meant to wrap around.

Examples:

- Correlation/convolution of periodic signals with period N.
- Counting pairs by index sum **modulo N**.
- Multiplication in the quotient polynomial ring **F[x]/(x^N−1)**.
- Certain periodic signal-processing tasks.

If the problem wants length-N circular convolution, `[22,13,28,27]` in the `N=4` example **is the exact answer**.

**A bug occurs only when linear convolution is required yet the implementation returns circular convolution.**

### Two Distinct Polynomial Moduli

- **Modulo `x^N`:** discards terms of degree `≥N` **without adding them to lower terms**.
- **Modulo `x^N−1`:** identifies `x^N` with 1, **adding high-degree coefficients onto lower positions**.

Circular convolution from length-N DFT/NTT corresponds to **modulo `x^N−1`**, not truncating the output at length N.

This distinction is frequently confused when a problem asks for "only the first K coefficients".

## 11. DFT and the Convolution Theorem

Over a field or ring with a suitable primitive N-th root of unity `ω`:

Length-N DFT of vector `a`:

**Â[k] = Σ_{j=0}^{N−1} a[j]·ω^(j·k)**.

Inverse transform:

**a[j] = N⁻¹·Σ_{k=0}^{N−1} Â[k]·ω^(−j·k)**,

assuming N is invertible in the domain.

If `Ĉ[k]=Â[k]·B̂[k]`, then after the inverse transform we obtain:

**d[r] = Σ_{i+j≡r (mod N)} a[i]·b[j]**.

That is **circular convolution**, not automatically linear convolution.

### Why Pointwise Multiplication Works

Each `a[i]b[j]` term in `Â[k]B̂[k]` carries the factor `ω^((i+j)k)`. During the inverse transform, orthogonality of roots of unity cancels all terms whose index sum is not congruent to r modulo N.

This explains the **mod N** in the theorem: a length-N transform operates on periodic frequencies/exponents of period N.

### Necessary Inverse Condition

In complex FFT, divide the inverse output by N.

In NTT over finite field `F_p`, multiply by the **modular inverse `N⁻¹ mod p`**. For power-of-2 N and a suitable odd prime p, `N≢0 (mod p)`, so the inverse exists.

Forgetting to divide by N (or multiply by `N⁻¹`) scales all coefficients by N.

## 12. NTT: Choosing a Modulus and Length Limits

**NTT** applies the same DFT idea inside a **finite field modulo a prime p**. Advantage: all additions, multiplications, and transforms are exact modular arithmetic with zero floating-point error.

A popular choice:

**p = 998244353 = 119·2^23 + 1**, **primitive root g=3**.

Thus `p−1` is divisible by **2^23**, and radix-2 NTT with derived roots supports lengths:

**N=1,2,4,...,2^23**.

For any length N dividing `p−1`, set:

**ω = g^((p−1)/N) mod p**.

Whenever `ω` has exact order N, it provides the required root of unity.

### Crucial Limitation

With `p=998244353` and radix-2, **never choose `N>2^23`**, even if the machine has enough RAM for a larger array. When N fails to divide `p−1`, the root formula does not yield an N-th root of order N, breaking NTT.

Hence to multiply huge polynomials with:

**R=n+m−1>2^23**,

you must use another approach: an NTT prime supporting larger powers of 2, block decomposition with proper overlap handling, or another multiplication structure.

**Never push to `N=2^24` with the same root and modulus hoping it works.**

### Why Can't You Arbitrarily Use `1_000_000_007`?

`1_000_000_007` is a very common prime, yet:

**1_000_000_007−1 = 1_000_000_006**,

is divisible by 2 only once. It **cannot directly support radix-2 NTT for `N=4,8,16,...`** with corresponding roots of unity.

If output is required modulo `1_000_000_007`, you must typically use multiple NTT-friendly primes plus CRT, or another proven algorithm.

## 13. Radix-2 NTT and Bit-Reversal

Iterative NTT generally has two phases:

1. **Bit-reversal permutation**: reorder indices by reversing their binary bits.
2. **Butterfly** stages for lengths `len=2,4,8,...,N`.

At each butterfly:

**u=a[left]**.

**v=ω^j·a[right] mod p**.

Update:

**a[left]=(u+v) mod p**.

**a[right]=(u−v) mod p**.

For inverse NTT, use **ω⁻¹** at each stage, then multiply every entry by **N⁻¹ mod p**.

### Why Bit-Reversal?

In iterative radix-2 DIT, sub-blocks merge at each `len` stage. Bit-reversal permutes the input upfront so every butterfly pairs contiguous-stride elements in place without recursion or temporary sub-arrays per level.

### Do Not Confuse NTT with Changing Convolution Semantics

NTT does not alter convolution's definition. It is merely a fast transform over a modular domain. **N still determines linear vs. circular.**

An arithmetically flawless NTT with exact roots and inverses will still give the **wrong linear answer** if `N<R`.

## 14. Precision: Modulo-p Convolution Is Not Arbitrary Integer Product

The Java code uses NTT modulo `p=998244353`, so output coefficients are:

**c[k] mod p**, normalized into **[0,p−1]**.

If true `c[k]` is negative, the returned value is its non-negative residue. Example:

~~~text
a = [ 2, -1,  3]
b = [-4,  5]

Linear coefficients in integers:
[-8, 14, -17, 15]

Returned modulo 998244353:
[998244345, 14, 998244336, 15]
~~~

**998244345 represents -8 mod p**, not a true positive coefficient 998244345 in exact integer arithmetic.

### When Can Signs Be Recovered?

If every true integer coefficient `c[k]` is proven to lie in the open interval:

**−p/2 < c[k] < p/2**,

each residue `r` maps back to:

- `r` if `r≤(p−1)/2`.
- `r−p` if `r>(p−1)/2`.

Without this bound, a single modulus cannot distinguish `c` from `c+p`.

### Simple Coefficient Bound

If all `|a[i]|≤M_A` and `|b[j]|≤M_B`, any `c[k]` sums at most `min(n,m)` products:

**|c[k]| ≤ min(n,m)·M_A·M_B**.

When this bound is strictly below `p/2`, signed coefficients can be recovered from single-prime NTT. Otherwise, use **multiple primes + CRT** with a sufficiently large modulus product, or `BigInteger`/exact arithmetic.

### Avoiding Overflow Before Modulo

The code keeps values in `[0,p−1]` and computes products in **`long`**.

For `p≈10^9`:

**(p−1)² < 10^18 < Long.MAX_VALUE≈9.22×10^18**,

so multiplying two residues in `long` is **safe**. Never multiply `int * int` and cast to `long` afterward: overflow happens before `%`.

## 15. Java 17+: Length-Safe NTT and Linear Multiplication

The program below implements:

- **MOD=998244353**, primitive root 3, radix-2 `N≤2^23`.
- **`paddedSize(n,m)`**: computes `R=n+m−1` in `long`, checks limits, picks smallest power of 2 `N≥R`.
- **`ntt(array,inverse)`**: bit-reversal + butterflies + inverse N scaling.
- **`linear(a,b)`**: zero-pads both sequences to N, runs forward NTT, multiplies pointwise, runs inverse NTT, and **returns the first R coefficients**.
- **`circular(a,b,N)`**: purely to demonstrate true circular convolution; requires input length `≤N`.
- **`naiveLinear(a,b)`**: independent O(nm) modular oracle.
- Intentional wrong-N demos showing wrap-around, exact-fit N, negative coefficients, empty arrays, and single-element arrays.

**Save as:** `ConvolutionPaddingNttDemo.java`

~~~java
import java.util.Arrays;
import java.util.Objects;

public class ConvolutionPaddingNttDemo {

    static final int MOD = 998_244_353;
    static final int ROOT = 3;
    static final int MAX_N = 1 << 23;

    static int powMod(long base, long exponent) {
        if (exponent < 0) {
            throw new IllegalArgumentException("Negative exponent");
        }

        long result = 1;
        long factor = Math.floorMod(base, (long) MOD);

        while (exponent > 0) {
            if ((exponent & 1L) != 0) {
                result = result * factor % MOD;
            }

            exponent >>>= 1;
            if (exponent > 0) {
                factor = factor * factor % MOD;
            }
        }
        return (int) result;
    }

    static int norm(int value) {
        return Math.floorMod(value, MOD);
    }

    static int paddedSize(int n, int m) {
        if (n < 0 || m < 0) {
            throw new IllegalArgumentException("Negative length");
        }
        if (n == 0 || m == 0) return 0;

        long needed = (long) n + (long) m - 1L;
        if (needed > MAX_N) {
            throw new IllegalArgumentException(
                    "Required length exceeds supported NTT size");
        }

        int size = 1;
        while (size < needed) {
            size <<= 1;
        }
        return size;
    }

    static void ntt(int[] a, boolean inverse) {
        int n = a.length;

        if (n < 1 || n > MAX_N
                || (n & (n - 1)) != 0) {
            throw new IllegalArgumentException(
                    "NTT length must be power of two <= 2^23");
        }

        // In-place bit-reversal permutation.
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >>> 1;

            while ((j & bit) != 0) {
                j ^= bit;
                bit >>>= 1;
            }

            j ^= bit;

            if (i < j) {
                int temp = a[i];
                a[i] = a[j];
                a[j] = temp;
            }
        }

        for (int len = 2; len <= n; len <<= 1) {
            int wlen = powMod(ROOT, (MOD - 1L) / len);

            if (inverse) {
                wlen = powMod(wlen, MOD - 2L);
            }

            for (int begin = 0; begin < n; begin += len) {
                long w = 1L;

                for (int j = 0; j < len / 2; j++) {
                    int left = begin + j;
                    int right = left + len / 2;

                    long u = a[left];
                    long v = w * a[right] % MOD;

                    a[left] = (int) ((u + v) % MOD);
                    a[right] = (int) ((u - v + MOD) % MOD);

                    w = w * wlen % MOD;
                }
            }
        }

        if (inverse) {
            int invN = powMod(n, MOD - 2L);
            for (int i = 0; i < n; i++) {
                a[i] = (int) ((long) a[i] * invN % MOD);
            }
        }
    }

    static int[] normalizedPadded(int[] source, int n) {
        if (source.length > n) {
            throw new IllegalArgumentException(
                    "Input is longer than transform length");
        }

        int[] padded = new int[n];

        for (int i = 0; i < source.length; i++) {
            padded[i] = norm(source[i]);
        }

        return padded;
    }

    // Returns the full linear convolution modulo MOD.
    static int[] linear(int[] a, int[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        if (a.length == 0 || b.length == 0) {
            return new int[0];
        }

        int n = paddedSize(a.length, b.length);
        int required = a.length + b.length - 1;

        int[] x = normalizedPadded(a, n);
        int[] y = normalizedPadded(b, n);

        ntt(x, false);
        ntt(y, false);

        for (int i = 0; i < n; i++) {
            x[i] = (int) ((long) x[i] * y[i] % MOD);
        }

        ntt(x, true);

        // The remaining entries are padding, not output.
        return Arrays.copyOf(x, required);
    }

    // Explicit circular convolution of length N, for comparison.
    static int[] circular(int[] a, int[] b, int n) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        if (n < 1 || n > MAX_N
                || (n & (n - 1)) != 0) {
            throw new IllegalArgumentException(
                    "Invalid circular NTT length");
        }

        int[] x = normalizedPadded(a, n);
        int[] y = normalizedPadded(b, n);

        ntt(x, false);
        ntt(y, false);

        for (int i = 0; i < n; i++) {
            x[i] = (int) ((long) x[i] * y[i] % MOD);
        }

        ntt(x, true);
        return x;
    }

    // Independent O(n*m) reference computation.
    static int[] naiveLinear(int[] a, int[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        if (a.length == 0 || b.length == 0) {
            return new int[0];
        }

        int[] c = new int[a.length + b.length - 1];

        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                long term = (long) norm(a[i]) * norm(b[j]);
                long sum = c[i + j] + term % MOD;
                c[i + j] = (int) (sum % MOD);
            }
        }

        return c;
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3};
        int[] b = {4, 5, 6};

        int[] correct = linear(a, b);

        System.out.println("A required=5, N="
                + paddedSize(a.length, b.length));
        System.out.println("A linear: "
                + Arrays.toString(correct));
        System.out.println("A circular N=4: "
                + Arrays.toString(circular(a, b, 4)));
        System.out.println("A matches naive: "
                + Arrays.equals(correct, naiveLinear(a, b)));

        int[] ones = {1, 1, 1, 1};

        System.out.println("B required=7, N="
                + paddedSize(ones.length, ones.length));
        System.out.println("B linear: "
                + Arrays.toString(linear(ones, ones)));
        System.out.println("B circular N=4: "
                + Arrays.toString(circular(ones, ones, 4)));

        System.out.println("Boundary N=4: "
                + Arrays.toString(
                        linear(new int[]{1, 2, 3},
                               new int[]{4, 5})));

        System.out.println("Negative linear mod: "
                + Arrays.toString(
                        linear(new int[]{2, -1, 3},
                               new int[]{-4, 5})));

        System.out.println("Empty linear: "
                + Arrays.toString(
                        linear(new int[0],
                               new int[]{1, 2})));

        System.out.println("Singleton N=1: "
                + Arrays.toString(
                        linear(new int[]{5}, new int[]{7})));

        System.out.println("Normalized input: "
                + Arrays.toString(
                        linear(new int[]{998_244_354},
                               new int[]{-1, 2})));

        System.out.println("NTT max supported N: " + MAX_N);
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 ConvolutionPaddingNttDemo.java
java ConvolutionPaddingNttDemo
~~~

**Exact expected stdout:**

~~~text
A required=5, N=8
A linear: [4, 13, 28, 27, 18]
A circular N=4: [22, 13, 28, 27]
A matches naive: true
B required=7, N=8
B linear: [1, 2, 3, 4, 3, 2, 1]
B circular N=4: [4, 4, 4, 4]
Boundary N=4: [4, 13, 22, 15]
Negative linear mod: [998244345, 14, 998244336, 15]
Empty linear: []
Singleton N=1: [35]
Normalized input: [998244352, 2]
NTT max supported N: 8388608
~~~

### Why Does the Demo Include `circular`?

`circular` shows that the same NTT machinery computes **valid circular convolution** when the caller explicitly wants it. The bug is never circular convolution itself, but **confusing linear and circular requirements**.

`linear` does not accept N from the user; it **computes sufficient N automatically** from both lengths and slices exactly R coefficients. This API design prevents length bugs.

### Why Must `normalizedPadded` Copy?

We do not want to mutate the caller's original arrays: in-place NTT overwrites coefficients with frequency-domain values. Allocating two new length-N arrays both zero-pads and **preserves the inputs**, ensuring repeated calls on the same arrays behave deterministically.

### Why Check `N≤2^23`?

Because that is the root-of-unity limit of the chosen NTT prime. Exceeding this bound cannot be fixed by allocating more RAM; it requires a different transform algorithm or modulus.

### Why Do Outputs Contain Huge Values Near `MOD`?

Because the code returns non-negative residues. For example, `−8 mod 998244353` is `998244345`, **not an index wrap-around bug**. When handling negatives, distinguish **coefficient modular reduction** from **index wrap-around**.

## 16. Mandatory Implementation Order

A linear convolution pipeline should follow this exact sequence:

~~~text
Inputs a[0..n-1], b[0..m-1]
        |
        v
Check empty inputs
        |
        v
R = n + m - 1   (compute safely)
        |
        v
Choose supported N >= R
        |
        v
Normalize coefficients modulo p
        |
        v
Zero-pad BOTH arrays to N
        |
        v
Forward NTT/FFT on both padded arrays
        |
        v
Pointwise multiply frequency arrays
        |
        v
Inverse NTT/FFT, including 1/N scaling
        |
        v
Keep first R coefficients
        |
        v
Return linear convolution
~~~

### Required Rules

1. **Compute R before choosing N**, never just `max(n,m)`.
2. **Pad both sequences to the same N**; you cannot multiply spectra of different lengths.
3. **Never alter coefficient index ordering** during padding.
4. **Slice the output only after the inverse transform**, never truncate spectra mid-way.
5. For NTT, **N must be supported by p and its primitive root**.
6. For complex FFT, be careful with inverse scaling and rounding when recovering integers.

### Early API Validation

Validate constraints upfront:

- Null inputs: throw a clear exception.
- Empty arrays: per contract, return `[]`.
- NTT length N must be a valid power of 2 and `≤max`.
- Input longer than N: never silently truncate.
- Required length too large: throw **before allocating**.
- Negative coefficients: normalize modulo p before NTT.

Early validation turns silent wrong answers into clear diagnostic exceptions.

## 17. Complex FFT and Floating-Point Error

When using FFT over `double`-based complex numbers, inverse outputs look like:

~~~text
Expected integer: 28
Computed double: 27.9999999997

Expected integer: 0
Computed double: -0.0000000002
~~~

When true answers are known to be small integers and error is small enough, we commonly **round to the nearest integer**.

However:

- You cannot assume every large-coefficient problem is safe in `double` FFT.
- You must analyze error bounds, coefficient scale, N, and operation counts.
- Rounding cannot fix a coefficient corrupted by **wrap-around** from too-short N.
- Huge coefficients may already lose precision when converted to `double` before FFT runs.

### Distinguishing Three Failure Modes

| Symptom | Likely cause | How to diagnose |
| --- | --- | --- |
| High terms added into low terms | `N<R`, circular aliasing | Check against `c[k+tN]` folding |
| Small off-by-one/few-ULP errors near true value | Floating-point roundoff | Check error bounds, raise precision, or use NTT |
| Negative coefficients turn into values near `MOD` | Modulo-p residue representation | Decode signed only if bounded |

NTT code can still fail due to wrong N; FFT code can have the right N yet fail due to rounding. **The two issues are independent.**

## 18. Long Inputs and Block Splitting

With prime `998244353`, radix-2 NTT caps at `N=2^23`. If:

**n+m−1 > 2^23**,

you cannot simply increase N under the same configuration.

One solution is **block decomposition**: split long sequences into smaller blocks so each block product has `R_block` within the NTT limit, then **accumulate results at their proper offsets** into the final convolution.

### Overlap-Add

Given a long signal `a` and short kernel `b`, pick block length K such that:

**N≥K+m−1**.

For each block `a[t..t+K)`, compute its convolution with `b`, and add the result starting at **offset t** in the output array.

Adjacent block outputs **overlap**. Overlapping regions must be summed properly; never concatenate block outputs directly.

### Overlap-Save

Another option is overlap-save: feed overlapping blocks into length-N circular convolution, then **discard the aliased prefix samples** corresponding to the kernel length. This requires careful indexing and keep/drop offsets.

**Never replace a large convolution with a single small-N circular convolution truncated to R.** Block overlaps and offsets must be handled explicitly.

### Multidimensional Polynomials

For 2D convolution of matrices of sizes `(h₁,w₁)` and `(h₂,w₂)`, the linear dimensions are:

**H=h₁+h₂−1**, **W=w₁+w₂−1**.

With 2D FFT/NTT, transform sizes must be large enough **along each dimension**: `N_H≥H` and `N_W≥W`. Under-padding either axis causes wrap-around along that axis.

## 19. Why Testing Only the Sum of Coefficients Is Insufficient

A valid identity for linear convolution is:

**Σ c[k] = (Σ a[i])·(Σ b[j])**.

However, circular convolution **has the exact same coefficient sum**: coefficients wrap to different indices rather than disappearing.

Example:

~~~text
Linear A:
[4, 13, 28, 27, 18]
Sum = 90

Cyclic A with N=4:
[22, 13, 28, 27]
Sum = 90
~~~

Thus checking only the total sum **never catches wrap-around bugs**.

To test a linear pipeline, compare **every single coefficient** against an oracle or verify strong properties across lengths and positions.

### Good Oracle: Direct O(nm) Multiplication

For small arrays, compute directly:

~~~text
NAIVE_LINEAR(a, b):
    if a empty or b empty:
        return []

    result = [0] * (n+m-1)

    for i in 0..n-1:
        for j in 0..m-1:
            result[i+j] += a[i] * b[j]

    return result
~~~

When working modulo p, normalize inputs and every addition/multiplication modulo p.

This oracle uses **no FFT/NTT**, making it structurally independent and effective at catching wrong N, roots, inverses, indices, and normalization.

## 20. Property-Based Testing and Edge Cases

Generate many small random array pairs and:

1. Compute **naive linear** using nested loops.
2. Compute **NTT linear** with automatic N selection.
3. Compare **all R coefficients**.
4. Verify `R=n+m−1` for non-empty inputs.
5. Verify N is the smallest power of 2 `≥R`.
6. Verify inputs **are not mutated**.
7. For `max(n,m)≤N<R`, compute circular NTT and compare against **naive folding** modulo N.
8. For `N≥R`, verify length-N circular NTT starts with the R linear coefficients followed by `N−R` zeros.
9. Test **negative**, 0, near-`MOD`, `>MOD`, and `Integer.MIN_VALUE` coefficients.
10. Test `N=1`, `N=2`, and boundaries `R=power of two` vs. `R=power of two + 1`.

### Tests That Catch Length Bugs

| a | b | R | Correct N | Linear result |
| --- | --- | ---: | ---: | --- |
| [1,2,3] | [4,5,6] | 5 | 8 | [4,13,28,27,18] |
| [1,2,3] | [4,5] | 4 | 4 | [4,13,22,15] |
| [1,1,1,1] | [1,1,1,1] | 7 | 8 | [1,2,3,4,3,2,1] |
| [5] | [7] | 1 | 1 | [35] |
| [] | [1,2] | 0 | 0 per API | [] |
| [2,-1,3] | [-4,5] | 4 | 4 | [-8,14,-17,15] in Z |
| [998244354] | [-1,2] | 2 | 2 | [-1,2] modulo p |

### Checking Input Immutability

Standard NTT runs **in place**. Passing original array `a` directly into `ntt(a,false)` overwrites its coefficients with transform-domain values.

A well-designed convolution API copies data into padded buffers, or explicitly documents **mutates input**.

In this lesson's code, both `linear` and `circular` allocate copies; inputs `a` and `b` stay intact.

### Testing Size Bounds

Do not allocate huge arrays just to test `N>MAX`. Test **`paddedSize`** using integer lengths before allocation:

- `R=2^23` → `N=2^23` accepted.
- `R=2^23+1` → rejected.
- `n=0` or `m=0` → empty output, no NTT invoked.

## 21. Common Pitfalls

1. **Choosing `N≥max(n,m)`** instead of **`N≥n+m−1`**.
2. **Choosing `N=n+m−2`**, dropping the final coefficient.
3. **Treating circular convolution as linear convolution**, missing wrap-around.
4. **Using `n+m` instead of `n+m−1` as output length**, leaving an extra trailing zero.
5. **Always doubling N even when R is already a power of 2**, wasting RAM and CPU.
6. **Failing to check whether N is supported by FFT/NTT**, yielding invalid roots.
7. **Using `mod 998244353` with `N>2^23`**, lacking the required radix-2 root.
8. **Using `mod 1e9+7` for long radix-2 NTT without checking `p−1`**, lacking appropriate roots.
9. **Zero-padding only one input** and operating on mismatched lengths.
10. **Prepending zeros at the front** without adjusting shifted output indices.
11. **Inserting zeros between coefficients**, altering degrees.
12. **Padding by repeating the sequence**, changing the polynomial entirely.
13. **Truncating an input longer than N**, discarding coefficients.
14. **Truncating spectra before the inverse transform**, destroying transform data.
15. **Forgetting `1/N` scaling in inverse FFT or modular `N⁻¹` in NTT**.
16. **Forgetting to use the inverse root in inverse NTT**, failing to recover inputs.
17. **Failing to normalize negative coefficients modulo p**, feeding negatives into butterflies.
18. **Multiplying `int*int` before casting to `long`**, overflowing prior to `%`.
19. **Assuming modular output always equals exact integer coefficients**, even when values exceed p.
20. **Decoding signed residues without the `|c|<p/2` bound**, misinterpreting values.
21. **Thinking floating-point error can be fixed by zero-padding**, confusing error sources.
22. **Mistaking aliasing for floating-point error** and calling `round`/`Math.round`.
23. **Conflating `mod x^N` with `mod x^N−1`**, confusing truncation with wrap-around.
24. **Checking only coefficient sums**, missing folding bugs.
25. **Never testing unequal input lengths**, hiding bugs in the R formula.
26. **Never testing `N=1` and `n=m=1`**, risking radix-2 loop edge bugs.
27. **Never testing empty arrays**, producing `R=−1` or negative-size allocations.
28. **Adding `n+m−1` in `int` before checking limits**, causing length overflow.
29. **Mutating input arrays**, corrupting subsequent calls on the same inputs.
30. **Concatenating block circular convolutions directly**, forgetting overlap-add.
31. **Comparing only the first 4 coefficients when 5 are needed**, missing the exact wrapping term.
32. **Using all-zero test inputs**, hiding every length-selection bug.
33. **Confusing `i+j` in convolution with `i−j` in correlation**.
34. **Not clarifying whether linear, circular, or truncated convolution is required**, picking the wrong operation from the start.
35. **Confusing coefficient count `n,m` with polynomial degree**, causing off-by-one errors.
36. **Confusing allocatable array size with primitive-root-supported N**, succeeding in allocation while failing mathematically.

## 22. Distinguishing Convolution and Correlation

**Convolution** in this lesson has:

**c[k] = Σ a[i]b[j]** with `i+j=k`.

**Cross-correlation** shifts indices using **`i−j`** (equivalently reversing one sequence, depending on convention). Never apply convolution directly to a correlation problem without reversing/mapping indices properly.

For example, to count ways of pairing `a[i]` with `b[j]` such that **`i−j=t`**, reverse `b`, compute linear convolution, and map output indices back to `t`.

Even after converting to convolution, **you still must pick N large enough for the full linear convolution**. Reversing an array does not remove the zero-padding requirement.

### Non-Commutativity in Correlation

Scalar-sequence convolution is commutative: **`a*b=b*a`**. Correlation under shifts flips the shift sign when swapping operand order; do not mix the two definitions.

## 23. When to Prefer Naive Over NTT?

Let `R=n+m−1` and N be the smallest power of 2 `≥R`.

- **Schoolbook:** O(nm) multiplications/additions, short code, minimal setup.
- **Radix-2 NTT:** O(N log N), requires length-N arrays, valid roots, prime modulus, and inverse transform.

For very short arrays, schoolbook is simpler and often faster because NTT pays initialization, bit-reversal, modular exponentiation, and three transform passes.

NTT shines when n and m are large enough that O(nm) becomes costly and the problem fits **convolution modulo a suitable prime**.

### NTT Memory

The code allocates two length-N arrays for the transforms plus an output array of length R:

**O(N+R) = O(N)** auxiliary and output memory, since `R≤N`.

If convolving many pairs repeatedly, you can reuse scratch buffers and precompute roots with proper synchronization. Sharing buffers carelessly across calls risks overwrite bugs.

### Very Large Integer Multiplication

To multiply huge integers, represent them as limb arrays, convolve limbs, and propagate carries. You must:

- Choose a limb base to control coefficient bounds.
- Choose N large enough for linear convolution.
- Use sufficient moduli/CRT or error-bounded FFT.
- Propagate carries from low limbs to high limbs afterward.
- Handle signs, zero, and normalization.

Picking the wrong N corrupts the integer product even if carry propagation is flawless.

## 24. Self-Check Exercises

**Question 1.** Two sequences of lengths `n=6, m=7` require at least how many output coefficients?  
**Answer:** `R=6+7−1=12`. For radix-2, `N=16`.

**Question 2.** For `n=m=4`, is `N=4` enough for linear convolution?  
**Answer:** No, `R=7`, needing at least `N=8`.

**Question 3.** Why does `a=[1,2,3], b=[4,5,6]` with `N=4` give first coefficient 22 instead of 4?  
**Answer:** Coefficient `c[4]=18` wraps to index 0, giving `4+18=22`.

**Question 4.** For `n=3, m=2`, is `N=4` valid?  
**Answer:** Yes, `R=4`.

**Question 5.** Why must zeros be padded **at the end**?  
**Answer:** To preserve each coefficient's degree `x^i`; prepending or inserting zeros alters degrees.

**Question 6.** What condition makes length-N circular convolution agree with linear convolution?  
**Answer:** `N≥n+m−1` with both vectors properly zero-padded.

**Question 7.** If `R=9`, what is the smallest radix-2 N?  
**Answer:** 16.

**Question 8.** Length-N FFT/NTT multiplies polynomials modulo what polynomial?  
**Answer:** Modulo `x^N−1`, wrapping high degrees into low degrees.

**Question 9.** To keep only the lowest K coefficients, is length-K circular convolution automatically right?  
**Answer:** No. Truncated convolution modulo `x^K` discards high terms; circular convolution adds them into low terms.

**Question 10.** Why is `p=998244353` suited to radix-2 NTT?  
**Answer:** `p−1=119·2^23` with primitive root 3, providing roots of unity of order `2^k` for `k≤23`.

**Question 11.** Can the same NTT handle `R=2^23+1`?  
**Answer:** Not with this prime/root/radix-2 setup; use another algorithm or block splitting.

**Question 12.** Why might `[-8,14,-17,15]` print as `[998244345,14,998244336,15]`?  
**Answer:** NTT returns coefficients modulo 998244353 as non-negative residues.

**Question 13.** Why can't rounding fix aliasing caused by too-short N?  
**Answer:** Aliasing is algebraic addition of coefficients at wrong indices, not floating-point error.

**Question 14.** Does checking the sum of coefficients detect all wrap-around bugs?  
**Answer:** No; circular folding preserves the sum of coefficients.

**Question 15.** What is the best independent oracle on small arrays?  
**Answer:** Direct `O(nm)` multiplication comparing every single coefficient.

**Question 16.** Does linear NTT return length N or R?  
**Answer:** The inverse transform produces length N, but the linear convolution function returns the **R=n+m−1** meaningful coefficients.

**Question 17.** For empty inputs, what does this lesson's API return?  
**Answer:** `[]` without running NTT.

**Question 18.** Why shouldn't you use `int` to multiply two residues near `10^9`?  
**Answer:** Their product approaches `10^18`, overflowing `int`; cast to `long` before multiplying.

**Question 19.** In overlap-add, why can't you simply concatenate block products?  
**Answer:** Convolved blocks overlap in output positions and must be summed at their offsets.

**Question 20.** Is a circular result always wrong?  
**Answer:** No; it is exact when the problem genuinely requires indices modulo N.

## 25. Practical Checklist and Summary

Before submitting an FFT/NTT convolution solution, verify:

1. **Which convolution is required?** Linear, circular, or truncated?
2. **Can inputs `n,m` be empty?** Define empty-input output clearly.
3. **How many coefficients are needed?** `R=n+m−1` when both are non-empty.
4. **Pick valid N:** for radix-2, smallest power of 2 `≥R`.
5. **Check NTT root limit:** specifically `N≤2^23` for `998244353`.
6. **Avoid length overflow:** add lengths in `long` before selecting N.
7. **Zero-pad both inputs to N**, strictly at the end.
8. **Normalize coefficients modulo p** for NTT, including negatives.
9. Run forward transform, pointwise multiplication, and inverse transform with **inverse root and `1/N`**.
10. **Truncate output to R coefficients**, not the pre-transform input length.
11. Distinguish **modulo p** outputs from exact unreduced integers.
12. If exact integers are needed, check **coefficient bounds** or use CRT/another exact method.
13. Never mutate inputs if the API promises immutability.
14. Cross-check against an `O(nm)` oracle on small tests and deliberate aliasing cases.
15. Test `R=power-of-two` and `R=power-of-two + 1` to catch boundary bugs.
16. If R exceeds the NTT limit, choose another algorithm or block-split **with overlap handling**.

**Conclusion:** Length-N FFT/NTT inherently computes **circular convolution modulo N**. To obtain **linear convolution**, you must **zero-pad to `N≥n+m−1`**; for radix-2, pick the next supported power of 2. A bad N can fold high-degree terms into low-degree terms while every butterfly, modular product, and inverse step still runs cleanly—so **validating length before transforming is the first requirement for correctness**.
