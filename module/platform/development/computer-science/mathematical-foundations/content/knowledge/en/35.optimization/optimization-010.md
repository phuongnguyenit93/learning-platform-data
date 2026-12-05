# Duality and bounds on optimal values

In an optimization problem, we often want to know the best achievable value without necessarily finding that solution immediately. For example, when scheduling, allocating servers, or choosing how to ship goods, a feasible solution gives us a concrete cost or profit; a bound can prove that no plan is better than a certain level. If we find a feasible plan and a bound that coincide, we have proven global optimality.

**Duality** is the principle of constructing a problem related to the original optimization problem. For linear programming, a feasible solution of the dual problem provides a bound on the optimal value of the primal problem. The strong duality theorem guarantees that the two optimal values are equal when the problem has a finite optimal solution. Complementary slackness conditions and dual certificates help verify optimality without comparing every possible plan.

## 1. The primal linear programming problem

A linear programming (LP) problem optimizes a linear function subject to linear constraints. The standard primal form used in this lesson is:

\[
\boxed{
\begin{aligned}
\text{Maximize}\quad & c^Tx\\
\text{subject to}\quad & Ax\le b,\\
&x\ge0.
\end{aligned}
}
\tag{P}
\]

Where:

- \(x\in\mathbb R^n\) is the vector of decision variables.
- \(c\in\mathbb R^n\) is the coefficient vector of the objective function.
- \(A\in\mathbb R^{m\times n}\) is the constraint coefficient matrix.
- \(b\in\mathbb R^m\) is the resource limit vector.
- The inequality \(Ax\le b\) is understood componentwise.

A vector \(x\) is **primal feasible** if it satisfies all constraints \(Ax\le b\) and \(x\ge0\). Its value \(c^Tx\) is an achievable objective value.

The primal optimal value, if it exists, is denoted:

\[
p^\star=\max\{c^Tx:Ax\le b,\ x\ge0\}.
\]

## 2. Constructing the dual problem

For the primal problem (P), the corresponding dual problem is:

\[
\boxed{
\begin{aligned}
\text{Minimize}\quad & b^Ty\\
\text{subject to}\quad & A^Ty\ge c,\\
&y\ge0.
\end{aligned}
}
\tag{D}
\]

The vector \(y\in\mathbb R^m\) has one dual variable for each primal constraint. Since the primal problem has \(m\) constraints and \(n\) variables, the dual problem has \(m\) variables and \(n\) constraints.

Pairs of coefficients are transposed through the matrix \(A\):

- Each primal constraint produces a dual variable.
- Each primal variable produces a dual constraint.
- The limit vector \(b\) becomes the dual objective coefficients.
- The objective vector \(c\) becomes the right-hand side of the dual constraints.

The dual optimal value is denoted:

\[
d^\star=\min\{b^Ty:A^Ty\ge c,\ y\ge0\}.
\]

## 3. Example of formulating the dual problem

A workshop produces two products \(x_1,x_2\). The profit per unit is 3 and 2, respectively. The workshop has two resources with limits of 4 and 5 units. Resource usage is described by:

\[
\begin{aligned}
x_1+x_2&\le4,\\
2x_1+x_2&\le5,\\
x_1,x_2&\ge0.
\end{aligned}
\]

Primal problem:

\[
\begin{aligned}
\text{Maximize}\quad &3x_1+2x_2\\
\text{subject to}\quad
&x_1+x_2\le4,\\
&2x_1+x_2\le5,\\
&x_1,x_2\ge0.
\end{aligned}
\]

Let \(y_1,y_2\) be the dual values associated with the two resources. Dual problem:

\[
\begin{aligned}
\text{Minimize}\quad &4y_1+5y_2\\
\text{subject to}\quad
&y_1+2y_2\ge3,\\
&y_1+y_2\ge2,\\
&y_1,y_2\ge0.
\end{aligned}
\]

The first dual constraint corresponds to product 1; the second constraint corresponds to product 2.

## 4. Weak duality: creating bounds on the optimal value

The weak duality theorem is the foundation for constructing bounds:

> For every primal feasible solution \(x\) and every dual feasible solution \(y\), we have \(c^Tx\le b^Ty\).

In other words, any feasible value of the primal maximization problem does not exceed any feasible value of the dual minimization problem.

### 4.1. Proof of weak duality

