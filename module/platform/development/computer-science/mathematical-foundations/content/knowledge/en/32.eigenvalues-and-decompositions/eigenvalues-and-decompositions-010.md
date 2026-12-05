# Least squares problems and orthogonal residuals

In many computational problems, we need to find a vector x such that the linear system `Ax=b` is satisfied. However, data may be overdetermined, noisy, or inconsistent, so no exact solution exists. For example, we measure processing time at various loads and want to find a line describing the trend; the measured points usually do not lie exactly on the same straight line.

**The method of least squares** chooses the solution that minimizes the sum of squared differences between `Ax` and b. The geometry of the problem shows that the predicted vector `A x̂` is the orthogonal projection of b onto the column space of A. Therefore, the residual `r=b−A x̂` is perpendicular to every column of A and satisfies the normal equations:

\[
\boxed{A^T A\hat{x}=A^T b.}
\]

This lesson belongs to the **Eigenvalues and Matrix Decompositions** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. We will set up the problem, explain the geometry of orthogonal residuals, derive the normal equations, examine uniqueness conditions, and learn how to use QR decomposition or SVD for more stable computation.

After this lesson, you can:

- Model an inconsistent linear system as a least squares problem.
- Define the residual vector and objective function.
- Explain why the residual at the optimal solution is perpendicular to the column space of A.
- Derive and solve the system of normal equations.
- Determine when the least squares solution is unique.
- Use orthogonal projection to interpret the solution and predicted values.
- Compute solutions through a simple linear regression example.
- State the advantages of QR decomposition and SVD over directly computing the inverse of `AᵀA`.

## 1. From a system of equations to an approximation problem

Given a matrix `A∈ℝ^{m×n}`, a data vector `b∈ℝ^m`, and a parameter vector `x∈ℝ^n`. We want to solve:

\[
Ax=b.
\]

If `b` belongs to the column space of A, the system has at least one exact solution. Yet in many situations:

- The number of equations is greater than the number of unknowns (`m>n`).
- Measurement data contains noise.
- Equations are constructed from multiple noisy measurements and thus may not be completely compatible.
- The linear model only approximates the actual process.

Then there may exist no x such that `Ax=b` holds exactly. We find x so that `Ax` is closest to b in the Euclidean norm.

If `b∈Col(A)`, the system has an exact solution and the minimum value of `||b−Ax||₂²` equals 0. If `b∉Col(A)`, the optimal residual is nonzero and represents the distance from b to the column space of A.

Define the **residual vector**:

\[
\boxed{r(x)=b-Ax.}
\]

The residual indicates the discrepancy between observed data b and model value Ax. The least squares problem is:

\[
\boxed{\hat{x}=\arg\min_{x\in\mathbb R^n}
\|b-Ax\|_2^2.}
\]

Here:

\[
\|r\|_2^2=r^Tr=\sum_{i=1}^{m}r_i^2.
\]

We can also minimize `||b−Ax||₂`; because the square root is an increasing function on nonnegative numbers, both objectives have the same minimizers. Using the square makes the expression differentiable and convenient for deriving the normal equations.

### Why square the deviations?

Squaring makes every deviation contribute nonnegatively, without positive and negative errors canceling out, while heavily penalizing large deviations. This is a suitable criterion for many noise models, though not always the best choice: if the data has large outliers, squaring can let those points dominate the result.

## 2. Geometric interpretation: projection onto the column space

The column space of A is:

\[
\operatorname{Col}(A)=\{Ax:x\in\mathbb R^n\}.
\]

Every predicted vector Ax lies in `Col(A)`. The least squares problem finds the vector in this space closest to b:

\[
\boxed{A\hat{x}=\arg\min_{y\in\operatorname{Col}(A)}\|b-y\|_2.}
\]

Because `Col(A)` is a finite-dimensional subspace, there exists a unique vector in the column space closest to b. That vector is the orthogonal projection of b onto `Col(A)`.

Let:

\[
\hat{b}=A\hat{x}.
\]

Then:

\[
b=\hat{b}+r,
\]

where:

- `b̂` lies in `Col(A)`.
- `r=b−b̂` is perpendicular to every vector in `Col(A)`.

Therefore:

\[
\boxed{r\perp\operatorname{Col}(A).}
\]

This is the core property of the least squares solution.

### Visualization in the plane

If `Col(A)` is a line passing through the origin and b lies off the line, the projection `b̂` is the point on the line with the smallest distance to b. The segment connecting `b̂` to b is precisely the residual r and forms a right angle with the line.

