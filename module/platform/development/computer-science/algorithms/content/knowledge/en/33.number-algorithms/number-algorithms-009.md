# Polynomial Interpolation and Error Estimation

## Objectives

In **Numerical Algorithms**, **polynomial interpolation** constructs a polynomial matching known values at **interpolation nodes**. However, matching data points **does not automatically guarantee** accurate predictions between nodes or when extrapolating. Therefore, interpolation must be studied alongside **error estimation**.

Given n+1 pairs:

\[
(x_0,y_0),\ldots,(x_n,y_n)
\]

with **pairwise distinct** `x_i`, there exists a unique polynomial `P_n` of degree **at most n** such that:

\[
\boxed{P_n(x_i)=y_i,\quad i=0,\ldots,n.}
\]

If data values are generated from a true function f, i.e., `y_i=f(x_i)`, the interpolation error at x is:

\[
\boxed{R_n(x)=f(x)-P_n(x).}
\]

This lesson explains:

- Existence/uniqueness theorem, role of nodes, and the Vandermonde system.
- **Lagrange**, **Newton with divided differences**, and **barycentric Lagrange**.
- O(n²) preprocessing, O(n) per query via Newton Horner or barycentric.
- Error formula via the **(n+1)-th derivative**, applicability conditions, and `f(x)=\sin x` example.
- **Approximation error**, **data noise**, and **floating-point error**.
- **Lebesgue function** and noise amplification factor.
- **Runge phenomenon**, uniform nodes, **Chebyshev** nodes, splines, and regression.
- Standalone **Java 17+** program with independent cross-checked stdout.
- Testing, common pitfalls, and exercises with answers.

---

## 1. Problem Statement and Opening Example

Suppose we have data:

| x | y |
| ---: | ---: |
| −1 | 0 |
| 0 | 1 |
| 2 | 9 |

The polynomial:

\[
P(x)=(x+1)^2=x^2+2x+1
\]

matches all three points:

\[
P(-1)=0,\quad P(0)=1,\quad P(2)=9.
\]

Because there are three distinct nodes, the interpolating polynomial of **degree ≤2** is unique. It happens to have actual degree 2.

If the three points are `(0,1),(1,3),(2,5)`, the unique interpolating polynomial is `P(x)=2x+1`, actual degree **1**. Thus “n+1 nodes ⇒ polynomial of degree at most n”, **not always exact degree n**.

### 1.1. Exact Interpolation vs. Noisy Data

If `y_i=f(x_i)`, data is treated as **exact** samples of function f.

If sensors return:

\[
\tilde y_i=f(x_i)+\eta_i,
\]

with `\eta_i` being measurement error, the interpolating polynomial built from that data satisfies:

\[
\tilde P_n(x_i)=\tilde y_i,
\]

not necessarily `\tilde P_n(x_i)=f(x_i)`.

This explains why a polynomial that **perfectly fits measurements** can still deviate from the true underlying phenomenon.

### 1.2. Distinguishing Interpolation, Regression, and Extrapolation

**Interpolation:** forces the polynomial to pass through every `(x_i,y_i)` pair.

**Regression:** picks model parameters to minimize a loss function (such as squared error) and may **not** pass through every point.

**Extrapolation:** evaluates the polynomial at x **outside the interval** from the smallest to largest node. Extrapolation can be unreliable even when interpolation nodes are matched exactly.

---

## 2. Existence and Uniqueness Theorem

**Theorem:** Given n+1 pairwise distinct nodes x_i and arbitrary values y_i. There exists a unique real polynomial P of degree ≤n such that `P(x_i)=y_i`.

### 2.1. Proof of Uniqueness

Suppose P,Q are two polynomials of degree ≤n satisfying all conditions. Set:

\[
S(x)=P(x)-Q(x).
\]

Since:

\[
S(x_i)=P(x_i)-Q(x_i)=0,
\]

S has n+1 distinct roots. Yet a nonzero polynomial of degree ≤n can have at most n distinct roots over the reals. Therefore S≡0, implying P=Q.

### 2.2. Proof of Existence

The Lagrange formula in Section 3 constructs a polynomial of degree ≤n passing through all nodes; hence it proves existence. Combined with uniqueness, we get the theorem.

### 2.3. When x_i Values Duplicate

Data:

```text
(1,2)
(1,5)
```

is contradictory, as no single-valued function can take two distinct values at x=1 simultaneously.

Even when two records duplicate both x and y, the constraint is **redundant**; it adds no independent condition for uniqueness when counting nodes.

Divided-difference and barycentric formulas contain denominators `x_i-x_j`. If x_i=x_j, division by 0 occurs. The sample lesson adopts the contract of **rejecting all duplicate nodes**, rather than silently merging or doing Hermite interpolation (a different problem needing derivative data).

### 2.4. Relationship with Vandermonde

Write:

\[
P_n(x)=a_0+a_1x+\cdots+a_nx^n.
\]

Substituting x_i yields a linear system with matrix:

\[
V=
\begin{bmatrix}
1&x_0&\cdots&x_0^n\\
1&x_1&\cdots&x_1^n\\
\vdots&\vdots&\ddots&\vdots\\
1&x_n&\cdots&x_n^n
\end{bmatrix}.
\]

Determinant:

\[
\boxed{\det V=\prod_{0\le i<j\le n}(x_j-x_i).}
\]

If nodes are distinct, the determinant is nonzero so the system uniquely determines the polynomial's coefficients.

However, **solving the Vandermonde system directly in double** can be unstable when x_i are poorly distributed or degree is high. Mathematical uniqueness does not guarantee every numerical algorithm produces reliable results.

---

## 3. Lagrange Interpolation

For each node i, define the basis polynomial:

\[
\boxed{
L_i(x)=
\prod_{\substack{0\le j\le n\\j\ne i}}
\frac{x-x_j}{x_i-x_j}.
}
\]

Since nodes are distinct, denominators are always nonzero.

**Node property:**

\[
L_i(x_k)=
\begin{cases}
1&k=i,\\
0&k\ne i.
\end{cases}
\]

Interpolating polynomial:

\[
\boxed{P_n(x)=\sum_{i=0}^{n}y_iL_i(x).}
\]

### 3.1. Proof of Formula

