# Multivariable Taylor expansion and local approximation

In computer science and scientific computing, we often need to approximate a function depending on multiple inputs around a known state. For example, one might estimate the change in a loss function when model parameters change by a small amount, analyze the error of a numerical computation, or describe cost when multiple input sizes vary together.

**Multivariable Taylor expansion** represents a function near a point by a polynomial consisting of partial derivatives at that point. The first-order expansion gives a linear approximation; the second-order expansion adds curvature through the Hessian matrix. The remainder indicates the discrepancy between the true function and the approximating polynomial, while derivative bounds help turn the remainder into a quantitative estimate.

## 1. Multivariable functions and offset vectors

Consider a scalar function:

\[
f:\mathbb R^d\to\mathbb R.
\]

Choose an expansion point:

\[
a=(a_1,a_2,\ldots,a_d)
\]

and a nearby point:

\[
x=(x_1,x_2,\ldots,x_d).
\]

The offset vector from \(a\) to \(x\) is:

\[
h=x-a.
\]

We have:

\[
x=a+h.
\]

The magnitude of the offset is usually measured by the Euclidean norm:

\[
\|h\|=\sqrt{h_1^2+\cdots+h_d^2}.
\]

The goal of Taylor expansion is to describe \(f(a+h)\) using derivative information of \(f\) at \(a\), when \(\|h\|\) is small.

## 2. Partial derivatives, gradient, and Hessian

### 2.1. Gradient

If \(f\) has first-order partial derivatives, the gradient at \(a\) is the vector:

\[
\boxed{
\nabla f(a)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}(a)\\
\frac{\partial f}{\partial x_2}(a)\\
\vdots\\
\frac{\partial f}{\partial x_d}(a)
\end{bmatrix}.
}
\]

The gradient indicates the direction of steepest ascent at a differentiable point and the magnitude of the rate of increase in that direction. The directional derivative of \(f\) along a unit vector \(u\) is:

\[
D_uf(a)=\nabla f(a)^Tu.
\]

For an arbitrary offset \(h\), the linear part in the Taylor expansion is:

\[
\nabla f(a)^Th.
\]

### 2.2. Hessian matrix

If the second-order partial derivatives exist, the Hessian matrix is:

\[
\boxed{
H_f(a)=
\begin{bmatrix}
\frac{\partial^2 f}{\partial x_1^2}
&\frac{\partial^2 f}{\partial x_1\partial x_2}
&\cdots\\
\frac{\partial^2 f}{\partial x_2\partial x_1}
&\frac{\partial^2 f}{\partial x_2^2}
&\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}_{x=a}.
}
\]

The Hessian describes the local curvature of the function. If the second-order partial derivatives are continuous in a neighborhood, mixed derivatives are equal and the Hessian is symmetric:

\[
H_f(a)^T=H_f(a).
\]

For an offset \(h\), the quadratic form:

\[
h^TH_f(a)h
\]

contributes to the second-order term of the expansion.

## 3. First-order Taylor expansion

If \(f\) is differentiable at \(a\), we have:

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|).
}
\]

The notation \(o(\|h\|)\) denotes a quantity whose ratio to \(\|h\|\) approaches 0 as \(h\to0\). Specifically, the remainder \(r_1(h)\) satisfies:

\[
\lim_{h\to0}\frac{r_1(h)}{\|h\|}=0.
\]

The polynomial:

\[
\boxed{
T_1(a+h)=f(a)+\nabla f(a)^Th
}
\]

is called the linear approximation or first-order Taylor polynomial at \(a\).

### 3.1. Geometric meaning

For a two-variable function \(z=f(x,y)\), the graph is a surface in three-dimensional space. If the gradient exists and the function is differentiable at \((a,b)\), the first-order approximation is the tangent plane:

\[
z\approx f(a,b)
+f_x(a,b)(x-a)
+f_y(a,b)(y-b).
\]

This plane describes the function well when the point \((x,y)\) is sufficiently close to \((a,b)\).

### 3.2. First-order example

Consider:

\[
f(x,y)=x^2+xy+2y^2
\]

at \(a=(1,1)\).

Function value:

\[
f(1,1)=1+1+2=4.
\]

Partial derivatives:

\[
f_x=2x+y,\qquad f_y=x+4y.
\]

At \((1,1)\):

\[
\nabla f(1,1)=
\begin{bmatrix}3\\5\end{bmatrix}.
\]

Thus the linear approximation:

\[
\boxed{
f(x,y)\approx4+3(x-1)+5(y-1).
}
\]

