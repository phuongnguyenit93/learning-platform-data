# Constrained vs. unconstrained optimization problems

Optimization is the process of finding inputs that make an objective quantity reach its best value according to a chosen criterion. In computer science, we often want to reduce runtime, reduce error or cost, increase accuracy, or allocate resources efficiently. Some problems allow choosing any value for the variables; other problems only accept choices that satisfy limits on budget, capacity, processing capability, or business rules.

That difference creates two fundamental groups: **unconstrained optimization** and **constrained optimization**. This lesson presents how to model both groups of problems, identify optimal solutions, and understand the role of derivative conditions, Lagrange multipliers, Karush–Kuhn–Tucker (KKT) conditions, and convexity.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Optimization tools connect calculus, linear algebra, and mathematical reasoning to solve selection and allocation problems in computing systems.

## 1. General model of an optimization problem

An optimization problem typically has three components:

1. **Decision variables:** the values we are allowed to choose.
2. **Objective function:** the quantity to be minimized or maximized.
3. **Feasible region:** the set of allowed choices.

With the decision variable vector:

\[
\mathbf x=(x_1,x_2,\ldots,x_n),
\]

we can write the general minimization problem:

\[
\boxed{
\begin{aligned}
\text{minimize}\quad & f(\mathbf x)\\
\text{subject to}\quad
&g_i(\mathbf x)\leq0,\quad i=1,\ldots,m,\\
&h_j(\mathbf x)=0,\quad j=1,\ldots,p.
\end{aligned}
}
\]

Here:

- \(f(\mathbf x)\) is the objective function.
- \(g_i(\mathbf x)\leq0\) are the inequality constraints.
- \(h_j(\mathbf x)=0\) are the equality constraints.
- \(m,p\) are the numbers of inequality and equality constraints, respectively.

The **feasible region** is:

\[
\mathcal F=
\{\mathbf x:
g_i(\mathbf x)\leq0,\ h_j(\mathbf x)=0
\text{ for all }i,j\}.
\]

A point \(\mathbf x\in\mathcal F\) is called a feasible point. A point outside \(\mathcal F\) violates at least one constraint and is not a valid solution to the problem.

For a maximization problem, we can convert it to minimizing the negated function:

\[
\max_{\mathbf x\in\mathcal F} f(\mathbf x)
\quad\Longleftrightarrow\quad
\min_{\mathbf x\in\mathcal F} -f(\mathbf x).
\]

Therefore, much of the theory can be presented uniformly for minimization problems.

## 2. Unconstrained problems

An unconstrained problem only asks to optimize the objective function over its entire domain of definition \(\mathcal D\):

\[
\boxed{\min_{\mathbf x\in\mathcal D} f(\mathbf x).}
\]

There are no additional \(g_i\) or \(h_j\) conditions restricting the choice. If the function is defined on all of \(\mathbb R^n\), we can take \(\mathcal D=\mathbb R^n\). We look for a point where the function attains its minimum value, if such a point exists.

### Stationary points and first-order conditions

If \(f:\mathbb R^n\to\mathbb R\) is differentiable and \(\mathbf x^*\) is a local minimum lying in the interior of an open domain, then the first-order necessary condition is:

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0.}
\]

The gradient:

\[
\nabla f(\mathbf x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}
\]

is the vector containing the first-order partial derivatives. The zero-gradient condition states that no coordinate direction has first-order variation at a stationary point.

This condition also holds for a local maximum in the interior of the domain. However, it is only a necessary condition: a stationary point can be a minimum, a maximum, or a saddle point.

If the domain has a boundary, an optimal solution may lie on the boundary where the gradient is not zero. In that case, the boundary must be examined as part of a constrained problem.

### Example: minimizing a quadratic function

Consider:

\[
f(x,y)=(x-2)^2+2(y+1)^2.
\]

Partial derivatives:

\[
f_x=2(x-2),\qquad
f_y=4(y+1).
\]

Zero-gradient condition:

\[
2(x-2)=0,\qquad4(y+1)=0.
\]