At x=x_k, every L_i with i≠k vanishes, leaving only L_k(x_k)=1. Therefore:

\[
P_n(x_k)=\sum_i y_iL_i(x_k)=y_k.
\]

Each L_i has degree ≤n, so P_n also has degree ≤n. This both constructs the interpolant and proves existence.

### 3.2. Three-Node Example

With `x=[-1,0,2]`:

\[
L_0(x)=\frac{x(x-2)}{3},
\]

\[
L_1(x)=-\frac{(x+1)(x-2)}{2},
\]

\[
L_2(x)=\frac{x(x+1)}{6}.
\]

With `y=[0,1,9]`:

\[
P_2(x)=0L_0(x)+1L_1(x)+9L_2(x)
=(x+1)^2.
\]

At x=0.5:

\[
\boxed{P_2(0.5)=2.25}.
\]

At x=3:

\[
\boxed{P_2(3)=16}.
\]

Although x=3 lies outside [−1,2], this example remains exact because the underlying function itself is a polynomial of degree ≤2. **Do not generalize this to extrapolating other functions**.

### 3.3. Sum of Basis Polynomials

Because the constant polynomial 1 is interpolated exactly, we have the identity:

\[
\boxed{\sum_{i=0}^{n}L_i(x)=1.}
\]

This will be used to evaluate measurement noise amplification.

### 3.4. Complexity

At a single query x, computing n+1 basis polynomials L_i, each with n factors, takes **O(n²)** arithmetic operations directly.

It is easy to prove and useful as an oracle, but if many queries share the same nodes, preprocessing enables faster evaluation.

---

## 4. Newton Interpolation with Divided Differences

The Newton polynomial has the form:

\[
\boxed{
P_n(x)=c_0+c_1(x-x_0)+
c_2(x-x_0)(x-x_1)
+\cdots+
c_n\prod_{j=0}^{n-1}(x-x_j).
}
\]

The coefficients c_k are **divided differences**.

### 4.1. Definition

Order 0:

\[
f[x_i]=y_i.
\]

Higher orders:

\[
\boxed{
f[x_i,\ldots,x_{i+k}]
=
\frac{
f[x_{i+1},\ldots,x_{i+k}]
-
f[x_i,\ldots,x_{i+k-1}]
}{
x_{i+k}-x_i
}.
}
\]

Coefficients:

\[
c_k=f[x_0,\ldots,x_k].
\]

### 4.2. Hand-Calculation Example

With:

```text
x = [-1,0,2]
y = [ 0,1,9]
```

First-order differences:

\[
f[-1,0]=\frac{1-0}{0-(-1)}=1,
\]

\[
f[0,2]=\frac{9-1}{2-0}=4.
\]

Second-order difference:

\[
f[-1,0,2]=\frac{4-1}{2-(-1)}=1.
\]

Hence:

\[
\boxed{c=[0,1,1].}
\]

And:

\[
P(x)=0+1(x+1)+1(x+1)x=(x+1)^2.
\]

### 4.3. In-Place Update

Pseudocode (m=n+1 nodes):

```text
DIVIDED_DIFFERENCES(x,y):
    c = copy(y)
    m = length(x)

    for order = 1..m-1:
        for i = m-1 downTo order:
            c[i] =
                (c[i]-c[i-1]) /
                (x[i]-x[i-order])

    return c
```

**Must loop i descending** within each order. Going left-to-right would overwrite c[i−1] so it is no longer the previous order's difference.

### 4.4. Horner in the Newton Basis

Once c is computed, evaluate at z without computing all products from scratch:

```text
NEWTON_HORNER(x,c,z):
    value=c[m-1]

    for i=m-2 downTo 0:
        value = value*(z-x[i]) + c[i]

    return value
```

At z=0.5:

```text
value=1
value=1*(0.5-0)+1=1.5
value=1.5*(0.5-(-1))+0=2.25
```

This is nested Horner on factors `(z-x_i)`, **not** treating c[i] as coefficients of monomials `x^i`.

### 4.5. Complexity

- Divided-difference preprocessing: **O(m²)**.
- Storing m coefficients: **O(m)**.
- Each Newton Horner evaluation: **O(m)**.
- q evaluations after preprocessing: **O(m²+qm)**.

Newton form is also convenient when appending a new node to the end of the node list, as old coefficients remain valid and one new divided-difference coefficient can be computed. One cannot simply append a new y without computing the new coefficient.

---

## 5. Barycentric Lagrange Formula

Set:

\[
\boxed{
w_i=\frac1{\prod_{j\ne i}(x_i-x_j)}.
}
\]

For z **distinct from all nodes**, the interpolated value is:

\[
\boxed{
P_n(z)=
\frac{\displaystyle\sum_i\frac{w_i y_i}{z-x_i}}
{\displaystyle\sum_i\frac{w_i}{z-x_i}}.
}
\]

If z=x_k, return immediately:

\[
\boxed{P_n(x_k)=y_k}.
\]

Never evaluate the ratio above when z coincides with a node, as that divides by 0.

### 5.1. Deriving the Formula

Set:

\[
\omega(z)=\prod_{j=0}^{n}(z-x_j).
\]

For z not at a node:

\[
L_i(z)=\omega(z)\frac{w_i}{z-x_i}.
\]

From `\sum_iL_i(z)=1`:

\[
\omega(z)\sum_i\frac{w_i}{z-x_i}=1.
\]

Substituting into `P_n(z)=\sum_i y_iL_i(z)` yields the barycentric formula.

### 5.2. Example Weights

With `x=[-1,0,2]`:

\[
w_0=\frac13,\quad
w_1=-\frac12,\quad
w_2=\frac16.
\]

Barycentric returns `P(0.5)=2.25`, matching Lagrange and Newton.

### 5.3. Cost

With m nodes:

- Computing w_i via naive products: **O(m²)**.
- One query after preprocessing: **O(m)**.
- Storing m weights: **O(m)**.
- q queries: **O(m²+qm)**.

Because numerator and denominator scale together if all w_i are multiplied by the same c≠0, one can **simultaneously rescale weights** without altering the mathematical value. However, if overflow/underflow already occurred **while computing weights**, later rescaling cannot recover lost information.

### 5.4. Stability Notes

