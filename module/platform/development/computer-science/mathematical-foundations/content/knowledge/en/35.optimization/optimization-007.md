# Lagrange multipliers for equality constraints

In an optimization problem, we often want to find the maximum or minimum value of an objective function, while the variables must satisfy one or more conditions. For example, we want to maximize area with a fixed perimeter, reduce cost when total resources are limited, or find the lowest-energy configuration within a set of valid states.

The **method of Lagrange multipliers** converts an equality-constrained optimization problem into a system of equations between the gradient of the objective function and the gradients of the constraints. At a regular local extremum, the objective gradient lies in the span of the constraint gradients. With one constraint, the two gradients are parallel; with multiple constraints, the objective gradient is a linear combination of them.

This method helps find candidate points. To conclude which point is a maximum or a minimum, we still need to check second-order conditions, the boundary of the feasible region, and compare values at the appropriate candidates.

This topic belongs to the Optimization chapter of COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. It connects multivariable calculus, linear algebra, and the geometry of solution sets to model optimal decisions under resource limits or equilibrium conditions.

## Learning objectives

After this lesson, learners can:

- Model optimization problems with one or more equality constraints.
- Explain the geometric intuition of the parallel gradient condition.
- Formulate the Lagrangian function and write the system of stationarity equations.
- Apply the method for a single constraint and multiple constraints.
- Check the regularity condition of the constraints.
- Find and interpret candidate points.
- Classify candidates using second derivatives on the tangent space.
- Distinguish local extrema from global extrema.
- Recognize cases where the Lagrange method does not apply directly.

## 1. Optimization problems with equality constraints

### 1.1. General form

Given an objective function \(f:\mathbb R^n\to\mathbb R\). We want to find the maximum or minimum of f while the variable vector:

\[
\mathbf x=(x_1,x_2,\ldots,x_n)
\]

must satisfy a constraint:

\[
g(\mathbf x)=c
\]

We can rewrite it in the form:

\[
\boxed{
\text{Optimize }f(\mathbf x)
\quad\text{subject to}\quad
g(\mathbf x)-c=0
}
\]

The set of points satisfying the condition is called the **feasible set**:

\[
\mathcal F=\{\mathbf x\in\mathbb R^n:g(\mathbf x)=c\}
\]

A point in \(\mathcal F\) is a valid solution. An optimal point is a feasible point with the largest or smallest objective value as required.

### 1.2. Modeling example

A rectangle has length x, width y, and fixed perimeter P. Condition:

\[
2x+2y=P
\]

Area to maximize:

\[
f(x,y)=xy
\]

We have the problem:

\[
\max xy
\quad\text{with}\quad
2x+2y=P
\]

If the problem also requires \(x>0,y>0\), these are additional domain conditions that need to be considered when drawing conclusions. Lagrange multipliers handle equality constraints; domain bounds or inequalities require separate analysis.

## 2. Geometric intuition

### 2.1. Level curves and constraint curves

With two variables, the equation:

\[
g(x,y)=c
\]

usually describes a curve in the plane. The curves:

\[
f(x,y)=k
\]

are the level curves of the objective function.

We look for the level curve with the largest or smallest value k that still touches the feasible set. At a smooth extremum point, the level curve usually touches the constraint curve tangentially rather than cutting across it.

The gradient \(\nabla f\) is perpendicular to the level curve of f; the gradient \(\nabla g\) is perpendicular to the constraint curve. When the two curves are tangent, the two normal vectors are parallel:

\[
\boxed{\nabla f(\mathbf x^*)=\lambda\nabla g(\mathbf x^*)}
\]

The number \(\lambda\) is called a **Lagrange multiplier**.

### 2.2. Visualizing in higher dimensions

With n variables and a regular constraint, the feasible set is usually a surface of dimension n−1. At an extremum point, every displacement direction tangent to the surface has directional derivative equal to 0. Because the gradient of f is perpendicular to every tangent direction, it must lie along the normal direction determined by the gradient of g.

### 2.3. When there are multiple constraints

If there are m constraints:

\[
g_1(\mathbf x)=c_1,\ldots,g_m(\mathbf x)=c_m
\]