This implies:

\[
(x^*,y^*)=(2,-1).
\]

Since both squares are non-negative:

\[
f(x,y)\geq0
\]

and equals 0 only at \((2,-1)\). Hence this is the unique global minimum:

\[
\boxed{f(2,-1)=0.}
\]

## 3. Second-order conditions and the Hessian matrix

To classify a stationary point, we examine second-order derivatives. For a two-variable function, the Hessian matrix is:

\[
\boxed{
H_f(x,y)=
\begin{bmatrix}
f_{xx}&f_{xy}\\
f_{yx}&f_{yy}
\end{bmatrix}.
}
\]

For an \(n\)-variable function, the Hessian is an \(n\times n\) matrix containing all second-order partial derivatives.

If the mixed partial derivatives are continuous, the Hessian is symmetric. At a stationary point:

- A positive definite Hessian is a sufficient condition for a strict local minimum.
- A negative definite Hessian is a sufficient condition for a strict local maximum.
- An indefinite Hessian indicates that the stationary point is a saddle point.
- A semidefinite Hessian (positive semidefinite or negative semidefinite) may be inconclusive; higher-order terms or the function's structure must be examined.

### Test for two-variable functions

For a symmetric Hessian:

\[
H=
\begin{bmatrix}
A&B\\B&C
\end{bmatrix},
\]

set:

\[
D=AC-B^2.
\]

At a stationary point:

- If \(D>0\) and \(A>0\), there is a strict local minimum.
- If \(D>0\) and \(A<0\), there is a strict local maximum.
- If \(D<0\), it is a saddle point.
- If \(D=0\), this test is inconclusive.

### Example: saddle point

Consider:

\[
f(x,y)=x^2-y^2.
\]

Gradient:

\[
\nabla f=(2x,-2y).
\]

The only stationary point is \((0,0)\). Hessian:

\[
H_f=
\begin{bmatrix}
2&0\\0&-2
\end{bmatrix}.
\]

The Hessian has one positive eigenvalue and one negative eigenvalue, so it is indefinite. Indeed:

- Along the line \(y=0\), \(f(x,0)=x^2\geq0\).
- Along the line \(x=0\), \(f(0,y)=-y^2\leq0\).

Every neighborhood of the origin contains values both larger and smaller than \(f(0,0)=0\). Therefore the origin is a saddle point, not an extremum.

## 4. Local minima and global minima

A point \(\mathbf x^*\) is a **local minimum** if there exists a neighborhood of it such that:

\[
f(\mathbf x^*)\leq f(\mathbf x)
\]

for all \(\mathbf x\) in that neighborhood belonging to the feasible region.

A point \(\mathbf x^*\) is a **global minimum** if:

\[
\boxed{
f(\mathbf x^*)\leq f(\mathbf x)
\quad\text{for all }\mathbf x\in\mathcal F.
}
\]

Every global minimum is a local minimum, but a local minimum is not necessarily a global minimum.

Similarly, we define local maxima and global maxima by reversing the inequality.

### Existence of optimal solutions

A commonly used sufficient condition is the Weierstrass theorem:

If the feasible region \(\mathcal F\) is non-empty and compact (closed and bounded in a finite-dimensional space), and \(f\) is continuous on \(\mathcal F\), then \(f\) attains both its minimum and maximum values on \(\mathcal F\).

This condition guarantees that a solution exists, though it does not say the solution is unique. If the region is not compact, the function may still have extrema, but a separate argument is required.

## 5. Constrained problems

A constrained problem restricts choices using one or more conditions:

\[
\boxed{
\begin{aligned}
\text{minimize}\quad &f(\mathbf x)\\
\text{subject to}\quad
&g_i(\mathbf x)\leq0,\\
&h_j(\mathbf x)=0.
\end{aligned}
}
\]

Examples:

- Budget: total cost does not exceed a given level.
- Capacity: total memory used does not exceed available RAM.
- Resources: the number of CPU cores or servers allocated does not exceed a limit.
- Business rule: allocation proportions must sum to 1.
- Physical constraints: variables must be non-negative or lie within an interval.

