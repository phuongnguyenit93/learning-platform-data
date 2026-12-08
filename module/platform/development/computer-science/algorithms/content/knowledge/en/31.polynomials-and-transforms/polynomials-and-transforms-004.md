# Discrete Fourier Transform and the Polynomial-Evaluation Perspective

The **Discrete Fourier Transform** (*DFT*) has a crucial interpretation in algorithms: it converts a **coefficient sequence** of a polynomial into the **sequence of values of that polynomial at the N-th roots of unity**. The inverse transform (*Inverse DFT, IDFT*) recovers the coefficients from those values. **FFT** (*Fast Fourier Transform*) is a fast algorithm for computing the DFT/IDFT, not a different mathematical transform from the DFT.

The primary motivation in numeric and polynomial algorithms is **polynomial multiplication**: direct coefficient multiplication requires O(nm) operations, whereas in **point-value form** the product polynomial is obtained simply by multiplying corresponding values. Using FFT, we can convert coefficients to values, multiply pointwise, and convert back to coefficients in **O(N log N)** time, where N is the padded transform length.

This lesson progresses from polynomial representations, N-th roots of unity, DFT/IDFT and its invertibility proof, to radix-2 FFT, even–odd splitting, **linear vs. circular convolution**, the **zero-padding condition N≥n+m−1**, complex arithmetic, and floating-point error. It includes a **standalone runnable Java 17+ program**, concrete output, direct DFT and O(nm) oracles, and practice exercises.

## 1. Two Ways to Represent a Polynomial

Given:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots+a_{n-1}x^{n-1}.
\]

In **coefficient form**, we store:

~~~text
A(x) = 1 + 2x + 3x^2
coefficients = [1,2,3]

index:        0 1 2
coefficient:  1 2 3
~~~

The sequence is ordered from **lowest degree to highest degree**: index `i` holds the coefficient of \(x^i\). This is the ordering expected by the Java code in this lesson. If a problem provides coefficients highest-degree-first, reverse them before multiplying.

In **point-value form**, we pick N distinct points \(x_0,x_1,\ldots,x_{N-1}\) and store:

\[
(x_0,A(x_0)),\ (x_1,A(x_1)),\ldots,\ (x_{N-1},A(x_{N-1})).
\]

Example for \(A(x)=1+2x+3x^2\):

~~~text
x       A(x)
0       1
1       6
2       17
~~~

Three values at three distinct points uniquely determine a polynomial of degree **less than 3**, because the difference of two polynomials of degree under 3 cannot have three distinct roots unless it is the zero polynomial.

### Evaluating a Polynomial via Horner's Method

To evaluate A at a single point x, **Horner's method** uses:

\[
A(x)=(\cdots((a_{n-1}x+a_{n-2})x+a_{n-3})\cdots)x+a_0.
\]

Cost is O(n), ideal for **a single evaluation**. However, evaluating at N distinct points one by one with Horner takes O(nN). The DFT chooses a special set of points to evaluate at all N points simultaneously in O(N log N) via FFT.

## 2. Why Does Point-Value Form Make Multiplication Simple?

Given:

\[
A(x)=1+2x+3x^2,\qquad B(x)=4+5x.
\]

Product:

\[
C(x)=A(x)B(x)=4+13x+22x^2+15x^3.
\]

In coefficient form, computing \(c_k\) requires scanning all index pairs `(i,j)` with `i+j=k`:

\[
\boxed{c_k=\sum_{i+j=k}a_i b_j.}
\]

This is **linear convolution**. Direct multiplication of two polynomials with n and m coefficients takes O(nm) multiplications.

At **any single point x**, multiplication is trivial:

\[
\boxed{C(x)=A(x)B(x).}
\]

Once we know `A(x_k)` and `B(x_k)` at **the same N points `x_k`**, we obtain N values of C in just **N scalar multiplications**, without convolving coefficients:

~~~text
A values: A(x0), A(x1), ..., A(xN-1)
B values: B(x0), B(x1), ..., B(xN-1)

C values: A(x0)*B(x0), ..., A(xN-1)*B(xN-1)
~~~

We then **interpolate** from the values `C(x_k)` back to the coefficients \(c_0,c_1,\ldots\). DFT/IDFT handles both **evaluation** and **recovery** efficiently on a carefully chosen set of points.

**Critical requirement:** both polynomials must be evaluated at **the exact same points**. Multiplying `A(x_k)` by `B(y_k)` when `x_k≠y_k` generally does not yield `C(x_k)`.

## 3. The N-th Roots of Unity

Define:

\[
\boxed{\omega_N=e^{-2\pi i/N}
=\cos(2\pi/N)-i\sin(2\pi/N)}.
\]

This is a **primitive N-th root of unity** in the complex numbers:

\[
\omega_N^N=1
\]

and \(1,\omega_N,\omega_N^2,\ldots,\omega_N^{N-1}\) are N distinct points spaced evenly around the unit circle.

These form the DFT evaluation points:

\[
\boxed{x_k=\omega_N^k,\quad k=0,\ldots,N-1.}
\]

For N=4:

~~~text
                 +i  = omega^3
                  |
                  |
 -1 = omega^2 ----+---- +1 = omega^0
                  |
                  |
                 -i  = omega^1

omega_4 = -i
~~~

Because the exponent uses a **negative angle**, the powers progress clockwise starting from 1.

### Two Identities Driving FFT

When N is even:

\[
\omega_N^{N/2}=-1.
\]

