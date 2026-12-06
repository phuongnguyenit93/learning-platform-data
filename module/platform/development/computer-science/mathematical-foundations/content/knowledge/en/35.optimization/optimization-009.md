# Linear programming and polyhedral geometry

Linear Programming (LP) is a method for optimizing a linear objective function subject to a set of linear constraints. Decision variables represent the choices to be found; the objective function measures benefit or cost; inequalities and equations describe resource limits, capacity, demand, or operating conditions.

Geometrically, each linear constraint defines a half-space. The intersection of half-spaces and hyperplanes forms a **polyhedron**, which is the feasible region of the problem. This region is convex: if two plans are both feasible, every convex combination of them is also feasible. When the feasible region is a bounded polyhedron, it is a bounded convex polyhedron (polytope); if an optimal solution exists, an optimal vertex can be found. This property is the foundation of the graphical method in two variables and the simplex algorithm in larger problems.

## 1. Linear programming model

### 1.1. Three components

An LP model has three components:

- **Decision variables:** the quantities to choose, usually denoted \(x_1,\ldots,x_n\).
- **Objective function:** represents the quantity to maximize or minimize.
- **Constraints:** linear equations or inequalities limiting the choices.

For example, a factory manufactures two products. Let x be the number of units of product A and y be the number of units of product B. The profit per unit is 40 and 30, respectively. If resources are limited, we want to choose x and y to maximize:

\[
\max z=40x+30y.
\]

Resource constraints will be written as linear inequalities.

### 1.2. General form

A common LP form:

\[
\boxed{
\begin{aligned}
\text{maximize/minimize}\quad
&c^Tx\\
\text{subject to}\quad
&Ax\leq b,\\
&x\geq0.
\end{aligned}
}
\]

Where:

- \(x\in\mathbb R^n\) is the decision variable vector.
- \(c\in\mathbb R^n\) is the objective coefficient vector.
- \(A\in\mathbb R^{m\times n}\) is the constraint coefficient matrix.
- \(b\in\mathbb R^m\) is the bound vector.
- \(x\geq0\) means each variable is nonnegative.

The notation \(c^Tx\) is the dot product:

\[
c^Tx=\sum_{j=1}^{n}c_jx_j.
\]

### 1.3. Linearity

A linear objective function or constraint has the form of a weighted sum of variables plus a constant. Each variable appears only to the first power, with no products between variables.

Linear examples:

\[
3x+5y\leq100,\qquad
\max(7x+2y).
\]

Nonlinear examples:

\[
xy\leq100,\qquad
x^2+y^2\leq25,\qquad
\max\frac{x}{y}.
\]

A problem with a nonlinear objective function or nonlinear constraint is not an LP, even though it may still be an optimization problem.

### 1.4. Continuous variables

In standard LP, variables can take real values. If x represents the quantity of indivisible products, requiring x to be an integer creates an Integer Linear Programming (ILP) problem. One must not automatically round an LP solution and assume the result remains optimal or even feasible for the integer problem.

## 2. Building a model from a practical scenario

### 2.1. Modeling procedure

When converting a scenario into an LP:

1. **Identify decisions:** what quantities, allocation schedules, or activity levels need to be chosen?
2. **Define variables:** state clearly the meaning, units, and domain of each variable.
3. **Identify the objective:** maximize profit, output, or coverage; or minimize cost, time, or usage.
4. **List limits:** resources, budget, capacity, demand, balance, and minimum requirements.
5. **Write each constraint:** check units and inequality direction.
6. **Add variable domains:** nonnegative, bounded, or free depending on meaning.
7. **Validate the model:** test a simple plan and confirm it satisfies or violates the real-world conditions appropriately.

### 2.2. Production allocation example

A factory makes two products A and B:

- Each A requires 2 machine hours and 1 unit of material.
- Each B requires 1 machine hour and 2 units of material.
- The factory has 100 machine hours and 80 units of material.
- The profit per A is 40, and per B is 30.

Let:

\[
x=\text{number of product A},\qquad
y=\text{number of product B}.
\]

Objective function:

\[
\max z=40x+30y.
\]

