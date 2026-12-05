# Interpolation and function approximation

## 1. From discrete data points to a function

In numerical computation, we often know the value of a quantity only at a finite set of discrete points. For example, a sensor records temperature every minute, a system logs latency at certain load levels, or a program has only a precomputed lookup table of function values. When we need to estimate the value at an unmeasured input, we must construct a function from the known data.

Two fundamental approaches are **interpolation** and **function approximation**:

- **Interpolation** constructs a function that passes through the given data points exactly. Between points, the interpolating function provides estimated values.
- **Function approximation** finds a function that captures the data trend according to an error criterion. The approximating function usually does not pass through all points, especially when the data contains noise.

The choice of method depends on the meaning of the data. If the values at the nodes are considered exact, interpolation may be appropriate. If the data comes from measurements with error, forcing a function through every point can make the model chase noise; in that case, approximation, such as least squares, is usually more reasonable.

## 2. The interpolation problem

### 2.1. Node data

Suppose we know \(n+1\) data pairs:

\[
(x_0,y_0),(x_1,y_1),\ldots,(x_n,y_n),
\]

where the nodes \(x_0,x_1,\ldots,x_n\) are pairwise distinct. We want to find a polynomial \(p_n(x)\) of degree at most \(n\) such that

\[
\boxed{p_n(x_i)=y_i,\qquad i=0,1,\ldots,n.}
\]

The polynomial \(p_n\) is called the interpolating polynomial passing through the data nodes.

### 2.2. Existence and uniqueness theorem

For \(n+1\) distinct nodes and arbitrary values \(y_i\), there always exists a unique polynomial of degree at most \(n\) satisfying the interpolation conditions.

Uniqueness is important: if two polynomials of degree at most \(n\) pass through the same \(n+1\) nodes, their difference has at least \(n+1\) distinct roots. A nonzero polynomial of degree at most \(n\) cannot have more than \(n\) distinct roots. Therefore, the difference must be the zero polynomial, meaning the two polynomials coincide.

The condition that the nodes be distinct is essential. If two nodes have the same abscissa yet are assigned two different values, no single-valued function exists passing through both points.

### 2.3. Interpolation does not mean knowing the underlying function exactly

The interpolating polynomial matches the values at the nodes exactly, but that does not guarantee it coincides with the function that generated the data everywhere else. Accuracy between nodes depends on the smoothness of the original function, node selection, polynomial degree, and data error.

This is the difference between satisfying data-matching conditions and accurately describing the behavior of the function.

## 3. Lagrange interpolation formula

### 3.1. Lagrange basis polynomials

Given distinct nodes \(x_0,\ldots,x_n\), define the \(i\)-th basis polynomial:

\[
\boxed{
L_i(x)=\prod_{\substack{j=0\\j\ne i}}^n
\frac{x-x_j}{x_i-x_j}.
}
\]

The basis polynomials satisfy the property:

\[
L_i(x_j)=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
\]

At node \(x_i\), every factor equals 1 so \(L_i(x_i)=1\). At another node \(x_j\), the numerator contains the factor \(x_j-x_j=0\), so \(L_i(x_j)=0\).

### 3.2. Lagrange formula

The Lagrange interpolating polynomial is:

\[
\boxed{
p_n(x)=\sum_{i=0}^{n}y_iL_i(x).
}
\]

At \(x=x_k\), only \(L_k(x_k)=1\), while all other basis polynomials are 0. Hence \(p_n(x_k)=y_k\), holding for every node.

This formula clearly shows how to build the polynomial from data. However, if a new node is added, rewriting all the basis polynomials can be costly.

### 3.3. Example of computing a Lagrange polynomial

Given three points:

\[
(0,1),\qquad(1,3),\qquad(2,2).
\]

We have three basis polynomials:

\[
L_0(x)=\frac{(x-1)(x-2)}{(0-1)(0-2)}
=\frac{(x-1)(x-2)}2,
\]

\[
L_1(x)=\frac{x(x-2)}{(1-0)(1-2)}
=-x(x-2),
\]

