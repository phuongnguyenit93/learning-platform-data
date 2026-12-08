# Inverse Transform and Recovering Product Coefficients

The **inverse transform** is the step that brings data from the **frequency / point-evaluation domain** back into **polynomial coefficients**. When multiplying polynomials via FFT or NTT, after forward-transforming both coefficient arrays and multiplying corresponding values, we **do not yet have the product coefficients**. We must apply the **inverse transform**, using the proper inverse root/sign and **scaling by the transform length**. Missing this final step typically scales results by N, reverses the order, or leaves **circular convolution** instead of the desired **linear convolution**.

This lesson belongs to **Polynomials and Transforms** in Computer Science Algorithms, focusing on the **inverse transform and recovering product coefficients**. It explains DFT/IDFT and NTT/INTT formulas, transform-domain multiplication, zero-padding to avoid aliasing, conditions for primitive roots and modular inverses, ensuring exact arithmetic, orthogonality proofs, a Java 17+ forward/inverse NTT implementation, complexity analysis, common bugs, and an independent verification suite.

## 1. The Original Problem: Which Coefficients Must Be Recovered?

Given two polynomials:

`A(x)=a₀+a₁x+…+a_(m−1)x^(m−1)`,

`B(x)=b₀+b₁x+…+b_(k−1)x^(k−1)`.

Their product:

`C(x)=A(x)B(x)=c₀+c₁x+…+c_(m+k−2)x^(m+k−2)`,

has coefficients:

`c_t=Σ_(i+j=t) aᵢbⱼ`.

The sum runs over valid index pairs `0≤i<m` and `0≤j<k`. This is the **linear convolution** of the two coefficient sequences.

Example:

~~~text
A(x) = 1 + 2x + 3x²          a = [1, 2, 3]
B(x) = 4 + 5x               b = [4, 5]

C(x) = 4 + 13x + 22x² + 15x³
c = [4, 13, 22, 15]
~~~

Direct calculation:

- `c₀=1·4=4`.
- `c₁=1·5+2·4=13`.
- `c₂=2·5+3·4=22`.
- `c₃=3·5=15`.

When both sequences are **non-empty**, the full product coefficient sequence length is:

`L=m+k−1`.

The program still returns all L elements **even when leading or trailing coefficients are 0**. For an empty sequence, the demo defines the result as the empty array `[]`; this is an API convention for polynomials without coefficients.

### Comparing Direct Multiplication and Transform Methods

| Approach | How it works | Primary complexity |
| --- | --- | --- |
| Pairwise coefficient multiplication | For all `i,j`, add `aᵢbⱼ` into `c_(i+j)` | `O(mk)` |
| DFT/FFT | Transform A, B; multiply point-values; IDFT | `O(N log N)` |
| NTT | Forward NTT of A, B; pointwise multiply; INTT | `O(N log N)` |

In both transform approaches, `N` is the chosen transform length **at least L**. For radix-2 FFT/NTT, we typically choose **the smallest power of 2 not less than L**.

**Focus of this lesson:** why multiplying elements in the transform domain yields the product coefficients after the **inverse transform**, and what must be done to recover `c₀,c₁,…` accurately.

## 2. From Coefficients to Values: The Polynomial-Evaluation Intuition

A polynomial of degree at most `N−1` is uniquely determined by N values at **N distinct points** over an appropriate field. The Discrete Fourier Transform evaluates the polynomial at powers of a **primitive N-th root of unity**.

Let `ω` be a primitive N-th root of unity, meaning:

`ω^N=1`,

and `ω^t≠1` for all `1≤t<N`.

We pad the coefficients to length N:

`a=(a₀,…,a_(N−1))`,

treating nonexistent high-degree coefficients as 0. The forward transform is:

`Â_k=Σ_(j=0)^(N−1) aⱼ ω^(jk)`,  for `k=0,…,N−1`.

This is precisely the polynomial evaluated at `x=ω^k`:

`Â_k=A(ω^k)`.

Similarly for B:

`B̂_k=B(ω^k)`.

Once we have both transformed sequences, multiply **index-by-index**:

`Ĉ_k=Â_k·B̂_k`.

Because polynomial evaluation preserves multiplication:

`Ĉ_k=A(ω^k)B(ω^k)=C(ω^k)`.

Thus, `Ĉ` holds the **values of the product C at N points**, not yet its coefficients. The recovery step must **interpolate** the coefficients from those N values. Inverse DFT/NTT performs this interpolation under the proper conditions.

### Small Two-Point Example

Take `a=[2,3]` and `N=2`. In the field of integers modulo 17, the primitive 2nd root of unity is `ω=−1≡16 (mod 17)`.

- `Â₀=2+3=5 (mod 17)`.
- `Â₁=2+3·16=50≡16 (mod 17)`.

Hence `NTT₂([2,3])=[5,16]`.

The inverse transform uses `ω^(−1)=16` and `2^(−1)≡9 (mod 17)`:

- `a₀=9·(5+16)≡9·4≡2 (mod 17)`.
- `a₁=9·(5+16·16)≡9·(5+1)≡3 (mod 17)`.

We **recover `[2,3]` exactly**. Forgetting to multiply by the inverse of 2 would yield `[4,6]` instead of `[2,3]`.

## 3. DFT and Inverse Transform in Complex Numbers

For standard complex DFT, a common convention is:

`ω_N=exp(−2πi/N)`.

**Forward DFT:**

`X_k=Σ_(j=0)^(N−1) x_j exp(−2πijk/N)`.

**Inverse DFT (IDFT):**

`x_j=(1/N) Σ_(k=0)^(N−1) X_k exp(+2πijk/N)`.

Two key differences from the forward formula:

1. **Angle sign flip:** the negative exponent in forward becomes positive in inverse.
2. **Division by N:** each output coefficient is scaled by `1/N`.

Doing only one of these two steps **is not enough** for a valid inverse.

### N=4 DFT/IDFT Example

Given `x=[1,2,0,0]` under the negative-exponent DFT convention:

~~~text
DFT(x) = [3, 1-2i, -1, 1+2i]
IDFT(DFT(x)) = [1, 2, 0, 0]
~~~