then the constraint gradients generate the normal space. The stationarity condition becomes:

\[
\boxed{
\nabla f(\mathbf x^*)
=\lambda_1\nabla g_1(\mathbf x^*)
+\cdots+
\lambda_m\nabla g_m(\mathbf x^*)
}
\]

The objective gradient lies in the span of the constraint gradients.

## 3. Regularity condition

The Lagrange method requires a regularity assumption to derive the gradient condition. For one constraint \(g(\mathbf x)=c\), the commonly used condition is:

\[
\boxed{\nabla g(\mathbf x^*)\ne\mathbf0}
\]

This ensures the constraint set is locally a smooth surface around the point under consideration by the implicit function theorem.

With m constraints, the gradients:

\[
\nabla g_1(\mathbf x^*),\ldots,\nabla g_m(\mathbf x^*)
\]

must be linearly independent. Equivalently, the Jacobian matrix of the constraints has rank m at that point.

This is a LICQ-type (Linear Independence Constraint Qualification) regularity condition.

### 3.1. Why is the regularity condition needed?

If a constraint gradient is 0 or the constraint gradients are linearly dependent, the tangent space may not be accurately described by the linearized equations. In that case, the Lagrange condition may fail to find all extrema.

For example, the feasible set consists of only a single point:

\[
g(x,y)=x^2+y^2=0
\]

This set is \(\{(0,0)\}\). The function \(f(x,y)=x\) attains both its maximum and minimum on that single-point set. However:

\[
\nabla f(0,0)=(1,0),\qquad
\nabla g(0,0)=(0,0)
\]

There is no \(\lambda\) satisfying:

\[
(1,0)=\lambda(0,0)
\]

The regularity condition is violated, so the Lagrange multiplier theorem does not guarantee detecting this point.

## 4. The Lagrangian function with one constraint

### 4.1. Setup

For the problem of optimizing f subject to:

\[
g(\mathbf x)=c
\]

define the Lagrangian function:

\[
\boxed{
\mathcal L(\mathbf x,\lambda)
=f(\mathbf x)-\lambda(g(\mathbf x)-c)
}
\]

Stationarity conditions:

\[
\frac{\partial\mathcal L}{\partial x_i}=0
\quad(i=1,\ldots,n)
\]

and:

\[
\frac{\partial\mathcal L}{\partial\lambda}=0
\]

Equivalent system:

\[
\boxed{
\begin{cases}
\nabla f(\mathbf x)=\lambda\nabla g(\mathbf x)\\
g(\mathbf x)=c
\end{cases}
}
\]

We simultaneously solve n derivative equations and one constraint equation to find the pairs \((\mathbf x,\lambda)\).

### 4.2. Sign of the multiplier

We can define the Lagrangian function with a plus sign:

\[
\mathcal L=f+\lambda(g-c)
\]

Then the stationarity system is \(\nabla f=-\lambda\nabla g\). The two conventions are equivalent because they only replace \(\lambda\) with \(-\lambda\). What matters is using one convention consistently throughout the entire calculation.

### 4.3. Basic solution steps

1. Identify the objective function f.
2. Write the constraint in the form \(g-c=0\).
3. Form \(\mathcal L=f-\lambda(g-c)\).
4. Compute partial derivatives with respect to all variables and \(\lambda\).
5. Solve the system of stationarity equations.
6. Keep the solutions that satisfy the constraint and domain conditions.
7. Classify the candidate points and compare objective values if global extrema are needed.

## 5. Examples with one constraint

### 5.1. Rectangle with fixed perimeter

A rectangle has perimeter P. Find its dimensions for maximum area, with \(x,y>0\).

Objective function:

\[
f(x,y)=xy
\]

Constraint:

\[
2x+2y=P
\]

Form the Lagrangian:

\[
\mathcal L(x,y,\lambda)
=xy-\lambda(2x+2y-P)
\]

Take derivatives:

\[
\begin{cases}
\frac{\partial\mathcal L}{\partial x}=y-2\lambda=0\\
\frac{\partial\mathcal L}{\partial y}=x-2\lambda=0\\
\frac{\partial\mathcal L}{\partial\lambda}=-(2x+2y-P)=0
\end{cases}
\]