Orthogonality is not an extra assumption. It follows from the optimality condition of the least squares problem.

## 3. Deriving the normal equations from the orthogonality condition

The columns of A span the column space. The residual r is perpendicular to every column if and only if the dot product of r with each column equals 0. Written compactly:

\[
A^Tr=0.
\]

Substitute `r=b−A x̂`:

\[
A^T(b-A\hat{x})=0.
\]

Expand:

\[
A^Tb-A^TA\hat{x}=0.
\]

This yields the **normal equations**:

\[
\boxed{A^TA\hat{x}=A^Tb.}
\]

Solutions of the normal equations are precisely least squares solutions. The matrix `AᵀA` has size n×n and `Aᵀb` has n components.

### Derivation via derivatives

Set the objective function:

\[
f(x)=\|b-Ax\|_2^2.
\]

Expand:

\[
\begin{aligned}
f(x)
&=(b-Ax)^T(b-Ax)\\
&=b^Tb-2x^TA^Tb+x^TA^TAx.
\end{aligned}
\]

The gradient with respect to x is:

\[
\nabla f(x)=2A^T(Ax-b).
\]

At a minimum:

\[
\nabla f(\hat{x})=0,
\]

so:

\[
A^T(A\hat{x}-b)=0,
\]

which matches the normal equations. Because `AᵀA` is always positive semidefinite, the objective function is convex; every point satisfying the normal equations is a global minimizer.

## 4. Uniqueness condition

The normal equations have at least one solution for any A and b. However, the solution x may not be unique.

The least squares solution is unique if and only if the columns of A are linearly independent, that is:

\[
\boxed{\operatorname{rank}(A)=n.}
\]

This condition is also called A having **full column rank**.

When A has full column rank, `AᵀA` is invertible and the solution has the formula:

\[
\boxed{\hat{x}=(A^TA)^{-1}A^Tb.}
\]

### Why does full column rank guarantee a unique solution?

For every `z∈ℝⁿ` nonzero:

\[
z^TA^TAz=(Az)^T(Az)=\|Az\|_2^2.
\]

If the columns of A are linearly independent, then `Az=0` has only the solution `z=0`. Therefore for `z≠0`:

\[
z^TA^TAz>0.
\]

Hence `AᵀA` is positive definite and invertible. The normal equations have a unique solution.

### If the columns are linearly dependent

If `rank(A)<n`, there exists `z≠0` such that `Az=0`. If `x̂` is a least squares solution, then for any real number t:

\[
A(\hat{x}+tz)=A\hat{x}+tAz=A\hat{x}.
\]

Every vector `x̂+tz` produces the same prediction and the same objective value. Therefore the coefficients may not be unique.

In general, if `x₀` is a least squares solution, the set of all solutions is:

\[
\boxed{x=x_0+z,\qquad z\in\ker A.}
\]

Even though the coefficients are not unique, the optimal predicted vector `A x̂` remains unique: it is the projection of b onto the column space of A.

## 5. Complete example: fitting a line to data

Suppose we measure a quantity y at three time points `t=0,1,2` and obtain:

| Time t | Observed value y |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 2 |

We want to find a line:

\[
y\approx a+mt,
\]

where a is the intercept and m is the slope. Write as a system:

\[
\begin{bmatrix}
1&0\\
1&1\\
1&2
\end{bmatrix}
\begin{bmatrix}a\\m\end{bmatrix}
\approx
\begin{bmatrix}1\\2\\2\end{bmatrix}.
\]

Set:

\[
A=\begin{bmatrix}1&0\\1&1\\1&2\end{bmatrix},
\quad
x=\begin{bmatrix}a\\m\end{bmatrix},
\quad
b=\begin{bmatrix}1\\2\\2\end{bmatrix}.
\]

### Compute the normal equations

We have:

\[
A^TA=
\begin{bmatrix}
3&3\\
3&5
\end{bmatrix},
\qquad
A^Tb=\begin{bmatrix}5\\6\end{bmatrix}.
\]

Normal equations:

\[
\begin{cases}
3a+3m=5,\\
3a+5m=6.
\end{cases}
\]

Subtract the first equation from the second equation:

\[
2m=1\Rightarrow m=\frac12.
\]

Substitute into the first equation:

\[
3a+\frac32=5
\Rightarrow a=\frac76.
\]

Thus the least squares line is:

\[
\boxed{\hat{y}=\frac76+\frac12t.}
\]