The barycentric form is often helpful for evaluating interpolation in floating-point arithmetic, yet **not unconditionally exact**:

- Weight computation can lose accuracy if nodes are very close together.
- Very high degree can cause weights to overflow/underflow.
- Numerator and denominator can suffer cancellation during extrapolation.
- Queries very close to a node can be sensitive.
- Weights depend only on x_i, so changing y_i does not require recomputing weights, though that does not mean measurement errors are eliminated.

Do not use an arbitrary near-equality threshold to snap queries near x_i to x_i: doing so alters the queried value.

---

## 6. Interpolation Error and Remainder

Suppose `y_i=f(x_i)` are exact values and f has continuous derivatives up to order n+1 on an interval containing the nodes and query point x.

Then there exists `\xi` in the interval spanning the nodes and x such that:

\[
\boxed{
f(x)-P_n(x)=
\frac{f^{(n+1)}(\xi)}{(n+1)!}
\prod_{i=0}^{n}(x-x_i).
}
\]

If x equals a node, error is 0. If x differs from all nodes, the formula is proven via Rolle's theorem.

### 6.1. Proof Sketch

Set:

\[
\omega(t)=\prod_{i=0}^{n}(t-x_i)
\]

and for x not equal to any node:

\[
K=\frac{f(x)-P_n(x)}{\omega(x)}.
\]

Consider:

\[
g(t)=f(t)-P_n(t)-K\omega(t).
\]

g has n+2 roots: the n+1 nodes and x. By Rolle's theorem applied n+1 times, there exists `\xi` where:

\[
g^{(n+1)}(\xi)=0.
\]

Since `P_n^{(n+1)}=0` and `\omega^{(n+1)}=(n+1)!`:

\[
0=f^{(n+1)}(\xi)-K(n+1)!.
\]

Hence:

\[
K=\frac{f^{(n+1)}(\xi)}{(n+1)!}.
\]

Substituting back the definition of K yields the remainder formula.

### 6.2. Error Bound

If:

\[
|f^{(n+1)}(t)|\le M
\]

on the interval considered, then:

\[
\boxed{
|f(x)-P_n(x)|
\le
\frac{M}{(n+1)!}
\prod_{i=0}^{n}|x-x_i|.
}
\]

The bound depends on **smoothness of f**, **node placement**, and **query position**. One must not conclude that increasing n always reduces error, because higher derivatives and the product of distances also change.

### 6.3. Bound Covers Ideal Interpolation Error Only

The formula assumes:

- Node values equal exact f(x_i).
- Computations use exact arithmetic.
- f possesses derivatives of the required order.
- Bound M holds across the interval containing all nodes and x.

If y_i has noise or double arithmetic is used, additional error sources must be accounted for.

---

## 7. Example Checking the Bound with f(x)=sin(x)

Take three nodes:

\[
x_0=0,\quad x_1=1,\quad x_2=2,
\]

\[
y_i=\sin(x_i).
\]

Evaluate at x=0.5:

\[
P_2(0.5)\approx0.5174410603.
\]

True function:

\[
\sin(0.5)\approx0.4794255386.
\]

Absolute error:

\[
\boxed{|P_2(0.5)-\sin(0.5)|
\approx0.0380155216.}
\]

### 7.1. Derivative Bound

Since n=2:

\[
f'(x)=\cos x,
\quad f''(x)=-\sin x,
\quad f'''(x)=-\cos x.
\]

On [0,2]:

\[
|f'''(x)|\le1.
\]

Pick M=1. Distance product:

\[
|(0.5-0)(0.5-1)(0.5-2)|
=|0.5(-0.5)(-1.5)|
=0.375.
\]

Hence:

\[
|R_2(0.5)|
\le\frac{1}{3!}\cdot0.375
=\boxed{0.0625}.
\]

Comparison:

\[
\boxed{0.038016\le0.062500}.
\]

**An upper bound is not the actual error.** It is a proven limit for data/functions satisfying the conditions.

### 7.2. At Nodes and Outside the Interval

At x=0,1,2, ideal polynomial interpolation matches sin exactly.

If extrapolating at x=10, **never apply a bound M certified only on [0,2]**. The error theorem requires an interval containing both x=10 and the nodes. Even when smoothness holds, the product `\prod|x-x_i|` can blow up under far extrapolation.

---

## 8. Three Types of Error and Their Differences

### 8.1. Approximation Error

Even when data is exact:

\[
E_{\text{interp}}(x)=f(x)-P_n(x)
\]

can be nonzero between nodes. The (n+1)-th derivative helps bound it under suitable conditions.

### 8.2. Data Error

If we observe:

\[
\tilde y_i=f(x_i)+\eta_i,
\]

then interpolant `\tilde P_n` passes through the noisy data. The change `\tilde P_n-P_n` is governed by Lagrange basis polynomials and the Lebesgue function.

### 8.3. Rounding Error

In `double`:

- Decimal numbers may not be represented exactly.
- Small difference denominators amplify errors.
- Adding/subtracting nearly equal numbers can lose significant digits.
- Weights can underflow/overflow.
- Mathematically equivalent formulas can produce outputs differing by a few bits.

### 8.4. Conditioning and Numerical Stability

**Conditioning** is the inherent sensitivity of the problem: how much does the output change for a tiny change in input data?

**Numerical stability** is a property of the computation method: does the algorithm limit amplification of rounding errors?

Even a stable algorithm can struggle to produce accurate results if the problem is **ill-conditioned**, especially with poor node placement and high degree.

---

## 9. Lebesgue Function and Data Noise

From Lagrange:

\[
P_n(x)=\sum_{i=0}^{n}y_iL_i(x).
\]

If each value is perturbed by `\eta_i`:

\[
\tilde P_n(x)-P_n(x)
=\sum_{i=0}^{n}\eta_iL_i(x).
\]

If `|\eta_i|\le\varepsilon` then:

\[
|\tilde P_n(x)-P_n(x)|
\le\varepsilon\sum_i|L_i(x)|.
\]

Define the **Lebesgue function**:

\[
\boxed{\lambda_n(x)=\sum_{i=0}^{n}|L_i(x)|.}
\]

Bound:

\[
\boxed{|\tilde P_n(x)-P_n(x)|
\le\varepsilon\lambda_n(x).}
\]

### 9.1. Properties

