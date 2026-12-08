# Rounding Error and Exact Integer Coefficient Recovery

**Rounding error and integer coefficient recovery** is a critical issue when using **FFT** (*Fast Fourier Transform*) to multiply polynomials with integer coefficients. The Discrete Fourier Transform computes convolution in `O(N log N)` instead of direct `O(nm)` multiplication, yet any `double`-based floating-point implementation produces only **approximate** values. Calling `Math.round` after an inverse FFT does not automatically turn it into an exact integer algorithm.

This lesson belongs to **Polynomials and Transforms** in Computer Science Algorithms. We explain why rounding errors arise; prove a **sufficient condition for safe rounding**; distinguish final coefficient magnitude from intermediate product magnitude; handle zero-padding, negative coefficients, and precision edge cases; and learn how **NTT + the Chinese Remainder Theorem (CRT)** achieves **certified exact recovery within a bounded range**. It includes a **standalone Java 17 program**, the `2^53+1` counterexample, and direct `BigInteger` verification tests.

The goal is not "always pick FFT" or "always pick NTT", but to **choose the right method given precision constraints, coefficient magnitudes, input sizes, and memory limits**.

## 1. Definition of Polynomial Convolution

Given:

\[
A(x)=a_0+a_1x+\cdots+a_{n-1}x^{n-1},
\quad
B(x)=b_0+b_1x+\cdots+b_{m-1}x^{m-1}.
\]

If A and B are represented by non-empty arrays of lengths n and m, the product `C=A·B` has `n+m-1` coefficients:

\[
\boxed{c_k=\sum_{\substack{i+j=k\\0\le i<n,\,0\le j<m}}a_i b_j.}
\]

This is **linear convolution**. Each `c_k` sums all products `a_i b_j` with `i+j=k`; it is not element-wise multiplication.

Example:

~~~text
A = [1, 2, 3]       = 1+2x+3x^2
B = [4, 5]          = 4+5x

c0=1*4             = 4
c1=1*5+2*4         = 13
c2=2*5+3*4         = 22
c3=3*5             = 15

C = [4, 13, 22, 15]
~~~

Double-loop method:

~~~text
for i = 0 .. n-1:
    for j = 0 .. m-1:
        c[i+j] += a[i]*b[j]
~~~

This takes **O(nm)** operations and O(n+m) result space. Care is needed because `long` is unsafe for arbitrary `long×long` products and multi-term sums; the oracle in the program uses **`BigInteger`** to compute exact truth values.

**API convention:** an empty array `[]` represents the zero polynomial, and multiplying with an empty array returns `[]`. When both arrays are non-empty, the output has exact length `n+m−1`, even if trailing coefficients are 0. `[0]` still contains one element and differs from an empty array.

## 2. FFT and the Zero-Padding Requirement

A length-N DFT computes **circular convolution modulo N**. To compute linear convolution instead, pad with zeros so no high-degree index wraps back to the start.

For radix-2 FFT, choose the smallest power of 2:

\[
\boxed{N=2^{\lceil\log_2(n+m-1)\rceil},\qquad N\ge n+m-1.}
\]

Procedure:
1. Build two length-N complex arrays; real parts hold integer coefficients cast to `double`, imaginary parts are 0.
2. Compute forward FFT of both arrays.
3. Multiply **frequency-by-frequency**.
4. Compute inverse FFT and **divide each value by N**.
5. Extract the first `n+m−1` coefficients, discarding extra slots when N exceeds product length.
6. If mathematical coefficients are integers, you may **attempt rounding**, subject to the error conditions below.

For example, `A=[1,1]`, `B=[1,1]` has linear product `[1,2,1]` (3 coefficients). Running length-2 DFT yields circular convolution `[2,2]`, where `c₂` wraps into `c₀`. With `N=4`, the first three coefficients are mathematically exact.

**Common implementation bugs:** picking `N=max(n,m)`, forgetting to divide by N after IFFT, swapping forward/inverse angle signs, broken bit-reversal, and outputting padded slots. These are algorithm bugs, not small rounding errors.

## 3. Sources of Error in `double` FFT

### Input Representation Error

Java's `double` is IEEE-754 binary64, with 53 bits of significand precision. Every integer from `−2^53` to `+2^53` is represented exactly, but larger integers cannot all be stored faithfully.

\[
2^{53}=9007199254740992.
\]

The very next integer `9007199254740993` has no exact `double` representation; casting it to `double` produces `9007199254740992`. Consequently:

~~~text
A=[9007199254740993], B=[1]
Exact integer product:     [9007199254740993]
FFT(double) + Math.round:  [9007199254740992]  <-- WRONG
~~~

This is a **length-one counterexample**, involving zero butterflies and zero `sin`/`cos` calls. The error occurs purely during **input casting**. Worse, the corrupted result is **an exact integer in `double`**; checking "is the IFFT output close to an integer?" fails completely to detect it.

### Error Inside Butterflies

Radix-2 FFT uses complex roots of unity:

\[
\omega=e^{\pm 2\pi i/N},\qquad
u=X[j],\quad v=\omega X[j+N/2],
\]

and updates `u+v` and `u−v`. `sin`, `cos`, and floating-point multiplications/additions nearly always introduce rounding. Small rounding errors accumulate across O(log N) levels, and error magnitude scales with intermediate amplitudes.