Machine hour limit:

\[
2x+y\leq100.
\]

Material limit:

\[
x+2y\leq80.
\]

Cannot produce negative quantities:

\[
x\geq0,\qquad y\geq0.
\]

Complete model:

\[
\boxed{
\begin{aligned}
\max\quad&40x+30y\\
\text{subject to}\quad
&2x+y\leq100,\\
&x+2y\leq80,\\
&x,y\geq0.
\end{aligned}
}
\]

### 2.3. Checking units

In the constraint \(2x+y\leq100\), the coefficient 2 has units of machine hours per product A; the coefficient 1 has units of machine hours per product B. Both the left-hand side and right-hand side are measured in machine hours.

If a constraint adds quantities with different units without conversion factors, the model may be wrong even if the algebra looks valid.

### 2.4. Minimum limits

If a requirement must reach at least 20 units, we write:

\[
ax+by\geq20.
\]

Do not flip the direction to \(\leq\) without negating both sides. The direction of the inequality carries the practical meaning of the limit.

## 3. Polyhedra and feasible regions

### 3.1. Half-spaces

A linear inequality:

\[
a_1x_1+\cdots+a_nx_n\leq b
\]

defines a half-space. The boundary of the half-space is a hyperplane:

\[
a_1x_1+\cdots+a_nx_n=b.
\]

In two variables, a hyperplane is a line; in three variables, it is a plane.

### 3.2. Feasible region

The feasible region is the set of all vectors x satisfying every constraint:

\[
\mathcal F=\{x:Ax\leq b,\ x\geq0\}.
\]

Each constraint retains one half-space. The feasible region is the intersection of those half-spaces together with the other conditions.

If there is no vector satisfying all constraints, the feasible region is empty and the problem is infeasible.

### 3.3. Polyhedra

A polyhedron is the intersection of finitely many closed half-spaces. Because each linear constraint forms a convex set and the intersection of convex sets remains convex, the feasible region of an LP is always a convex set.

If a polyhedron is bounded, it is a polytope. A polyhedron can be unbounded, such as a region extending infinitely in one direction.

### 3.4. Convexity

A set \(\mathcal F\) is convex if for all \(x,y\in\mathcal F\) and \(0\leq\lambda\leq1\):

\[
\boxed{
\lambda x+(1-\lambda)y\in\mathcal F.
}
\]

For the constraint \(Ax\leq b\), we have:

\[
\begin{aligned}
A(\lambda x+(1-\lambda)y)
&=\lambda Ax+(1-\lambda)Ay\\
&\leq\lambda b+(1-\lambda)b\\
&=b.
\end{aligned}
\]

The nonnegativity condition is also preserved. Therefore, the feasible region of an LP is convex.

### 3.5. Convex combinations

The vector \(\lambda x+(1-\lambda)y\) is a convex combination of x and y. Intuitively, if two allocation plans both satisfy the linear limits, a proportional blend between them also satisfies the limits.

This property does not say that every arbitrary combination or every rounding is feasible; the coefficients must be nonnegative and sum to 1.

## 4. Vertices, extreme points, and basic feasible solutions

### 4.1. Vertices of a polyhedron

A vertex is a corner point of the polyhedron, where enough independent constraints are active to uniquely determine that point. In two dimensions, a vertex is usually the intersection of two non-parallel constraint boundaries.

### 4.2. Active constraints

For a constraint:

\[
a_i^Tx\leq b_i,
\]

it is active at x if:

\[
a_i^Tx=b_i.
\]

If the inequality has strict slack, that constraint is inactive at the point under consideration.

### 4.3. Extreme points

A point x of a convex set is an extreme point if x cannot be expressed as a strict convex combination of two distinct points in the set.

For a polyhedron, the extreme points are precisely the vertices.

### 4.4. Basic feasible solutions

In standard form:

\[
Ax=b,\qquad x\geq0,
\]

with A having full row rank m, a basic solution is formed by choosing m linearly independent columns as a basis, setting the nonbasic variables to 0, and solving for the basic variables.

If all basic variables are nonnegative, it is a basic feasible solution (BFS). BFSs correspond to vertices of the feasible region in standard form.