Since `\sum_i L_i(x)=1`:

\[
\lambda_n(x)\ge
\left|\sum_iL_i(x)\right|=1.
\]

At node x_k, `L_k(x_k)=1` and all other L_i are 0, so `\lambda_n(x_k)=1`.

The **Lebesgue constant** on [a,b]:

\[
\Lambda_n=\max_{x\in[a,b]}\lambda_n(x)
\]

measures the noise amplification bound in the uniform norm over the interval.

### 9.2. Example with Nodes 0,1,2 at x=0.5

Basis values:

\[
L_0(0.5)=0.375,
\]

\[
L_1(0.5)=0.75,
\]

\[
L_2(0.5)=-0.125.
\]

Sum:

\[
0.375+0.75-0.125=1.
\]

Lebesgue function:

\[
\boxed{\lambda_2(0.5)=1.25}.
\]

If every measurement has absolute noise ≤0.01, the noise-induced error at x=0.5 is bounded by:

\[
0.01\cdot1.25=\boxed{0.0125}.
\]

### 9.3. Perturbing a Single Measurement

If only y_1 at node x_1=1 is increased by 0.01 while the other two stay fixed:

\[
\tilde P(0.5)-P(0.5)
=0.01L_1(0.5)
=\boxed{0.0075}.
\]

The Java program uses this exact example for its printed output.

### 9.4. Combining Noise and Interpolation Bounds

With noisy data:

\[
f(x)-\tilde P_n(x)
=[f(x)-P_n(x)]+[P_n(x)-\tilde P_n(x)].
\]

Hence:

\[
|f(x)-\tilde P_n(x)|
\le|f(x)-P_n(x)|
+\varepsilon\lambda_n(x).
\]

Given bound M:

\[
\boxed{
|f(x)-\tilde P_n(x)|
\le
\frac{M}{(n+1)!}\prod_i|x-x_i|
+
\varepsilon\lambda_n(x).
}
\]

**Note:** the bound above does not automatically include double rounding errors in the program.

### 9.5. Connection to Best Approximation

Let `E_n(f)` be the smallest uniform error when approximating continuous f by polynomials of degree ≤n on [a,b]. With nodes inside the interval:

\[
\|f-P_n\|_\infty
\le(1+\Lambda_n)E_n(f).
\]

Thus a node set with a large Lebesgue constant can yield poor interpolation even when a degree-n polynomial approximating f well exists.

---

## 10. Runge Phenomenon and Chebyshev Nodes

Consider the function:

\[
\boxed{f(x)=\frac1{1+25x^2},\quad x\in[-1,1].}
\]

This function is smooth. Yet interpolating it with a high-degree polynomial through many **equally spaced nodes** can cause violent oscillations near the interval endpoints and growing error.

This is the **Runge phenomenon**.

### 10.1. Why Does Increasing Degree Not Guarantee Better Quality?

Interpolation only forces matching f at the nodes. It does not constrain error between nodes. With poor nodes:

- Lagrange basis polynomials become huge.
- The Lebesgue function can grow rapidly.
- Data noise and roundoff get amplified.
- The polynomial can oscillate wildly near boundaries.

There is no general theorem stating “adding more equally spaced nodes always decreases error across the whole interval”.

### 10.2. Chebyshev Root Nodes

With m=n+1 nodes in [a,b]:

\[
\boxed{
x_k=\frac{a+b}{2}
+\frac{b-a}{2}
\cos\left(\frac{(2k+1)\pi}{2m}\right),
\quad k=0,\ldots,m-1.
}
\]

These nodes cluster more densely near the endpoints, typically giving much better global polynomial interpolation than uniform nodes at high degrees.

Chebyshev nodes are a **sampling-location choice**, not a replacement for Lagrange/Newton/barycentric formulas.

### 10.3. Quantitative Example

Using the Runge function, **11 nodes** (polynomial degree ≤10), evaluated over a 2001-point grid:

\[
z_j=-1+\frac{2j}{2000},\quad j=0,\ldots,2000.
\]

Approximate results:

| Nodes | Max absolute error **on grid** |
| --- | ---: |
| 11 uniform nodes | **1.915643** |
| 11 Chebyshev nodes | **0.109153** |

These numbers are **maxima on a finite grid**, not a proven exact supremum on the continuous interval. Do not infer Chebyshev is always superior for every configuration and function.

### 10.4. When Nodes Cannot Be Chosen

Measurement data often arrives at fixed x_i. In that case, one can:

- Use **low-degree local** interpolation.
- Use piecewise **splines**.
- Use **regression** if data is noisy.
- Normalize the x scale.
- Use higher-precision arithmetic if roundoff is the main issue.

Increasing arithmetic precision **does not change the mathematical conditioning** of a poor node set.

---

## 11. Java 17+: Complete Program

The standalone code below:

- Checks distinct nodes, equal y count, and finite data.
- Clones input arrays to prevent accidental external mutation.
- Computes Newton divided differences and barycentric weights.
- Provides `newtonHorner`, `lagrangeDirect`, and `barycentric`.
- Provides `lebesgue` at any query point.
- Demonstrates exact polynomial fit, sin and derivative bound, single-sample noise, and Runge with two node sets.
- Formats printed output to 6 decimal places using `Locale.ROOT`.
- Handles n=1 and invalid data.

File **`PolynomialInterpolationErrorDemo.java`**:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;

public final class PolynomialInterpolationErrorDemo {

    public static final class Interpolant {
        private final double[] x;
        private final double[] y;
        private final double[] coefficients;
        private final double[] weights;