For instance, an exact value of 22 might emerge from IFFT as `21.999999999999996`, which rounds correctly to 22. Yet the same outcome is not guaranteed at every size or input scale.

### Cancellation Error

When negative coefficients are allowed, a coefficient `c_k` can sum large positive and negative products that nearly cancel. Mathematically `10^{16}+1−10^{16}=1`, yet `double` cannot preserve all low bits around `10^16` under arbitrary summation orders.

**A small final coefficient does not imply small intermediates.** When assessing precision risk, evaluate the magnitude of **input** coefficients and intermediate products, not just output size.

### Near-Zero Imaginary Residuals Do Not Certify Correct Real Parts

For real inputs, the ideal imaginary part after IFFT is 0, though computation leaves tiny residuals near 0. A small imaginary part is a helpful **debugging diagnostic**, not proof that the real part is within `0.5` of the true integer.

In the `2^53+1` counterexample, the imaginary part is identically 0 while the real part is off by 1 from the true integer.

## 4. Sufficient Condition for Safe Rounding

Let `c_k` be the exact mathematical integer coefficient and `y_k` be the floating-point approximation produced by the algorithm.

If we have a **proven guarantee** that:

\[
\boxed{|y_k-c_k|<\frac12}
\]

then **the unique integer nearest to `y_k` is `c_k`**. Thus rounding `y_k` to the nearest integer recovers `c_k` exactly. Recovering the entire polynomial requires this bound to hold **for every k**, and each coefficient must fit inside the target integer type.

Distinguish three statements:
- **Proven absolute error strictly below 0.5:** rounding is exact.
- **Merely observing `y_k` within 0.5 of *some* integer:** does not tell you whether that integer is `c_k`.
- **Merely observing tiny imaginary parts:** does not certify the real part is the true coefficient.

In Java, `Math.round(double)` returns `long`. For NaN, infinity, or values outside `long`'s range, Java applies saturation/conversion rules; it is not an arbitrary-precision integer converter. Near half-integers, tie-breaking rules matter; the **strict inequality `<0.5`** avoids tie ambiguity.

### Inputs Below `2^53` Still Do Not Guarantee Exact FFT

Even when **every input coefficient** is exact in `double`, complex multiplications, `cos`/`sin`, additions, and subtractions still round. Thus "coefficients smaller than `2^53`" is not a **general theorem** ensuring exact FFT recovery. You need an error bound across **the entire transform** or an exact integer scheme.

Similarly, splitting coefficients into high/low chunks reduces per-transform magnitudes, yet each real convolution still requires an error bound, and recombining chunks must use sufficiently wide integer arithmetic.

## 5. Coefficient Magnitude Bound for Convolution

Define:

\[
A_{\max}=\max_i|a_i|,\qquad B_{\max}=\max_j|b_j|.
\]

Each `c_k` sums at most `min(n,m)` products, so:

\[
\boxed{|c_k|\le H=\min(n,m)\,A_{\max}B_{\max}.}
\]

This is a **sufficient, conservative bound** holding even with negative coefficients. Cancellation may make true coefficients smaller than H, yet you cannot rely on cancellation as a guarantee without knowing the answer beforehand.

For example, if A has length 4 with `A_max=100` and B has length 7 with `B_max=50`, then `H=4×100×50=20000`. With huge bases, H can exceed 64 bits even when individual inputs fit in `long`.

**Compute H using `BigInteger`** to avoid overflow in `min(n,m)×A_max×B_max`. Notably, `Math.abs(Long.MIN_VALUE)` returns a negative value because `2^63` cannot fit in positive signed `long`. In Java, `BigInteger.valueOf(value).abs()` handles it safely.

H lets us:
1. Detect when coefficients may be too large for reliable `double` rounding.
2. Prove **uniqueness of integer coefficients** from NTT modular residues when the product of moduli is large enough.
3. Choose how many primes or limb chunks are required for exact integer multiplication.

## 6. NTT Replaces Real FFT with Exact Modular Integer Arithmetic

**NTT (Number Theoretic Transform)** shares the same butterfly structure as FFT, operating over integers modulo a prime p. Instead of approximate `cos`/`sin`, it uses a root of unity `\omega` of **exact order N** modulo p.

Length-N radix-2 NTT requires `N | (p−1)` with prime p; choose primitive root g of p and set `\omega=g^{(p-1)/N} mod p`. The inverse transform uses `\omega^{-1}` and multiplies by `N^{-1} mod p`.

When modular arithmetic is implemented **without overflow**, forward NTT → pointwise multiplication → inverse NTT gives **exact convolution coefficients modulo p**:

\[
\boxed{\mathrm{NTTConv}_p(A,B)[k]\equiv c_k\pmod p.}
\]

With no floating-point numbers, **there is zero rounding error**. Still, a residue modulo p **is not automatically the true unreduced integer**. For example, modulo `p=7`, the integers `1`, `8`, and `−6` all share residue 1.

If a problem asks for convolution **modulo 998244353**, a single NTT with that prime suffices. If it requires **unreduced signed integer** coefficients, you must bound magnitudes and recover from enough moduli.

## 7. Two NTT Moduli and the Chinese Remainder Theorem

