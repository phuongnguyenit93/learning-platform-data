# Hessian matrices and curvature information

First-order derivatives describe the instantaneous direction of change of a multivariable function. To know whether a function curves upward or downward along each direction, we need second-order derivatives. Gathering all second-order partial derivatives into a matrix forms the **Hessian matrix**.

The Hessian describes the second-order structure of a function around a point. The eigenvalues of the Hessian indicate the curvature along principal directions; their signs help classify stationary points into minima, maxima, or saddle points. In optimization, the Hessian also describes the curvature of the objective function, supporting convexity checks, stability evaluation, and constructing Newton's method.

In the module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, this topic connects multivariable derivatives, matrix algebra, and optimization. The lesson presents the definition of the Hessian, second-order Taylor approximation, quadratic forms, eigenvalue analysis, criteria for classifying stationary points, convexity conditions, and how curvature information is used in computation.

## 1. From gradient to Hessian matrix

Given a function:

\[
f:\mathbb R^n\to\mathbb R
\]

with input variable:

\[
\mathbf x=(x_1,x_2,\ldots,x_n)^T
\]

If the first-order partial derivatives exist, the **gradient** of \(f\) is the vector:

\[
\nabla f(\mathbf x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}
\]

The gradient describes the first-order rate of change along the coordinate directions. The directional derivative along a unit vector \(\mathbf u\) is:

\[
D_{\mathbf u}f(\mathbf x)
=
\nabla f(\mathbf x)^T\mathbf u
\]

To describe how the gradient changes as \(\mathbf x\) changes, we take partial derivatives of each component of the gradient.

The **Hessian matrix** of \(f\), denoted \(H_f(\mathbf x)\) or \(\nabla^2 f(\mathbf x)\), is the \(n\times n\) matrix:

\[
\boxed{
H_f(\mathbf x)=
\begin{bmatrix}
\frac{\partial^2f}{\partial x_1^2}
&
\frac{\partial^2f}{\partial x_1\partial x_2}
&\cdots&
\frac{\partial^2f}{\partial x_1\partial x_n}
\\
\frac{\partial^2f}{\partial x_2\partial x_1}
&
\frac{\partial^2f}{\partial x_2^2}
&\cdots&
\frac{\partial^2f}{\partial x_2\partial x_n}
\\
\vdots&\vdots&\ddots&\vdots\\
\frac{\partial^2f}{\partial x_n\partial x_1}
&
\frac{\partial^2f}{\partial x_n\partial x_2}
&\cdots&
\frac{\partial^2f}{\partial x_n^2}
\end{bmatrix}
}
\]

The entry at row \(i\), column \(j\) is:

\[
(H_f)_{ij}
=
\frac{\partial^2 f}{\partial x_i\partial x_j}
\]

Depending on the differentiation-order convention, index notation may be presented in an equivalent order; the Hessian matrix always contains all second-order partial derivatives.

### 1.1. The Hessian is the derivative of the gradient

The gradient is a function that takes input \(\mathbf x\) and returns a vector. The derivative of the gradient mapping is precisely the Hessian:

\[
\boxed{
H_f(\mathbf x)=D(\nabla f)(\mathbf x)
}
\]

Therefore, for a small change \(\mathbf h\):

\[
\nabla f(\mathbf x+\mathbf h)
\approx
\nabla f(\mathbf x)+H_f(\mathbf x)\mathbf h
\]

The Hessian tells us how the gradient changes as we move in the input space.

### 1.2. Two-variable case

For \(f(x,y)\), the Hessian is a \(2\times2\) matrix:

\[
\boxed{
H_f(x,y)=
\begin{bmatrix}
f_{xx}(x,y)&f_{xy}(x,y)\\
f_{yx}(x,y)&f_{yy}(x,y)
\end{bmatrix}
}
\]

Where:

\[
f_{xx}=\frac{\partial^2f}{\partial x^2},\quad
f_{xy}=\frac{\partial^2f}{\partial y\partial x}
\]

\[
f_{yx}=\frac{\partial^2f}{\partial x\partial y},\quad
f_{yy}=\frac{\partial^2f}{\partial y^2}
\]

If the second-order partial derivatives are continuous in a neighborhood, Schwarz's (Clairaut's) theorem gives:

\[
f_{xy}=f_{yx}
\]

Then:

\[
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{xy}&f_{yy}
\end{bmatrix}
\]

The Hessian is a symmetric matrix. This symmetry is very important because a real symmetric matrix has real eigenvalues and can be diagonalized by an orthogonal matrix.

## 2. How to compute the Hessian

To compute the Hessian, proceed step by step:

1. Compute the first-order partial derivatives to form the gradient.
2. Take partial derivatives of each gradient component with respect to each variable.
3. Place the results in the proper rows and columns.
4. If the function is sufficiently smooth, verify that the mixed derivatives are symmetric.

