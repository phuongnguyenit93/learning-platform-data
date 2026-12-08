# Polynomial Addition, Multiplication, and Direct Convolution

## 1. What Is a Polynomial and Why Operate on Coefficients?

A **univariate polynomial** over the integers has the form:

~~~text
P(x) = a[0] + a[1]*x + a[2]*x^2 + ... + a[d]*x^d
~~~

where `a[i]` is the **coefficient of `x^i`**, `i` is the **degree of the term**, and `d` is the **degree of the polynomial** if `a[d]` is non-zero. Example:

~~~text
A(x) = 2 - x + 3*x^2
B(x) = 4 + 5*x^2
~~~

We store the two polynomials as coefficient sequences in **ascending order of degree**:

~~~text
A = [ 2, -1, 3 ]
B = [ 4,  0, 5 ]
      ^   ^  ^
     x^0 x^1 x^2
~~~

The 0 at index 1 in B is essential: it represents a **zero coefficient for x**, not a term that can be deleted from the middle of the array. Removing an intermediate zero without changing the data structure shifts all subsequent exponents and makes them wrong.

In algorithmic practice, polynomial addition and multiplication appear when:

- Combining algebraic expressions, generating functions, recurrences, and dynamic programming transitions.
- Counting ways to form a sum or tracking value distributions via coefficients.
- Computing the **linear convolution** of two number sequences.
- Processing finite discrete signals, where convolution combines contributions across positions.
- Serving as the foundation for faster polynomial multiplication algorithms such as FFT/NTT.

The goal of this lesson is to understand and implement **O(n+m)** polynomial addition and **O(nm)** direct multiplication/convolution, prove correctness, handle edge cases, and know when to switch to faster techniques.

### Distinguishing Coefficients, Degree, and Length

If an array has n elements and its last coefficient is non-zero, the polynomial degree is **n−1**. If there are trailing zeros at the end of the array, the array length can exceed the true degree.

~~~text
[5, 0, 2]       -> 5 + 2*x^2, degree 2
[5, 0, 2, 0, 0] -> same polynomial, degree is still 2
[0, 0, 0]       -> zero polynomial
~~~

By convention in this lesson:

- The zero polynomial is represented in **canonical form** as `[0]`.
- An empty array `[]` passed into addition/multiplication is treated as the zero polynomial; the mathematical output remains `[0]`.
- **Trailing** zeros may be stripped during normalization. **Intermediate** zeros must never be deleted.
- The degree of the zero polynomial is defined as **−1** in code to distinguish it from non-zero constant polynomials of degree 0. In algebra, many texts write deg(0)=−∞; −1 is a programmatic representation convention.
- Coefficients in the initial Java version use `long` integers with overflow checks. If exact integer results exceeding 64 bits are needed, use `BigInteger`.

## 2. Adding Two Polynomials Term by Term

Given:

~~~text
A(x) = SUM a[i]*x^i
B(x) = SUM b[i]*x^i
~~~

addition is defined as:

~~~text
C(x) = A(x) + B(x)
c[k] = a[k] + b[k]
~~~

If k exceeds the length of one sequence, its corresponding coefficient is treated as 0. Terms of different degrees do not interact: **only coefficients of the same power `x^k` are added**.

Example:

~~~text
A(x) = 2 - x + 3*x^2
B(x) = 4     + 5*x^2

C(x) = 6 - x + 8*x^2

A = [2, -1, 3]
B = [4,  0, 5]
C = [6, -1, 8]
~~~

If A has length n and B has length m, at most max(n,m) output coefficients are needed.

### Addition Pseudocode

~~~text
add(A,B):
    a = normalize(A)
    b = normalize(B)

    L = max(length(a), length(b))
    c = array of L zero coefficients

    for k = 0..L-1:
        av = (k < length(a)) ? a[k] : 0
        bv = (k < length(b)) ? b[k] : 0
        c[k] = av + bv

    return normalize(c)
~~~

Time complexity is **O(max(n,m)) = O(n+m)** in the normalized input lengths. Output space is **O(max(n,m))**; counting normalized copies of both inputs, total allocated memory can be O(n+m).

### Subtraction

Similarly:

~~~text
D(x) = A(x) - B(x)
d[k] = a[k] - b[k]
~~~

For the sample polynomials:

~~~text
A - B = [ -2, -1, -2 ]
~~~

Subtraction requires no cross-multiplication of coefficients. With fixed-width integers, **both addition and subtraction can overflow**; check with `Math.addExact` or `Math.subtractExact` in Java.

### Watch Out for the Degree of a Sum

For non-zero A and B, the degree of `A+B` **does not necessarily equal** `max(deg A, deg B)`, because leading terms may cancel.

~~~text
A(x) = 3*x^2 + x
B(x) = -3*x^2 + 4
A+B  = x + 4
~~~

The degree drops from 2 to 1. The exact bound is:

~~~text
deg(A+B) <= max(deg A, deg B)
~~~

provided both sides follow a compatible convention for the degree of the zero polynomial. This is another reason to strip trailing zeros after computation.

## 3. Polynomial Multiplication: From Distributivity to Algorithm

We multiply every term of A by every term of B:

~~~text
A(x) = SUM_{i=0..n-1} a[i]*x^i
B(x) = SUM_{j=0..m-1} b[j]*x^j
~~~

By the distributive law:

~~~text
A(x)*B(x)
  = SUM_i SUM_j (a[i]*b[j]) * x^(i+j)
~~~

The degree of the product of two terms is **i+j**, so the contribution of `a[i],b[j]` must be added to **c[i+j]**:

~~~text
c[i+j] += a[i]*b[j]
~~~

If A has n coefficients and B has m coefficients, the largest product index is:

~~~text
(n-1) + (m-1) = n+m-2
~~~

Thus **n+m−1 coefficient slots** are needed (assuming n,m ≥ 1). This is the size of the **full linear convolution**.

### Direct Multiplication Pseudocode