And:

\[
(\omega_N^k)^2=\omega_{N/2}^k.
\]

The first identity causes paired outputs to differ only by a plus/minus sign. The second lets us reuse DFT values of length **N/2**.

## 4. Defining DFT as Polynomial Evaluation

Given a sequence of N coefficients \(a_0,\ldots,a_{N-1}\):

\[
A(x)=\sum_{j=0}^{N-1}a_jx^j.
\]

Under this lesson's convention, the **forward DFT** is:

\[
\boxed{
X_k=\sum_{j=0}^{N-1}a_j\omega_N^{kj}
=A(\omega_N^k),\quad k=0,\ldots,N-1.
}
\]

Thus, the DFT is simply a vector of N values of one polynomial evaluated at N specially chosen points.

### Example for N=4

Take \(a=[1,2,3,0]\), i.e.:

\[
A(x)=1+2x+3x^2.
\]

Values:

| k | Point \(\omega_4^k\) | A at that point |
|---|---|---|
| 0 | \(1\) | \(6\) |
| 1 | \(-i\) | \(-2-2i\) |
| 2 | \(-1\) | \(2\) |
| 3 | \(i\) | \(-2+2i\) |

For example:

\[
A(-i)=1-2i+3(-1)=-2-2i.
\]

Therefore:

\[
\boxed{DFT([1,2,3,0])=[6,-2-2i,2,-2+2i].}
\]

Computing directly from the definition involves N sums of N terms each, taking **O(N²)** time. **FFT** computes the exact same values while exploiting root-of-unity symmetries in **O(N log N)** time.

### Are DFT and FFT Different?

- **DFT** is the **mathematical transform** from coefficients to point values.
- **FFT** is the **family of fast algorithms** that compute the DFT/IDFT.
- The mathematical output of the forward FFT **is the DFT**, not a different object.
- DFT exists for N=3,5,6,...; the **radix-2 FFT** code in this lesson restricts N to powers of 2.

Avoid saying "DFT is O(N²) while FFT is O(N log N)" as if DFT were an algorithm with a fixed complexity. More accurately, **direct DFT evaluation** takes O(N²), while an **appropriate FFT algorithm** computes the DFT faster.

## 5. The Inverse Transform (IDFT)

The N-th roots of unity satisfy a finite orthogonality relation:

\[
\boxed{
\sum_{k=0}^{N-1}\omega_N^{k(j-\ell)}
=
\begin{cases}
N,&j\equiv\ell\pmod N,\\
0,&j\not\equiv\ell\pmod N.
\end{cases}
}
\]

If `j≡ℓ (mod N)`, every term is 1, so the sum is N. If `j≢ℓ`, set \(q=\omega_N^{j-\ell}\). Then `q≠1` while `q^N=1`, so:

\[
1+q+\cdots+q^{N-1}
=\frac{1-q^N}{1-q}=0.
\]

From this follows the **IDFT**:

\[
\boxed{
a_j=\frac1N\sum_{k=0}^{N-1}
X_k\omega_N^{-kj}.
}
\]

Substituting \(X_k=\sum_t a_t\omega_N^{kt}\):

\[
\begin{aligned}
\frac1N\sum_kX_k\omega_N^{-kj}
&=\frac1N\sum_t a_t\sum_k\omega_N^{k(t-j)}\\
&=a_j.
\end{aligned}
\]

All terms with `t≠j` cancel, leaving only `t=j`.

### Sign and Normalization Conventions

In this lesson:

- **Forward FFT/DFT:** exponent \(-2\pi ikj/N\); no division by N.
- **Inverse FFT/IDFT:** exponent \(+2\pi ikj/N\); divide by **1/N** once.

Some references swap the signs or split the normalization factor (`1/√N` on both). Any choice is valid if applied **consistently**. Mixing the sign convention from one reference with the scaling from another yields incorrect recovered coefficients.

For `[1,2,3,0]`, applying IDFT to \([6,-2-2i,2,-2+2i]\) recovers **[1,2,3,0]** in exact arithmetic.

## 6. "Polynomial Evaluation" View vs. "Frequency" View

In signal processing, \(a_j\) typically represents time-domain samples, and \(X_k\) represents **frequency** components. In polynomial algorithms, no physical interpretation is required: \(X_k\) is simply the evaluation \(A(\omega_N^k)\).

Both viewpoints share **the exact same formula**:

\[
X_k=\sum_j a_j e^{-2\pi ikj/N}.
\]

The key to polynomial multiplication is:

\[
(A\cdot B)(x_k)=A(x_k)B(x_k).
\]

Pipeline:

~~~text
Coefficients of A --FFT--> Values of A at roots of unity
                                         |
                                         | pointwise multiply
                                         |
Coefficients of B --FFT--> Values of B at same roots of unity
                                         |
                               Values of C
                                         |
                                        IDFT
                                         |
                               Coefficients of C
~~~

Because of this, FFT appears frequently in **polynomial multiplication**, **sequence convolution**, **counting pairs by index sum**, **large-integer multiplication**, and combinatorics.

## 7. Even–Odd Splitting Yields Radix-2 FFT

Assume N is a power of 2. Split the polynomial:

\[
A(x)=a_0+a_1x+a_2x^2+a_3x^3+\cdots.
\]

Define:

\[
E(y)=a_0+a_2y+a_4y^2+\cdots,
\]

\[
O(y)=a_1+a_3y+a_5y^2+\cdots.
\]