Constraints can be linear or nonlinear, convex or non-convex. Constraint structure directly affects the solution method and the ability to guarantee a global optimal solution.

### Example of a feasible region

Consider:

\[
\begin{aligned}
\text{minimize}\quad &(x-3)^2+(y-2)^2\\
\text{subject to}\quad &x\geq0,\\
&y\geq0,\\
&x+y\leq3.
\end{aligned}
\]

The feasible region is the triangle in the first quadrant bounded by the two coordinate axes and the line \(x+y=3\). The unconstrained point \((3,2)\) is infeasible because \(3+2>3\). The constrained optimal solution must lie within that triangle.

## 6. Equality constraints and Lagrange multipliers

Consider the problem:

\[
\boxed{
\begin{aligned}
\text{minimize}\quad &f(\mathbf x)\\
\text{subject to}\quad &h(\mathbf x)=0.
\end{aligned}
}
\]

At a smooth optimal solution lying on the constraint surface, the gradient of the objective function is typically orthogonal to the feasible tangent directions. This leads to the method of **Lagrange multipliers**.

For a single equality constraint \(h(\mathbf x)=0\), define the Lagrangian function:

\[
\boxed{
\mathcal L(\mathbf x,\lambda)
=f(\mathbf x)+\lambda h(\mathbf x).
}
\]

Lagrange stationarity condition:

\[
\boxed{
\nabla_{\mathbf x}\mathcal L
=\nabla f(\mathbf x)+\lambda\nabla h(\mathbf x)
=\mathbf0,
}
\]

combined with:

\[
h(\mathbf x)=0.
\]

Here \(\lambda\) is the Lagrange multiplier. With multiple equality constraints \(h_j(\mathbf x)=0\), we use:

\[
\mathcal L(\mathbf x,\boldsymbol\lambda)
=f(\mathbf x)+\sum_{j=1}^{p}\lambda_jh_j(\mathbf x).
\]

The stationarity condition becomes:

\[
\nabla f(\mathbf x)
+\sum_{j=1}^{p}\lambda_j\nabla h_j(\mathbf x)
=\mathbf0.
\]

These conditions are necessary conditions at a smooth optimal solution when the gradients of the equality constraints are linearly independent (an appropriate regularity condition). They generate candidate points; feasibility must be checked and objective values compared to determine the extrema.

### Example: point on a line closest to the origin

Find the point on the line \(x+y=4\) closest to the origin. The squared distance to the origin is:

\[
f(x,y)=x^2+y^2.
\]

Constraint:

\[
h(x,y)=x+y-4=0.
\]

Lagrangian function:

\[
\mathcal L=x^2+y^2+\lambda(x+y-4).
\]

Stationarity conditions:

\[
\begin{cases}
2x+\lambda=0,\\
2y+\lambda=0,\\
x+y=4.
\end{cases}
\]

The first two equations give \(x=y\). Combining with the constraint:

\[
x=y=2.
\]

Thus the point closest to the origin is:

\[
\boxed{(2,2)}
\]

and the minimum distance is:

\[
\sqrt{2^2+2^2}=2\sqrt2.
\]

Since \(x^2+y^2\) is strictly convex and the constraint is affine, this is the unique global optimal solution.

## 7. Inequality constraints and KKT conditions

With inequality constraints, the optimal solution may lie:

- In the interior of the feasible region, where the constraints do not touch the boundary.
- On the boundary of the feasible region, where one or more constraints are active.

A constraint \(g_i(\mathbf x)\leq0\) is called **active** at \(\mathbf x^*\) if:

\[
g_i(\mathbf x^*)=0.
\]

If \(g_i(\mathbf x^*)<0\), that constraint is inactive at the point under consideration.

For the minimization problem:

\[
\begin{aligned}
\text{minimize}\quad &f(\mathbf x)\\
\text{subject to}\quad
&g_i(\mathbf x)\leq0,\quad i=1,\ldots,m,\\
&h_j(\mathbf x)=0,\quad j=1,\ldots,p,
\end{aligned}
\]