Since \(x\) is primal feasible:

\[
Ax\le b,\qquad x\ge0.
\]

Since \(y\) is dual feasible:

\[
A^Ty\ge c,\qquad y\ge0.
\]

From \(A^Ty\ge c\) and \(x\ge0\), multiplying componentwise and summing:

\[
c^Tx\le (A^Ty)^Tx=y^TAx.
\]

On the other hand, from \(Ax\le b\) and \(y\ge0\):

\[
y^TAx\le y^Tb=b^Ty.
\]

Combining these:

\[
\boxed{c^Tx\le y^TAx\le b^Ty.}
\]

Thus \(c^Tx\le b^Ty\).

### 4.2. How to read the bounds

In a primal maximization problem:

- A primal feasible solution gives a **lower bound** on the optimal value: \(c^Tx\le p^\star\).
- A dual feasible solution gives an **upper bound**: \(p^\star\le b^Ty\).

Therefore:

\[
\boxed{c^Tx\le p^\star\le b^Ty.}
\]

The distance between the two bounds:

\[
g=b^Ty-c^Tx\ge0
\]

is called the **duality gap** of that pair of feasible solutions. The smaller the gap, the more accurately we know where the optimal value lies.

## 5. Using duality to prove optimality

Suppose we find:

- A primal feasible solution \(x^\star\).
- A dual feasible solution \(y^\star\).
- Two equal objective values:

\[
c^Tx^\star=b^Ty^\star.
\]

By weak duality, every primal feasible solution \(x\) satisfies:

\[
c^Tx\le b^Ty^\star=c^Tx^\star.
\]

Thus no feasible solution has a value greater than \(x^\star\). Therefore \(x^\star\) is a primal optimal solution; at the same time \(y^\star\) is a dual optimal solution.

This is an **optimality certificate**: one only needs to check feasibility on both sides and the equality of the two objective values.

## 6. Example: finding two solutions with equal values

Reconsider the problem:

\[
\begin{aligned}
\max\quad &3x_1+2x_2\\
\text{subject to}\quad
&x_1+x_2\le4,\\
&2x_1+x_2\le5,\\
&x_1,x_2\ge0.
\end{aligned}
\]

Choose:

\[
x^\star=(1,3)^T.
\]

Check the constraints:

\[
1+3=4,\qquad 2\cdot1+3=5.
\]

Feasible solution and objective value:

\[
c^Tx^\star=3\cdot1+2\cdot3=9.
\]

The dual problem is:

\[
\begin{aligned}
\min\quad &4y_1+5y_2\\
\text{subject to}\quad
&y_1+2y_2\ge3,\\
&y_1+y_2\ge2,\\
&y_1,y_2\ge0.
\end{aligned}
\]

Choose:

\[
y^\star=(1,1)^T.
\]

We have:

\[
1+2\cdot1=3,\qquad 1+1=2,
\]

so \(y^\star\) is dual feasible. Objective value:

\[
b^Ty^\star=4\cdot1+5\cdot1=9.
\]

The two values are equal:

\[
c^Tx^\star=b^Ty^\star=9.
\]

Therefore \(x^\star=(1,3)^T\) and \(y^\star=(1,1)^T\) are both optimal, and the optimal value of both problems is:

\[
\boxed{p^\star=d^\star=9.}
\]

We have proven optimality without needing to enumerate every feasible point.

## 7. Strong duality theorem

The strong duality theorem states:

> If the primal linear programming problem has a nonempty feasible region and a finite maximum value, then the dual problem also has an optimal solution and the two optimal values are equal.

For the standard pair of problems (P) and (D):

\[
\boxed{p^\star=d^\star.}
\]

The symmetric statement is also true: if the dual problem is feasible and has a finite minimum value, the primal problem has an optimal solution and the two values are equal.

This theorem is especially powerful because it turns finding a bound into another optimization problem. When both sides have optimal solutions, there is no duality gap:

\[
\boxed{d^\star-p^\star=0.}
\]

Weak duality holds for every pair of feasible solutions; strong duality is an existence and equality result at the optimal solution of an LP when feasibility and boundedness conditions are satisfied.

## 8. Complementary slackness

Complementary slackness describes the relationship between primal and dual optimal solutions.

For the standard pair:

\[
\begin{aligned}
\max\quad &c^Tx\\
\text{s.t.}\quad &Ax\le b,\quad x\ge0,
\end{aligned}
\]

and:

\[
\begin{aligned}
\min\quad &b^Ty\\
\text{s.t.}\quad &A^Ty\ge c,\quad y\ge0,
\end{aligned}
\]

two feasible solutions \(x^\star,y^\star\) are optimal if and only if they satisfy:

\[
\boxed{
y_i^\star\left(b_i-(Ax^\star)_i\right)=0
\quad\text{for all }i
}
\]

and:

\[
\boxed{
x_j^\star\left((A^Ty^\star)_j-c_j\right)=0
\quad\text{for all }j.
}
\]

Each product equal to 0 indicates that at least one of the two factors must equal 0.

### 8.1. Interpreting the two groups of conditions

For the \(i\)-th primal constraint:

\[
b_i-(Ax^\star)_i
\]

is the remaining resource slack.

- If \(y_i^\star>0\), then the corresponding primal constraint must be tight: \((Ax^\star)_i=b_i\).
- If the primal constraint has slack, then \(y_i^\star=0\).

For the \(j\)-th primal variable, the dual slack is:

\[
(A^Ty^\star)_j-c_j.
\]

- If \(x_j^\star>0\), the corresponding dual constraint must be tight: \((A^Ty^\star)_j=c_j\).
- If the dual constraint has slack, then \(x_j^\star=0\).

A concise way to remember this: a resource with a positive dual price must be fully used at the optimal solution; an activity carried out at a positive level must have its corresponding dual value constraint hold with equality.

### 8.2. Proof of complementary slackness

For any two feasible solutions:

\[
\begin{aligned}
b^Ty-c^Tx
&=y^T(b-Ax)+x^T(A^Ty-c).
\end{aligned}
\]

Since \(y\ge0\), \(b-Ax\ge0\), \(x\ge0\), and \(A^Ty-c\ge0\), every term in both sums is nonnegative.

If the two solutions are optimal, then by strong duality:

\[
b^Ty^\star-c^Tx^\star=0.
\]

A sum of nonnegative numbers equals 0 only when each term equals 0. We obtain the exact complementary slackness conditions.

Conversely, if two feasible solutions satisfy all complementary slackness conditions, the duality gap expression equals 0. Therefore the objective values are equal, and by weak duality both solutions are optimal.

## 9. Checking complementary slackness in the example

In the production example, we have:

\[
x^\star=(1,3),\qquad y^\star=(1,1).
\]

Both primal constraints are tight:

\[
4-(1+3)=0,\qquad
5-(2\cdot1+3)=0.
\]

Therefore:

\[
y_1^\star\cdot0=0,\qquad
y_2^\star\cdot0=0.
\]

Both dual constraints are also tight:

\[
y_1^\star+2y_2^\star-3=0,
\]

\[
y_1^\star+y_2^\star-2=0.
\]

Since \(x_1^\star=1>0\) and \(x_2^\star=3>0\), complementary slackness requires both corresponding dual constraints to be tight, just as above.

## 10. Duality gives a non-optimal bound

It is not necessary to immediately find the optimal dual solution for it to be useful. Any dual feasible solution produces a valid upper bound for the primal maximization problem.

In the production example, choose:

\[
y=(3,0).
\]

We check:

\[
3+2\cdot0=3\ge3,\qquad
3+0=3\ge2.
\]

Thus \(y\) is dual feasible. Dual value:

\[
b^Ty=4\cdot3+5\cdot0=12.
\]

It follows that:

\[
p^\star\le12.
\]

We already have a primal feasible solution with value 9, so:

\[
9\le p^\star\le12.
\]

This is a valid bounding interval, though it has not yet proven that the optimal value is 9. The dual solution \(y^\star=(1,1)\) improves the upper bound down to 9 and closes the gap.

## 11. Economic interpretation of dual variables

In the production model, \(b_i\) is the available amount of resource and \(y_i\) is the dual value attached to that resource constraint. \(y_i\) is often interpreted as a **shadow price**.

If the optimal solution is stable under small perturbations of \(b_i\), then:

\[
\frac{\partial p^\star}{\partial b_i}=y_i^\star
\]

within the parameter region where the optimal basis does not change. That means increasing the \(i\)-th resource by one unit increases the optimal value by approximately \(y_i^\star\).