~~~text
multiply(A,B):
    a = normalize(A)
    b = normalize(B)

    c = array of length a.length+b.length-1 filled with 0

    for i = 0..a.length-1:
        for j = 0..b.length-1:
            c[i+j] += a[i]*b[j]

    return normalize(c)
~~~

Each pair `(i,j)` is processed once. There are n·m pairs, giving **O(nm)** time. The result array has length n+m−1, so result space is **O(n+m)**. This method is called **naive multiplication**, **schoolbook multiplication**, or **direct convolution**.

### Note on Multiplying by the Zero Polynomial

If either A or B is the zero polynomial, the product is also the zero polynomial:

~~~text
A(x) * 0 = 0
0 * B(x) = 0
~~~

In this lesson's canonical representation, the result is `[0]` rather than an array of n+m−1 zeros. If a separate API requires fixed-length output, it may retain trailing zeros; clearly distinguish between a **zero-padded coefficient sequence** and a **canonical polynomial**.

## 4. What Is Linear Convolution?

Given two finite sequences:

~~~text
a = [a[0], a[1], ..., a[n-1]]
b = [b[0], b[1], ..., b[m-1]]
~~~

The **discrete linear convolution** `c=a*b` is defined as:

~~~text
c[k] = SUM_{i} a[i] * b[k-i]
~~~

where out-of-range indices are treated as 0. Written with explicit bounds:

~~~text
c[k] =
  SUM_{i=max(0,k-(m-1))..min(n-1,k)} a[i]*b[k-i]

0 <= k <= n+m-2
~~~

This is **precisely the coefficient formula for the polynomial product**:

~~~text
P_a(x) * P_b(x) = P_c(x)
~~~

Therefore:

- **Polynomial multiplication by coefficients** is a convolution problem.
- **Linear convolution of two sequences** can be understood as multiplying two polynomials whose coefficients are the sequence elements.
- In both interpretations, `c[k]` collects all pairs `(i,j)` with **i+j=k**.

Crucial point: convolution is **not** element-wise (pointwise) multiplication.

~~~text
a = [1, 2]
b = [3, 4]

element-wise product: [1*3, 2*4] = [3, 8]

linear convolution:
c[0] = 1*3       = 3
c[1] = 1*4 + 2*3 = 10
c[2] = 2*4       = 8

c = [3, 10, 8]
~~~

Element-wise multiplication and convolution produce different mathematical objects, even having different output lengths.

## 5. Complete Example with Negative and Zero Coefficients

Choose:

~~~text
A(x) = 2 - x + 3*x^2
B(x) = 4 + 0*x + 5*x^2

a = [2, -1, 3]
b = [4,  0, 5]
~~~

Compute the term-by-term products:

~~~text
2 * 4       =  8*x^0
2 * 0*x     =  0*x^1
2 * 5*x^2   = 10*x^2

(-x) * 4     = -4*x^1
(-x) * 0*x   =  0*x^2
(-x) * 5*x^2 = -5*x^3

3*x^2 * 4     = 12*x^2
3*x^2 * 0*x   =  0*x^3
3*x^2 * 5*x^2 = 15*x^4
~~~

Accumulate each product into `c[i+j]`:

| Pair i,j | a[i]·b[j] | Added to |
| --- | ---: | --- |
| 0,0 | 8 | c[0] |
| 0,1 | 0 | c[1] |
| 0,2 | 10 | c[2] |
| 1,0 | −4 | c[1] |
| 1,1 | 0 | c[2] |
| 1,2 | −5 | c[3] |
| 2,0 | 12 | c[2] |
| 2,1 | 0 | c[3] |
| 2,2 | 15 | c[4] |

Result:

~~~text
c[0] = 8
c[1] = -4
c[2] = 10 + 12 = 22
c[3] = -5
c[4] = 15

A(x)*B(x) = 8 - 4*x + 22*x^2 - 5*x^3 + 15*x^4
c = [8, -4, 22, -5, 15]
~~~

Quick sanity check at x=2:

~~~text
A(2) = 2 - 2 + 3*4 = 12
B(2) = 4 + 5*4     = 24
(A*B)(2)           = 12*24 = 288

C(2) = 8 - 8 + 22*4 - 5*8 + 15*16
     = 8 - 8 + 88 - 40 + 240
     = 288
~~~

Checking at a single point does not prove every coefficient is right, but it is very effective for catching index or sign mistakes in hand traces.

## 6. Two Direct Implementations: Scatter and Gather

There are two ways to write the same linear convolution.

### Approach 1: Scatter by Input Pairs

~~~text
c = zeros(n+m-1)

for i in [0,n):
    for j in [0,m):
        c[i+j] += a[i]*b[j]
~~~

Advantage: follows directly from distributivity, easy to remember that **i+j** is the target degree, simple nested loops.

### Approach 2: Gather by Output Coefficient

~~~text
for k in [0,n+m-1):
    c[k] = 0
    firstI = max(0,k-(m-1))
    lastI  = min(n-1,k)

    for i in [firstI,lastI]:
        c[k] += a[i]*b[k-i]
~~~

Advantage: makes it explicit that `c[k]` sums all pairs whose **indices add up to k**. Useful when only one coefficient or only the lowest k coefficients are needed.

Both approaches take O(nm) time to compute the full product. In the Java program, production multiplication uses **scatter**, while the independent test oracle uses **gather**. Cross-checking two structurally different algorithms catches `c[i+j]` indexing or loop-bound bugs.

### Proof of Equivalence

Every input pair `(i,j)` has a unique sum `k=i+j`. The scatter loop adds `a[i]b[j]` into `c[k]`. The gather loop fixes `k` and iterates only over `i` satisfying `0≤i<n` and `0≤k−i<m`, which are precisely the pairs `(i,j)` with `i+j=k`. Because both add the exact same set of terms (in exact arithmetic), the mathematical results are identical.

With floating-point numbers, different summation orders can yield slightly different rounded approximations; this does not contradict the algebraic identity.