### 4.5. Theorem on optimal solutions at vertices

If the feasible region is a nonempty polytope, a linear objective function attains its maximum and minimum values at least at one vertex of that region.

Therefore, in a two-variable problem with a bounded feasible region, we only need to compute the objective value at the vertices to find the optimal solution.

In an unbounded problem, one must also check directions in which the objective function can increase or decrease without bound. One must not conclude a problem has an optimal solution just because a few vertices have been found.

## 5. Geometry of the objective function

### 5.1. Level sets

With a two-variable objective function:

\[
z=c_1x+c_2y,
\]

each fixed value z creates a line:

\[
c_1x+c_2y=z.
\]

The level lines are parallel to each other. When maximizing, we shift the level line in the direction that increases z; when minimizing, we shift in the direction that decreases z.

### 5.2. Gradient of the objective

The gradient of the linear function:

\[
\nabla z=
\begin{bmatrix}c_1\\c_2\end{bmatrix}
\]

is a vector perpendicular to the level lines and points in the direction of fastest increase in the Euclidean norm.

An optimal point usually occurs at the last position where the level line still touches the feasible region. The contact point may be a vertex or an entire edge if the objective function is parallel to an optimal edge.

### 5.3. Visualizing in three dimensions

With three variables, the constraints form planes bounding a polyhedral solid. The objective plane:

\[
c_1x_1+c_2x_2+c_3x_3=z
\]

is shifted in parallel until it reaches the final contact with the feasible region in the optimal direction.

In higher dimensions, we cannot draw directly, but the arguments about half-spaces, convexity, and vertices still hold.

## 6. Solving two-variable problems by the graphical method

### 6.1. Steps

For a two-variable LP:

1. Draw the boundary line of each constraint by replacing the inequality with an equality.
2. Determine the side satisfying the inequality using a test point.
3. Intersect the half-planes to obtain the feasible region.
4. Find all vertices, including intersections with the coordinate axes.
5. Compute the objective function at each vertex.
6. Select the largest or smallest value as required.

### 6.2. Production example

Consider the model:

\[
\begin{aligned}
\max\quad&z=40x+30y\\
\text{subject to}\quad
&2x+y\leq100,\\
&x+2y\leq80,\\
&x,y\geq0.
\end{aligned}
\]

Boundary lines:

\[
2x+y=100,\qquad x+2y=80.
\]

Axis intercepts:

- The first line intersects the x-axis at \((50,0)\), and the y-axis at \((0,100)\).
- The second line intersects the x-axis at \((80,0)\), and the y-axis at \((0,40)\).

Since both variables are nonnegative and both resources are bounded, the feasible vertices are:

\[
(0,0),\quad(50,0),\quad(40,20),\quad(0,40).
\]

The intersection of the two lines is found by:

\[
\begin{cases}
2x+y=100,\\
x+2y=80.
\end{cases}
\]

From the first equation \(y=100-2x\). Substituting into the second equation:

\[
x+2(100-2x)=80
\]

\[
-3x=-120\Rightarrow x=40,\qquad y=20.
\]

### 6.3. Comparing the objective at the vertices