A shadow price of 0 may indicate that the resource has slack or that increasing it does not currently improve the objective. A positive shadow price usually accompanies a tight resource constraint at the optimal solution.

This is a local interpretation based on the LP model and stability region; one should not treat \(y_i^\star\) as the exact increase for all large changes in \(b_i\). When a parameter changes sufficiently, the optimal solution or optimal basis may change.

## 12. Dual form of a minimization problem

Another commonly used pair is:

\[
\boxed{
\begin{aligned}
\text{Minimize}\quad &c^Tx\\
\text{subject to}\quad &Ax\ge b,\\
&x\ge0.
\end{aligned}
}
\tag{P-min}
\]

Its dual is:

\[
\boxed{
\begin{aligned}
\text{Maximize}\quad &b^Ty\\
\text{subject to}\quad &A^Ty\le c,\\
&y\ge0.
\end{aligned}
}
\tag{D-max}
\]

In this pair, every dual feasible solution gives a lower bound on the primal optimal value:

\[
b^Ty\le c^Tx.
\]

Sign rules change according to the optimization direction and inequality direction. When formulating a dual, one should put the problem into a defined standard form, then apply the rules consistently instead of flipping signs by intuition.

## 13. Some rules for formulating the dual

For a maximization problem of the form \(Ax\le b,\ x\ge0\), the main relationships are:

| Primal component | Dual component |
|---|---|
| Maximization | Minimization |
| Constraint \(i\) of form \(\le\) | Dual variable \(y_i\ge0\) |
| Variable \(x_j\ge0\) | \(j\)-th dual constraint of form \(\ge\) |
| Coefficients \(A\) | Transpose matrix \(A^T\) |
| Right-hand side \(b\) | Dual objective coefficients |
| Objective coefficients \(c\) | Dual right-hand side |

Some commonly used general rules:

- A primal constraint of form \(\le\) in a maximization problem produces a nonnegative dual variable.
- A primal constraint of form \(\ge\) produces a nonpositive dual variable.
- A primal constraint of form \(=\) produces a sign-unrestricted (free) dual variable.
- A nonnegative primal variable produces a dual constraint of form \(\ge\) in a maximization problem.
- A nonpositive primal variable produces a dual constraint of form \(\le\).
- A sign-unrestricted (free) primal variable produces a dual constraint of form \(=\).

The rules depend on the standard form and optimization direction. For problems with mixed signs, it is best to convert to a consistent convention or form the dual using the Lagrangian to avoid sign errors.

## 14. Relationships among feasibility, unboundedness, and duality

Weak duality yields several important consequences:

- If the primal is feasible and its objective value increases without bound, the dual cannot have a feasible solution. If there were a feasible \(y\), \(b^Ty\) would be a finite upper bound, contradicting unboundedness.
- If the dual is feasible and its objective value decreases without bound, the primal cannot have a feasible solution. A feasible \(x\) would create a lower bound \(c^Tx\) for all dual values.
- If the primal is feasible and bounded above, the strong duality theorem guarantees that the dual has a finite optimal solution with the same value.
- If the dual is feasible and bounded below, the primal has a finite optimal solution with the same value.

One must not infer that if one problem is infeasible, the other is necessarily unbounded. When one side is infeasible, the other side may be infeasible or unbounded; this must be checked specifically.

## 15. Feasibility certificates and bounds in algorithms

In an LP solver, a primal feasible solution and a dual feasible solution can be used as verification evidence:

1. Check the primal constraint violation error.
2. Check the dual constraint violation error.
3. Compute the objective values on both sides.
4. Compute the duality gap:
   \[
   g=b^Ty-c^Tx.
   \]
5. If both solutions are feasible and \(g=0\) in exact arithmetic, the pair proves optimality.
6. In floating-point arithmetic, solvers typically use tolerance thresholds for feasibility and the duality gap; the conclusion then is optimality within the chosen numerical tolerance.

For a maximization problem, the primal solution provides an achievable value (lower bound), while the dual solution provides an upper bound. Both bounds are useful even when the solver has not yet found the exact optimal solution.