## 7. Result Length, Degree, and Normalization

Suppose A and B have degrees `dA` and `dB`, are both **non-zero**, and have integer coefficients (no zero divisors):

~~~text
deg(A*B) = deg(A) + deg(B)
~~~

Because the leading coefficient of the product is `a[dA]·b[dB]`, a product of two non-zero integers, it is non-zero. Thus the product degree equals the sum of degrees.

If normalized A and B have lengths n and m and are both non-zero:

~~~text
length(A*B) = n + m - 1
~~~

For addition:

~~~text
deg(A+B) <= max(deg A,deg B)
~~~

because leading terms can cancel.

### The Zero Polynomial Exception

Any polynomial multiplied by 0 equals 0; you cannot apply `deg(A*B)=deg(A)+deg(B)` under the programmatic convention `deg(0)=−1`. Zero must be handled separately.

### When Coefficients Are Reduced Modulo M

Multiplying coefficients modulo M still uses the `c[i+j]` formula, but **the ring modulo M can have zero divisors when M is composite**. For example, modulo 6:

~~~text
A(x) = 2*x
B(x) = 3*x

A(x)*B(x) = 6*x^2 = 0 modulo 6
~~~

Hence the degree-sum identity for non-zero polynomials **fails in rings with zero divisors**. Over ordinary integers or a field (such as modulo a prime), the property holds (excluding zero polynomials).

### Coefficient Normalization

After each operation, strip trailing zeros from the **end of the array** until at least one coefficient remains. If all coefficients are 0, return `[0]`.

~~~text
normalize([3, 0, 2, 0, 0]) = [3, 0, 2]
normalize([0, 0, 0])       = [0]
normalize([])              = [0]
~~~

Normalization simplifies equality comparisons and prevents wasted multiplications caused by spurious high-degree zeros.

## 8. Complexity and Memory Cost

Let n and m be the **normalized coefficient lengths**.

| Operation | Time | Output space |
| --- | --- | --- |
| Normalize coefficient array | O(n) when copying | O(n) |
| Addition / subtraction | O(max(n,m)) | O(max(n,m)) |
| Direct multiplication | O(nm) | O(n+m) |
| Evaluate P(x) via Horner | O(n) | O(1) auxiliary |
| First k product coefficients (early cutoff) | O(min(n,k)·min(m,k)) upper bound | O(k) |

The direct multiplication bound counts the exact **n·m** pairs. For two polynomials of equal length n, this is O(n²). If one polynomial is very short, such as a constant, direct multiplication is O(n).

### Allocating the Exact Result Size

For a full linear convolution, the unnormalized result length is `n+m−1`. Never write into an n-element array if `m>1`, because the highest index is `n+m−2`.

In Java, compute the required size using a wider integer type to avoid length-addition overflow:

~~~java
long needed = (long) n + m - 1;
if (needed > Integer.MAX_VALUE) {
    throw new IllegalArgumentException("result too large");
}
long[] result = new long[(int) needed];
~~~

Checking array size bounds does not guarantee sufficient RAM; allocating a massive array can still throw `OutOfMemoryError`.

### Why Isn't O(nm) Multiplication Always Optimal?

For n=m=1000, there are one million pairs, which is easily handled by a simple loop. For n=m=100000, there are ten billion pairs, which is CPU-prohibitive. For large inputs, consider faster algorithms such as Karatsuba, FFT, or NTT depending on coefficient domain, bounds, and precision requirements.

However, when n and m are small, direct multiplication has the advantages of being **easy to prove, trivial to implement, free of FFT rounding issues**, and useful as an oracle to validate faster algorithms.

## 9. Java 17: Standalone Program from Addition to Convolution

Below is a **complete, compilable, runnable Java 17 program** including:

- `normalize`: canonicalizes a polynomial, treating an empty array as zero.
- `degree`: returns −1 for the zero polynomial.
- `add` and `subtract`: coefficient-wise addition/subtraction.
- `multiply`: direct pairwise multiplication adding into `c[i+j]`.
- `firstCoefficientsOfProduct`: computes the **lowest k coefficients** with fixed output length k, keeping trailing zeros.
- `evaluate`: evaluates `P(x)` via Horner's method.
- `multiplyBig`: convolution using `BigInteger` to avoid 64-bit integer overflow when coefficients or results are huge.
- `gatherReference`: independent oracle computing `c[k]` via **gather**, decoupled from `multiply`'s scatter approach.
- `verifySmallProducts`: compares both approaches across **14,400 pairs** of polynomials with coefficients in {−1,0,1} and lengths 1 to 4, also checking commutativity.

The `long` implementation uses `Math.multiplyExact`, `Math.addExact`, and `Math.subtractExact` to **fail on `long` overflow** rather than wrap silently. The code never mutates input arrays.

**Save the entire code as `PolynomialConvolutionDemo.java`:**

~~~java
import java.math.BigInteger;
import java.util.Arrays;

public class PolynomialConvolutionDemo {

    // Coefficient index i represents x^i.
    // Canonical zero polynomial: [0].
    public static long[] normalize(long[] source) {
        if (source == null) {
            throw new IllegalArgumentException(
                    "coefficients must not be null");
        }
        if (source.length == 0) {
            return new long[] {0};
        }

        int end = source.length;
        while (end > 1 && source[end - 1] == 0L) {
            end--;
        }
        return Arrays.copyOf(source, end);
    }

    public static int degree(long[] source) {
        long[] a = normalize(source);
        if (a.length == 1 && a[0] == 0L) {
            return -1;
        }
        return a.length - 1;
    }

    public static long[] add(long[] left, long[] right) {
        long[] a = normalize(left);
        long[] b = normalize(right);
        long[] c = new long[Math.max(a.length, b.length)];

        for (int k = 0; k < c.length; k++) {
            long av = k < a.length ? a[k] : 0L;
            long bv = k < b.length ? b[k] : 0L;
            c[k] = Math.addExact(av, bv);
        }
        return normalize(c);
    }