### Compute predicted values and residual

Predicted values:

\[
A\hat{x}=\begin{bmatrix}
7/6\\10/6\\13/6
\end{bmatrix}.
\]

Residual `r=b−A x̂`:

\[
r=\begin{bmatrix}
1-7/6\\2-10/6\\2-13/6
\end{bmatrix}
=\boxed{\begin{bmatrix}-1/6\\1/3\\-1/6\end{bmatrix}}.
\]

Sum of squared residuals:

\[
\begin{aligned}
\|r\|_2^2
&=\left(-\frac16\right)^2
+\left(\frac13\right)^2
+\left(-\frac16\right)^2\\
&=\frac1{36}+\frac4{36}+\frac1{36}\\
&=\boxed{\frac16}.
\end{aligned}
\]

### Verify orthogonality

The two columns of A are:

\[
a_1=\begin{bmatrix}1\\1\\1\end{bmatrix},
\qquad
a_2=\begin{bmatrix}0\\1\\2\end{bmatrix}.
\]

We compute:

\[
a_1^Tr=-\frac16+\frac13-\frac16=0,
\]

\[
a_2^Tr=0\cdot\left(-\frac16\right)
+1\cdot\frac13+2\cdot\left(-\frac16\right)=0.
\]

Because `Aᵀr=0`, the residual is perpendicular to both columns of A and therefore perpendicular to the entire column space. This is an independent check for the result found.

## 6. Orthogonal projection matrix

Suppose A has full column rank. Then:

\[
\hat{x}=(A^TA)^{-1}A^Tb.
\]

The predicted vector is:

\[
\hat{b}=A\hat{x}
=A(A^TA)^{-1}A^Tb.
\]

Define the projection matrix:

\[
\boxed{P_A=A(A^TA)^{-1}A^T.}
\]

Then:

\[
\boxed{\hat{b}=P_Ab,\qquad r=(I-P_A)b.}
\]

The matrix `P_A` has the properties:

**Symmetric:**

\[
P_A^T=P_A.
\]

**Idempotent:**

\[
\begin{aligned}
P_A^2
&=A(A^TA)^{-1}A^TA(A^TA)^{-1}A^T\\
&=P_A.
\end{aligned}
\]

This symmetric and idempotent matrix projects orthogonally onto `Col(A)`. The matrix `I−P_A` projects orthogonally onto the orthogonal complement of the column space.

If A does not have full column rank, the projection can be defined using the Moore–Penrose pseudoinverse:

\[
P_A=AA^+,
\]

where `A⁺` is the pseudoinverse of A. The formula `A(AᵀA)⁻¹Aᵀ` cannot be used then because `AᵀA` is singular.

## 7. QR decomposition: more stable least squares solving

The normal equations are theoretically convenient, yet directly inverting or solving a system with `AᵀA` can enlarge numerical errors. A common computational method is QR decomposition.

Suppose A has full column rank and `m≥n`. Thin QR decomposition writes:

\[
\boxed{A=QR,}
\]

where:

- Q has size m×n and orthonormal columns: `QᵀQ=I`.
- R is an invertible n×n upper triangular matrix.

Substitute into the problem:

\[
\min_x\|b-QRx\|_2^2.
\]

Decompose b into the component in the column space of Q and the perpendicular component:

\[
b=QQ^Tb+(I-QQ^T)b.
\]

The two components are orthogonal, so:

\[
\|b-QRx\|_2^2
=\|Q^Tb-Rx\|_2^2
+\|(I-QQ^T)b\|_2^2.
\]

The second term does not depend on x. The minimum value is achieved when:

\[
Rx=Q^Tb.
\]

Therefore we solve the upper triangular system:

\[
\boxed{\hat{x}=R^{-1}Q^Tb,}
\]

in practice using triangular substitution rather than explicitly computing the inverse of R.

The residual is:

\[
\boxed{r=(I-QQ^T)b,}
\]

and is orthogonal to the columns of Q as well as the columns of A.

## 8. SVD and the pseudoinverse

Singular value decomposition (SVD) expresses the matrix A in the form:

\[
\boxed{A=U\Sigma V^T.}
\]

For a real matrix:

- U and V are square orthogonal matrices (or corresponding thin versions).
- Σ contains nonnegative singular values on the diagonal.
- The number of nonzero singular values equals rank(A).

SVD shows that A scales orthogonal directions by the singular values, and then rotates/changes coordinate systems. Directions with zero singular values belong to the kernel of A.