Dropping the `1/4` scaling in IDFT yields `[4,8,0,0]`. Flipping the sign without scaling fails to recover the original `x` in general.

### Formula Using Complex Conjugation

For complex sequences under the sign convention above:

`IDFT(X)=conj(DFT(conj(X)))/N`.

This identity lets you reuse a forward FFT routine to compute the inverse FFT, provided conjugation and division by N are applied properly. However, in the Java program below we use **NTT over a finite field**, where complex conjugation does not apply; instead we use the **modular inverse of the primitive root**.

### Floating-Point Precision Issues

Complex FFT typically uses `double`, so inverse outputs can land close to an integer, such as `21.9999999997` instead of exact 22. With integer coefficients and bounded magnitudes, implementations commonly:

- Take the real part when theoretical coefficients are real.
- Verify imaginary parts are near 0.
- Round to the nearest integer.
- Ensure error bounds stay safely small over the target data range.

**Rounding cannot blindly be assumed exact** when coefficients are huge, N is large, or accumulated errors are uncontrolled. That is why many integer/combinatorial problems use **NTT** to get **exact results modulo a prime**.

## 4. NTT: Fourier Transform Over a Finite Field

The **Number Theoretic Transform (NTT)** replaces complex numbers with integers modulo a prime `p`.

For NTT over `𝔽_p`:

- Choose a prime p.
- Choose N such that `N | (p−1)`, guaranteeing a primitive N-th root of unity exists in `𝔽_p`.
- Choose `ω` of exact multiplicative order N.
- Perform addition, subtraction, multiplication, and exponentiation **modulo p**.
- N must be **non-zero modulo p** so that `N^(−1)` exists.

Forward NTT:

`X_k=Σ_(j=0)^(N−1) x_j ω^(jk) (mod p)`.

Inverse NTT:

`x_j=N^(−1) Σ_(k=0)^(N−1) X_k ω^(−jk) (mod p)`.

The multiplicative inverse `N^(−1)` is **not ordinary integer division**. By Fermat's Little Theorem (since p is prime and `p ∤ N`):

`N^(−1) ≡ N^(p−2) (mod p)`.

Similarly:

`ω^(−1)≡ω^(p−2) (mod p)`.

Thus the same fast modular exponentiation helper `modPow` computes both inverses.

### A Popular NTT Modulus

The Java program uses:

`p=998244353=119·2²³+1`.

The value `g=3` is a primitive root modulo p. For transform lengths `N=2^t` with `0≤t≤23`:

`ω_N=3^((p−1)/N) mod p`.

This is a primitive N-th root of unity. Hence the maximum power-of-2 length supported in this setup is:

`N_max=2²³=8,388,608`.

**Do not bump N to `2²⁴`** with this modulus, even if RAM allows: because `2²⁴` **does not divide `p−1`**, the formula cannot produce a primitive `2²⁴`-th root of unity.

In Java, all residues lie in `[0,p−1]`. The product of two residues is under `(p−1)²≈9.96·10¹⁷`, fitting safely inside signed `long` (~`9.22·10¹⁸`). Thus **modular multiplication using `long` is overflow-safe for this specific p**; this does not hold automatically for arbitrary 64-bit moduli.

### Negative Coefficients Entering the Field

`−3 mod p = p−3 = 998244350`.

A proper normalization function must handle Java's signed `%` operator on negatives:

~~~java
static long normalize(long value) {
    long residue = value % 998244353L;
    return residue < 0 ? residue + 998244353L : residue;
}
~~~

This is an **illustrative snippet**. NTT outputs always represent each coefficient by its **canonical residue** in `0..p−1`, rather than automatically showing original negative signs.

## 5. Why Does the Inverse Transform Recover Correctly?

Consider an N-element sequence `x` over `𝔽_p`, with primitive N-th root `ω` and invertible N modulo p.

Applying forward then inverse transform:

`x'_j = N^(−1) Σ_k [Σ_t x_t ω^(tk)] ω^(−jk)`.

Swapping summation order:

`x'_j=N^(−1) Σ_t x_t [Σ_(k=0)^(N−1) ω^((t−j)k)]`.

Let `r=ω^(t−j)`. The inner sum is a geometric series:

`1+r+…+r^(N−1)`.

- When `t=j`, `r=1`, so the sum equals N.
- When `t≠j` and `0≤t,j<N`, because `ω` has order **exactly N**, `r≠1` yet `r^N=1`. Thus the sum equals `(r^N−1)/(r−1)=0` in the field.

Every term with `t≠j` vanishes, leaving:

`x'_j=N^(−1)·N·x_j=x_j`.

This is **orthogonality of powers of a root of unity**. It simultaneously explains:

- Why `ω` must have **exact order N**.
- Why the inverse transform must use **ω^(−1)**.
- Why multiplying by **N^(−1)** is required after summation.

Choosing `ω` of the wrong order or omitting `N^(−1)` breaks the cancellation argument above.

## 6. From Pointwise Product to Convolution: The Convolution Theorem

After padding two coefficient arrays a and b to length N, let:

`A_k=NTT_N(a)_k`,

`B_k=NTT_N(b)_k`,

`D_k=A_k B_k mod p`.

Inverse transform:

`c=INTT_N(D)`.

This result is fundamentally the **length-N circular convolution**:

`c_t = Σ_(i+j≡t mod N) a_i b_j (mod p)`.

The congruence `i+j≡t mod N` allows indices to **wrap around**: coefficients at degrees `N, N+1, ...` of the true product fold back onto lower positions.

### Circular Convolution vs. Linear Convolution

Given:

~~~text
a = [1, 2, 3]
b = [4, 5, 6]

Linear convolution:
[4, 13, 28, 27, 18]   (length 5)
~~~

Forcing transform length `N=4` causes the degree-4 coefficient 18 to wrap around to degree 0:

~~~text
Circular convolution N=4:
[4+18, 13, 28, 27] = [22, 13, 28, 27]
~~~

This is **not a bug in inverse NTT**: a length-4 NTT is faithfully returning the **circular convolution modulo `x⁴−1`**. The mistake lies in wanting linear convolution while choosing N too small.

### Zero-Padding Condition to Recover Linear Product Coefficients