For example, at \((1.02,0.99)\), the approximation gives:

\[
f(1.02,0.99)\approx4+3(0.02)+5(-0.01)=4.01.
\]

This value is a local estimate; the error depends on curvature and distance to the expansion point.

## 4. Second-order Taylor expansion

If \(f\) has continuous second-order partial derivatives in a neighborhood of \(a\), the second-order expansion is:

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h
+o(\|h\|^2).
}
\]

Second-order Taylor polynomial:

\[
\boxed{
T_2(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h.
}
\]

Compared to first order, the Hessian term describes the curvature of the function in all directions. When the gradient is 0, the second-order term is usually the first decisive component for analyzing behavior around a stationary point.

### 4.1. Explicit formula for two variables

For \(f(x,y)\), expanding around \((a,b)\), set:

\[
h=x-a,\qquad k=y-b.
\]

We have:

\[
\begin{aligned}
f(x,y)\approx{}&
f(a,b)+f_x(a,b)h+f_y(a,b)k\\
&+\frac12\left(
f_{xx}(a,b)h^2
+2f_{xy}(a,b)hk
+f_{yy}(a,b)k^2
\right).
\end{aligned}
\]

The factor of 2 in front of the mixed term appears because when multiplying \(h^THh\), both symmetric entries \(f_{xy}\) and \(f_{yx}\) contribute.

### 4.2. Second-order example

Continuing with:

\[
f(x,y)=x^2+xy+2y^2
\]

at \((1,1)\).

Hessian:

\[
H_f(x,y)=
\begin{bmatrix}
2&1\\
1&4
\end{bmatrix}.
\]

The matrix does not depend on \(x,y\). Second-order Taylor polynomial:

\[
\begin{aligned}
T_2={}&4+3(x-1)+5(y-1)\\
&+\frac12\left[
2(x-1)^2
+2(x-1)(y-1)
+4(y-1)^2
\right].
\end{aligned}
\]

Because the original function is a quadratic polynomial, this expansion is exact at every \((x,y)\), not just near \((1,1)\).

## 5. General Taylor formula using multi-index notation

To write higher-order expansions compactly in \(d\) variables, use a **multi-index**:

\[
\alpha=(\alpha_1,\ldots,\alpha_d),
\qquad \alpha_i\in\mathbb Z_{\ge0}.
\]

Definitions:

\[
|\alpha|=\alpha_1+\cdots+\alpha_d,
\]

\[
\alpha!=\alpha_1!\cdots\alpha_d!,
\qquad
h^\alpha=h_1^{\alpha_1}\cdots h_d^{\alpha_d}.
\]

Corresponding higher-order partial derivative:

\[
D^\alpha f
=\frac{\partial^{|\alpha|}f}
{\partial x_1^{\alpha_1}\cdots\partial x_d^{\alpha_d}}.
\]

If \(f\) is sufficiently smooth up to order \(m\), the Taylor polynomial of order \(m\) at \(a\) is:

\[
\boxed{
T_m(a+h)=
\sum_{|\alpha|\le m}
\frac{D^\alpha f(a)}{\alpha!}h^\alpha.
}
\]

This is the general form of the first-order and second-order formulas. Each term has total degree in the variables not exceeding \(m\).

## 6. Directional derivative form

Multivariable Taylor expansion can be derived by considering the single-variable function:

\[
g(t)=f(a+th),\qquad 0\le t\le1.
\]

Then:

\[
g(0)=f(a),\qquad g(1)=f(a+h).
\]

By the chain rule:

\[
g'(t)=\nabla f(a+th)^Th.
\]

Second derivative:

\[
g''(t)=h^TH_f(a+th)h.
\]

Therefore the single-variable Taylor expansion of \(g\) at \(t=0\) is precisely the multivariable Taylor expansion of \(f\) along the direction \(h\).

At second order:

\[
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a+\theta h)h
\]

for some \(\theta\in(0,1)\), if the conditions of Taylor's mean value theorem are satisfied on the segment connecting \(a\) and \(a+h\). This is the Lagrange remainder form at an intermediate point.

## 7. Taylor remainder and smoothness conditions

The \(m\)-th order remainder is defined as:

\[
R_m(a,h)=f(a+h)-T_m(a+h).
\]

If \(f\) has sufficiently continuous derivatives up to order \(m\), the Peano form gives:

\[
R_m(a,h)=o(\|h\|^m)
\]