we form the Lagrangian:

\[
\boxed{
\mathcal L(\mathbf x,\boldsymbol\lambda,\boldsymbol\nu)
=f(\mathbf x)
+\sum_{i=1}^{m}\lambda_i g_i(\mathbf x)
+\sum_{j=1}^{p}\nu_j h_j(\mathbf x).
}
\]

Under this convention, inequality multipliers must satisfy \(\lambda_i\geq0\), while equality multipliers \(\nu_j\) are unrestricted in sign.

The **Karush–Kuhn–Tucker (KKT) conditions** consist of four groups:

### 1. Primal feasibility

\[
g_i(\mathbf x^*)\leq0,\qquad
h_j(\mathbf x^*)=0.
\]

The point must satisfy all original constraints.

### 2. Dual feasibility

\[
\lambda_i^*\geq0.
\]

The multipliers of the inequality constraints are non-negative under the minimization convention above.

### 3. Stationarity

\[
\boxed{
\nabla f(\mathbf x^*)
+\sum_i\lambda_i^*\nabla g_i(\mathbf x^*)
+\sum_j\nu_j^*\nabla h_j(\mathbf x^*)
=\mathbf0.
}
\]

### 4. Complementary slackness

\[
\boxed{
\lambda_i^*g_i(\mathbf x^*)=0
\quad\text{for all }i.
}
\]

Complementary slackness states that for each inequality constraint, at least one of the following holds:

- The constraint has slack, \(g_i(\mathbf x^*)<0\), so \(\lambda_i^*=0\).
- The constraint is active, \(g_i(\mathbf x^*)=0\), and the multiplier may be positive.

KKT is the central tool for analyzing constrained solutions. For general non-convex problems, KKT is typically a necessary condition under a regularity condition; a point satisfying KKT is not necessarily globally optimal.

## 8. KKT example with a single boundary constraint

Consider the problem:

\[
\begin{aligned}
\text{minimize}\quad &f(x)=(x-3)^2\\
\text{subject to}\quad &x\leq1.
\end{aligned}
\]

Write the constraint in the form \(g(x)\leq0\):

\[
g(x)=x-1\leq0.
\]

Lagrangian:

\[
\mathcal L(x,\lambda)=(x-3)^2+\lambda(x-1).
\]

KKT conditions:

\[
\begin{cases}
2(x-3)+\lambda=0, &\text{(stationarity)},\\
x-1\leq0, &\text{(feasibility)},\\
\lambda\geq0, &\text{(dual)},\\
\lambda(x-1)=0. &\text{(complementary slackness)}
\end{cases}
\]

The unconstrained solution of the objective function is \(x=3\), which is infeasible. At the constrained solution, the boundary \(x=1\) is active. Substituting \(x=1\) into the stationarity condition:

\[
2(1-3)+\lambda=0
\quad\Rightarrow\quad
\lambda=4.
\]

The remaining conditions are also satisfied. Since the objective function is strictly convex and the feasible region \((-\infty,1]\) is convex, the solution:

\[
\boxed{x^*=1,\qquad f(x^*)=4}
\]

is the unique global minimum.

## 9. Convexity and its role

A function \(f\) on a convex domain \(\mathcal C\) is called **convex** if for all \(\mathbf x,\mathbf y\in\mathcal C\) and \(t\in[0,1]\):

\[
\boxed{
f(t\mathbf x+(1-t)\mathbf y)
\leq tf(\mathbf x)+(1-t)f(\mathbf y).
}
\]

Geometric intuition: the line segment connecting two points on the graph lies on or above the graph of the function.

If \(f\) is differentiable on a convex domain, a commonly used equivalent condition is:

\[
f(\mathbf y)\geq
f(\mathbf x)+
\nabla f(\mathbf x)^T(\mathbf y-\mathbf x).
\]

For a twice-differentiable function on a convex domain, a positive semidefinite Hessian at every point is a sufficient condition for the function to be convex; on an open convex domain, this is also a necessary condition.