The **Moore–Penrose pseudoinverse** is formed by inverting nonzero singular values and keeping 0 in zero positions:

\[
\boxed{A^+=V\Sigma^+U^T.}
\]

A least squares solution with minimum Euclidean norm is:

\[
\boxed{\hat{x}_{min}=A^+b.}
\]

If A has full column rank, this solution is precisely the unique least squares solution. If A lacks full column rank, there are infinitely many solutions; `A⁺b` selects the solution with the smallest norm among them.

SVD is particularly useful when A is nearly singular or has nearly linearly dependent columns. Small singular values indicate directions weakly determined by the data; truncating small singular values can yield a more stable approximate model, though doing so also alters the model and must be justified.

## 9. Weighted least squares

Not all observations are equally reliable. If the error of one observation has smaller variance, we may want it to influence the solution more.

Let W be a symmetric positive definite matrix representing weights. The weighted least squares problem is:

\[
\boxed{\hat{x}=\arg\min_x(b-Ax)^TW(b-Ax).}
\]

Optimality condition:

\[
\boxed{A^TW A\hat{x}=A^TWb.}
\]

With residual `r=b−A x̂`:

\[
\boxed{A^TWr=0.}
\]

That is, the residual is orthogonal to the column space under the weighted inner product:

\[
\langle u,v\rangle_W=u^TWv.
\]

If `W=I`, we return to ordinary least squares. When W is positive definite and A has full column rank, the solution is unique.

## 10. What do residuals say about a model?

Residuals indicate discrepancies between observed data and the model. In ordinary least squares, the residual at the optimal solution satisfies:

\[
A^Tr=0.
\]

If A contains a column of all 1s (an intercept in regression), then the sum of residuals equals 0:

\[
\sum_{i=1}^{m}r_i=0.
\]

If a column of A contains values of an explanatory variable t, then:

\[
\sum_{i=1}^{m}t_ir_i=0.
\]

These are algebraic properties of the optimal solution, not proof that the model describes the data perfectly.

### Checking residuals in practice

After fitting a model, one can plot residuals against predicted values, time, or explanatory variables to look for signs of model inadequacy:

- A curved pattern may indicate the true relationship is nonlinear.
- Increasing spread with predicted values may indicate non-constant error variance.
- Structured clusters or sequences may indicate dependent observations.
- A few very large residuals may indicate outliers, data errors, or cases not yet explained by the model.

Orthogonality to the columns of A does not guarantee that residuals are independent, normally distributed, or have constant variance. Those properties require separate assumptions and tests if used for statistical inference.

## 11. Applications in computer science

### Regression and prediction

In linear regression, A contains the features of each sample, x is the coefficients to estimate, and b is the label or observed value. Least squares finds coefficients minimizing the sum of squared prediction errors.

### System parameter calibration

A system has output nearly linear in several parameters. We collect multiple measurements and use least squares to find the parameters best fitting the data.

### Denoising and signal approximation

An observed signal may be the sum of a component lying in a model subspace and noise perpendicular to that subspace. Orthogonal projection separates the model component from the residual.

### Solving overdetermined systems

In localization, graphics, optimization, and state estimation problems, multiple measurements can produce more equations than unknowns for the same set of variables. Least squares combines the measurements to produce an approximate solution.

## 12. Common mistakes

- **Confusing residuals with parameter error:** the residual `b−Ax̂` is discrepancy in data space; the error of x is a different concept and usually not directly known.
- **Switching residual signs between formulas:** this lesson uses `r=b−Ax̂`; if using `Ax̂−b`, the orthogonality equation still equals 0 yet residual expressions flip sign.
- **Assuming `Ax=b` always has a solution:** the least squares problem is used precisely when the data may be inconsistent.
- **Saying the residual equals 0 at the optimal solution:** this only happens when b belongs to the column space of A.
- **Assuming the normal equations always have a unique solution:** a unique solution requires A to have full column rank.
- **Computing the inverse of `AᵀA` in all cases:** if A is rank-deficient, `AᵀA` is singular; if A is ill-conditioned, computation can be unstable.
- **Confusing orthogonality with statistical independence:** `Aᵀr=0` is a geometric/algebraic relation, not automatic proof that residuals are independent.
- **Confusing column space with row space:** predicted `Ax` lies in the column space of A in `ℝᵐ`.
- **Using the projection formula when A lacks full column rank:** `A(AᵀA)⁻¹Aᵀ` requires `AᵀA` to be invertible; in the general case use QR/SVD or the pseudoinverse.
- **Treating the coefficient solution as unique when columns are dependent:** multiple vectors x can produce the same Ax; the optimal prediction remains unique.
- **Ignoring units and scale:** squaring deviations squares units, and changing scale can affect weighting choices.
- **Interpreting a small sum of squares as guaranteeing a good model:** one must compare against data scale, residual structure, and application goals.