### 2.1. Two-variable polynomial example

Consider:

\[
f(x,y)=x^2+3xy+2y^2+4x-y
\]

First-order derivatives:

\[
f_x=2x+3y+4
\]

\[
f_y=3x+4y-1
\]

Second-order derivatives:

\[
f_{xx}=2,\qquad
f_{xy}=3
\]

\[
f_{yx}=3,\qquad
f_{yy}=4
\]

Thus:

\[
\boxed{
H_f(x,y)=
\begin{bmatrix}
2&3\\
3&4
\end{bmatrix}
}
\]

The Hessian does not depend on \(x,y\) because \(f\) is a quadratic function. This means the second-order curvature is the same at every point.

### 2.2. Nonlinear function example

Consider:

\[
f(x,y)=e^{xy}+x^2y
\]

First-order derivatives:

\[
f_x=ye^{xy}+2xy
\]

\[
f_y=xe^{xy}+x^2
\]

Second-order derivatives:

\[
f_{xx}=y^2e^{xy}+2y
\]

\[
f_{xy}=e^{xy}+xye^{xy}+2x
\]

\[
f_{yx}=e^{xy}+xye^{xy}+2x
\]

\[
f_{yy}=x^2e^{xy}
\]

Therefore:

\[
H_f(x,y)=
\begin{bmatrix}
y^2e^{xy}+2y&
(1+xy)e^{xy}+2x\\
(1+xy)e^{xy}+2x&
x^2e^{xy}
\end{bmatrix}
\]

Unlike the quadratic function, the Hessian here depends on the position \((x,y)\). Curvature can change from one point to another.

### 2.3. Three-variable example

Given:

\[
f(x,y,z)=x^2+2y^2+3z^2+xy+2xz
\]

Gradient:

\[
\nabla f=
\begin{bmatrix}
2x+y+2z\\
x+4y\\
2x+6z
\end{bmatrix}
\]

Hessian:

\[
\boxed{
H_f=
\begin{bmatrix}
2&1&2\\
1&4&0\\
2&0&6
\end{bmatrix}
}
\]

The diagonal entries are derivatives taken twice with respect to the same variable; the off-diagonal entries are mixed derivatives.

## 3. The Hessian in second-order Taylor approximation

The Hessian has its clearest meaning when examining how a function changes in a small neighborhood.

If \(f\) has continuous second-order derivatives near \(\mathbf x\), the second-order Taylor expansion is:

\[
\boxed{
f(\mathbf x+\mathbf h)
=
f(\mathbf x)
+\nabla f(\mathbf x)^T\mathbf h
+\frac12\mathbf h^TH_f(\mathbf x)\mathbf h
+o(\|\mathbf h\|^2)
}
\]

Where:

- \(f(\mathbf x)\) is the current value.
- \(\nabla f(\mathbf x)^T\mathbf h\) is the first-order change.
- \(\frac12\mathbf h^TH_f(\mathbf x)\mathbf h\) is the second-order change.
- \(o(\|\mathbf h\|^2)\) is the remainder smaller than second order as \(\mathbf h\to0\).

If the gradient is 0 at the point under consideration, the first-order term vanishes. Then the sign of the quadratic form:

\[
\boxed{
Q(\mathbf h)=\mathbf h^TH_f(\mathbf x)\mathbf h
}
\]

governs the second-order variation of the function.

This is the basis of the second-derivative test in multivariable optimization.

### 3.1. Two-variable expansion

For \(f(x,y)\), at \((a,b)\), set \(\Delta x=x-a\), \(\Delta y=y-b\). Then:

\[
\begin{aligned}
f(a+\Delta x,b+\Delta y)
\approx{}&
f(a,b)+f_x\Delta x+f_y\Delta y\\
&+\frac12
\left(
f_{xx}(\Delta x)^2
+2f_{xy}\Delta x\Delta y
+f_{yy}(\Delta y)^2
\right)
\end{aligned}
\]

The derivatives on the right-hand side are evaluated at \((a,b)\).

The mixed term \(2f_{xy}\Delta x\Delta y\) shows that curvature along a direction can depend simultaneously on changes in multiple variables. Examining \(f_{xx}\) and \(f_{yy}\) alone is not enough to describe the full curvature.

## 4. Quadratic forms and directional curvature

For a unit direction vector \(\mathbf u\), consider the single-variable function:

\[
g(t)=f(\mathbf x+t\mathbf u)
\]

First derivative at \(t=0\):

\[
g'(0)=\nabla f(\mathbf x)^T\mathbf u
\]

Second derivative:

\[
\boxed{
g''(0)=\mathbf u^TH_f(\mathbf x)\mathbf u
}
\]

This is the **second-order directional derivative** along \(\mathbf u\).

If this value is positive, the function curves upward in that direction at the point under consideration. If negative, the function curves downward in that direction. If equal to 0, the second-order term along that direction vanishes; higher orders may determine the behavior.