### Strictly convex functions

A function is strictly convex if the defining inequality is strict for any two distinct points and \(0<t<1\). A strictly convex function has at most one global minimum on a convex domain.

### Convex optimization problems

A minimization problem is a standard convex problem if:

- The objective function \(f\) is convex.
- The inequality constraint functions \(g_i\) are convex.
- The equality constraints \(h_j\) are affine (linear plus a constant).

Then the feasible region is a convex set. Every local minimum is a global minimum. If the objective function is strictly convex on a convex feasible region, the global optimal solution, if it exists, is unique.

Convexity is important because it transforms a problem that could have many local extrema into one with a much more tractable structure.

## 10. KKT in convex problems

For a differentiable convex problem, if there exists a point satisfying Slater's condition (a point that strictly satisfies all convex inequalities and satisfies the affine equalities), then the regularity condition is guaranteed in many standard problem forms.

In that setting, the KKT conditions are necessary and sufficient for global optimality:

- If a feasible point and multipliers satisfy KKT, that point is a global optimal solution.
- If an optimal solution exists, KKT multipliers can be found under an appropriate regularity condition.

This conclusion should not be applied to arbitrary non-convex problems. In a non-convex problem, a point satisfying KKT can be a local minimum, local maximum, saddle point, or another stationary point.

### Regularity conditions

In general problems, the KKT conditions require regularity assumptions on the gradients of the constraints at the solution. One example is the linear independence constraint qualification (LICQ) of the active constraint gradients. Slater's condition is commonly used for convex problems with convex inequalities and affine equalities.

These conditions help avoid applying KKT conclusions when the geometry of the feasible region is degenerate. In introductory exercises, KKT can be used to find candidates, but when proving necessity or sufficiency, the assumptions must be stated clearly.

## 11. Comparing constrained and unconstrained optimization

| Aspect | Unconstrained | Constrained |
|---|---|---|
| Search region | Domain of the function | Intersection of feasibility conditions |
| Basic first-order condition | \(\nabla f=0\) at interior solutions | KKT or Lagrange when conditions hold |
| Domain boundary | May need separate checking | Essential part of the feasible region |
| Decision variables | Free within the domain | Must satisfy limits |
| Main difficulty | Multiple stationary points, local extrema | Additional constraint geometry and feasibility |
| Example | Finding parameters minimizing loss | Minimizing loss with a memory limit |

An unconstrained problem can become a constrained problem if the domain or business requirements restrict variables. Conversely, some constraints can be handled via variable substitution or projection, though constraints cannot always be eliminated easily.

## 12. Resource allocation example

A system has two tasks that need resources \(x\) and \(y\) allocated. Suppose the cost model is:

\[
C(x,y)=(x-4)^2+(y-1)^2.
\]

Total resources must not exceed 3:

\[
x+y\leq3,\qquad x\geq0,\quad y\geq0.
\]

Without constraints, cost is minimized at \((4,1)\), but this point requires 5 total resources and is therefore infeasible.

Because the objective function measures squared distance to \((4,1)\), the closest feasible solution to that point lies on the boundary \(x+y=3\). Using Lagrange multipliers for the active constraint:

\[
\mathcal L=(x-4)^2+(y-1)^2+\lambda(x+y-3).
\]

Stationarity conditions:

\[
\begin{cases}
2(x-4)+\lambda=0,\\
2(y-1)+\lambda=0,\\
x+y=3.
\end{cases}
\]

From the first two equations:

\[
x-4=y-1
\quad\Rightarrow\quad x-y=3.
\]

Combining with \(x+y=3\):

\[
x=3,\qquad y=0.
\]

At this point, the non-negativity constraint on \(y\) is also active. One can perform a full KKT check with:

\[
g_1=x+y-3,\qquad g_2=-x,\qquad g_3=-y.
\]

The gradient of the objective function at \((3,0)\) is \((-2,-2)\). Choose the multipliers:

\[
\lambda_1=2,\qquad\lambda_2=0,\qquad\lambda_3=0.
\]