If `a` has m elements and `b` has k elements, product indices range from 0 to `m+k−2`. Choose:

`N≥m+k−1`.

Then no pair `i+j` reaches N or above, so no index can wrap into lower indices; **circular convolution coincides with linear convolution** on the first L entries.

For radix-2 NTT in this lesson, choose:

`N=2^ceil(log₂(m+k−1))`,

i.e., the smallest power of 2 not less than L. Never pad both arrays only to `max(m,k)` assuming that suffices; N must fit **the product**, not merely each operand.

Opening example:

~~~text
a = [1, 2, 3], b = [4, 5]
L = 3 + 2 - 1 = 4
N = 4

a_padded = [1, 2, 3, 0]
b_padded = [4, 5, 0, 0]

c = INTT(NTT(a_padded) * NTT(b_padded))
  = [4, 13, 22, 15]
~~~

If `L=5`, we must choose `N=8`, not `N=4`.

## 7. Stepping Through the Inverse Transform on Butterflies

NTT uses **Cooley–Tukey radix-2 decomposition**. Data of power-of-2 length N is reordered via **bit-reversal** before running butterfly stages.

Each stage processes blocks of length:

`len=2,4,8,…,N`.

Within a block, set:

- `ω_len = g^((p−1)/len) mod p` for forward transform.
- `ω_len^(−1)` for inverse transform.
- `w=1,ω_len,ω_len²,…` across butterfly pairs.

Each butterfly takes `u` and `v` scaled by twiddle factor `w`:

`u=a[i+j]`,

`v=a[i+j+len/2]·w mod p`.

Update:

`a[i+j]=(u+v) mod p`,

`a[i+j+len/2]=(u−v) mod p`.

In the **inverse** transform, the butterfly layout and bit-reversal order are **identical to the forward transform**, except the twiddle root is replaced by its **modular inverse**. After the final stage, **every element must be multiplied by `N^(−1) mod p`**.

The complex FFT rule of "flipping the angle sign" translates into "inverting the primitive root" in NTT. For a fixed generator g, compute `ω_len^(−1)=modPow(ω_len,p−2)`.

### Sources of Butterfly Bugs

1. Using forward `ω` in both directions and only dividing by N at the end.
2. Inverting `ω` but **forgetting to multiply by `invN`**.
3. Leaving negative differences after subtraction without adding p before taking `% p`.
4. Multiplying in `int`, overflowing before `% p`.
5. Broken bit-reversal, or permuting **twice in the wrong places**.
6. Computing an N-th root and using the wrong exponent stride per stage `len`.
7. Passing a non-power-of-2 length into a radix-2 algorithm.

The code enforces `n>0`, power-of-2 `n`, and `n≤2²³` to reject unsupported inputs cleanly.

## 8. Recovering Signed Coefficients: "Modulo p" Does Not Mean "Original Integer"

When running NTT modulo p, the recovered coefficient is:

`c_t mod p`,

not automatically the signed integer `c_t` when `c_t` is large or negative.

Example:

~~~text
a = [-1, 2]
b = [3, -4]

Integer product coefficients:
[-3, 10, -8]

Coefficients modulo 998244353:
[998244350, 10, 998244345]
~~~

Both sequences are **congruent modulo p**, yet have different signed integer representations. When every true coefficient is known to lie in:

`−p/2 < c_t < p/2`,

the unique signed representative can be recovered by:

- If residue `r≤floor(p/2)`: take `r`.
- If `r>floor(p/2)`: take `r−p`.

In the example, we recover `[-3,10,-8]`. However, if a true coefficient could actually be `p−3`, the same residue would be misinterpreted as −3 under balanced conversion. **Never infer signs without a proven magnitude bound.**

### When Coefficients Exceed the Modulus

Suppose a true product coefficient equals `p+2`. NTT modulo p returns `2`; information about multiples of p is lost. No single-modulus inverse transform can recover `p+2` from residue 2 alone.

To compute **exact integer coefficients exceeding one modulus**, typically:

- Run multiple independent NTT moduli supporting the same N.
- Combine residues via the **Chinese Remainder Theorem (CRT)**.
- Prove a **coefficient magnitude bound** so the integer is uniquely determined; for signed coefficients with `|c_t|≤B`, a sufficient condition is `P>2B` where P is the product of moduli.
- Or choose another appropriate arbitrary-precision algorithm.

The Java demo illustrates **one modulus** because its focus is learning the inverse transform and recovering **product coefficients modulo p**. It does not pretend to recover arbitrarily large integers.

## 9. Mathematical Verification on Small Cases

### 9.1. Basic Polynomial Multiplication

`(1+2x+3x²)(4+5x)=4+13x+22x²+15x³`.

Inverse NTT result:

`[4,13,22,15]`.

### 9.2. Zero Gaps

~~~text
a = [2, 0, 1]     A(x)=2+x²
b = [1, 0, 3]     B(x)=1+3x²

C(x) = 2 + 7x² + 3x⁴
c = [2, 0, 7, 0, 3]
~~~

The product length is still 5, preserving intermediate zeros. N must be `≥5`; radix-2 picks `N=8`.

### 9.3. Powers of Negative One Residues

If `a=b=[p−1,p−1]`, each input coefficient is congruent to −1 modulo p. We have:

`(−1−x)²=1+2x+x²`.

Hence the canonical modulo-p result is:

`[1,2,1]`.

### 9.4. Forward–Inverse Must Equal Identity

For any array `a` of valid length N:

`INTT(NTT(a))=normalize(a)`,

where each element is reduced into `[0,p−1]`. This check is crucial and independent of polynomial multiplication: an implementation might accidentally pass a few random products while still misordering or mis-scaling one transform direction.

### 9.5. Length N=1

For a 1-element array, forward and inverse NTT are the identity; the inverse of 1 is 1. Multiplying two constant polynomials:

`[5]×[2]=[10]`.

Do not require N to be at least 2; `N=1` is a valid case of the algorithm.

### 9.6. One or Both Arrays Empty

Per the demo API, if at least one array has no coefficients, return `[]`. Never pass a length-0 array into `ntt`, as NTT at `N=0` has neither a primitive root nor an invertible length.

