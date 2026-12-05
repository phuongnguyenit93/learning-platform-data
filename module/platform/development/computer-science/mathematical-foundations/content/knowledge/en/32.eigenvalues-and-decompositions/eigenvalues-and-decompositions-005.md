# Positive definite matrices and quadratic forms

## 1. Measuring curvature and energy with quadratic forms

In many mathematical models, a quadratic expression describes the energy, cost, deviation, or curvature of a function. For example, the squared length of a vector \(\mathbf x\) is \(\mathbf x^T\mathbf x\), while a quadratic cost function often has the form \(\mathbf x^TA\mathbf x\). The properties of the matrix \(A\) determine whether this expression is always positive, always nonnegative, or can take both positive and negative values.

A **positive definite** matrix is a particularly important case: the corresponding quadratic form is always positive for every nonzero vector. This concept connects directly to eigenvalues, matrix decompositions, ellipsoid geometry, and strict convexity in optimization.

This lesson presents how to define and recognize positive definite matrices, distinguish them from positive semidefinite and negative definite matrices, and explains commonly used tests for checking them.

## 2. Quadratic forms

### 2.1. Definition

Given a square real matrix \(A\in\mathbb R^{n\times n}\) and a vector \(\mathbf x\in\mathbb R^n\). The expression

\[
\boxed{q(\mathbf x)=\mathbf x^TA\mathbf x}
\]

is called the **quadratic form** determined by \(A\).

Since \(\mathbf x^TA\mathbf x\) is the product of a row, a matrix, and a column, the result is a real number. Writing \(A=(a_{ij})\), we have

\[
q(\mathbf x)=\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}x_ix_j.
\]

Each term is quadratic in the coordinates of \(\mathbf x\). The terms \(x_i^2\) are square terms, while \(x_ix_j\) with \(i\ne j\) are cross terms.

### 2.2. Example in two dimensions

Given

\[
A=\begin{bmatrix}2&1\\1&3\end{bmatrix},
\qquad
\mathbf x=\begin{bmatrix}x\\y\end{bmatrix}.
\]

Then:

\[
\begin{aligned}
q(x,y)
&=\begin{bmatrix}x&y\end{bmatrix}
\begin{bmatrix}2&1\\1&3\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}\\
&=2x^2+2xy+3y^2.
\end{aligned}
\]

The coefficient of \(xy\) is \(2\), because both off-diagonal entries \(a_{12}\) and \(a_{21}\) contribute to this term.

### 2.3. Only the symmetric part affects the quadratic form

The matrix used to represent a quadratic form does not have to be symmetric. However, any real matrix \(A\) can be replaced by its symmetric part

\[
S=\frac{A+A^T}{2}
\]

without changing the value of the quadratic form:

\[
\boxed{\mathbf x^TA\mathbf x=\mathbf x^TS\mathbf x.}
\]

To see this, write \(A=S+K\), with \(K=(A-A^T)/2\) being a skew-symmetric matrix, i.e. \(K^T=-K\). Because \(\mathbf x^TK\mathbf x\) is a scalar:

\[
\mathbf x^TK\mathbf x
=(\mathbf x^TK\mathbf x)^T
=\mathbf x^TK^T\mathbf x
=-\mathbf x^TK\mathbf x.
\]

Thus \(\mathbf x^TK\mathbf x=0\). Therefore \(\mathbf x^TA\mathbf x=\mathbf x^TS\mathbf x\).

Hence, when classifying a real quadratic form, we can examine the symmetric matrix \(S\). In what follows, when speaking of a positive definite or positive semidefinite matrix, we assume a real symmetric matrix by default, unless explicitly stating we are examining the quadratic form of an arbitrary matrix.

## 3. Classification of quadratic forms

For a real symmetric matrix \(A\), examine the sign of \(q(\mathbf x)=\mathbf x^TA\mathbf x\) on nonzero vectors.

### 3.1. Positive definite

\(A\) is called **positive definite** (abbreviated PD) if

\[
\boxed{\mathbf x^TA\mathbf x>0
\quad\text{for all }\mathbf x\ne\mathbf 0.}
\]

The common notation is \(A\succ0\). The quadratic form is always positive away from the origin.

### 3.2. Positive semidefinite

\(A\) is called **positive semidefinite** (PSD) if

