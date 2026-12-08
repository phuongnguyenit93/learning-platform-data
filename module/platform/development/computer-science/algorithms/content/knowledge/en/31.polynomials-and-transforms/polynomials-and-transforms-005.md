# FFT via Even–Odd Divide and Conquer

**Topic:** Computer Science Algorithms · Polynomials and Transforms

## 1. Why Does FFT Appear in Polynomial Problems?

A polynomial can be represented by a **coefficient array**:

\[
A(x)=a_0+a_1x+a_2x^2+\cdots+a_{n-1}x^{n-1}.
\]

The array `A=[1,2,3]` means `A(x)=1+2x+3x²`. With `B=[4,5]`, we have `B(x)=4+5x`.

Direct multiplication:

\[
A(x)B(x)=4+13x+22x^2+15x^3.
\]

Thus the product coefficient array is:

~~~text
A = [1, 2, 3]
B = [4, 5]
A * B = [4, 13, 22, 15]
~~~

**Ordinary polynomial multiplication** loops over every coefficient pair `a_i,b_j` and adds `a_i×b_j` to the degree-`i+j` term, costing O(nm) for arrays of lengths n and m.

**FFT (Fast Fourier Transform)** computes the **Discrete Fourier Transform (DFT)** on N values in O(N log N) operations, rather than the O(N²) of the direct DFT summation. Combining FFT with the convolution theorem lets us multiply two polynomials in **O(N log N)** time when N is chosen at least `n+m−1` and rounded up to a power of 2.

This lesson focuses on **Cooley–Tukey radix-2 FFT via even–odd divide and conquer**: splitting sequences by even/odd indices, recursively computing two smaller DFTs, and combining them with **butterflies** and **N-th roots of unity**. We then build a Java 17 implementation supporting forward/inverse FFT, polynomial multiplication, and testing against slow DFT and direct multiplication, while carefully addressing floating-point error and limitations.

## 2. DFT: From Coefficients to Values at Roots of Unity

Let `a[0..N−1]` be a complex sequence. Define:

\[
\omega_N=e^{-2\pi i/N},
\]

where \(i^2=-1\). This is a primitive N-th root of unity:

\[
\omega_N^N=1,\qquad
\omega_N^{N/2}=-1
\]

(when N is even), and the N values \(\omega_N^0,\omega_N^1,\ldots,\omega_N^{N-1}\) are all distinct.

**Forward DFT** (negative sign convention in the exponent):

\[
\boxed{
X[k]=\sum_{j=0}^{N-1}a[j]\omega_N^{jk},
\qquad 0\le k<N.
}
\]

Viewing `A(x)=∑ a[j]x^j`, `X[k]` is simply A **evaluated at `x=ω_N^k`**. FFT does not change the mathematical meaning of the DFT; it merely computes the exact same values **faster**.

### 2.1. Four-Point Sequence Example

Take:

~~~text
a = [1, 2, 3, 0]
N = 4
omega_4 = -i
~~~

Compute from the definition:

\[
X[0]=1+2+3+0=6.
\]

\[
X[1]=1+2(-i)+3(-1)+0(i)=-2-2i.
\]

\[
X[2]=1+2(-1)+3(1)+0(-1)=2.
\]

\[
X[3]=1+2(i)+3(-1)+0(-i)=-2+2i.
\]

Hence:

~~~text
DFT([1,2,3,0]) = [6, -2-2i, 2, -2+2i]
~~~

Complex values are not a bug: even when input coefficients are real, evaluations at complex roots generally have imaginary parts.

### 2.2. Direct DFT Complexity

There are N outputs `X[k]`, each a sum of N terms; direct computation takes **O(N²)** complex operations. Radix-2 FFT exploits the algebraic structure of powers of `ω_N` to avoid redundant work.

## 3. Even–Odd Divide and Conquer

Assume **N is a power of 2**, `N≥2`. Split the coefficients into **even and odd indices**:

\[
A(x)=A_{\mathrm{even}}(x^2)+xA_{\mathrm{odd}}(x^2),
\]

where:

\[
A_{\mathrm{even}}(y)=a_0+a_2y+a_4y^2+\cdots,
\]

\[
A_{\mathrm{odd}}(y)=a_1+a_3y+a_5y^2+\cdots.
\]

Specifically, for `a=[a0,a1,a2,a3,a4,a5,a6,a7]`:

~~~text
even = [a0, a2, a4, a6]
odd  = [a1, a3, a5, a7]
~~~

Notice that \(\omega_N^{2k}=\omega_{N/2}^k\). Let:
- `E[k]` be the size-`N/2` DFT of the even-indexed coefficients.
- `O[k]` be the size-`N/2` DFT of the odd-indexed coefficients.

Evaluating the original polynomial at \(\omega_N^k\):

\[
X[k]=E[k]+\omega_N^kO[k].
\]