\[
L_2(x)=\frac{x(x-1)}{(2-0)(2-1)}
=\frac{x(x-1)}2.
\]

Substituting \(y_0=1,y_1=3,y_2=2\):

\[
\begin{aligned}
p_2(x)
&=L_0(x)+3L_1(x)+2L_2(x)\\
&=\frac{(x-1)(x-2)}2-3x(x-2)+x(x-1)\\
&=\boxed{-\frac32x^2+\frac72x+1}.
\end{aligned}
\]

Verification:

\[
p_2(0)=1,\qquad p_2(1)=3,\qquad p_2(2)=2.
\]

If an estimate at \(x=1.5\) is needed:

\[
p_2(1.5)
=-\frac32(1.5)^2+\frac72(1.5)+1
=2.875.
\]

This value is the result of the interpolation model, not a direct measurement.

### 3.4. Advantages and disadvantages

Advantages of the Lagrange formula:

- Direct expression, easy to understand and prove.
- No need to solve a system of equations to find polynomial coefficients.
- Suitable when presenting the interpolation formula from a fixed set of nodes.

Limitations:

- If a node is added or changed, the basis polynomials must be updated.
- Expanding the polynomial into monomial coefficients can introduce rounding error.
- With many nodes or poorly distributed nodes, high-degree polynomials can oscillate strongly.

In numerical programs, the barycentric form of Lagrange interpolation is usually preferred to evaluate polynomials more stably and efficiently than expanding and evaluating individual coefficients.

## 4. Newton interpolation formula

### 4.1. Newton form

The interpolating polynomial can also be written in the form:

\[
\boxed{
\begin{aligned}
p_n(x)=\;&f[x_0]
+f[x_0,x_1](x-x_0)\\
&+f[x_0,x_1,x_2](x-x_0)(x-x_1)\\
&+\cdots\\
&+f[x_0,\ldots,x_n]\prod_{j=0}^{n-1}(x-x_j).
\end{aligned}
}
\]

The quantities \(f[x_0,\ldots,x_k]\) are called **divided differences**. Here \(f[x_i]=y_i\).

### 4.2. Definition of divided differences

Divided differences are computed recursively:

\[
f[x_i,x_{i+1}]
=\frac{f[x_{i+1}]-f[x_i]}{x_{i+1}-x_i},
\]

and in general:

\[
\boxed{
f[x_i,\ldots,x_{i+k}]
=\frac{
f[x_{i+1},\ldots,x_{i+k}]
-f[x_i,\ldots,x_{i+k-1}]
}{x_{i+k}-x_i}.
}
\]

The nodes must be distinct so that the denominator is nonzero.

### 4.3. Divided difference table example

With data:

\[
(0,1),\qquad(1,3),\qquad(2,2),
\]

we have:

\[
f[x_0]=1,\quad f[x_1]=3,\quad f[x_2]=2.
\]

First-order divided differences:

\[
f[x_0,x_1]=\frac{3-1}{1-0}=2,
\]

\[
f[x_1,x_2]=\frac{2-3}{2-1}=-1.
\]

Second-order divided difference:

\[
f[x_0,x_1,x_2]
=\frac{-1-2}{2-0}=-\frac32.
\]

The table takes the form:

| Node \(x_i\) | \(f[x_i]\) | 1st-order difference | 2nd-order difference |
|---:|---:|---:|---:|
| 0 | 1 | 2 | \(-3/2\) |
| 1 | 3 | -1 | |
| 2 | 2 | | |

Newton polynomial:

\[
\begin{aligned}
p_2(x)
&=1+2(x-0)-\frac32(x-0)(x-1)\\
&=\boxed{-\frac32x^2+\frac72x+1}.
\end{aligned}
\]

This is precisely the Lagrange polynomial found in the previous section. The two formulas are simply two representations of the same unique interpolating polynomial.

### 4.4. Advantages of the Newton form

The Newton form is convenient when adding new nodes. If we already have \(p_n(x)\) for \(n+1\) nodes and add node \(x_{n+1}\), we only need to add one term:

\[
p_{n+1}(x)=p_n(x)
+f[x_0,\ldots,x_{n+1}]
\prod_{j=0}^{n}(x-x_j).
\]

Previous coefficients are preserved. This is useful when data is added sequentially.

When nodes are equally spaced, divided differences can be related to finite differences. When nodes are unequally spaced, the divided difference formula still applies directly.

### 4.5. Evaluating the Newton polynomial in nested form

It is not necessary to expand the Newton polynomial into a sum of powers. It can be evaluated in nested form:

\[
\begin{aligned}
p_n(x)=f[x_0]+(x-x_0)\big(&f[x_0,x_1]\\
+(x-x_1)(&f[x_0,x_1,x_2]+\cdots)\big).
\end{aligned}
\]

Nested form reduces the number of operations and avoids forming large monomial coefficients. When implementing, it can be evaluated from the divided difference coefficients in reverse order, similar to Horner's method for evaluating polynomials.

## 5. Polynomial interpolation error

### 5.1. Remainder formula

Interpolation matches values exactly at the nodes, but usually has error between nodes. If \(f\) has continuous derivatives up to order \(n+1\) on an interval containing the nodes and the evaluation point \(x\), the interpolation remainder has the form:

\[
\boxed{
f(x)-p_n(x)
=\frac{f^{(n+1)}(\xi)}{(n+1)!}
\prod_{i=0}^{n}(x-x_i),
}
\]

for some point \(\xi\) in the interval containing the nodes and \(x\).

If

\[
|f^{(n+1)}(t)|\le M
\]

on the interval under consideration, we have the bound:

\[
\boxed{
|f(x)-p_n(x)|
\le\frac{M}{(n+1)!}
\left|\prod_{i=0}^{n}(x-x_i)\right|.
}
\]

The formula shows that error depends on two factors:

1. The variation of the function, reflected by the \((n+1)\)-th derivative.
2. The positions of the nodes relative to the interpolation point, reflected by the product \(\prod_i(x-x_i)\).

Increasing the number of nodes does not automatically reduce error at every point. Node placement and the behavior of the function are also very important.

### 5.2. Zero error at the nodes

If \(x=x_i\) is an interpolation node, the product \(\prod_j(x-x_j)\) equals 0. Hence:

\[
f(x_i)-p_n(x_i)=0.
\]

This reflects the exact interpolation condition at the given data.

### 5.3. Error bound example

Consider linear interpolation \(n=1\) for \(f(x)=e^x\) on \([0,1]\), using two nodes \(x_0=0,x_1=1\). We have:

\[
f''(x)=e^x\le e\quad\text{on }[0,1].
\]

For \(x\in[0,1]\), the error satisfies:

\[
|f(x)-p_1(x)|
\le\frac e2|x(x-1)|.
\]

Since \(|x(x-1)|\le1/4\) on this interval:

\[
|f(x)-p_1(x)|\le\frac e8.
\]

This is a guaranteed bound, usually larger than the actual error. It indicates that the error does not exceed a certain level under the stated assumptions.

## 6. Choosing interpolation nodes

### 6.1. Equally spaced nodes

A simple choice on \([a,b]\) is equally spaced nodes:

\[
x_i=a+i\frac{b-a}{n},\qquad i=0,\ldots,n.
\]

Advantages include ease of tabulating data and convenience for finite differences and repeated computations.

However, high-degree polynomial interpolation with equally spaced nodes can oscillate strongly near the endpoints of the interval. This phenomenon is often illustrated by the Runge function:

\[
f(x)=\frac{1}{1+25x^2},\qquad x\in[-1,1].
\]

As the degree of the interpolating polynomial increases with equally spaced nodes, error near the boundaries can grow instead of shrinking.

### 6.2. Chebyshev nodes

A popular choice to reduce oscillation is Chebyshev nodes. On the interval \([-1,1]\), one can choose the roots of the Chebyshev polynomial:

\[
\boxed{
x_k=\cos\left(\frac{(2k+1)\pi}{2(n+1)}\right),
\quad k=0,\ldots,n.
}
\]

