# Polynomial Representation and Evaluation via Horner's Method

## Overview and Objectives

In the **Polynomials and Transforms** group, a polynomial must be represented with the correct coefficients and exponents before a program can compute its value, derivative, or remainder. **Horner's method** (Horner's scheme) is a method for evaluating a polynomial using a sequence of nested multiplications and additions, without computing each power separately.

For a degree-n polynomial stored using n+1 dense coefficients, Horner's method uses **O(n) arithmetic operations and O(1) auxiliary memory**, making it a simple, fast, and easy-to-prove choice. This technique also leads to **extended Horner's method** for simultaneously computing the value and derivative, and **synthetic division** by a linear factor of the form `x-r`.

After this lesson, you should know how to:

1. Represent polynomials using dense coefficients in ascending or descending order of exponents, and sparse representations using exponent–coefficient pairs.
2. Normalize trailing zero coefficients at higher degrees, distinguishing the zero polynomial from constant polynomials.
3. Derive the nested Horner form, trace it step by step, and prove correctness using an invariant.
4. Count multiplications/additions accurately; distinguish O(n) arithmetic operations from bit-level cost when using `BigInteger`.
5. Implement in Java 17+ with immutable coefficients, large values, modulo arithmetic, and input validation.
6. Compute `P(r)` and `P'(r)` in a single Horner pass.
7. Perform synthetic division by `x-r` to find the quotient Q and remainder `P(r)`, and apply the factor theorem.
8. Recognize floating-point rounding errors, overflow, and the difference between evaluation and root finding.
9. Test using direct evaluation, independent derivatives, polynomial reconstruction from division, and modular arithmetic examples.

---

## 1. Polynomials and Coefficients

A univariate polynomial in x with integer coefficients is written as:

\[
P(x)=a_0+a_1x+a_2x^2+\cdots+a_nx^n.
\]

Where:

- `a_i` is the **coefficient** of `x^i`.
- `i` is a non-negative integer exponent.
- `a_0` is the **constant term**; we always have `P(0)=a_0`.
- If `a_n\ne0`, n is the **degree** of the polynomial and `a_n` is the leading coefficient.

Running example:

\[
\boxed{P(x)=2x^3-6x^2+2x-1}.
\]

This polynomial has degree 3, leading coefficient 2, and constant term −1.

### 1.1. Constant Polynomials

`C(x)=7` has degree 0 and `C(r)=7` for all r. Zero coefficients can be appended at higher degrees without increasing the actual degree.

### 1.2. The Zero Polynomial

`Z(x)=0` is the polynomial whose coefficients are all 0. The degree of the zero polynomial is usually left **undefined** or set by theoretical convention to `-\infty`.

**Java API contract for this lesson:** store the zero polynomial as the exact array `[0]` and return `degree()=-1` as a sentinel value. This is an **API convention**, not the only mathematical definition.

### 1.3. Evaluation vs. Polynomial Transformations

- **Evaluating P(r):** returns a single number corresponding to the polynomial's value at r.
- **Taking the derivative P'(x):** produces a new polynomial.
- **Evaluating the derivative P'(r):** returns a single number.
- **Dividing P(x) by x-r:** returns a quotient polynomial and a remainder.

These operations are related but have different result types. The Java code places them in separate methods to avoid ambiguity.

---

## 2. Dense Representation in Ascending or Descending Exponent Order

For:

\[
P(x)=2x^3-6x^2+2x-1,
\]

the **ascending coefficients** array is:

```text
index:            0   1   2   3
coefficient:     -1   2  -6   2
power of x:       0   1   2   3
```

That is, `coeff[i]` is the coefficient of `x^i`.

The **descending coefficients** array is:

```text
[2, -6, 2, -1]
```

because the first element is the coefficient of `x^3`.

### 2.1. Why Storage Order Matters So Much

The array:

```text
[2, -6, 2, -1]
```

if interpreted in descending order is:

\[
2x^3-6x^2+2x-1,
\]

but if interpreted in ascending order it becomes:

\[
2-6x+2x^2-x^3.
\]

The program may still run completely cleanly yet return **the wrong answer for the problem**. Therefore, coefficient order must be an explicit, mandatory part of the API.

**Convention throughout the Java code below: coefficients are provided in ascending order of exponents.** Horner's algorithm will iterate backward from the end of the array down to index 0.

### 2.2. Preserving Intermediate Zero Coefficients

Given:

\[
R(x)=x^2-1.
\]

The ascending array is:

```text
[-1, 0, 1]
```

The 0 at index 1 represents the coefficient of x being 0. If you remove it and store `[-1,1]`, the polynomial becomes `x-1`, which is **different** from the original polynomial.

### 2.3. Normalizing High-Degree Trailing Zeros

If the ascending input is:

```text
[7, 2, 0, 0]
```

then the actual polynomial is just `7+2x`, of degree 1. You can strip zeros at the **end of the array** when there are no non-zero coefficients at higher degrees:

```text
[7, 2, 0, 0] -> [7, 2]
[7, 0, 0]    -> [7]
[0, 0, 0]    -> [0]
```

Do not remove zeros in the **middle** between significant coefficients.

### 2.4. Sparse Representation

The polynomial:

\[
S(x)=5x^{1\,000\,000}+2x^3-7
\]

has only three non-zero coefficients yet has degree one million. A dense representation needs 1,000,001 slots, most of which are 0. A sparse representation stores only:

```text
(exponent, coefficient)
(0, -7)
(3,  2)
(1000000, 5)
```

A `Map<Integer,BigInteger>` or a list of pairs sorted by exponent can save RAM.

- **Dense:** suitable when exponents are contiguous or the polynomial has many terms; easy to compute derivatives and Horner's method.
- **Sparse:** suitable when the degree is very high and non-zero terms are few, requiring explicit exponent storage.

Basic Horner's method below is designed for dense arrays. For sparse polynomials, you can use Horner over **exponent gaps** combined with fast exponentiation; avoid allocating a huge array just to hold mostly zeros.

---

## 3. From Polynomial Sum to Horner Form