Because \(\omega_N^{k+N/2}=-\omega_N^k\), the same `E[k]` and `O[k]` also determine the opposite point:

\[
X[k+N/2]=E[k]-\omega_N^kO[k].
\]

These two equations form the **butterfly**:

\[
\boxed{
\begin{aligned}
t&=\omega_N^kO[k],\\
X[k]&=E[k]+t,\\
X[k+N/2]&=E[k]-t,
\end{aligned}
\qquad 0\le k<N/2.
}
\]

Rather than computing two N-term sums independently, each butterfly needs only **one complex multiplication and two complex additions/subtractions** once the two halves are ready.

### 3.1. Why Not Split Contiguously in Half?

The split here is by **index parity (even/odd)**, not the first half `a[0..N/2)` and second half `a[N/2..N)`. The identity `A(x)=A_even(x²)+xA_odd(x²)` is the foundation of decimation-in-time radix-2 FFT.

If you split into contiguous halves and still apply the even/odd butterfly equations, the algorithm no longer matches that algebraic decomposition and yields wrong DFT values.

### 3.2. Base Case

When `N=1`, the sequence has a single element `a0`, and its DFT is `a0` itself:

\[
DFT_1([a_0])=[a_0].
\]

This stops the recursion. Standard radix-2 FFT requires `N≥1` to be a power of 2; an empty sequence is not a valid transform size in this version.

## 4. Butterfly Trace on `[1,2,3,0]`

Split:

~~~text
a = [1, 2, 3, 0]
even = [1, 3]
odd  = [2, 0]
~~~

Two size-2 DFTs:
- `DFT2([1,3]) = [1+3, 1−3]` = **[4,−2]**.
- `DFT2([2,0]) = [2+0, 2−0]` = **[2,2]**.

Set `E=[4,−2]`, `O=[2,2]`.

### Butterfly k=0

\[
\omega_4^0=1,\quad t=1\times O[0]=2.
\]

Thus:

\[
X[0]=4+2=6,\qquad X[2]=4-2=2.
\]

### Butterfly k=1

\[
\omega_4^1=-i,\quad t=(-i)\times O[1]=-2i.
\]

Thus:

\[
X[1]=-2-2i,\qquad X[3]=-2+2i.
\]

Combining in order `k=0,1,2,3`:

~~~text
E = [ 4, -2 ]
O = [ 2,  2 ]
X = [ 6, -2-2i, 2, -2+2i ]
~~~

This matches the direct DFT calculation from Section 2 identically, confirming our **exponent sign**, **index ordering**, and **butterfly formulas**.

## 5. Complexity of Even–Odd FFT

For `N≥2` a power of 2, each call:
1. Splits into two sequences of length `N/2`: O(N).
2. Recursively runs two FFTs of size `N/2`.
3. Combines `N/2` butterflies: O(N).

Hence:

\[
T(N)=2T(N/2)+O(N),\qquad T(1)=O(1).
\]

By the Master Theorem, or across `log₂N` recursion levels of O(N) work each:

\[
\boxed{T(N)=O(N\log N)}.
\]

Compared to O(N²) direct DFT, the operation count drops dramatically for large N. For instance, at `N=2²⁰`, FFT scales like `N log₂N` rather than `N²`.

**Memory:** this illustrative recursive version allocates `even`, `odd`, and `answer` arrays at each call, using **O(N)** peak live auxiliary array space down a deep recursion path plus O(log N) stack frames; **total elements allocated over the entire execution** can reach O(N log N). An iterative in-place FFT using a **bit-reversal permutation** reduces allocations, but this lesson intentionally uses even–odd recursion because it mirrors the mathematical proof directly.

## 6. Inverse FFT (IFFT) and Normalization Rules

The DFT is invertible. With the negative sign in forward DFT:

\[
X[k]=\sum_{j=0}^{N-1}a[j]e^{-2\pi ijk/N},
\]

the **Inverse DFT (IDFT)** uses a positive sign and divides by N:

\[
\boxed{
a[j]=\frac1N\sum_{k=0}^{N-1}X[k]e^{+2\pi ijk/N}.
}
\]

Therefore, to turn forward FFT into inverse FFT:
- Negate the rotation angle: use **+2π/N** instead of **−2π/N**.
- **Divide every output element by N once.**

An alternative is dividing by 2 at every butterfly level during IFFT; across `log₂N` levels, the total divisor is N. Both are equivalent if applied consistently. The program in this lesson **normalizes only in the outermost wrapper**, never inside recursive calls.

### 6.1. Why Divide by N?

Root-of-unity orthogonality gives:

\[
\sum_{k=0}^{N-1}\omega_N^{k(j-\ell)}
=\begin{cases}
N & j=\ell,\\
0 & j\ne\ell.
\end{cases}
\]

Substituting the DFT formula into the IDFT cancels every mismatched index and counts the matching index N times, requiring `1/N` to recover `a[j]`.