        public Interpolant(double[] nodes, double[] values) {
            Objects.requireNonNull(nodes, "nodes");
            Objects.requireNonNull(values, "values");

            if (nodes.length == 0
                    || nodes.length != values.length) {
                throw new IllegalArgumentException(
                        "Need equally many nonempty nodes and values");
            }

            x = nodes.clone();
            y = values.clone();

            for (int i = 0; i < x.length; i++) {
                if (!Double.isFinite(x[i])
                        || !Double.isFinite(y[i])) {
                    throw new IllegalArgumentException(
                            "All nodes and values must be finite");
                }
            }

            for (int i = 0; i < x.length; i++) {
                for (int j = i + 1; j < x.length; j++) {
                    if (x[i] == x[j]) {
                        throw new IllegalArgumentException(
                                "Duplicate x coordinates");
                    }
                }
            }

            int n = x.length;

            // Newton divided differences: O(n^2).
            coefficients = y.clone();

            for (int order = 1; order < n; order++) {
                for (int i = n - 1; i >= order; i--) {
                    coefficients[i] =
                            (coefficients[i]
                             - coefficients[i - 1])
                            / (x[i] - x[i - order]);
                }
            }

            // Barycentric weights: O(n^2).
            weights = new double[n];

            for (int i = 0; i < n; i++) {
                double w = 1.0;

                for (int j = 0; j < n; j++) {
                    if (i != j) {
                        w /= (x[i] - x[j]);
                    }
                }

                weights[i] = w;
            }
        }

        public double[] newtonCoefficients() {
            return coefficients.clone();
        }

        private static void checkQuery(double z) {
            if (!Double.isFinite(z)) {
                throw new IllegalArgumentException(
                        "Query must be finite");
            }
        }

        public double newtonHorner(double z) {
            checkQuery(z);

            int n = x.length;
            double result = coefficients[n - 1];

            for (int i = n - 2; i >= 0; i--) {
                result = result * (z - x[i])
                        + coefficients[i];
            }

            return result;
        }

        public double barycentric(double z) {
            checkQuery(z);

            for (int i = 0; i < x.length; i++) {
                if (z == x[i]) {
                    return y[i];
                }
            }

            double numerator = 0.0;
            double denominator = 0.0;

            for (int i = 0; i < x.length; i++) {
                double term = weights[i] / (z - x[i]);
                numerator += term * y[i];
                denominator += term;
            }

            return numerator / denominator;
        }

        public double lagrangeDirect(double z) {
            checkQuery(z);

            for (int i = 0; i < x.length; i++) {
                if (z == x[i]) {
                    return y[i];
                }
            }

            double result = 0.0;

            for (int i = 0; i < x.length; i++) {
                double basis = 1.0;

                for (int j = 0; j < x.length; j++) {
                    if (i != j) {
                        basis *= (z - x[j]) / (x[i] - x[j]);
                    }
                }

                result += y[i] * basis;
            }

            return result;
        }

        public double lebesgue(double z) {
            checkQuery(z);

            for (int i = 0; i < x.length; i++) {
                if (z == x[i]) {
                    return 1.0;
                }
            }

            double sum = 0.0;

            for (int i = 0; i < x.length; i++) {
                double basis = 1.0;

                for (int j = 0; j < x.length; j++) {
                    if (i != j) {
                        basis *= (z - x[j]) / (x[i] - x[j]);
                    }
                }

                sum += Math.abs(basis);
            }

            return sum;
        }
    }

    private static double runge(double z) {
        return 1.0 / (1.0 + 25.0 * z * z);
    }

    private static double maxRungeError(Interpolant model) {
        double maximum = 0.0;

        // Grid of 2001 points in [-1,1].
        for (int i = 0; i <= 2000; i++) {
            double z = -1.0 + 2.0 * i / 2000.0;
            double error =
                    Math.abs(model.barycentric(z) - runge(z));
            maximum = Math.max(maximum, error);
        }

        return maximum;
    }