as \(h\to0\), under suitable \(m\)-th order differentiability conditions. If \(f\in C^{m+1}\) on a neighborhood and the segment from \(a\) to \(a+h\) lies in that domain, we have the integral remainder form:

\[
\boxed{
R_m(a,h)=\frac1{m!}\int_0^1
(1-t)^m
D^{m+1}f(a+th)[h,\ldots,h]\,dt.
}
\]

Here \(D^{m+1}f(z)[h,\ldots,h]\) is the \((m+1)\)-st derivative in multilinear form, applied to \(m+1\) copies of the vector \(h\).

### 7.1. First-order remainder

For \(f\in C^2\):

\[
R_1(a,h)=
\int_0^1(1-t)\,
h^TH_f(a+th)h\,dt.
\]

If the operator norm of the Hessian satisfies:

\[
\|H_f(z)\|_2\le M
\]

on the segment under consideration, then:

\[
\begin{aligned}
|R_1(a,h)|
&\le\int_0^1(1-t)M\|h\|^2dt\\
&=\frac M2\|h\|^2.
\end{aligned}
\]

Thus we have the estimate:

\[
\boxed{
|f(a+h)-f(a)-\nabla f(a)^Th|
\le\frac M2\|h\|^2.
}
\]

### 7.2. Second-order remainder

If the third-order derivative is bounded in multilinear norm:

\[
\|D^3f(z)\|\le M_3
\]

on the segment connecting \(a\) and \(a+h\), then:

\[
\boxed{
|R_2(a,h)|\le\frac{M_3}{6}\|h\|^3.
}
\]

The factor \(1/6\) comes from:

\[
\frac1{2!}\int_0^1(1-t)^2dt
=\frac12\cdot\frac13=\frac16.
\]

This estimate shows that the error of the second-order approximation decreases as the cube of the distance to the center if the third derivative is bounded.

## 8. Example of expansion around the origin

Consider:

\[
f(x,y)=e^x\cos y
\]

around \((0,0)\).

Value at the center:

\[
f(0,0)=1.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
e^x\cos y\\
-e^x\sin y
\end{bmatrix},
\qquad
\nabla f(0,0)=
\begin{bmatrix}1\\0\end{bmatrix}.
\]

Hessian:

\[
H_f(x,y)=
\begin{bmatrix}
e^x\cos y&-e^x\sin y\\
-e^x\sin y&-e^x\cos y
\end{bmatrix}.
\]

At the origin:

\[
H_f(0,0)=
\begin{bmatrix}
1&0\\
0&-1
\end{bmatrix}.
\]

Therefore:

\[
\boxed{
e^x\cos y
=1+x+\frac12(x^2-y^2)
+O\left((x^2+y^2)^{3/2}\right).
}
\]

The notation \(O(\|h\|^3)\) means there exist a constant \(C\) and a radius \(\delta>0\) such that the magnitude of the remainder does not exceed \(C\|h\|^3\) when \(\|h\|<\delta\).

This example can also be obtained by multiplying two series:

\[
e^x=1+x+\frac{x^2}{2}+O(x^3),
\]

\[
\cos y=1-\frac{y^2}{2}+O(y^4),
\]

and keeping terms of total degree at most 2.

## 9. Local estimation around a stationary point

A point \(a\) is a stationary point if:

\[
\nabla f(a)=0.
\]

The second-order expansion then has the form:

\[
f(a+h)=f(a)+\frac12h^TH_f(a)h+o(\|h\|^2).
\]

The sign of the quadratic form \(h^TH_f(a)h\) helps classify local extrema when the Hessian is definite:

- If the Hessian is positive definite, \(f\) has a strict local minimum at \(a\).
- If the Hessian is negative definite, \(f\) has a strict local maximum at \(a\).
- If the Hessian is indefinite, \(a\) is a saddle point.
- If the Hessian is semidefinite or singular, the second-order test may be inconclusive.

### 9.1. Minimum example

Consider:

\[
f(x,y)=x^2+2y^2.
\]

At \((0,0)\):

\[
\nabla f(0,0)=0,\qquad
H_f(0,0)=
\begin{bmatrix}2&0\\0&4\end{bmatrix}.
\]

For all \(h=(h_1,h_2)\ne0\):

\[
h^TH_f(0,0)h=2h_1^2+4h_2^2>0.
\]

The Hessian is positive definite, so the origin is a strict local minimum; here it is also a global minimum.

### 9.2. Saddle point example

Consider:

\[
g(x,y)=x^2-y^2.
\]

At the origin:

\[
\nabla g(0,0)=0,\qquad
H_g(0,0)=
\begin{bmatrix}2&0\\0&-2\end{bmatrix}.
\]