The Java program uses:

\[
p_1=998244353,\quad p_2=1004535809.
\]

Both have **primitive root 3**. For radix-2:
- `p1` supports N up to `2^{23}`;
- `p2` supports N up to `2^{21}`.

Because both moduli run at the same transform length, the code sets **`MAX_SIZE = 2^21`**. Any larger N violates NTT conditions for `p2`.

Product of moduli:

\[
\boxed{M=p_1p_2=1002772198720536577.}
\]

Because the primes are distinct, they are coprime. After both NTT convolutions, for each coefficient `c` we know:

\[
r_1=c\bmod p_1,\quad r_2=c\bmod p_2.
\]

CRT yields the unique `x∈[0,M)` matching both residues:

\[
t=((r_2-r_1)p_1^{-1})\bmod p_2,
\quad
\boxed{x=r_1+p_1 t}.
\]

For these two primes:

~~~text
M = 1002772198720536577
p1^(-1) mod p2 = 669690699
~~~

To recover signed integers, map to the symmetric range:

\[
\boxed{c=
\begin{cases}
x-M & x>M/2,\\
x & x\le M/2.
\end{cases}}
\]

### Recovery Guarantee: `2H < M`

Whenever the polynomial bound satisfies:

\[
\boxed{2H<M},
\]

every true coefficient lies in `[-H,H]`, strictly narrower than a full period M. Two distinct integers in `[-H,H]` cannot be congruent modulo M (their non-zero difference has magnitude `<M`). Thus the two residues uniquely determine **the true integer coefficient**.

**This is why `exactCRT` is "exact" within the checked bound**, not because it rounds near an integer.

With `M ≈ 1.00277×10^18`, the certified signed range is roughly `±5.01386×10^{17}`. The value `2^53+1 ≈ 9×10^{15}` **fits comfortably inside this range**, so NTT+CRT recovers it exactly even though `double` loses a bit.

### Bound Guard Intentionally Rejects Some Solvable Cases

The program checks `2×min(n,m)×max|a|×max|b|<M`. If this fails, it throws `CRT_BOUND_EXCEEDED` and **refuses to return a potentially wrapped coefficient**.

H is conservative: cancellation might keep true coefficients small even when H exceeds `M/2`. The educational code still **rejects** such inputs because safety is unproven; supporting them requires more primes, direct `BigInteger` for small inputs, or coefficient splitting.

### Why Is `long` Multiplication Safe for These Two Specific Primes?

Each residue lies in `[0,p−1]`. With the larger prime ~`1.005×10^9`, the product of two residues is below **1.01×10^18**, safely below `Long.MAX_VALUE ≈ 9.22×10^18`. Hence `long×long` before `%` never overflows for **these exact two primes**.

Likewise, `(r2−r1)×inv` in CRT and `p1×t+r1` stay below `1.01×10^18`. If you swap in larger primes, never assume overflow safety carries over; re-prove bounds or use `mulMod`/`BigInteger`.

### What If Coefficients Exceed `M/2`?

Options:
- Add **a third (or more) NTT prime** with `BigInteger` CRT, verifying **all primes support N**.
- **Coefficient splitting:** split large coefficients into smaller limbs, run multiple convolutions, and recombine with wide integers.
- Use **naive `BigInteger`** when polynomials are short.
- If the problem only asks for output modulo one prime, CRT signed recovery is unnecessary.

Never return wrapped CRT output and label it "exact coefficients" without a bound.

## 8. Negative-Coefficient Example and the Sign-Restoration Trap

Given:

~~~text
A = [-2, 3, -1]
B = [4, -5, 2]
~~~

Compute:

~~~text
c0 = (-2)*4                    = -8
c1 = (-2)*(-5) + 3*4           = 22
c2 = (-2)*2 + 3*(-5) + (-1)*4  = -23
c3 = 3*2 + (-1)*(-5)           = 11
c4 = (-1)*2                   = -2

C = [-8, 22, -23, 11, -2]
~~~

In NTT, a negative coefficient like `−8` is represented by `p−8`. CRT recovers `x=M−8` in `[0,M)`. After comparing against `M/2`, you must subtract M to restore `−8`. Skipping this step produces a massive positive integer near `10^18`, **completely wrong** even though both NTTs were exact modulo each prime.

## 9. Standalone Java 17 Program

The program below demonstrates **side-by-side**:
- `naiveBig`: exact `BigInteger` convolution used as the oracle.
- `fftRounded`: `double` complex FFT followed by `Math.round`, **with no exactness guarantee**.
- `ntt`: exact integer transform modulo p with bit-reversal and butterflies.
- `exactCRT`: two NTTs, CRT, `BigInteger` check for `2H<M`, and signed recovery.
- `verify`: 14,641 exhaustive small pairs plus 3,000 deterministic pairs with large coefficients, checking **every coefficient** against `BigInteger`.