    public static void main(String[] args) {
        Interpolant polynomial = new Interpolant(
                new double[] {-1.0, 0.0, 2.0},
                new double[] { 0.0, 1.0, 9.0});

        System.out.println(
                "Newton coefficients: "
                + Arrays.toString(
                        polynomial.newtonCoefficients()));

        System.out.printf(
                Locale.ROOT,
                "P(0.5) Newton: %.6f%n",
                polynomial.newtonHorner(0.5));

        System.out.printf(
                Locale.ROOT,
                "P(0.5) Lagrange: %.6f%n",
                polynomial.lagrangeDirect(0.5));

        System.out.printf(
                Locale.ROOT,
                "P(0.5) barycentric: %.6f%n",
                polynomial.barycentric(0.5));

        System.out.printf(
                Locale.ROOT,
                "P(0) node: %.6f%n",
                polynomial.barycentric(0.0));

        System.out.printf(
                Locale.ROOT,
                "P(3) extrapolated: %.6f%n",
                polynomial.newtonHorner(3.0));

        double[] sx = {0.0, 1.0, 2.0};
        double[] sy = {
                Math.sin(0.0),
                Math.sin(1.0),
                Math.sin(2.0)
        };

        Interpolant sinus = new Interpolant(sx, sy);
        double query = 0.5;
        double predicted = sinus.barycentric(query);
        double actual = Math.sin(query);

        double theoreticalBound =
                Math.abs(
                        (query - sx[0])
                        * (query - sx[1])
                        * (query - sx[2])) / 6.0;

        System.out.printf(
                Locale.ROOT,
                "sin(0.5) interpolated: %.6f%n",
                predicted);

        System.out.printf(
                Locale.ROOT,
                "sin(0.5) true: %.6f%n",
                actual);

        System.out.printf(
                Locale.ROOT,
                "sin absolute error: %.6f%n",
                Math.abs(predicted - actual));

        System.out.printf(
                Locale.ROOT,
                "sin error upper bound: %.6f%n",
                theoreticalBound);

        System.out.printf(
                Locale.ROOT,
                "Lebesgue at 0.5: %.6f%n",
                sinus.lebesgue(query));

        double[] noisy = sy.clone();
        noisy[1] += 0.01;

        Interpolant perturbed = new Interpolant(sx, noisy);

        System.out.printf(
                Locale.ROOT,
                "Perturb middle y by 0.01 effect: %.6f%n",
                perturbed.barycentric(query) - predicted);

        int count = 11;
        double[] uniformX = new double[count];
        double[] chebyshevX = new double[count];
        double[] uniformY = new double[count];
        double[] chebyshevY = new double[count];

        for (int i = 0; i < count; i++) {
            uniformX[i] = -1.0 + 2.0 * i / (count - 1);
            chebyshevX[i] = Math.cos(
                    (2.0 * i + 1.0)
                    * Math.PI / (2.0 * count));

            uniformY[i] = runge(uniformX[i]);
            chebyshevY[i] = runge(chebyshevX[i]);
        }

        Interpolant uniform =
                new Interpolant(uniformX, uniformY);
        Interpolant chebyshev =
                new Interpolant(chebyshevX, chebyshevY);

        System.out.printf(
                Locale.ROOT,
                "Runge uniform grid max error: %.6f%n",
                maxRungeError(uniform));

        System.out.printf(
                Locale.ROOT,
                "Runge Chebyshev grid max error: %.6f%n",
                maxRungeError(chebyshev));

        Interpolant constant = new Interpolant(
                new double[] {2.0},
                new double[] {5.0});

        System.out.printf(
                Locale.ROOT,
                "One node constant: %.6f%n",
                constant.newtonHorner(100.0));

        boolean duplicateRejected = false;
        try {
            new Interpolant(
                    new double[] {0.0, 1.0, 0.0},
                    new double[] {1.0, 2.0, 3.0});
        } catch (IllegalArgumentException ex) {
            duplicateRejected = true;
        }
        System.out.println(
                "Duplicate nodes rejected: " + duplicateRejected);

        boolean invalidNumberRejected = false;
        try {
            new Interpolant(
                    new double[] {0.0, Double.NaN},
                    new double[] {1.0, 2.0});
        } catch (IllegalArgumentException ex) {
            invalidNumberRejected = true;
        }
        System.out.println(
                "Nonfinite input rejected: " + invalidNumberRejected);

        boolean invalidQueryRejected = false;
        try {
            polynomial.barycentric(
                    Double.POSITIVE_INFINITY);
        } catch (IllegalArgumentException ex) {
            invalidQueryRejected = true;
        }
        System.out.println(
                "Nonfinite query rejected: " + invalidQueryRejected);

        boolean emptyRejected = false;
        try {
            new Interpolant(
                    new double[] {},
                    new double[] {});
        } catch (IllegalArgumentException ex) {
            emptyRejected = true;
        }
        System.out.println(
                "Empty data rejected: " + emptyRejected);
    }
}
```

### 11.1. Compile and Run

With JDK 17 or later:

```bash
javac PolynomialInterpolationErrorDemo.java
java PolynomialInterpolationErrorDemo
```

**Expected stdout:**

```text
Newton coefficients: [0.0, 1.0, 1.0]
P(0.5) Newton: 2.250000
P(0.5) Lagrange: 2.250000
P(0.5) barycentric: 2.250000
P(0) node: 1.000000
P(3) extrapolated: 16.000000
sin(0.5) interpolated: 0.517441
sin(0.5) true: 0.479426
sin absolute error: 0.038016
sin error upper bound: 0.062500
Lebesgue at 0.5: 1.250000
Perturb middle y by 0.01 effect: 0.007500
Runge uniform grid max error: 1.915643
Runge Chebyshev grid max error: 0.109153
One node constant: 5.000000
Duplicate nodes rejected: true
Nonfinite input rejected: true
Nonfinite query rejected: true
Empty data rejected: true
```

### 11.2. Design Explanation

**Interpolant:** holds node, y-value, Newton coefficient, and barycentric weight arrays as `private final`. Constructor **clones** inputs so data cannot be mutated externally.

**Newton divided differences:** initializes `coefficients=y.clone()`, loops order from 1 to n−1, then i from n−1 down to order to prevent overwriting needed terms.

**Newton Horner:** after preprocessing, runs a single O(n) loop at query z, using `z-x[i]` and coefficient c.

**Barycentric:** if z equals node x_i, returns y_i; otherwise computes both sums of the formula.

**Direct Lagrange:** multiplies basis factors on each query; slower, yet easy to cross-check against.

**Lebesgue:** sums absolute values of basis L_i; returns 1 at any node.

### 11.3. Data Rules

- Null x/y array → `NullPointerException`.
- Empty arrays or mismatched lengths → `IllegalArgumentException`.
- Duplicate x nodes → `IllegalArgumentException`.
- NaN/Infinity in x/y or query → `IllegalArgumentException`.
- Single node is valid, giving a constant polynomial.
- `-0.0==+0.0` in Java, so they are treated as duplicate nodes mathematically.

### 11.4. Limitations

This is teaching code using `double`, not an arbitrary-precision interpolator. With many nodes or closely spaced nodes, weights can underflow/overflow and divided differences can become unstable. Normalization, better node placement, piecewise splitting, or specialized algorithms are needed.

Floating-point outputs are formatted to six decimal places. Mathematically equivalent interpolation methods may differ in the last bits of double.

---

## 12. Empirical Error Evaluation

### 12.1. Absolute Error

When true f is known:

\[
\boxed{E_{\mathrm{abs}}(x)=|P_n(x)-f(x)|.}
\]

It carries the same units as f and remains meaningful even when f(x)=0.

### 12.2. Relative Error

When `f(x)\ne0`:

\[
\boxed{E_{\mathrm{rel}}(x)=|P_n(x)-f(x)|/|f(x)|.}
\]

If f is near 0, relative error can be huge even when absolute error is small; do not rely solely on relative error in all cases.

### 12.3. Maximum Over a Test Grid

At points z_j not necessarily equal to nodes, measure:

\[
\max_j|P_n(z_j)-f(z_j)|.
\]

A denser grid helps reveal oscillations, yet **a maximum on a finite grid is not automatically a proven continuous supremum**.

### 12.4. Do Not Evaluate Only on Training Nodes

Ideal interpolation satisfies:

\[
P_n(x_i)=y_i.
\]

Hence error at the data nodes is 0 by design. That **does not** prove good accuracy between nodes.

Hold out independent check points or use derivative bounds, noise estimates, and modeling arguments.

### 12.5. When the True Function Is Unknown

With sensor data, f may be unknown at new positions. In that case:

- Measure additional check points.
- Use a validation set excluded from building the interpolant.
- Check consistency with physical models.
- Estimate sensor noise level.
- Consider splines/regression if the goal is prediction.

Never call error at the interpolation nodes “prediction accuracy”.

---

## 13. Choosing Global Interpolation, Splines, or Regression?

### 13.1. Global Interpolation

A single polynomial passing through all points, clean in theory with Lagrange/Newton formulas. However, very high degrees with many equally spaced nodes can oscillate wildly (Runge).

### 13.2. Spline Interpolation

**Cubic splines** use degree-3 polynomials on each subinterval between nodes, joined with appropriate smoothness conditions (typically up to second derivatives). They generally control oscillation far better than a single very high-degree global polynomial over wide intervals.

### 13.3. Regression

When data contains noise and the goal is estimating a trend, **least squares / regularization** avoids passing through every point, reducing overfitting and improving generalization. This is a different problem from exact interpolation.

### 13.4. Far Extrapolation

If a query lies far outside the node interval, interpolation formulas still return numbers without reliability guarantees. Use a model reflecting the phenomenon's true structure, or evaluate sensitivity and extension bounds before drawing conclusions.

---

## 14. Comparison of Formulations and Cost

| Criterion | Direct Lagrange | Newton | Barycentric |
| --- | --- | --- | --- |
| Form | `\sum y_iL_i(x)` | Products `(x-x_j)` with coeffs c | Ratio of two weighted sums |
| Preprocessing | Optional | O(n²) | O(n²) via basic formula |
| Per query | O(n²) | O(n) | O(n) |
| Stored data | x,y | x,y,c | x,y,w |
| Adding one node | Basis changes | Can append new coefficient | Must update weights |
| Risks | Products and cancellation | Divided diffs sensitive to close nodes | Weights and sums sensitive |
| Query at node | Matches by definition | Matches mathematically | Needs explicit check in code |

n is max degree, corresponding to n+1 nodes; substituting m=n+1 leaves big-O orders unchanged.

---

## 15. Common Mistakes

1. **Not checking for duplicate nodes**, causing division by 0.
2. **Counting n nodes as degree ≤n** instead of n+1 nodes for degree n.
3. **Claiming a unique function passes through the data** instead of a unique polynomial of degree ≤n.
4. **Assuming Vandermonde solved in double is always stable**.
5. **Mistaking y_i for Newton coefficients**, skipping divided differences.
6. **Updating divided differences left-to-right**, overwriting coefficients.
7. **Using the wrong denominator `x_i-x_{i-k}`**.
8. **Evaluating Newton as monomial coefficients of x^i**, wrong.
9. **Not checking z at a node in barycentric**, dividing by 0.
10. **Thinking barycentric weights cannot overflow/underflow**.
11. **Silently merging nearby nodes with an arbitrary tolerance**, altering the problem.
12. **Not checking for NaN/Infinity** in data.
13. **Using zero training error as proof of good prediction**.
14. **Applying derivative remainder bounds when f lacks smoothness**.
15. **Using a bound M from an interval not containing the extrapolated point**.
16. **Confusing an upper bound with actual error**.
17. **Ignoring data noise**, especially from measurements.
18. **Ignoring double rounding error**.
19. **Ignoring the Lebesgue function** when data is noisy.
20. **Using relative error when f=0**, undefined division.
21. **Treating grid max as a proven continuous maximum**.
22. **Assuming increasing degree with uniform nodes always helps**, forgetting Runge.
23. **Assuming Chebyshev is always better for every function and node layout**.
24. **Far extrapolating without checking the model**, risking huge errors.
25. **High-degree interpolation on noisy data**, prone to overfitting.
26. **Not testing the single-node case**, missing constant polynomials.
27. **Not testing empty or mismatched-length arrays**, causing cryptic errors.
28. **Permuting x without permuting corresponding y**, scrambling data.
29. **Demanding bit-for-bit equality across three double methods**, overly strict against rounding.
30. **Failing to test against a known planted polynomial**, missing a valuable oracle.
31. **Confusing interpolation with least squares**, two distinct contracts.
32. **Failing to distinguish conditioning and numerical stability**, misdiagnosing root causes.

---

## 16. Independent Testing

### 16.1. Checking at Nodes

In exact arithmetic:

\[
P_n(x_i)=y_i.
\]

Barycentric in code returns y_i directly if query matches a node. For Newton/double, tiny differences can arise from roundoff; use a reasonable tolerance rather than bit-for-bit equality.

### 16.2. Known Underlying Polynomial

Use `f(x)=(x+1)^2`, nodes −1,0,2, y=0,1,9.

Check:

```text
P(0.5)=2.25
P(3)=16
```

Since f has degree ≤2, mathematical interpolation error is 0 at **every x**, not just the nodes.

### 16.3. Cross-Checking Three Representations

At query points z distinct from nodes, compare:

```text
newtonHorner(z)
lagrangeDirect(z)
barycentric(z)
```

Pick distinct, well-spaced nodes and moderate degrees, comparing within floating-point tolerance. This catches many formula and update-order bugs.

### 16.4. Basis Functions

`L_i(x_j)=\delta_{ij}` and:

\[
\sum_iL_i(z)\approx1.
\]

With nodes 0,1,2, at z=0.5:

```text
L0=0.375
L1=0.750
L2=-0.125
sum=1
lambda=1.25
```

### 16.5. Perturbing One Node

Change y_1 to y_1+0.01:

\[
\tilde P(0.5)-P(0.5)=0.0075.
\]

If all data has noise ≤0.01, the Lebesgue bound is 0.0125 at z=0.5.

### 16.6. Sin and Theoretical Bound

With f=sin, nodes 0,1,2, query 0.5:

```text
P(0.5)           ~ 0.5174410603
sin(0.5)         ~ 0.4794255386
absolute error   ~ 0.0380155216
theoretical bound = 0.0625
```

Verify actual error is below the bound 0.0625.

### 16.7. Runge and Nodes

With 11 nodes, 2001-point grid: max grid error for uniform nodes is ~1.915643, Chebyshev ~0.109153. This illustrates how high degree and node distribution strongly affect inter-node quality.

### 16.8. Boundary Inputs

Test:

- 0 nodes.
- Single node.
- x/y mismatched lengths.
- Duplicate x (including +0.0 and −0.0).
- x or y equal to NaN, Infinity.
- Query equal to NaN, Infinity.
- Very close nodes, many nodes, far extrapolation to observe sensitivity.

### 16.9. Randomized Testing

1. Generate m distinct nodes, small m (1..8).
2. Pick a polynomial f of degree ≤m−1 with small coefficients.
3. Generate y_i=f(x_i).
4. Build all three interpolants.
5. Compare at random points against f(z).
6. Simultaneously permute pairs (x_i,y_i), verify mathematical results do not change.
7. Shift one y_i by `\eta`, verify change matches `\eta L_i(z)`.
8. Use double-appropriate tolerances, not demanding infinite real-number exactness.

---

## 17. Self-Check Exercises

### Exercise 1
State the condition for a unique polynomial of degree ≤n passing through n+1 data pairs.

### Exercise 2
Why do duplicate x nodes with different y values make the problem unsolvable?

### Exercise 3
Prove uniqueness using the difference of two polynomials.

### Exercise 4
Three points `(0,1),(1,3),(2,5)` give an interpolating polynomial of what actual degree?

### Exercise 5
Write the Lagrange basis formula L_i(x).

### Exercise 6
Why does L_i(x_j) equal 1 when i=j and 0 when i≠j?

### Exercise 7
With `(-1,0),(0,1),(2,9)`, find P(x).

### Exercise 8
Compute P(0.5) and P(3) for the example above.

### Exercise 9
Define first-order and second-order divided differences.

### Exercise 10
Find the Newton coefficients for the three-node example.

### Exercise 11
Write Horner pseudocode for Newton form.

### Exercise 12
Why must i loop from right to left when updating divided differences?

### Exercise 13
Write barycentric weights w_i and the barycentric formula when z differs from all nodes.

### Exercise 14
When a query equals a node, what must barycentric return?

### Exercise 15
Compare per-query cost of direct Lagrange, Newton, and barycentric.

### Exercise 16
Write the remainder formula f(x)-P_n(x).

### Exercise 17
To use the derivative bound, what property must f have and on which interval?

### Exercise 18
Compute the sin error bound with nodes 0,1,2 at x=0.5.

### Exercise 19
Distinguish interpolation error from data noise error.

### Exercise 20
Define the Lebesgue function and noise amplification bound.

### Exercise 21
With nodes 0,1,2 at x=0.5, compute each L_i and λ.

### Exercise 22
If only y at node 1 increases by 0.01, by how much does the interpolated value at 0.5 change?

### Exercise 23
Explain the Runge phenomenon.

### Exercise 24
Write the formula for n+1 Chebyshev root nodes on [a,b].

### Exercise 25
Is the maximum error across 2001 points a proven maximum on the continuous interval?

### Exercise 26
Why must a bound M on [0,2] not be used arbitrarily at x=10?

### Exercise 27
When data is noisy, why can regression be more suitable than interpolation?

### Exercise 28
What advantage do cubic splines have for long datasets?

### Exercise 29
Distinguish conditioning and stability.

### Exercise 30
List at least four ways to test a Newton/barycentric implementation.

### Answers

1. n+1 nodes with pairwise distinct x-coordinates; unique polynomial of degree ≤n.
2. A single-valued function cannot take two different y values at the same x.
3. Difference P−Q has n+1 roots yet degree ≤n, so it is the zero polynomial.
4. Degree 1, `P(x)=2x+1`.
5. `L_i(x)=\prod_{j\ne i}(x-x_j)/(x_i-x_j)`.
6. At another node there is a zero factor; at its own node every factor equals 1.
7. `P(x)=(x+1)^2=x²+2x+1`.
8. `P(0.5)=2.25`, `P(3)=16`.
9. `f[x_i,x_j]=(y_j-y_i)/(x_j-x_i)`; second order is the difference of two first-order differences divided by the span of the outer nodes.
10. `c=[0,1,1]`.
11. `v=c[n]`, for i=n−1..0: `v=v(z-x_i)+c_i`.
12. So c[i−1] has not yet been overwritten within the same order.
13. `w_i=1/\prod_{j\ne i}(x_i-x_j)`; `P=(\sum w_i y_i/(z-x_i))/(\sum w_i/(z-x_i))`.
14. Return y_i, avoiding division by 0.
15. Direct Lagrange O(n²); Newton and barycentric O(n) per query after O(n²) preprocessing.
16. `f(x)-P_n(x)=f^{(n+1)}(\xi)\prod_i(x-x_i)/(n+1)!`.
17. f must have continuous derivatives up to order n+1 on an interval containing x and all nodes.
18. `|(0.5)(-0.5)(-1.5)|/6=0.0625`.
19. Interpolation error exists even when y_i are exact; noise is perturbation of input values.
20. `\lambda_n(x)=\sum|L_i(x)|`; `|\tilde P-P|\le\varepsilon\lambda_n(x)`.
21. `L0=0.375,L1=0.75,L2=-0.125,\lambda=1.25`.
22. `0.01\cdot0.75=0.0075`.
23. With uniform nodes and high degree, the polynomial can oscillate widely near boundaries even when f is smooth.
24. `x_k=(a+b)/2+((b-a)/2)\cos((2k+1)\pi/(2(n+1)))`.
25. No, that is only the maximum over a finite grid.
26. The theorem's interval must contain both x=10 and the nodes.
27. Regression does not force fitting all noise and can generalize better.
28. Splines use low-degree polynomials pieced together per interval, typically avoiding global oscillations.
29. Conditioning is problem sensitivity; stability is numerical algorithm robustness.
30. Check at nodes; planted polynomial; compare three methods; noise perturbation; sin bound; Runge; NaN/duplicate nodes; extrapolation.

---

## Key Takeaways

Given n+1 distinct nodes, **there exists a unique interpolating polynomial of degree ≤n**.

Three representations:

1. **Lagrange:** `P_n(x)=\sum_i y_iL_i(x)`.
2. **Newton:** divided-difference coefficients, evaluated via Horner.
3. **Barycentric:** weights w_i, O(n) per query after preprocessing.

Interpolation error for exact samples of sufficiently smooth f:

\[
\boxed{
|f(x)-P_n(x)|
\le
\frac{M}{(n+1)!}
\prod_i|x-x_i|.
}
\]

If y_i values are perturbed by at most ε:

\[
\boxed{
|\tilde P_n(x)-P_n(x)|
\le
\varepsilon\lambda_n(x).
}
\]

**Do not confuse** approximation error bounds with noise or roundoff errors. Matching all nodes does not guarantee small error between nodes or when extrapolating. At high degrees, consider **Runge** and **Chebyshev** node placement; for long/noisy data, consider **splines** or **regression** and evaluate on independent data.