Write the polynomial in descending powers:

\[
P(x)=a_nx^n+a_{n-1}x^{n-1}+\cdots+a_1x+a_0.
\]

Factor out x from all terms with positive exponents:

\[
P(x)=
x(a_nx^{n-1}+a_{n-1}x^{n-2}+\cdots+a_1)+a_0.
\]

Continue factoring inward to obtain:

\[
\boxed{
P(x)=(\cdots((a_nx+a_{n-1})x+a_{n-2})x
+\cdots+a_1)x+a_0.
}
\]

This is Horner's **nested form**.

For `P(x)=2x^3-6x^2+2x-1`:

\[
P(x)=((2x-6)x+2)x-1.
\]

### 3.1. Trace at x=3

```text
Start from the leading coefficient: result = 2
Step 1: result = 2*3 - 6 = 0
Step 2: result = 0*3 + 2 = 2
Step 3: result = 2*3 - 1 = 5
```

Thus:

\[
\boxed{P(3)=5}.
\]

Verify against the original sum:

\[
2\cdot3^3-6\cdot3^2+2\cdot3-1
=54-54+6-1=5.
\]

| Coefficient | Old value | Multiply by x=3 and add coefficient | Result |
| ---: | ---: | --- | ---: |
| 2 | — | Initialize | 2 |
| −6 | 2 | `2·3−6` | 0 |
| 2 | 0 | `0·3+2` | 2 |
| −1 | 2 | `2·3−1` | 5 |

### 3.2. Example with Missing Coefficients

For:

\[
T(x)=3x^4-2x^3+5x-7,
\]

the descending coefficients are:

```text
[3, -2, 0, 5, -7]
```

The standard Horner form:

\[
\boxed{T(x)=((((3x-2)x+0)x+5)x-7)}.
\]

The step adding 0 **must not omit the multiplication by x**, because the coefficient of `x^2` is 0 while the exponent still needs to be scaled down by one level.

---

## 4. Horner Pseudocode and Traversal Direction

### 4.1. Ascending Exponent Input

```text
HORNER_ASCENDING(a, x):
    result = 0

    for i from a.length-1 down to 0:
        result = result*x + a[i]

    return result
```

Using `result=0` handles any normalized array, including the zero polynomial.

### 4.2. Descending Exponent Input

```text
HORNER_DESCENDING(a, x):
    result = 0

    for i from 0 to a.length-1:
        result = result*x + a[i]

    return result
```

The two approaches differ only in traversal direction. If an API takes an ascending array and you use the descending loop, the result looks plausible but corresponds to **a different polynomial**.

### 4.3. Initializing from the Leading Coefficient

For a polynomial of degree n with non-zero `a_n`:

```text
result = a[n]

for i = n-1 down to 0:
    result = result*x + a[i]
```

This version performs **exactly n multiplications and n additions**, instead of the harmless extra `0*x+a_n` step in the `result=0` version.

### 4.4. Quick Sanity Check Points

- `x=0`: always `P(0)=a_0`.
- `x=1`: `P(1)=a_0+a_1+\cdots+a_n`.
- `x=-1`: `P(-1)=a_0-a_1+a_2-a_3+\cdots`.

For our example P:

\[
P(0)=-1,\qquad P(1)=-3,\qquad P(-1)=-11.
\]

These are easy test cases to verify without another complex algorithm.

---

## 5. Correctness Proof via Loop Invariant

Define:

\[
H_i(x)=a_i+a_{i+1}x+\cdots+a_nx^{n-i}.
\]

These suffix polynomials satisfy:

\[
H_n(x)=a_n,\qquad
H_i(x)=a_i+xH_{i+1}(x).
\]

Consider the version initialized with `result=a_n` that processes `a_{n-1},...,a_0` in order.

**Invariant:** after processing `a_i`, `result` equals `H_i(x)`.

**Base case:** initially `result=a_n=H_n(x)`.

**Inductive step:** if before step i we have `result=H_{i+1}(x)`, after the operation:

\[
result\leftarrow result\cdot x+a_i
\]

we obtain:

\[
result=a_i+xH_{i+1}(x)=H_i(x).
\]

**Termination:** after step i=0:

\[
result=H_0(x)=P(x).
\]

Hence Horner's method computes the exact value under exact arithmetic.

### 5.1. Operation Count and Complexity

For degree n:

- **n multiplications** when initialized from `a_n`.
- **n additions**.
- **O(1)** auxiliary variables for the evaluation itself.

If each arithmetic operation takes O(1) time, the complexity is:

\[
\boxed{T(n)=O(n)},\qquad
\boxed{S_{\mathrm{extra}}(n)=O(1)}.
\]

The input coefficient array still uses O(n) memory and should not be mislabeled as "O(1) auxiliary space of the algorithm".

### 5.2. Horner vs. Computing Powers Directly

If each `x^i` is computed from scratch using i multiplications for each i, the total operations can be O(n²).

However, a direct evaluation that maintains a running `power` variable for `1,x,x²,...` also takes O(n) arithmetic operations. Therefore, **do not claim that every direct method is O(n²)**. Horner's advantage lies in its compact formula, fewer multiplications, and no need to maintain powers separately.

### 5.3. BigInteger and Bit Cost

With `BigInteger`, the number of digits in intermediate values can grow when n or x is large. A single BigInteger multiplication is **not O(1)** when measured in bit operations.

Thus O(n) bounds the **number of arithmetic steps** of Horner's method in the unit-cost arithmetic model, not a guarantee of O(n) CPU time on arbitrarily huge integers.

---

## 6. Evaluation with Negative Inputs and Large Results

For:

\[
P(x)=2x^3-6x^2+2x-1,
\]

at x=−2:

\[
P(-2)=2(-8)-6(4)+2(-2)-1
=-16-24-4-1
=\boxed{-45}.
\]

At `x=10^9`:

\[
P(10^9)=2\cdot10^{27}-6\cdot10^{18}
+2\cdot10^9-1.
\]

Exact result:

```text
1999999994000000001999999999
```

