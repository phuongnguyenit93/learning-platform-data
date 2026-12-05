# First-order and second-order optimality conditions

Optimization is the process of finding the largest or smallest value of an objective function. In computer science, an objective function can represent latency, computational cost, memory consumption, prediction error, or model loss. To determine whether a point is an optimal solution, we need mathematical conditions to identify candidate points and classify them.

**First-order** conditions are based on derivatives or gradients. **Second-order** conditions examine curvature through the second derivative or the Hessian matrix. First-order conditions typically help find stationary points; second-order conditions help distinguish minima, maxima, and saddle points. One must distinguish necessary conditions from sufficient conditions: a point satisfying a necessary condition may still fail to be an extremum.

## 1. Extremum problems and local extrema

Given an objective function:

\[
f:D\to\mathbb{R},
\]

where \(D\) is the domain. We want to find points that make f attain its minimum or maximum value.

A point \(\mathbf{x}^*\in D\) is a **local minimum** if there exists \(\varepsilon>0\) such that:

\[
f(\mathbf{x}^*)\leq f(\mathbf{x})
\]

for all \(\mathbf{x}\in D\) satisfying \(\|\mathbf{x}-\mathbf{x}^*\|<\varepsilon\).

If the inequality is strict for all \(\mathbf{x}\neq\mathbf{x}^*\) sufficiently close, we have a strict local minimum.

Similarly, \(\mathbf{x}^*\) is a **local maximum** if:

\[
f(\mathbf{x}^*)\geq f(\mathbf{x})
\]

in a neighborhood of that point within the domain D.

If the inequality holds for all points in the entire domain D, we call it a global minimum or global maximum. A local extremum only compares with nearby points; a global extremum compares with all feasible points.

### Examples

Consider:

\[
f(x)=x^2.
\]

The point \(x=0\) is a strict local minimum and is also a global minimum because \(x^2\geq0\) for all x.

With:

\[
g(x)=-(x-2)^2+5,
\]

the point \(x=2\) is a strict local maximum and global maximum.

## 2. Critical points and stationary points

For a differentiable single-variable function, an interior point of the domain where:

\[
f'(x^*)=0
\]

is called a **stationary point**. In many references, the term critical point is used more broadly, including both points where the derivative is 0 and points where the derivative does not exist while the function is still defined.

For a differentiable multivariable function \(f:\mathbb{R}^n\to\mathbb{R}\), the gradient is:

\[
\nabla f(\mathbf{x})=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}.
\]

A stationary point is a point satisfying:

\[
\boxed{\nabla f(\mathbf{x}^*)=\mathbf{0}}.
\]

In other words, all first-order partial derivatives at that point equal 0.

Not every stationary point is an extremum. A stationary point can be a minimum, a maximum, a saddle point, or a point with more complex flat behavior.

## 3. First-order condition in one variable

Fermat's theorem states: if f has a local extremum at \(x^*\), \(x^*\) lies in the interior of the domain, and f is differentiable there, then:

\[
\boxed{f'(x^*)=0}.
\]

This is the **first-order necessary condition**, not a sufficient condition.

### Why must the derivative equal 0?

Suppose \(x^*\) is a local minimum and f is differentiable there. For sufficiently small h:

\[
f(x^*+h)-f(x^*)\geq0.
\]

If \(h>0\), the difference quotient satisfies:

\[
\frac{f(x^*+h)-f(x^*)}{h}\geq0.
\]

If \(h<0\), the difference quotient is non-positive. Since the two-sided limit exists and is equal because f is differentiable, the derivative is both non-negative and non-positive, so:

\[
f'(x^*)=0.
\]

A similar argument applies to a local maximum.

### Example: A stationary point is not necessarily an extremum

With:

\[
f(x)=x^3,
\qquad f'(x)=3x^2.
\]

We have \(f'(0)=0\), but the function increases through 0. This point is neither a maximum nor a minimum; it is an inflection point with a horizontal tangent.

Another example:

\[
g(x)=|x|.
\]

The function attains a minimum at \(x=0\), but the derivative does not exist there. Thus, the condition \(f'(x^*)=0\) does not cover extrema at non-differentiable points.

## 4. First-order condition in multiple variables

Suppose f is differentiable on an open region containing \(\mathbf{x}^*\). If f attains a local minimum or local maximum at \(\mathbf{x}^*\), then:

\[
\boxed{\nabla f(\mathbf{x}^*)=\mathbf{0}}.
\]

This is the first-order necessary condition for an interior extremum.

### Directional argument

For any unit vector \(\mathbf{u}\), consider the single-variable function:

\[
\phi(t)=f(\mathbf{x}^*+t\mathbf{u}).
\]

If \(\mathbf{x}^*\) is a local minimum of f in an open region, then \(t=0\) is a local minimum of \(\phi\). By Fermat's theorem:

\[
\phi'(0)=0.
\]

By the chain rule:

\[
\phi'(0)=\nabla f(\mathbf{x}^*)\cdot\mathbf{u}.
\]

Since this holds for every direction \(\mathbf{u}\), the gradient must be the zero vector.

### Example

Given:

\[
f(x,y)=x^2+2xy+3y^2-4x+2y.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+2y-4\\
2x+6y+2
\end{bmatrix}.
\]

Stationary points satisfy the system:

\[
\begin{cases}
2x+2y-4=0,\\
2x+6y+2=0.
\end{cases}
\]

Simplifying:

\[
\begin{cases}
x+y=2,\\
x+3y=-1.
\end{cases}
\]

Subtracting the two equations gives \(2y=-3\), so \(y=-3/2\), \(x=7/2\). This is the candidate point to be classified using second-order conditions.

## 5. First-order conditions do not guarantee an extremum

A zero gradient only indicates that the linear approximation has no first-order change at that point. To understand the function's behavior in a neighborhood, one must examine higher-order terms.

Three examples in two variables:

**Minimum:**

\[
f(x,y)=x^2+y^2.
\]

The gradient equals 0 at \((0,0)\), and this is a strict minimum.

**Maximum:**

\[
g(x,y)=-x^2-y^2.
\]

The gradient equals 0 at \((0,0)\), but this is a strict maximum.

**Saddle point:**

\[
h(x,y)=x^2-y^2.
\]

The gradient equals 0 at \((0,0)\). On the line y=0, the function is non-negative; on the line x=0, the function is non-positive. Because the function takes both positive and negative values depending on the direction away from the origin, this point is not an extremum.

Therefore, curvature information is needed to classify stationary points.

## 6. Second derivative in one variable

The second derivative is the derivative of the derivative:

\[
f''(x)=\frac{d}{dx}f'(x).
\]

It describes how the slope changes. If \(f''(x)>0\) on an interval, the graph is concave up (convex) on that interval; if \(f''(x)<0\), the graph is concave down (concave).

At a stationary point \(x^*\), if f is twice differentiable in a neighborhood:

- If \(f''(x^*)>0\), \(x^*\) is a strict local minimum.
- If \(f''(x^*)<0\), \(x^*\) is a strict local maximum.
- If \(f''(x^*)=0\), the second-order test is inconclusive.

The conditions \(f''(x^*)\geq0\) at a minimum and \(f''(x^*)\leq0\) at a maximum are necessary conditions when the second derivative exists.

## 7. Second-derivative test: examples

### Minimum example

Given:

\[
f(x)=x^2-6x+11.
\]

We have:

\[
f'(x)=2x-6.
\]

Stationary point \(x^*=3\). Second derivative:

\[
f''(x)=2>0.
\]

Thus \(x=3\) is a strict local minimum. Since this is a quadratic function with a positive \(x^2\) coefficient, it is also a global minimum.

### Maximum example

Given:

\[
g(x)=-2x^2+8x-1.
\]

We have:

\[
g'(x)=-4x+8=0
\quad\Longrightarrow\quad x^*=2.
\]

Because:

\[
g''(x)=-4<0,
\]

\(x=2\) is a strict local maximum and also a global maximum.

### Inconclusive test example

With:

\[
h(x)=x^4,
\]

we have \(h'(0)=0\) and \(h''(0)=0\). The second-order test is inconclusive, but since \(x^4\geq0\) and equals 0 only at x=0, this is still a strict minimum.

With \(q(x)=x^3\), we also have \(q'(0)=q''(0)=0\), but 0 is not an extremum. The two examples show that the case where the second derivative equals 0 requires further analysis.

## 8. The Hessian matrix

For a twice-differentiable function \(f:\mathbb{R}^n\to\mathbb{R}\), the **Hessian matrix** is the matrix of second-order partial derivatives:

\[
\boxed{
H_f(\mathbf{x})=
\begin{bmatrix}
\frac{\partial^2 f}{\partial x_1^2}
&
\frac{\partial^2 f}{\partial x_1\partial x_2}
&\cdots&
\frac{\partial^2 f}{\partial x_1\partial x_n}\\
\frac{\partial^2 f}{\partial x_2\partial x_1}
&
\frac{\partial^2 f}{\partial x_2^2}
&\cdots&
\frac{\partial^2 f}{\partial x_2\partial x_n}\\
\vdots&\vdots&\ddots&\vdots\\
\frac{\partial^2 f}{\partial x_n\partial x_1}
&
\frac{\partial^2 f}{\partial x_n\partial x_2}
&\cdots&
\frac{\partial^2 f}{\partial x_n^2}
\end{bmatrix}
}.
\]

If the second-order partial derivatives are continuous in a neighborhood, the mixed partial derivatives are equal:

\[
\frac{\partial^2 f}{\partial x_i\partial x_j}
=
\frac{\partial^2 f}{\partial x_j\partial x_i}.
\]

Then the Hessian is a symmetric matrix.

With two variables:

\[
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{yx}&f_{yy}
\end{bmatrix}.
\]

The Hessian describes curvature along multiple directions, including interactions between variables. The off-diagonal entries capture mixed effects when changing two coordinates simultaneously.

## 9. Second-order Taylor expansion and meaning of the Hessian

Near a point \(\mathbf{x}^*\), if f is sufficiently smooth, the second-order Taylor expansion has the form:

\[
\begin{aligned}
f(\mathbf{x}^*+\mathbf{h})
=&f(\mathbf{x}^*)
+\nabla f(\mathbf{x}^*)^T\mathbf{h}\\
&+\frac12\mathbf{h}^TH_f(\mathbf{x}^*)\mathbf{h}
+o(\|\mathbf{h}\|_2^2).
\end{aligned}
\]

If \(\mathbf{x}^*\) is a stationary point, the linear term equals 0:

\[
f(\mathbf{x}^*+\mathbf{h})-f(\mathbf{x}^*)
=\frac12\mathbf{h}^TH_f(\mathbf{x}^*)\mathbf{h}
+o(\|\mathbf{h}\|_2^2).
\]

Therefore, the sign of the quadratic form:

\[
Q(\mathbf{h})=\mathbf{h}^TH_f(\mathbf{x}^*)\mathbf{h}
\]

gives the second-order curvature along the direction \(\mathbf{h}\). This is the basis of the second-order extremum test.

## 10. Positive definite, negative definite, and indefinite

For a symmetric matrix H:

- **Positive definite:**

\[
\mathbf{v}^TH\mathbf{v}>0
\quad\text{for all }\mathbf{v}\neq\mathbf{0}.
\]

- **Negative definite:**

\[
\mathbf{v}^TH\mathbf{v}<0
\quad\text{for all }\mathbf{v}\neq\mathbf{0}.
\]

- **Positive semidefinite:**

\[
\mathbf{v}^TH\mathbf{v}\geq0
\quad\text{for all }\mathbf{v}.
\]

- **Negative semidefinite:**

\[
\mathbf{v}^TH\mathbf{v}\leq0
\quad\text{for all }\mathbf{v}.
\]

- **Indefinite:** there exist vectors \(\mathbf{v}\) making the quadratic form positive and other vectors making it negative.

For a symmetric matrix, these properties correspond to the signs of its eigenvalues:

| Matrix type | Eigenvalue condition |
|---|---|
| Positive definite | Every eigenvalue is positive |
| Negative definite | Every eigenvalue is negative |
| Positive semidefinite | Every eigenvalue is non-negative |
| Negative semidefinite | Every eigenvalue is non-positive |
| Indefinite | Has both positive and negative eigenvalues |

## 11. Second-order conditions for multivariable extrema

Suppose f is twice differentiable in a neighborhood of a stationary point \(\mathbf{x}^*\), and the Hessian is continuous enough to apply the second-order Taylor expansion.

### Local minimum

- If \(\mathbf{x}^*\) is a local minimum, the Hessian there must be **positive semidefinite**:

\[
H_f(\mathbf{x}^*)\succeq0.
\]

This is the second-order necessary condition.

- If the Hessian is **positive definite**:

\[
H_f(\mathbf{x}^*)\succ0,
\]

then \(\mathbf{x}^*\) is a strict local minimum. This is the second-order sufficient condition.

### Local maximum

- If \(\mathbf{x}^*\) is a local maximum, the Hessian must be negative semidefinite:

\[
H_f(\mathbf{x}^*)\preceq0.
\]

- If the Hessian is negative definite:

\[
H_f(\mathbf{x}^*)\prec0,
\]

then \(\mathbf{x}^*\) is a strict local maximum.

### Saddle point

If the Hessian is indefinite, there exists a direction along which the function curves upward and another direction along which the function curves downward. Then the stationary point is a saddle point, neither a local minimum nor a local maximum.

### Semidefinite case

If the Hessian is only positive semidefinite or negative semidefinite, the second-order test is in general not enough to conclude. Higher-order terms may determine the behavior of the function.

## 12. Hessian test in two variables

For a function \(f(x,y)\), the symmetric Hessian has the form:

\[
H=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{xy}&f_{yy}
\end{bmatrix}.
\]

Define the Hessian determinant:

\[
\boxed{D=f_{xx}f_{yy}-f_{xy}^2}.
\]

At a stationary point:

- If \(D>0\) and \(f_{xx}>0\), that point is a strict local minimum.
- If \(D>0\) and \(f_{xx}<0\), that point is a strict local maximum.
- If \(D<0\), that point is a saddle point.
- If \(D=0\), the test is inconclusive.

This is the reduced form of the definiteness test for an order-2 symmetric matrix. The condition \(D>0\) indicates that the two eigenvalues have the same sign; the sign of \(f_{xx}\) determines whether they are both positive or both negative.

If \(D=0\), one must not automatically conclude it is a saddle point. One needs to examine higher-order terms or directly compare function values in a neighborhood.

## 13. Examples of classification using the Hessian

### Example A: Strict minimum

Given:

\[
f(x,y)=x^2+3y^2.
\]

Gradient:

\[
\nabla f=
\begin{bmatrix}2x\\6y\end{bmatrix}.
\]

The only stationary point is \((0,0)\). Hessian:

\[
H=
\begin{bmatrix}
2&0\\
0&6
\end{bmatrix}.
\]

The two eigenvalues are 2 and 6, both positive. The Hessian is positive definite, so \((0,0)\) is a strict local minimum. Since \(f(x,y)\geq0\) for all x,y, this is also a global minimum.

### Example B: Strict maximum

Given:

\[
g(x,y)=-2x^2-y^2.
\]

The stationary point is \((0,0)\), Hessian:

\[
H_g=
\begin{bmatrix}
-4&0\\
0&-2
\end{bmatrix}.
\]

Both eigenvalues are negative. The Hessian is negative definite, so g attains a strict local maximum at the origin. Since \(g(x,y)\leq0\), it is also a global maximum.

### Example C: Saddle point

Given:

\[
h(x,y)=x^2-4y^2.
\]

The gradient equals 0 at the origin. Hessian:

\[
H_h=
\begin{bmatrix}
2&0\\
0&-8
\end{bmatrix}.
\]

One eigenvalue is positive and one is negative, so the Hessian is indefinite. The origin is a saddle point.

### Example D: Inconclusive second-order test

Given:

\[
q(x,y)=x^4+y^4.
\]

The gradient equals 0 at the origin and the Hessian at the origin is the zero matrix. The Hessian is positive semidefinite but not positive definite. Even so:

\[
q(x,y)\geq0
\]

and equals 0 only at \((0,0)\), so the origin is a strict minimum. We must examine the higher-order expression directly to conclude.

## 14. Sylvester's criterion

When the Hessian is symmetric, definiteness can be tested using the leading principal minors instead of computing all eigenvalues.

Let \(\Delta_k\) be the determinant of the order-k submatrix in the upper-left corner of H.

**Sylvester's criterion for positive definiteness:**

\[
\boxed{
H\succ0
\iff
\Delta_k>0,\quad k=1,\ldots,n.
}
\]

**Criterion for negative definiteness:**

\[
\boxed{
H\prec0
\iff
(-1)^k\Delta_k>0,\quad k=1,\ldots,n.
}
\]

For an order-2 matrix:

\[
H=
\begin{bmatrix}a&b\\b&c\end{bmatrix},
\]

we have \(\Delta_1=a\), \(\Delta_2=ac-b^2\). Therefore:

- Positive definite when \(a>0\) and \(ac-b^2>0\).
- Negative definite when \(a<0\) and \(ac-b^2>0\).

Sylvester's criterion is used for symmetric matrices. If the Hessian is not symmetric because the mixed derivatives are discontinuous or do not exist, one must not apply this criterion mechanically; one needs to examine differentiability conditions and the structure of the function.

## 15. Global extrema and convexity

Checking the gradient and Hessian at a single point mainly provides local information. To infer global optimality, we need additional structure of the function and domain.

A function f on a convex domain is called **convex** if for all \(\mathbf{x},\mathbf{y}\) in the domain and \(t\in[0,1]\):

\[
f(t\mathbf{x}+(1-t)\mathbf{y})
\leq tf(\mathbf{x})+(1-t)f(\mathbf{y}).
\]

If f is differentiable and the domain is convex, every stationary point of a convex function is a global minimum. If f is strictly convex, the global minimum, if it exists, is unique.

For a twice-differentiable function on an open convex domain:

- A positive semidefinite Hessian at every point is a sufficient condition for f to be convex.
- A positive definite Hessian at every point is a sufficient condition for f to be strictly convex.
- A negative semidefinite Hessian at every point is a sufficient condition for f to be concave.

These are conditions across the entire domain under consideration, stronger than a Hessian condition at a single stationary point. A Hessian that is positive definite at just one point suffices for a strict local minimum, but does not by itself prove a global minimum.

## 16. Domains with boundaries and constrained problems

The zero-gradient condition is stated for extrema lying in the interior of an open domain. If a solution lies on the boundary, the gradient can be nonzero.

Example:

\[
f(x)=x,\qquad D=[0,1].
\]

The function attains its global minimum at \(x=0\), but \(f'(0)=1\neq0\). The point 0 is the left boundary of the domain, so Fermat's theorem for interior points does not apply.

When optimizing on a domain with a boundary or with constraints, one needs to consider feasible directions. For equality or inequality constraints, commonly used tools include:

- Lagrange multipliers for equality constraints.
- Karush–Kuhn–Tucker (KKT) conditions for suitably constrained problems.
- Second-order conditions on feasible directions or the tangent space.

One should not solve a constrained problem merely by setting the gradient of the objective function to 0 if the optimal point can lie on the boundary.

## 17. Procedure for finding and classifying extrema

For an unconstrained optimization problem with a sufficiently smooth function:

1. **Identify the domain:** state the domain clearly and examine boundary points if any.
2. **Compute the gradient:** find the first-order partial derivatives.
3. **Solve the stationary-point system:** solve \(\nabla f(\mathbf{x})=\mathbf{0}\).
4. **Check non-differentiable points:** if the function is not differentiable at a point, that point can still be an extremum candidate.
5. **Compute the Hessian:** compute the second-order partial derivatives and substitute each stationary point into the matrix.
6. **Classify:** examine eigenvalues, principal minors, or the appropriate second-order criterion.
7. **Handle inconclusive cases:** if the Hessian is semidefinite or degenerate, examine higher-order terms, test paths, or the definition of an extremum.
8. **Compare function values:** if global extrema on a closed and bounded domain are needed, compare interior candidates with boundary candidates.
9. **Check assumptions:** verify differentiability, continuity of derivatives, and domain conditions before applying theorems.

## 18. Connection to optimization algorithms

### Gradient descent

For a loss function f, one gradient descent step is:

\[
\mathbf{x}_{k+1}
=\mathbf{x}_k-\eta\nabla f(\mathbf{x}_k),
\]

where \(\eta>0\) is the learning rate. The gradient gives the direction of steepest local descent in Euclidean geometry, while the first-order condition identifies the stationary points toward which the algorithm may head.

A zero gradient does not guarantee that the algorithm has found a minimum. If a stationary point is a saddle point or a maximum, one must examine curvature and how the algorithm handles it.

### Newton's method for optimization

When the Hessian is invertible, the Newton step for an unconstrained problem typically has the form:

\[
\boxed{
\mathbf{x}_{k+1}
=\mathbf{x}_k-H_f(\mathbf{x}_k)^{-1}
\nabla f(\mathbf{x}_k)
}.
\]

In implementation, one should solve the linear system:

\[
H_f(\mathbf{x}_k)\mathbf{p}_k
=-\nabla f(\mathbf{x}_k)
\]

to find the step \(\mathbf{p}_k\), rather than computing the inverse explicitly.

If the Hessian is positive definite, the quadratic model curves upward and the Newton step can be a local descent direction near the solution. If the Hessian is indefinite, a pure Newton step is not necessarily a descent direction; practical methods may use line search, trust region, or Hessian modification.

### Curvature and conditioning

The eigenvalues of the Hessian describe curvature along the principal directions. If a positive eigenvalue is very small or the ratio between the largest and smallest eigenvalues is very high, the problem can be ill-conditioned. Then an optimization algorithm may progress slowly or be sensitive to numerical errors.

## 19. Common mistakes

- **Treating a zero gradient as sufficient to conclude a minimum:** it is only a necessary condition at an interior point where the function is differentiable.
- **Confusing necessary conditions with sufficient conditions:** a positive semidefinite Hessian is a necessary condition at a minimum, but not yet sufficient to conclude a minimum.
- **Ignoring non-differentiable points:** the absolute value function has a minimum at a point where the derivative does not exist.
- **Using the second-order test when the second derivative does not exist:** smoothness assumptions must be checked first.
- **Assuming a Hessian with a positive determinant is always positive definite:** for an order-2 matrix one must also check the sign of the first diagonal entry.
- **Drawing a conclusion when the Hessian determinant is 0:** this case cannot be resolved by the second-order test alone.
- **Confusing local extrema with global extrema:** one additionally needs convexity, domain properties, or global comparison.
- **Ignoring the boundary of the domain:** an optimal point may lie on the boundary even when the gradient is nonzero.
- **Computing the Hessian inverse directly in numerical computation:** solving a linear system is usually more stable and efficient.
- **Treating every stationary point as a point where the algorithm should stop:** one must check the type of point and appropriate convergence criteria.

## 20. Self-check exercises

**Exercise 1.** Find the stationary point of:

\[
f(x)=x^2-8x+12.
\]

**Answer:**

\[
f'(x)=2x-8=0
\quad\Longrightarrow\quad x^*=4.
\]

**Exercise 2.** Classify the stationary point of the function in Exercise 1.

**Answer:**

\[
f''(x)=2>0.
\]

Thus \(x=4\) is a strict local minimum and also a global minimum.

**Exercise 3.** The function \(f(x)=x^3\) has \(f'(0)=0\). Is 0 an extremum?

**Answer:** No. The function increases through 0; its values are negative on the left and positive on the right. This is an inflection-type stationary point, not an extremum.

**Exercise 4.** Given:

\[
f(x,y)=x^2+4y^2.
\]

Find the stationary point and classify it using the Hessian.

**Answer:**

\[
\nabla f=(2x,8y)^T=\mathbf{0}
\quad\Longrightarrow\quad (x,y)=(0,0).
\]

Hessian:

\[
H=
\begin{bmatrix}2&0\\0&8\end{bmatrix}.
\]

Both eigenvalues are positive so the Hessian is positive definite; the origin is a strict minimum.

**Exercise 5.** Classify the stationary point of:

\[
g(x,y)=x^2-y^2.
\]

**Answer:** The gradient equals 0 at the origin. The Hessian has two eigenvalues 2 and \(-2\), with opposite signs, so it is indefinite. The origin is a saddle point.

**Exercise 6.** For a two-variable function, at a stationary point we have \(f_{xx}=3\), \(f_{yy}=2\), \(f_{xy}=1\). Use the Hessian determinant to classify it.

**Answer:**

\[
D=f_{xx}f_{yy}-f_{xy}^2
=3\cdot2-1^2=5>0.
\]

Since \(D>0\) and \(f_{xx}>0\), the Hessian is positive definite. The stationary point is a strict local minimum.

**Exercise 7.** If the Hessian at a stationary point is positive semidefinite but not positive definite, can we conclude that the point is a minimum?

**Answer:** We cannot conclude from the second-order condition alone. For example, \(f(x,y)=x^4+y^4\) has a zero-matrix Hessian at the origin, yet the origin is still a strict minimum. One needs to examine higher-order terms or the definition directly.

**Exercise 8.** The function \(f(x)=x\) is optimized on the domain \([0,1]\). Why does the minimum at \(x=0\) not violate Fermat's theorem even though \(f'(0)=1\)?

**Answer:** The point \(x=0\) lies on the boundary of the domain, not in the interior of an open interval belonging to the domain. The zero-gradient condition of Fermat's theorem for interior extrema does not apply.

First-order conditions help locate candidate points for extrema; second-order conditions use curvature to classify those points. To conclude global optimality, one must additionally examine convexity, the feasible region, and the boundary. Properly distinguishing necessary conditions, sufficient conditions, and inconclusive cases is the foundation for rigorously analyzing optimization algorithms.