**Forgetting to divide by N** causes IFFT to return `N×a[j]` instead of `a[j]`.

## 7. Polynomial Multiplication via Convolution

For `A=[a0,...,a_{n−1}]` and `B=[b0,...,b_{m−1}]`, the t-th coefficient of their product is:

\[
\boxed{c_t=\sum_{i+j=t}a_ib_j}.
\]

This is **linear convolution**. In standard array form, the length is **n+m−1** when both arrays are non-empty.

The convolution theorem for length-N DFT states:

\[
DFT_N(c)=DFT_N(a)\odot DFT_N(b),
\]

where \(\odot\) is **element-wise multiplication**. However, a length-N DFT naturally computes **circular convolution**. To make circular convolution agree with linear convolution, we must zero-pad enough so **indices never wrap around**.

### 7.1. Choosing the Zero-Padding Length

If A has length n and B has length m, we require:

\[
\boxed{N\ge n+m-1}.
\]

For radix-2 FFT, pick:

\[
N=2^{\lceil \log_2(n+m-1)\rceil}
\]

for `n,m>0`, i.e., **the smallest power of 2 at least `n+m−1`**.

Then:
1. Allocate two length-N arrays, copy coefficients, and fill remaining entries with 0.
2. Compute `FA=FFT(A)` and `FB=FFT(B)`.
3. Multiply pointwise: `FC[k]=FA[k]×FB[k]`.
4. Compute `C=IFFT(FC)`.
5. Keep only the **first `n+m−1` elements** as the linear product.

If either input array is empty, this API specifies returning an empty array without calling FFT of length 0.

### 7.2. Verification Example in Both Coefficient and Frequency Domains

`A=[1,2,3]` and `B=[4,5]`. Linear product length is `3+2−1=4`, so `N=4` (already a power of 2).

After padding:

~~~text
A4 = [1, 2, 3, 0]
B4 = [4, 5, 0, 0]
~~~

Forward FFT:

~~~text
FA = [6, -2-2i, 2, -2+2i]
FB = [9, 4-5i, -1, 4+5i]
~~~

Pointwise product:

~~~text
FC = [54, -18+2i, -2, -18-2i]
~~~

IFFT of FC (dividing by 4) gives:

~~~text
[4, 13, 22, 15]
~~~

Check against direct multiplication:
- `c0=1×4=4`.
- `c1=1×5+2×4=5+8=13`.
- `c2=2×5+3×4=10+12=22`.
- `c3=3×5=15`.

**Mathematically, the results match identically**; using `double`, tiny numerical noise near 0 or integers may appear.

### 7.3. What Happens If Padding Is Too Short?

The linear product has four coefficients `[4,13,22,15]`. If you compute circular convolution of length `N=3` (mathematically), index 3 **folds** onto index 0:

~~~text
Linear:   [ 4, 13, 22, 15 ]
Cyclic N=3:
  index0 = 4 + 15 = 19
  index1 = 13
  index2 = 22
Result:   [19, 13, 22]
~~~

This is **aliasing / wrap-around**, not the desired linear polynomial product. Our radix-2 code rejects `N=3`; the example merely illustrates how circular convolution differs from linear convolution.

### 7.4. Negative, Fractional, and Trailing-Zero Coefficients

Complex FFT handles negative and decimal `double` coefficients:
- `A=[−1,2]`, `B=[3,−1]` → `[−3,7,−2]`.
- `A=[0.5,−1]`, `B=[2,0.25]` → `[1,−1.875,−0.25]`.
- `A=[0,0]`, `B=[3,4]` → `[0,0,0]`, keeping **array length `2+2−1`**, even though the polynomial is mathematically zero.
- `A=[]` or `B=[]` → `[]` per API contract.
- Two single-coefficient polynomials use `N=1`; FFT returns the single entry and multiplies the two scalars directly.

Do not strip trailing zeros automatically if the API contract guarantees output length `n+m−1`.

## 8. Floating-Point Error: FFT Is Not Exact Integer Multiplication

Complex FFT relies on **`Math.cos`, `Math.sin`, and `double` arithmetic**. Roots of unity and intermediate values generally have no exact binary floating-point representation.

Consequently, an exact coefficient of 13 might return from IFFT as `12.999999999999998` or `13.000000000000002`. An imaginary part that should be 0 may be tiny instead of strictly 0.

Guidelines:
- For **real-valued** outputs, extract the real part after IFFT and check that imaginary parts remain negligible (when validating real data).
- When mathematical coefficients are **sufficiently small integers** and error is provably under 0.5, `Math.round` recovers the nearest integer.
- **Never claim `Math.round` always recovers every integer polynomial product accurately.** With large coefficients, long inputs, or accumulated error, rounded values can miss the true integer completely.
- `double` represents integers exactly only within a bounded magnitude (all integers up to `2^53` in magnitude); larger integers lose low-order precision.
- When **exact modular** outputs are required, consider **NTT (Number Theoretic Transform)** over a prime modulus with a primitive N-th root of unity. A length-`2^t` NTT typically requires N to divide `p−1`; multiple NTT moduli plus CRT can reconstruct larger integer ranges.
- For very small inputs, O(nm) multiplication with `long`/`BigInteger` is simpler and more reliable.

