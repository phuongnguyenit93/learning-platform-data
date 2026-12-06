# Critical points, extrema, and saddle points

A multivariable function can increase in one direction while decreasing in another. Therefore, finding maximum or minimum values cannot rely on a single derivative as in single-variable calculus. We must examine the gradient to find points where first-order variation vanishes, and then use the Hessian matrix and higher-order derivatives to classify the function's behavior around those points.

The concepts of **stationary points**, **extrema (minima and maxima)**, and **saddle points** are the foundation of multivariable optimization. They arise when training machine learning models, optimizing loss functions, designing systems, and analyzing mathematical models. This lesson belongs to the **Multivariable Calculus** chapter of the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, where analytical tools help reason about the structure and behavior of functions. We will find critical points, construct the second-derivative test, recognize cases where the test is inconclusive, and handle problems with boundaries or constraints.

## 1. Local extrema and global extrema

Given a function \(f:D\to\mathbb R\), where \(D\subseteq\mathbb R^n\). A point \(a\in D\) is a **local minimum point** if there exists a neighborhood of \(a\) such that:

\[
f(a)\le f(x)
\]

for all \(x\in D\) sufficiently close to \(a\). If the inequality is strict for all \(x\ne a\) in that neighborhood, we have a **strict local minimum**.

Similarly, \(a\) is a **local maximum point** if:

\[
f(a)\ge f(x)
\]

in a neighborhood of \(a\); a strict maximum requires strict inequality when \(x\ne a\).

A point is a global minimum if:

\[
f(a)\le f(x)\qquad\text{for all }x\in D.
\]

A global maximum is defined analogously with the opposite inequality sign.

Local extrema compare only with nearby points. A local extremum may not be the best value over the entire domain. For example, a function may have many local valleys and peaks, while only one of the valleys attains the global minimum value.

## 2. Stationary points and critical points

For a differentiable function \(f:\mathbb R^n\to\mathbb R\), the **gradient** is the vector consisting of the first-order partial derivatives:

\[
\nabla f(x)=
\begin{pmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{pmatrix}.
\]

A point \(a\) is called a **stationary point** if:

\[
\boxed{\nabla f(a)=0.}
\]

Some texts use the term **critical point** for a point where the gradient is 0 or the derivative does not exist. In this lesson, we use:

- Stationary point: the function is differentiable at the point and the gradient equals 0.
- Critical point: a point in the domain where the gradient equals 0 or does not exist.

Terminology conventions can vary across textbooks; what matters is clearly stating the condition under consideration.

### Example

Given:

\[
f(x,y)=x^2+y^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{pmatrix}2x\\2y\end{pmatrix}.
\]

Solving the system \(\nabla f=0\):

\[
2x=0,\qquad 2y=0,
\]

gives the unique stationary point \((0,0)\).

## 3. Necessary condition: zero gradient at interior extrema

**Fermat's theorem for multivariable functions:** if \(f\) is differentiable at a point \(a\) lying in an open domain and \(a\) is a local maximum or local minimum, then:

\[
\boxed{\nabla f(a)=0.}
\]

This condition is a necessary condition, not a sufficient condition. Every differentiable local extremum in the interior is a stationary point, but not every stationary point is an extremum.

### Proof idea

If \(a\) is a local minimum, consider the single-variable function along each coordinate direction:

\[
g_i(t)=f(a+te_i),
\]

where \(e_i\) is the unit vector along the \(i\)-th coordinate. Since \(a\) is a local minimum, \(t=0\) is a minimum of \(g_i\). By single-variable Fermat's theorem:

\[
g_i'(0)=0.
\]

Yet:

\[
g_i'(0)=\frac{\partial f}{\partial x_i}(a).
\]

This holds for every \(i\), so all first-order partial derivatives equal 0 and the gradient is the zero vector. The maximum case is proved similarly.

**Note on boundaries:** this theorem applies to points lying in an open domain. Boundary extrema can occur when the gradient is nonzero, because directions going outside the domain are not permitted.

## 4. Directional derivatives and the meaning of the gradient

For a unit vector \(u\), the directional derivative of \(f\) at \(a\) is:

\[
D_uf(a)=\nabla f(a)\cdot u.
\]

If the gradient is nonzero, choosing the direction \(u=\nabla f(a)/\|\nabla f(a)\|\) yields a positive directional derivative:

\[
D_uf(a)=\|\nabla f(a)\|>0.
\]

Choosing the opposite direction yields a negative directional derivative. Therefore, an interior point where the gradient is nonzero cannot be a local extremum of a differentiable function: there is always a direction that increases the function and a direction that decreases it right at first order.

At a stationary point, all directional derivatives equal 0. However, the function may still increase in some directions at second order and decrease in others. This is why the Hessian must be examined.

## 5. The Hessian matrix

For a twice-differentiable function \(f:\mathbb R^n\to\mathbb R\), the **Hessian matrix** is the matrix of second-order partial derivatives:

\[
\boxed{
H_f(x)=\nabla^2 f(x)=
\begin{pmatrix}
\frac{\partial^2f}{\partial x_1^2}&\cdots&
\frac{\partial^2f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2f}{\partial x_n\partial x_1}&\cdots&
\frac{\partial^2f}{\partial x_n^2}
\end{pmatrix}.}
\]

If the second-order partial derivatives are continuous in a neighborhood, Clairaut's theorem guarantees:

\[
\frac{\partial^2f}{\partial x_i\partial x_j}
=\frac{\partial^2f}{\partial x_j\partial x_i}.
\]

Therefore the Hessian is a symmetric matrix. The eigenvalues of a symmetric matrix are real numbers, and their signs help classify curvature around a stationary point.

### Hessian of an example

With:

\[
f(x,y)=x^2+3xy+2y^2,
\]

we have:

\[
f_x=2x+3y,\qquad f_y=3x+4y.
\]

Therefore:

\[
H_f(x,y)=
\begin{pmatrix}
2&3\\
3&4
\end{pmatrix}.
\]

The Hessian does not depend on \((x,y)\) in this example.

## 6. Second-order Taylor expansion around a stationary point

If \(f\) is sufficiently smooth around point \(a\), for a small offset \(h\in\mathbb R^n\), the second-order Taylor expansion has the form:

\[
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h+o(\|h\|^2).
\]

At a stationary point, \(\nabla f(a)=0\), so:

\[
\boxed{
f(a+h)-f(a)=
\frac12h^TH_f(a)h+o(\|h\|^2).}
\]

Because the first-order term has vanished, the sign of the quadratic form \(h^TH_f(a)h\) determines behavior near that point when the Hessian is positive definite, negative definite, or indefinite.

- If the quadratic form is positive for all \(h\ne0\), the function increases when moving away from \(a\) in every sufficiently close direction: strict minimum.
- If the quadratic form is negative for all \(h\ne0\), the function decreases when moving away from \(a\): strict maximum.
- If the quadratic form takes both positive and negative values, there are increasing and decreasing directions: saddle point.

If the quadratic form is only semidefinite or has directions where it is 0, the second-order term is inconclusive; higher-order terms may decide.

## 7. Positive definite, negative definite, and indefinite matrices

For a symmetric matrix \(H\):

- **Positive definite** if \(h^THh>0\) for all \(h\ne0\). Equivalently, all eigenvalues of \(H\) are positive.
- **Negative definite** if \(h^THh<0\) for all \(h\ne0\). Equivalently, all eigenvalues are negative.
- **Indefinite** if there exist vectors \(u,v\) such that \(u^THu>0\) and \(v^THv<0\). For a symmetric matrix, this is equivalent to having both positive and negative eigenvalues.
- **Positive semidefinite** if \(h^THh\ge0\) for all \(h\).
- **Negative semidefinite** if \(h^THh\le0\) for all \(h\).

A semidefinite matrix has at least one direction where the quadratic form equals 0. Hence the Hessian test may fail to identify an extremum.

## 8. Second-derivative test in multiple variables

Suppose \(a\) is a stationary point of a function \(f\) having a continuous Hessian near \(a\).

**Hessian test:**

- If \(H_f(a)\) is positive definite, \(a\) is a strict local minimum.
- If \(H_f(a)\) is negative definite, \(a\) is a strict local maximum.
- If \(H_f(a)\) is indefinite, \(a\) is a saddle point.
- If \(H_f(a)\) is semidefinite or singular, the second-order test is inconclusive; higher-order terms or direct analysis must be examined.

Positive/negative definiteness is sufficient for a strict extremum, but not necessary. A function can still attain a strict minimum at a point where the Hessian is the zero matrix, such as \(x^4+y^4\) at the origin.

## 9. Hessian test for two-variable functions

For a function \(f(x,y)\) with continuous second-order partial derivatives, the Hessian is:

\[
H_f(x,y)=
\begin{pmatrix}
f_{xx}&f_{xy}\\
f_{xy}&f_{yy}
\end{pmatrix}.
\]

Hessian determinant:

\[
\boxed{D=f_{xx}f_{yy}-(f_{xy})^2.}
\]

At a stationary point \((a,b)\):

| Condition at \((a,b)\) | Conclusion |
|---|---|
| \(D>0\) and \(f_{xx}>0\) | Strict local minimum |
| \(D>0\) and \(f_{xx}<0\) | Strict local maximum |
| \(D<0\) | Saddle point |
| \(D=0\) | Inconclusive by second-order test |

Since \(D>0\), the two eigenvalues have the same sign; the sign of \(f_{xx}\) determines whether they are positive or negative. If \(D<0\), the two eigenvalues have opposite signs so the Hessian is indefinite.

If \(D=0\), one must not automatically call that point a saddle or an extremum. Further analysis is needed.

## 10. Local minimum example

Consider:

\[
f(x,y)=x^2+y^2.
\]

Gradient:

\[
\nabla f=(2x,2y).
\]

The stationary point is \((0,0)\). Hessian:

\[
H_f=
\begin{pmatrix}
2&0\\
0&2
\end{pmatrix}.
\]

The eigenvalues are both 2, so the Hessian is positive definite. By the second-order test, \((0,0)\) is a strict local minimum.

We can also see directly:

\[
f(x,y)=x^2+y^2\ge0=f(0,0),
\]

with equality only when \(x=y=0\). Therefore this is also a strict global minimum.

## 11. Local maximum example

Consider:

\[
f(x,y)=-x^2-y^2.
\]

Gradient:

\[
\nabla f=(-2x,-2y),
\]

so the unique stationary point is \((0,0)\). Hessian:

\[
H_f=
\begin{pmatrix}
-2&0\\
0&-2
\end{pmatrix}.
\]

Both eigenvalues are negative; the Hessian is negative definite. Hence the origin is a strict local maximum.

Since:

\[
f(x,y)=-x^2-y^2\le0=f(0,0),
\]

this is also a strict global maximum.

## 12. Saddle point example

Consider:

\[
f(x,y)=x^2-y^2.
\]

Gradient:

\[
\nabla f=(2x,-2y),
\]

so the origin is a stationary point. Hessian:

\[
H_f=
\begin{pmatrix}
2&0\\
0&-2
\end{pmatrix}.
\]

Hessian determinant:

\[
D=2(-2)-0=-4<0.
\]

Thus the origin is a saddle point.

We check directly along two lines:

- On the \(x\)-axis, \(f(x,0)=x^2>0\) when \(x\ne0\).
- On the \(y\)-axis, \(f(0,y)=-y^2<0\) when \(y\ne0\).

In every neighborhood of the origin there are values both greater than and less than \(f(0,0)=0\). Therefore this point is neither a maximum nor a minimum.

## 13. Degenerate cases: the Hessian is inconclusive

Consider:

\[
f(x,y)=x^4+y^4.
\]

Gradient:

\[
\nabla f=(4x^3,4y^3),
\]

so the origin is a stationary point. Hessian:

\[
H_f(x,y)=
\begin{pmatrix}
12x^2&0\\
0&12y^2
\end{pmatrix}.
\]

At the origin:

\[
H_f(0,0)=
\begin{pmatrix}0&0\\0&0\end{pmatrix}.
\]

The Hessian is positive semidefinite yet singular, so the second-order test is inconclusive. However:

\[
f(x,y)=x^4+y^4\ge0,
\]

and equality occurs only at the origin. Therefore the origin is a strict global minimum.

Another example:

\[
g(x,y)=x^4-y^4.
\]

The Hessian at the origin is also the zero matrix, yet on the \(x\)-axis, \(g(x,0)=x^4>0\); on the \(y\)-axis, \(g(0,y)=-y^4<0\). Therefore the origin is a saddle point.

Two examples have the same Hessian at the origin yet different conclusions. That shows when the Hessian is singular, one must examine higher-order behavior or use direct inequalities.

## 14. Stationary points that are not extrema

Consider:

\[
f(x,y)=x^3+y^2.
\]

Gradient:

\[
\nabla f=(3x^2,2y),
\]

so the origin is a stationary point. Hessian:

\[
H_f(x,y)=
\begin{pmatrix}
6x&0\\
0&2
\end{pmatrix},
\qquad
H_f(0,0)=
\begin{pmatrix}
0&0\\
0&2
\end{pmatrix}.
\]

The Hessian is positive semidefinite and the second-order test is inconclusive. Examine the line \(y=0\):

\[
f(x,0)=x^3.
\]

The value is positive when \(x>0\) and negative when \(x<0\). Therefore the origin is a saddle point in the sense that every neighborhood contains values both higher and lower than the value at the point.

This example reminds us that a zero gradient only identifies a stationary point, not automatically an extremum.

## 15. Classification using Hessian eigenvalues

For a symmetric Hessian \(H_f(a)\), the eigenvalues indicate curvature along principal directions:

- All eigenvalues positive: the function curves upward in every direction, strict minimum.
- All eigenvalues negative: the function curves downward in every direction, strict maximum.
- Both positive and negative eigenvalues: there are upward-curving and downward-curving directions, saddle point.
- Zero eigenvalue present and no opposite signs: second-order test is insufficient.

If the Hessian has a zero eigenvalue, cubic or higher-order terms may decide. If the Hessian is positive semidefinite but not positive definite, one cannot conclude a minimum solely from the nonnegativity of the quadratic form.

In high-dimensional space, checking eigenvalues is an intuitive way to classify. In numerical computation, very small eigenvalues can be hard to distinguish from 0 due to rounding errors; tolerances and numerical conditioning must be considered.

## 16. Sylvester's method for definite matrices

For a real symmetric matrix \(H\), Sylvester's criterion states:

- \(H\) is positive definite if and only if all leading principal minors are positive.
- \(H\) is negative definite if and only if the leading principal minors alternate in sign: the order-\(k\) minor has sign \((-1)^k\).

For a \(2\times2\) matrix:

\[
H=\begin{pmatrix}a&b\\b&c\end{pmatrix},
\]

the positive definiteness condition is:

\[
a>0,\qquad ac-b^2>0.
\]

The negative definiteness condition is:

\[
a<0,\qquad ac-b^2>0.
\]

This criterion allows classifying the Hessian without directly computing all eigenvalues. For large matrices, Cholesky decomposition can be used to test positive definiteness when numerical assumptions are appropriate.

## 17. Finding all stationary points in two-variable problems

For a function \(f(x,y)\), the basic procedure is to solve the system:

\[
\boxed{
\begin{cases}
f_x(x,y)=0,\\
f_y(x,y)=0.
\end{cases}}
\]

After finding the solutions, compute:

\[
f_{xx},\quad f_{yy},\quad f_{xy}
\]

and:

\[
D=f_{xx}f_{yy}-f_{xy}^2.
\]

Substitute each stationary point into the second-order derivatives and apply the classification table in Section 9.

If the gradient system has infinitely many solutions or the solutions form a curve, the entire set of stationary points must be analyzed; one cannot just pick a single representative solution.

### Example

Given:

\[
f(x,y)=x^2+xy+y^2-4x-2y.
\]

Gradient:

\[
f_x=2x+y-4,\qquad f_y=x+2y-2.
\]

Solving:

\[
\begin{cases}
2x+y=4,\\
x+2y=2
\end{cases}
\]

yields \((x,y)=(2,0)\). Hessian:

\[
H_f=
\begin{pmatrix}
2&1\\
1&2
\end{pmatrix}.
\]

Determinant \(D=4-1=3>0\), while \(f_{xx}=2>0\). Therefore \((2,0)\) is a strict local minimum. The Hessian is positive definite and the function is a convex quadratic on all of \(\mathbb R^2\), so this is also the unique global minimum.

## 18. Extrema on closed and bounded domains

The zero-gradient condition only finds candidate extrema in the interior of the domain. If the domain has a boundary, global extrema may lie on the boundary.

**Extreme value theorem (maximum and minimum value theorem):** if \(f\) is continuous on a compact set \(D\subset\mathbb R^n\) (in particular, a closed and bounded set in \(\mathbb R^n\)), then \(f\) attains its maximum and minimum values on \(D\).

To find global extrema on a closed and bounded domain, one must:

1. Find stationary points in the interior of the domain.
2. Find other critical points in the interior where the function is not differentiable.
3. Analyze the function on the boundary, typically by parameterizing the boundary or reducing the number of variables.
4. Evaluate the function at all candidates and compare.

### Example: extrema on the unit disk

Consider:

\[
f(x,y)=x+y
\]

on the domain:

\[
D=\{(x,y):x^2+y^2\le1\}.
\]

The gradient \((1,1)\) is never 0, so there are no stationary points in the interior. Extrema must lie on the circle \(x^2+y^2=1\).

On the boundary, by the Cauchy–Schwarz inequality:

\[
x+y=(1,1)\cdot(x,y)
\le\sqrt2\sqrt{x^2+y^2}=\sqrt2.
\]

Equality holds when \((x,y)=(1/\sqrt2,1/\sqrt2)\). Similarly, the minimum value is \(-\sqrt2\), attained at \((-1/\sqrt2,-1/\sqrt2)\).

## 19. Constrained optimization and Lagrange multipliers

When finding extrema of \(f(x,y)\) subject to the condition:

\[
g(x,y)=c,
\]

smooth candidate extrema typically satisfy:

\[
\boxed{\nabla f=\lambda\nabla g}
\]

for some real number \(\lambda\), if the constraint gradient is nonzero at the point under consideration and appropriate regularity conditions are satisfied.

This is the method of Lagrange multipliers. We solve the system:

\[
\begin{cases}
f_x=\lambda g_x,\\
f_y=\lambda g_y,\\
g(x,y)=c.
\end{cases}
\]

Then evaluate candidate solutions and check points where regularity conditions fail.

### Example

Find extrema of \(f(x,y)=x+y\) on the circle \(x^2+y^2=1\). Set:

\[
g(x,y)=x^2+y^2.
\]

Lagrange condition:

\[
\begin{cases}
1=2\lambda x,\\
1=2\lambda y,\\
x^2+y^2=1.
\end{cases}
\]

It follows that \(x=y\), so:

\[
2x^2=1\Rightarrow x=y=\pm\frac1{\sqrt2}.
\]

At the positive point, \(f=\sqrt2\); at the negative point, \(f=-\sqrt2\). These are the global maximum and minimum on the circle, respectively.

## 20. Connection to convexity

A function \(f\) on a convex set \(D\) is **convex** if for all \(x,y\in D\) and \(t\in[0,1]\):

\[
f(tx+(1-t)y)\le tf(x)+(1-t)f(y).
\]

If \(f\) is twice differentiable on an open convex domain, a positive semidefinite Hessian at every point is a sufficient condition for \(f\) to be convex. If the Hessian is positive definite at every point, the function is strictly convex under standard conditions.

For a differentiable convex function, every stationary point is a global minimum. If the function is strictly convex, the global minimum, if it exists, is unique.

Conversely, nonconvex functions can have many local minima and saddle points. Therefore, in an optimization problem, classifying a stationary point is not enough to assert that it is a global optimal solution without additional structure such as convexity.

## 21. Saddle points in optimization and machine learning

In high-dimensional optimization, a saddle point is a stationary point where the function increases in some directions and decreases in others. It is neither a local maximum nor a local minimum.

Loss functions in machine learning often have nonconvex, high-dimensional surfaces and can contain very many stationary points. A gradient-based algorithm may slow down near a saddle point because the gradient is small, even though that point is not a minimum.

The Hessian provides information about local curvature:

- Positive eigenvalue: direction with upward curvature.
- Negative eigenvalue: direction with downward curvature.
- Eigenvalue near 0: flat direction or very weak curvature.

In practice, computing the full Hessian can be expensive when the number of parameters is large. Algorithms often use gradients, Hessian–vector products, or approximate methods to exploit second-order information.

One should not infer model quality solely from a near-zero gradient. One must consider the objective function value, stability, constraints, generalization ability, and problem criteria.

## 22. Python code to find stationary points and classify the Hessian

For analytic expressions, SymPy can compute the gradient and Hessian exactly. The following example classifies the stationary point of \(f(x,y)=x^2-y^2\):

~~~python
import sympy as sp

x, y = sp.symbols("x y", real=True)
f = x**2 - y**2

gradient = [sp.diff(f, variable) for variable in (x, y)]
hessian = sp.hessian(f, (x, y))

stationary_points = sp.solve(gradient, (x, y), dict=True)

for point in stationary_points:
    h_at_point = hessian.subs(point)
    eigenvalues = h_at_point.eigenvals()
    print("point:", point)
    print("Hessian:", h_at_point)
    print("eigenvalues:", eigenvalues)
~~~

At the origin, the Hessian has eigenvalues 2 and -2, so it is an indefinite matrix and the stationary point is a saddle point.

### Numerical check with NumPy

~~~python
import numpy as np

H = np.array([
    [2.0, 0.0],
    [0.0, -2.0],
])

eigenvalues = np.linalg.eigvalsh(H)
tol = 1e-10

if np.all(eigenvalues > tol):
    classification = "strict local minimum"
elif np.all(eigenvalues < -tol):
    classification = "strict local maximum"
elif np.any(eigenvalues > tol) and np.any(eigenvalues < -tol):
    classification = "saddle point"
else:
    classification = "inconclusive from the Hessian test"

print(eigenvalues)
print(classification)
~~~

The code uses a tolerance to handle floating-point errors. The conclusion "inconclusive" means further analysis is needed, not that the point is definitely not an extremum.

## 23. Common mistakes

**Assuming every stationary point is an extremum.** Zero gradient is only a necessary condition for differentiable extrema in the interior; a stationary point can be a saddle point or a degenerate case.

**Applying the zero-gradient condition at the boundary.** Boundary extrema can have nonzero gradients. Boundary analysis or Lagrange multipliers must be used when constraints are present.

**Confusing the sign of the Hessian determinant with the sign of the entire Hessian.** In two variables, \(D<0\) gives a saddle point; \(D>0\) requires checking the sign of \(f_{xx}\); \(D=0\) is inconclusive.

**Concluding a minimum when the Hessian is only positive semidefinite.** A positive semidefinite Hessian can accompany a minimum, a saddle point, or another case. For example, \(x^4-y^4\) has a zero Hessian at the origin yet is a saddle point.

**Ignoring the Hessian symmetry condition.** The eigenvalue and Sylvester criteria in this lesson apply to symmetric Hessians; this is guaranteed when second-order partial derivatives are continuous.

**Confusing local extrema with global extrema.** The Hessian test classifies only locally. Confirming global properties requires examining the whole domain or using structure such as convexity.

**Forgetting to check non-differentiable points.** An extremum can lie at a point where the gradient does not exist, such as a function with a sharp corner.

**Using numerical approximations as proof.** Grid points or numerical algorithms may miss solutions or misclassify very small eigenvalues; mathematical reasoning and stability checks must be combined.

## 24. Procedure for analyzing extrema of multivariable functions

1. **Identify the domain:** clearly state the domain, its interior, and its boundary.
2. **Compute the gradient:** find the first-order partial derivatives.
3. **Find stationary points:** solve \(\nabla f=0\) in the interior of the domain.
4. **Find other critical points:** check where the function is not differentiable.
5. **Compute the Hessian:** find second-order partial derivatives and form the matrix.
6. **Classify locally:** use eigenvalue signs, definiteness, or the two-variable criterion.
7. **Handle degenerate cases:** examine directions, higher-order Taylor expansions, or direct inequalities.
8. **Analyze boundary and constraints:** parameterize the boundary, reduce variables, or use Lagrange multipliers.
9. **Compare candidates:** for a compact domain and continuous function, compare values at all candidates to find global extrema.
10. **Interpret:** distinguish minimum, maximum, saddle point, and insufficient-data cases.

## 25. Self-check

1. Define a stationary point of a function \(f:\mathbb R^n\to\mathbb R\).
2. State the necessary condition for a differentiable local extremum in the interior.
3. Why does a nonzero gradient rule out a local extremum at an interior point?
4. Write the Hessian matrix of a two-variable function.
5. State the second-derivative test for a two-variable function using \(D=f_{xx}f_{yy}-f_{xy}^2\).
6. Classify the origin for \(f(x,y)=x^2+y^2\).
7. Classify the origin for \(f(x,y)=-x^2-y^2\).
8. Classify the origin for \(f(x,y)=x^2-y^2\).
9. Why is a zero Hessian matrix at a point not enough to conclude that the point is a minimum?
10. Find the stationary point of \(f(x,y)=x^2+xy+y^2-4x-2y\).
11. What condition makes the Hessian symmetric?
12. State the extreme value theorem on compact sets.
13. When should Lagrange multipliers be used?
14. If the Hessian has both positive and negative eigenvalues at a stationary point, what do we conclude?
15. Distinguish local extrema and global extrema.

**Suggested answers:**

1. A point \(a\) where \(\nabla f(a)=0\).
2. If \(a\) is a local extremum and \(f\) is differentiable at an interior point of an open domain, then \(\nabla f(a)=0\).
3. The gradient direction increases the function and the opposite direction decreases it at first order.
4. \(H_f=\begin{pmatrix}f_{xx}&f_{xy}\\f_{yx}&f_{yy}\end{pmatrix}\).
5. \(D>0,f_{xx}>0\): minimum; \(D>0,f_{xx}<0\): maximum; \(D<0\): saddle; \(D=0\): inconclusive.
6. Strict global minimum.
7. Strict global maximum.
8. Saddle point because the function is positive on the \(x\)-axis and negative on the \(y\)-axis.
9. Higher-order terms can create a minimum, maximum, or saddle; for example, \(x^4+y^4\) and \(x^4-y^4\).
10. Solve \(2x+y-4=0\), \(x+2y-2=0\), giving \((2,0)\).
11. Mixed second-order partial derivatives are continuous in a neighborhood.
12. A continuous function on a compact set attains its maximum and minimum values.
13. When finding extrema with smooth equality constraints and suitable regularity conditions.
14. Saddle point.
15. Local extrema compare only with sufficiently nearby points; global extrema compare with every point in the domain.

## Conclusion

A stationary point of a multivariable function is where the gradient equals the zero vector. For a differentiable extremum lying in the interior of the domain, this is a necessary condition; however, a stationary point can also be a saddle point or a degenerate point. The Hessian matrix describes second-order curvature and enables classifying stationary points: positive definite for a strict minimum, negative definite for a strict maximum, and indefinite for a saddle point. In two variables, the Hessian determinant \(D\) together with the sign of \(f_{xx}\) forms a concise test; the case \(D=0\) requires deeper analysis. When a domain has boundaries or constraints, boundary points must also be examined and Lagrange multipliers may be used. Properly distinguishing stationary points, local extrema, global extrema, and saddle points is an important step in multivariable calculus and optimization.