An array **with coefficients that are all zero**, such as `[0,0]`, differs from an empty array. Multiplying `[0,0]` by `[5]` produces `[0,0]` since `L=2`.

## 10. Complexity Analysis and Data Limits

Let m and k be the lengths of two non-empty arrays. Choose N as the smallest power of 2 such that `N≥m+k−1`.

- **Zero-padding and normalization:** O(N).
- **Two forward FFT/NTTs:** O(N log N) each.
- **Pointwise multiplication:** O(N).
- **One inverse NTT and `invN` scaling:** O(N log N).
- **Truncating to L coefficients:** O(L).

Total time:

`O(N log N)`

and auxiliary space:

`O(N)`

for length-N buffers, alongside O(L) for the result and O(1) variables inside butterfly loops. Since N is the next power of 2 above L, `N<2L` for `L≥2`, so we can also write `O(L log L)` within the length range supported by the modulus.

**Direct multiplication:** O(mk) time, O(L) output space. When m and k are tiny, direct multiplication is usually faster and simpler despite its worse asymptotic bound.

### Cost of Modular Exponentiation

Each stage computes a primitive root using `modPow` in O(log p) steps. Across O(log N) stages, this adds O(log N · log p) operations. For fixed `p=998244353` and sufficiently large N, O(N log N) dominates; in general analyses, root-finding and inversion cost can be noted explicitly.

### Bounds on N and Memory

With `p=998244353`, **radix-2 NTT only supports `N≤2²³`**. Besides checking N, keep in mind:

- Two `long[N]` arrays already occupy ~16N bytes (excluding object overhead), before counting the output.
- `N=2²³` can require **hundreds of MB**, depending on JVM configuration and allocation patterns.
- Inputs exceeding the supported bound require another modulus/algorithm or block splitting—**never** silently run an invalid NTT.

In the code, `m+k−1` is computed in `long` before converting to `int`, preventing `int` overflow on size arithmetic.

## 11. Java 17+: Forward NTT, Inverse NTT, and Product Coefficient Recovery

The source code implements an **iterative radix-2 NTT**, covering:

1. Normalizing coefficients into `[0,p−1]`.
2. Bit-reversal permutation.
3. Butterfly stages `len=2,4,…,N`.
4. For inverse, using the inverse primitive root at each stage.
5. **Multiplying by `N^(−1) mod p` after the final stage**.
6. Polynomial multiplication: choosing N from `m+k−1`, zero-padding, forward-transforming both arrays, pointwise multiplication, inverse transform, and slicing to L coefficients.
7. Independent O(mk) `naiveConvolution` oracle.
8. Test suite of 500 random polynomial pairs and 160 round-trip arrays, including `N=1`.
9. Using `long` for modular multiplication; validating N and negative residues.
10. Leaving caller input arrays untouched during polynomial multiplication; `ntt` mutates the **passed array**, while `convolution` operates on freshly allocated padded arrays.

**Save as `InverseTransformProductDemo.java` in UTF-8:**

~~~java
import java.util.Arrays;
import java.util.Random;

public class InverseTransformProductDemo {
    static final long MOD = 998_244_353L;
    static final long ROOT = 3L;
    static final int MAX_N = 1 << 23;

    static long normalize(long value) {
        long r = value % MOD;
        return r < 0L ? r + MOD : r;
    }

    static long modPow(long base, long exponent) {
        if (exponent < 0L)
            throw new IllegalArgumentException(
                    "Negative modular exponent");
        long value = normalize(base);
        long answer = 1L;
        while (exponent > 0L) {
            if ((exponent & 1L) != 0L)
                answer = answer * value % MOD;
            value = value * value % MOD;
            exponent >>= 1;
        }
        return answer;
    }

    // In-place iterative radix-2 NTT over F_998244353.
    // inverse=false: transform coefficients to point values.
    // inverse=true:  restore coefficients AND multiply by inv(n).
    static void ntt(long[] a, boolean inverse) {
        int n = a.length;
        if (n == 0 || (n & (n - 1)) != 0 || n > MAX_N) {
            throw new IllegalArgumentException(
                    "NTT size must be a power of 2 in [1, 2^23]");
        }

        // Canonical modular residues also support negative input.
        for (int i = 0; i < n; i++)
            a[i] = normalize(a[i]);

        // Bit-reversal permutation.
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            while ((j & bit) != 0) {
                j ^= bit;
                bit >>= 1;
            }
            j ^= bit;
            if (i < j) {
                long tmp = a[i];
                a[i] = a[j];
                a[j] = tmp;
            }
        }

        for (int len = 2; len <= n; len <<= 1) {
            // ROOT^((MOD-1)/len) is a primitive len-th root.
            long step = modPow(ROOT, (MOD - 1L) / len);
            if (inverse) step = modPow(step, MOD - 2L);

            for (int start = 0; start < n; start += len) {
                long w = 1L;
                int half = len >> 1;
                for (int j = 0; j < half; j++) {
                    long u = a[start + j];
                    long v = a[start + j + half] * w % MOD;

                    a[start + j] = (u + v) % MOD;
                    a[start + j + half] =
                            (u - v + MOD) % MOD;

                    w = w * step % MOD;
                }
            }
        }