Clear output contract: empty array times any array → `[]`; two non-empty arrays → array of length `n+m−1`. `exactCRT` accepts only NTT sizes up to `2^21` and certified bounds.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class PolynomialRoundingRecoveryDemo {
    static final long P1 = 998244353L;
    static final long P2 = 1004535809L;
    static final long ROOT = 3L;
    static final long M = P1 * P2;
    static final int MAX_SIZE = 1 << 21;
    static final long INV_P1_MOD_P2 = modPow(P1, P2 - 2, P2);

    // Exact oracle: every addition and multiplication uses BigInteger.
    static BigInteger[] naiveBig(long[] a, long[] b) {
        if (a.length == 0 || b.length == 0)
            return new BigInteger[0];

        BigInteger[] c =
                new BigInteger[a.length + b.length - 1];
        Arrays.fill(c, BigInteger.ZERO);
        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                c[i + j] = c[i + j].add(
                        BigInteger.valueOf(a[i])
                                .multiply(BigInteger.valueOf(b[j])));
            }
        }
        return c;
    }

    // Radix-2 FFT with real/imag; NO exactness guarantee.
    static void fft(double[] re, double[] im, boolean inv) {
        int n = re.length;
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            while ((j & bit) != 0) {
                j ^= bit;
                bit >>= 1;
            }
            j ^= bit;
            if (i < j) {
                double t = re[i];
                re[i] = re[j];
                re[j] = t;
                t = im[i];
                im[i] = im[j];
                im[j] = t;
            }
        }

        for (int len = 2; len <= n; len <<= 1) {
            double angle = (inv ? 2.0 : -2.0)
                    * Math.PI / len;
            double stepRe = Math.cos(angle);
            double stepIm = Math.sin(angle);

            for (int start = 0; start < n; start += len) {
                double wr = 1.0, wi = 0.0;
                for (int j = 0; j < len / 2; j++) {
                    int u = start + j, v = u + len / 2;
                    double vr = re[v] * wr - im[v] * wi;
                    double vi = re[v] * wi + im[v] * wr;
                    double ur = re[u], ui = im[u];

                    re[u] = ur + vr;
                    im[u] = ui + vi;
                    re[v] = ur - vr;
                    im[v] = ui - vi;

                    double nextWr = wr * stepRe - wi * stepIm;
                    wi = wr * stepIm + wi * stepRe;
                    wr = nextWr;
                }
            }
        }
        if (inv) {
            for (int i = 0; i < n; i++) {
                re[i] /= n;
                im[i] /= n;
            }
        }
    }

    static long[] fftRounded(long[] a, long[] b) {
        if (a.length == 0 || b.length == 0)
            return new long[0];

        long needLong = (long) a.length + b.length - 1L;
        if (needLong > Integer.MAX_VALUE)
            throw new IllegalArgumentException("Too many terms");
        int needed = (int) needLong;
        int n = 1;
        while (n < needed) {
            if (n > (1 << 29))
                throw new IllegalArgumentException("FFT too large");
            n <<= 1;
        }

        double[] ar = new double[n], ai = new double[n];
        double[] br = new double[n], bi = new double[n];
        for (int i = 0; i < a.length; i++)
            ar[i] = (double) a[i];
        for (int i = 0; i < b.length; i++)
            br[i] = (double) b[i];

        fft(ar, ai, false);
        fft(br, bi, false);
        for (int i = 0; i < n; i++) {
            double r = ar[i] * br[i] - ai[i] * bi[i];
            double imag = ar[i] * bi[i] + ai[i] * br[i];
            ar[i] = r;
            ai[i] = imag;
        }
        fft(ar, ai, true);

        long[] result = new long[needed];
        for (int i = 0; i < needed; i++)
            result[i] = Math.round(ar[i]);
        return result;
    }

    // Modular NTT; both moduli < 1.01e9 so long*long is safe.
    static long modPow(long a, long e, long mod) {
        long result = 1L;
        long x = a % mod;
        while (e > 0L) {
            if ((e & 1L) != 0L)
                result = result * x % mod;
            x = x * x % mod;
            e >>>= 1;
        }
        return result;
    }

    static long normalize(long value, long mod) {
        long r = value % mod;
        return r < 0L ? r + mod : r;
    }

    static void ntt(long[] a, boolean inverse, long mod) {
        int n = a.length;
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            while ((j & bit) != 0) {
                j ^= bit;
                bit >>= 1;
            }
            j ^= bit;
            if (i < j) {
                long temp = a[i];
                a[i] = a[j];
                a[j] = temp;
            }
        }

        for (int len = 2; len <= n; len <<= 1) {
            long root = modPow(
                    ROOT, (mod - 1L) / len, mod);
            if (inverse)
                root = modPow(root, mod - 2L, mod);

            for (int start = 0; start < n; start += len) {
                long w = 1L;
                for (int j = 0; j < len / 2; j++) {
                    long u = a[start + j];
                    long v = a[start + j + len / 2]
                            * w % mod;
                    a[start + j] = (u + v) % mod;
                    a[start + j + len / 2] =
                            (u - v + mod) % mod;
                    w = w * root % mod;
                }
            }
        }

        if (inverse) {
            long inverseN = modPow(n, mod - 2L, mod);
            for (int i = 0; i < n; i++)
                a[i] = a[i] * inverseN % mod;
        }
    }

    static long[] convolutionMod(
            long[] a, long[] b, int n,
            int needed, long mod) {
        long[] x = new long[n], y = new long[n];
        for (int i = 0; i < a.length; i++)
            x[i] = normalize(a[i], mod);
        for (int i = 0; i < b.length; i++)
            y[i] = normalize(b[i], mod);

        ntt(x, false, mod);
        ntt(y, false, mod);
        for (int i = 0; i < n; i++)
            x[i] = x[i] * y[i] % mod;
        ntt(x, true, mod);
        return Arrays.copyOf(x, needed);
    }

    static BigInteger maxAbs(long[] a) {
        BigInteger best = BigInteger.ZERO;
        for (long x : a) {
            BigInteger candidate =
                    BigInteger.valueOf(x).abs();
            if (candidate.compareTo(best) > 0)
                best = candidate;
        }
        return best;
    }

    // Exact within the domain certified by 2H<M.
    static long[] exactCRT(long[] a, long[] b) {
        if (a.length == 0 || b.length == 0)
            return new long[0];

        long requested = (long) a.length + b.length - 1L;
        if (requested > MAX_SIZE)
            throw new IllegalArgumentException(
                    "NTT_SIZE_EXCEEDED");

        BigInteger bound = BigInteger.valueOf(
                Math.min(a.length, b.length))
                .multiply(maxAbs(a))
                .multiply(maxAbs(b));
        if (bound.shiftLeft(1).compareTo(
                BigInteger.valueOf(M)) >= 0)
            throw new IllegalArgumentException(
                    "CRT_BOUND_EXCEEDED");

        int needed = (int) requested;
        int n = 1;
        while (n < needed) n <<= 1;

        long[] r1 = convolutionMod(a, b, n, needed, P1);
        long[] r2 = convolutionMod(a, b, n, needed, P2);
        long[] out = new long[needed];

        for (int i = 0; i < needed; i++) {
            long diff = (r2[i] - r1[i]) % P2;
            if (diff < 0L) diff += P2;
            long t = diff * INV_P1_MOD_P2 % P2;
            long x = r1[i] + P1 * t; // 0<=x<M
            out[i] = x > M / 2L ? x - M : x;
        }
        return out;
    }

    // Compare each coefficient against BigInteger, NO epsilon.
    static void checkPair(long[] a, long[] b,
                          boolean checkSmallFFT) {
        BigInteger[] expected = naiveBig(a, b);
        long[] actual = exactCRT(a, b);
        if (expected.length != actual.length)
            throw new AssertionError("Wrong output length");

        for (int i = 0; i < actual.length; i++) {
            if (!expected[i].equals(
                    BigInteger.valueOf(actual[i])))
                throw new AssertionError(
                        "Mismatch at coefficient " + i);
        }
        if (checkSmallFFT && !Arrays.equals(
                fftRounded(a, b), actual))
            throw new AssertionError("Small FFT mismatch");
    }

    // All arrays of length 0..4 over {-1,0,1}: 121 arrays.
    static List<long[]> smallPolynomials() {
        List<long[]> all = new ArrayList<>();
        List<long[]> layer = new ArrayList<>();
        all.add(new long[0]);
        layer.add(new long[0]);

        for (int length = 1; length <= 4; length++) {
            List<long[]> next = new ArrayList<>();
            for (long[] prefix : layer) {
                for (long x : new long[]{-1, 0, 1}) {
                    long[] cur = Arrays.copyOf(
                            prefix, prefix.length + 1);
                    cur[cur.length - 1] = x;
                    next.add(cur);
                }
            }
            all.addAll(next);
            layer = next;
        }
        return all;
    }

    static int seed = 4152026;
    static int randomInt(int bound) {
        seed = seed * 1664525 + 1013904223;
        return (int) (
                Integer.toUnsignedLong(seed) % bound);
    }

    record Stats(int exhaustive, int random, int total) {}

    static Stats verify() {
        List<long[]> list = smallPolynomials();
        if (list.size() != 121)
            throw new AssertionError("Wrong enumeration");

        int exhaustive = 0;
        for (long[] a : list) {
            for (long[] b : list) {
                checkPair(a, b, true);
                exhaustive++;
            }
        }

        int random = 0;
        for (int test = 0; test < 3000; test++) {
            int na = randomInt(11), nb = randomInt(11);
            long[] a = new long[na], b = new long[nb];
            boolean high = test % 3 == 0;
            int range = high ? 100_000_000 : 20_001;
            long shift = high ? 50_000_000L : 10_000L;

            for (int i = 0; i < na; i++)
                a[i] = randomInt(range) - shift;
            for (int i = 0; i < nb; i++)
                b[i] = randomInt(range) - shift;

            checkPair(a, b, false);
            random++;
        }

        if (exhaustive != 14641 || random != 3000)
            throw new AssertionError("Wrong test count");
        return new Stats(exhaustive, random,
                         exhaustive + random);
    }

    public static void main(String[] args) {
        long[] a = {1, 2, 3};
        long[] b = {4, 5};

        System.out.println("simple.naive="
                + Arrays.toString(naiveBig(a, b)));
        System.out.println("simple.fftRounded="
                + Arrays.toString(fftRounded(a, b)));
        System.out.println("simple.exactCRT="
                + Arrays.toString(exactCRT(a, b)));

        long[] signedA = {-2, 3, -1};
        long[] signedB = {4, -5, 2};
        System.out.println("signed.fftRounded="
                + Arrays.toString(
                    fftRounded(signedA, signedB)));
        System.out.println("signed.exactCRT="
                + Arrays.toString(
                    exactCRT(signedA, signedB)));
        System.out.println("empty.exactCRT="
                + Arrays.toString(
                    exactCRT(new long[0], b)));

        long[] precision = {9_007_199_254_740_993L};
        long[] one = {1};
        System.out.println("precision.fftRounded="
                + Arrays.toString(
                    fftRounded(precision, one)));
        System.out.println("precision.exactCRT="
                + Arrays.toString(
                    exactCRT(precision, one)));

        try {
            exactCRT(new long[]{1_000_000_000L},
                     new long[]{1_000_000_000L});
            throw new AssertionError(
                    "Expected bound rejection");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "boundGuard=" + ex.getMessage());
        }

        System.out.println("moduli=[" + P1 + ", " + P2 + "]");
        System.out.println("modulusProduct=" + M);

        Stats stats = verify();
        System.out.println(
                "testedSmall=" + stats.exhaustive());
        System.out.println(
                "testedRandom=" + stats.random());
        System.out.println(
                "testedTotal=" + stats.total());
    }
}
~~~

