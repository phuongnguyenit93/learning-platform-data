# KKT conditions and constraint qualifications

In constrained optimization problems, the best solution must satisfy the limits of the problem, such as budget, capacity, time, or equilibrium relations. The Karush–Kuhn–Tucker (KKT) conditions combine the derivatives of the objective function with the derivatives of the constraints to describe candidate optima. However, KKT does not automatically hold at every optimal solution: **constraint qualifications** (CQ) are needed to guarantee the existence of Lagrange multipliers.

This lesson belongs to the **Optimization** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, where mathematical structures and analytical reasoning are used to model computational problems. We will construct the KKT system under a unified sign convention, understand primal feasibility, dual feasibility, and complementary slackness, distinguish necessary from sufficient conditions, and then examine LICQ, MFCQ, and Slater. The examples will show why constraint qualifications must be checked before applying KKT.

## 1. Constrained optimization model

A general optimization problem has the form:

\[
\begin{aligned}
\min_{x\in\mathbb R^n}\quad & f(x)\\
\text{subject to}\quad
&g_i(x)\le0,\quad i=1,\ldots,m,\\
&h_j(x)=0,\quad j=1,\ldots,p.
\end{aligned}
\]

Where:

- \(x\) is the decision variable vector.
- \(f:\mathbb R^n\to\mathbb R\) is the objective function to minimize.
- \(g_i\) are the inequality constraints.
- \(h_j\) are the equality constraints.

The feasible set is:

\[
\mathcal F=
\{x:g_i(x)\le0\ \forall i,\ h_j(x)=0\ \forall j\}.
\]

A point \(x^*\in\mathcal F\) is a global optimal solution if:

\[
f(x^*)\le f(x)\qquad\forall x\in\mathcal F.
\]

A local optimal solution only needs to achieve a value no greater than feasible points sufficiently close to it. KKT is often used to provide conditions for local optimal candidates; concluding global optimality requires additional structure, such as convexity.

## 2. Sign convention for constraints

In this lesson, all inequality constraints are written in the form:

\[
g_i(x)\le0.
\]

This convention needs to be stated explicitly because some references use \(g_i(x)\ge0\), which changes the signs of the multipliers in the Lagrangian.

For example, the upper bound \(x\le b\) is written:

\[
g(x)=x-b\le0.
\]

The lower bound \(x\ge a\) is written:

\[
g(x)=a-x\le0.
\]

An equality constraint can be written \(h(x)=0\); the multiplier associated with an equality is unrestricted in sign.

If the original problem is maximizing \(f\), it can be converted to minimizing \(-f\), or the Lagrangian can be constructed under a separate maximization convention. One should not mix formulas from two conventions in the same calculation.

## 3. The Lagrangian function

For the minimization problem with constraints in the form above, define the **Lagrangian function**:

\[
\boxed{
L(x,\lambda,\nu)
=f(x)+\sum_{i=1}^{m}\lambda_i g_i(x)
+\sum_{j=1}^{p}\nu_j h_j(x).
}
\]

Where:

- \(\lambda_i\) is the Lagrange multiplier of the inequality and must be nonnegative.
- \(\nu_j\) is the Lagrange multiplier of the equality and can take any real value.

Sign condition:

\[
\boxed{\lambda_i\ge0,\quad i=1,\ldots,m.}
\]

The Lagrangian combines the objective function and the constraints into a single expression. Its derivatives produce the stationarity condition; the multipliers also express the extent to which a constraint affects the solution.

For an inequality \(g(x)\le0\), if the constraint is inactive at the solution, the corresponding multiplier will be 0 by complementary slackness. If the constraint is active, the multiplier can be positive or equal to 0.

## 4. The four groups of KKT conditions

Assume \(f\), \(g_i\), and \(h_j\) are differentiable. A point \(x^*\) together with multipliers \(\lambda^*,\nu^*\) satisfies the **KKT conditions** if the following four groups of conditions hold together.

### 4.1. Primal feasibility

The point must satisfy the original constraints:

\[
\boxed{
g_i(x^*)\le0,\qquad
h_j(x^*)=0.
}
\]

This is the primal feasibility condition. A point outside the feasible set cannot be a solution to the problem.

### 4.2. Dual feasibility

The multipliers of inequality constraints must be nonnegative:

\[
\boxed{\lambda_i^*\ge0.}
\]