        if (inverse) {
            long invN = modPow(n, MOD - 2L);
            for (int i = 0; i < n; i++)
                a[i] = a[i] * invN % MOD;
        }
    }

    // Return the complete LINEAR convolution modulo MOD.
    // Empty coefficient sequence -> empty result by API convention.
    static long[] convolution(long[] a, long[] b) {
        if (a == null || b == null)
            throw new IllegalArgumentException(
                    "Coefficient arrays cannot be null");
        if (a.length == 0 || b.length == 0)
            return new long[0];

        long needed = (long) a.length + b.length - 1L;
        if (needed > MAX_N)
            throw new IllegalArgumentException(
                    "Convolution length exceeds NTT modulus limit");

        int n = 1;
        while (n < needed) n <<= 1;

        long[] fa = new long[n];
        long[] fb = new long[n];
        for (int i = 0; i < a.length; i++)
            fa[i] = normalize(a[i]);
        for (int i = 0; i < b.length; i++)
            fb[i] = normalize(b[i]);

        ntt(fa, false);
        ntt(fb, false);
        for (int i = 0; i < n; i++)
            fa[i] = fa[i] * fb[i] % MOD;
        ntt(fa, true);

        return Arrays.copyOf(fa, (int) needed);
    }

    // Independent O(m*k) reference, used only on small inputs.
    static long[] naiveConvolution(long[] a, long[] b) {
        if (a.length == 0 || b.length == 0)
            return new long[0];
        long[] result = new long[a.length + b.length - 1];
        for (int i = 0; i < a.length; i++) {
            long x = normalize(a[i]);
            for (int j = 0; j < b.length; j++) {
                long y = normalize(b[j]);
                long term = x * y % MOD;
                result[i + j] = (result[i + j] + term) % MOD;
            }
        }
        return result;
    }

    // Interpretation only when actual signed coefficients
    // are known to lie in (-MOD/2, MOD/2).
    static long[] balancedRepresentatives(long[] residues) {
        long[] answer = new long[residues.length];
        for (int i = 0; i < residues.length; i++) {
            long r = normalize(residues[i]);
            answer[i] = r > MOD / 2L ? r - MOD : r;
        }
        return answer;
    }

    static void show(String name, long[] a, long[] b) {
        long[] result = convolution(a, b);
        long[] oracle = naiveConvolution(a, b);
        if (!Arrays.equals(result, oracle))
            throw new AssertionError("Wrong convolution: " + name);
        System.out.println(name + "=" + Arrays.toString(result));
    }

    static void randomCheck() {
        Random random = new Random(2026L);

        // Verify products with an independent quadratic oracle.
        for (int test = 0; test < 500; test++) {
            int m = random.nextInt(14);
            int k = random.nextInt(14);
            long[] a = new long[m];
            long[] b = new long[k];

            for (int i = 0; i < m; i++)
                a[i] = random.nextInt(20_001) - 10_000L;
            for (int i = 0; i < k; i++)
                b[i] = random.nextInt(20_001) - 10_000L;

            long[] fast = convolution(a, b);
            long[] slow = naiveConvolution(a, b);
            if (!Arrays.equals(fast, slow))
                throw new AssertionError(
                        "Random product mismatch at " + test);
        }
        System.out.println(
                "randomConvolution=PASS (500 pairs)");

        // Verify inverse(forward(x)) = normalize(x).
        for (int test = 0; test < 160; test++) {
            int n = 1 << random.nextInt(6); // 1,2,4,8,16,32
            long[] a = new long[n];
            long[] expected = new long[n];
            for (int i = 0; i < n; i++) {
                a[i] = random.nextInt(20_001) - 10_000L;
                expected[i] = normalize(a[i]);
            }

            ntt(a, false);
            ntt(a, true);
            if (!Arrays.equals(a, expected))
                throw new AssertionError(
                        "Random inverse mismatch at " + test);
        }
        System.out.println(
                "randomRoundTrip=PASS (160 arrays)");
    }

    public static void main(String[] args) {
        show("basic",
                new long[]{1, 2, 3},
                new long[]{4, 5});
        show("signed",
                new long[]{-1, 2},
                new long[]{3, -4});
        show("gaps",
                new long[]{2, 0, 1},
                new long[]{1, 0, 3});
        show("maxResidue",
                new long[]{MOD - 1, MOD - 1},
                new long[]{MOD - 1, MOD - 1});
        show("zeroPolynomial",
                new long[]{0, 0},
                new long[]{5});
        show("constant",
                new long[]{5},
                new long[]{2});
        show("empty",
                new long[0],
                new long[]{2, 3});
        show("bothEmpty",
                new long[0],
                new long[0]);
        show("largeInputs",
                new long[]{
                    1_000_000_000_000L,
                    -1_000_000_000_000L
                }, new long[]{2, -3});

        long[] signedProduct = convolution(
                new long[]{-1, 2},
                new long[]{3, -4});
        System.out.println("signedView="
                + Arrays.toString(
                        balancedRepresentatives(signedProduct)));

        long[] roundTrip = {1, 2, 3, 0};
        ntt(roundTrip, false);
        ntt(roundTrip, true);
        System.out.println("roundTrip="
                + Arrays.toString(roundTrip));

        // Deliberately use N=4 for a product needing L=5.
        // This is CORRECT circular convolution, not linear!
        long[] circularA = {1, 2, 3, 0};
        long[] circularB = {4, 5, 6, 0};
        ntt(circularA, false);
        ntt(circularB, false);
        for (int i = 0; i < 4; i++)
            circularA[i] =
                    circularA[i] * circularB[i] % MOD;
        ntt(circularA, true);
        System.out.println("circular4="
                + Arrays.toString(circularA));

        long root4 = modPow(ROOT, (MOD - 1L) / 4L);
        if (modPow(root4, 4) != 1L ||
                modPow(root4, 2) != MOD - 1L)
            throw new AssertionError("Invalid root order");
        System.out.println("root4Order=4");

        try {
            ntt(new long[]{1, 2, 3}, false);
            throw new AssertionError(
                    "Expected non-power-of-two rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidLength=rejected");
        }

        try {
            ntt(new long[0], true);
            throw new AssertionError(
                    "Expected empty NTT rejection");
        } catch (IllegalArgumentException expected) {
            System.out.println("zeroTransform=rejected");
        }

        randomCheck();
    }
}
~~~

### Compiling and Running

Use **JDK 17 or later**, UTF-8 encoding:

~~~bash
javac -encoding UTF-8 InverseTransformProductDemo.java
java InverseTransformProductDemo
~~~

**Exact expected stdout:**

~~~text
basic=[4, 13, 22, 15]
signed=[998244350, 10, 998244345]
gaps=[2, 0, 7, 0, 3]
maxResidue=[1, 2, 1]
zeroPolynomial=[0, 0]
constant=[10]
empty=[]
bothEmpty=[]
largeInputs=[516560941, 205964177, 275719235]
signedView=[-3, 10, -8]
roundTrip=[1, 2, 3, 0]
circular4=[22, 13, 28, 27]
root4Order=4
invalidLength=rejected
zeroTransform=rejected
randomConvolution=PASS (500 pairs)
randomRoundTrip=PASS (160 arrays)
~~~