We have:

\[
\boxed{A(x)=E(x^2)+xO(x^2).}
\]

Evaluating at \(\omega_N^k\):

\[
A(\omega_N^k)
=E(\omega_{N/2}^k)
+\omega_N^k O(\omega_{N/2}^k).
\]

Evaluating at \(\omega_N^{k+N/2}\) and using \(\omega_N^{N/2}=-1\):

\[
A(\omega_N^{k+N/2})
=E(\omega_{N/2}^k)
-\omega_N^k O(\omega_{N/2}^k).
\]

For \(k=0,\ldots,N/2-1\), set:

\[
u=E(\omega_{N/2}^k),\quad
v=\omega_N^kO(\omega_{N/2}^k).
\]

We obtain two outputs:

\[
\boxed{X_k=u+v,\qquad X_{k+N/2}=u-v.}
\]

Combining a pair \(u,v\) into \(u+v\) and \(u-v\) is called a **butterfly**.

### Why Is It Fast?

Each problem of size N reduces to **two problems of size N/2** plus O(N) butterfly operations:

\[
T(N)=2T(N/2)+O(N).
\]

When `N=2^r`, the decomposition tree has r levels, each doing O(N) work:

\[
\boxed{T(N)=O(N\log_2N).}
\]

FFT does not approximate or omit DFT values. It exploits root-of-unity symmetry to **compute the exact same result with fewer operations**.

## 8. Iterative In-Place FFT, Bit-Reversal, and Twiddle Factors

The Java code uses **iterative in-place radix-2 FFT** to avoid allocating many temporary arrays during recursion.

Steps:

1. Permute elements into **bit-reversal** order.
2. Run butterfly stages for `len=2,4,8,...,N`.
3. Within each block of length `len`, pair elements `u,v` separated by `len/2`.
4. Multiply the `v` element by the **twiddle** factor \(e^{\pm2\pi ij/len}\).
5. Store `u+v` and `u-v` into their respective positions.
6. For inverse FFT, flip the angle sign and divide every element by N at the end.

### Bit-Reversal Example for N=8

The 3 bits of each index are reversed:

~~~text
0 = 000 -> 000 = 0
1 = 001 -> 100 = 4
2 = 010 -> 010 = 2
3 = 011 -> 110 = 6
4 = 100 -> 001 = 1
5 = 101 -> 101 = 5
6 = 110 -> 011 = 3
7 = 111 -> 111 = 7

Order after bit-reversal:
[0,4,2,6,1,5,3,7]
~~~

After permuting, stage `len=2` pairs adjacent elements; stage `len=4` combines halves of length 2; stage `len=8` combines halves of length 4.

### Complex Numbers Cannot Be Multiplied Component-Wise

Given \(z_1=a+bi\) and \(z_2=c+di\):

\[
\boxed{z_1z_2=(ac-bd)+(ad+bc)i.}
\]

When multiplying the spectra of two polynomials, **both real and imaginary parts** must be used. Never multiply real parts alone and discard imaginary parts; the DFT of a real-coefficient polynomial generally has non-zero imaginary components.

### Stage-Level Twiddle Factors

For each length `len`:

\[
w_{step}=\cos(2\pi/len)\mp i\sin(2\pi/len)
\]

for forward/inverse FFT according to the sign convention. Within each butterfly block, start at `w=1` and update `w = w * w_step` at each step. This avoids calling `Math.cos` and `Math.sin` inside the innermost butterfly loop.

## 9. Multiplying Polynomials with FFT: Six Core Steps

Suppose polynomial A has **n coefficients** and B has **m coefficients**, with `n,m>0`:

**Step 1.** Product coefficient length:

\[
\boxed{needed=n+m-1}.
\]

Since `deg(A)≤n−1` and `deg(B)≤m−1`, `deg(A·B)≤n+m−2`, requiring at most `n+m−1` coefficients.

**Step 2.** Pick N as the smallest power of 2 satisfying:

\[
\boxed{N\ge needed}.
\]

**Step 3.** Zero-pad both sequences to length N:

~~~text
A=[1,2,3] -> [1,2,3,0]
B=[4,5]   -> [4,5,0,0]
N=4
~~~

**Step 4.** Compute forward FFT of both arrays at the same N-th roots of unity.

**Step 5.** Multiply corresponding values:

\[
Z_k=X_kY_k.
\]

**Step 6.** Compute IDFT to recover product coefficients and take the **first `needed` elements**.

For our example:

\[
(1+2x+3x^2)(4+5x)
=4+13x+22x^2+15x^3.
\]

Coefficient result:

~~~text
[4,13,22,15]
~~~

### Sanity Check at x=2

`A(2)=17` and `B(2)=14`. Their product is 238.

`C(2)` for `[4,13,22,15]`:

\[
4+13(2)+22(4)+15(8)=238.
\]

Evaluating at one point is a useful check, yet **insufficient** to prove all coefficients are right: distinct polynomials can agree at a point. Use a direct multiplication oracle to verify every coefficient in tests.

## 10. Why Padding Cannot Be Skipped: Circular Convolution

Pointwise multiplication of length-N DFTs corresponds to **circular convolution** of length N:

\[
\boxed{
c^{circle}_k=\sum_{i=0}^{N-1}
a_i b_{(k-i)\bmod N}.
}
\]

If the true polynomial product has terms at \(x^N,x^{N+1},...\), they **wrap around** into lower-degree terms via:

\[
x^N\equiv1\pmod{x^N-1}.
\]

This is **aliasing** in convolution.

### Counterexample with Insufficient N

`A=[1,2,3]`, `B=[4,5]`. The linear product has length 4:

~~~text
linear convolution:
[4,13,22,15]
~~~

If circular convolution of length 3 is performed, the degree-3 coefficient 15 wraps into degree 0:

~~~text
circular convolution length 3:
[4+15,13,22] = [19,13,22]
~~~

This is **not** the ordinary polynomial product.

### Two Distinct Reasons to Zero-Pad

- **Mathematical correctness:** we need `N≥n+m−1` so the linear product does not wrap around.
- **Radix-2 FFT requirement:** N must be a power of 2.

A direct DFT of length `N=5` exists, and if `needed≤5` there is no aliasing. However, the radix-2 FFT code here requires `N=1,2,4,8,16,...`. Do not confuse these two conditions.

### Proof of Correctness When N Is Large Enough

Let `C=A·B`, so `deg(C)≤n+m−2<N`. We obtain N values:

\[
Z_k=A(\omega_N^k)B(\omega_N^k)=C(\omega_N^k).
\]

N values of a polynomial of degree `<N` at N distinct points uniquely determine C. IDFT recovers the coefficients of that polynomial, yielding the exact **linear convolution**. When N is too small, the point values cannot distinguish C from `C mod (x^N−1)`, causing aliasing.

## 11. Java 17+: Iterative In-Place FFT and Polynomial Multiplication

The program **DiscreteFourierPolynomialDemo.java**:

- Uses two arrays `double[] real` and `double[] imag` to represent a complex vector.
- Implements **in-place** radix-2 FFT with bit-reversal, butterflies, and division by N on inverse.
- Multiplies two `long[]` coefficient arrays in **ascending degree order**. Because it converts to `double` and uses `Math.round`, this multiplication is intended for **small integer examples**, not guaranteed exact for arbitrary `long` inputs.
- Chooses N as the smallest power of 2 not less than `n+m−1`.
- Supports `N=1`, empty coefficient arrays, negative coefficients, zero polynomials, and rejects invalid FFT sizes.
- The `MAX_FFT_SIZE` limit is a demo resource cap, not a mathematical limit of the DFT.
- Self-checks 100 complex vectors against **direct DFT** and **IDFT round-trip**, plus 200 small integer polynomial products against **O(nm)** multiplication.

~~~java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.Random;
import java.util.StringJoiner;

public class DiscreteFourierPolynomialDemo {
    static final int MAX_FFT_SIZE = 1 << 20;

    static void fft(double[] real, double[] imag, boolean inverse) {
        Objects.requireNonNull(real, "real");
        Objects.requireNonNull(imag, "imag");
        int n = real.length;

        if (n == 0 || n != imag.length || (n & (n - 1)) != 0
                || n > MAX_FFT_SIZE) {
            throw new IllegalArgumentException(
                "FFT size must be a supported positive power of two"
            );
        }

        // Bit-reversal permutation.
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            while ((j & bit) != 0) {
                j ^= bit;
                bit >>= 1;
            }
            j ^= bit;

            if (i < j) {
                double t = real[i];
                real[i] = real[j];
                real[j] = t;
                t = imag[i];
                imag[i] = imag[j];
                imag[j] = t;
            }
        }

        // Butterfly stages of lengths 2, 4, 8, ..., n.
        for (int len = 2; len <= n;) {
            double angle = 2.0 * Math.PI / len
                * (inverse ? 1.0 : -1.0);
            double stepReal = Math.cos(angle);
            double stepImag = Math.sin(angle);

            for (int start = 0; start < n; start += len) {
                double wr = 1.0;
                double wi = 0.0;

                for (int j = 0; j < len / 2; j++) {
                    int u = start + j;
                    int v = u + len / 2;

                    double vr = real[v] * wr - imag[v] * wi;
                    double vi = real[v] * wi + imag[v] * wr;
                    double ur = real[u];
                    double ui = imag[u];

                    real[u] = ur + vr;
                    imag[u] = ui + vi;
                    real[v] = ur - vr;
                    imag[v] = ui - vi;

                    double newWr = wr * stepReal - wi * stepImag;
                    wi = wr * stepImag + wi * stepReal;
                    wr = newWr;
                }
            }

            if (len == n) {
                break;
            }
            len <<= 1;
        }