### 4.1. Example of a two-variable quadratic form

For the Hessian:

\[
H=
\begin{bmatrix}
a&b\\
b&c
\end{bmatrix}
\]

and direction \(\mathbf h=(u,v)^T\), we have:

\[
\boxed{
\mathbf h^TH\mathbf h
=au^2+2buv+cv^2
}
\]

The sign of this expression over all nonzero directions determines the definiteness of the Hessian.

Example:

\[
H=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

gives:

\[
Q(u,v)=2u^2-2v^2
\]

Along the \(u\)-axis, the value is positive; along the \(v\)-axis, the value is negative. Thus the Hessian has opposite-signed curvature along the two directions.

## 5. Positive definite, negative definite, and indefinite matrices

For a symmetric Hessian matrix \(H\), we classify the quadratic form \(\mathbf h^TH\mathbf h\) over all vectors \(\mathbf h\ne\mathbf0\).

### 5.1. Positive definite

\(H\) is **positive definite** (PD) if:

\[
\boxed{
\mathbf h^TH\mathbf h>0
\quad\forall\mathbf h\ne\mathbf0
}
\]

The function has positive curvature in every direction. At a stationary point, this leads to a strict local minimum if second-order differentiability hypotheses are satisfied.

### 5.2. Negative definite

\(H\) is **negative definite** (ND) if:

\[
\boxed{
\mathbf h^TH\mathbf h<0
\quad\forall\mathbf h\ne\mathbf0
}
\]

The function has negative curvature in every direction. At a stationary point, this is a sufficient condition for a strict local maximum.

### 5.3. Positive semidefinite

\(H\) is **positive semidefinite** (PSD) if:

\[
\boxed{
\mathbf h^TH\mathbf h\ge0
\quad\forall\mathbf h
}
\]

There may exist nonzero directions along which the quadratic form is 0. A PSD Hessian indicates nonnegative curvature, but is not enough to conclude that a stationary point is a strict minimum.

### 5.4. Negative semidefinite

\(H\) is **negative semidefinite** (NSD) if:

\[
\boxed{
\mathbf h^TH\mathbf h\le0
\quad\forall\mathbf h
}
\]

Similarly, an NSD Hessian at a stationary point is a necessary condition for a local maximum of a sufficiently smooth function, but in general is not enough to conclude a maximum.

### 5.5. Indefinite

\(H\) is **indefinite** if there exist two directions \(\mathbf u,\mathbf v\) such that:

\[
\mathbf u^TH\mathbf u>0,\qquad
\mathbf v^TH\mathbf v<0
\]

The function curves upward in some directions and curves downward in others. If the Hessian is indefinite at a stationary point, that point is a saddle point.

## 6. Eigenvalues reveal the principal directions of curvature

Because the Hessian of a \(C^2\) function is a real symmetric matrix, we can perform an orthogonal decomposition:

\[
\boxed{
H=Q\Lambda Q^T
}
\]

Where:

- \(Q\) is an orthogonal matrix whose columns are orthonormal eigenvectors.
- \(\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n)\).
- \(\lambda_i\) are the real eigenvalues of \(H\).

Set coordinates along the eigendirections:

\[
\mathbf z=Q^T\mathbf h
\]

Then:

\[
\begin{aligned}
\mathbf h^TH\mathbf h
&=\mathbf h^TQ\Lambda Q^T\mathbf h\\
&=\mathbf z^T\Lambda\mathbf z\\
&=\sum_{i=1}^{n}\lambda_i z_i^2
\end{aligned}
\]

The quadratic form separates into a sum of independent components along the eigendirections.

### 6.1. Classification by eigenvalue signs

For a symmetric Hessian:

| Signs of the eigenvalues | Hessian type |
|---|---|
| All \(\lambda_i>0\) | Positive definite |
| All \(\lambda_i<0\) | Negative definite |
| All \(\lambda_i\ge0\), at least one equals 0 | Positive semidefinite |
| All \(\lambda_i\le0\), at least one equals 0 | Negative semidefinite |
| Both positive and negative eigenvalues | Indefinite |

The eigenvectors point out the principal directions of curvature. A large positive eigenvalue indicates strong upward curvature along the corresponding direction; a negative eigenvalue indicates downward curvature.

### 6.2. Example

Consider:

\[
H=
\begin{bmatrix}
4&0\\
0&1
\end{bmatrix}
\]

The two eigenvectors are the coordinate axes and the eigenvalues are 4 and 1. The Hessian is positive definite. Curvature along the first axis is four times as large as curvature along the second axis.

With:

\[
H=
\begin{bmatrix}
2&0\\
0&-3
\end{bmatrix}
\]

there is one positive eigenvalue and one negative eigenvalue, so the Hessian is indefinite.

## 7. Testing definiteness via determinants and leading principal minors