Save as **`PolynomialRoundingRecoveryDemo.java`** and run with **JDK 17 or later**:

~~~bash
javac PolynomialRoundingRecoveryDemo.java
java PolynomialRoundingRecoveryDemo
~~~

**Expected output:**

~~~text
simple.naive=[4, 13, 22, 15]
simple.fftRounded=[4, 13, 22, 15]
simple.exactCRT=[4, 13, 22, 15]
signed.fftRounded=[-8, 22, -23, 11, -2]
signed.exactCRT=[-8, 22, -23, 11, -2]
empty.exactCRT=[]
precision.fftRounded=[9007199254740992]
precision.exactCRT=[9007199254740993]
boundGuard=CRT_BOUND_EXCEEDED
moduli=[998244353, 1004535809]
modulusProduct=1002772198720536577
testedSmall=14641
testedRandom=3000
testedTotal=17641
~~~

**Interpreting key output lines:**
- Matching rounded FFT and `exactCRT` on small-coefficient samples **does not** prove FFT is always exact.
- `precision.fftRounded` is off by 1 because **`double` cannot represent `2^53+1`**. At `N=1`, that error has nothing to do with butterflies.
- `precision.exactCRT` succeeds because the true coefficient lies within the certified CRT range.
- `boundGuard` shows the code proactively **rejecting an uncertified recovery**, rather than returning wrapped residues.
- `modulusProduct` is M, proven to fit in signed `long`; the code does not automatically handle coefficients exceeding the two-prime recovery window.
- Summary stats count test cases run, **not speed benchmarks**.