The program below uses rounding **solely to display small examples with controlled integer inputs**. `convolve` returns an **unrounded `double[]`**, letting the caller decide error-handling policy.

## 9. Java 17 Program: Even–Odd Recursion and Convolution

Save as **`FftEvenOddDemo.java`**. This version includes:
- An immutable `Complex` Java record.
- Recursive FFT splitting by even and odd indices.
- Inverse DFT using positive rotation angles and **external division by N**.
- Validation for power-of-2 N, non-null inputs, and finite values.
- Polynomial multiplication with sufficient zero-padding for linear length.
- O(N²) slow DFT oracle for the four-point example.
- O(nm) polynomial multiplication oracle for cross-checking.
- Rounding display helpers **only for demonstration**, separate from the core FFT algorithm.

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class FftEvenOddDemo {
    private FftEvenOddDemo() {
    }

    public record Complex(double re, double im) {
        Complex add(Complex other) {
            return new Complex(
                    re + other.re, im + other.im);
        }

        Complex subtract(Complex other) {
            return new Complex(
                    re - other.re, im - other.im);
        }

        Complex multiply(Complex other) {
            return new Complex(
                    re * other.re - im * other.im,
                    re * other.im + im * other.re);
        }

        Complex dividedBy(double scalar) {
            return new Complex(re / scalar, im / scalar);
        }
    }

    private static final Complex ZERO = new Complex(0.0, 0.0);
    private static final Complex ONE = new Complex(1.0, 0.0);

    private static void checkTransformInput(Complex[] data) {
        Objects.requireNonNull(data, "data");

        if (data.length == 0
                || Integer.bitCount(data.length) != 1) {
            throw new IllegalArgumentException(
                    "FFT length must be a positive power of two");
        }

        for (Complex value : data) {
            if (value == null
                    || !Double.isFinite(value.re())
                    || !Double.isFinite(value.im())) {
                throw new IllegalArgumentException(
                        "FFT values must be finite");
            }
        }
    }

    // Cooley-Tukey radix-2: split by even/odd indices.
    private static Complex[] recursiveFft(
            Complex[] data, boolean inverse) {
        int n = data.length;
        if (n == 1) {
            return new Complex[]{data[0]};
        }

        Complex[] even = new Complex[n / 2];
        Complex[] odd = new Complex[n / 2];

        for (int i = 0; i < n / 2; i++) {
            even[i] = data[2 * i];
            odd[i] = data[2 * i + 1];
        }

        Complex[] e = recursiveFft(even, inverse);
        Complex[] o = recursiveFft(odd, inverse);
        Complex[] answer = new Complex[n];

        double angle = (inverse ? 2.0 : -2.0)
                * Math.PI / n;
        Complex root = new Complex(
                Math.cos(angle), Math.sin(angle));
        Complex w = ONE;

        for (int k = 0; k < n / 2; k++) {
            Complex t = w.multiply(o[k]);

            answer[k] = e[k].add(t);
            answer[k + n / 2] = e[k].subtract(t);

            w = w.multiply(root);
        }
        return answer;
    }

    // Only the outermost call normalizes IDFT by 1/n.
    public static Complex[] transform(
            Complex[] input, boolean inverse) {
        checkTransformInput(input);
        Complex[] result = recursiveFft(input, inverse);

        if (inverse) {
            for (int i = 0; i < result.length; i++) {
                result[i] = result[i].dividedBy(input.length);
            }
        }
        return result;
    }

    private static Complex[] asComplex(
            double[] values, int n) {
        Complex[] result = new Complex[n];
        Arrays.fill(result, ZERO);

        for (int i = 0; i < values.length; i++) {
            if (!Double.isFinite(values[i])) {
                throw new IllegalArgumentException(
                        "Non-finite polynomial coefficient");
            }
            result[i] = new Complex(values[i], 0.0);
        }
        return result;
    }

    // Smallest power of two >= required.
    private static int nextPowerOfTwo(long required) {
        if (required <= 0) {
            throw new IllegalArgumentException(
                    "Required length must be positive");
        }
        int n = 1;

        while ((long) n < required) {
            if (n > Integer.MAX_VALUE / 2) {
                throw new IllegalArgumentException(
                        "Transform is too large");
            }
            n *= 2;
        }
        return n;
    }

    // LINEAR convolution, not circular convolution.
    public static double[] convolve(double[] a, double[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");

        if (a.length == 0 || b.length == 0) {
            return new double[0];
        }

        long neededLong = (long) a.length + b.length - 1;
        if (neededLong > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "Result array too large");
        }

        int needed = (int) neededLong;
        int n = nextPowerOfTwo(needed);
        Complex[] fa = transform(asComplex(a, n), false);
        Complex[] fb = transform(asComplex(b, n), false);

        for (int k = 0; k < n; k++) {
            fa[k] = fa[k].multiply(fb[k]);
        }

        Complex[] time = transform(fa, true);
        double[] result = new double[needed];

        for (int i = 0; i < needed; i++) {
            result[i] = time[i].re();
        }
        return result;
    }

    // O(n*m) oracle, used to verify small inputs.
    public static double[] naiveConvolve(
            double[] a, double[] b) {
        if (a.length == 0 || b.length == 0) {
            return new double[0];
        }

        double[] result =
                new double[a.length + b.length - 1];
        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                result[i + j] += a[i] * b[j];
            }
        }
        return result;
    }

    // Direct DFT by definition: O(n^2), independent oracle.
    public static Complex[] slowDft(Complex[] data) {
        Objects.requireNonNull(data, "data");
        int n = data.length;
        Complex[] result = new Complex[n];

        for (int k = 0; k < n; k++) {
            Complex sum = ZERO;

            for (int t = 0; t < n; t++) {
                double angle = -2.0 * Math.PI
                        * k * t / n;
                Complex phase = new Complex(
                        Math.cos(angle), Math.sin(angle));
                sum = sum.add(data[t].multiply(phase));
            }
            result[k] = sum;
        }
        return result;
    }

    private static boolean close(
            Complex[] a, Complex[] b, double eps) {
        if (a.length != b.length) {
            return false;
        }
        for (int i = 0; i < a.length; i++) {
            double dr = a[i].re() - b[i].re();
            double di = a[i].im() - b[i].im();

            if (Math.hypot(dr, di) > eps) {
                return false;
            }
        }
        return true;
    }

    private static boolean close(
            double[] a, double[] b, double eps) {
        if (a.length != b.length) {
            return false;
        }
        for (int i = 0; i < a.length; i++) {
            if (Math.abs(a[i] - b[i]) > eps) {
                return false;
            }
        }
        return true;
    }

    // Only for DISPLAYING small integer-coefficient examples.
    private static long[] roundSmallExample(double[] a) {
        long[] result = new long[a.length];

        for (int i = 0; i < a.length; i++) {
            double nearest = Math.rint(a[i]);

            if (!Double.isFinite(a[i])
                    || Math.abs(a[i] - nearest) > 1e-6
                    || Math.abs(nearest) > 1_000_000.0) {
                throw new IllegalArgumentException(
                        "Not a small near-integer example");
            }
            result[i] = Math.round(a[i]);
        }
        return result;
    }

    private static long[] roundSmallReal(Complex[] a) {
        double[] real = new double[a.length];

        for (int i = 0; i < a.length; i++) {
            if (Math.abs(a[i].im()) > 1e-6) {
                throw new IllegalArgumentException(
                        "Non-negligible imaginary component");
            }
            real[i] = a[i].re();
        }
        return roundSmallExample(real);
    }

    private static String displaySpectrum(Complex[] a) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < a.length; i++) {
            if (i > 0) {
                sb.append(", ");
            }
            sb.append("(")
                    .append(Math.round(a[i].re()))
                    .append(",")
                    .append(Math.round(a[i].im()))
                    .append("i)");
        }
        return sb.append("]").toString();
    }

    public static void main(String[] args) {
        Complex[] input = asComplex(
                new double[]{1, 2, 3, 0}, 4);
        Complex[] frequency = transform(input, false);

        System.out.println("DFT4: "
                + displaySpectrum(frequency));
        System.out.println("IDFT4: "
                + Arrays.toString(
                        roundSmallReal(transform(
                                frequency, true))));
        System.out.println("FFT matches direct DFT: "
                + close(frequency, slowDft(input), 1e-9));

        double[] a = {1, 2, 3};
        double[] b = {4, 5};
        double[] product = convolve(a, b);

        System.out.println("Polynomial product: "
                + Arrays.toString(roundSmallExample(product)));
        System.out.println("Matches naive convolution: "
                + close(product, naiveConvolve(a, b), 1e-9));
        System.out.println("Chosen FFT length: "
                + nextPowerOfTwo(a.length + b.length - 1));

        System.out.println("Negative coefficients: "
                + Arrays.toString(
                        roundSmallExample(convolve(
                                new double[]{-1, 2},
                                new double[]{3, -1}))));
        System.out.println("Single coefficients: "
                + Arrays.toString(
                        roundSmallExample(convolve(
                                new double[]{5},
                                new double[]{7}))));
        System.out.println("Empty polynomial: "
                + Arrays.toString(convolve(
                        new double[0], new double[]{4, 5})));
        System.out.println("Zero polynomial: "
                + Arrays.toString(
                        roundSmallExample(convolve(
                                new double[]{0, 0},
                                new double[]{3, 4}))));
        System.out.println("Fractional coefficients correct: "
                + close(
                        convolve(
                                new double[]{0.5, -1},
                                new double[]{2, 0.25}),
                        new double[]{1, -1.875, -0.25},
                        1e-9));

        // Only illustrates folding of linear convolution:
        long[] circular = new long[3];
        long[] integerProduct = roundSmallExample(product);
        for (int i = 0; i < integerProduct.length; i++) {
            circular[i % 3] += integerProduct[i];
        }
        System.out.println("Cyclic fold N=3: "
                + Arrays.toString(circular));

        try {
            transform(asComplex(
                    new double[]{1, 2, 3}, 3), false);
            System.out.println("Reject non-power-of-two: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject non-power-of-two: true");
        }
    }
}
~~~