Quadratic form:

\[
h^TH_g(0,0)h=2h_1^2-2h_2^2
\]

can be positive or negative depending on direction. Since the Hessian is indefinite, the origin is a saddle point.

## 10. Estimating function change using the Hessian

Suppose the Hessian is bounded:

\[
\|H_f(z)\|_2\le M
\]

in a neighborhood containing the segment from \(a\) to \(x\). Then:

\[
\boxed{
|f(x)-f(a)-\nabla f(a)^T(x-a)|
\le\frac M2\|x-a\|^2.
}
\]

If \(a\) is a stationary point, \(\nabla f(a)=0\), so:

\[
\boxed{
|f(x)-f(a)|\le\frac M2\|x-a\|^2.
}
\]

This is a local quadratic bound. It is useful when a bound on curvature is known without needing to compute the exact function value at every point.

If the Hessian is nearly constant around \(a\), the second-order expansion usually gives a better approximation than the linear approximation. If the Hessian varies strongly, a smaller neighborhood or a more conservative remainder bound is needed.

## 11. Applications in optimization and machine learning

### 11.1. Loss function approximation

Let \(L(\theta)\) be the loss function with respect to parameter vector \(\theta\). For a small update \(\Delta\theta\):

\[
\begin{aligned}
L(\theta+\Delta\theta)\approx{}&
L(\theta)+\nabla L(\theta)^T\Delta\theta\\
&+\frac12\Delta\theta^T
H_L(\theta)\Delta\theta.
\end{aligned}
\]

The gradient term describes linear change; the Hessian describes curvature. This expansion is the basis for understanding second-order optimization methods such as Newton's method.

### 11.2. Multivariable Newton's method

If the Hessian is invertible and a quadratic model is used around \(\theta\), the minimum point of the approximating model satisfies:

\[
\nabla L(\theta)+H_L(\theta)\Delta\theta=0.
\]

Hence the Newton step:

\[
\boxed{
\Delta\theta=-H_L(\theta)^{-1}\nabla L(\theta).
}
\]

In practice, one usually solves the linear system instead of computing the explicit inverse. A Hessian that is not positive definite or is nearly singular can cause the Newton step not to be a descent direction or to be sensitive to error; variants with regularization or line search handle these issues.

### 11.3. Input error propagation

If input \(x\) has a small deviation \(h\), the first-order expansion gives:

\[
\Delta f\approx\nabla f(a)^Th.
\]

If \(\|h\|\le\varepsilon\) is known, the Cauchy–Schwarz inequality gives:

\[
|\Delta f|
\approx|\nabla f(a)^Th|
\le\|\nabla f(a)\|\varepsilon.
\]

Combined with the Hessian bound:

\[
|f(a+h)-f(a)|
\le\|\nabla f(a)\|\varepsilon
+\frac M2\varepsilon^2.
\]

This is a local estimate of the impact of input error on the output.

### 11.4. Geometric and computational approximation

In simulation, graphics, and signal processing, multivariable Taylor expansions can approximate surfaces or response functions around a state. Partial derivatives describe sensitivity to each variable, mixed derivatives describe interactions between variables, and the Hessian indicates curvature along directions.

## 12. Notes on applicability conditions

When using Taylor expansion, check:

1. The function is defined in a neighborhood of the expansion point.
2. The required derivatives exist at the point and on the segment connecting to the point under consideration.
3. Continuity conditions on derivatives match the remainder form intended to be used.
4. The point to be approximated is sufficiently close to the center so that the remainder is controlled.
5. If using an \(O(\|h\|^k)\) bound, there must be a bounding constant on a specific neighborhood.

Coordinate-wise partial differentiability does not automatically guarantee total differentiability. To use multivariable linear approximation, differentiability of the function at the point is needed; to use Hessian formulas and higher-order remainders, corresponding smoothness assumptions are needed.

In addition, the multivariable Taylor formula here applies to scalar functions. For vector-valued functions, it can be applied to each component or use derivatives/Jacobians and tensor-form higher-order derivatives.

## 13. Procedure for constructing a Taylor expansion

For an expansion problem around \(a\):

1. Identify the number of variables and the expansion point \(a\).
2. Compute \(f(a)\).
3. Compute the gradient \(\nabla f(a)\).
4. If second order is needed, compute the Hessian \(H_f(a)\).
5. Substitute \(h=x-a\) into:
   \[
   T_1=f(a)+\nabla f(a)^Th,
   \]
   or:
   \[
   T_2=T_1+\frac12h^TH_f(a)h.
   \]