\[
\boxed{\mathbf x^TA\mathbf x\ge0
\quad\text{for all }\mathbf x.}
\]

The notation is \(A\succeq0\). The quadratic form may equal 0 at nonzero vectors.

### 3.3. Negative definite and negative semidefinite

\(A\) is **negative definite** (ND) if

\[
\mathbf x^TA\mathbf x<0
\quad\text{for all }\mathbf x\ne\mathbf 0.
\]

\(A\) is **negative semidefinite** (NSD) if

\[
\mathbf x^TA\mathbf x\le0
\quad\text{for all }\mathbf x.
\]

### 3.4. Indefinite

\(A\) is **indefinite** if there exist two nonzero vectors \(\mathbf u,\mathbf v\) such that

\[
\mathbf u^TA\mathbf u>0,\qquad
\mathbf v^TA\mathbf v<0.
\]

Then the quadratic form takes both positive and negative values.

### 3.5. Comparison table

| Matrix type | Condition on quadratic form |
|---|---|
| Positive definite (PD) | \(q(\mathbf x)>0\) for all \(\mathbf x\ne0\) |
| Positive semidefinite (PSD) | \(q(\mathbf x)\ge0\) for all \(\mathbf x\) |
| Negative definite (ND) | \(q(\mathbf x)<0\) for all \(\mathbf x\ne0\) |
| Negative semidefinite (NSD) | \(q(\mathbf x)\le0\) for all \(\mathbf x\) |
| Indefinite | \(q\) takes both positive and negative values |

Every PD matrix is PSD, but the converse is not true. Similarly, ND is NSD, yet NSD is not necessarily ND.

## 4. Examples identified via quadratic forms

### 4.1. Positive definite

Consider

\[
A=\begin{bmatrix}2&0\\0&3\end{bmatrix}.
\]

We have

\[
q(x,y)=2x^2+3y^2.
\]

For every \((x,y)\ne(0,0)\), at least one of the two squares is positive, so \(q(x,y)>0\). Therefore \(A\) is positive definite.

### 4.2. Positive semidefinite but not positive definite

Consider

\[
B=\begin{bmatrix}1&1\\1&1\end{bmatrix}.
\]

The quadratic form is

\[
q(x,y)=x^2+2xy+y^2=(x+y)^2\ge0.
\]

However, for \((x,y)=(1,-1)\ne(0,0)\), we have \(q(1,-1)=0\). Therefore \(B\) is positive semidefinite but not positive definite.

### 4.3. Negative definite

With \(C=-I_2\):

\[
q(x,y)=-x^2-y^2<0
\]

for all \((x,y)\ne(0,0)\). Therefore \(C\) is negative definite.

### 4.4. Indefinite

Consider

\[
D=\begin{bmatrix}1&0\\0&-1\end{bmatrix}.
\]

We have

\[
q(x,y)=x^2-y^2.
\]

At \((1,0)\), the value is 1; at \((0,1)\), the value is \(-1\). The quadratic form takes both positive and negative signs, so \(D\) is indefinite.

## 5. Eigenvalue criterion

### 5.1. Spectral theorem for symmetric matrices

Every real symmetric matrix \(A\in\mathbb R^{n\times n}\) can be orthogonally decomposed:

\[
\boxed{A=Q\Lambda Q^T,}
\]

where \(Q\) is an orthogonal matrix (\(Q^TQ=I\)) and \(\Lambda\) is a diagonal matrix containing the real eigenvalues of \(A\):