### 9.1. Compiling and Running

With **JDK 17 or later**, save under the exact public class name and run:

~~~bash
javac -encoding UTF-8 FftEvenOddDemo.java
java FftEvenOddDemo
~~~

**Expected stdout:**

~~~text
DFT4: [(6,0i), (-2,-2i), (2,0i), (-2,2i)]
IDFT4: [1, 2, 3, 0]
FFT matches direct DFT: true
Polynomial product: [4, 13, 22, 15]
Matches naive convolution: true
Chosen FFT length: 4
Negative coefficients: [-3, 7, -2]
Single coefficients: [35]
Empty polynomial: []
Zero polynomial: [0, 0, 0]
Fractional coefficients correct: true
Cyclic fold N=3: [19, 13, 22]
Reject non-power-of-two: true
~~~

### 9.2. Key Notes When Reading the Code

**`Complex` record:** represents `z=re+i×im`. Multiplication is `(a+bi)(c+di)=(ac−bd)+(ad+bc)i`. Immutability ensures recursive branches never mutate shared complex instances accidentally.

**`recursiveFft`:** separates `data[2i]` and `data[2i+1]` into `even` and `odd`, recurses at `N/2`, then uses `root=e^{±2πi/N}` and a running `w` updated across each butterfly.

**`transform`:** checks power-of-2 length and finite values before running. When `inverse=true`, it divides by N once after `recursiveFft` completes.