### Additional Notes on the Code

**1. Never skip `2H<M`.** If a true coefficient is `M+5`, both residues match `5` identically. CRT cannot distinguish `5` from `M+5` from the two residues alone. The bound resolves that ambiguity.

**2. `Long.MIN_VALUE`.** The `BigInteger` bound uses `BigInteger.valueOf(x).abs()`, avoiding negative overflow from `Math.abs(Long.MIN_VALUE)`.

**3. Empty inputs.** If either array is empty, it returns `[]` without invoking size-0 NTT. If both arrays have length 1, `N=1`, butterfly loops do not execute, and multiplication + CRT remain exact.

**4. NTT size limit.** The code enforces required coefficients `≤2^21`; N is the smallest power of 2, so `N≤2^21` as well. Larger N requires changing primes or transform structure; never exceed limits blindly.

**5. Multiplication cost.** With these two primes, residue products stay `<1.01×10^{18}`, keeping `long` multiplication safe inside NTT. If swapping in primes near `Integer.MAX_VALUE`, re-verify bounds before reusing the code verbatim.

## 10. Testing with an Independent Oracle

The test suite generates **all polynomials of length `0..4`** with coefficients in `{-1,0,1}`:

\[
1+3+9+27+81=121\text{ arrays}.
\]

All ordered pairs `(A,B)` total:

\[
\boxed{121^2=14641\text{ pairs}.}
\]

Each pair is evaluated with **`naiveBig`**, **`exactCRT`**, and for the small group, **`fftRounded`**. `checkPair` compares **all coefficients** for **exact equality**, never using an epsilon to mask differences.

An additional **3,000 deterministically generated pairs** via a fixed-seed 32-bit PRNG cover:
- Lengths 0 through 10.
- Positive/negative coefficients around `±10,000`.
- A subset with larger coefficients around `±50,000,000`; convolutions still stay within the two-prime bound at these short lengths.

The random group **does not** require `fftRounded` to match `exactCRT`, since part of the lesson is showing where `double` becomes unreliable. That group verifies **bounded NTT+CRT** against `BigInteger`.

| Group | Pairs | Verified against |
| --- | ---: | --- |
| Exhaustive 121×121 arrays | 14,641 | `BigInteger`, `exactCRT`, small FFT |
| Deterministic with negatives & large values | 3,000 | `BigInteger` vs. `exactCRT` |
| **Total** | **17,641** | Exact coefficient-by-coefficient integer match |

The NTT/CRT implementation matched the independent oracle across all **17,641 pairs** with zero discrepancies. Meanwhile, the `2^53+1` example demonstrates that rounded `double` FFT **carries no universal exactness guarantee**.