### Explaining Key Output Lines

**`basic`:** accurately recovers all four coefficients `[4,13,22,15]` of the basic polynomial product.

**`signed`:** original signed coefficients are `[-3,10,-8]`; NTT returns canonical residues `[p−3,10,p−8]`. `signedView` converts to balanced representatives, valid when a magnitude bound is known.

**`gaps`:** intermediate zeros are preserved, yielding `[2,0,7,0,3]`.

**`maxResidue`:** both arrays hold `p−1`, equivalent to `−1` in the field. Output `[1,2,1]` proves there is no `int` overflow in modular multiplication.

**`zeroPolynomial`:** `[0,0]` is still a 2-coefficient array; its product with `[5]` has length 2, differing from empty-array handling.

**`largeInputs`:** inputs around `10¹²` are normalized modulo p prior to NTT. Output coefficients are **mod p**, not the unreduced large integers.

**`roundTrip`:** forward followed by inverse transform at length 4 restores the array untouched; the inverse branch applies `invN` properly.

**`circular4`:** illustrates missing zero-padding. Two length-3 arrays need `L=5`; `N=4` produces `[22,13,28,27]` because the degree-4 term folds into degree 0. This is intentional sample data, **not** a valid linear convolution.

**`root4Order`:** verifies the root used for `N=4` has exact order 4: its 4th power is 1, and its 2nd power is `p−1` (not 1).

**`invalidLength`/`zeroTransform`:** radix-2 NTT rejects non-power-of-2 sizes and `N=0`; the polynomial multiplier handles empty inputs **before invoking NTT**.

**`randomConvolution`:** 500 random polynomial pairs including empty arrays and negative coefficients, verified entry-by-entry against the independent `O(mk)` oracle.

**`randomRoundTrip`:** 160 arrays of lengths `1,2,4,8,16,32` with positive and negative values, verifying `INTT(NTT(x))=normalize(x)`. `PASS` prints only when every check succeeds.

### Limitations of the Demo

This program solves **multiplying two coefficient arrays modulo 998244353**. It does not automatically recover unreduced integers outside the modulus, does not implement double-FFT/CRT, does not support non-power-of-2 N, and does not support `N>2²³`. For this modulus, residue multiplication in `long` is safe, though you must not copy that assumption to an arbitrary large 64-bit modulus without checking overflow.

**Oracle independence:** `naiveConvolution` never calls NTT; it multiplies each `aᵢbⱼ` and accumulates at `i+j`, catching bugs in inverse scaling, zero-padding, or pointwise multiplication. Round-trip tests verify a separate invariant. Finite test suites cannot rule out every bug at massive N, so proofs via primitive roots and finite fields remain indispensable.

## 12. Common Confusion Scenarios in Practice

### 12.1. Forward Works, Inverse Fails

If forward NTT is completely right yet inverse uses the same forward root `ω`, data gets permuted rather than restored. In complex DFT, using the wrong sign reverses indices modulo N; you cannot simply "tweak one scaling factor" to fix all inputs. The standard check is **round-trip on asymmetric sequences**.

### 12.2. Forgetting to Divide by N

In NTT, "dividing by N" means **multiplying by its modular inverse mod p**, not writing `a[i]/=N` with Java integer division. For `N=4`, `invN=748683265` modulo 998244353; integer truncation destroys the result.

### 12.3. Inverting Before Multiplying

Fast multiplication is:

`INTT(NTT(a) ⊙ NTT(b))`,

where `⊙` is **pointwise multiplication**. If you invert both arrays separately and then multiply pointwise in coefficient domain, you compute only `aᵢbᵢ`, **not the convolution** `Σ aᵢb_(t−i)`.

### 12.4. Mixing Up Order and Dimensions

NTT operates on exact length-N vectors. Data reordered by bit-reversal must pass through matching butterfly stages; manually altering the ordering or reading outputs before finishing every stage means index k no longer holds the evaluation at `ω^k`. In standard iterative DIT code, initial bit-reversal plus increasing-length butterfly stages restore natural index ordering.

### 12.5. Mixing Two Moduli or Conventions

You must use **the same MOD, same N, and same root convention** for both polynomials and the inverse transform. Transforming one sequence under `MOD1`, the other under `MOD2`, and multiplying pointwise produces nonsense. With multi-modulus CRT, perform **each convolution independently within one field** before recombining residues.

### 12.6. Multiplying Arrays Already of Power-of-2 Length

Even when both `a` and `b` have length `N=8`, their linear product has length up to **15**. You cannot keep `N=8` just because the inputs are already a neat power of 2. You must pad to at least `N'=16` to avoid wrap-around, unless the problem asks for circular convolution modulo `x⁸−1`.

### 12.7. Uncontrolled Rounding in Complex FFT

`double`-based IDFT can return `-0.0000000003` instead of 0, or `12.999999999` instead of 13. If true coefficients are real numbers, **never cast to `int`**. If true coefficients are large integers, error can exceed `1/2`; use proven bounds, validation, or multi-modulus NTT rather than trusting `Math.round` unconditionally.

## 13. Choosing FFT, NTT, or Direct Multiplication?

| Need | Suitable approach | Reason |
| --- | --- | --- |
| Very short polynomials | Direct `O(mk)` multiplication | Simple, low overhead, easily exact |
| Integer coefficients, mod 998244353, `L≤2²³` | NTT + INTT | Zero floating-point error |
| Real / complex coefficients | FFT + IFFT | Operates on real/complex numbers, tolerates roundoff |
| Large integers needing exact unreduced values | Multi-MOD NTT + CRT or exact bignum algorithm | Avoids modular wraparound |
| Length-N circular convolution | Length-N NTT/FFT | Implements multiplication modulo `x^N−1` |
| Non-power-of-2 N | Choose padding or general transform | Radix-2 requires `N=2^t` |
| Repeated queries against one fixed polynomial | Pre-transform the fixed operand when valid | Reuses transform-domain values for shared N/MOD |