        if (inverse) {
            for (int i = 0; i < n; i++) {
                real[i] /= n;
                imag[i] /= n;
            }
        }
    }

    private static int chooseSize(long needed) {
        if (needed < 1 || needed > MAX_FFT_SIZE) {
            throw new IllegalArgumentException(
                "product length exceeds FFT demo budget"
            );
        }
        int size = 1;
        while (size < needed) {
            size <<= 1;
        }
        return size;
    }

    // Floating-point FFT convolution, rounded to long.
    // Demonstration only: use small integer coefficients.
    static long[] multiply(long[] a, long[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (a.length == 0 || b.length == 0) {
            return new long[0];
        }

        long needed = (long) a.length + b.length - 1L;
        int n = chooseSize(needed);
        double[] ar = new double[n];
        double[] ai = new double[n];
        double[] br = new double[n];
        double[] bi = new double[n];

        for (int i = 0; i < a.length; i++) {
            ar[i] = a[i];
        }
        for (int i = 0; i < b.length; i++) {
            br[i] = b[i];
        }

        fft(ar, ai, false);
        fft(br, bi, false);

        for (int i = 0; i < n; i++) {
            double cr = ar[i] * br[i] - ai[i] * bi[i];
            double ci = ar[i] * bi[i] + ai[i] * br[i];
            ar[i] = cr;
            ai[i] = ci;
        }
        fft(ar, ai, true);

        long[] result = new long[(int) needed];
        for (int i = 0; i < result.length; i++) {
            result[i] = Math.round(ar[i]);
        }
        return result;
    }

    // Independent O(n*m) reference for small integers.
    static long[] naiveMultiply(long[] a, long[] b) {
        if (a.length == 0 || b.length == 0) {
            return new long[0];
        }
        long[] out = new long[a.length + b.length - 1];
        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                out[i + j] += a[i] * b[j];
            }
        }
        return out;
    }

    static long evaluateSmall(long[] coefficients, long x) {
        long value = 0L;
        for (int i = coefficients.length - 1; i >= 0; i--) {
            value = value * x + coefficients[i];
        }
        return value;
    }

    static String formatSpectrum(double[] real, double[] imag) {
        StringJoiner result = new StringJoiner(", ", "[", "]");
        for (int i = 0; i < real.length; i++) {
            double r = Math.abs(real[i]) < 1e-9 ? 0.0 : real[i];
            double im = Math.abs(imag[i]) < 1e-9 ? 0.0 : imag[i];
            result.add(String.format(
                Locale.US, "(%.3f%+.3fi)", r, im
            ));
        }
        return result.toString();
    }

    static String formatReal(double[] real) {
        StringJoiner result = new StringJoiner(", ", "[", "]");
        for (double x : real) {
            double v = Math.abs(x) < 1e-9 ? 0.0 : x;
            result.add(String.format(Locale.US, "%.3f", v));
        }
        return result.toString();
    }

    // Independent direct O(n^2) DFT oracle on small complex vectors.
    static void checkDirectDftAndInverse() {
        int checks = 0;

        for (int n : new int[] {1, 2, 4, 8, 16}) {
            for (int test = 0; test < 20; test++) {
                double[] re = new double[n];
                double[] im = new double[n];

                for (int j = 0; j < n; j++) {
                    re[j] = (test * 7 + j * 3) % 11 - 5;
                    im[j] = (test + j * 2) % 7 - 3;
                }

                double[] originalReal = re.clone();
                double[] originalImag = im.clone();
                double[] directReal = new double[n];
                double[] directImag = new double[n];

                for (int k = 0; k < n; k++) {
                    for (int j = 0; j < n; j++) {
                        double theta = -2.0 * Math.PI * k * j / n;
                        double c = Math.cos(theta);
                        double s = Math.sin(theta);
                        directReal[k] += originalReal[j] * c
                            - originalImag[j] * s;
                        directImag[k] += originalReal[j] * s
                            + originalImag[j] * c;
                    }
                }

                fft(re, im, false);
                for (int k = 0; k < n; k++) {
                    if (Math.abs(re[k] - directReal[k]) > 1e-8
                            || Math.abs(im[k] - directImag[k]) > 1e-8) {
                        throw new AssertionError(
                            "FFT/direct DFT mismatch at n=" + n
                        );
                    }
                }

                fft(re, im, true);
                for (int k = 0; k < n; k++) {
                    if (Math.abs(re[k] - originalReal[k]) > 1e-8
                            || Math.abs(im[k] - originalImag[k]) > 1e-8) {
                        throw new AssertionError(
                            "IDFT round-trip mismatch at n=" + n
                        );
                    }
                }
                checks++;
            }
        }
        System.out.println(
            "Direct DFT and inverse checks: PASS (" + checks + " cases)"
        );
    }

    static void checkNaiveConvolution() {
        Random random = new Random(2026L);
        int checks = 200;

        for (int test = 0; test < checks; test++) {
            long[] a = new long[1 + random.nextInt(8)];
            long[] b = new long[1 + random.nextInt(8)];
            for (int i = 0; i < a.length; i++) {
                a[i] = random.nextInt(11) - 5;
            }
            for (int i = 0; i < b.length; i++) {
                b[i] = random.nextInt(11) - 5;
            }

            if (!Arrays.equals(multiply(a, b), naiveMultiply(a, b))) {
                throw new AssertionError(
                    "FFT/naive convolution mismatch at test=" + test
                );
            }
        }
        System.out.println(
            "Naive convolution checks: PASS (" + checks + " cases)"
        );
    }

    public static void main(String[] args) {
        double[] real = {1, 2, 3, 0};
        double[] imag = {0, 0, 0, 0};

        fft(real, imag, false);
        System.out.println("DFT [1,2,3,0]: "
            + formatSpectrum(real, imag));

        fft(real, imag, true);
        System.out.println("IDFT: " + formatReal(real));

        long[] a = {1, 2, 3};
        long[] b = {4, 5};
        long[] c = multiply(a, b);
        System.out.println("A=" + Arrays.toString(a));
        System.out.println("B=" + Arrays.toString(b));
        System.out.println("C=A*B=" + Arrays.toString(c));
        System.out.println(
            "C(2)=" + evaluateSmall(c, 2)
            + "; A(2)*B(2)="
            + (evaluateSmall(a, 2) * evaluateSmall(b, 2))
        );

        System.out.println("(1+x)^2="
            + Arrays.toString(
                multiply(new long[] {1, 1}, new long[] {1, 1})
            ));
        System.out.println("Signed product="
            + Arrays.toString(
                multiply(new long[] {2, -1, 3}, new long[] {1, 4})
            ));
        System.out.println("Zero polynomial product="
            + Arrays.toString(
                multiply(new long[] {0, 0}, new long[] {7, 0})
            ));
        System.out.println("Empty coefficient array product="
            + Arrays.toString(
                multiply(new long[] {}, new long[] {5})
            ));

        checkDirectDftAndInverse();
        checkNaiveConvolution();

        try {
            fft(new double[3], new double[3], false);
        } catch (IllegalArgumentException e) {
            System.out.println("Invalid FFT size rejected: "
                + e.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 DiscreteFourierPolynomialDemo.java
java DiscreteFourierPolynomialDemo
~~~

**Stdout for the data and conventions above:**

~~~text
DFT [1,2,3,0]: [(6.000+0.000i), (-2.000-2.000i), (2.000+0.000i), (-2.000+2.000i)]
IDFT: [1.000, 2.000, 3.000, 0.000]
A=[1, 2, 3]
B=[4, 5]
C=A*B=[4, 13, 22, 15]
C(2)=238; A(2)*B(2)=238
(1+x)^2=[1, 2, 1]
Signed product=[2, 7, -1, 12]
Zero polynomial product=[0, 0, 0]
Empty coefficient array product=[]
Direct DFT and inverse checks: PASS (100 cases)
Naive convolution checks: PASS (200 cases)
Invalid FFT size rejected: FFT size must be a supported positive power of two
~~~

### Reading the Java Code

**In-place FFT:** `fft` transforms `real` and `imag` in place. When `inverse=true`, it flips the angle sign and finally divides both real and imaginary arrays by N. `N=1` is valid: zero butterfly stages execute, leaving the element unchanged.

**Bit-reversal:** the permutation loop reverses index bits to place elements in the order needed for iterative butterfly passes, so each subsequent stage processes contiguous blocks.

**Butterfly:** `vr,vi` multiplies the `v` branch by the twiddle factor. Save `ur,ui` **before overwriting** so `u+v` and `u-v` are computed from the original values.

**Spectrum multiplication:** never multiply real parts alone; complex multiplication uses `cr=ar*br-ai*bi`, `ci=ar*bi+ai*br` with original values before overwriting.

**Choosing N:** `chooseSize` picks the smallest power of 2 at least `needed`, preventing wraparound during polynomial multiplication. If either input is empty, the program returns an empty array per API contract.

**Rounding:** `Math.round` recovers integer outputs for **small integer coefficients**. For large coefficients, huge N, or guaranteed exactness, this code **offers no arithmetic guarantee**; use NTT/CRT or an exact algorithm.

**Display formatting:** `formatSpectrum` snaps tiny values near 0 to 0 to avoid printing `-0.000`, formatting to three decimal places under `Locale.US`. This affects **printing only**, not internal computation.

**Oracles:** `checkDirectDftAndInverse` runs the O(N²) definition against FFT on 100 complex vectors and verifies round-trip inversion, while `checkNaiveConvolution` checks 200 small integer polynomial pairs using nested loops. Both are independent of the butterfly algorithm.

## 12. Complexity Analysis

For two polynomials of n and m coefficients, let N be the smallest power of 2 with `N≥n+m−1`.

- Copy and zero-pad: O(N).
- Forward FFT of A: O(N log N).
- Forward FFT of B: O(N log N).
- Pointwise complex multiplication (N pairs): O(N).
- Inverse FFT: O(N log N).
- Extract `needed` coefficients: O(n+m).

Total:

\[
\boxed{\text{Time }O(N\log N).}
\]

The Java code allocates four `double` arrays of length N for the two complex vectors, plus the result array of length `needed`:

\[
\boxed{\text{Auxiliary space }O(N).}
\]

When n and m are comparable, FFT reduces time complexity from **O(nm)** for direct multiplication to roughly **O((n+m)\log(n+m))**.

**Do not use FFT for very small polynomials.** When polynomials have only a few coefficients, two simple loops are shorter, easier to test, and free of floating-point error. FFT incurs trigonometric overhead, array allocations, and bit-reversal permutations.

## 13. Floating-Point Error in Double-Based FFT

In exact mathematics, `IDFT(DFT(a))` equals `a` identically. On a computer, FFT relies on `Math.cos`, `Math.sin`, and `double` arithmetic, introducing rounding error.

An exact mathematical coefficient of 13 might come back as:

~~~text
12.999999999999996
~~~

An exact zero coefficient might come back as:

~~~text
-0.000000000000002
~~~

When **true coefficients are known to be small integers** and error stays safely small, rounding to the nearest integer usually recovers the exact result. However, there is no universal guarantee:

- `double` has only **53 bits of significand precision**.
- Very large coefficients cannot be represented exactly.
- Rounding errors accumulate across butterfly stages.
- Cancellation between large nearly equal numbers reduces precision.
- `Math.round` does not guarantee that integer coefficients were recovered accurately.

If a problem demands **exact integer polynomial multiplication**, especially with large coefficients, consider **NTT** over suitable prime moduli, possibly combined with **CRT** to reconstruct full integers.

### What Is NTT?

**Number Theoretic Transform** is the analog of DFT over a **finite field modulo p**, using a primitive N-th root of unity modulo p.

Whenever N divides `p−1` and a valid root and modular inverse of N are chosen, butterfly stages and inverse transforms run **with zero floating-point error**. The direct result gives coefficients **modulo p**, not automatically unreduced integers exceeding p. Recovering exact integers without modulo requires value-range bounds and often multiple NTT primes plus CRT.

Even in NTT, modular multiplications must guard against integer overflow on fixed-width data types.

## 14. Useful DFT Properties

### Linearity

For vectors a, b of length N and scalars \(\alpha,\beta\):

\[
DFT(\alpha a+\beta b)
=\alpha DFT(a)+\beta DFT(b).
\]

This follows immediately from linearity of summation.

### Circular Convolution

\[
\boxed{DFT(a\circledast b)=DFT(a)\odot DFT(b)}
\]

where \(\circledast\) denotes length-N circular convolution and \(\odot\) denotes pointwise multiplication. To obtain linear convolution, pad to a sufficiently large N.

### Conjugate Symmetry for Real Inputs

If every `a_j` is real, then:

\[
\boxed{X_{N-k}=\overline{X_k}}
\]

with indices taken modulo N. For instance, `DFT([1,2,3,0])` has `X_1=−2−2i` and `X_3=−2+2i`, which are complex conjugates. `X_0` is real; when N is even, `X_{N/2}` is also real.

### Parseval's Theorem Under Our Normalization

\[
\boxed{
\sum_{j=0}^{N-1}|a_j|^2
=\frac1N\sum_{k=0}^{N-1}|X_k|^2.
}
\]

The `1/N` factor matches our **unnormalized forward DFT**. Changing the normalization convention alters the constant on the right-hand side.

## 15. Edge Cases and How to Handle Them

| Case | Handling / Explanation |
|---|---|
| FFT length N=1 | Valid, element stays unchanged |
| FFT length N=0 | Rejected by demo API |
| FFT length N=3 | DFT exists, but radix-2 code rejects it |
| Mismatched `real`/`imag` lengths | Throws exception |
| Two single-coefficient polynomials | Result has one coefficient |
| One empty coefficient array | Demo returns `[]` |
| Zero polynomial `[0]` | Product keeps a single zero coefficient |
| Polynomials with trailing zeros | Result keeps all `n+m−1` slots, including trailing zeros |
| Negative coefficients | Demo handles them on small integer inputs |
| Exact modulo p multiplication needed | Consider NTT if suitable roots exist |
| Very large exact integers needed | Do not trust `Math.round(double)` without error bounds |
| N less than `n+m−1` | Circular convolution aliasing occurs |
| Forgetting `/N` in inverse | Coefficients scaled by N |
| Evaluating A(x) at a single point | O(n) Horner is simpler |
| Repeatedly multiplying by the same polynomial | Cache the fixed polynomial's spectrum if N and points match |
| Very sparse polynomials | Non-zero term multiplication can beat FFT |

**Subtle difference in zero-polynomial representations:** `[]` has no coefficients and acts as zero per API contract; `[0]` represents a polynomial with one zero coefficient. A multiplication function may strip trailing zeros if canonical output is required, as long as the convention is consistent. The demo retains all `n+m−1` coefficients for easy comparison with O(nm) convolution.

## 16. Common Pitfalls

1. **Thinking DFT is inherently O(N²)** instead of a transform computable via FFT.
2. **Missing that DFT is polynomial evaluation at N points**, treating the sum merely as an opaque formula.
3. **Reversing the exponent sign**, producing conjugate imaginary parts contrary to convention.
4. **Forgetting to divide by N in IDFT**, scaling results by N.
5. **Multiplying two vectors evaluated at different points**, failing to produce `C(x)`.
6. **Setting `N = max(n,m)`**, causing aliasing when the product needs `n+m−1` coefficients.
7. **Assuming circular convolution always equals linear convolution**, overlooking wraparound.
8. **Multiplying real×real and imag×imag**, violating complex multiplication rules.
9. **Reversing coefficient order**, whereas `a[i]` must be the coefficient of `x^i`.
10. **Broken bit-reversal**, causing butterflies to read wrong elements.
11. **Wrong sign on twiddle factors**, corrupting forward/inverse DFT.
12. **Reading overwritten butterfly slots** before computing both `u+v` and `u−v`.
13. **Passing `N=3` to a radix-2 FFT** without validation.
14. **Failing to support `N=1`**, which is completely valid.
15. **Not truncating output to `n+m−1` coefficients**, returning padded zeros.
16. **Assuming `Math.round` is always exact for any `long` inputs**, ignoring `double` precision limits.
17. **Rounding non-integer real coefficients**, destroying fractional results.
18. **Checking only summary test counts without inspecting individual coefficients**, hiding edge bugs.
19. **Checking only `C(2)=A(2)B(2)`** instead of comparing the full vector against an oracle.
20. **Mistaking NTT for unreduced integer arithmetic**, forgetting results are modulo p.
21. **Ignoring overflow inside NTT modular multiplication**, breaking exactness despite sound theory.
22. **Using `==` on `double` outputs in tests**, causing false failures from rounding.
23. **Assuming FFT always beats O(nm)** at all sizes, ignoring overhead.
24. **Not testing negative coefficients**, hiding sign mistakes.
25. **Not testing padding right at power-of-2 boundaries** (where `n+m−1` just exceeds a power of 2).

## 17. Verification Using Independent Oracles

Any FFT implementation should be tested against **non-FFT mechanisms** on small inputs.

**Direct DFT Oracle.** For small `N=1,2,4,8,16`, compute \(X_k=\sum_j a_j e^{-2\pi ikj/N}\) directly via nested loops and compare real and imaginary parts against FFT. The Java code tests **20 complex vectors** per N, totaling 100 cases.

**IDFT Round-Trip Oracle.** On the same 100 vectors, run forward then inverse FFT and verify each entry is close to the original input. This catches sign, scaling, permutation, and butterfly bugs.

**Polynomial Multiplication Oracle.** On small integers, compute:

~~~text
C = zeros[n+m-1]

for i in 0..n-1:
    for j in 0..m-1:
        C[i+j] += A[i]*B[j]
~~~

Compare all rounded FFT coefficients against C. This oracle is completely independent because it uses no roots of unity, trig functions, or DFT. The Java code uses a fixed `Random` seed to run 200 cases.

### Representative Test Suite

| A | B | Product coefficients |
|---|---|---|
| [1,2,3] | [4,5] | [4,13,22,15] |
| [1,1] | [1,1] | [1,2,1] |
| [2,−1,3] | [1,4] | [2,7,−1,12] |
| [5] | [7] | [35] |
| [0] | [7] | [0] |
| [0,0] | [7,0] | [0,0,0] |
| [] | [5] | [] |

Always include cases where `needed` is an exact power of 2 and one more than a power of 2, as size jumps commonly expose padding bugs.

## 18. Self-Study Questions

**Exercise 1.** What does DFT convert a coefficient sequence into?

*Answer:* The **values of the polynomial at the N-th roots of unity**.

**Exercise 2.** What is the N=4 DFT of `[1,2,3,0]`?

*Answer:* \([6,-2-2i,2,-2+2i]\).

**Exercise 3.** Under this lesson's convention, what sign does forward DFT use in its exponent?

*Answer:* **Negative**; IDFT uses a positive sign and divides by N.

**Exercise 4.** Why does the IDFT exist?

*Answer:* Because the N-th roots of unity form an invertible evaluation matrix; the orthogonality sum cancels all other coefficients except the target index.

**Exercise 5.** When multiplying two polynomials in point-value form, what condition must both vectors satisfy?

*Answer:* Both must be evaluated at **the same set of points `x_k`**.

**Exercise 6.** Write the even–odd decomposition of `A(x)`.

*Answer:* \(A(x)=E(x^2)+xO(x^2)\), where E holds even-indexed coefficients and O holds odd-indexed coefficients.

**Exercise 7.** How does a butterfly produce two outputs from `u` and `v`?

*Answer:* **u+v** and **u−v**.

**Exercise 8.** What are the time complexities of direct DFT and radix-2 FFT?

*Answer:* **O(N²)** and **O(N log N)** respectively.

**Exercise 9.** A has 5 coefficients and B has 3 coefficients. At most how many coefficients does the product require?

*Answer:* **7**, because `5+3−1=7`.

**Exercise 10.** For the two polynomials above, what is the smallest radix-2 N to choose?

*Answer:* **8**.

**Exercise 11.** For `A=[1,2,3]`, `B=[4,5]`, what happens if `N=3` is used?

*Answer:* Circular convolution produces **[19,13,22]**, differing from the linear convolution **[4,13,22,15]**.

**Exercise 12.** Why does `N≥n+m−1` prevent aliasing?

*Answer:* The product's degree is less than N, so no term of degree `≥N` wraps around into lower degrees.

**Exercise 13.** How does the output change if you forget to divide by N in IDFT?

*Answer:* Under exact arithmetic, every recovered coefficient is scaled by **N**.

**Exercise 14.** Does the DFT exist for `N=3`?

*Answer:* Yes. Only the sample radix-2 FFT requires N to be a power of 2.

**Exercise 15.** If one polynomial has only a single coefficient, is FFT needed?

*Answer:* No; scaling each coefficient by a constant takes O(n).

**Exercise 16.** Does rounding `double` outputs after IDFT always yield the exact `long` polynomial product?

*Answer:* **No**. Floating-point error and precision limits can corrupt coefficients.

**Exercise 17.** When exact polynomial multiplication modulo a suitable prime is needed, what should you consider?

*Answer:* **NTT**. If large unreduced integers must be reconstructed, combine multiple NTT moduli with **CRT**.

**Exercise 18.** Why is `C(2)=A(2)B(2)` alone insufficient to prove all coefficients are right?

*Answer:* Two different polynomials can share the same value at a single point; all coefficients or enough evaluation points must be checked.

**Exercise 19.** For real inputs, how are DFT values `X_k` and `X_{N-k}` related?

*Answer:* They are **complex conjugates** of each other.

**Exercise 20.** Which oracles can independently verify an FFT implementation?

*Answer:* **Direct O(N²) DFT**, **IDFT round-trip**, and **O(nm) polynomial multiplication** on small inputs.

**Summary:** The DFT evaluates a length-N polynomial at the **N-th roots of unity**; IDFT interpolates back to coefficients via root orthogonality. Radix-2 FFT splits **even and odd coefficients** and combines them with butterflies in **O(N log N)** time. To multiply two polynomials of lengths n and m, pad to **N≥n+m−1**, run FFT on both, multiply pointwise, and run IDFT. If N is too small, circular **aliasing** corrupts the linear product. The Java 17 implementation demonstrates both the algorithm and verification oracles; when **exact** large-integer products are required, analyze `double` rounding bounds or switch to NTT/CRT.