This value **far exceeds the range of `long`**. If you use `long` and multiplication overflows before completion, Java does not throw an exception automatically and the result is silently wrong.

**`BigInteger`** represents arbitrarily large integers accurately, making it suitable when inputs and outputs must be guaranteed overflow-free, at the cost of computation time and memory scaling with number size.

---

## 7. Java 17+: Complete Program

The program uses an immutable `Polynomial` class and provides:

- Evaluation using Horner's method.
- Simultaneous evaluation of `P(x)` and `P'(x)`.
- Constructing the derivative polynomial.
- Evaluation modulo m.
- Synthetic division by `x-root` returning quotient and remainder.
- Normalization of constant/zero polynomials.
- Input validation checks.

**Filename: `PolynomialHornerDemo.java`.** All coefficients are passed in **ascending order of exponents**.

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;

public final class PolynomialHornerDemo {

    private static final BigInteger ZERO = BigInteger.ZERO;
    private static final BigInteger ONE = BigInteger.ONE;
    private static final BigInteger TWO = BigInteger.TWO;

    public record Evaluation(
            BigInteger value,
            BigInteger derivative) {
    }

    public record DivisionResult(
            Polynomial quotient,
            BigInteger remainder) {
    }

    public static final class Polynomial {
        // a[0] = constant; a[i] = coefficient of x^i.
        private final BigInteger[] a;

        private Polynomial(BigInteger[] input) {
            Objects.requireNonNull(input, "coefficients");

            if (input.length == 0) {
                a = new BigInteger[] { ZERO };
                return;
            }

            for (BigInteger coefficient : input) {
                Objects.requireNonNull(
                        coefficient, "coefficient");
            }

            int last = input.length - 1;

            while (last > 0
                    && input[last].signum() == 0) {
                last--;
            }

            a = Arrays.copyOf(input, last + 1);
        }

        public static Polynomial of(long... coefficients) {
            Objects.requireNonNull(
                    coefficients, "coefficients");

            BigInteger[] data =
                    new BigInteger[coefficients.length];

            for (int i = 0; i < coefficients.length; i++) {
                data[i] =
                        BigInteger.valueOf(coefficients[i]);
            }

            return new Polynomial(data);
        }

        public boolean isZero() {
            return a.length == 1
                    && a[0].signum() == 0;
        }

        // Zero polynomial convention: degree -1.
        public int degree() {
            return isZero() ? -1 : a.length - 1;
        }

        public String coefficientsAscending() {
            return Arrays.toString(a);
        }

        public BigInteger evaluate(BigInteger x) {
            Objects.requireNonNull(x, "x");

            BigInteger result = ZERO;

            for (int i = a.length - 1; i >= 0; i--) {
                result = result.multiply(x).add(a[i]);
            }

            return result;
        }

        // Calculate P(x) and P'(x) together.
        public Evaluation evaluateAndDerivative(
                BigInteger x) {

            Objects.requireNonNull(x, "x");

            BigInteger value = ZERO;
            BigInteger derivative = ZERO;

            for (int i = a.length - 1; i >= 0; i--) {
                // derivative must use OLD value.
                derivative = derivative.multiply(x)
                        .add(value);

                value = value.multiply(x).add(a[i]);
            }

            return new Evaluation(value, derivative);
        }

        public Polynomial derivative() {
            if (a.length == 1) {
                return new Polynomial(
                        new BigInteger[] { ZERO });
            }

            BigInteger[] d = new BigInteger[a.length - 1];

            for (int i = 1; i < a.length; i++) {
                d[i - 1] =
                        a[i].multiply(
                                BigInteger.valueOf(i));
            }

            return new Polynomial(d);
        }

        public BigInteger evaluateModulo(
                BigInteger x,
                BigInteger modulus) {

            Objects.requireNonNull(x, "x");
            Objects.requireNonNull(modulus, "modulus");

            if (modulus.compareTo(TWO) < 0) {
                throw new IllegalArgumentException(
                        "modulus must be >= 2");
            }

            BigInteger r = x.mod(modulus);
            BigInteger result = ZERO;

            for (int i = a.length - 1; i >= 0; i--) {
                result = result.multiply(r)
                        .add(a[i]).mod(modulus);
            }

            return result;
        }

        // P(x) = (x-root)*Q(x) + remainder.
        public DivisionResult divideByXMinus(
                BigInteger root) {

            Objects.requireNonNull(root, "root");

            int n = degree();

            if (n < 1) {
                throw new IllegalArgumentException(
                        "degree must be >= 1");
            }

            BigInteger[] q = new BigInteger[n];
            q[n - 1] = a[n];

            for (int i = n - 1; i >= 1; i--) {
                q[i - 1] = a[i]
                        .add(root.multiply(q[i]));
            }

            BigInteger remainder = a[0]
                    .add(root.multiply(q[0]));

            return new DivisionResult(
                    new Polynomial(q), remainder);
        }
    }