Then the stationarity condition holds:

\[
(-2,-2)+2(1,1)+0(-1,0)+0(0,-1)=(0,0),
\]

and complementary slackness is satisfied for all three constraints. All multipliers are non-negative. Because the objective function is strictly convex and the feasible region is convex, the KKT conditions confirm this is the unique global optimal solution.

Objective value:

\[
C(3,0)=(3-4)^2+(0-1)^2=2.
\]

The point \((3,0)\) is the feasible point closest to \((4,1)\) in the triangle \(x\geq0,y\geq0,x+y\leq3\), so it is the global optimal solution. This example shows that the unconstrained solution can be invalid and constraints change the optimal solution.

## 13. Common solution methods

There is no single algorithm suited for every problem. We choose a method based on smoothness, convexity, size, constraint structure, and required accuracy.

### Gradient descent for unconstrained problems

For a differentiable function, a gradient descent step is:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k-\eta_k\nabla f(\mathbf x_k),
}
\]

where \(\eta_k>0\) is the step size.

The gradient points in the direction of steepest ascent at the current point, so moving in the negative gradient direction is the direction of steepest local descent under the Euclidean norm. Choosing too large a step size can cause oscillation or divergence; too small a step size slows convergence.

Gradient descent is generally only guaranteed to converge to a stationary point under appropriate assumptions. For convex functions, a stationary point is globally optimal; for non-convex functions, the algorithm may stop at a local minimum or another stationary point.

### Projected gradient for simple constraints

If the feasible region \(\mathcal F\) is a convex set and projection onto \(\mathcal F\) is computable, one can use:

\[
\boxed{
\mathbf x_{k+1}
=\Pi_{\mathcal F}
\left(\mathbf x_k-\eta_k\nabla f(\mathbf x_k)\right),
}
\]

where \(\Pi_{\mathcal F}(\mathbf z)\) is the point in \(\mathcal F\) closest to \(\mathbf z\) in Euclidean distance.

The projection brings the updated step back into the feasible region. For example, if \(\mathcal F=[0,1]^n\), projection can be performed by clamping each coordinate to the interval \([0,1]\).

### Lagrange multipliers and KKT

When constraints are smooth, we solve the Lagrange or KKT system to find candidate points. Then we check:

- Feasibility.
- Signs of the multipliers.
- Complementary slackness.
- Second-order conditions or convexity.

### Penalty methods

One approach is to convert constraint violations into an additional cost in the objective function. For example, with \(g_i(\mathbf x)\leq0\):

\[
F_\rho(\mathbf x)
=f(\mathbf x)+
\rho\sum_i\max(0,g_i(\mathbf x))^2,
\]

where \(\rho>0\) is the penalty coefficient.

When a constraint is violated, the penalty term increases. Increasing \(\rho\) makes the algorithm prioritize feasibility more, but can make the numerical problem ill-conditioned. Solutions of the penalty problem with finite \(\rho\) may in general still violate constraints slightly.

### Barrier methods

For constraints \(g_i(\mathbf x)<0\), a commonly used logarithmic barrier function is:

\[
F_\mu(\mathbf x)
=f(\mathbf x)-\mu\sum_i\ln(-g_i(\mathbf x)),
\qquad\mu>0.
\]

The function is only defined in the interior where the inequalities hold strictly. As a point approaches the boundary \(g_i(\mathbf x)=0\), the barrier term increases sharply. Gradually decreasing \(\mu\) can bring the solution of the auxiliary problem closer to the original optimal solution under suitable assumptions.

## 14. Choosing a model and method

Before solving, one must clearly determine:

1. Which quantity truly needs to be minimized or maximized?
2. Which variables are decision variables, and which are fixed data?
3. Is each limit an equality or an inequality?
4. Is the feasible region non-empty?
5. Are the objective function and constraints differentiable?
6. Are the objective function and feasible region convex?
7. Does the solution need to be exact, approximate, or merely meet a threshold?
8. Can the solution be verified by substituting it back into the constraints?