    public static long[] subtract(long[] left, long[] right) {
        long[] a = normalize(left);
        long[] b = normalize(right);
        long[] c = new long[Math.max(a.length, b.length)];

        for (int k = 0; k < c.length; k++) {
            long av = k < a.length ? a[k] : 0L;
            long bv = k < b.length ? b[k] : 0L;
            c[k] = Math.subtractExact(av, bv);
        }
        return normalize(c);
    }

    private static int productLength(int n, int m) {
        long needed = (long) n + m - 1L;
        if (needed > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                    "result too large for a Java array");
        }
        return (int) needed;
    }

    // Direct linear convolution: scatter each a[i]*b[j].
    public static long[] multiply(long[] left, long[] right) {
        long[] a = normalize(left);
        long[] b = normalize(right);
        if (degree(a) == -1 || degree(b) == -1) {
            return new long[] {0};
        }

        long[] c = new long[productLength(a.length, b.length)];
        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                long term = Math.multiplyExact(a[i], b[j]);
                c[i + j] = Math.addExact(c[i + j], term);
            }
        }
        return normalize(c);
    }

    // Return coefficients c[0]..c[terms-1], zero-padded.
    // This is a fixed-size prefix, not a canonical polynomial.
    public static long[] firstCoefficientsOfProduct(
            long[] left, long[] right, int terms) {
        if (terms < 0) {
            throw new IllegalArgumentException(
                    "terms must be >= 0");
        }
        long[] a = normalize(left);
        long[] b = normalize(right);
        long[] c = new long[terms];

        for (int i = 0; i < a.length && i < terms; i++) {
            int maxJ = Math.min(b.length, terms - i);
            for (int j = 0; j < maxJ; j++) {
                long term = Math.multiplyExact(a[i], b[j]);
                c[i + j] = Math.addExact(c[i + j], term);
            }
        }
        return c;
    }

    // Horner evaluation, with checked long arithmetic.
    public static long evaluate(long[] source, long point) {
        long[] a = normalize(source);
        long value = 0L;
        for (int i = a.length - 1; i >= 0; i--) {
            value = Math.addExact(
                    Math.multiplyExact(value, point), a[i]);
        }
        return value;
    }

    // Exact result for long inputs: BigInteger accumulators.
    public static BigInteger[] multiplyBig(
            long[] left, long[] right) {
        long[] a = normalize(left);
        long[] b = normalize(right);
        if (degree(a) == -1 || degree(b) == -1) {
            return new BigInteger[] {BigInteger.ZERO};
        }

        BigInteger[] c =
                new BigInteger[productLength(a.length, b.length)];
        Arrays.fill(c, BigInteger.ZERO);

        for (int i = 0; i < a.length; i++) {
            BigInteger ai = BigInteger.valueOf(a[i]);
            for (int j = 0; j < b.length; j++) {
                c[i + j] = c[i + j].add(
                        ai.multiply(BigInteger.valueOf(b[j])));
            }
        }

        int end = c.length;
        while (end > 1 && c[end - 1].signum() == 0) {
            end--;
        }
        return Arrays.copyOf(c, end);
    }

    // Independent mathematical oracle: gather by output k.
    // Used only on small coefficients, so additions are safe.
    private static long[] gatherReference(
            long[] left, long[] right) {
        long[] a = normalize(left);
        long[] b = normalize(right);
        long[] c = new long[productLength(a.length, b.length)];

        for (int k = 0; k < c.length; k++) {
            long sum = 0L;
            int begin = Math.max(0, k - (b.length - 1));
            int end = Math.min(a.length - 1, k);
            for (int i = begin; i <= end; i++) {
                sum += a[i] * b[k - i];
            }
            c[k] = sum;
        }
        return normalize(c);
    }

    private static int power3(int n) {
        int value = 1;
        for (int i = 0; i < n; i++) {
            value *= 3;
        }
        return value;
    }

    private static long[] decode(int n, int code) {
        long[] a = new long[n];
        for (int i = 0; i < n; i++) {
            a[i] = code % 3 - 1;
            code /= 3;
        }
        return a;
    }

    private static int verifySmallProducts() {
        int tested = 0;

        for (int n = 1; n <= 4; n++) {
            for (int m = 1; m <= 4; m++) {
                for (int x = 0; x < power3(n); x++) {
                    for (int y = 0; y < power3(m); y++) {
                        long[] a = decode(n, x);
                        long[] b = decode(m, y);

                        long[] actual = multiply(a, b);
                        long[] expected = gatherReference(a, b);
                        if (!Arrays.equals(actual, expected)) {
                            throw new AssertionError(
                                    "Convolution mismatch");
                        }

                        if (!Arrays.equals(actual,
                                multiply(b, a))) {
                            throw new AssertionError(
                                    "Not commutative");
                        }
                        tested++;
                    }
                }
            }
        }
        return tested;
    }

    public static void main(String[] args) {
        long[] a = {2, -1, 3};
        long[] b = {4, 0, 5};

        System.out.println("A = " + Arrays.toString(normalize(a)));
        System.out.println("B = " + Arrays.toString(normalize(b)));
        System.out.println("A + B = " + Arrays.toString(add(a, b)));
        System.out.println("A - B = " + Arrays.toString(subtract(a, b)));

        long[] product = multiply(a, b);
        System.out.println("A * B = " + Arrays.toString(product));
        System.out.println("first 3 coefficients = "
                + Arrays.toString(
                        firstCoefficientsOfProduct(a, b, 3)));
        System.out.println("degree(A * B) = " + degree(product));
        System.out.println("A(2) = " + evaluate(a, 2));
        System.out.println("B(2) = " + evaluate(b, 2));
        System.out.println("(A*B)(2) = " + evaluate(product, 2));

        System.out.println("linear [1,2] * [3,4] = "
                + Arrays.toString(
                        multiply(new long[] {1, 2},
                                 new long[] {3, 4})));
        System.out.println("zero * A = "
                + Arrays.toString(multiply(new long[0], a)));
        System.out.println("normalized [0,0,0] = "
                + Arrays.toString(
                        normalize(new long[] {0, 0, 0})));
        System.out.println("degree(0) = "
                + degree(new long[] {0}));

        long[] hugeA = {Long.MAX_VALUE, 1};
        long[] hugeB = {2, 3};
        try {
            multiply(hugeA, hugeB);
        } catch (ArithmeticException e) {
            System.out.println(
                    "long overflow detected: " + e.getMessage());
        }
        System.out.println("exact big = "
                + Arrays.toString(multiplyBig(hugeA, hugeB)));

        System.out.println(
                "tested small products = " + verifySmallProducts());
    }
}
~~~