This is the dual feasibility condition under the minimization and \(g_i\le0\) convention. The multipliers of equality constraints \(\nu_j^*\) have no sign condition.

### 4.3. Stationarity condition

The gradient of the Lagrangian with respect to the decision variables must be 0:

\[
\boxed{
\nabla f(x^*)
+\sum_{i=1}^{m}\lambda_i^*\nabla g_i(x^*)
+\sum_{j=1}^{p}\nu_j^*\nabla h_j(x^*)=0.
}
\]

This is the stationarity condition. It balances the objective gradient with the normal directions of the relevant constraints.

### 4.4. Complementary slackness

For each inequality constraint:

\[
\boxed{\lambda_i^*g_i(x^*)=0.}
\]

This is the complementary slackness condition. The product being 0 means:

- If \(g_i(x^*)<0\), the constraint has slack and \(\lambda_i^*=0\).
- If \(\lambda_i^*>0\), the constraint must be active: \(g_i(x^*)=0\).
- If \(g_i(x^*)=0\), the multiplier can be positive or equal to 0.

One must not infer in reverse that every active constraint has a positive multiplier.

## 5. Active constraint set

At a feasible point \(x^*\), the index set of active inequality constraints is:

\[
\boxed{I(x^*)=\{i:g_i(x^*)=0\}.}
\]

Inactive constraints have \(g_i(x^*)<0\). By complementary slackness, the multiplier of an inactive constraint is 0.

Therefore, when solving KKT, we often:

1. Guess or determine the active constraint set.
2. Set the active constraints equal to 0.
3. Set the multipliers of inactive constraints to 0.
4. Solve the stationarity equations together with the sign conditions.
5. Re-check all feasibility and complementary slackness conditions.

This is the active-set approach. With multiple constraints, one should not skip the checking step because an assumed active set may lead to a solution that fails the multiplier signs or violates constraints.

## 6. Geometric meaning of the stationarity condition

At a smooth unconstrained minimum, the gradient must be 0. When constraints are present, we may only move in directions that do not violate feasibility. Therefore, the objective gradient does not necessarily equal 0; it can be balanced by the gradients of the active constraints.

For a single active constraint \(g(x)=0\), the gradient \(\nabla g(x^*)\) is usually perpendicular to the boundary surface. The condition:

\[
\nabla f(x^*)+\lambda^*\nabla g(x^*)=0
\]

states that the objective gradient is parallel to the normal of the boundary.

With multiple active constraints, the objective gradient lies in a linear combination of the active constraint gradients and the equality constraint gradients. Constraint qualifications help ensure this local geometry can be represented by finite multipliers.

## 7. KKT example with one inequality constraint

Consider the problem:

\[
\begin{aligned}
\min_x\quad &(x-2)^2\\
\text{subject to}\quad &x\le1.
\end{aligned}
\]

Write the constraint according to the convention:

\[
g(x)=x-1\le0.
\]

Lagrangian:

\[
L(x,\lambda)=(x-2)^2+\lambda(x-1).
\]

The KKT conditions:

**Primal feasibility**

\[
x^*-1\le0.
\]

**Dual feasibility**

\[
\lambda^*\ge0.
\]

**Stationarity**

\[
2(x^*-2)+\lambda^*=0.
\]

**Complementary slackness**

\[
\lambda^*(x^*-1)=0.
\]

If the constraint is inactive, \(x^*<1\) so \(\lambda^*=0\). The stationarity equation gives \(x^*=2\), contradicting \(x^*<1\). Therefore, the constraint must be active:

\[
x^*=1.
\]

Substituting into the stationarity condition:

\[
2(1-2)+\lambda^*=0
\Rightarrow \lambda^*=2.
\]

We obtain the KKT solution:

\[
\boxed{x^*=1,\qquad\lambda^*=2.}
\]

The objective function is strictly convex and the feasible region is convex, so this solution is also the unique global minimum.

## 8. KKT example with an equality constraint

Consider:

\[
\begin{aligned}
\min_{x,y}\quad &x^2+y^2\\
\text{subject to}\quad &x+y=1.
\end{aligned}
\]

Let \(h(x,y)=x+y-1=0\). Lagrangian:

\[
L(x,y,\nu)=x^2+y^2+\nu(x+y-1).
\]

Stationarity condition:

\[
\begin{cases}
2x+\nu=0,\\
2y+\nu=0.
\end{cases}
\]

Hence \(x=y\). Combining with the constraint:

\[
x+y=1\Rightarrow x=y=\frac12.
\]

Multiplier:

\[
\nu=-1.
\]

Therefore, the solution is:

\[
\boxed{(x^*,y^*)=(1/2,1/2).}
\]

There is no sign condition on \(\nu\). The objective function is strictly convex and the constraint is affine, so this is the unique global optimal solution.

## 9. Are KKT conditions necessary or sufficient?

Two statements must be distinguished:

- **Necessary condition:** if \(x^*\) is a local optimal solution, then there exist KKT multipliers satisfying the system of conditions.
- **Sufficient condition:** if a feasible point together with multipliers satisfies KKT, then that point is an optimal solution.

The two statements require different assumptions.

In general nonconvex problems, KKT is usually a necessary condition under a suitable constraint qualification, but is not sufficient to guarantee a minimum. A saddle point or a maximum may also satisfy the stationarity equations.

In convex problems, the KKT conditions can become a sufficient condition for global optimality. Specifically, if:

- \(f\) is a convex function;
- each \(g_i\) is a convex function;
- each \(h_j\) is an affine function;
- the point and multipliers satisfy KKT;

then that point is a global optimal solution.

If \(f\) is strictly convex on the feasible set, the global optimal solution, if it exists, is unique.

## 10. Short proof of sufficiency in convex problems

Suppose \(x^*,\lambda^*,\nu^*\) satisfy KKT and the problem is convex as in the previous section. For every feasible point \(x\), differentiable convexity gives:

\[
f(x)\ge f(x^*)+\nabla f(x^*)^T(x-x^*).
\]

From the stationarity condition:

\[
\nabla f(x^*)=
-\sum_i\lambda_i^*\nabla g_i(x^*)
-\sum_j\nu_j^*\nabla h_j(x^*).
\]

For convex functions \(g_i\):

\[
g_i(x)\ge g_i(x^*)+
\nabla g_i(x^*)^T(x-x^*).
\]

Because \(x\) is feasible and \(g_i(x)\le0\), while \(g_i(x^*)\le0\), combining \(\lambda_i^*\ge0\) and complementary slackness \(\lambda_i^*g_i(x^*)=0\), we have:

\[
\lambda_i^*\nabla g_i(x^*)^T(x-x^*)\le0.
\]

For affine constraints \(h_j\), both \(x\) and \(x^*\) satisfy \(h_j=0\), so:

\[
\nabla h_j(x^*)^T(x-x^*)=0.
\]

Substituting into the inequality for \(f\), it follows that:

\[
f(x)\ge f(x^*).
\]

Since this holds for every feasible point \(x\), \(x^*\) is a global optimal solution.

## 11. Why are constraint qualifications needed?

The KKT conditions express the objective gradient as a linear combination of the active constraint gradients. If the constraint gradients are degenerate or fail to accurately represent the geometry of the feasible set near the optimal point, KKT multipliers may not exist even though the point is truly optimal.

A **constraint qualification** (CQ) is a condition on the geometry or derivatives of the constraints, used to guarantee that the Lagrange/KKT multiplier theorem applies.

A CQ is not an additional constraint of the problem. It is a technical assumption about how the constraints describe the feasible set at the point under consideration.

Some common CQs:

- LICQ: the gradients of the active constraints are linearly independent.
- MFCQ: there exists a feasible direction that strictly decreases the active inequality constraints while preserving the equality constraints to first order.
- Slater: in a convex problem, there exists a strictly feasible point for all inequality constraints.

These conditions differ in scope and strength; they must not be treated as the same assumption.

## 12. LICQ: linear independence condition

The **Linear Independence Constraint Qualification (LICQ)** at a feasible point \(x^*\) requires the following set of gradients to be linearly independent:

\[
\{\nabla g_i(x^*):i\in I(x^*)\}
\cup
\{\nabla h_j(x^*):j=1,\ldots,p\}.
\]

In other words, the gradients of all active inequalities together with the gradients of all equality constraints must be linearly independent.

LICQ is a strong local condition. It ensures that the active constraint normals have no linear redundancy, and is a sufficient CQ for KKT multipliers to exist at a local optimal solution under standard differentiability assumptions.

If LICQ holds, the KKT multipliers are usually unique at that point. If LICQ fails, one cannot immediately conclude that KKT fails; a weaker CQ may still hold.

### Example where LICQ holds