**For polynomial multiplication modulo p, inverse NTT is mandatory to recover coefficients**, not an optional optimization. NTT correctness depends jointly on **length selection N**, **primitive root**, and **normalization**.

## 14. Common Pitfalls

1. Stopping after pointwise multiplication and printing point-values as product coefficients.
2. Forgetting to run the inverse transform after multiplying spectra.
3. Using the same exponent sign for forward and inverse complex DFT.
4. Using the same root `ω` for forward and inverse NTT without inverting it.
5. Forgetting to divide by N in IDFT.
6. Using integer division `/N` instead of multiplying by `N^(−1) mod p` in INTT.
7. Computing a modular inverse via floating-point `1.0/N`.
8. Choosing N that does not divide `p−1`, lacking a primitive N-th root of unity.
9. Choosing `ω` of order smaller than N, causing evaluation points to collide.
10. Changing `MOD` while blindly keeping `ROOT=3` without verifying it is a primitive root.
11. Choosing `N≥max(m,k)` instead of `N≥m+k−1` for linear convolution.
12. Failing to pad both arrays to the same N.
13. Forgetting to slice the output down to `L=m+k−1`.
14. Silently stripping trailing zeros when the API guarantees length preservation.
15. Confusing circular convolution with linear convolution.
16. Confusing `x^N−1` with an ordinary product polynomial when explaining wrap-around.
17. Multiplying element-wise in the coefficient domain instead of convolving.
18. Multiplying two spectra computed under different moduli or different N.
19. Computing `a[i] * b[i]` in `int` before `%MOD`, overflowing prematurely.
20. Choosing `MOD` so large that `long` residue products overflow `Long.MAX_VALUE`.
21. Failing to normalize negative coefficients before NTT.
22. Using raw `(u−v)%MOD` in Java and leaving negative remainders.
23. Broken bit-reversal, causing butterfly stages to read wrong indices.
24. Permuting bit-reversal an incorrect number of times in an iterative implementation.
25. Incorrect `len` loop increment or stopping at `N/2` instead of N.
26. Forgetting to multiply **every** element by `invN` after the final stage.
27. Passing `N=0` into NTT; roots and length inverses are undefined.
28. Passing `N=3` to radix-2 code and expecting it to work.
29. Using `N>2²³` with `MOD = 998244353`.
30. `int` overflow when computing `m+k−1` for huge arrays.
31. Confusing residues after INTT modulo p with original signed negative integers.
32. Converting residues via `r−p` without a guaranteed magnitude bound.
33. Assuming one modulus suffices to recover arbitrarily large integer products.
34. Using CRT without ensuring the product of moduli exceeds the true coefficient range.
35. Including zero-padding slots in printed output as if they were product terms.
36. Believing `double` FFT always recovers exact integers via rounding.
37. Never testing forward-then-inverse round-trip on arbitrary arrays.
38. Testing only positive coefficients, ignoring negatives and values near `MOD`.
39. Testing only lengths 2 or 4 while skipping `N=1`.
40. Skipping empty arrays, all-zero non-empty arrays, and intermediate zero gaps.
41. Not testing products whose required N exceeds both inputs' individual power-of-2 lengths.
42. Not cross-checking against an independent `O(mk)` direct multiplier.
43. Treating 500 random tests as proof for all `N≤2²³`, neglecting mathematical proof.
44. Forgetting that modular reduction discards large-integer magnitude even when INTT is exact in `𝔽_p`.
45. Failing to state whether the problem is over `𝔽_p`, complex numbers, or arbitrary integers.

## 15. Worked Exercises

**Exercise 1.** Two polynomials have `m=3` and `k=2` coefficients. How long is their product? **Answer:** `L=3+2−1=4`.

**Exercise 2.** For `m=3` and `k=3`, what minimum N does radix-2 NTT need? **Answer:** `L=5`, so choose `N=8`.

**Exercise 3.** What are the coefficients of `[1,2,3]×[4,5]`? **Answer:** `[4,13,22,15]`.

**Exercise 4.** Why is transform-domain multiplication performed index-by-index at matching k? **Answer:** Each forward transform entry is the polynomial evaluated at the same point `ω^k`, and `C(ω^k)=A(ω^k)B(ω^k)`.

**Exercise 5.** Why must we run the inverse transform after pointwise multiplication? **Answer:** Pointwise multiplication gives **values of the product**, whereas the inverse transform recovers its **coefficients**.

**Exercise 6.** Write the IDFT formula under the negative-exponent forward DFT convention. **Answer:** `x_j=(1/N)Σ_k X_k exp(+2πijk/N)`.

**Exercise 7.** In the inverse transform, how does the Fourier angle sign change? **Answer:** From negative to positive.

**Exercise 8.** What happens if you forget to divide by N after IDFT? **Answer:** The result is scaled by N times the true coefficients.

**Exercise 9.** Write the inverse NTT formula over `𝔽_p`. **Answer:** `x_j=N^(−1)Σ_k X_k ω^(−jk) mod p`.

**Exercise 10.** How is the inverse of N modulo prime p computed when `p ∤ N`? **Answer:** `N^(p−2) mod p`.

**Exercise 11.** Why must the primitive root `ω` have exact order N? **Answer:** So that geometric sums cancel across distinct indices, enabling the inverse formula.

**Exercise 12.** For `p=998244353`, what is the maximum power-of-2 length in the demo NTT? **Answer:** `2²³`.

**Exercise 13.** What is the generator `g` in the demo NTT? **Answer:** `g=3`.

**Exercise 14.** Is `N=1` valid? **Answer:** Yes; NTT/INTT is the identity and `inv1=1`.

**Exercise 15.** Why must we pad to at least `m+k−1`? **Answer:** So circular convolution does not wrap terms of degree `≥N` onto lower indices.

**Exercise 16.** What is the linear product `[1,2,3]×[4,5,6]`? **Answer:** `[4,13,28,27,18]`.

**Exercise 17.** For Exercise 16 with length-4 circular convolution, what is the result? **Answer:** `[22,13,28,27]`.

**Exercise 18.** Why is the first entry of the `N=4` circular result 22? **Answer:** `c₀=4` and `c₄=18` wraps to index 0, giving `4+18=22`.