The first two equations give \(x=y=2\lambda\). Substituting into the constraint:

\[
4x=P
\quad\Longrightarrow\quad
x=y=\frac P4
\]

Corresponding area:

\[
\boxed{A_{\max}=\frac{P^2}{16}}
\]

The stationary point gives a square. Because the feasible set is closed and bounded if \(x,y\geq0\) are allowed, the continuous area attains a maximum; the two degenerate endpoints have area 0, while the interior stationary point gives positive area. Therefore, this is the global maximum.

### 5.2. Extrema of a linear function on a circle

Find the maximum and minimum of:

\[
f(x,y)=x+y
\]

subject to:

\[
x^2+y^2=1
\]

Lagrangian function:

\[
\mathcal L=x+y-\lambda(x^2+y^2-1)
\]

Stationarity system:

\[
\begin{cases}
1-2\lambda x=0\\
1-2\lambda y=0\\
x^2+y^2=1
\end{cases}
\]

The first two equations give \(x=y\). Substituting into the constraint:

\[
2x^2=1
\quad\Longrightarrow\quad
x=y=\pm\frac1{\sqrt2}
\]

Two candidate points:

\[
\left(\frac1{\sqrt2},\frac1{\sqrt2}\right),
\qquad
\left(-\frac1{\sqrt2},-\frac1{\sqrt2}\right)
\]

Function values:

\[
f\left(\frac1{\sqrt2},\frac1{\sqrt2}\right)=\sqrt2
\]

\[
f\left(-\frac1{\sqrt2},-\frac1{\sqrt2}\right)=-\sqrt2
\]

The circle is a compact set and f is continuous, so both global maximum and minimum exist. The two points above are the only regular stationary points, therefore:

\[
\boxed{f_{\max}=\sqrt2,\qquad f_{\min}=-\sqrt2}
\]

### 5.3. Product of two numbers with a fixed sum

Find the extrema of:

\[
f(x,y)=xy
\]

with:

\[
x+y=10
\]

Form:

\[
\mathcal L=xy-\lambda(x+y-10)
\]

Stationarity system:

\[
\begin{cases}
y-\lambda=0\\
x-\lambda=0\\
x+y=10
\end{cases}
\]

Hence \(x=y=\lambda=5\). Value of the product:

\[
f(5,5)=25
\]

Substituting \(y=10-x\), we have:

\[
f(x,10-x)=10x-x^2
=25-(x-5)^2
\]

Therefore, 25 is the global maximum value on the constraint line. There is no minimum value because the product approaches \(-\infty\) as \(|x|\to\infty\). This example shows that finding a stationary point does not mean the problem has both a maximum and a minimum.

## 6. Multiple equality constraints

### 6.1. General form

Consider the problem:

\[
\text{Optimize }f(\mathbf x)
\]

with:

\[
\begin{cases}
g_1(\mathbf x)=c_1\\
g_2(\mathbf x)=c_2\\
\vdots\\
g_m(\mathbf x)=c_m
\end{cases}
\]

Define:

\[
\boxed{
\mathcal L(\mathbf x,\boldsymbol\lambda)
=f(\mathbf x)
-\sum_{j=1}^{m}\lambda_j(g_j(\mathbf x)-c_j)
}
\]

Stationarity condition:

\[
\boxed{
\begin{cases}
\nabla f(\mathbf x)
=\displaystyle\sum_{j=1}^{m}\lambda_j\nabla g_j(\mathbf x)\\
g_j(\mathbf x)=c_j,\quad j=1,\ldots,m
\end{cases}
}
\]

We have n variable-derivative equations and m constraint equations. The unknowns to find consist of the n coordinates of x and the m multipliers \(\lambda_j\).

### 6.2. Example with two constraints

Find the minimum value of:

\[
f(x,y,z)=x^2+y^2+z^2
\]

subject to:

\[
\begin{cases}
x+y+z=3\\
x-y=0
\end{cases}
\]

Form the Lagrangian:

\[
\mathcal L
=x^2+y^2+z^2
-\lambda(x+y+z-3)
-\mu(x-y)
\]

Stationarity system:

\[
\begin{cases}
2x-\lambda-\mu=0\\
2y-\lambda+\mu=0\\
2z-\lambda=0\\
x+y+z=3\\
x-y=0
\end{cases}
\]

From \(x=y\), the first two equations give \(\mu=0\) and \(2x=\lambda\). The third equation gives \(2z=\lambda\), so \(x=y=z\). Using the sum constraint:

\[
3x=3\quad\Longrightarrow\quad x=y=z=1
\]

Objective value:

\[
\boxed{f_{\min}=1^2+1^2+1^2=3}
\]

The feasible set is the line \((t,t,3-2t)\), and:

\[
f(t,t,3-2t)
=2t^2+(3-2t)^2
=6(t-1)^2+3
\]

Therefore, the minimum value 3 at \(t=1\) is the unique global minimum.

### 6.3. Meaning of linear independence

With m constraints, the regularity condition requires the m constraint gradients to be linearly independent. If one constraint is a combination of the others at the point under consideration, the number of multipliers does not accurately reflect the number of independent normal directions.

Before applying the multi-constraint formula, check the rank of the Jacobian matrix:

\[
J_g(\mathbf x)=
\begin{bmatrix}
(\nabla g_1(\mathbf x))^T\\
\vdots\\
(\nabla g_m(\mathbf x))^T
\end{bmatrix}
\]

The regularity condition is:

\[
\operatorname{rank}(J_g(\mathbf x^*))=m
\]

## 7. Classifying stationary points using second-order conditions

The Lagrange system produces candidate points, but by itself it does not distinguish maxima, minima, or saddle points on the constraint set.

### 7.1. Tangent space

With one constraint \(g(\mathbf x)=c\), a tangent direction v at a regular point \(\mathbf x^*\) must satisfy:

\[
\boxed{\nabla g(\mathbf x^*)^T\mathbf v=0}
\]

These are the first-order displacement directions that remain on the constraint surface.

With multiple constraints, v must simultaneously satisfy:

\[
\nabla g_j(\mathbf x^*)^T\mathbf v=0,
\quad j=1,\ldots,m
\]

### 7.2. Hessian of the Lagrangian

With one constraint and the convention:

\[
\mathcal L=f-\lambda(g-c)
\]

the Hessian matrix with respect to the variables is:

\[
\boxed{
\nabla_{\mathbf x}^2\mathcal L
=\nabla^2 f-\lambda\nabla^2 g
}
\]

We examine the quadratic form:

\[
Q(\mathbf v)
=\mathbf v^T
\nabla_{\mathbf x}^2\mathcal L(\mathbf x^*,\lambda^*)
\mathbf v
\]

only on nonzero tangent directions.

- If \(Q(\mathbf v)>0\) for every nonzero tangent direction, the point is a strict constrained local minimum.
- If \(Q(\mathbf v)<0\) for every nonzero tangent direction, the point is a strict constrained local maximum.
- If Q is only semidefinite or changes sign, the second-order test is inconclusive; higher-order analysis or direct analysis of the function on the feasible set is needed.

With multiple constraints, use:

\[
\nabla_{\mathbf x}^2\mathcal L
=\nabla^2 f
-\sum_{j=1}^{m}\lambda_j\nabla^2 g_j
\]

and restrict to the common tangent space.

### 7.3. Example of classifying the stationary point of the product

In the example \(f(x,y)=xy\) with constraint \(x+y=10\), we have the stationary point (5,5), \(\lambda=5\).

Hessian of the Lagrangian:

\[
\nabla^2\mathcal L=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}
\]

The constraint gradient is (1,1), so a tangent direction is v=(1,−1). Quadratic form:

\[
Q(\mathbf v)
=
\begin{bmatrix}1&-1\end{bmatrix}
\begin{bmatrix}0&1\\1&0\end{bmatrix}
\begin{bmatrix}1\\-1\end{bmatrix}
=-2<0
\]