The nodes cluster more densely near both ends of the interval, where interpolating polynomials tend to oscillate. On an interval \([a,b]\), map the nodes from \([-1,1]\) via:

\[
t_k=\frac{a+b}{2}+\frac{b-a}{2}x_k.
\]

Chebyshev nodes do not make every interpolation problem completely exact, but usually improve the behavior of polynomial interpolation compared to equally spaced nodes as degree increases.

### 6.3. When should a single high-degree polynomial not be used?

If the data has many nodes, or the function varies locally or has different curvature across regions, a single high-degree polynomial may not be a good choice. We can use piecewise interpolation with low-degree polynomials, especially splines.

## 7. Piecewise interpolation and splines

### 7.1. Piecewise linear interpolation

Given two consecutive nodes \((x_i,y_i)\) and \((x_{i+1},y_{i+1})\), linear interpolation uses a straight line segment:

\[
\boxed{
p_i(x)=y_i+
\frac{y_{i+1}-y_i}{x_{i+1}-x_i}(x-x_i).
}
\]

Joining line segments on each subinterval \([x_i,x_{i+1}]\) forms a continuous function passing through all nodes.

Advantages:

- Easy to compute and implement.
- No high-degree oscillations between nodes.
- Adding a data point affects only nearby segments.

A limitation is that the derivative is usually discontinuous at the nodes, so the graph can have sharp corners.

### 7.2. Linear interpolation error

If \(f\) has a continuous second derivative on an interval \([x_i,x_{i+1}]\), with subinterval length \(h=x_{i+1}-x_i\), and

\[
|f''(x)|\le M,
\]

then the linear interpolation error satisfies:

\[
\boxed{
|f(x)-p_i(x)|\le\frac{M h^2}{8},
\quad x\in[x_i,x_{i+1}].
}
\]

When halving the length of each subinterval, the error bound decreases quadratically with the length, provided the bound \(M\) remains unchanged.

### 7.3. Cubic splines

A **cubic spline** is a function built from polynomials of degree at most 3 on each interval between two nodes. The spline is joined so that the function and its first and second derivatives are continuous at interior nodes:

\[
S_i(x_i)=S_{i-1}(x_i),
\]

\[
S_i'(x_i)=S_{i-1}'(x_i),
\]

\[
S_i''(x_i)=S_{i-1}''(x_i).
\]

As a result, the curve is usually smoother than linear interpolation and avoids some oscillations of global high-degree polynomials.

### 7.4. Spline boundary conditions

Continuity conditions at interior nodes are not enough to uniquely determine the spline. Boundary conditions must be added. For a **natural cubic spline**, we set:

\[
S''(x_0)=0,\qquad S''(x_n)=0.
\]

Another choice is a clamped spline, which specifies the derivative at both endpoints:

\[
S'(x_0)=m_0,\qquad S'(x_n)=m_n.
\]

Boundary conditions should be chosen according to the nature of the data or problem requirements. The natural spline is not always the most appropriate choice.

## 8. Function approximation by least squares

### 8.1. Why is approximation needed?

When data has measurement noise, requiring a polynomial to pass through every point can cause the model to follow random fluctuations. Instead, we choose a function with a simple structure and minimize the total error at the data points.

Given points \((x_i,y_i)\), \(i=1,\ldots,m\), and a model:

\[
\hat f(x)=\sum_{j=0}^{p}c_j\phi_j(x),
\]

where \(\phi_j\) are basis functions and \(c_j\) are coefficients to find. The least squares method chooses coefficients to minimize:

\[
\boxed{
J(c_0,\ldots,c_p)
=\sum_{i=1}^{m}
\left(y_i-\sum_{j=0}^{p}c_j\phi_j(x_i)\right)^2.
}
\]

Unlike interpolation, individual errors are not required to be 0.

### 8.2. Linear approximation

With a straight-line model:

\[
\hat f(x)=a+bx,
\]

we choose \(a,b\) to minimize:

\[
J(a,b)=\sum_{i=1}^{m}(y_i-a-bx_i)^2.
\]

If the \(x_i\) are not all identical, the least squares solution can be written:

\[
b=\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2},
\qquad
a=\bar y-b\bar x,
\]

where \(\bar x\) and \(\bar y\) are the sample means of the coordinates and observed values.

### 8.3. Linear regression example

Given three data points:

\[
(0,1),\qquad(1,2),\qquad(2,2).
\]

We have:

\[
\bar x=1,\qquad \bar y=\frac53.
\]

Slope:

\[
\begin{aligned}
b
&=\frac{(-1)(-2/3)+0(1/3)+(1)(1/3)}
{(-1)^2+0^2+1^2}\\
&=\frac{1}{2}.
\end{aligned}
\]

Intercept:

\[
a=\frac53-\frac12=\frac76.
\]

Thus the approximating line is:

\[
\boxed{\hat f(x)=\frac76+\frac12x.}
\]

At the nodes, the predicted values are \(7/6,5/3,13/6\), which do not coincide completely with the observations \(1,2,2\). The model accepts error at individual points to minimize the sum of squared errors.

### 8.4. Matrix form

Define the coefficient vector:

\[
\mathbf c=
\begin{bmatrix}c_0\\c_1\\\vdots\\c_p\end{bmatrix},
\qquad
\mathbf y=
\begin{bmatrix}y_1\\y_2\\\vdots\\y_m\end{bmatrix},
\]

and the design matrix:

\[
\Phi=
\begin{bmatrix}
\phi_0(x_1)&\phi_1(x_1)&\cdots&\phi_p(x_1)\\
\phi_0(x_2)&\phi_1(x_2)&\cdots&\phi_p(x_2)\\
\vdots&\vdots&\ddots&\vdots\\
\phi_0(x_m)&\phi_1(x_m)&\cdots&\phi_p(x_m)
\end{bmatrix}.
\]

Then:

\[
\hat{\mathbf y}=\Phi\mathbf c,\qquad
J(\mathbf c)=\|\mathbf y-\Phi\mathbf c\|_2^2.
\]

If the columns of \(\Phi\) are linearly independent, the least squares solution is unique. Theoretically, the solution satisfies the normal equations:

\[
\boxed{\Phi^T\Phi\mathbf c=\Phi^T\mathbf y.}
\]

In numerical computation, one should not default to solving by forming \((\Phi^T\Phi)^{-1}\). Forming the product \(\Phi^T\Phi\) can worsen the condition number. QR or SVD methods are generally more stable.

### 8.5. Weighted least squares

If data points have differing reliability, we can assign weights \(w_i>0\):

\[
J(\mathbf c)=\sum_{i=1}^{m}w_i
\left(y_i-\hat f(x_i)\right)^2.
\]

Points with larger weights influence the model more strongly. In matrix form, with \(W=\operatorname{diag}(w_1,\ldots,w_m)\), the problem is:

\[
\min_{\mathbf c}
(\mathbf y-\Phi\mathbf c)^TW(\mathbf y-\Phi\mathbf c).
\]

Weights should reflect information about error or reliability; they should not be chosen arbitrarily merely to make results look nice.

## 9. Comparing interpolation and approximation

| Criterion | Interpolation | Approximation |
|---|---|---|
| Goal | Match nodes exactly | Minimize error under a criterion |
| Error at nodes | Zero in exact arithmetic | Usually nonzero |
| Noisy data | May follow the noise | Can smooth the trend |
| Number of parameters | Usually enough to pass through all nodes | Can be fewer than the number of points |
| Examples | Lagrange, Newton, interpolating splines | Least squares, regression |
| Risks | Oscillations between nodes, numerical conditioning | Model bias, overfitting or underfitting |

There is no single best method for every case. One must determine whether the data consists of exact values or noisy measurements, whether the goal is exact reproduction at nodes or trend prediction, and what level of error is acceptable.

## 10. Overfitting, underfitting, and model degree selection

### 10.1. Overfitting

A model **overfits** when it adheres too closely to the training data, including noise, yet predicts poorly on new data. A high-degree polynomial with many coefficients can produce a sharply curving graph to pass through every point.

Interpolation always matches the nodes by definition, yet that does not mean the model generalizes well at other locations.