| Vertex \((x,y)\) | \(z=40x+30y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((50,0)\) | 2,000 |
| \((40,20)\) | 2,200 |
| \((0,40)\) | 1,200 |

Thus the optimal solution:

\[
\boxed{x^*=40,\quad y^*=20,\quad z^*=2200.}
\]

The plan uses all 100 machine hours and 80 units of material.

### 6.4. Verifying the solution

Substitute \((40,20)\) into the constraints:

\[
2(40)+20=100\leq100,
\]

\[
40+2(20)=80\leq80,
\]

and \(x,y\geq0\). The solution is feasible. Comparing with all vertices shows it is optimal.

## 7. Statuses of an LP problem

### 7.1. Feasible problem

An LP is feasible if there exists at least one vector x satisfying all constraints. Such a vector is called a feasible solution, even if it is not necessarily optimal.

### 7.2. Infeasible problem

An LP is infeasible if the constraints contradict each other and the feasible region is empty.

Example:

\[
x\geq2,\qquad x\leq1.
\]

No value of x satisfies both conditions simultaneously.

### 7.3. Unbounded problem

A maximization problem is unbounded if the objective value can be increased without bound while maintaining feasibility.

Example:

\[
\max z=x+y,\qquad x,y\geq0.
\]

There is no upper bound on x or y, so z can grow arbitrarily large.

An unbounded feasible region does not necessarily make the optimization problem unbounded. Example:

\[
\max x,\quad 0\leq x\leq1,\quad y\geq0
\]

has a feasible region extending infinitely along y, yet the optimal value is still 1.

### 7.4. Unique optimal solution

An optimal solution is unique if only one feasible point achieves the best objective value. This usually happens when the final level line touches the feasible region at only a single vertex.

### 7.5. Multiple optimal solutions

If the objective function is parallel to an edge of the feasible region and attains its extremum along that entire edge, every point on the edge is optimal.

Example:

\[
\max z=x+y
\]

with:

\[
x+y\leq4,\qquad x,y\geq0.
\]

Every point on the segment \(x+y=4\), \(x,y\geq0\), achieves \(z=4\).

### 7.6. Degeneracy

A basic feasible solution is degenerate if at least one basic variable is equal to 0. Geometrically, at a vertex there may be more active constraints than the dimension required to determine the vertex.

Degeneracy can cause a step of the simplex algorithm not to improve the objective value even though the basis changes. In special cases, careless pivot selection can lead to cycling.

## 8. Converting a model to standard form

### 8.1. Commonly used standard form

A convenient form for algorithms:

\[
\boxed{
\begin{aligned}
\max\quad&c^Tx\\
\text{subject to}\quad
&Ax\leq b,\\
&x\geq0.
\end{aligned}
}
\]

Another standard form uses equations:

\[
Ax=b,\qquad x\geq0.
\]

In equation form, we add auxiliary variables to convert inequalities into equalities.

### 8.2. Less-than-or-equal constraints

For:

\[
a^Tx\leq b,
\]

add a slack variable \(s\geq0\):

\[
a^Tx+s=b.
\]

The variable s represents the unused amount of resource.

Example:

\[
2x+y\leq100
\]

is written:

\[
2x+y+s_1=100,\qquad s_1\geq0.
\]

### 8.3. Greater-than-or-equal constraints

For:

\[
a^Tx\geq b,
\]

subtract a surplus variable \(s\geq0\):

\[
a^Tx-s=b.
\]

Example:

\[
x+y\geq20
\]

becomes:

\[
x+y-s_1=20,\qquad s_1\geq0.
\]

### 8.4. Equality constraints

A constraint:

\[
a^Tx=b
\]

is already in equation form and needs no slack variable.

### 8.5. Free-sign variables

If a variable x is unrestricted in sign, represent:

\[
\boxed{x=x^+-x^-,\qquad x^+,x^-\geq0.}
\]

Then replace x with the difference of two nonnegative variables in the objective function and constraints.

### 8.6. Variables with nonzero lower bounds

If:

\[
x\geq l,
\]

let:

\[
x'=x-l,\qquad x'\geq0.
\]

Substitute \(x=x'+l\) into the model. This converts the lower bound into a nonnegativity condition.

### 8.7. Variables with upper bounds

If:

\[
l\leq x\leq u,
\]

let \(x'=x-l\), then:

\[
0\leq x'\leq u-l.
\]

For a nonnegative variable with an upper bound x≤u, one can keep the constraint x≤u as a separate row.

### 8.8. Negating the objective

Maximizing \(c^Tx\) is equivalent to minimizing \(-c^Tx\):

\[
\max c^Tx\quad\Longleftrightarrow\quad
\min -c^Tx.
\]

This is useful when using a library that only accepts minimization problems.

## 9. Idea of the simplex algorithm

### 9.1. Why not inspect every point?

The feasible region contains infinitely many points. If the region is a polytope, the vertex optimality theorem says an optimal solution can be found in the set of vertices. However, the number of vertices can be very large, so checking all of them is inefficient.

The simplex algorithm moves from one basic feasible solution to an adjacent basic feasible solution, usually improving the objective value at each step.

### 9.2. Intuition

In two dimensions, the algorithm walks along the edges of the feasible polygon. In higher dimensions, it moves between adjacent vertices of the polyhedron.

At each step, the algorithm selects:

- A nonbasic variable capable of improving the objective to enter the basis.
- A basic variable to leave the basis to maintain feasibility.
- A pivot to update the system of equations and the basic solution.

### 9.3. Optimality check

When no nonbasic variable can improve the objective according to the optimality condition of the simplex tableau, the current solution is optimal.

If there is an improving direction but no variable is bounded to leave the basis, the problem may be unbounded in that direction.

### 9.4. Pivoting

A pivot is an algebraic transformation equivalent to replacing one basic variable with a nonbasic variable. The pivot row and pivot column determine how the basic solution is updated.

### 9.5. Degeneracy and anti-cycling

In a degenerate solution, a pivot may not increase the objective value. Consistent pivot selection rules, such as Bland's rule in theory, help avoid cycling in exact arithmetic.

### 9.6. Complexity

Simplex typically works well in many practical applications, but has worst-case scenarios with an exponential number of steps. Interior-point methods are another family of methods that have polynomial guarantees in an appropriate computation model.

## 10. Duality of linear programming

### 10.1. Primal problem

Consider the primal form:

\[
\boxed{
\begin{aligned}
\max\quad&c^Tx\\
\text{subject to}\quad
&Ax\leq b,\\
&x\geq0.
\end{aligned}
}
\]

Suppose there are m constraints and n variables. Each primal constraint corresponds to a dual variable.

### 10.2. Dual problem

The corresponding dual problem:

\[
\boxed{
\begin{aligned}
\min\quad&b^Ty\\
\text{subject to}\quad
&A^Ty\geq c,\\
&y\geq0.
\end{aligned}
}
\]

Where \(y\in\mathbb R^m\). The number of dual variables equals the number of primal constraints; the number of dual constraints equals the number of primal variables.

### 10.3. Economic interpretation

In a production problem:

- \(b_i\) is the available amount of resource i.
- \(y_i\) can be interpreted as the marginal value or shadow price of one unit of resource i under the current model conditions.
- The constraint \(A^Ty\geq c\) requires the total dual value of resources used for one unit of an activity to be at least the direct benefit of that activity.

Duality provides a different perspective on the same optimization problem.

## 11. Weak duality and strong duality

### 11.1. Weak duality theorem

For any feasible solution x of the primal problem and y of the dual problem:

\[
\boxed{c^Tx\leq b^Ty.}
\]

Proof:

Because \(A^Ty\geq c\) and \(x\geq0\):

\[
c^Tx\leq(A^Ty)^Tx=y^TAx.
\]

Because \(Ax\leq b\) and \(y\geq0\):

\[
y^TAx\leq y^Tb=b^Ty.
\]

Combining the two inequalities:

\[
c^Tx\leq b^Ty.
\]

Therefore, every dual feasible solution produces an upper bound for the value of every primal feasible solution in a maximization problem.

### 11.2. Strong duality theorem

If both the primal and dual LP problems are feasible, then they have finite and equal optimal values:

\[
\boxed{c^Tx^*=b^Ty^*.}
\]

More precisely for finite-dimensional LP: if either problem has a finite optimal solution, then the other problem also has an optimal solution and the two optimal values are equal.

### 11.3. Certificate of optimality

If we find x feasible for the primal and y feasible for the dual, and:

\[
c^Tx=b^Ty,
\]

then by weak duality, both are optimal. This is a certificate of optimality that can be verified by linear multiplications and comparisons.

## 12. Duality and shadow price example

### 12.1. Primal problem

Consider:

\[
\begin{aligned}
\max\quad&3x+2y\\
\text{subject to}\quad
&x+y\leq4,\\
&x\leq2,\\
&y\leq3,\\
&x,y\geq0.
\end{aligned}
\]

Let \(u,v,w\) be the dual variables for the three limits, respectively.

### 12.2. Dual problem

We have:

\[
\boxed{
\begin{aligned}
\min\quad&4u+2v+3w\\
\text{subject to}\quad
&u+v\geq3,\\
&u+w\geq2,\\
&u,v,w\geq0.
\end{aligned}
}
\]

### 12.3. Two feasible solutions with the same value

Choose primal solution:

\[
x=2,\qquad y=2.
\]

Objective value:

\[
3(2)+2(2)=10.
\]

Choose dual solution:

\[
u=2,\qquad v=1,\qquad w=0.
\]

Check:

\[
u+v=3\geq3,\qquad
u+w=2\geq2.
\]

Dual value:

\[
4(2)+2(1)+3(0)=10.
\]

The two values are equal. By weak duality, both solutions are optimal.

### 12.4. Shadow prices

In the example, u=2 and v=1 are the shadow prices at the optimal solution under the local interpretation of the problem. When increasing the right-hand side of the first constraint by one unit and the optimal basis does not change, the optimal value can increase by approximately 2 units. For the second constraint, the corresponding increase is approximately 1 unit.

This is a marginal interpretation within a range of variation where the optimal basis remains unchanged. If a resource changes enough to change the optimal basis, the shadow price can change.

## 13. Complementary slackness conditions

### 13.1. Formula

For an optimal solution pair x and y in the primal–dual model above, complementary slackness:

\[
\boxed{
y_i\bigl(b_i-a_i^Tx\bigr)=0
\quad\text{for all }i,
}
\]

and:

\[
\boxed{
x_j\bigl((A^Ty)_j-c_j\bigr)=0
\quad\text{for all }j.
}
\]

### 13.2. Interpretation

First condition:

- If the dual variable \(y_i>0\), primal constraint i must be active.
- If primal constraint i has slack, the corresponding dual variable must equal 0.

Second condition:

- If the primal variable \(x_j>0\), dual constraint j must hold with equality.
- If dual constraint j has slack, the corresponding primal variable must equal 0.

### 13.3. Checking the example

With the solution:

\[
x=2,\quad y=2,\quad u=2,\quad v=1,\quad w=0,
\]

the primal constraints:

\[
x+y=4,\qquad x=2,\qquad y=2<3.
\]

The third constraint has slack so the dual variable w=0. Both variables x,y are positive so both corresponding dual constraints hold with equality:

\[
u+v=3,\qquad u+w=2.
\]

The complementary slackness conditions are satisfied.

## 14. Sensitivity analysis

### 14.1. Questions after finding a solution

An optimal solution answers the best plan under the current coefficients and limits. In practice, coefficients can change:

- Resources are added or reduced.
- Profits or costs change.
- Market demand changes.
- Productivity or resource consumption rates change.

Sensitivity analysis examines how the solution and optimal value respond to such changes.

### 14.2. Changing the right-hand side

For the model:

\[
\max c^Tx,\qquad Ax\leq b,\quad x\geq0,
\]

changing \(b_i\) changes the feasible region. The shadow price \(y_i^*\) indicates the local rate of change of the optimal value with respect to \(b_i\), while the optimal basis stays the same and feasibility conditions still hold.

### 14.3. Changing objective coefficients

Changing \(c_j\) changes the direction of the level lines. The current solution may remain optimal within a range of coefficient changes; outside that range, another vertex may become optimal.

### 14.4. Resource slack

For the constraint:

\[
a_i^Tx\leq b_i,
\]

the slack at solution x:

\[
s_i=b_i-a_i^Tx.
\]

If \(s_i=0\), the resource is fully used and the constraint is active. If \(s_i>0\), there is unused resource; complementary slackness forces the corresponding dual variable to be 0. Conversely, an active constraint can have a positive or zero shadow price. In degenerate cases, the dual solution and shadow prices may not be unique.

### 14.5. Limitations of sensitivity analysis

A shadow price is not the increase in optimal value for arbitrary changes. When a change exceeds the allowable range, the optimal basis may change and the local linear relationship no longer holds.

## 15. Implementing LP in Python

### 15.1. Using SciPy

The function scipy.optimize.linprog solves the minimization problem:

\[
\min c^Tx.
\]

Therefore, to solve the maximization problem \(40x+30y\), we pass the objective vector \((-40,-30)\).

~~~python
from scipy.optimize import linprog

# Maximize 40*x + 30*y
# subject to:
# 2*x + y <= 100
# x + 2*y <= 80
# x, y >= 0

result = linprog(
    c=[-40, -30],
    A_ub=[
        [2, 1],
        [1, 2],
    ],
    b_ub=[100, 80],
    bounds=[(0, None), (0, None)],
    method="highs",
)

if result.success:
    x, y = result.x
    maximum_profit = -result.fun
    print("x =", x)
    print("y =", y)
    print("maximum objective =", maximum_profit)
else:
    print("solver status:", result.message)
~~~

The expected optimal result is \(x=40\), \(y=20\), objective value 2200.

### 15.2. Equality constraints

If there is \(A_{eq}x=b_{eq}\), pass the corresponding equality matrices and vectors along with the inequality constraints.

### 15.3. Variable bounds

Each variable can have a lower bound and an upper bound. Example:

~~~python
bounds = [
    (0, 10),       # x1 between 0 and 10
    (2, None),     # x2 at least 2
    (None, None),  # x3 is free
]
~~~

### 15.4. Reading solver status

Do not only read the solution vector. Check:

- Whether the solver reports success or failure.
- The objective value.
- Whether constraints and bounds are satisfied within numerical tolerance.
- Whether the status is optimal, infeasible, or unbounded.
- Residuals and dual information if provided by the solver.

### 15.5. Independent solution verification

~~~python
import numpy as np

x = np.asarray(result.x)
A = np.asarray([[2, 1], [1, 2]])
b = np.asarray([100, 80])

assert np.all(A @ x <= b + 1e-8)
assert np.all(x >= -1e-8)
print("objective =", np.dot([40, 30], x))
~~~

The tolerance must be appropriate for the scale and precision of the problem; one should not use a fixed threshold uncritically for every model.

## 16. LP and integer linear programming

### 16.1. Difference in solution domain

LP allows variables to take real values within the constraint region. ILP requires some or all variables to be integers:

\[
x_j\in\mathbb Z.
\]

The integer solution domain is usually a discrete set, no longer a continuous convex region like the polyhedron of LP.

### 16.2. Why can rounding an LP solution be wrong?

Consider:

\[
x+y=1,\qquad x,y\geq0.
\]

The LP solution may be \((0.5,0.5)\). If x,y must be integers, this solution is invalid. Rounding both down gives \((0,0)\), which also violates the equality.

Even when rounding produces a feasible solution, it is not guaranteed to be optimal for ILP.

### 16.3. LP relaxation solution

Drop the integer condition to solve the LP relaxation. For a maximization problem where the integer domain is a subset of the relaxed domain, the LP optimal value is an upper bound for the integer optimal value. For a minimization problem, it is a lower bound.

Algorithms such as branch-and-bound use bounds from the LP relaxation to find the optimal integer solution.

## 17. Common mistakes

- **Unclear variable definitions:** the meaning and units of each variable must be stated.
- **Wrong constraint direction:** "does not exceed" is \(\leq\), "at least" is \(\geq\).
- **Omitting nonnegativity conditions:** quantity variables usually cannot be negative, unless the model explicitly states free variables.
- **Mixing units:** terms in the same constraint must have the same units after multiplying by coefficients.
- **Putting products or squares into LP:** \(xy\), \(x^2\) make the model nonlinear.
- **Confusing the feasible region with the optimal solution set:** the feasible region contains all valid plans; only part of it can be optimal.
- **Checking only a few points:** the graphical method needs to examine all vertices of the feasible polygon.
- **Missing axis intercepts:** vertices at \(x=0\) or \(y=0\) are often important.
- **Concluding an unbounded region implies an unbounded objective:** the region may extend in a direction that does not increase the objective.
- **Assuming every LP has an optimal solution:** an LP can be infeasible or unbounded.
- **Using shadow prices outside the stability range:** shadow prices are marginal information while the optimal basis does not change.
- **Confusing weak duality with strong duality:** weak duality gives an inequality between any pair of feasible solutions; strong duality gives equality at optimality when appropriate existence conditions hold.
- **Rounding an LP solution to substitute for ILP:** rounding can break feasibility and does not guarantee optimality.
- **Not checking solver status:** one must distinguish optimal, infeasible, unbounded, and numerical errors.

## 18. Procedure for solving and verifying an LP

When solving a problem:

1. **Read the requirements:** determine maximization or minimization.
2. **Define variables:** record meaning, units, and domain.
3. **Write the objective function:** check signs and units of coefficients.
4. **Write the constraints:** turn each practical limit into a linear row.
5. **Determine the feasible region:** check whether conditions contradict each other.
6. **Choose a solution method:** graphical for two variables; simplex or interior-point for large models.
7. **Classify status:** feasible, infeasible, unbounded, unique optimal, or multiple optimal solutions.
8. **Verify the solution:** substitute back into all constraints and recompute the objective.
9. **Perform dual analysis:** use shadow prices and complementary slackness to understand resources.
10. **Perform sensitivity analysis:** check the impact of changing coefficients and limits.
11. **Compare with reality:** check whether a continuous solution is appropriate or an integer model is needed.

## 19. Self-check

1. What are the three main components of a linear programming model?
2. Distinguish linear and nonlinear constraints with examples.
3. What is the feasible region of an LP?
4. Why is the feasible region of an LP a convex set?
5. Distinguish a polyhedron and a polytope.
6. How are vertices and extreme points related?
7. When can an optimal solution be found by comparing vertices?
8. Distinguish an infeasible problem and an unbounded problem.
9. How do slack and surplus variables differ?
10. How is a free-sign variable represented using two nonnegative variables?
11. Between which points does the simplex algorithm move?
12. Write the dual problem of the maximization primal form with \(Ax\leq b,x\geq0\).
13. What does weak duality state?
14. What does complementary slackness say about active constraints?
15. Over what range of changes can shadow prices be used?
16. Why can we not simply round an LP solution to solve an ILP?

**Suggested answers:**

1. Decision variables, objective function, and constraints.
2. \(2x+3y\leq10\) is linear; \(xy\leq10\) is nonlinear.
3. The set of all variable vectors satisfying all constraints and variable bounds.
4. Because each linear constraint defines a convex half-space and the intersection of convex sets remains convex.
5. A polyhedron is the intersection of finitely many half-spaces; a polytope is a bounded polyhedron.
6. For a polyhedron, extreme points are precisely the vertices.
7. When the feasible region is a nonempty polytope; a linear function attains its extrema at least at one vertex.
8. Infeasible means there is no plan satisfying the constraints; unbounded means the objective can improve without bound over the feasible region.
9. Slack is added to \(\leq\) constraints; surplus is subtracted from \(\geq\) constraints.
10. \(x=x^+-x^-\), with \(x^+,x^-\geq0\).
11. Between basic feasible solutions corresponding to adjacent vertices.
12. \(\min b^Ty\) with \(A^Ty\geq c,\ y\geq0\).
13. Every primal feasible solution has value no greater than the value of any dual feasible solution.
14. A positive dual variable can only correspond to an active primal constraint; a positive primal variable forces the corresponding dual constraint to hold with equality.
15. Within the range of changes where the optimal basis remains unchanged and the solution stays feasible.
16. Rounding can violate constraints and does not guarantee reaching an optimal integer solution.

## 20. Connection to subsequent topics

Linear programming combines algebraic models with convex geometry. Constraints define a polyhedral region; the linear objective function selects an optimal point or face on that region. The vertex optimality theorem explains the graphical method and the simplex algorithm, while standard form allows representing the problem using matrices and auxiliary variables.

Duality, strong duality, and complementary slackness provide optimality certificates as well as a way to interpret marginal resource values. Sensitivity analysis helps evaluate the stability of decisions when data changes. When variables must be integers, one must move to integer linear programming and methods such as branch-and-bound. These ideas are foundational for operations optimization, scheduling, resource allocation, networks, and machine learning.