**`asComplex`:** zero-pads real coefficients into complex values with zero imaginary part. Since `ZERO` is an immutable record, it can safely fill all padded slots.

**`nextPowerOfTwo`:** picks N large enough so circular convolution does not wrap into linear terms. Uses `long` for the required length and checks before doubling `int` to avoid overflow. When N is huge, even if the index is valid, the JVM can still run out of memory; the code does not promise to support arbitrary theoretical sizes.

**`convolve`:** computes `FFT(A)`, `FFT(B)`, multiplies pointwise, and takes `IFFT`; returns `n+m−1` real parts without auto-rounding. Imaginary components should be tiny for real inputs, though strict validation modes should check imaginary residuals against a domain-appropriate tolerance.

**`slowDft`:** O(N²), directly implements the negative-exponent DFT definition, independent of even–odd splitting. Used as a small-input oracle, not for large data.

**`naiveConvolve`:** iterates over all coefficient pairs as a convolution oracle. It computes the same output via a completely different mechanism from FFT, making it great for regression tests.

**`displaySpectrum`, `roundSmallExample`:** these two helpers **round solely to print small examples**. Using them for general polynomial products or claiming exact results on large integers is invalid. The `1e−6` threshold is a demo guard, not a global error bound.

**Cyclic fold `N=3`:** `[19,13,22]` is computed by folding index 3 into index 0 to demonstrate aliasing. It does not call a size-3 FFT because this radix-2 implementation accepts only powers of 2.

## 10. Full-Pipeline Complexity and Edge Cases

Given two non-empty polynomials of lengths n and m, let `L=n+m−1` and N be the smallest power of 2 with `N≥L`.

Since `N<2L` for `L>1`, we have `N=Θ(L)`. Pipeline:
- Copying and zero-padding: O(N).
- Two forward FFTs: O(N log N) each.
- N pointwise complex multiplications: O(N).
- One inverse FFT: O(N log N).
- Extracting L coefficients: O(L).

Total:

\[
\boxed{O((n+m)\log(n+m))}
\]

for `n,m≥1` and `n+m≥3` (constant time when tiny). Peak live auxiliary memory is O(N) for complex sequences across recursion levels, while cumulative object/array allocations can reach O(N log N) in this illustrative recursive version.

### 10.1. Edge-Case Table