In \(\mathbb R^2\), consider two active constraints:

\[
g_1(x,y)=x\le0,\qquad
g_2(x,y)=y\le0.
\]

At the origin:

\[
\nabla g_1=(1,0),\qquad
\nabla g_2=(0,1).
\]

The two vectors are linearly independent, so LICQ holds.

### Example where LICQ fails

Consider:

\[
g_1(x,y)=x\le0,\qquad
g_2(x,y)=2x\le0.
\]

At a point on the boundary \(x=0\), the two gradients are \((1,0)\) and \((2,0)\), which are linearly dependent. LICQ does not hold. Nevertheless, the two constraints describe the same half-plane; redundancy does not necessarily cause the problem to lose solutions or cause MFCQ to fail.

## 13. MFCQ: Mangasarian–Fromovitz condition

The **Mangasarian–Fromovitz Constraint Qualification (MFCQ)** at a feasible point \(x^*\) consists of two requirements:

1. The gradients of the equality constraints are linearly independent.
2. There exists a direction \(d\) such that:

\[
\nabla h_j(x^*)^Td=0
\quad\forall j,
\]

and:

\[
\boxed{\nabla g_i(x^*)^Td<0
\quad\forall i\in I(x^*).}
\]

The direction \(d\) preserves the equality constraints to first order and strictly decreases all active inequality constraints. It is a direction pointing into the interior of the active constraints at the first-order approximation level.

MFCQ is weaker than LICQ: LICQ implies MFCQ, but MFCQ does not necessarily imply LICQ. MFCQ is still sufficient to guarantee the existence of KKT multipliers at a local optimal solution under standard differentiability assumptions.

### Example

Consider at the origin two constraints:

\[
g_1(x,y)=x\le0,\qquad
g_2(x,y)=y\le0.
\]

Choose \(d=(-1,-1)\). Then:

\[
\nabla g_1^Td=-1<0,\qquad
\nabla g_2^Td=-1<0.
\]

There are no equality constraints, so MFCQ holds.

If there are equality constraints, the direction \(d\) must also be orthogonal to all equality gradients. That condition may shrink the set of first-order feasible directions or make it empty.

## 14. Slater: strictly feasible point in convex problems

**Slater's condition** is an important CQ for convex problems. For a minimization model with convex inequality functions and affine equality constraints, Slater requires the existence of a point \(x_s\) such that:

\[
h_j(x_s)=0\quad\forall j,
\]

and:

\[
\boxed{g_i(x_s)<0\quad\forall i.}
\]

The point \(x_s\) satisfies all inequalities strictly, while still satisfying the equalities.

In the case with no equality constraints, one only needs a point lying strictly in the interior of all inequality regions. When affine equalities are present, the Slater point must lie on the affine space defined by the equalities.

In finite-dimensional convex problems with standard regularity conditions, Slater guarantees strong duality and supports the existence of KKT multipliers at an attained optimal solution. Slater is a condition meant for convex structure; it should not be used as a general CQ for arbitrary nonconvex problems.

### Example where Slater holds

Consider:

\[
\min_x (x-2)^2
\quad\text{subject to}\quad x-1\le0.
\]

Choose \(x_s=0\). We have:

\[
g(x_s)=0-1=-1<0.
\]

Because both the objective function and the constraint are convex, Slater's condition is satisfied.

### Case with no strictly feasible point

If an affine equality constraint forces the variables onto the boundary of an inequality, a point satisfying the inequality strictly may not exist. In that case, standard Slater fails, even though the problem still has a solution and KKT multipliers may exist. One must use a relative Slater version or another CQ suited to the feasible region.

## 15. Relationships between LICQ, MFCQ, and Slater

The three conditions have different roles:

| Condition | Primary scope | Idea |
|---|---|---|
| LICQ | Differentiable problems, local analysis | Active constraint gradients are linearly independent |
| MFCQ | Differentiable problems, local analysis | There is a direction strictly decreasing active inequalities and preserving equalities to first order |
| Slater | Convex problems | There is a strictly feasible point for the inequalities |

In standard differentiable models:

\[
\boxed{\text{LICQ}\Rightarrow\text{MFCQ}.}
\]

The converse does not hold in general. Slater is not merely another version of LICQ or MFCQ; it exploits convexity and can hold even when active constraint gradients are linearly dependent.