**Exercise 19.** What are the coefficients of `[2,0,1]×[1,0,3]`? **Answer:** `[2,0,7,0,3]`.

**Exercise 20.** Over `𝔽_p`, what canonical residue represents −3? **Answer:** `p−3`.

**Exercise 21.** For `p=998244353`, what is the canonical residue of −8? **Answer:** `998244345`.

**Exercise 22.** What is the integer product `[-1,2]×[3,-4]`? **Answer:** `[-3,10,-8]`.

**Exercise 23.** What is the product modulo p in Exercise 22? **Answer:** `[998244350,10,998244345]`.

**Exercise 24.** When can residues be converted to balanced signed representatives? **Answer:** When true integer coefficients are known to lie in a unique representative interval, typically `|c_t|<p/2`.

**Exercise 25.** Can single-modulus NTT recover a true coefficient of `p+2`? **Answer:** No; the residue is simply `2`.

**Exercise 26.** How can exact integers exceeding `p` be computed? **Answer:** Multiple NTT moduli combined via CRT with a proven magnitude bound, or another exact arithmetic algorithm.

**Exercise 27.** Why might `(u−v)%p` in Java need adjustment? **Answer:** Java returns a negative remainder when `u−v` is negative; add `p` before `% p`.

**Exercise 28.** Is multiplying two residues near `p` in `int` before `%` valid? **Answer:** No; the `int` product overflows before modulo reduction.

**Exercise 29.** With `MOD≈10^9`, is multiplying two residues in `long` safe in the demo? **Answer:** Yes for `p=998244353`, because the product `<10¹⁸<Long.MAX_VALUE`.

**Exercise 30.** What is the complexity of NTT polynomial multiplication after padding to N? **Answer:** `O(N log N)` time and `O(N)` auxiliary space.

**Exercise 31.** What is the complexity of direct multiplication of lengths m and k? **Answer:** `O(mk)`, handy as an oracle on small inputs.

**Exercise 32.** Under the demo API, what does `convolution` return if an input is empty? **Answer:** `[]`; it never invokes NTT with `N=0`.

**Exercise 33.** What does `[0,0]×[5]` return? **Answer:** `[0,0]` under the convention preserving L coefficients.

**Exercise 34.** What property must forward NTT followed by inverse NTT satisfy on any array? **Answer:** Recover every canonical residue modulo p identically.

**Exercise 35.** Why doesn't `N=2²⁴` work for `MOD = 998244353`? **Answer:** `2²⁴` does not divide `MOD−1`, so no primitive root of that order exists in the field.

**Exercise 36.** If `a` and `b` each have length 8, is `N=8` enough for linear multiplication? **Answer:** No; `L=15`, so choose `N=16`.

**Exercise 37.** Why can't inverse NTT be replaced by simply dividing every spectrum entry by N? **Answer:** You must **synthesize values using the inverse roots** and then multiply by `invN`; scaling the spectrum alone does not interpolate.

**Exercise 38.** Which test catches a missing `invN` most directly? **Answer:** Comparing `INTT(NTT(x))` against `x` on non-empty arrays, especially `N>1`.

**Exercise 39.** Why can rounding fail in `double` FFT with large integer coefficients? **Answer:** Accumulated floating-point error can exceed `0.5`, rounding to the wrong integer.

**Exercise 40.** When should direct multiplication be preferred over NTT? **Answer:** When polynomials are short, few queries exist, or NTT setup overhead outweighs its gains.

## 16. Inverse-Transform Problem-Solving Checklist

1. **Model:** Are inputs polynomial coefficients or point evaluations?
2. **Target:** Do you need exact integers, modulo-p integers, or real/complex numbers?
3. **Modulus:** For NTT, is `p` prime and consistent across all arrays?
4. **Product length:** Have you computed `L=m+k−1` without overflow and handled empty inputs?
5. **Zero-padding:** Is `N≥L` and a power of 2 for radix-2?
6. **Root limit:** Does N divide `p−1` and stay within the modulus's supported bound?
7. **Forward root:** Are primitive roots of order `len` used at each stage?
8. **Inverse root:** Are inverse roots used in inverse stages?
9. **Inverse scaling:** Do you multiply by **`invN=N^(p−2) mod p`** once after the final stage?
10. **Negative normalization:** Are all input coefficients reduced modulo p before multiplying?
11. **Safe multiplication:** Does your integer type hold the product of two residues before `%`?
12. **Butterfly:** Are `u+v` and `u−v` updated cleanly with non-negative modular reduction?
13. **Bit-reversal:** Is index permutation exact for your iterative implementation?
14. **Transform-domain product:** Do you multiply `A_k·B_k` at matching indices, N, and MOD?
15. **Inverse transform:** Do you run the inverse **after pointwise multiplication** instead of printing the spectrum?
16. **Output slicing:** Do you extract the first L coefficients after INTT instead of returning all N padded slots?
17. **Cyclic vs. linear:** Have you ensured no wrap-around occurs when linear convolution is required?
18. **Signed/large coefficients:** Do you distinguish residues mod p from true unreduced integers?
19. **CRT/FFT:** If exact large integers are needed, do you have proven bounds/CRT or error analysis?
20. **Round-trip:** Have you verified `INTT(NTT(x))=normalize(x)` for `N=1,2,4,8,…`?
21. **Oracle:** Have you cross-checked product coefficients against `O(mk)` on small tests?
22. **Edge cases:** Have you tested negative, zero, empty, constant, and sparse-gap polynomials?
23. **Resource bounds:** Have you accounted for two length-N arrays and `O(N log N)` time?
24. **Immutability:** If the API forbids mutating inputs, do you copy before calling in-place NTT?
25. **Correctness:** Can you explain why primitive roots are orthogonal and why the inverse recovers the input?

**Key Takeaway:** Fast polynomial multiplication follows the pipeline:

`Coefficients A,B → forward transform → pointwise multiply → inverse transform → product coefficients C`.

The **inverse** transform must use the **inverse root** and **normalize by `N^(−1)`**. To recover **linear convolution**, choose **N≥m+k−1** to prevent wrap-around. With NTT, outputs are recovered **exact modulo p**, not automatically unreduced integers if values exceed a single modulus's range.