| Case | Result / Behavior |
|---|---|
| FFT N=1 | Returns the single input element |
| FFT N=0 | Rejected |
| FFT N=3 | Rejected (not a power of 2) |
| FFT N=4 of `[1,2,3,0]` | `[6,−2−2i,2,−2+2i]` |
| IFFT of the spectrum above | `[1,2,3,0]`, after `1/4` scaling |
| `[1,2,3] × [4,5]` | `[4,13,22,15]` |
| `[−1,2] × [3,−1]` | `[−3,7,−2]` |
| `[5] × [7]` | `[35]` |
| One empty polynomial | `[]` per contract |
| `[0,0] × [3,4]` | `[0,0,0]` preserving length |
| `[0.5,−1] × [2,0.25]` | `[1,−1.875,−0.25]` approximately |
| Insufficient padding | Circular aliasing occurs |
| Huge coefficients | Risk of rounding/precision error |
| NaN / Infinity | Rejected by FFT/`convolve` validation |

## 11. Independent Testing and Invariants

### 11.1. Comparing FFT Against Direct DFT

For small `N=1,2,4,8,16,...`:
1. Generate an array of complex numbers with moderate random real/imaginary parts.
2. Compute FFT via even/odd splitting.
3. Compute direct DFT via nested loops from the summation definition.
4. Compare each element within tolerance, e.g., \(|x-y|\le\epsilon\) for small inputs and N.
5. Run `IFFT(FFT(a))` and compare against `a`.

Because `double` arithmetic is approximate, never assert equality with `==` after trig operations.

### 11.2. Comparing Convolution Against Direct Multiplication

For short random polynomials:
1. Multiply directly via `c[k]+=a[i]×b[j]`.
2. Multiply via FFT with `N≥n+m−1`.
3. Compare coefficients within a tolerance suited to coefficient magnitude and length.
4. Include negatives, zeros, decimals, and trailing zeros.

This test avoids relying on FFT itself as an oracle and readily exposes padding or butterfly indexing errors.

### 11.3. Mathematical Invariants

- Forward FFT uses \(e^{-2\pi ijk/N}\); inverse FFT uses the opposite sign and divides by N.
- FFT of a sequence with only `a[0]` non-zero must give `X[k]=a[0]` for all k.
- FFT of an all-zero array must have all components zero (within tolerance).
- For real sequences, the spectrum exhibits **conjugate symmetry** `X[N−k]=conjugate(X[k])` for `k=1..N−1`; `X[0]` and `X[N/2]` (even N) have near-zero imaginary parts.
- `IFFT(FFT(a))` approximates `a`.
- Linear convolution length of two non-empty arrays is `n+m−1`.
- Convolving the identity `[1]` with B returns B (within floating-point tolerance).
- Swapping operand order preserves the product: `A×B=B×A`.
- Distributivity `A×(B+C)=A×B+A×C` holds when lengths are aligned, within error tolerance.

## 12. Comparison with NTT and Other Methods

**Complex FFT:** works over `double`/`Complex`, naturally handles real/decimal coefficients; fast, but introduces rounding error.

**NTT (Number Theoretic Transform):** works in a finite field modulo a suitable prime, with a primitive root of unity and modular inverse. Computations are **exact modulo p** provided no multiplication/modulo overflows and N is valid.

Replacing `i` with an integer or complex addition with modular addition is not enough for NTT to work. You must verify:
- p is prime.
- A primitive N-th root of unity exists modulo p (typically N divides `p−1`).
- N is invertible modulo p for inverse scaling.
- All modulo p arithmetic avoids overflow in the chosen integer type.

When exact unreduced integer outputs are required, multiple NTT moduli combined with CRT can reconstruct them if the modulus product covers the output range and negative coefficients are handled properly.

**Direct O(nm) multiplication:** remains useful for short polynomials, test oracles, or when `BigInteger` exactness is needed without FFT error issues.

**Iterative in-place FFT:** reduces heap allocations and cache misses, though **bit-reversal permutation** or decimation-in-frequency indexing requires extra care. Even–odd recursion is ideal for grasping the math before optimizing.

## 13. Common Mistakes