\[
\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Set \(\mathbf y=Q^T\mathbf x\). Because \(Q\) is invertible and orthogonal, \(\mathbf x\ne0\) if and only if \(\mathbf y\ne0\). Then:

\[
\begin{aligned}
\mathbf x^TA\mathbf x
&=\mathbf x^TQ\Lambda Q^T\mathbf x\\
&=\mathbf y^T\Lambda\mathbf y\\
&=\sum_{i=1}^{n}\lambda_i y_i^2.
\end{aligned}
\]

The expression is separated into a sum of squares weighted by the eigenvalues.

### 5.2. Eigenvalue test

For a real symmetric matrix \(A\):

- \(A\) is positive definite if and only if all eigenvalues are positive: \(\lambda_i>0\).
- \(A\) is positive semidefinite if and only if all eigenvalues are nonnegative: \(\lambda_i\ge0\).
- \(A\) is negative definite if and only if all eigenvalues are negative: \(\lambda_i<0\).
- \(A\) is negative semidefinite if and only if all eigenvalues are nonpositive: \(\lambda_i\le0\).
- \(A\) is indefinite if it has at least one positive eigenvalue and one negative eigenvalue.

This condition is a direct consequence of the diagonal form \(\sum_i\lambda_i y_i^2\). It also shows that a zero eigenvalue is what keeps a PSD matrix from being PD.

### 5.3. Example using eigenvalues

Given

\[
A=\begin{bmatrix}4&0\\0&2\end{bmatrix}.
\]

The eigenvalues are 4 and 2, both positive. Therefore \(A\) is positive definite.

With

\[
B=\begin{bmatrix}1&2\\2&1\end{bmatrix},
\]

the characteristic polynomial is

\[
\det(B-\lambda I)
=(1-\lambda)^2-4
=\lambda^2-2\lambda-3.
\]

The two roots are \(\lambda_1=3\), \(\lambda_2=-1\). One eigenvalue is positive and one eigenvalue is negative, so \(B\) is indefinite.

## 6. Sylvester's criterion via leading principal minors

### 6.1. Leading principal minors

For a square matrix \(A\in\mathbb R^{n\times n}\), the leading principal minor of order \(k\) is the determinant of the top-left submatrix taking the first \(k\) rows and first \(k\) columns. Notation:

\[
\Delta_k=\det(A_{1:k,1:k}).
\]

Set \(\Delta_0=1\) by convention.

### 6.2. Sylvester's theorem

**Sylvester's criterion.** A real symmetric matrix \(A\) is positive definite if and only if all leading principal minors are positive:

\[
\boxed{\Delta_1>0,\ \Delta_2>0,\ \ldots,\ \Delta_n>0.}
\]

This criterion is particularly useful when the matrix is small or when determinants can be computed exactly by algebra.

For a \(2\times2\) matrix:

\[
A=\begin{bmatrix}a&b\\b&c\end{bmatrix},
\]

the PD condition is equivalent to:

\[
\boxed{a>0,\qquad ac-b^2>0.}
\]

For a \(3\times3\) matrix, one must check:

\[
a_{11}>0,\qquad
\det\begin{bmatrix}a_{11}&a_{12}\\a_{21}&a_{22}\end{bmatrix}>0,
\qquad \det(A)>0.
\]

The symmetry condition is essential. One must not apply Sylvester's criterion to a non-symmetric matrix as if it were a symmetric PD matrix.

### 6.3. Example

Consider

\[
A=\begin{bmatrix}4&2\\2&3\end{bmatrix}.
\]

We have:

\[
\Delta_1=4>0,\qquad
\Delta_2=\det(A)=4\cdot3-2\cdot2=8>0.
\]

Since \(A\) is symmetric and all leading principal minors are positive, \(A\) is positive definite.

Conversely, with

\[
B=\begin{bmatrix}1&2\\2&1\end{bmatrix},
\]

we have \(\Delta_1=1>0\) but \(\Delta_2=1-4=-3<0\). Therefore \(B\) is not positive definite.

### 6.4. Do not confuse leading principal minors with all principal minors

For a symmetric matrix, Sylvester's PD criterion only requires the leading principal minors in the given order to be positive. For PSD, the corresponding condition is that **all principal minors** are nonnegative, not just the leading principal minors.

For example, the matrix

\[
C=\begin{bmatrix}0&0\\0&1\end{bmatrix}
\]

is PSD but not PD. The leading principal minor of order 1 equals 0, so the PD criterion is not satisfied. When checking general PSD, one must check the appropriate condition rather than only checking nonnegative leading principal minors.

## 7. Cholesky decomposition

### 7.1. Cholesky's theorem

A real symmetric positive definite matrix has a Cholesky decomposition:

\[
\boxed{A=LL^T,}
\]

where \(L\) is a lower triangular matrix with positive entries on the diagonal. This decomposition is unique if the diagonal entries of \(L\) are required to be positive.

Conversely, if \(A=LL^T\) with \(L\) invertible, then \(A\) is positive definite, because:

\[
\mathbf x^TA\mathbf x
=\mathbf x^TLL^T\mathbf x
=\|L^T\mathbf x\|_2^2>0
\]

for all \(\mathbf x\ne0\).

### 7.2. Decomposition example

With

\[
A=\begin{bmatrix}4&2\\2&3\end{bmatrix},
\]

we can choose

\[
L=\begin{bmatrix}2&0\\1&\sqrt2\end{bmatrix}.
\]

Indeed:

\[
LL^T
=\begin{bmatrix}2&0\\1&\sqrt2\end{bmatrix}
\begin{bmatrix}2&1\\0&\sqrt2\end{bmatrix}
=\begin{bmatrix}4&2\\2&3\end{bmatrix}.
\]

Therefore \(A\) is positive definite.

### 7.3. Why is Cholesky useful?

In numerical computing, Cholesky decomposition is usually more efficient than general eigendecomposition when the goal is to solve \(A\mathbf x=\mathbf b\) with \(A\) symmetric positive definite. We solve sequentially:

\[
L\mathbf y=\mathbf b,\qquad L^T\mathbf x=\mathbf y.
\]

The two triangular systems can be solved by forward substitution and backward substitution. This approach avoids explicitly computing the matrix inverse.

If the standard Cholesky algorithm fails due to a negative or zero entry under a square root at a position requiring a positive pivot, the matrix may not be positive definite or the numerical data is affected by rounding errors. In practical computing, one must consider tolerances and numerical stability.

## 8. Bringing a quadratic form to diagonal form

### 8.1. Orthogonal change of coordinates

For a symmetric matrix \(A=Q\Lambda Q^T\), set \(\mathbf x=Q\mathbf y\). Then:

\[
\boxed{
q(\mathbf x)=\mathbf x^TA\mathbf x
=\mathbf y^T\Lambda\mathbf y
=\sum_{i=1}^{n}\lambda_i y_i^2.
}
\]

The cross terms vanish in the coordinate system along the eigenvectors. The sign of each eigenvalue indicates whether the quadratic form curves upward, curves downward, or is flat along the corresponding direction.

### 8.2. Completing the square example

Consider

\[
q(x,y)=4x^2+4xy+3y^2.
\]

We can rewrite:

\[
\begin{aligned}
q(x,y)
&=(2x+y)^2+2y^2.
\end{aligned}
\]

Both terms are squares with positive coefficients, and they are simultaneously zero only when \(x=y=0\). Therefore the quadratic form is positive definite.

This is a direct check in some two-variable problems. With multiple variables, repeated completing the square is related to symmetric elimination and Cholesky decomposition.

## 9. Geometry of positive definite matrices

If \(A\) is positive definite, the sublevel set

\[
\mathcal E=\{\mathbf x\in\mathbb R^n:
\mathbf x^TA\mathbf x\le1\}
\]

is a closed, bounded ellipsoid centered at the origin.

By the decomposition \(A=Q\Lambda Q^T\), with eigenvalues \(\lambda_i>0\), in the eigencoordinate system the condition becomes

\[
\lambda_1y_1^2+\cdots+\lambda_ny_n^2\le1.
\]

The semi-axis length along the \(i\)-th eigendirection is \(1/\sqrt{\lambda_i}\). The larger the eigenvalue, the narrower the ellipsoid along the corresponding eigenvector direction; the smaller the eigenvalue, the wider the ellipsoid along that direction.

If \(A\) is only PSD and has a zero eigenvalue, the sublevel set \(\mathbf x^TA\mathbf x\le1\) can extend infinitely along directions in the null space, so it is no longer a bounded ellipsoid.

## 10. Connection to convex functions and optimization

### 10.1. Hessian of a quadratic function

Consider the function:

\[
f(\mathbf x)=\frac12\mathbf x^TA\mathbf x-\mathbf b^T\mathbf x+c,
\]

where \(A\) is symmetric. The gradient and Hessian matrix are:

\[
\nabla f(\mathbf x)=A\mathbf x-\mathbf b,
\qquad
\nabla^2f(\mathbf x)=A.
\]

If \(A\) is positive definite, then the Hessian is positive definite at every point, and \(f\) is a strictly convex function. If \(A\) is PSD, the function is convex but may not be strictly convex.

### 10.2. Unique minimum point

When \(A\) is positive definite, \(A\) is invertible. The zero-gradient condition gives:

\[
A\mathbf x-\mathbf b=\mathbf0
\quad\Longrightarrow\quad
\boxed{\mathbf x^*=A^{-1}\mathbf b.}
\]

Because the function is strictly convex, \(\mathbf x^*\) is the unique global minimum.

If \(A\) is only PSD, the function is still convex, yet may have multiple minima or no minimum if the function decreases unboundedly along some direction. Thus PSD guarantees convexity, while PD guarantees strict convexity for a quadratic function with a fixed Hessian.

### 10.3. Optimization example

Consider

\[
f(x,y)=2x^2+2xy+2y^2-2x-4y.
\]

The quadratic part has Hessian matrix:

\[
A=\begin{bmatrix}4&2\\2&4\end{bmatrix}.
\]

This matrix has eigenvalues 6 and 2, both positive, so the function is strictly convex. Setting the gradient to 0 gives the system:

\[
\begin{cases}
4x+2y=2,\\
2x+4y=4.
\end{cases}
\]

Solving the system yields \(x=0,\ y=1\). This is the unique global minimum.

## 11. Important properties

For a real symmetric matrix \(A\):

1. If \(A\) is PD, then \(A\) is invertible and \(\det(A)>0\). The converse is not true: a positive determinant alone is not enough to conclude PD.
2. If \(A\) is PD, then all eigenvalues are positive; the smallest eigenvalue \(\lambda_{\min}>0\).
3. If \(A\) is PD and \(P\) is invertible, then \(P^TAP\) is also PD. This is an invertible congruence transformation.
4. If \(A\) is PD, every principal submatrix of \(A\) is also PD and has positive determinant.
5. The sum of two PD matrices of the same size is PD.
6. If \(A\) is PD and \(c>0\), then \(cA\) is PD.
7. If \(A\) is PD, there exists \(m>0\) such that \(\mathbf x^TA\mathbf x\ge m\|\mathbf x\|_2^2\) for all \(\mathbf x\). One can choose \(m=\lambda_{\min}(A)\).

These properties are useful when proving a new matrix is positive definite without recomputing all eigenvalues or determinants.

## 12. Checking positive definiteness in computation

Depending on matrix size and accuracy requirements, different tests can be chosen:

| Method | Idea | When appropriate |
|---|---|---|
| Quadratic form | Directly check \(\mathbf x^TA\mathbf x>0\) for all \(\mathbf x\ne0\) | Theoretical proofs or small matrices with easily analyzed form |
| Eigenvalues | Compute eigenvalues and check that the smallest is positive | Spectral analysis, needing directions and degree of definiteness |
| Sylvester | Check all leading principal minors are positive | Small matrices, exact symbolic expressions |
| Cholesky | Find \(L\) such that \(A=LL^T\) with positive diagonal of \(L\) | Solving systems and practical numerical verification |

Pseudocode for checking via Cholesky:

~~~text
isPositiveDefinite(A):
    if A is not symmetric:
        return false

    try:
        L = cholesky(A)   # A = L * transpose(L)
        return every diagonal entry of L is positive
    catch factorization_failure:
        return false
~~~

In floating-point arithmetic, a measured matrix may only be nearly symmetric due to computation errors. One needs to specify symmetry tolerances and positivity tolerances appropriate to the data scale; one should not blindly use exact floating-point comparisons.

If the problem requires checking PSD, standard Cholesky with positive diagonal is not a complete criterion because a PSD matrix can be singular. In that case, one can check the smallest eigenvalue with a tolerance or use a decomposition algorithm suited for positive semidefinite matrices.

## 13. Applications in computer science

### 13.1. Loss functions and optimization

Many quadratic loss functions have the form \(\mathbf x^TA\mathbf x\). If \(A\) is PD, the function has positive curvature in every direction and no flat directions. This helps guarantee a unique optimal solution in suitable unconstrained quadratic problems.

### 13.2. Covariance matrices

A covariance matrix is always PSD in models with finite variance, because for every vector \(\mathbf a\):

\[
\mathbf a^T\Sigma\mathbf a
=\operatorname{Var}(\mathbf a^T\mathbf X)\ge0.
\]

A covariance matrix is PD only when no nonzero linear combination of components has zero variance. If one feature is an exact linear combination of other features, the matrix can be singular and only PSD.

### 13.3. Weighted distance

For \(A\) PD, the expression

\[
d_A(\mathbf x,\mathbf y)
=\sqrt{(\mathbf x-\mathbf y)^TA(\mathbf x-\mathbf y)}
\]

is a weighted norm, yielding the Mahalanobis distance when \(A\) is chosen appropriately, such as the inverse of an invertible covariance matrix. The matrix \(A\) adjusts the importance of directions in space.

### 13.4. Stability and conditioning

The smallest eigenvalue of a PD matrix indicates the minimum curvature of the quadratic form. If the smallest eigenvalue is very close to 0 relative to the largest eigenvalue, the matrix is still mathematically PD yet can be poorly conditioned numerically. When solving systems or optimizing, small errors in the data can cause significant changes in the solution.

## 14. Procedure for solving positive definite matrix problems

When encountering a problem, follow this sequence:

1. Check whether the matrix is square and symmetric. If the matrix is non-symmetric but the problem examines the quadratic form, replace it with the symmetric part \((A+A^T)/2\).
2. Identify whether the requirement is PD, PSD, ND, NSD, or indefinite.
3. For small matrices, try writing the quadratic form and completing the square.
4. If eigenvalues are known, examine the signs of all eigenvalues.
5. If needed to check PD using determinants, apply Sylvester's criterion to the symmetric matrix.
6. If numerical computation or solving a system is needed, consider Cholesky decomposition.
7. When analyzing a quadratic function, use the definiteness of the Hessian to draw conclusions about convexity and uniqueness of the minimum.
8. Checking the conclusion with a few test vectors is only to catch calculation mistakes; testing finitely many vectors is not sufficient to prove positive definiteness.

## 15. Self-check exercises

**Exercise 1.** Consider

\[
A=\begin{bmatrix}3&0\\0&5\end{bmatrix}.
\]

What type of matrix is \(A\)?

We have \(q(x,y)=3x^2+5y^2>0\) for all \((x,y)\ne(0,0)\). Therefore \(A\) is positive definite.

**Exercise 2.** Consider

\[
B=\begin{bmatrix}1&1\\1&1\end{bmatrix}.
\]

Classify \(B\).

\[
q(x,y)=(x+y)^2\ge0.
\]

For \((1,-1)\ne(0,0)\), \(q=0\). Therefore \(B\) is positive semidefinite but not positive definite.

**Exercise 3.** Use Sylvester's criterion to check

\[
C=\begin{bmatrix}4&1\\1&2\end{bmatrix}.
\]

We have \(\Delta_1=4>0\) and

\[
\Delta_2=\det(C)=4\cdot2-1=7>0.
\]

The matrix is symmetric and both leading principal minors are positive, so \(C\) is positive definite.

**Exercise 4.** Is the matrix

\[
D=\begin{bmatrix}1&2\\2&1\end{bmatrix}
\]

positive definite?

The characteristic polynomial is \(\lambda^2-2\lambda-3\), which has eigenvalues 3 and \(-1\). Since there is a negative eigenvalue, \(D\) is not positive definite; in fact it is indefinite.

**Exercise 5.** Let \(A\) be symmetric positive definite. Prove that \(A^{-1}\) is also positive definite.

Because \(A\) is PD, \(A\) is invertible and has decomposition \(A=Q\Lambda Q^T\), with all diagonal entries \(\lambda_i>0\). Then

\[
A^{-1}=Q\Lambda^{-1}Q^T,
\]

where the eigenvalues of \(A^{-1}\) are \(1/\lambda_i>0\). Therefore \(A^{-1}\) is positive definite.

**Exercise 6.** Why is a covariance matrix always positive semidefinite?

For every constant vector \(\mathbf a\), we have

\[
\mathbf a^T\Sigma\mathbf a
=\operatorname{Var}(\mathbf a^T\mathbf X)\ge0.
\]

Because variance is nonnegative for every linear combination, \(\Sigma\) is PSD. It is not necessarily PD because there may exist a linear combination with variance equal to 0.

**Exercise 7.** The function \(f(\mathbf x)=\frac12\mathbf x^TA\mathbf x-\mathbf b^T\mathbf x+c\) has \(A\) symmetric PSD. What can be concluded?

The Hessian of the function is \(A\), so the function is convex. If \(A\) is only PSD, one cannot yet conclude the function is strictly convex or has a unique minimum; one must also examine the kernel, vector \(\mathbf b\), and domain.

The exercises test quadratic form classification, Sylvester's criterion, eigenvalues, inverse matrix properties, covariance matrices, and applications to optimization.