**Never treat finite testing as a proof for all inputs.** Correctness over the supported domain still relies on:
- Valid NTT roots for N under both primes.
- Overflow-free modular additions/multiplications in `long`.
- Exact CRT reconstruction of two residues.
- `2H<M` guaranteeing unique signed integer recovery.

## 11. Proof of Correctness for NTT+CRT Recovery

### Proposition A — No High-Degree Wrap-Around

Because `N≥n+m−1`, every coefficient index pair satisfies `i+j≤n+m−2<N`. Hence circular convolution modulo N **never wraps** high-degree terms into lower indices. The leading terms of the NTT result equal the linear convolution **modulo p**.

### Proposition B — NTT Produces Exact Residues

For power-of-2 N dividing `p−1` (`N|(p−1)`), an N-th primitive root exists. Forward and inverse transforms are mutually inverse linear maps modulo p. Pointwise multiplication corresponds to circular convolution. Because the code uses exact integer modular arithmetic, NTT returns `r_i = c_k mod p_i`.

### Proposition C — CRT Produces the Unique Representative Modulo M

Because `p1` and `p2` are distinct primes, they are coprime. For any residue pair, CRT produces a unique `x` in `[0,M)` satisfying both congruences. The formula `x=r1+p1×(((r2−r1)×p1^{-1}) mod p2)` constructs that exact representative.

### Proposition D — The Interval `[-H,H]` Uniquely Determines `c`

Each `c_k` has magnitude `≤H` by the triangle inequality. Whenever `2H<M`, any two distinct integers in `[-H,H]` have a non-zero difference of magnitude `<M` and cannot be congruent modulo M. Therefore the unique symmetric representative in that interval is the true `c_k`.

Combining all four propositions: **`exactCRT` returns exact integer coefficients**, subject to the stated size, modulus, bound, and arithmetic preconditions.

## 12. Complexity and Choosing an Algorithm

Let `L=n+m−1` and N be the smallest power of 2 `≥L`.

| Method | Time | Memory | Correctness |
| --- | --- | --- | --- |
| Naive `BigInteger` | O(nm) `BigInteger` ops | O(L) `BigInteger`s | Exact; bit complexity depends on coefficient size |
| `double` FFT + round | O(N log N) float ops | O(N) `double`s | **Approximate**; requires error bound for recovery |
| Single NTT mod p | O(N log N) modular ops | O(N) | Exact **mod p** |
| Two NTTs + CRT | O(N log N) + O(L) CRT | O(N) `long`s | Exact signed integers if `2H<M` |
| Multi-prime NTT + `BigInteger` CRT | Scales with prime count | O(N) per transform + CRT | Exact when modulus product & N conditions hold |

For small `n,m`, naive multiplication can be faster by avoiding FFT/NTT overhead. For large `n,m` with moderate coefficients, FFT or NTT provides massive speedups. For huge coefficients requiring exactness, consider **multi-prime NTT + CRT** or **coefficient splitting**; two primes cannot handle arbitrary `long[]` inputs automatically.

Never assume a `BigInteger` multiplication takes O(1) bit time; the O(nm) count in the table measures coefficient-pair operations, excluding multi-precision bit cost.

## 13. Typical Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| FFT without padding to `n+m−1` | Aliased circular convolution | Pick next power of 2 `≥n+m−1` |
| Forgetting `/N` in IFFT | Scaled coefficients | Normalize inverse properly |
| Returning all N entries instead of `n+m−1` | Outputs extra padding | Slice to true product length |
| Casting arbitrary `long`s to `double` unchecked | Precision lost immediately | Check `2^53+1`, consider exact NTT |
| "Near an integer" ⇒ "exact" | Can be near the **wrong integer** | Prove error bound `|y−c|<0.5` |
| Inspecting only imaginary parts after IFFT | Misses real-part errors | Do not use as correctness proof |
| Direct `long` coefficient multiplication | Can overflow before addition | Use `BigInteger` or safe modular ops |
| `Math.abs(Long.MIN_VALUE)` in bound check | Bound can stay negative | Use `BigInteger.abs` |
| NTT with N beyond prime limit | No valid N-th root exists | Enforce `N≤2^21` |
| Skipping `%` after butterfly | Values exceed range | Reduce every transform step mod p |
| Recombining CRT but forgetting negatives | Returns `M−8` instead of `−8` | Shift to symmetric range |
| Skipping `2H<M` check | Ambiguous recovery mod M | Add primes, split, or reject |
| Changing primes without checking `long` multiply | Modular overflow | Re-prove product bounds |
| Treating a tiny passing test as proof for all FFT | Misses large-scale/cancellation errors | Combine proofs with independent oracles |
| Using float FFT as an oracle for float FFT | Both can fail identically | Compare against `BigInteger` or exact CRT |

## 14. Practice Exercises with Answers

**Exercise 1.** `A=[2,1]`, `B=[3,4]`. What is their convolution?

*Answer:* `[6,11,4]`.

**Exercise 2.** `A` has length 5, `B` has length 4. Minimum radix-2 N?

*Answer:* `5+4−1=8`, so `N=8`.

**Exercise 3.** `A` has length 5, `B` has length 5. Minimum N?

*Answer:* Needs 9 coefficients; `N=16`.