Therefore, (5,5) is a strict local maximum on the constraint line. Direct algebraic manipulation \(xy=25-(x-5)^2\) further shows that it is the global maximum.

## 8. Why is the Lagrange condition a necessary condition?

Suppose \(\mathbf x^*\) is a local extremum of f on the smooth constraint surface:

\[
g(\mathbf x)=c
\]

and \(\nabla g(\mathbf x^*)\ne0\).

### 8.1. Considering feasible paths

Take a differentiable curve \(\boldsymbol\gamma(t)\) lying on the constraint surface and passing through the point under consideration:

\[
\boldsymbol\gamma(0)=\mathbf x^*
,\qquad
g(\boldsymbol\gamma(t))=c
\]

Because \(\mathbf x^*\) is a constrained local extremum, the single-variable function:

\[
\phi(t)=f(\boldsymbol\gamma(t))
\]

has an extremum at \(t=0\). Therefore:

\[
\phi'(0)=0
\]

By the chain rule:

\[
\phi'(0)
=\nabla f(\mathbf x^*)^T\boldsymbol\gamma'(0)=0
\]

Let \(\mathbf v=\boldsymbol\gamma'(0)\). Differentiating the constraint condition gives:

\[
\nabla g(\mathbf x^*)^T\mathbf v=0
\]

Thus the gradient of f is perpendicular to every feasible tangent direction.

### 8.2. Deducing that the two gradients are parallel

When \(\nabla g(\mathbf x^*)\ne0\), the space of vectors perpendicular to every direction v satisfying \(\nabla g^T\mathbf v=0\) is spanned by \(\nabla g\) itself. Because the gradient of f is also perpendicular to all such directions, there exists \(\lambda\) such that:

\[
\nabla f(\mathbf x^*)=\lambda\nabla g(\mathbf x^*)
\]

That is the Lagrange stationarity condition.

This argument explains why the gradient condition is a **necessary** condition at a regular extremum. It is not yet a sufficient condition: a point satisfying the Lagrange system can still be a maximum, minimum, or saddle point on the constraint set.

## 9. Lagrange multipliers and constraint sensitivity

A Lagrange multiplier is not merely an auxiliary variable for solving the system. In many models, it also measures how much the optimal value changes when the constraint is relaxed or tightened.

Suppose the optimal value as a function of the constraint level c is denoted:

\[
V(c)=\operatorname{opt}_{g(\mathbf x)=c}f(\mathbf x)
\]

With the convention:

\[
\mathcal L=f-\lambda(g-c)
\]

if the optimal solution and multiplier vary smoothly with c, and suitable regularity conditions are satisfied, the envelope theorem gives:

\[
\boxed{V'(c)=\lambda^*}
\]

in the case under consideration of maximization or minimization along the corresponding smooth solution branch and using the sign convention above.

Intuition: \(\lambda^*\) represents the rate of change of the optimal value when the constraint level increases by one unit. The specific sign and economic interpretation depend on whether f is being maximized or minimized and how the constraint is written.

### 9.1. Rectangle example

With perimeter P, the maximum area already found is:

\[
V(P)=\frac{P^2}{16}
\]

Therefore:

\[
V'(P)=\frac P8
\]

In the formulation:

\[
\mathcal L=xy-\lambda(2x+2y-P)
\]

the optimal point \(x=y=P/4\) gives:

\[
\lambda=\frac{x}{2}=\frac P8
\]

The two results coincide. If the perimeter increases by a small amount \(\Delta P\), the maximum area changes by approximately:

\[
\Delta V\approx\lambda\Delta P
\]

This is the marginal interpretation, valid when smoothness assumptions and optimal solution stability hold.

## 10. Local extrema and global extrema

### 10.1. Lagrange conditions find local candidates

The Lagrange method provides a necessary condition at regular local extrema. It does not by itself prove:

- Whether a stationary point is a maximum or a minimum.
- That the extremum is global.
- Whether the problem has any extremum at all.
- That the optimal point is unique.

### 10.2. When can existence of global extrema be guaranteed?

If the feasible set \(\mathcal F\) is nonempty and compact, and f is continuous on \(\mathcal F\), the extreme value theorem guarantees that f attains both its minimum and maximum values on the feasible set.

Then one can:

1. Find the regular Lagrange stationary points.
2. Check singular points or cases where the regularity condition fails.
3. Examine all components or branches of the feasible set.
4. Compare values of f at the candidates to select the global extrema.

If the feasible set is not compact, extrema may not exist. For example, \(f(x)=x\) with no substantive constraint on \(\mathbb R\) has neither a global maximum nor a global minimum.

### 10.3. Domains with boundaries or inequalities

The basic Lagrange multipliers in this lesson handle equality constraints. If the problem also has conditions such as:

\[
h_i(\mathbf x)\leq0
\]

or variable bounds \(x_i\geq0\), optimal points may lie on the boundary. One must check the boundaries or use appropriate Karush–Kuhn–Tucker (KKT) conditions. One must not ignore inequality conditions and conclude from the equality Lagrange system that all solutions have been found.

## 11. Procedure for solving problems with Lagrange multipliers

1. **Identify the objective.** Write clearly the function to maximize or minimize.
2. **Describe the feasible set.** Write all equality constraints and the domain of the variables.
3. **Check regularity.** For one constraint, check \(\nabla g\ne0\); for multiple constraints, check the Jacobian rank.
4. **Form the Lagrangian.** Choose and consistently maintain a sign convention.
5. **Differentiate.** Set the gradient with respect to variables and the derivatives with respect to each multiplier to 0.
6. **Solve the system.** Find all pairs consisting of points and multipliers.
7. **Filter candidates.** Keep points satisfying the original constraints and all domain bounds.
8. **Classify.** Use the Hessian of the Lagrangian on the tangent space or analyze the function directly on the feasible set.
9. **Check global optimality.** If needed, examine compactness and compare values at all candidates, boundaries, and singular points.
10. **Interpret.** State the optimal value, the point where it is attained, and the meaning of the multipliers if applicable.

### 11.1. Flowchart

~~~text
Bài toán tối ưu có ràng buộc đẳng thức
                 |
                 v
       Viết f(x), g_j(x) = c_j
                 |
                 v
       Kiểm tra điều kiện chính quy
                 |
                 v
          Lập hàm Lagrange
                 |
                 v
       Giải hệ đạo hàm bằng 0
                 |
                 v
       Lọc điểm thỏa ràng buộc
                 |
                 v
     Kiểm tra bậc hai / so sánh f
                 |
                 v
        Kết luận cực trị phù hợp
~~~

## 12. Common mistakes

**Forgetting constraint equations.** The Lagrange system includes both the derivative equations and the original conditions; solving only \(\nabla f=\lambda\nabla g\) is not enough.

**Failing to distinguish stationary points from extrema.** The Lagrange condition is a necessary condition under the regularity assumption. Further checking is needed to classify.

**Ignoring the regularity condition.** If a constraint gradient is 0 or the constraint gradients are linearly dependent, the theorem may not apply.

**Not examining all solutions of the system.** The Lagrange system may have multiple solutions or multiple branches. All feasible solutions must be found and checked.

**Using inconsistent multiplier signs across equations.** Both sign conventions are valid, but one must be consistent when setting up the system and computing the Hessian.

**Ignoring boundaries of the variable domain.** If there are \(x_i\geq0\), upper/lower bounds, or inequalities, boundary analysis or KKT is required.

**Assuming the problem always has an optimal solution.** A non-compact feasible set or discontinuous function may cause extrema not to be attained.

**Confusing local and global extrema.** The Hessian at a point only classifies local behavior along feasible directions; global extrema require further argument.

**Using the unconstrained Hessian.** One must examine the Hessian of the Lagrangian on the tangent space, not merely the Hessian of f in the entire space.

**Forgetting to check whether constraints are independent.** With multiple constraints, the Jacobian rank must equal the number of constraints at a regular point.

**Interpreting multipliers as absolute quantities.** The meaning and sign of a multiplier depend on how the constraint is written, the sign convention, and the type of optimization.

## 13. Self-check exercises

### Exercise 1: Form the Lagrangian

Write the Lagrangian function for the minimization problem \(f(x,y)=x^2+y^2\) with constraint \(x+y=4\), using the convention \(\mathcal L=f-\lambda(g-c)\).

**Answer:**

\[
\mathcal L=x^2+y^2-\lambda(x+y-4)
\]

### Exercise 2: Find a stationary point on a line

Find the stationary point of \(f(x,y)=xy\) with constraint \(x+y=8\).

**Answer:** The Lagrange system gives \(y=\lambda,\ x=\lambda,\ x+y=8\). Hence \(x=y=4,\lambda=4\).

### Exercise 3: Maximum of the product

With \(x+y=8\), what is the maximum value of xy?

**Answer:** \(xy=x(8-x)=16-(x-4)^2\), so the maximum is 16 at (4,4). There is no minimum on the entire real line.

### Exercise 4: Optimizing on a circle

Find the Lagrange points of \(f(x,y)=x+y\) with \(x^2+y^2=4\).

**Answer:** The condition \(1=2\lambda x=2\lambda y\) gives \(x=y\). From the constraint, \(x=y=\pm\sqrt2\). The objective values are \(2\sqrt2\) and \(-2\sqrt2\), respectively.

### Exercise 5: Checking regularity

For the constraint \(g(x,y)=x^2+y^2=1\), is the constraint gradient nonzero at every feasible point?

**Answer:** Yes, \(\nabla g=(2x,2y)\). On the unit circle, x and y cannot simultaneously be 0.

### Exercise 6: Singular case

For \(g(x,y)=x^2+y^2=0\), at the feasible point (0,0), is the regularity condition satisfied?

**Answer:** No. \(\nabla g(0,0)=(0,0)\), so the nonzero gradient condition is violated.

### Exercise 7: Multiple constraints

Write the Lagrangian for optimizing f(x,y,z) with \(x+y+z=6\) and \(x-y=0\).

**Answer:**

\[
\mathcal L=f(x,y,z)
-\lambda(x+y+z-6)-\mu(x-y)
\]

### Exercise 8: Counting degrees of freedom

In \(\mathbb R^5\), there are three equality constraints with linearly independent gradients. What is the local dimension of the regular feasible set?

**Answer:** \(5-3=2\).

### Exercise 9: Classifying using the tangent Hessian

For \(f(x,y)=xy\) with constraint \(x+y=10\), at the point (5,5), a tangent direction can be chosen as \(v=(1,-1)\). What is the value of the quadratic form of the Lagrangian Hessian?

**Answer:** The Hessian is \(\begin{bmatrix}0&1\\1&0\end{bmatrix}\), so \(v^THv=-2<0\). This is a strict constrained local maximum.

### Exercise 10: Existence of global extrema

If the feasible set is compact and f is continuous on that set, what can be concluded?

**Answer:** f attains both its global minimum and global maximum on the feasible set.

### Exercise 11: Role of the multiplier

With \(\mathcal L=f-\lambda(g-c)\), under smoothness conditions and with the optimal solution varying smoothly with c, what quantity does the multiplier \(\lambda\) represent?

**Answer:** It represents the derivative of the optimal value with respect to c, \(V'(c)=\lambda^*\), under appropriate assumptions and according to the chosen sign convention.

### Exercise 12: Distinguishing Lagrange and KKT

A problem has a constraint \(x\geq0\). Is it enough to only set up the Lagrange multiplier equations for another equality constraint?

**Answer:** No. One must examine the boundary \(x=0\) or use KKT conditions to handle the inequality.

## Conclusion

For equality-constrained optimization problems, Lagrange multipliers provide the necessary condition \(\nabla f=\sum_j\lambda_j\nabla g_j\) at a regular local extremum. This condition arises from the objective gradient being perpendicular to every feasible tangent direction. The practical procedure is to form the Lagrangian, solve the derivative system, filter points satisfying the constraints, then classify via the Hessian on the tangent space and compare candidates. The method does not automatically guarantee that a stationary point is an extremum or a global extremum; one must check regularity conditions, boundaries, compactness, and inequality constraints when they appear.