    public static void main(String[] args) {
        // P(x) = 2x^3 - 6x^2 + 2x - 1.
        Polynomial p = Polynomial.of(-1, 2, -6, 2);

        BigInteger three = BigInteger.valueOf(3);
        BigInteger minusTwo = BigInteger.valueOf(-2);

        System.out.println(
                "P coefficients asc: "
                        + p.coefficientsAscending());
        System.out.println("P degree: " + p.degree());
        System.out.println(
                "P(3) Horner: " + p.evaluate(three));

        Evaluation both = p.evaluateAndDerivative(three);

        System.out.println(
                "P(3) paired value: " + both.value());
        System.out.println(
                "P'(3) paired derivative: "
                        + both.derivative());
        System.out.println(
                "P' coefficients asc: "
                        + p.derivative().coefficientsAscending());

        System.out.println(
                "P(0): " + p.evaluate(ZERO));
        System.out.println(
                "P(-2): " + p.evaluate(minusTwo));
        System.out.println(
                "P(-2) mod 17: "
                        + p.evaluateModulo(
                                minusTwo,
                                BigInteger.valueOf(17)));
        System.out.println(
                "P(3) mod 17: "
                        + p.evaluateModulo(
                                three,
                                BigInteger.valueOf(17)));

        DivisionResult div = p.divideByXMinus(three);

        System.out.println(
                "P / (x-3) quotient asc: "
                        + div.quotient()
                                .coefficientsAscending());
        System.out.println(
                "P / (x-3) remainder: "
                        + div.remainder());

        // R(x) = x^2 - 1.
        Polynomial r = Polynomial.of(-1, 0, 1);
        DivisionResult rDiv = r.divideByXMinus(ONE);

        System.out.println(
                "R(1): " + r.evaluate(ONE));
        System.out.println(
                "R / (x-1) quotient asc: "
                        + rDiv.quotient()
                                .coefficientsAscending());
        System.out.println(
                "R / (x-1) remainder: "
                        + rDiv.remainder());

        // F(x) = (x-2)^2.
        Polynomial f = Polynomial.of(4, -4, 1);
        Evaluation fAtTwo = f.evaluateAndDerivative(TWO);

        System.out.println(
                "F(2), F'(2): "
                        + fAtTwo.value() + ", "
                        + fAtTwo.derivative());

        Polynomial constant = Polynomial.of(7, 0, 0);
        Polynomial zero = Polynomial.of(0, 0, 0);

        System.out.println(
                "Constant coefficients asc: "
                        + constant.coefficientsAscending());
        System.out.println(
                "Constant degree: " + constant.degree());
        System.out.println(
                "Constant(100): "
                        + constant.evaluate(
                                BigInteger.valueOf(100)));
        System.out.println(
                "Zero coefficients asc: "
                        + zero.coefficientsAscending());
        System.out.println(
                "Zero degree: " + zero.degree());
        System.out.println(
                "Zero(123): "
                        + zero.evaluate(
                                BigInteger.valueOf(123)));

        BigInteger billion = new BigInteger("1000000000");
        System.out.println(
                "P(1000000000): " + p.evaluate(billion));

        boolean constantDivisionRejected = false;
        try {
            constant.divideByXMinus(ONE);
        } catch (IllegalArgumentException ex) {
            constantDivisionRejected = true;
        }
        System.out.println(
                "Constant division rejected: "
                        + constantDivisionRejected);

        boolean invalidModulusRejected = false;
        try {
            p.evaluateModulo(ONE, ONE);
        } catch (IllegalArgumentException ex) {
            invalidModulusRejected = true;
        }
        System.out.println(
                "Modulus 1 rejected: "
                        + invalidModulusRejected);
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac PolynomialHornerDemo.java
java PolynomialHornerDemo
```

**Exact expected stdout:**

```text
P coefficients asc: [-1, 2, -6, 2]
P degree: 3
P(3) Horner: 5
P(3) paired value: 5
P'(3) paired derivative: 20
P' coefficients asc: [2, -12, 6]
P(0): -1
P(-2): -45
P(-2) mod 17: 6
P(3) mod 17: 5
P / (x-3) quotient asc: [2, 0, 2]
P / (x-3) remainder: 5
R(1): 0
R / (x-1) quotient asc: [1, 1]
R / (x-1) remainder: 0
F(2), F'(2): 0, 0
Constant coefficients asc: [7]
Constant degree: 0
Constant(100): 7
Zero coefficients asc: [0]
Zero degree: -1
Zero(123): 0
P(1000000000): 1999999994000000001999999999
Constant division rejected: true
Modulus 1 rejected: true
```

### 7.1. Reading the Java Data Structure

`Polynomial.of(-1,2,-6,2)` stores `[-1,2,-6,2]` in ascending exponent order.

The constructor:

- Checks for null data.
- If the array is empty, uses the canonical representation `[0]`.
- Strips trailing zeros at **higher degrees**.
- Copies the data into a private field to prevent unintended external mutation.

Because `BigInteger` is immutable, computation methods do not alter coefficients after the object is constructed.

### 7.2. Why `evaluate` Works for the Zero Polynomial

The zero polynomial's array is normalized to `[0]`. The Horner loop processes a single coefficient:

```text
result = 0
result = result*x + 0 = 0
```

It returns 0 for any x, while `degree()` specifically uses the −1 convention.

### 7.3. Why Use Records for Results?

`Evaluation` bundles two values:

```text
value:       P(x)
derivative:  P'(x)
```

`DivisionResult` bundles:

```text
quotient:  Q(x)
remainder: R
```

Records provide auto-generated accessors (e.g., `both.value()`) and are cleaner than returning an array without meaningful field names.

### 7.4. Intentional Limitations of the Program

- The `Polynomial.of` API accepts `long` coefficients, though subsequent computations use `BigInteger`. If inputs have coefficients **larger than `long` from the outset**, provide a factory accepting `BigInteger[]` or integer strings and validate them.
- `evaluateModulo` requires `modulus≥2`. Mathematically `mod 1` reduces to 0, but the code chooses a clear contract for the exercises.
- `divideByXMinus` requires degree at least 1. Mathematically, dividing a constant polynomial by `x-r` is valid with quotient 0 and remainder equal to that constant; this is a **sample API constraint**, not a theoretical prohibition.
- Floating-point numbers are not handled because the focus is on **exact integer arithmetic**. Using `double` or `BigDecimal` requires addressing rounding and precision errors.

---

## 8. Extended Horner to Compute P(r) and P'(r)

The derivative of:

\[
P(x)=a_0+a_1x+\cdots+a_nx^n
\]

is:

\[
P'(x)=a_1+2a_2x+\cdots+na_nx^{n-1}.
\]

We could build the derivative array and run Horner's method a second time. However, **extended Horner's method** computes both in a single pass.

### 8.1. Deriving the Formula

Recall:

\[
H_i(x)=a_i+xH_{i+1}(x).
\]

Differentiate both sides:

\[
H_i'(x)=H_{i+1}(x)+xH_{i+1}'(x).
\]

At x=r, suppose we currently hold:

- `value=H_{i+1}(r)`.
- `derivative=H'_{i+1}(r)`.

When processing `a_i`:

\[
\boxed{
newDerivative=derivative\cdot r+value,
}
\]

\[
\boxed{
newValue=value\cdot r+a_i.
}
\]

**`newDerivative` must be computed using the old `value`.** Updating `value` first would cause the derivative to use `H_i` instead of `H_{i+1}`, violating the product rule.

### 8.2. Pseudocode

```text
value = 0
derivative = 0

for i from n down to 0:
    derivative = derivative*r + value
    value = value*r + a[i]

return (value,derivative)
```

### 8.3. Trace Table at r=3

Processing descending coefficients `2,-6,2,-1`:

| Coefficient | Old `value` | Old `derivative` | New `derivative` | New `value` |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 0 | 0 | 0 | 2 |
| −6 | 2 | 0 | 2 | 0 |
| 2 | 0 | 2 | 6 | 2 |
| −1 | 2 | 6 | 20 | 5 |

Hence:

\[
\boxed{P(3)=5,\qquad P'(3)=20.}
\]

Verify by direct differentiation:

\[
P'(x)=6x^2-12x+2,
\]

\[
P'(3)=54-36+2=20.
\]

At x=−2:

\[
P'(-2)=6\cdot4-12(-2)+2=\boxed{50}.
\]

### 8.4. Derivative of Constant and Zero Polynomials

The derivative of a constant and of the zero polynomial are both the zero polynomial. `derivative()` returns the `[0]` object in both cases; extended Horner returns `derivative=0`.

### 8.5. Formal Derivative Modulo m

You can differentiate integer coefficients and then reduce modulo m. However, in prime characteristic p, the factor p becomes 0, so the formal derivative can behave counterintuitively compared to real numbers. For example, `(x^p)'=p x^{p-1}\equiv0(mod p)`. Do not apply conclusions about root multiplicity from the reals to prime or composite moduli without checking assumptions.

---

## 9. Synthetic Division and the Remainder Theorem

Given a polynomial P of degree n≥1 and a number r, we have the identity:

\[
\boxed{P(x)=(x-r)Q(x)+R},
\]

where Q has degree n−1 and R is a constant.

Substituting x=r:

\[
P(r)=(r-r)Q(r)+R=R.
\]

Thus **the remainder when dividing by x-r equals P(r)**.

### 9.1. Quotient Coefficients via Horner's Scheme

Set:

\[
b_n=a_n,
\]

and successively compute:

\[
b_i=a_i+r b_{i+1}
\quad\text{for }i=n-1,\ldots,0.
\]

Then:

\[
R=b_0,
\]

\[
Q(x)=b_1+b_2x+\cdots+b_nx^{n-1}.
\]

If array `a` is ascending, `q` is also stored in ascending order:

```text
q[n-1] = a[n]
for i=n-1 down to 1:
    q[i-1] = a[i] + r*q[i]
remainder = a[0] + r*q[0]
```

### 9.2. Example: Dividing P by x−3

```text
3 |  2   -6    2   -1
  |       6    0    6
  +--------------------
     2    0    2    5
```

- Quotient: `Q(x)=2x^2+2`.
- Quotient array in ascending order: `[2,0,2]`.
- Remainder: `R=5`.

Verification:

\[
(x-3)(2x^2+2)+5
=2x^3-6x^2+2x-1=P(x).
\]

The remainder matches `P(3)=5`.

### 9.3. Factor Theorem

\[
\boxed{P(r)=0\iff(x-r)\text{ is a factor of }P(x).}
\]

Example:

\[
R(x)=x^2-1=(x-1)(x+1).
\]

`R(1)=0`, so dividing by x−1 yields remainder 0 and quotient x+1 (ascending array `[1,1]`).

### 9.4. Multiple Roots

\[
F(x)=(x-2)^2=x^2-4x+4.
\]

We have:

\[
F(2)=0,\quad F'(2)=0.
\]

Over integer/real coefficients, r=2 is a root of multiplicity 2. This can be verified by dividing twice in succession by x−2, getting remainder 0 each time.

In characteristic p, the formal derivative can vanish for polynomials like `x^p`; when inferring multiplicity, account for the characteristic of the field.

### 9.5. Why Does the API Reject Dividing Constants?

The `divideByXMinus` method requires `degree≥1` to keep the quotient array at length n. Mathematically, dividing a constant polynomial by `x-r` is valid with quotient 0 and remainder equal to that constant. Rejecting it here is merely an API design choice for a sample focusing on synthetic division of degree at least 1.

---

## 10. Horner's Method in Modular Arithmetic

Given a modulus m≥2, we want:

\[
P(r)\bmod m.
\]

Because congruence is compatible with addition and multiplication, we can take the remainder **at every step**:

```text
value = 0
r = normalize(r,m)

for i=n down to 0:
    value = normalize(value*r + a[i],m)

return value
```

### 10.1. Example: x=−2, m=17

Integer value:

\[
P(-2)=-45.
\]

Canonical representative:

\[
-45=(-3)\cdot17+6
\Longrightarrow
\boxed{P(-2)\bmod17=6}.
\]

When m=17 and r=3, `P(3)=5`, so `P(3) mod17=5`.

### 10.2. Negative Coefficients and Negative Numbers in Java

With `long`, `-45 % 17` returns a negative number rather than the canonical representative 6. One way to normalize:

```java
long rem = ((value % m) + m) % m;
```

However, when m is very close to `Long.MAX_VALUE`, `(value%m)+m` can overflow. `BigInteger.mod(m)` with positive m always returns a non-negative representative, so the code uses:

```java
value = value.multiply(reducedX)
        .add(coefficient).mod(modulus);
```

### 10.3. Prime m Is Not Required

Modular Horner uses only addition and multiplication. Moduli like 8, 12, or 17 all work. Requiring a prime modulus typically arises in problems needing **multiplicative inverses**, not in Horner evaluation.

### 10.4. The Overflow Issue

Taking `%m` after `value*x` **cannot undo a product that already overflowed** in `long`. Intermediate bounds must be checked, or safe arithmetic / `BigInteger` must be used.

### 10.5. Distinguishing Modular Output from Exact Integer Result

`P(-2)=-45` is the exact integer value; `P(-2) mod17=6` is the **canonical representative of the congruence class**. It does not mean P at x=−2 equals 6 in ordinary integer arithmetic.

---

## 11. Degree, Roots, and Composite Moduli

Over a field, a non-zero polynomial of degree n has at most n distinct roots. However, modulo a **composite number**, the coefficient ring contains **zero divisors**, so that theorem cannot be applied blindly.

Example:

\[
G(x)=x^2-1\pmod8.
\]

Residue classes:

```text
x=1: 1 - 1 = 0 mod8
x=3: 9 - 1 = 8 = 0 mod8
x=5: 25 - 1 = 24 = 0 mod8
x=7: 49 - 1 = 48 = 0 mod8
```

Thus this degree-2 polynomial has **4 roots modulo 8**.

**Horner's method still holds**, because it relies only on the distributive property of addition and multiplication. What changes are conclusions about root counts and factorization in rings with zero divisors.

---

## 12. Floating-Point Error and Numerical Stability

When using `double` instead of `BigInteger`, multiplications and additions introduce rounding. Horner's method is generally fast and has good error properties compared to many direct evaluation schemes, yet it **does not guarantee small relative error on every answer**.

Example:

\[
G(x)=(x-1)^2=x^2-2x+1.
\]

For x very close to 1, the true value is tiny. Subtracting nearly equal numbers can cause **catastrophic cancellation**.

Horner form:

\[
G(x)=(x-2)x+1
\]

saves multiplications but can still suffer from rounding; the factored representation `(x-1)(x-1)` exhibits different numerical behavior.

### 12.1. Choosing a Data Type

- **BigInteger:** exact integer results, immune to `long` overflow; cost scales with bit length.
- **long:** fast, but valid only when all intermediate values stay within range.
- **double:** approximate floating-point representation, unsuitable when exact large integer answers are required.
- **BigDecimal:** arbitrary-scale decimal with chosen precision and rounding rules; requires an explicit `MathContext`.

Do not compute in `double` and round to an integer when exact mathematical integer results are required.

### 12.2. Conditioning vs. Stability

- **Conditioning:** is the problem's true output sensitive to tiny perturbations in the input or coefficients?
- **Stability:** does the algorithm control computation rounding errors well?

Horner's method is generally a stable evaluation algorithm, but if the polynomial is ill-conditioned near the evaluation point, even a good algorithm can lose relative accuracy.

---

## 13. Sparse Evaluation Using Exponent Gaps

For:

\[
S(x)=5x^{1\,000\,000}+2x^3-7,
\]

the descending list of terms is:

```text
(1000000,5), (3,2), (0,-7)
```

We write:

\[
S(x)=(5x^{999\,997}+2)x^3-7.
\]

When terms are very sparse, binary exponentiation can be used for the exponent gaps instead of running 1,000,000 dense Horner iterations.

Pseudocode:

```text
SPARSE_HORNER(termsDescending, x):
    if terms empty:
        return 0

    (prevExp, value) = first term

    for (exp, coefficient) in remaining terms:
        gap = prevExp - exp
        value = value * POW(x,gap) + coefficient
        prevExp = exp

    value = value * POW(x,prevExp)
    return value
```

Preconditions: exponents are non-negative, sorted in descending order, and duplicate exponents have already been combined.

**Sparse is not always faster.** When many consecutive coefficients are non-zero, dense Horner is simple and avoids computing repeated separate powers.

---

## 14. Polynomial Transformations and Verification Identities

### 14.1. Derivative via Coefficient Array

For:

\[
P(x)=\sum_{i=0}^n a_ix^i,
\]

\[
P'(x)=\sum_{i=1}^n i a_i x^{i-1}.
\]

Ascending array of the derivative:

```text
[a1, 2*a2, 3*a3, ..., n*an]
```

Example:

```text
P coefficients  = [-1, 2, -6, 2]
P' coefficients = [2, -12, 6]
```

### 14.2. Addition

Two dense polynomials `A(x),B(x)` have sum coefficient at degree i equal to `a_i+b_i`, treating missing coefficients as 0. After addition, normalization may be needed if leading coefficients cancel out.

### 14.3. Multiplication

The coefficient of `x^k` in `A(x)B(x)` is:

\[
c_k=\sum_{i+j=k}a_ib_j.
\]

Naive dense multiplication takes O(nm) for degrees n,m. If you **only need the value of the product at r**, there is no need to construct the full product:

\[
(A B)(r)=A(r)B(r).
\]

Running Horner on A and B and multiplying the two results can be much cheaper than building the full product array.

### 14.4. Polynomial Composition

If `C(x)=A(B(x))`, to evaluate C(r):

1. Compute `y=B(r)`.
2. Use Horner's method to evaluate `A(y)`.

There is no need to expand the composed polynomial C(x), whose degree could be huge.

### 14.5. Verification Identities

For all r:

\[
(A+B)(r)=A(r)+B(r),
\]

\[
(A B)(r)=A(r)B(r),
\]

\[
(A(B(x)))(r)=A(B(r)).
\]

These identities help construct property-based tests when extending this into a polynomial manipulation library.

---

## 15. When Should You Use Horner's Method?

**Single dense polynomial, single point:** basic Horner is the right choice.

**Single dense polynomial, needing both P(r) and P'(r):** extended Horner.

**Checking whether r is a root:** evaluate `P(r)`. If zero, apply the factor theorem; full division is not strictly necessary.

**Needing the quotient when dividing by x−r:** synthetic division, using the same Horner pass while saving intermediate coefficients.

**Modular evaluation:** reduce modulo m at each step, ensuring no data type overflows before the modulo operation.

**Very high degree with extremely few terms:** sparse evaluation with exponent gaps can be more efficient.

**Many evaluation points:** running Horner per point takes O(kn) arithmetic operations for k points and degree n. *Multipoint evaluation* algorithms using subproduct trees and polynomial division reduce asymptotic cost when n and k are very large, though they are harder to implement and carry their own computational overhead.

---

## 16. Independent Testing

### 16.1. Non-Horner Oracle

A direct evaluation using an accumulated power variable:

```text
DIRECT_EVALUATE(a,x):
    result=0
    power=1

    for i=0..a.length-1:
        result += a[i]*power
        power *= x

    return result
```

In exact integer arithmetic, this must **match** Horner's method for any coefficient array and x. Because it computes terms in a different order, it serves as a good independent oracle.

### 16.2. Boundary and Value Tests

| Ascending coefficients | x | Value |
| --- | ---: | ---: |
| `[-1,2,-6,2]` | 3 | 5 |
| `[-1,2,-6,2]` | −2 | −45 |
| `[-1,2,-6,2]` | 0 | −1 |
| `[-1,2,-6,2]` | 1 | −3 |
| `[-1,2,-6,2]` | −1 | −11 |
| `[-1,0,1]` | 1 | 0 |
| `[-1,0,1]` | −1 | 0 |
| `[7,0,0]` | 100 | 7 |
| `[0,0,0]` | 123 | 0 |
| `[4,-4,1]` | 2 | 0 |
| `[1,0,0,1]` | 2 | 9 |
| `[0,0,1]` | −3 | 9 |

### 16.3. Testing Derivatives

Construct the derivative polynomial via `derivative()` and evaluate it independently with `evaluate(x)`. Compare the result against `evaluateAndDerivative(x).derivative()`.

Example P:

```text
P'(3)  = 20
P'(-2) = 50
P'(0)  = 2
```

### 16.4. Testing Synthetic Division

If `(Q,R)=divideByXMinus(r)`, the following must hold:

\[
P(x)=(x-r)Q(x)+R.
\]

This is an identity **in coefficients**, not just at a single point. You can reconstruct the coefficient array:

- For each `q_i` of Q, add `q_i` to the coefficient of `x^{i+1}`.
- Subtract `r q_i` from the coefficient of `x^i`.
- Add R to the constant term.

The resulting array must match normalized P. Additionally, `R==P(r)` must hold.

### 16.5. Testing Modular Evaluation

Compare:

\[
evaluateModulo(x,m)
\]

against:

\[
evaluate(x)\bmod m
\]

using `BigInteger` for `m≥2`. Both results must match and lie in `0..m−1`.

### 16.6. Randomized Test Generation

For degrees 0..8 and coefficients in −8..8:

1. Generate arrays, including ones with trailing zeros.
2. Construct `Polynomial` objects and verify normalization.
3. Choose x from −5 to 5.
4. Compare Horner against `DIRECT_EVALUATE`.
5. Compare extended Horner derivative against evaluating `derivative()` independently.
6. If `degree≥1`, divide by `x−r` and reconstruct P.
7. Verify the remainder equals `P(r)`.
8. For m from 2 to 19, verify modular Horner against the modulo of the exact integer evaluation.

This test suite easily catches reversed coefficient order, wrong derivative update order, division index errors, and negative remainders.

---

## 17. Common Pitfalls

1. **Confusing ascending and descending order**, causing the program to evaluate a different polynomial.
2. **Removing intermediate zero coefficients**, shifting higher exponents down erroneously.
3. **Failing to normalize high-degree trailing zeros** before computing the degree.
4. **Not defining the zero polynomial's degree clearly**, leading to inconsistent empty-array handling.
5. **Initializing `result` to `a[0]` and looping backward**, repeatedly adding the constant term.
6. **Scanning an ascending array left-to-right in Horner's method**, traversing in the wrong direction.
7. **Skipping the multiplication by x when a coefficient is 0**, losing a degree level.
8. **Forgetting to add the coefficient at each step**, computing only accumulated powers.
9. **Using `int`/`long` when results can overflow**, failing silently.
10. **Assuming a final modulo fixes an earlier product overflow**, which is false.
11. **Calling `BigInteger.mod` with non-positive m**, violating the method contract.
12. **Confusing the exact integer `P(r)` with the modular representative `P(r) mod m`**.
13. **Updating `derivative` using the new `value`**, violating the extended Horner recurrence.
14. **Shifting the derivative array by the wrong index**, e.g., `i a_i` must sit at index `i−1`.
15. **Including the remainder in the quotient array**, giving the quotient the wrong degree.
16. **Confusing division by `x−r` with `x+r`**, getting the sign wrong in synthetic division.
17. **Dividing a constant polynomial without checking the API contract**, risking empty quotient arrays and negative indexing.
18. **Not verifying `R=P(r)`** after synthetic division.
19. **Assuming `P(r)=0` implies r is a simple root**, when it may be a multiple root.
20. **Applying "degree n has at most n roots" to composite moduli**, which fails in general.
21. **Claiming Horner is always exact with `double`**, ignoring rounding error.
22. **Claiming Horner is the only O(n) algorithm**, forgetting running-power evaluation.
23. **Confusing O(n) arithmetic steps with O(n) bit-level runtime on `BigInteger`**.
24. **Storing an extremely sparse polynomial as a huge dense array** without considering memory limits.
25. **Forgetting to merge terms with identical exponents in sparse form**, producing wrong coefficients.
26. **Exposing the internal coefficient array for mutation**, breaking degree and data invariants.
27. **Skipping tests at `x=0,1,−1`**, missing trivial oracles.
28. **Skipping zero/constant polynomial tests**, leaving empty-branch bugs undetected.
29. **Failing to verify the quotient via polynomial reconstruction**, missing synthetic division bugs.
30. **Confusing evaluating at r with finding all roots of `P(x)=0`**.

---

## 18. Self-Check Exercises

### Exercise 1 — Coefficients and Degree
Given `A(x)=4x^5-3x^2+7`. Write its ascending coefficient array and degree.

### Exercise 2 — Two Representation Orders
Which polynomial does the ascending array `[-1,2,-6,2]` represent? What is its corresponding descending array?

### Exercise 3 — Normalization
What do `[7,0,0]` and `[0,0,0]` become after normalization? What are their degrees under the Java contract?

### Exercise 4 — Horner's Method
Compute `P(3)` for `P(x)=2x^3-6x^2+2x-1` using Horner's method.

### Exercise 5 — Nested Form
Write `T(x)=3x^4-2x^3+5x-7` in nested Horner form, including zero-coefficient terms.

### Exercise 6 — Evaluation at x=0
Why is `P(0)` always `a0`? What is its value for the example polynomial P?

### Exercise 7 — Evaluation at x=1
Compute `P(1)` by summing the coefficients.

### Exercise 8 — Evaluation at x=−1
Compute `P(-1)` using the alternating sum of coefficients.

### Exercise 9 — Intermediate Zeros
Why can't `[-1,0,1]` be shortened to `[-1,1]` in dense representation?

### Exercise 10 — Operation Count
For degree n, how many multiplications and additions does Horner initialized from `a_n` perform?

### Exercise 11 — Oracle
Write an evaluation method using a `power` variable initialized to 1 instead of Horner's nested form.

### Exercise 12 — Negative Input
Compute `P(-2)`.

### Exercise 13 — Large Values
Why doesn't `P(10^9)` fit in a `long`? What is the exact result in the lesson?

### Exercise 14 — Derivative
Find `P'(x)` and compute `P'(3)`.

### Exercise 15 — Extended Horner
Write the update rules for `value` and `derivative`, and explain why `oldValue` must be used.

### Exercise 16 — Derivative at a Negative Point
Compute `P'(-2)`.

### Exercise 17 — Synthetic Division
Divide P by `x−3`, giving the quotient and remainder.

### Exercise 18 — Remainder Theorem
Prove that the remainder upon dividing by `x−r` is `P(r)`.

### Exercise 19 — Factor Theorem
Given `R(x)=x²−1`, find the quotient when dividing by `x−1`.

### Exercise 20 — Multiple Roots
Given `F(x)=x²−4x+4`, compute `F(2)` and `F'(2)` and interpret the result.

### Exercise 21 — Modulo
Compute `P(-2) mod 17`.

### Exercise 22 — Composite Modulus
Does modular Horner require the modulus m to be prime?

### Exercise 23 — Sparse Representation
For `5x^{1000000}+2x^3-7`, should you store it as dense or sparse?

### Exercise 24 — Rounding Error
Is Horner using `double` guaranteed to be exact for all polynomials?

### Exercise 25 — Multipoint Evaluation
Suppose you need to evaluate a degree-n polynomial at k points. How many operations does running Horner independently at each point take?

### Exercise 26 — Reconstructing the Polynomial
State how to verify the quotient and remainder using `(x-r)Q+R`.

### Exercise 27 — Modulo 8
Explain why `x²−1` has four roots (1, 3, 5, 7) modulo 8.

### Exercise 28 — Java Arithmetic Types
Compare `long`, `BigInteger`, and `double` when a problem requires very large **exact integer** results.

### Suggested Answers

1. `[7,0,-3,0,0,4]`, degree 5.
2. `2x³−6x²+2x−1`, descending array `[2,-6,2,-1]`.
3. `[7]` of degree 0; `[0]` of degree −1 by convention.
4. `((2·3−6)·3+2)·3−1=5`.
5. `((((3x−2)x+0)x+5)x−7)`.
6. All terms with positive powers of x vanish; `P(0)=−1`.
7. `2−6+2−1=−3`.
8. `−2−6−2−1=−11`.
9. `[-1,0,1]` represents `x²−1`, whereas `[-1,1]` represents `x−1`.
10. n multiplications and n additions after initializing from `a_n`.
11. `power=1,result=0`; for i from 0 to n, add `a_i*power` then set `power*=x`.
12. −45.
13. `1999999994000000001999999999`, which exceeds `Long.MAX_VALUE`.
14. `P'(x)=6x²−12x+2`, so `P'(3)=20`.
15. `derivative=derivative*r+oldValue`; `value=oldValue*r+a_i`; reversing the order produces the wrong derivative.
16. 50.
17. Quotient `2x²+2`, remainder 5.
18. In `P(x)=(x-r)Q(x)+R`, substituting `x=r` gives `P(r)=R`.
19. `R(x)=(x-1)(x+1)`, so the quotient is `x+1` and the remainder is 0.
20. `F(2)=0` and `F'(2)=0`, indicating a root of multiplicity 2 over integer coefficients.
21. `−45 mod 17 = 6`.
22. No; addition and multiplication are valid modulo any positive m.
23. Sparse, because there are only three non-zero coefficients and the degree is huge.
24. No; `double` has rounding error and can lose precision through cancellation.
25. O(kn) arithmetic operations.
26. Reconstruct `P=(x-r)Q+R` coefficient-by-coefficient and check `R=P(r)`.
27. For odd x in {1,3,5,7}, `x²−1` is divisible by 8; composite moduli have zero divisors, so the degree bound on root counts does not apply directly.
28. `BigInteger` is the choice for large exact integers; `long` is valid only when all intermediate values avoid overflow; `double` is only approximate.

---

## Key Takeaways

**Horner's method evaluates a polynomial through nested multiplication and addition.** Given an ascending coefficient array `[a0,a1,...,an]`, iterate from the highest-degree coefficient down to `a0`:

```text
result = 0
for i from n downTo 0:
    result = result*x + a[i]
```

The method uses **O(n) arithmetic operations** and **O(1) auxiliary space**. Extended Horner maintains two variables simultaneously:

```text
derivative = derivative*x + OLD_value
value      = value*x + coefficient
```

to compute both `P(x)` and `P'(x)`. Synthetic division by `x-r` produces the remainder **P(r)** and recovers the quotient from intermediate values. For modular evaluation modulo m, take the remainder at every Horner step; for large integers, guard against overflow. Always verify the **coefficient order convention**, normalize trailing high-degree zeros, distinguish dense from sparse representations, and validate against an independent oracle.