### 10.2. Underfitting

A model **underfits** when its structure is too simple to capture the main trend of the data. For example, using a straight line to describe data with a clear curved relationship can create large systematic errors.

### 10.3. Model selection

A practical workflow may include:

1. Plot or inspect the data to identify trends, outliers, and noise.
2. Choose an appropriate function family: straight line, low-degree polynomial, spline, or another basis.
3. Split data into a model-building set and a validation/test set when the goal is prediction.
4. Evaluate error on data not used to fit the coefficients.
5. Choose complexity that balances model bias against sensitivity to noise.

For measured data, avoid evaluating a model solely by its error at the exact points used to construct the model.

## 11. Numerical stability and conditioning of interpolation problems

### 11.1. Data error and computational error

In numerical computation, results can be affected by:

- **Data error**: values \(y_i\) are not absolutely exact due to measurement or rounding.
- **Method error**: error because the interpolating or approximating model does not represent the target function accurately.
- **Rounding error**: error arising because floating-point arithmetic stores only finitely many digits.

The three error sources have different natures. An algebraically valid formula can still yield poor results if the problem is sensitive to data or the computation is unstable.

### 11.2. Conditioning and stability

A problem is called ill-conditioned when very small changes in input data can cause large changes in the result. For polynomial interpolation, the Vandermonde matrix in the monomial basis can be ill-conditioned, especially at high degree or when nodes are poorly distributed.

**Algorithm stability** refers to how well the algorithm controls errors generated during computation. An ill-conditioned problem can be difficult to solve even with a stable algorithm; an unstable algorithm can increase errors even further.

### 11.3. Ways to improve

- Normalize input variables, such as mapping the interval \([a,b]\) to \([-1,1]\).
- Avoid solving Vandermonde systems in the monomial basis when unnecessary.
- Use Newton form or the barycentric Lagrange formula to evaluate polynomials.
- Consider Chebyshev nodes instead of equally spaced nodes for high-degree polynomial interpolation.
- Use splines when a locally smooth curve over many nodes is needed.
- Use QR or SVD for least squares problems.
- Check error at points independent of the data used to construct the model.

## 12. Example of choosing a method based on data

Suppose a system records latency at load levels \(q\). There are two scenarios:

**Scenario A: a lookup table generated from a deterministic function.** If the pairs \((q_i,t_i)\) are exact model values and estimates between nodes are needed, linear interpolation or splines may be suitable. If there are only a few nodes and the function is sufficiently smooth, polynomial interpolation can also be used.

**Scenario B: data comes from real measurements.** Latency varies due to scheduling, background load, and measurement error. Forcing a polynomial through every measurement can make the model oscillate. Linear regression, a low-degree polynomial, or smoothing/approximating splines can describe the trend more stably.

In both scenarios, keep the units of variables and outputs consistent. If data covers only a range of loads, extrapolating far outside that range can be unreliable.

## 13. Interpolation and extrapolation

**Interpolation** estimates values at points inside the range covered by the nodes. **Extrapolation** estimates at points outside the data range.

For example, if the nodes have abscissas from 0 to 10:

- Estimating at \(x=6\) is interpolation.
- Estimating at \(x=15\) is extrapolation.

Extrapolation is usually riskier because there are no data nodes surrounding the prediction point to constrain the function's behavior. A polynomial that fits well inside the interval can grow very rapidly or oscillate strongly outside the interval.

An extrapolated value should not be treated as reliable merely because the formula can still be evaluated. Additional knowledge about the model, physical laws, or data in neighboring regions is required.

## 14. Workflow for solving interpolation and approximation problems

When given a dataset, perform the following steps:

1. Identify the meaning of the data pairs, units, range, and reliability of each value.
2. Check whether the nodes are distinct; handle duplicate abscissas according to measurement semantics before interpolating.
3. Decide whether exact matching at nodes is required or modeling a noisy trend is needed.
4. If interpolating, choose Lagrange or Newton for global polynomials; choose piecewise linear or splines when locality and smoothness are needed.
5. Choose suitable node positions; consider Chebyshev if using high-degree polynomials on an interval.
6. If approximating, choose a function family and an error criterion, such as weighted or unweighted least squares.
7. Evaluate errors and sensitivity to data; distinguish interpolation error, measurement error, and rounding error.
8. Use interpolation for points within the data range; exercise caution when extrapolating.
9. Verify results by substituting nodes back or evaluating on independent test data.