A CQ failing does not mean KKT is definitely false. It only means the theorem using that CQ no longer guarantees the conclusion. A weaker CQ may still hold or the solution may still have KKT multipliers due to the specific structure of the problem.

## 16. Example where CQ fails: optimal solution without KKT multipliers

Consider a single-variable problem:

\[
\begin{aligned}
\min_x\quad &f(x)=-x\\
\text{subject to}\quad &g(x)=x^2\le0.
\end{aligned}
\]

Because \(x^2\ge0\), the condition \(x^2\le0\) can only occur when \(x=0\). The feasible set is:

\[
\mathcal F=\{0\}.
\]

Since there is only one feasible point, \(x^*=0\) is the global optimal solution.

However:

\[
g(0)=0,\qquad g'(0)=0,\qquad f'(0)=-1.
\]

The KKT stationarity condition would require:

\[
f'(0)+\lambda g'(0)=0
\]

that is:

\[
-1+\lambda\cdot0=0,
\]

which cannot happen for any finite \(\lambda\).

At the origin, LICQ fails because the gradient of the active constraint is 0. MFCQ also fails because there is no direction \(d\) satisfying:

\[
g'(0)d=0\cdot d<0.
\]

The example proves that an optimal solution can still fail to satisfy KKT if an appropriate constraint qualification is missing.

## 17. Fritz–John conditions and abnormal multipliers

When no CQ is assumed, a more general necessary condition often used is the **Fritz–John conditions**. For differentiable problems, at a local optimal solution under suitable assumptions, there exist multipliers:

\[
\lambda_0\ge0,\qquad \lambda_i\ge0,\qquad \nu_j\in\mathbb R,
\]

not all simultaneously zero, such that:

\[
\lambda_0\nabla f(x^*)
+\sum_i\lambda_i\nabla g_i(x^*)
+\sum_j\nu_j\nabla h_j(x^*)=0,
\]

together with primal feasibility and:

\[
\lambda_i g_i(x^*)=0.
\]

If \(\lambda_0>0\), one can divide all multipliers by \(\lambda_0\) to normalize \(\lambda_0=1\), obtaining the KKT form.

If \(\lambda_0=0\), we have the **abnormal multiplier** case: the stationarity equation does not need to contain the gradient of the objective function. This usually reflects degeneracy in the constraint description.

In the example of section 16, at \(x=0\), choose \(\lambda_0=0\) and \(\lambda=1\). Then:

\[
0\cdot f'(0)+1\cdot g'(0)=0.
\]

The Fritz–John conditions are satisfied, even though KKT cannot be satisfied because \(\lambda_0\) cannot be normalized to 1.

Fritz–John helps explain the role of CQs: a CQ rules out the abnormal multiplier case and allows normalizing the coefficient of the objective gradient.

## 18. KKT in convex problems and duality

For convex problems, the Lagrangian is also connected to the **dual function**:

\[
q(\lambda,\nu)=\inf_x L(x,\lambda,\nu),
\qquad \lambda\ge0.
\]

For every feasible point \(x\), we have:

\[
q(\lambda,\nu)\le f(x).
\]

Therefore, the dual value provides a lower bound for the optimal value of the minimization problem. The dual problem seeks multipliers to make this lower bound as large as possible.

**Weak duality** always holds in the appropriate setting: the dual optimal value does not exceed the primal optimal value. **Strong duality** occurs when the two values are equal. In many convex problems, Slater is a common sufficient condition to guarantee strong duality.

When strong duality holds and the optimal solution is attained, the KKT conditions express the equilibrium between the primal problem and the dual problem. This is why KKT appears in many convex optimization algorithms.

## 19. Meaning of Lagrange multipliers

The multiplier of an active constraint is often interpreted as the **shadow price** of the constraint: it describes the marginal change in the optimal value when relaxing or tightening the bound, under suitable differentiability and stability assumptions.

In the example:

\[
\min_x (x-2)^2\quad\text{subject to }x\le b,
\]

when \(b<2\), the solution is \(x^*=b\), optimal value:

\[
v(b)=(b-2)^2.
\]

Derivative with respect to \(b\):

\[
v'(b)=2(b-2).
\]