In the \(2\times2\) matrix case:

\[
H=
\begin{bmatrix}
a&b\\
b&c
\end{bmatrix}
\]

set:

\[
D=\det(H)=ac-b^2
\]

We have:

- \(D>0\) and \(a>0\): positive definite.
- \(D>0\) and \(a<0\): negative definite.
- \(D<0\): indefinite.
- \(D=0\): this test is inconclusive for positive or negative definiteness.

This is a quick check in two-variable problems.

### 7.1. Two-variable example

Consider:

\[
H=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

We have:

\[
D=2\cdot2-1^2=3>0
\]

and \(a=2>0\), so \(H\) is positive definite.

Consider:

\[
H=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

We have:

\[
D=-4<0
\]

so \(H\) is indefinite.

### 7.2. Sylvester's criterion

For a symmetric matrix \(H\in\mathbb R^{n\times n}\), let \(\Delta_k\) be the determinant of the top-left \(k\times k\) leading principal submatrix.

By Sylvester's criterion:

- \(H\) is positive definite if and only if:

\[
\boxed{\Delta_k>0,\quad k=1,\ldots,n}
\]

- \(H\) is negative definite if and only if:

\[
\boxed{(-1)^k\Delta_k>0,\quad k=1,\ldots,n}
\]

For positive semidefiniteness, all principal minors (not just the leading principal minors) must be nonnegative. The corresponding condition for negative semidefiniteness can be checked via \(-H\) being positive semidefinite.

For large matrices, eigendecomposition or Cholesky decomposition is usually more convenient than computing all principal minors.

## 8. Second-derivative test to classify stationary points

A point \(\mathbf x^*\) is a **stationary point** if:

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0}
\]

If \(f\) has continuous second-order derivatives near \(\mathbf x^*\), we examine the Hessian at that point.

### 8.1. Positive definite Hessian

If:

\[
H_f(\mathbf x^*)\succ0
\]

then:

\[
f(\mathbf x^*+\mathbf h)-f(\mathbf x^*)
=
\frac12\mathbf h^TH_f(\mathbf x^*)\mathbf h
+o(\|\mathbf h\|^2)
\]

is positive for all sufficiently small \(\mathbf h\ne0\). Therefore \(\mathbf x^*\) is a strict local minimum.

### 8.2. Negative definite Hessian

If:

\[
H_f(\mathbf x^*)\prec0
\]

then the second-order term is negative in every direction. The point \(\mathbf x^*\) is a strict local maximum.

### 8.3. Indefinite Hessian

If the Hessian has both positive and negative eigenvalues, there are directions in which the function increases and directions in which the function decreases when moving away from the stationary point. Therefore \(\mathbf x^*\) is a saddle point.

### 8.4. Semidefinite Hessian

If the Hessian is only positive semidefinite or negative semidefinite, the second-derivative test is inconclusive. Higher-order terms or direct analysis of the function must be examined.

Summary:

| Hessian at stationary point | Conclusion |
|---|---|
| Positive definite | Strict local minimum |
| Negative definite | Strict local maximum |
| Indefinite | Saddle point |
| Positive semidefinite | Inconclusive |
| Negative semidefinite | Inconclusive |
| Zero or singular Hessian | Usually requires examining higher orders |

## 9. Two-variable criterion

For \(f(x,y)\), a stationary point \((a,b)\) satisfies:

\[
f_x(a,b)=0,\qquad f_y(a,b)=0
\]

Set:

\[
D=f_{xx}(a,b)f_{yy}(a,b)-f_{xy}(a,b)^2
\]

If the second-order derivatives are continuous, the second-derivative test gives:

- \(D>0\) and \(f_{xx}(a,b)>0\): local minimum.
- \(D>0\) and \(f_{xx}(a,b)<0\): local maximum.
- \(D<0\): saddle point.
- \(D=0\): inconclusive.

### 9.1. Minimum example

Consider:

\[
f(x,y)=x^2+xy+y^2
\]

Gradient:

\[
\nabla f=
\begin{bmatrix}
2x+y\\
x+2y
\end{bmatrix}
\]

The stationary point is \((0,0)\). Hessian:

\[
H=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

We have \(D=3>0\), \(f_{xx}=2>0\), so the origin is a strict local minimum. Indeed:

\[
x^2+xy+y^2
=
\frac12(x+y)^2+\frac12(x^2+y^2)\ge0
\]

and equals 0 only at the origin.

### 9.2. Maximum example

Consider:

\[
f(x,y)=-x^2-y^2
\]

The gradient equals 0 at the origin. Hessian:

\[
H=
\begin{bmatrix}
-2&0\\
0&-2
\end{bmatrix}
\]

Both eigenvalues are negative, so the origin is a strict local maximum. At the same time this is also a global maximum.

### 9.3. Saddle point example

Consider:

\[
f(x,y)=x^2-y^2
\]

The origin is a stationary point and:

\[
H=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

Along the \(x\)-axis, the function increases away from the origin; along the \(y\)-axis, the function decreases. Therefore the origin is a saddle point.

### 9.4. Inconclusive test example

Consider:

\[
f(x,y)=x^2-y^4
\]

At the origin, the gradient equals 0 and the Hessian is:

\[
H_f(0,0)=
\begin{bmatrix}
2&0\\
0&0
\end{bmatrix}
\]

The Hessian is positive semidefinite. However:

- Along the line \(y=0\), \(f(x,0)=x^2\ge0\).
- Along the line \(x=0\), \(f(0,y)=-y^4\le0\).

There are positive and negative values depending on direction, so the origin is a saddle point. The second-order Hessian cannot detect this because the fourth-order term in \(y\) must be examined.

## 10. The Hessian and convexity of a function

A function \(f\) on a convex set \(C\) is called **convex** if for all \(\mathbf x,\mathbf y\in C\) and \(t\in[0,1]\):

\[
f(t\mathbf x+(1-t)\mathbf y)
\le
tf(\mathbf x)+(1-t)f(\mathbf y)
\]

If \(f\) is twice differentiable on an open convex domain, we have the Hessian criterion:

\[
\boxed{
f\text{ is convex}
\iff
H_f(\mathbf x)\succeq0
\text{ at every }\mathbf x\text{ in the domain}
}
\]

If the Hessian is positive definite at every point in the domain, \(f\) is strictly convex. This is a strong sufficient condition; a strictly convex function need not have a positive definite Hessian at every point.

Similarly:

\[
H_f(\mathbf x)\preceq0
\quad\forall\mathbf x
\]

is the criterion for concavity of a twice-differentiable function.

### 10.1. Convex function example

Consider:

\[
f(x,y)=x^2+2y^2
\]

Hessian:

\[
H=
\begin{bmatrix}
2&0\\
0&4
\end{bmatrix}
\]

is positive definite at every point. Therefore \(f\) is strictly convex and has a unique global minimum at \((0,0)\).

### 10.2. Nonconvex function example on the whole domain

Consider:

\[
f(x,y)=x^2-y^2
\]

The Hessian has one positive eigenvalue and one negative eigenvalue at every point. The function is neither convex nor concave on \(\mathbb R^2\).

### 10.3. Strong convexity

If there exists a constant \(m>0\) such that:

\[
\boxed{
H_f(\mathbf x)\succeq mI
}
\]

for all \(\mathbf x\) in the convex domain, then \(f\) is **strongly convex** with parameter \(m\).

This condition provides a uniform lower bound on curvature. It guarantees that an optimal solution, if it exists, is unique and often helps prove convergence rates of optimization algorithms.

If simultaneously:

\[
H_f(\mathbf x)\preceq LI
\]

then the curvature is bounded above by \(L\). This pair of conditions is commonly used to analyze gradient descent.

## 11. The Hessian in Newton's method

For the minimization problem:

\[
\min_{\mathbf x}f(\mathbf x)
\]

gradient descent updates along the negative gradient direction. Newton's method additionally uses the Hessian to adjust the step according to curvature.

Second-order Taylor expansion around \(\mathbf x\):

\[
m(\mathbf p)
=
f(\mathbf x)
+\nabla f(\mathbf x)^T\mathbf p
+\frac12\mathbf p^TH_f(\mathbf x)\mathbf p
\]

We find \(\mathbf p\) minimizing the quadratic model. If the Hessian is invertible and positive definite, setting the derivative with respect to \(\mathbf p\) to 0 gives:

\[
\nabla f(\mathbf x)+H_f(\mathbf x)\mathbf p=\mathbf0
\]

Which yields the Newton step:

\[
\boxed{
\mathbf p_N=-H_f(\mathbf x)^{-1}\nabla f(\mathbf x)
}
\]

Update:

\[
\boxed{
\mathbf x_{new}
=
\mathbf x-H_f(\mathbf x)^{-1}\nabla f(\mathbf x)
}
\]

In implementation, we usually solve the system:

\[
H_f(\mathbf x)\mathbf p=-\nabla f(\mathbf x)
\]

instead of explicitly computing the inverse.

### 11.1. Newton example for a quadratic function

Consider:

\[
f(\mathbf x)=\frac12\mathbf x^TQ\mathbf x-\mathbf b^T\mathbf x
\]

with \(Q\) symmetric positive definite. Then:

\[
\nabla f(\mathbf x)=Q\mathbf x-\mathbf b,\qquad
H_f(\mathbf x)=Q
\]

The Newton step solves:

\[
Q\mathbf p=-(Q\mathbf x-\mathbf b)
\]

so:

\[
\mathbf x+\mathbf p=Q^{-1}\mathbf b
\]

Newton goes straight to the optimal solution in one step for this quadratic function if the system is solved accurately.

### 11.2. Why does Newton need curvature information?

If a direction has large curvature, the same step along that direction can change the function very strongly. If curvature is small, a different step is needed to achieve appropriate progress.

The Hessian adjusts the step along the eigendirections:

- Directions with large eigenvalues are scaled down more strongly.
- Directions with small eigenvalues can produce larger steps.
- If the Hessian has negative eigenvalues, the quadratic model is nonconvex and the standard Newton step may not be a descent direction.

In nonconvex problems, modified Newton, trust region, damping, or line search methods are typically used to control the step.

## 12. The Hessian and condition number

If the Hessian is positive definite, the condition number in the spectral norm is:

\[
\boxed{
\kappa(H)=
\frac{\lambda_{\max}(H)}
{\lambda_{\min}(H)}
}
\]

with \(\lambda_{\min}>0\).

A large condition number indicates that curvature varies greatly across different directions. Level curves can be very flat and elongated, causing fixed-step gradient descent to progress slowly or oscillate.

If the Hessian is nearly singular, the smallest eigenvalue is close to 0 and the condition number is large. The Newton step can become very large along the corresponding direction while also being sensitive to numerical errors.

### 12.1. Geometric example

Consider the quadratic function:

\[
f(x,y)=100x^2+y^2
\]

Hessian:

\[
H=
\begin{bmatrix}
200&0\\
0&2
\end{bmatrix}
\]

The eigenvalues are 200 and 2, so:

\[
\kappa(H)=100
\]

The level curves are ellipses elongated along the \(y\)-axis. Gradient descent can zigzag between the two sides of the valley if the learning rate is not chosen appropriately.

## 13. The Hessian in least squares problems

Consider the squared loss function:

\[
f(\mathbf x)=\frac12\|A\mathbf x-\mathbf b\|_2^2
\]

Expanding:

\[
f(\mathbf x)
=
\frac12(A\mathbf x-\mathbf b)^T(A\mathbf x-\mathbf b)
\]

Gradient:

\[
\boxed{
\nabla f(\mathbf x)=A^T(A\mathbf x-\mathbf b)
}
\]

Hessian:

\[
\boxed{
H_f(\mathbf x)=A^TA
}
\]

The Hessian does not depend on \(\mathbf x\) and is always positive semidefinite because:

\[
\mathbf h^TA^TA\mathbf h
=
\|A\mathbf h\|_2^2\ge0
\]

If the columns of \(A\) are linearly independent, \(A^TA\) is positive definite. Then the loss function has a unique minimum. If the columns are dependent, the Hessian is singular and the optimal solution may not be unique.

This is a direct connection between the Hessian, matrix rank, and uniqueness of the least squares solution.

## 14. Hessian-vector product

When the number of variables is very large, storing the entire Hessian takes \(O(n^2)\) memory. However, some algorithms only need the product:

\[
H_f(\mathbf x)\mathbf v
\]

with a vector \(\mathbf v\), called the **Hessian-vector product** (HVP).

HVP can be computed using automatic differentiation without forming the full Hessian matrix. One way to view it is:

\[
H_f(\mathbf x)\mathbf v
=
\nabla\left(
\nabla f(\mathbf x)^T\mathbf v
\right)
\]

when \(\mathbf v\) is treated as constant during the gradient differentiation.

HVP is useful in:

- Newton-CG and Krylov methods.
- Optimizing neural networks with large parameter counts.
- Finding directions of negative curvature.
- Estimating the largest or smallest eigenvalues.
- Second-order sensitivity analysis.

This approach reduces \(n\times n\) storage demands, though computational cost still depends on the model and differentiation method.

## 15. Computing the Hessian via finite differences and automatic differentiation

### 15.1. Finite differences

Second-order derivatives can be approximated via finite differences. For a small step \(h\):

\[
\frac{\partial^2f}{\partial x_i^2}
\approx
\frac{
f(\mathbf x+h\mathbf e_i)
-2f(\mathbf x)
+f(\mathbf x-h\mathbf e_i)
}{h^2}
\]

Mixed derivatives can be approximated by:

\[
\begin{aligned}
\frac{\partial^2f}{\partial x_i\partial x_j}
\approx\frac{1}{4h_ih_j}\big[&
f(\mathbf x+h_i\mathbf e_i+h_j\mathbf e_j)\\
-&f(\mathbf x+h_i\mathbf e_i-h_j\mathbf e_j)\\
-&f(\mathbf x-h_i\mathbf e_i+h_j\mathbf e_j)\\
+&f(\mathbf x-h_i\mathbf e_i-h_j\mathbf e_j)
\big]
\end{aligned}
\]

Finite differences are easy to implement but suffer from truncation error and rounding error. Choosing too large a step makes the approximation inaccurate; choosing too small a step can cause subtraction of nearly equal numbers to amplify floating-point errors.

### 15.2. Automatic differentiation

Automatic differentiation (AD) applies the chain rule on a computation graph to compute derivatives to the arithmetic precision of elementary operations.

One can compute:

- Gradients via reverse mode or forward mode.
- The Hessian by differentiating the gradient.
- HVP by combining forward and reverse mode without storing the entire Hessian.

AD differs from finite differences: it does not approximate derivatives by taking differences of function values at nearby points. However, it is still subject to floating-point precision and computation graph cost.

### 15.3. Complexity

A full Hessian has \(n^2\) entries. Depending on structure and algorithms:

- Dense storage requires \(O(n^2)\) memory.
- Dense matrix decomposition typically costs \(O(n^3)\).
- Computing all second-order derivatives can be much more expensive than computing only the gradient.
- HVP can avoid storing the full Hessian and is suitable for large problems.

If the Hessian is sparse, sparse structure should be exploited to reduce memory and time.

## 16. Linear transformations and the Hessian

Consider a linear change of variables:

\[
\mathbf x=A\mathbf z+\mathbf b
\]

and the composite function:

\[
g(\mathbf z)=f(A\mathbf z+\mathbf b)
\]

Gradient:

\[
\nabla g(\mathbf z)=A^T\nabla f(A\mathbf z+\mathbf b)
\]

Hessian:

\[
\boxed{
H_g(\mathbf z)=A^TH_f(A\mathbf z+\mathbf b)A
}
\]

This formula shows how the Hessian transforms when coordinates are transformed. If \(A\) is invertible, positive definiteness, negative definiteness, and the inertia (numbers of positive, negative, and zero eigenvalues) of the quadratic form are preserved according to Sylvester's law of inertia.

For a nonlinear change of variables, the Hessian generally also has terms involving the gradient and second-order derivatives of the transformation. One cannot mechanically apply the formula \(A^THA\) to every nonlinear coordinate change.

## 17. Distinguishing the Hessian from geometric curvature of a surface

The Hessian describes the second-order derivatives of a function with respect to input coordinates. It is commonly called curvature information in optimization, but the eigenvalues of the Hessian are not always the principal curvatures in the differential-geometric sense of the graph surface.

For the graph surface:

\[
z=f(x,y)
\]

geometric curvature also depends on the gradient and the metric of the surface. At a point where:

\[
\nabla f(x,y)=\mathbf0
\]

the tangent plane is horizontal; at that point, the eigenvalues of the Hessian correspond to the signed principal curvatures, depending on the choice of normal direction. At a general point, one must normalize by the first fundamental form to compute principal curvatures.

In optimization, when saying the Hessian gives curvature, we are referring to second-order derivatives along directions in parameter space. This is the appropriate information for analyzing variation of the objective function.

## 18. Procedure for Hessian analysis

When given a multivariable function and asked to classify stationary points or evaluate curvature, perform:

1. **Identify the domain and smoothness:** check whether the function has second-order partial derivatives on the domain under consideration.
2. **Compute the gradient:** solve \(\nabla f(\mathbf x)=\mathbf0\) to find stationary points inside the domain.
3. **Compute the general Hessian:** take all second-order partial derivatives.
4. **Substitute each stationary point:** evaluate the Hessian matrix at each point.
5. **Check symmetry:** if the function is \(C^2\), mixed derivatives must be equal.
6. **Classify the matrix:** use eigenvalues, leading principal minors, Sylvester's criterion, or the quadratic form.
7. **Conclude:** identify minimum, maximum, saddle point, or inconclusive case.
8. **If semidefinite:** examine higher-order terms or test the function directly along directions.
9. **If analyzing convexity:** check the Hessian across the entire convex domain, not just at one stationary point.
10. **If computing numerically:** consider conditioning, pivoting, sparsity, and derivative errors.
11. **Interpret applications:** connect signs and magnitudes of eigenvalues with curvature, sensitivity, and optimization steps.

### 18.1. Table for choosing a test

| Goal | Method |
|---|---|
| Compute second derivatives | Analytic differentiation or AD |
| Classify \(2\times2\) Hessian | Determinant \(D\) and \(f_{xx}\) |
| Classify general Hessian | Signs of eigenvalues |
| Test positive/negative definiteness | Sylvester's criterion or Cholesky decomposition |
| Evaluate curvature along a direction | \(\mathbf u^TH\mathbf u\) |
| Analyze convexity on a domain | Check Hessian PSD at every point |
| Second-order optimization | Solve \(H\mathbf p=-\nabla f\) |
| Very large problems | HVP, Newton-CG, or sparse matrix methods |

## 19. Common mistakes

1. **Confusing the Hessian with the gradient:** the gradient is a vector of first-order derivatives; the Hessian is a matrix of second-order derivatives.
2. **Omitting mixed derivatives:** the Hessian must include both \(f_{xy}\) and \(f_{yx}\).
3. **Reversing derivative indices inconsistently:** clearly state that row \(i\), column \(j\) is differentiation with respect to \(x_i,x_j\).
4. **Assuming the Hessian is always symmetric:** symmetry requires suitable smoothness conditions, such as continuous second-order derivatives.
5. **Classifying a point before checking that the gradient is 0:** the second-order extremum test at a stationary point requires \(\nabla f=0\) for interior points.
6. **Checking only \(f_{xx}\) and \(f_{yy}\):** mixed derivatives can change the sign of the quadratic form.
7. **Drawing conclusions from determinant \(D=0\):** this case is inconclusive; higher orders must be examined.
8. **Confusing PSD with PD:** semidefiniteness allows directions with zero curvature; it does not guarantee a strict extremum.
9. **Using the Hessian at one point to conclude global convexity:** convexity requires the Hessian to be PSD on the entire convex domain.
10. **Treating Hessian eigenvalues as always being principal geometric curvatures of the surface:** this holds directly only in special cases such as points on a graph surface where the gradient is 0.
11. **Inverting the Hessian unnecessarily:** to find the Newton step, solve a linear system rather than computing an explicit inverse.
12. **Ignoring an ill-conditioned Hessian:** very small eigenvalues make the Newton step sensitive to noise.
13. **Using finite differences with an arbitrary step:** too large or too small a step can make derivative approximations inaccurate.
14. **Storing a dense Hessian for very large models:** consider Hessian-vector products and sparse structure.

## 20. Self-check exercises

**Exercise 1.** Define the Hessian matrix of \(f:\mathbb R^n\to\mathbb R\).

**Answer:** The Hessian is the \(n\times n\) matrix containing all second-order partial derivatives:

\[
(H_f)_{ij}=\frac{\partial^2f}{\partial x_i\partial x_j}
\]

**Exercise 2.** Compute the Hessian of:

\[
f(x,y)=x^2+3xy+2y^2
\]

**Answer:**

\[
H_f=
\begin{bmatrix}
2&3\\
3&4
\end{bmatrix}
\]

**Exercise 3.** How is the second-order directional derivative along unit direction \(\mathbf u\) computed?

**Answer:**

\[
D_{\mathbf u}^2f(\mathbf x)=
\mathbf u^TH_f(\mathbf x)\mathbf u
\]

**Exercise 4.** A symmetric Hessian with all positive eigenvalues belongs to which type?

**Answer:** Positive definite.

**Exercise 5.** At a stationary point, what does a negative definite Hessian imply?

**Answer:** That point is a strict local maximum if the function is sufficiently smooth.

**Exercise 6.** For a two-variable Hessian, if \(D=f_{xx}f_{yy}-f_{xy}^2<0\), what is the stationary point?

**Answer:** A saddle point.

**Exercise 7.** If the Hessian at a stationary point is positive semidefinite, can one conclude a strict minimum?

**Answer:** No. The second-derivative test is inconclusive; higher orders or direct analysis must be examined.

**Exercise 8.** What is the Hessian condition for a twice-differentiable function to be convex on a convex domain?

**Answer:** The Hessian must be positive semidefinite at every point in the domain.

**Exercise 9.** Write the Newton step for minimizing a twice-differentiable function.

**Answer:** Solve the system:

\[
H_f(\mathbf x)\mathbf p=-\nabla f(\mathbf x)
\]

and update \(\mathbf x_{new}=\mathbf x+\mathbf p\), if the step is accepted.

**Exercise 10.** For \(f(\mathbf x)=\frac12\|A\mathbf x-\mathbf b\|^2\), what is the Hessian?

**Answer:**

\[
H_f=A^TA
\]

and it is always positive semidefinite.

**Exercise 11.** Why is HVP useful in problems with many parameters?

**Answer:** It computes \(H\mathbf v\) without storing the full Hessian matrix, reducing memory requirements for second-order optimization methods.

## Conclusion

The Hessian matrix gathers the second-order partial derivatives and describes the second-order variation of a multivariable function. Through Taylor expansion, the quadratic form \(\mathbf h^TH\mathbf h\) indicates curvature along each direction. For a symmetric Hessian, the eigenvalues identify the principal curvature directions and their signs classify the matrix as positive definite, negative definite, semidefinite, or indefinite.

At a stationary point, a positive definite Hessian yields a strict local minimum, a negative definite one yields a strict local maximum, and an indefinite one yields a saddle point. Semidefinite cases require further analysis. Across an entire convex domain, a positive semidefinite Hessian is the criterion for convexity of a twice-differentiable function.

The Hessian is the foundation of Newton's method, conditioning analysis, least squares, and large-scale optimization. When applying it, check for stationary points, compute mixed derivatives accurately, distinguish coordinate curvature from geometric surface curvature, and account for computational cost as well as numerical errors.