## 15. Common misconceptions

1. **Assuming interpolation and approximation are the same.** Interpolation matches nodes exactly; approximation minimizes error according to a criterion.
2. **Assuming an interpolating polynomial is always accurate between nodes.** It only guarantees matching at nodes; error elsewhere depends on the function and node choice.
3. **Assuming increasing polynomial degree always improves results.** High degree can cause oscillations, overfitting, and numerical conditioning issues.
4. **Using equally spaced nodes in every case.** Chebyshev nodes generally reduce boundary oscillations in polynomial interpolation.
5. **Confusing error at nodes with error across the whole domain.** Zero error at nodes does not tell you the error between nodes.
6. **Using interpolation on noisy measurement data without consideration.** The model may follow noise; approximation may be more suitable.
7. **Treating extrapolation like interpolation.** Predictions outside the data range are usually sensitive to the model and less reliable.
8. **Solving least squares via explicit inversion.** QR or SVD is usually more stable than forming an inverse or solving normal equations directly.

## 16. Self-check exercises

**Exercise 1.** Find the interpolating polynomial of degree at most 1 passing through the two points \((0,2)\) and \((2,6)\).

The line has slope:

\[
m=\frac{6-2}{2-0}=2.
\]

Since it passes through \((0,2)\), we have:

\[
\boxed{p_1(x)=2+2x.}
\]

**Exercise 2.** Given three points \((0,1),(1,3),(2,2)\). Write the Newton interpolating polynomial.

Divided differences:

\[
f[x_0]=1,\quad f[x_0,x_1]=2,\quad
f[x_0,x_1,x_2]=-\frac32.
\]

Hence:

\[
\boxed{
p_2(x)=1+2x-\frac32x(x-1).
}
\]

Expanding yields \(p_2(x)=-\frac32x^2+\frac72x+1\).

**Exercise 3.** Why must interpolation nodes have distinct abscissas?

Because a single-valued function can take only one value at a given input. If two nodes share the same \(x_i\) with two different \(y_i\) values, no function passes through both points. Furthermore, the denominator in the divided difference formula would be 0 if two nodes coincided.

**Exercise 4.** State the difference between interpolation and least squares.

Interpolation forces the function to pass through all nodes. Least squares chooses coefficients to minimize the sum of squared errors at the points, and thus usually does not pass through every point. The latter is suitable when data has noise or the number of points exceeds the number of model parameters.

**Exercise 5.** For linear interpolation on an interval of length \(h=0.2\) and \(|f''(x)|\le5\), find an error bound.

\[
|f(x)-p_1(x)|
\le\frac{5(0.2)^2}{8}
=\boxed{0.025}.
\]

**Exercise 6.** Why are Chebyshev nodes often used in high-degree polynomial interpolation?

The nodes cluster more densely near both ends of the interval, reducing boundary oscillations and generally improving maximum error compared to equally spaced nodes in polynomial interpolation.

**Exercise 7.** A latency dataset was measured multiple times and contains noise. Should one prefer interpolating through every point or approximating the trend? Explain.

Usually one should try approximating the trend, such as least squares or approximating splines, because forcing a model through every measurement can make it follow noise. The model should be evaluated on independent data and an appropriate complexity chosen.

**Exercise 8.** Data has nodes only in the interval \([0,10]\). Is predicting at \(x=14\) interpolation or extrapolation? Why is caution needed?

It is extrapolation because the point lies outside the data range. There are no nodes surrounding the prediction point to constrain the model's behavior, so the result depends heavily on assumptions about the function outside the observed domain.

The exercises test interpolation formulas, divided differences, node conditions, distinguishing interpolation/approximation, error bounds, node selection, and interpreting noisy data.