A good model must accurately reflect the meaning of the problem. Omitted constraints can produce unusable solutions; overly tight constraints can make the feasible region empty.

## 15. Verifying an optimal solution

After an algorithm returns \(\mathbf x^*\), one should not rely solely on the objective value. Check:

- **Feasibility:** are all constraints satisfied within the allowed tolerance?
- **Stationarity:** is the gradient or KKT residual sufficiently small?
- **Dual feasibility:** are the inequality multipliers non-negative?
- **Complementary slackness:** is the product \(\lambda_i g_i(\mathbf x^*)\) close to 0?
- **Stability:** do small changes in input data cause excessively large changes in the solution?
- **Optimality:** is there a convexity proof, lower/upper bound, or candidate comparison supporting a global conclusion?

In numerical computation, equalities are typically checked with a tolerance, for example:

\[
|h_j(\mathbf x^*)|\leq\varepsilon_{\text{eq}},
\]

and inequalities:

\[
g_i(\mathbf x^*)\leq\varepsilon_{\text{ineq}}.
\]

Tolerances must match the scale, units, and requirements of the application; there is no single value suitable for every problem.

## 16. Interpreting Lagrange multipliers and shadow prices

A constraint's multiplier can interpret how much the optimal value changes when the constraint limit changes slightly. This quantity is often called the **shadow price** in resource optimization.

For example, consider:

\[
V(B)=\min_{\mathbf x}f(\mathbf x)
\quad\text{with}\quad c(\mathbf x)\leq B.
\]