1. **Splitting first half / second half instead of even / odd indices** while still applying Cooley–Tukey radix-2 butterflies.
2. **Passing non-power-of-2 N** to a radix-2-only implementation.
3. **Omitting the `N=1` base case**, causing infinite recursion.
4. **Swapping `X[k]` and `X[k+N/2]`** when combining halves.
5. **Forgetting the minus sign in the second butterfly branch**.
6. **Treating \(\omega_N^{k+N/2}\) as \(\omega_N^k\)**, missing the negation.
7. **Using the inverse angle sign for forward FFT** or forward angle sign for IFFT.
8. **Forgetting to divide by N in IFFT**, scaling true coefficients by N.
9. **Dividing by N in multiple places inconsistently**, over-scaling coefficients.
10. **Combining spectra by addition or cross-index multiplication** instead of pointwise at matching k.
11. **Padding to `N<n+m−1`**, turning linear convolution into aliased circular convolution.
12. **Forgetting to truncate IFFT output to `n+m−1`**, returning excess padded zeros.
13. **Stripping meaningful trailing zeros required by an input/output contract**.
14. **Using direct multiplication loops while claiming O(N log N)**; genuine O(N log N) requires half-size recursion and butterflies.
15. **Setting `root` angle to `−2π/N` but advancing `w` wrongly**, skewing twiddle factors.
16. **Applying `Math.round` to any FFT output and claiming exactness**, which fails for large coefficients.
17. **Testing `double` outputs with `==`**, causing spurious failures from rounding.
18. **Ignoring non-trivial imaginary residuals after IFFT of real inputs**, masking bugs or invalid data.
19. **Failing to handle empty arrays**, accidentally invoking FFT with `N=0`.
20. **Failing to handle `N=1`**, breaking constant-polynomial multiplication.
21. **Not guarding against overflow when computing the next power of 2**, yielding negative lengths or bad allocations.
22. **Casting large `long` values to `double`** without realizing 53-bit precision loss.
23. **Thinking DFT and FFT represent different transforms with different exactness**, when FFT is merely an algorithm for DFT.
24. **Conflating complex FFT with NTT**, skipping finite-field / primitive-root checks.
25. **Ignoring allocation and cache costs** of recursive FFT in production sizing.
26. **Testing only symmetric polynomials**, hiding phase-sign, ordering, or butterfly bugs that appear on asymmetric inputs.
27. **Calling cyclic fold for `N=3` a "radix-2 FFT of size 3"**, when the code rejects `N=3`.
28. **Using rounded demo stdout as proof of arbitrary-precision exactness**, when it only formats small examples nicely.

## 14. Self-Check Questions

**Question 1.** What is the forward DFT of an N-element sequence?

**Answer:** `X[k]=∑a[j]e^(−2πijk/N)`, for `j=0..N−1`.

**Question 2.** Does FFT compute a different transform from DFT?

**Answer:** No. FFT computes the exact same DFT faster by exploiting root-of-unity structure.

**Question 3.** Why does even–odd splitting work?

**Answer:** `A(x)=A_even(x²)+xA_odd(x²)`, and `ω_N^(2k)=ω_(N/2)^k`.

**Question 4.** What are the two butterfly formulas?

**Answer:** `t=ω_N^k O[k]`, `X[k]=E[k]+t`, and `X[k+N/2]=E[k]−t`.

**Question 5.** What is the 4-point FFT of `[1,2,3,0]`?

**Answer:** `[6,−2−2i,2,−2+2i]` using the negative exponent in forward DFT.

**Question 6.** What is the base case of radix-2 FFT?

**Answer:** `N=1`, returning the single element unchanged.

**Question 7.** What are the recurrence and time complexity of FFT?

**Answer:** `T(N)=2T(N/2)+O(N)`, giving `O(N log N)`.

**Question 8.** How does IFFT differ from forward FFT?

**Answer:** Flip the rotation angle sign to positive and divide every output by N once.

**Question 9.** Why is zero-padding needed for polynomial multiplication?

**Answer:** Pointwise DFT multiplication performs circular convolution; `N≥n+m−1` is needed to prevent linear coefficients from wrapping around.

**Question 10.** What are the product coefficients of `[1,2,3]` and `[4,5]`?

**Answer:** `[4,13,22,15]`.

**Question 11.** What happens if you fold that result into period `N=3`?

**Answer:** `[19,13,22]` because coefficient 15 at degree 3 folds back onto degree 0.

**Question 12.** Can this recursive radix-2 code run FFT with `N=3`?

**Answer:** No. Either use a non-radix-2 FFT algorithm for `N=3` or zero-pad to `N=4` for linear convolution.

**Question 13.** Can you round any FFT product to obtain exact `long` integer coefficients?

**Answer:** No. Rounding is safe only with proven error bounds and bounded magnitudes; large inputs can round incorrectly.

**Question 14.** How does NTT differ from complex FFT?

**Answer:** NTT operates modulo an appropriate prime with modular roots of unity and modular inverses, yielding exact modular arithmetic instead of `double` rounding error.

**Question 15.** When should direct O(nm) multiplication still be used?

**Answer:** When polynomials are very short, exact arbitrary-precision integers are needed, or as an independent test oracle for FFT.

**Question 16.** Why test complex FFT against both direct DFT and `IFFT(FFT(a))`?

**Answer:** Direct DFT checks exponent signs, indexing, and butterflies; round-trip checks normalization and invertibility—each catches different bug classes.

**Key Takeaway:** Even–odd FFT relies on \(A(x)=A_\mathrm{even}(x^2)+xA_\mathrm{odd}(x^2)\), combining halves via butterflies with N-th roots of unity `ω_N`. Forward FFT uses a negative exponent; IFFT uses a positive exponent and divides by N. For polynomial multiplication, **zero-pad to at least `n+m−1`** to obtain linear convolution, and remember **`double` yields approximations**, never unconditional exact integers.