## 13. Procedure for solving least squares problems

When formulating or solving a problem, follow these steps:

1. **Identify data:** form A and b; each row typically corresponds to an observation, each column to a feature or parameter.
2. **Write the objective:** `min ||b−Ax||₂²` or a weighted objective if observations have different reliability.
3. **Check dimensions and rank:** determine how many rows and columns A has and whether it has full column rank.
4. **Derive optimality condition:** `Aᵀ(b−A x̂)=0`.
5. **Choose computational method:** use QR for full column rank problems; use SVD when needing to handle rank deficiency or near-singularity.
6. **Compute solution:** solve the triangular system or use the pseudoinverse; avoid explicit inversion unless needed.
7. **Compute predictions and residual:** `b̂=A x̂`, `r=b−b̂`.
8. **Check orthogonality:** confirm `Aᵀr≈0` within numerical error.
9. **Evaluate model:** inspect sum of squared residuals, residual distribution, and practical goal.
10. **Report limitations:** state linearity assumptions, weights, matrix rank, and numerical sensitivity.

| Question | Check or tool |
|---|---|
| Does the system have an exact solution? | Check `b∈Col(A)` |
| What is the least squares solution? | `min ||b−Ax||₂²` |
| What is the orthogonality condition? | `Aᵀr=0` |
| What are the normal equations? | `AᵀA x̂=Aᵀb` |
| Is the solution unique? | `rank(A)=n` |
| How to compute more stably? | QR decomposition or SVD |
| If the matrix is rank-deficient? | Use SVD/pseudoinverse; choose minimum-norm solution |
| Weighted data? | `AᵀWA x̂=AᵀWb` |

## 14. Self-check exercises

**Exercise 1 – Problem setup.** Given three observations `b=(2,3,5)ᵀ` and the model `Ax` with `A=[[1,0],[1,1],[1,2]]`. Write the least squares objective function and explain the meaning of the two parameters.

**Exercise 2 – Normal equations.** For A and b in Exercise 1, compute `AᵀA`, `Aᵀb`, solve the normal equations, and find the residual.

**Exercise 3 – Orthogonality.** With the solution from Exercise 2, check `Aᵀr=0`. Interpret this condition in terms of the columns of A.

**Exercise 4 – Unique solution.** Given `A=[[1,2],[2,4],[3,6]]`. Determine rank(A), check whether `AᵀA` is invertible, and explain why the least squares coefficients are not unique.

**Exercise 5 – Projection.** Suppose A has full column rank. Prove `P_A=A(AᵀA)⁻¹Aᵀ` is symmetric and idempotent.

**Exercise 6 – QR.** Let A have thin decomposition `A=QR`, with `QᵀQ=I`. Derive the triangular system to solve to find the least squares solution.

**Exercise 7 – SVD.** Explain the role of zero singular values for the kernel and very small singular values for solution stability.

**Exercise 8 – Weighted.** Let W be symmetric positive definite. From the objective `(b−Ax)ᵀW(b−Ax)`, derive the weighted normal equations and the corresponding orthogonality condition.

**Exercise 9 – Interpretation check.** A regression model has an intercept column and was fitted by least squares. The sum of residuals equals 0. Does this prove that the model is unbiased or that all residuals are independent? Explain.

**Comprehensive exercise:** A sensor measures a quantity at three input levels `t=0,1,2` and records `b=(1,2,2)ᵀ`. We model it by `y=a+mt`. Please (a) form A, b, and x; (b) solve the normal equations; (c) compute predicted values and the residual; (d) verify the residual is perpendicular to each column of A; (e) compute the sum of squared residuals; (f) explain geometrically why the solution is the projection of b onto the column space; (g) state one way to use QR or SVD to solve the problem when the data has more observations.

Least squares finds the vector in the column space of A closest to b in the Euclidean norm. At the solution, the residual is perpendicular to every column of A and satisfies `Aᵀr=0`, leading to the normal equations. Full column rank guarantees unique coefficient solutions; QR and SVD provide more stable computation in practice. Always distinguish approximate solutions, residuals, and model assumptions when interpreting results.