Under regularity conditions and when the solution varies smoothly with \(B\), the derivative \(V'(B)\) relates to the optimal multiplier of the constraint. With the Lagrangian convention:

\[
\mathcal L=f(\mathbf x)+\lambda(c(\mathbf x)-B),
\]

the envelope theorem gives:

\[
V'(B)=-\lambda^*
\]

when the solution and optimal value are differentiable with respect to \(B\).

If \(\lambda^*>0\), the constraint is active and relaxing the bound \(B\) by a small amount can reduce the minimum value by approximately \(\lambda^*\) times the relaxation amount. This is a local interpretation; assumptions about differentiability and stability of the solution must hold.

## 17. Applications in computer science

### Training machine learning models

A model typically minimizes a loss function:

\[
\min_{\boldsymbol\theta}L(\boldsymbol\theta).
\]

If there is a condition on weight norm or parameter budget:

\[
\|\boldsymbol\theta\|_2^2\leq C,
\]

then the problem becomes constrained optimization. An equivalent approach in certain settings is placing the norm into the objective function as regularization, though the two formulations should be distinguished when interpreting parameters and optimality conditions.

### Resource allocation

A system may minimize latency or cost while bounding CPU, RAM, bandwidth, and energy. Constraints describe finite resources, while the objective function expresses efficiency criteria.

### Scheduling

Task scheduling may minimize total completion time or latency, subject to constraints that each machine processes only a certain number of tasks at a time. Practical problems often have integer or binary variables and are therefore no longer simple continuous smooth optimization problems.

### Signal processing and graphics

Signal reconstruction may minimize the error between observed data and the estimated signal while applying constraints on amplitude, non-negativity, or sparse structure.

### Databases and queries

A query optimizer selects join order, indexes, and execution plans to reduce estimated cost. Choices must satisfy query semantics and system resource limits.

## 18. Common errors

- **Confusing stationary points with optimal solutions:** zero gradient only identifies candidates in smooth unconstrained problems.
- **Ignoring the boundary:** constrained optimal solutions often lie on the boundary, where the objective function's gradient is not necessarily 0.
- **Not checking feasibility:** a solution that does not satisfy constraints is not a valid solution.
- **Flipping KKT constraint signs:** for minimization problems and the convention \(g_i\leq0\), the corresponding multipliers must be non-negative.
- **Omitting complementary slackness:** checking only stationarity and multiplier signs is insufficient to complete KKT.
- **Assuming KKT is always sufficient:** for non-convex problems, KKT generally does not guarantee global optimality.
- **Forgetting regularity conditions:** KKT conditions require appropriate assumptions to be necessary conditions at a solution.
- **Confusing convex with strictly convex:** convexity ensures local minima are global; strict convexity helps ensure uniqueness if a solution exists.
- **Using a semidefinite Hessian to conclude a strict minimum:** the semidefinite case may require further analysis.
- **Choosing too large a penalty coefficient:** can make the numerical problem ill-conditioned.
- **Treating every scheduling problem as continuous optimization:** many problems have integer or binary variables and require discrete optimization models.
- **Ignoring units and scales:** variables and constraints with vastly different units can make algorithms struggle to converge without proper scaling.

## 19. Self-check exercises

**Exercise 1.** Distinguish decision variables, objective function, and feasible region in a problem of minimizing server cost subject to a RAM limit.

**Exercise 2.** Find the stationary point of:

\[
f(x,y)=(x-1)^2+3(y+2)^2.
\]

Is it a minimum or a maximum?

**Exercise 3.** For \(f(x,y)=x^2-y^2\), classify the stationary point at the origin using the Hessian.

**Exercise 4.** Find the minimum of \(x^2+y^2\) subject to \(x+y=6\) using Lagrange multipliers.

**Exercise 5.** Write the constraint \(x\geq2\) in the form \(g(x)\leq0\).

**Exercise 6.** For a minimization problem with constraint \(g(x)\leq0\), state the four groups of KKT conditions.

**Exercise 7.** Solve the problem:

\[
\min_x (x-5)^2
\quad\text{with}\quad x\leq2.
\]

Find the KKT multiplier under the convention \(\mathcal L=f+\lambda(x-2)\).

**Exercise 8.** Why does convexity help distinguish local minima from global minima?

**Exercise 9.** A problem has convex \(f\), convex \(g_i\), and affine \(h_j\). State the property of the feasible region and the meaning of a point satisfying KKT when an appropriate regularity condition is met.

**Exercise 10.** Distinguish between penalty methods and barrier methods.

### Suggested answers

1. Decision variables can be the number of servers or resource configuration; the objective function is total cost; the feasible region consists of configurations satisfying the RAM limit and operational conditions.
2. \(f_x=2(x-1)\), \(f_y=6(y+2)\), so the stationary point is \((1,-2)\). The Hessian \(\operatorname{diag}(2,6)\) is positive definite, so this is the unique global minimum.
3. The Hessian is \(\begin{bmatrix}2&0\\0&-2\end{bmatrix}\), which is indefinite; the origin is a saddle point.
4. \(\mathcal L=x^2+y^2+\lambda(x+y-6)\). Stationarity gives \(2x+\lambda=0\), \(2y+\lambda=0\), so \(x=y=3\). The minimum value is \(18\).
5. \(g(x)=2-x\leq0\).
6. Primal feasibility, dual feasibility, stationarity, and complementary slackness.
7. The unconstrained solution is 5, which is infeasible; the optimal solution is \(x^*=2\). Stationarity \(2(x-5)+\lambda=0\) gives \(\lambda^*=6\), and complementary slackness is satisfied.
8. On a convex domain, every local minimum of a convex function is a global minimum.
9. The feasible region is a convex set. For a differentiable convex problem with an appropriate regularity condition, a point satisfying KKT is a global optimal solution.
10. Penalty methods add a cost when constraints are violated; barrier methods make the objective function increase sharply when approaching the boundary from inside the feasible region.

## Conclusion

Unconstrained problems search for extrema over the domain of definition, usually starting with the zero-gradient condition and using the Hessian to classify stationary points. Constrained problems only allow points within the feasible region; equality constraints lead to Lagrange multipliers, while inequality constraints lead to KKT conditions with primal feasibility, dual feasibility, stationarity, and complementary slackness. Convexity ensures local minima are global minima and makes KKT sufficient under suitable assumptions. In practice, one must model variables, objectives, and limits accurately, and check feasibility as well as numerical error before trusting an optimization result.