**Compile and run commands:**

~~~bash
javac PolynomialConvolutionDemo.java
java PolynomialConvolutionDemo
~~~

**Exact stdout:**

~~~text
A = [2, -1, 3]
B = [4, 0, 5]
A + B = [6, -1, 8]
A - B = [-2, -1, -2]
A * B = [8, -4, 22, -5, 15]
first 3 coefficients = [8, -4, 22]
degree(A * B) = 4
A(2) = 12
B(2) = 24
(A*B)(2) = 288
linear [1,2] * [3,4] = [3, 10, 8]
zero * A = [0]
normalized [0,0,0] = [0]
degree(0) = -1
long overflow detected: long overflow
exact big = [18446744073709551614, 27670116110564327423, 3]
tested small products = 14400
~~~

### Interpreting the Numbers in Stdout

The sum `A+B` adds coefficients of equal degree, giving `[6,-1,8]`. The product has five coefficients `[8,-4,22,-5,15]` because both input arrays have length 3. The product degree is 4.

The product evaluated at x=2 is 288, matching `A(2)·B(2)=12·24`. The example `[1,2]*[3,4]` returns `[3,10,8]`, confirming the result is not an element-wise product.

`new long[0]` normalizes to `[0]`; multiplying by A still yields `[0]`. `degree` returns −1 for the zero polynomial as specified.

For `hugeA=[Long.MAX_VALUE,1]` and `hugeB=[2,3]`, the `long` version throws `ArithmeticException` when a coefficient product overflows. The `BigInteger` version computes exact results without silent modulo 2^64 wraparound:

~~~text
c[0] = 2*9223372036854775807
     = 18446744073709551614

c[1] = 3*9223372036854775807 + 2
     = 27670116110564327423

c[2] = 3
~~~

The count 14,400 equals the square of the number of coefficient arrays of length 1..4 over a three-value alphabet:

~~~text
countOfArrays = 3^1 + 3^2 + 3^3 + 3^4
              = 3 + 9 + 27 + 81
              = 120

countOfPairs = 120 * 120 = 14400
~~~

The code compares scatter against gather and also verifies `A*B=B*A`; any mismatch throws `AssertionError` before printing the final line.

### Important Note on Overflow Handling

Because the `long` implementation uses `Math.multiplyExact` and `Math.addExact`, it can throw even if **an intermediate sum** overflows `long` despite later cancellations bringing the final coefficient back into range. This is a **fail-fast risk-detection** design, not arbitrary-precision arithmetic. If you need to handle polynomials with large coefficients and heavy cancellations accurately, use `BigInteger` from the start for multiplications and accumulations.

If results are required modulo M, perform modular addition and multiplication in a controlled manner; do not rely on `long` overflow as a substitute for modulo M arithmetic unless every assumption and numeric representation of the specific algorithm is fully proven.

## 10. Early Cutoff: Computing Only the Lowest Coefficients

Not every problem needs all `n+m−1` coefficients of the product. Some problems only need terms up to degree `K−1`, such as computing:

~~~text
(A(x)*B(x)) modulo x^K
~~~

This means **retaining the coefficients of `x^0,...,x^(K−1)`** and discarding higher degrees. It is not taking the remainder of each coefficient modulo an integer K.

For our sample product:

~~~text
A*B = [8,-4,22,-5,15]

K=3 -> [8,-4,22]
K=2 -> [8,-4]
K=0 -> []  (no coefficients requested)
~~~

In `firstCoefficientsOfProduct`, we only accumulate pairs `(i,j)` satisfying **i+j<K**. Thus we can skip the upper iterations of the inner `j` loop, avoiding computing the full product only to truncate it.

~~~text
firstCoefficients(A,B,K):
    c = zeros(K)

    for i while i < n and i < K:
        for j while j < m and i+j < K:
            c[i+j] += a[i]*b[j]

    return c
~~~

This API returns a **fixed-length K prefix array**. It may end in zeros, unlike `multiply` which returns a canonical normalized polynomial.

### Complexity Bounds

The number of pairs processed is at most `min(n,K)·min(m,K)`, and even fewer when many pairs have `i+j≥K`. When `n,m≥K`, the exact number of pairs is `K(K+1)/2`, giving an O(K²) bound. Output space is O(K).

If K exceeds the full product length, nonexistent higher-degree coefficients are treated as 0 to fill length K. This is **zero padding**, not generating non-zero mathematical contributions.

## 11. Linear Convolution and Circular Convolution Are Different

The direct polynomial multiplication in this lesson produces **linear convolution** with indices from 0 to `n+m−2`. Other problems ask for **circular convolution** of period L; in that case, coefficients beyond `L−1` **wrap around** modulo L.

Example:

~~~text
a = [1,2]
b = [3,4]

Linear convolution = [3,10,8]

Circular convolution length 2:
c[0] = linear[0] + linear[2] = 3+8 = 11
c[1] = linear[1]             = 10

Result = [11,10]
~~~

Circular convolution of period L corresponds to reducing exponents via `x^L=1`, i.e., multiplying polynomials **modulo `x^L−1`** in the appropriate coefficient ring. It is not the same as **truncating degrees L and higher**:

~~~text
Linear prefix length 2 : [3,10]
Circular length 2      : [11,10]
~~~

The two results differ because circular convolution folds the degree-2 contribution back into degree 0.

### Zero-Padding and FFT

When computing linear convolution via FFT, you must zero-pad to a transform length of **at least `n+m−1`** to prevent wraparound into the result range. If the transform length is too short, the output becomes circular convolution or suffers from aliasing, no longer matching the desired linear polynomial product.

Direct multiplication in this lesson does not need FFT-sized zero-padding; it allocates `c` directly with length `n+m−1`.

### Cross-Correlation Is a Different Operation

**Cross-correlation** measures the similarity of two sequences as one is shifted; in standard conventions, one sequence is reversed before applying the convolution formula. Do not casually treat element-wise multiplication, linear convolution, and cross-correlation as the same operation. In signal-processing tasks, read the **exact formula and shift direction** carefully to avoid sign or indexing mistakes.

## 12. Dense vs. Sparse: Choosing the Right Representation

The `long[]` arrays above are a **dense representation**: there is a slot for every degree from 0 to d, including intermediate zero coefficients.

Example:

~~~text
P(x) = 7 + 0*x + 0*x^2 + 0*x^3 + 5*x^4

Dense coefficients:
[7,0,0,0,5]

Sparse terms:
(0,7), (4,5)
~~~

### Dense

**Pros:** O(1) access to `a[i]`, easy loop-based addition and multiplication, contiguous memory, typically fast when the polynomial is relatively dense.

**Cons:** if the degree is huge with only a few non-zero coefficients, it wastes memory and performs useless multiplications by 0.

### Sparse

Represented as `(degree, coefficient)` pairs for non-zero terms, stored in a map or sorted list.

Multiplying two polynomials with `tA` and `tB` non-zero terms:

~~~text
for (degreeA, coeffA) in nonzeroTerms(A):
    for (degreeB, coeffB) in nonzeroTerms(B):
        result[degreeA+degreeB] += coeffA*coeffB
~~~

The number of term pairs multiplied is `tA·tB`; map lookup/accumulation cost depends on the data structure (expected O(1) for a hash map, O(log t) per operation for a tree map).

Terms that cancel to 0 after merging must be removed so that the sparse representation truly stores only non-zero terms.

### Choosing Based on Requirements

- Moderate degree, many non-zero coefficients: use dense.
- Very high degree, few terms: sparse is usually more economical.
- Input given directly as a coefficient array: dense is natural.
- Only a few target output coefficients needed: consider gather or early cutoff.
- Huge dense polynomials needing all coefficients: consider fast multiplication rather than sparse, because the product will likely be dense.

## 13. Modular Arithmetic, Floating Point, and Precision

### Arbitrary-Precision Integer Coefficients

With `BigInteger`, integer addition and multiplication yield exact results without 64-bit overflow. However, multiplying two huge `BigInteger` values is not O(1) like a `long` multiplication: cost depends on the digit length of the coefficients. Thus O(nm) only counts **coefficient pairs**; if coefficients are huge, multiply by the multi-precision arithmetic cost.

### Coefficients Modulo M

If a problem requires all coefficients modulo M (M>0), the coefficient formula becomes:

~~~text
c[k] = SUM_{i+j=k} a[i]*b[j] mod M
~~~

To avoid overflow, use safe modular multiplication for the chosen M range, or `BigInteger`/specialized modular arithmetic. Never write `long term=a[i]*b[j] % M` without proving `a[i]*b[j]` fits in a `long`.

Beware of negative numbers in Java: the `%` operator keeps the sign of the left operand, so normalizing remainders to `[0,M−1]` is required (e.g., `Math.floorMod(value,M)` when `value` is within `long`). Still check the cost and overflow risk of modular additions.

### Floating-Point Coefficients

Using `double` for real coefficients works with direct convolution as above, but results are approximate:

- Summation order can change rounding errors.
- Avoid exact `==` comparisons on expected floating-point results.
- Use absolute/relative error tolerances suited to the value scale.
- For large lengths, FFT is faster but introduces additional numerical error.
- If exact integer results are required, do not assume double-based FFT will always recover every coefficient without a strict error bound analysis.

## 14. Algebraic Properties for Testing

Over the integers or any commutative ring with unity, polynomial addition and multiplication satisfy:

~~~text
A+B = B+A                (commutativity of addition)
A*B = B*A                (commutativity of multiplication)
(A+B)+C = A+(B+C)        (associativity of addition)
(A*B)*C = A*(B*C)        (associativity of multiplication)
A*(B+C) = A*B + A*C      (distributivity)
A+0 = A
A*1 = A
A*0 = 0
~~~

These properties serve as very useful **qualitative oracles** when precomputed results are unavailable, though they do not fully replace an independent algorithm.

### Evaluating a Polynomial at a Point

At x=t:

~~~text
(A+B)(t) = A(t) + B(t)
(A*B)(t) = A(t) * B(t)
~~~

Evaluate `P(t)` efficiently with **Horner's method**:

~~~text
value = 0
for i from highest degree down to 0:
    value = value*t + a[i]
~~~

Horner uses O(n) operations and O(1) auxiliary space. In our example, `A(2)=12`, `B(2)=24`, `(A*B)(2)=288`. This is a valuable cross-check, though **insufficient by itself to prove polynomial equality**: two distinct polynomials can agree at several points.

### Do Not Assume Distributivity Under Overflowing Arithmetic

With `Math.addExact` and `Math.multiplyExact`, one grouping might throw an intermediate overflow even though the final mathematical value fits in a `long`. Therefore, algebraic property tests using `long` must use small coefficients/points or `BigInteger` to avoid spurious failures from representation limits.

## 15. Testing with an Independent Oracle

### A Fixed Test Suite