**Exercise 4.** Why does `N=2` DFT yield `[2,2]` instead of `[1,2,1]` for `[1,1]×[1,1]`?

*Answer:** The degree-2 coefficient wraps into degree 0 in circular convolution.

**Exercise 5.** Which `long` coefficient gives a trivial counterexample for `double`?

*Answer:* `9007199254740993 = 2^53+1`, which rounds to `9007199254740992` in `double`.

**Exercise 6.** Given proven `|y−c|<0.5` for integer `c` and `y=7.49`, what is `c`?

*Answer:* `7`, certified by the **error bound**, not merely closeness to 7.

**Exercise 7.** If FFT outputs exact `y=100`, does that prove `c=100`?

*Answer:* Not without a proven error bound / arithmetic precision guarantee.

**Exercise 8.** `A` has length 4, `max|a|=100`; `B` has length 7, `max|b|=50`. What is H?

*Answer:* `4×100×50=20,000`.

**Exercise 9.** CRT yields `x=M−8`, and true coefficients are known to lie in the signed window. What is `c`?

*Answer:* `c=x−M=−8`.

**Exercise 10.** Why aren't two moduli alone enough to recover unbounded integer coefficients?

*Answer:* A residue pair identifies only a congruence class modulo M; you need a bound or more moduli.

**Exercise 11.** What does the condition `2H<M` guarantee?

*Answer:* Every integer in `[-H,H]` is uniquely determined by its residue modulo M.

**Exercise 12.** Why must an NTT prime support N?

*Answer:* We need an element of exact order N; for prime p, N must divide `p−1`.

**Exercise 13.** What is the maximum shared N supported by both primes in this lesson?

*Answer:* `2^21`, limited by `p2` supporting at most `2^21`.

**Exercise 14.** If `p2` is swapped for a much larger prime, is `long` modular multiplication automatically safe?

*Answer:* No; check the maximum product of two residues before `%`.

**Exercise 15.** If `2H≥M` yet true coefficients happen to stay small via cancellation, what does `exactCRT` do?

*Answer:* Rejects it because recovery is uncertified; use another approach.

**Exercise 16.** Why does the oracle use `BigInteger`?

*Answer:* To prevent overflow in intermediate products/sums and provide exact mathematical truth.

**Exercise 17.** After NTT, what is the residue of coefficient `−2`?

*Answer:* `p−2` modulo p; after CRT and symmetric shifting, it returns to `−2`.

**Exercise 18.** What is the complexity of FFT/NTT in N?

*Answer:* `O(N log N)` for a radix-2 transform.

**Exercise 19.** Does a small output coefficient `c` prove that intermediate `double` operations were accurate?

*Answer:* No; large cancelling products can wipe out low-order precision bits.

**Exercise 20.** If coefficients reach `10^30`, is `long`-returning `exactCRT` sufficient?

*Answer:* No; use more primes with `BigInteger` CRT or an appropriate `BigInteger` multiplier.

**Exercise 21.** Why isn't comparing two `double` FFT implementations enough to prove exactness?

*Answer:* Both implementations can suffer the exact same precision loss or input rounding.

**Exercise 22.** Both arrays have many elements, all equal to 0. How long is the result?

*Answer:* `n+m−1` zeros, with `H=0`, so CRT easily satisfies the bound.

## 15. Pre-Submission Checklist

1. Confirm the operation is **linear convolution**, not circular convolution.
2. Choose N as a power of 2 at least `n+m−1`, checking transform limits.
3. Confirm inverse FFT scales by `1/N` and slices to the required element count.
4. **Never claim exactness** solely from `Math.round` or tiny imaginary parts.
5. For `double` FFT, prove an absolute error bound `<1/2` if exact integers are required.
6. Check precision loss near `2^53`, negative values, and heavy cancellations.
7. For NTT, validate primes, primitive roots, and supported N.
8. Compute bound H using `BigInteger`, properly handling `Long.MIN_VALUE`.
9. When reconstructing signed values from two residues, certify **`2H<M`**.
10. Ensure CRT uses the right modular inverse and maps `x>M/2` to `x−M`.
11. Prove `long` modular multiplications **cannot overflow for the chosen primes**.
12. Throw/fallback cleanly when bounds or sizes are exceeded; never return uncertified values.
13. Cross-check against direct `BigInteger` multiplication on exhaustive small suites and extreme cases.
14. Benchmark across `n,m`, coefficient sizes, and memory limits; never assume FFT always beats naive on small polynomials.

## Summary

FFT accelerates polynomial multiplication, yet recovering integer coefficients via **rounding in `double`** is valid only when **absolute error is proven strictly below `1/2`** and outputs fit in the target integer type. Precision loss can strike right when casting `2^53+1` to `double`, before a single butterfly runs; "very close to an integer" **is not a correctness certificate**.

NTT eliminates floating-point error using exact modular integer arithmetic. Combining primes `998244353` and `1004535809` via CRT yields `M=1002772198720536577`. With `H=min(n,m)max|a|max|b|` and **`2H<M`**, CRT recovers **every signed integer coefficient exactly** within the certified range. The Java 17 code validates preconditions before returning results and has been verified against an independent model across **17,641 polynomial pairs**, including negatives and large magnitudes.