At \(b=1\), \(v'(1)=-2\). The KKT multiplier from section 7 is \(\lambda^*=2\), so:

\[
v'(1)=-\lambda^*.
\]

Under the constraint convention \(x-b\le0\), increasing \(b\) relaxes the bound and decreases the optimal value. The negative sign of the derivative reflects that improvement. Interpreting multipliers as sensitivity only holds when assumptions on the solution and value function are satisfied; a multiplier cannot always be read directly as a derivative.

## 20. KKT with bound constraints

Box constraints often have the form:

\[
\ell_i\le x_i\le u_i.
\]

They can be converted into two inequalities:

\[
\ell_i-x_i\le0,\qquad x_i-u_i\le0.
\]

Each bound has its own nonnegative multiplier and complementary slackness condition. For example:

- If \(x_i>\ell_i\), the multiplier for the lower bound must be 0.
- If \(x_i<u_i\), the multiplier for the upper bound must be 0.
- If the variable is exactly at a bound, the corresponding multiplier can be positive or equal to 0.

For a variable lying in the open interval \(\ell_i<x_i<u_i\), both constraints are inactive, so both bound multipliers are 0. Then the stationarity condition for that coordinate reduces to the unconstrained condition.

## 21. Second-order conditions and KKT

KKT is mainly a first-order condition. In nonconvex problems, a point satisfying KKT is not necessarily a minimum. One may need to examine the Hessian of the Lagrangian:

\[
\nabla_{xx}^2L(x^*,\lambda^*,\nu^*).
\]

For a local minimum, the second-order necessary condition usually requires the quadratic form of the Lagrangian Hessian to be nonnegative on the **critical cone**, which is the set of first-order feasible directions along which the first-order objective derivative does not decrease.

A strict second-order sufficient condition usually requires the quadratic form to be positive on every nonzero direction in the critical cone, together with suitable constraint qualifications. This part goes beyond the first-order KKT system, but serves as a reminder that classifying candidates in nonconvex problems requires additional curvature information.

## 22. Procedure for solving a KKT problem

1. **Put the problem into standard form:** determine minimization or maximization; write all inequalities as \(g_i(x)\le0\), and all equalities as \(h_j(x)=0\).
2. **Check differentiability:** determine whether the derivatives of the objective and constraints exist at the point of interest.
3. **Identify the feasible region:** check whether the problem has feasible points and identify constraints that may be active.
4. **Choose a CQ:** check LICQ or MFCQ for general differentiable problems; for convex problems, check whether Slater holds.
5. **Form the Lagrangian:** use the right signs and the right types of multipliers.
6. **Write the four KKT groups:** primal feasibility, dual feasibility, stationarity, and complementary slackness.
7. **Consider active sets:** test active/inactive constraint cases if needed.
8. **Solve the system:** find variables and multipliers while maintaining the sign conditions.
9. **Verify:** substitute the solution back into all constraints, stationarity equations, and complementary slackness conditions.
10. **Conclude appropriately:** if the problem is convex and satisfies sufficiency conditions, conclude global optimality; otherwise, only record the KKT candidate and analyze further.

## 23. Python code illustrating a simple KKT problem

SciPy can be used to find a numerical solution to the problem:

\[
\min_x (x-2)^2\quad\text{subject to }1-x\ge0.
\]

SciPy represents inequality constraints as nonnegative functions, so the condition \(x\le1\) is passed as \(1-x\ge0\). This is the library's interface convention, which differs from the \(g(x)\le0\) convention we use when writing KKT.

~~~python
from scipy.optimize import minimize

def objective(x):
    return (x[0] - 2.0) ** 2

constraints = [
    {"type": "ineq", "fun": lambda x: 1.0 - x[0]}
]

result = minimize(
    objective,
    x0=[0.0],
    constraints=constraints,
    method="SLSQP",
)

print("success:", result.success)
print("x*:", result.x)
print("objective:", result.fun)
~~~

The expected numerical solution is close to \(x^*=1\), with objective value equal to 1. To find the KKT multiplier, use the stationarity condition under the convention \(g(x)=x-1\le0\):

\[
2(x^*-2)+\lambda^*=0
\Rightarrow\lambda^*=2.
\]

Numerical algorithms may return small errors; one should check the residuals of the constraints and stationarity conditions rather than requiring floating-point results to equal exactly 1.

## 24. Common mistakes

**Mixing sign conventions.** For a minimization problem with \(g_i\le0\), inequality multipliers are nonnegative and the Lagrangian adds \(\lambda_i g_i\). If switching to \(g_i\ge0\), the convention must be changed accordingly.

**Assuming equality multipliers must be nonnegative.** The multiplier \(\nu_j\) of \(h_j=0\) is an unrestricted real number.

**Forgetting complementary slackness.** Writing only that the Lagrangian gradient equals 0 is not enough; \(\lambda_i g_i(x)=0\) must hold.

**Assuming every active constraint has a positive multiplier.** An active constraint can still have a multiplier equal to 0.

**Applying KKT as a necessary condition without checking CQ.** An optimal solution may have no KKT multipliers when constraints are degenerate.

**Treating KKT as a sufficient condition in all problems.** For nonconvex problems, a point satisfying KKT may not be a minimum. Convexity of the objective and constraints provides an important sufficient condition.

**Confusing LICQ, MFCQ, and Slater.** LICQ/MFCQ are local differential CQs; Slater exploits convexity and a strictly feasible point.

**Using Slater when the problem is nonconvex.** Classical Slater's condition requires convex inequality functions and affine equality constraints in a convex model.

**Ignoring boundaries or non-differentiable points.** The zero-gradient condition does not cover all extrema; boundaries and other critical points must be checked.

**Reading multipliers as sensitivity without checking assumptions.** The shadow price interpretation requires a stable solution and appropriate differentiability conditions.

## 25. Self-check

1. Write the general minimization model with inequalities \(g_i(x)\le0\) and equalities \(h_j(x)=0\).
2. Write the Lagrangian according to the lesson's sign convention.
3. Name the four groups of KKT conditions.
4. What sign condition must inequality multipliers satisfy?
5. Are equality multipliers restricted in sign?
6. What does complementary slackness \(\lambda_i g_i(x)=0\) indicate when a constraint is inactive?
7. Which set of gradients does LICQ require to be linearly independent?
8. What conditions must the direction \(d\) satisfy in MFCQ?
9. What is the implication relationship between LICQ and MFCQ?
10. What point does Slater require to exist in a convex problem?
11. Why is Slater not a general CQ for nonconvex problems?
12. Given the problem \(\min (x-2)^2\) with \(x\le1\). Find the KKT solution and multiplier.
13. Given the problem \(\min x^2+y^2\) with \(x+y=1\). Find the solution and equality multiplier.
14. Can an optimal solution exist without KKT multipliers? Give an example.
15. What conditions make KKT a sufficient condition for global optimality?

**Suggested answers:**

1. \(\min f(x)\) with \(g_i(x)\le0\), \(h_j(x)=0\).
2. \(L=f+\sum_i\lambda_i g_i+\sum_j\nu_jh_j\).
3. Primal feasibility, dual feasibility, stationarity, and complementary slackness.
4. \(\lambda_i\ge0\).
5. No; \(\nu_j\in\mathbb R\).
6. If \(g_i(x)<0\), then \(\lambda_i=0\).
7. The gradients of all active inequalities and all equalities.
8. \(\nabla h_j^Td=0\) for all equalities and \(\nabla g_i^Td<0\) for all active inequalities.
9. LICQ implies MFCQ; the converse does not hold in general.
10. A point satisfying all affine equalities and all convex inequalities strictly.
11. Classical Slater relies on convexity; for nonconvex problems, another CQ is needed.
12. \(x^*=1,\lambda^*=2\).
13. \((x^*,y^*)=(1/2,1/2)\), \(\nu^*=-1\).
14. Yes. \(\min -x\) with \(x^2\le0\) has only the feasible point \(x=0\); the constraint gradient there is 0 so KKT stationarity cannot be satisfied.
15. A differentiable convex problem with convex objective, convex inequalities, and affine equalities; when a point and multipliers satisfy KKT, that point is globally optimal.

## Conclusion

The KKT conditions consist of primal feasibility, dual feasibility, stationarity, and complementary slackness. Under the minimization and \(g_i\le0\) inequality convention, inequality multipliers are nonnegative, equality multipliers are free in sign, and the product of a multiplier and its constraint slack must equal 0. KKT is generally a necessary condition for local optimal solutions when a constraint qualification such as LICQ or MFCQ holds. In convex problems, Slater is an important constraint qualification that helps guarantee duality properties and the existence of multipliers; KKT can then characterize global optimal solutions. Without a CQ, an optimal solution may still exist without KKT multipliers, as in the degenerate constraint example \(x^2\le0\). Therefore, when solving an optimization problem, one must specify the sign convention, check constraint qualifications, solve all four KKT groups, and only draw conclusions appropriate to the convex structure or higher-order conditions.