## 16. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Changing maximization to minimization while keeping all signs unchanged | Duality depends on both objective direction and constraint type | Identify the standard form before formulating the dual |
| Using \(A\) instead of \(A^T\) | Primal variables and dual constraints swap roles | Check dimensions and use the transpose matrix |
| Assuming every dual solution is an optimal solution | An arbitrary dual solution only provides a bound | Check objective values and complementary slackness |
| Confusing upper bound with lower bound | For primal maximization, a primal feasible solution is a lower bound, and a dual is an upper bound | Write \(c^Tx\le p^\star\le b^Ty\) |
| Concluding optimality from a single feasible solution | Better solutions may still exist | Find a dual bound equal to or greater than the solution value |
| Ignoring dual feasibility conditions | An arbitrary vector \(y\) does not create a valid bound | Check \(A^Ty\ge c\) and \(y\ge0\) |
| Using complementary slackness without checking feasibility | Zero products do not replace the LP constraints | Check feasibility of both solutions first |
| Assuming a tight constraint always has a positive dual price | Complementary slackness only forces the product to be 0; zero slack does not force \(y_i>0\) | Read both directions of a zero product carefully |
| Treating shadow prices as constant for all resource changes | The optimal basis may change | Restrict the interpretation to the stability region |
| Inferring that infeasibility on one side makes the other unbounded | The relationship between feasibility and unboundedness is not that simply symmetric | Apply duality theorems with complete hypotheses |
| Treating a near-zero duality gap as an absolute exact proof | Numerical solvers use tolerances and have numerical errors | State the tolerance threshold clearly and check constraint violations |

## 17. Self-check exercises

**Question 1.** Write the dual problem of:

\[
\begin{aligned}
\max\quad &4x_1+3x_2\\
\text{s.t.}\quad
&x_1+2x_2\le6,\\
&3x_1+x_2\le7,\\
&x_1,x_2\ge0.
\end{aligned}
\]

**Question 2.** State the weak duality theorem for a primal maximization and dual minimization pair.

**Question 3.** Given a primal feasible solution \(x\) and a dual feasible solution \(y\), write the interval containing the primal optimal value.

**Question 4.** Why do two feasible solutions with equal objective values prove that both are optimal?

**Question 5.** State the strong duality theorem for linear programming.

**Question 6.** Write the two groups of complementary slackness conditions.

**Question 7.** If a primal constraint has slack at an optimal solution, what is the value of the corresponding dual variable?

**Question 8.** In the production problem, how is a dual variable usually interpreted?

**Question 9.** For a primal maximization problem, what happens if the problem is feasible but unbounded above?

**Question 10.** Why is it necessary to distinguish an exact dual bound from a bound checked with a numerical tolerance?

### Answer key

1. The dual is:
   \[
   \begin{aligned}
   \min\quad &6y_1+7y_2\\
   \text{s.t.}\quad
   &y_1+3y_2\ge4,\\
   &2y_1+y_2\ge3,\\
   &y_1,y_2\ge0.
   \end{aligned}
   \]
2. For all \(x,y\) feasible on both sides, \(c^Tx\le b^Ty\).
3. \(c^Tx\le p^\star\le b^Ty\).
4. Weak duality states that no primal solution can exceed the dual value; when the two values are equal, the primal solution has reached the upper bound and the dual solution has reached the corresponding lower bound.
5. If the primal is feasible and has a finite maximum value, the dual has an optimal solution and the two optimal values are equal; the symmetric statement also holds.
6. \(y_i(b_i-(Ax)_i)=0\) for each primal constraint and \(x_j((A^Ty)_j-c_j)=0\) for each primal variable.
7. The corresponding dual variable equals 0.
8. The shadow price of one unit of the resource, within the parameter region where the optimal solution/basis is stable.
9. The dual cannot be feasible because any dual feasible solution would provide a finite upper bound.
10. Floating-point arithmetic has roundoff errors; solvers typically only verify feasibility and the duality gap within a chosen tolerance.

## Conclusion

Duality transforms a linear programming problem into a related problem in which any feasible solution of the dual side creates a bound for the optimal value of the primal side. Weak duality proves \(c^Tx\le b^Ty\); strong duality guarantees that the two optimal values are equal when the problem has a finite optimal solution. Complementary slackness describes the relationship between constraint slack and dual variables, while a pair of feasible solutions with equal values serves as an optimality certificate. These concepts support resource analysis, shadow prices, solution verification, and bound construction in optimization algorithms.