| A | B | A+B | A*B |
| --- | --- | --- | --- |
| [2,−1,3] | [4,0,5] | [6,−1,8] | [8,−4,22,−5,15] |
| [1,2] | [3,4] | [4,6] | [3,10,8] |
| [0] | [5,7] | [5,7] | [0] |
| [] | [3] | [3] | [0] |
| [1,−1] | [−1,1] | [0] | [−1,2,−1] |
| [5] | [7] | [12] | [35] |
| [0,0,3] | [0,2] | [0,2,3] | [0,0,0,6] |

These cases cover negative coefficients, zero polynomials, intermediate zeros, degree growth, and leading-term cancellation.

### Output-Coefficient Oracle

An independent check:

~~~text
for k=0..n+m-2:
    sum=0
    for i=max(0,k-(m-1))..min(n-1,k):
        sum += a[i]*b[k-i]
    expected[k]=sum
~~~

This uses **gather**, while the production method uses **scatter**. When two independent algorithms agree across many tests, the chance of an indexing bug in accumulation drops dramatically.

### Exhaustive Testing on Very Small Polynomials

Choose coefficients from {−1,0,1} and lengths from 1 to 4.

Number of possible arrays:

~~~text
3^1+3^2+3^3+3^4 = 120
~~~

Pairing every array with every other yields:

~~~text
120 * 120 = 14400 pairs
~~~

The Java demo computes the product via both scatter and gather for each pair, compares the canonical arrays, and also verifies **A*B=B*A**. Because coefficients are tiny, all arithmetic fits safely in `long`. The program prints `tested small products = 14400` if all cases pass.

### Property-Based Tests

1. `normalize` does not change the polynomial's mathematical value.
2. `normalize(normalize(A))` equals `normalize(A)` (idempotence).
3. `add(A,B)` and `multiply(A,B)` do not mutate A or B.
4. `A+B=B+A` and `A*B=B*A` over safe coefficient ranges.
5. `A*(B+C)=A*B+A*C` when no overflow occurs.
6. `A*0=0`, `A*1=A`, `A+0=A`.
7. The degree of the product of two non-zero integer polynomials equals the sum of their degrees.
8. A normalized representation has no trailing zeros unless it is `[0]`.
9. Coefficient `c[k]` matches the sum over all pairs `i+j=k`.
10. Pointwise check at x=t: `evaluate(multiply(A,B),t)` equals `evaluate(A,t)*evaluate(B,t)` when overflow-free.
11. `firstCoefficientsOfProduct(A,B,K)` matches the first K terms of the zero-padded product.
12. `long` and `BigInteger` products match whenever all `long` intermediates fit in range.
13. When large coefficients cause overflow, the `long` version throws rather than failing silently.
14. Inputs with fewer than two coefficients, boundary K=0, K=1, and empty arrays are handled properly.
15. Linear convolution produces at most `n+m−1` coefficients before normalization, without wrapping around.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `a[i]` as coefficient of `x^(n−1−i)` | Reversed degree order | Specify ascending powers explicitly |
| Deleting intermediate zeros | Shifts higher-degree coefficients | Trim only trailing zeros |
| Adding mismatched degrees | Wrong `A+B` | Add `a[k]+b[k]` |
| Accumulating `a[i]b[j]` into `c[i]` or `c[j]` | Wrong product exponents | Use `c[i+j]` |
| Allocating only n elements for result | Truncates high degrees | Allocate `n+m−1` |
| Uninitialized garbage in `c` | Corrupts product sums | Zero-fill |
| Using `c[i+j]=term` instead of `+=` | Overwrites earlier contributions | Always use `+=` |
| Confusing convolution with pointwise product | Wrong length and values | Sum over `i+j=k` |
| Confusing linear and circular convolution | High terms wrap to the front | Wrap only when specified |
| Computing prefix but writing `c[i+j]` past K | Array index out of bounds | Restrict loop to `i+j<K` |
| Mishandling the zero polynomial | Wrong degree and length | Canonicalize to `[0]` |
| Inconsistent empty-array convention | Crashes or mismatched outputs | Document `[]` as zero input |
| Assuming `deg(A+B)=max` always | Fails on cancellation | Use `≤` |
| Assuming `deg(A*B)` always adds degrees | Fails for 0 or rings with zero divisors | State assumptions |
| Using `int` for large coefficient products | Silent overflow | Checked `long` or `BigInteger` |
| Using `long` without overflow checks | Silent wraparound | `Math.multiplyExact`/`addExact` |
| Assuming checked `long` succeeds whenever final answer fits | Intermediate sums can overflow | Use `BigInteger` for guaranteed exactness |
| Computing `n+m` in `int` for huge lengths | Overflow during allocation | Compute size in `long` |
| Taking `%` after product overflow | Wrong remainder | Safe modular multiplication |
| Assuming `%` on negatives yields non-negative values | Unnormalized negative coefficients | `floorMod` / normalization |
| Comparing `double` with exact `==` | Spurious test failures from rounding | Absolute/relative tolerance |
| Constructing `BigInteger` from overflowed `long` | Unrecoverable corruption | Use `BigInteger` from the start |
| Re-running O(nm) multiplication for repeated queries | Wasted CPU | Cache results when appropriate |
| Using FFT for tiny inputs | Unnecessary code complexity | Prefer direct loops |
| Mismatched Java filename/class name | Compilation failure | Name `PolynomialConvolutionDemo.java` |

## 17. When to Use Faster Multiplication Algorithms?

Direct multiplication is easy to understand and reliable, but O(nm) becomes too slow when both polynomials are long.

Advanced alternatives:

- **Karatsuba:** splits polynomials into low/high halves, reducing recursive sub-products; asymptotic complexity around `O(n^log2(3))` for balanced sizes under standard assumptions.
- **FFT:** reduces polynomial multiplication to pointwise multiplication in the transform domain, typically O(N log N) for transform size N large enough to hold the product. With floating-point numbers, rounding error must be analyzed.
- **NTT:** number-theoretic transform over a special modulus, enabling exact modular polynomial multiplication when a suitable modulus, root of unity, and length bound exist.
- **Sparse convolution:** iterates over non-zero coefficient pairs when terms are rare; efficiency depends on term count and storage layout.