6. Clearly state the remainder: \(o(\|h\|)\), \(o(\|h\|^2)\), or an \(O(\|h\|^3)\) bound according to the assumptions.
7. If an error estimate is needed, find a bound for the Hessian or third-order derivative on the relevant segment.
8. Check the proximity of the point and whether the approximation is accurate enough for the purpose.

## 14. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using single-variable Taylor formula for multiple variables without accounting for directions | The offset has multiple components and mixed terms | Use the gradient and Hessian |
| Omitting the \(f_{xy}hk\) term | Neglects interaction between two variables | Expand \(h^THh/2\) completely |
| Forgetting the \(1/2\) factor at second order | Taylor's formula has \(1/2!\) | Keep the \(1/2\) factor properly |
| Evaluating the Hessian at a point other than the expansion point | Taylor coefficients must be taken at center \(a\) | Evaluate all derivatives at \(a\) |
| Confusing \(o(\|h\|^2)\) with \(O(\|h\|^3)\) | The two notations express different levels of control | State proper smoothness assumptions and derivative bounds |
| Assuming existence of partial derivatives suffices | The function may not be totally differentiable | Check differentiability and required derivative continuity |
| Using a Hessian bound outside the controlled neighborhood | The constant \(M\) may no longer hold | Specify the region containing the entire connecting segment |
| Concluding a minimum solely from a positive semidefinite Hessian | The second-order test may be inconclusive | Examine higher-order terms or analyze directly |
| Treating Taylor approximation as an exact equality | The remainder is usually nonzero | Clearly state the remainder and approximation region |
| Using a Newton step when the Hessian is singular without handling it | Cannot solve a unique Newton system or the step is unstable | Use regularization, line search, or another method |

## 15. Self-check exercises

**Question 1.** Write the first-order Taylor expansion formula of \(f:\mathbb R^d\to\mathbb R\) at \(a\).

**Question 2.** Write the second-order Taylor expansion formula using the gradient and Hessian.

**Question 3.** For \(f(x,y)=x^2+xy+y^2\), compute the gradient and Hessian at \((1,1)\).

**Question 4.** Write the second-order Taylor expansion of \(f(x,y)=x^2+xy+2y^2\) around \((1,1)\).

**Question 5.** Explain the meaning of \(o(\|h\|^2)\).

**Question 6.** If \(\|H_f(z)\|_2\le M\) on the segment from \(a\) to \(a+h\), state the error bound of the linear approximation.

**Question 7.** If \(\|D^3f(z)\|\le M_3\), what is the second-order remainder bound?

**Question 8.** At a stationary point, what does a positive definite Hessian indicate?

**Question 9.** Why does an indefinite Hessian indicate that a stationary point is a saddle point?

**Question 10.** Write the multivariable Newton update step in terms of the gradient and Hessian.

### Suggested answers

1. \(f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|)\).
2. \(f(a+h)=f(a)+\nabla f(a)^Th+\frac12h^TH_f(a)h+o(\|h\|^2)\).
3. \(\nabla f=(2x+y,x+2y)^T\), so at \((1,1)\) it is \((3,3)^T\); Hessian \(\begin{bmatrix}2&1\\1&2\end{bmatrix}\).
4. \(T_2=4+3(x-1)+5(y-1)+\frac12[2(x-1)^2+2(x-1)(y-1)+4(y-1)^2]\).
5. The remainder divided by \(\|h\|^2\) approaches 0 as \(h\to0\).
6. \(|f(a+h)-f(a)-\nabla f(a)^Th|\le(M/2)\|h\|^2\).
7. \(|R_2(a,h)|\le(M_3/6)\|h\|^3\).
8. The stationary point is a strict local minimum.
9. The quadratic form takes both positive and negative values along different directions, so the function increases in some directions and decreases in others near that point.
10. \(\theta_{\text{new}}=\theta-H_L(\theta)^{-1}\nabla L(\theta)\), when the Hessian is invertible and the Newton step is applied.

## Conclusion

Multivariable Taylor expansion approximates a function around a point \(a\) using the function value, gradient, and higher-order derivatives at that point. First order produces a linear approximation; second order adds the quadratic form of the Hessian to describe curvature. Peano, Lagrange, or integral remainder forms indicate the conditions and error level of the approximation. When the Hessian or third derivative is bounded, we obtain quantitative local estimates useful for optimization, sensitivity analysis, error propagation, and scientific computing.