If one polynomial has only a few non-zero terms or is very short, direct multiplication may still win in practice. Choose the technique based on n, m, coefficient domain, exactness requirements, RAM, and implementation budget.

### Technique Does Not Change the Definition

Whether using schoolbook, FFT, or NTT, linear polynomial multiplication is still defined by:

~~~text
c[k] = SUM_{i+j=k} a[i]*b[j]
~~~

Different algorithms only change **how fast and accurately the coefficients are computed**, not the mathematical result required by the problem.

## 18. Practice Exercises

1. Write the ascending coefficient array of `P(x)=7−3x+2x³`.
2. Explain why a zero coefficient for `x²` must retain its slot in a dense array.
3. Normalize `[4,0,2,0,0]`, `[0,0,0]`, and `[]`.
4. Compute `A+B` for `A=[2,−1,3]`, `B=[4,0,5]`.
5. Compute `A−B` for the same inputs.
6. Multiply `A*B` by hand and fill out the `i,j→c[i+j]` table.
7. Use the gather formula to compute `c[2]` of the sample product and verify `c[2]=22`.
8. Compute the linear convolution of `[1,2]` and `[3,4]`.
9. Contrast linear convolution with element-wise multiplication.
10. Prove that a full product requires `n+m−1` coefficients prior to normalization.
11. Prove that direct multiplication examines `n·m` coefficient pairs.
12. Implement addition/subtraction under the `[0]` zero-polynomial convention.
13. Implement multiplication treating empty input arrays as the zero polynomial.
14. Compute the degree of `A+B` when leading terms cancel.
15. Prove `deg(A*B)=deg A+deg B` for two non-zero integer polynomials.
16. Find a counterexample to the degree-sum rule when coefficients are taken modulo 6.
17. Implement a function returning the lowest K coefficients of a product and test `K=0,1,3`.
18. Compare the length-2 linear prefix against length-2 circular convolution for `[1,2]` and `[3,4]`.
19. Use Horner's method to verify `(A*B)(2)=A(2)B(2)=288`.
20. Implement an independent gather oracle and compare it against scatter on 1,000 small random pairs.
21. Exhaustively generate all 14,400 pairs of polynomials with coefficients in `{−1,0,1}` and lengths `1..4`, comparing outputs.
22. Test with `Long.MAX_VALUE` coefficients and observe `Math.multiplyExact` throwing an exception.
23. Replace `long` accumulators with `BigInteger` and verify large coefficients.
24. Explain how intermediate overflow can occur even when the final coefficient fits in `long`.
25. Write a modular multiplication version modulo M using safe modular multiplication.
26. Implement sparse convolution using `Map<Integer,BigInteger>`.
27. Measure the number of multiplications on a very sparse polynomial vs. a dense representation.
28. For `n=m=50000`, estimate the number of multiplication pairs and explain why a faster algorithm is needed.
29. Find a counting problem whose generating polynomial has coefficients equal to counts; interpret polynomial multiplication in that context.
30. Write property tests for commutativity and distributivity on small polynomials.
31. Implement multiplication followed by trailing-zero trimming; explain when trailing zeros appear.
32. Describe the FFT zero-padding condition required to obtain true linear convolution.
33. Explain why `for (j) c[i+j]=term` (missing accumulation) is buggy.
34. Design a benchmark to choose a crossover threshold between schoolbook and FFT/NTT without compromising required precision.

## 19. Implementation Checklist

- Are coefficients stored in **ascending or descending** degree order?
- Are **intermediate** zero coefficients preserved intact?
- Are `[0]`, empty arrays, and trailing zeros handled consistently?
- For addition/subtraction, are terms aligned by **matching degree**?
- For multiplication, is every `a[i]b[j]` accumulated into **`c[i+j]`**?
- Are **`n+m−1`** slots allocated for a full product?
- Are you using `+=` rather than overwriting previous contributions?
- Does the problem require **linear convolution**, circular convolution, or a length-K prefix?
- Are overflow checks in place, and is `long`, `BigInteger`, or modular arithmetic chosen appropriately?
- If using `double`, are error tolerances clearly defined?
- Is degree recomputed properly after leading-term cancellation?
- If using dense arrays, do many zeros and huge degrees cause wasted work?
- If inputs are huge, have you considered FFT/NTT or sparse multiplication?
- Have you tested negative coefficients, intermediate zeros, constants, the zero polynomial, and `K=0`?
- Have you cross-checked against a gather oracle or Horner evaluation at test points?

## 20. Summary

**Polynomial addition** operates degree by degree: `c[k]=a[k]+b[k]` in O(n+m) time. **Direct polynomial multiplication** applies distributivity: every pair `a[i]` and `b[j]` contributes `a[i]b[j]` to `c[i+j]`. Grouping by output degree k gives:

~~~text
c[k] = SUM_{i+j=k} a[i]*b[j]
~~~

This is **discrete linear convolution**, distinct from both element-wise multiplication and circular convolution. For two sequences of lengths n and m, schoolbook multiplication evaluates `n·m` pairs in **O(nm) time** and **O(n+m) output space**. The example `A=[2,−1,3]`, `B=[4,0,5]` yields `[8,−4,22,−5,15]` with `(A*B)(2)=288`.

When writing Java, lock in the **ascending coefficients** convention, canonicalize the zero polynomial, keep intermediate zeros, allocate `n+m−1` slots, and guard against overflow. If only the lowest K coefficients are needed, restrict loops to `i+j<K`. When data is sparse, huge, or modular, choose sparse structures, `BigInteger`, or FFT/NTT according to the constraints. Regardless of the acceleration method, the convolution identity over **i+j=k** remains the foundation for understanding, proving, and testing polynomial multiplication.
