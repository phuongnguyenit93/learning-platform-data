# Singular Value Decomposition (SVD)

Singular Value Decomposition (SVD) expresses any matrix as the product of two orthogonal transformations and a scaling along perpendicular axes. SVD applies to square, rectangular, singular, and nonsingular matrices alike. Therefore, it is a central tool for understanding data structure, solving least squares problems, measuring conditioning, and computing low-rank matrix approximations.

For a real matrix \(A\) of size \(m\times n\), SVD has the form:

\[
\boxed{A=U\Sigma V^T.}
\]

The columns of U and V are orthonormal vectors; the nonzero entries on the diagonal of \(\Sigma\) are **singular values**. The squares of the singular values are eigenvalues of \(A^TA\) and \(AA^T\). Sorting the singular values in descending order helps identify data directions with large energy, determine rank, and construct the best low-rank matrix approximation.

## 1. Why is SVD needed?

### 1.1. Limitations of eigendecomposition

For a square matrix, we often find eigenvalues and eigenvectors to understand the invariant directions of a transformation. However, many matrices in computer science are rectangular matrices:

- Data matrices with rows as observations and columns as features.
- Image matrices with differing numbers of rows and columns.
- Matrices representing mappings from an input space to an output space of different dimension.
- Design matrices in regression with a different number of observations than parameters.

Rectangular matrices do not have eigenvalues in the usual sense. SVD extends the idea of decomposition along orthogonal directions to every real matrix.

### 1.2. What questions does SVD answer?

SVD helps answer:

- How many linearly independent directions does the matrix have?
- Which direction is amplified most strongly by the matrix?
- Can the data be approximately represented with fewer dimensions?
- What is the least squares solution to a system of equations?
- Why is a numerical problem sensitive to input errors?
- Which component of the data contributes the most to variation?

### 1.3. Matrix as a transformation

A matrix \(A\in\mathbb R^{m\times n}\) defines a linear mapping:

\[
A:\mathbb R^n\rightarrow\mathbb R^m.
\]

SVD shows how this mapping acts on orthogonal directions in the input space, and then expresses the result with respect to an orthogonal system of axes in the output space.

## 2. Statement of SVD

### 2.1. Full form

For every real matrix \(A\in\mathbb R^{m\times n}\), there exist:

\[
U\in\mathbb R^{m\times m},\qquad
V\in\mathbb R^{n\times n},
\]

where U and V are orthogonal matrices:

\[
U^TU=UU^T=I_m,
\qquad
V^TV=VV^T=I_n.
\]

The matrix \(\Sigma\in\mathbb R^{m\times n}\) is rectangular diagonal, with:

\[
\sigma_1\geq\sigma_2\geq\cdots\geq\sigma_p\geq0,
\qquad p=\min(m,n).
\]

The \(\sigma_i\) are called the singular values of A. We have:

\[
\boxed{A=U\Sigma V^T.}
\]

### 2.2. Meaning of each component

- **V:** orthonormal eigenvectors of \(A^TA\), representing directions in the input space.
- **\(\Sigma\):** scales each direction by the factor \(\sigma_i\).
- **U:** orthonormal vectors in the output space, describing the resulting directions after the transformation.

Because U and V are orthogonal, they preserve lengths and angles. The part that changes lengths is \(\Sigma\).

### 2.3. Thin / economy SVD

Let \(p=\min(m,n)\). One can keep only the first p columns of U and V:

\[
U_p\in\mathbb R^{m\times p},\qquad
V_p\in\mathbb R^{n\times p},
\]

and the diagonal matrix:

\[
\Sigma_p\in\mathbb R^{p\times p}.
\]

Then:

\[
\boxed{A=U_p\Sigma_pV_p^T.}
\]

This form reduces memory when completing orthonormal bases for the entire spaces is not needed.

### 2.4. Compact SVD by rank

If:

\[
r=\operatorname{rank}(A),
\]

then keep only the r positive singular values:

\[
\boxed{A=U_r\Sigma_rV_r^T,}
\]

where:

\[
U_r\in\mathbb R^{m\times r},\quad
\Sigma_r\in\mathbb R^{r\times r},\quad
V_r\in\mathbb R^{n\times r}.
\]

\(\Sigma_r\) has diagonal \(\sigma_1,\ldots,\sigma_r>0\). This is compact SVD, discarding directions with zero singular values.

### 2.5. Distinguishing the three forms

| Form | Size of U | Size of \(\Sigma\) | Size of V |
|---|---:|---:|---:|
| Full | \(m\times m\) | \(m\times n\) | \(n\times n\) |
| Thin | \(m\times p\) | \(p\times p\) | \(n\times p\) |
| Compact by rank r | \(m\times r\) | \(r\times r\) | \(n\times r\) |

Here \(p=\min(m,n)\), and r is the actual rank of A.

## 3. Singular values and eigenvalues

### 3.1. The matrix \(A^TA\)

For \(A\in\mathbb R^{m\times n}\):

\[
A^TA\in\mathbb R^{n\times n}.
\]

The matrix \(A^TA\) is symmetric because:

\[
(A^TA)^T=A^TA.
\]

It is also positive semidefinite. For every vector x:

\[
x^TA^TAx=(Ax)^T(Ax)=\|Ax\|_2^2\geq0.
\]

Therefore all eigenvalues of \(A^TA\) are nonnegative.

### 3.2. Relation to singular values

From SVD:

\[
A=U\Sigma V^T.
\]

We have:

\[
\begin{aligned}
A^TA
&=V\Sigma^TU^TU\Sigma V^T\\
&=V(\Sigma^T\Sigma)V^T.
\end{aligned}
\]

Since U is orthogonal, \(U^TU=I\). The matrix \(\Sigma^T\Sigma\) is a diagonal matrix with entries:

\[
\sigma_1^2,\sigma_2^2,\ldots,\sigma_p^2
\]

and remaining zeros if needed. Therefore:

\[
\boxed{\lambda_i(A^TA)=\sigma_i^2}
\]

in corresponding order, including zero eigenvalues.

### 3.3. The matrix \(AA^T\)

Similarly:

\[
AA^T=U(\Sigma\Sigma^T)U^T.
\]

The positive eigenvalues of \(AA^T\) and \(A^TA\) are the same, namely:

\[
\sigma_1^2,\ldots,\sigma_r^2.
\]

The two matrices may have different numbers of zero eigenvalues because their sizes are m and n, respectively.

### 3.4. Right and left singular vectors

The columns \(v_i\) of V are called right singular vectors. They satisfy:

\[
A^TAv_i=\sigma_i^2v_i.
\]

For \(\sigma_i>0\), define:

\[
\boxed{u_i=\frac{Av_i}{\sigma_i}.}
\]

The vectors \(u_i\) are left singular vectors and satisfy:

\[
AA^Tu_i=\sigma_i^2u_i.
\]

The left and right vectors correspond to the same positive singular value.

## 4. Why does SVD always exist?

### 4.1. Starting from the spectral theorem

The matrix \(A^TA\) is symmetric and positive semidefinite. By the spectral theorem, there exists an orthonormal basis of eigenvectors \(v_1,\ldots,v_n\):

\[
A^TAv_i=\lambda_i v_i.
\]

The eigenvalues can be sorted:

\[
\lambda_1\geq\lambda_2\geq\cdots\geq\lambda_n\geq0.
\]

Set:

\[
\sigma_i=\sqrt{\lambda_i}.
\]

### 4.2. Constructing left singular vectors

For each \(\sigma_i>0\), set:

\[
u_i=\frac{Av_i}{\sigma_i}.
\]

Check the dot product:

\[
\begin{aligned}
u_i^Tu_j
&=\frac{v_i^TA^TAv_j}{\sigma_i\sigma_j}\\
&=\frac{\lambda_jv_i^Tv_j}{\sigma_i\sigma_j}.
\end{aligned}
\]

Since the eigenvectors \(v_i\) are orthonormal, \(v_i^Tv_j=0\) when \(i\ne j\), and equals 1 when i=j. When i=j:

\[
u_i^Tu_i=\frac{\lambda_i}{\sigma_i^2}=1.
\]

Therefore the vectors \(u_i\) corresponding to positive eigenvalues are also orthonormal.

### 4.3. Completing the basis

We can add orthonormal vectors to complete the \(u_i\) into an orthonormal basis of \(\mathbb R^m\). The vectors corresponding to the zero eigenvalue lie in the null space of A:

\[
A^TAv_i=0
\Longrightarrow
\|Av_i\|_2^2=0
\Longrightarrow Av_i=0.
\]

Assembling the left vectors, right vectors, and singular values in order to form U, V, and \(\Sigma\), we obtain:

\[
A=U\Sigma V^T.
\]

This argument proves SVD exists for every real matrix of finite size.

## 5. Geometric interpretation

### 5.1. Three steps of the transformation

For a vector \(x\in\mathbb R^n\):

\[
Ax=U\Sigma V^Tx.
\]

The transformation can be understood in three steps:

1. \(V^Tx\): change coordinates to the orthonormal axes of the right singular vectors.
2. \(\Sigma V^Tx\): scale each coordinate by its singular value.
3. \(U\Sigma V^Tx\): express the result in the orthonormal axes of the output space.

The two orthogonal coordinate changes do not alter lengths. The singular values determine the amount of scaling along each direction.

### 5.2. Image of the unit sphere

Consider all vectors x with:

\[
\|x\|_2=1.
\]

The set of vectors \(Ax\) forms an ellipsoid in the output space (or a degenerate ellipsoid if A does not have full rank). The principal semi-axes have lengths:

\[
\sigma_1,\sigma_2,\ldots,\sigma_r.
\]

The directions of the semi-axes are the left singular vectors \(u_i\); the corresponding input directions are \(v_i\).

### 5.3. Largest and smallest scaling

The spectral norm of A:

\[
\boxed{\|A\|_2=\sigma_1.}
\]

It is the largest scaling factor:

\[
\max_{\|x\|_2=1}\|Ax\|_2=\sigma_1.
\]

If A has full column rank, the smallest scaling factor on unit vectors is the smallest singular value corresponding to the independent columns. If A is column rank-deficient, there is a nonzero direction mapped to 0.

### 5.4. Illustration with scaling

If:

\[
A=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix},
\]

then SVD can choose U=V=I and:

\[
\Sigma=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}.
\]

The unit circle is transformed into an ellipse with semi-major axis 3 along the x-axis and semi-minor axis 1 along the y-axis.

## 6. Example of computing full SVD

### 6.1. Input matrix

Consider:

\[
A=
\begin{bmatrix}
1&1\\
0&0
\end{bmatrix}.
\]

We have:

\[
A^TA=
\begin{bmatrix}
1&1\\
1&1
\end{bmatrix}.
\]

### 6.2. Find eigenvalues and eigenvectors of \(A^TA\)

Characteristic equation:

\[
\det(A^TA-\lambda I)
=
\begin{vmatrix}
1-\lambda&1\\
1&1-\lambda
\end{vmatrix}
=\lambda(\lambda-2)=0.
\]

Two eigenvalues:

\[
\lambda_1=2,\qquad\lambda_2=0.
\]

Corresponding orthonormal eigenvectors can be chosen as:

\[
v_1=\frac1{\sqrt2}
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
v_2=\frac1{\sqrt2}
\begin{bmatrix}-1\\1\end{bmatrix}.
\]

### 6.3. Compute singular values

\[
\sigma_1=\sqrt2,\qquad\sigma_2=0.
\]

Therefore:

\[
V=
\frac1{\sqrt2}
\begin{bmatrix}
1&-1\\
1&1
\end{bmatrix}.
\]

### 6.4. Find left singular vectors

With \(\sigma_1>0\):

\[
\begin{aligned}
u_1
&=\frac{Av_1}{\sqrt2}\\
&=\frac1{\sqrt2}
\frac1{\sqrt2}
\begin{bmatrix}2\\0\end{bmatrix}\\
&=\begin{bmatrix}1\\0\end{bmatrix}.
\end{aligned}
\]

Choose an additional orthonormal vector:

\[
u_2=\begin{bmatrix}0\\1\end{bmatrix}.
\]

Therefore:

\[
U=I_2,\qquad
\Sigma=
\begin{bmatrix}
\sqrt2&0\\
0&0
\end{bmatrix}.
\]

### 6.5. Verify the decomposition

We have:

\[
\begin{aligned}
U\Sigma V^T
&=
\begin{bmatrix}
\sqrt2&0\\
0&0
\end{bmatrix}
\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
-1&1
\end{bmatrix}\\
&=
\begin{bmatrix}
1&1\\
0&0
\end{bmatrix}\\
&=A.
\end{aligned}
\]

The decomposition is verified exact.

### 6.6. Remarks

The matrix A has one positive singular value, so its rank is 1. Both columns of A lie along the same direction in the output space. One input direction is completely annihilated because the second singular value equals 0.

## 7. Rank, column space, and null space

### 7.1. Rank from singular values

The rank of A equals the number of positive singular values:

\[
\boxed{
\operatorname{rank}(A)
=\#\{i:\sigma_i>0\}.
}
\]

In floating-point computation, a very small value may be the result of rounding errors. Then numerical rank is determined by a tolerance threshold, not necessarily by checking exact non-zeroness.

### 7.2. Column space

The left singular vectors corresponding to positive singular values form an orthonormal basis for the column space of A:

\[
\operatorname{Col}(A)
=\operatorname{span}\{u_1,\ldots,u_r\}.
\]

### 7.3. Row space

The right singular vectors corresponding to positive singular values form an orthonormal basis for the row space of A:

\[
\operatorname{Row}(A)
=\operatorname{span}\{v_1,\ldots,v_r\}.
\]

### 7.4. Right null space

The right singular vectors corresponding to zero singular values satisfy:

\[
Av_i=0.
\]

They form an orthonormal basis for the null space:

\[
\mathcal N(A)=\{x:Ax=0\}.
\]

Therefore:

\[
\dim\mathcal N(A)=n-r.
\]

### 7.5. Left null space

The left singular vectors corresponding to zero singular values belong to the null space of \(A^T\):

\[
\mathcal N(A^T)=\{y:A^Ty=0\}.
\]

Dimension:

\[
\dim\mathcal N(A^T)=m-r.
\]

SVD provides a simultaneous orthonormal representation of the fundamental subspaces of a matrix.

## 8. Sum of rank-one components

### 8.1. Summation form

From compact SVD:

\[
A=U_r\Sigma_rV_r^T,
\]

we have:

\[
\boxed{
A=\sum_{i=1}^{r}\sigma_i u_i v_i^T.
}
\]

Each matrix \(u_iv_i^T\) has rank one. Therefore SVD expresses A as a sum of rank-one components weighted by \(\sigma_i\).

### 8.2. Meaning

The first component:

\[
\sigma_1u_1v_1^T
\]

is the component with the largest weight. Subsequent components contribute in descending order of singular values.

If the singular values decay rapidly, a small number of leading components can describe most of the matrix's structure.

### 8.3. Conceptual example

In an image matrix, a few directions of variation may account for most of the visual structure. Keeping the first SVD components can produce a good approximate image with fewer parameters. Discarding small components may lose detail, so the compression level needs to be balanced against acceptable error.

## 9. Moore–Penrose pseudoinverse

### 9.1. Why is a pseudoinverse needed?

An invertible square matrix has an ordinary inverse. Yet many matrices are:

- Rectangular.
- Rank-deficient.
- Have multiple solutions for a system.
- Have no exact solution for a right-hand side vector.

In those cases, the Moore–Penrose pseudoinverse provides a general way to define the least squares and minimum-norm solution.

### 9.2. Definition via SVD

With compact SVD:

\[
A=U_r\Sigma_rV_r^T,
\]

define:

\[
\boxed{
A^+=V_r\Sigma_r^{-1}U_r^T.
}
\]

Here:

\[
\Sigma_r^{-1}
=\operatorname{diag}
\left(\frac1{\sigma_1},\ldots,\frac1{\sigma_r}\right).
\]

The pseudoinverse has size \(n\times m\).

### 9.3. Full SVD and inversion rule

If using full SVD, one can define \(\Sigma^+\) by transposing the rectangular diagonal matrix and replacing each positive singular value \(\sigma_i\) with \(1/\sigma_i\), while zeros remain 0:

\[
A^+=V\Sigma^+U^T.
\]

### 9.4. Moore–Penrose properties

The pseudoinverse is the unique matrix satisfying four conditions:

\[
AA^+A=A,
\]

\[
A^+AA^+=A^+,
\]

\[
(AA^+)^T=AA^+,
\]

\[
(A^+A)^T=A^+A.
\]

The two products \(AA^+\) and \(A^+A\) are orthogonal projections onto the column space of A and the row space of A, respectively.

## 10. Solving least squares systems with SVD

### 10.1. When the system has no exact solution

Consider:

\[
Ax=b.
\]

If b does not belong to the column space of A, there exists no x such that \(Ax=b\). We find a solution minimizing the error:

\[
\boxed{
\min_x\|Ax-b\|_2.
}
\]

This is the least squares problem.

### 10.2. Pseudoinverse solution

A least squares solution with the smallest Euclidean norm is:

\[
\boxed{x^+=A^+b.}
\]

Substitute compact SVD:

\[
x^+=V_r\Sigma_r^{-1}U_r^Tb.
\]

This can be interpreted as:

1. Project b onto the directions \(u_i\).
2. Divide the coordinate along direction i by \(\sigma_i\).
3. Combine the input directions \(v_i\) to form x.

### 10.3. Case with exact solutions

If the system is consistent, \(A^+b\) is the solution with the smallest norm among all exact solutions. If the solution is unique, it is precisely that unique solution.

### 10.4. Overdetermined systems

When \(m>n\), there are usually more equations than unknowns. Noisy measurements prevent the equations from all being satisfied simultaneously and exactly. SVD finds the vector x minimizing the sum of squared residuals:

\[
\|Ax-b\|_2^2
=\sum_{j=1}^{m}(a_j^Tx-b_j)^2.
\]

This is the mathematical foundation of linear regression.

## 11. Conditioning and numerical stability

### 11.1. Condition number in the 2-norm

If A has full column rank, the 2-norm condition number is:

\[
\boxed{
\kappa_2(A)=\frac{\sigma_1}{\sigma_n}
}
\]

in the case \(m\geq n\) and \(\sigma_n>0\).

If the matrix is singular or lacks full column rank, the condition number of the inversion problem is infinite.

### 11.2. Meaning

- \(\kappa_2(A)\) close to 1: the problem is relatively stable against small perturbations in the norm under consideration.
- \(\kappa_2(A)\) very large: small noise in the data can cause large changes in the solution.
- \(\sigma_n\) very small: there is an input direction strongly shrunk, so inverting the transformation amplifies noise.

### 11.3. Example

Consider:

\[
A=
\begin{bmatrix}
1&0\\
0&10^{-8}
\end{bmatrix}.
\]

The singular values are 1 and \(10^{-8}\), so:

\[
\kappa_2(A)=10^8.
\]

A small error along the second direction can be amplified very strongly when solving a system or computing an inverse.

### 11.4. Why shouldn't we solve by forming \(A^TA\)?

In theory, the eigenvalues of \(A^TA\) give the singular values. However:

\[
\kappa_2(A^TA)=\kappa_2(A)^2
\]

when A has full column rank. Forming \(A^TA\) can significantly worsen conditioning and lose numerical accuracy.

Stable SVD algorithms usually avoid forming \(A^TA\) directly while computing the decomposition.

### 11.5. Small singular values and thresholds

On a computer, a singular value that is theoretically 0 may appear as a very small number due to rounding. When needing to determine numerical rank, one usually uses a threshold:

\[
\tau=\max(m,n)\,\epsilon_{\text{mach}}\,\sigma_1
\]

or a threshold based on data error and the application. Values \(\sigma_i\) smaller than the threshold are treated as 0 in that computational model.

The threshold must be chosen based on numerical precision and data noise level; there is no single threshold suited for all problems.

## 12. Best low-rank approximation

### 12.1. Truncated SVD

Sort:

\[
\sigma_1\geq\sigma_2\geq\cdots\geq\sigma_r>0.
\]

Keep the first k components:

\[
\boxed{
A_k=\sum_{i=1}^{k}\sigma_i u_i v_i^T
=U_k\Sigma_kV_k^T.
}
\]

The matrix \(A_k\) has rank at most k. This is called truncated SVD.

### 12.2. Eckart–Young–Mirsky theorem

Among all matrices B of rank at most k, \(A_k\) is the optimal approximation to A in the spectral norm and Frobenius norm:

\[
\boxed{
\min_{\operatorname{rank}(B)\leq k}
\|A-B\|_2=\sigma_{k+1}.
}
\]

In the Frobenius norm:

\[
\boxed{
\min_{\operatorname{rank}(B)\leq k}
\|A-B\|_F
=\sqrt{\sum_{i=k+1}^{r}\sigma_i^2}.
}
\]

This is why SVD is widely used for dimensionality reduction and data compression.

### 12.3. Relative error

Relative Frobenius error of the approximation:

\[
\frac{\|A-A_k\|_F}{\|A\|_F}
=
\frac{\sqrt{\sum_{i>k}\sigma_i^2}}
{\sqrt{\sum_{i=1}^{r}\sigma_i^2}}.
\]

If the singular values decay rapidly, keeping a few components can still retain most of the energy in the Frobenius norm.

### 12.4. Retained energy

Because:

\[
\|A\|_F^2=\sum_{i=1}^{r}\sigma_i^2,
\]

the proportion of energy retained when using k components:

\[
\boxed{
\rho_k=
\frac{\sum_{i=1}^{k}\sigma_i^2}
{\sum_{i=1}^{r}\sigma_i^2}.
}
\]

Choose k such that \(\rho_k\) exceeds a required threshold, such as 0.95 or 0.99. This is a practical criterion, not a substitute for checking errors against the application goal.

## 13. SVD and Principal Component Analysis (PCA)

### 13.1. Data matrix

Suppose X has m rows as observations and n columns as features. Before performing PCA, one usually subtracts the mean of each column to form the centered data matrix:

\[
X_c=X-\mathbf1\mu^T.
\]

Where \(\mu\) is the feature mean vector.

### 13.2. SVD decomposition

Perform:

\[
X_c=U\Sigma V^T.
\]

The columns of V are directions in feature space. They are precisely the principal component vectors, in descending order of variance.

### 13.3. Relation to covariance matrix

Sample covariance matrix:

\[
C=\frac1{m-1}X_c^TX_c.
\]

Substitute SVD:

\[
\begin{aligned}
C
&=\frac1{m-1}V\Sigma^TU^TU\Sigma V^T\\
&=V\frac{\Sigma^T\Sigma}{m-1}V^T.
\end{aligned}
\]

Therefore the eigenvalues of C are:

\[
\lambda_i=\frac{\sigma_i^2}{m-1}.
\]

### 13.4. PCA scores

Coordinates of observations along the principal components:

\[
Z=X_cV=U\Sigma.
\]

Keeping the first k columns of Z corresponds to projecting the data onto the first k principal components.

### 13.5. Why is direct SVD usually used?

One could compute the eigenvalues of \(X_c^TX_c\), yet direct SVD is usually more numerically stable and avoids squaring the condition number. Therefore many PCA libraries use SVD or an equivalent algorithm.

## 14. Applications in computer science

### 14.1. Image compression

A grayscale image can be represented by a matrix A. Use:

\[
A_k=U_k\Sigma_kV_k^T
\]

to approximate the image with k components. Instead of storing all \(mn\) entries, one can store:

- k singular values.
- k column vectors of U.
- k column vectors of V.

Approximate number of entries to store:

\[
k(m+n+1).
\]

Compression is beneficial when k is small enough relative to the image size and the error is acceptable.

### 14.2. Dimensionality reduction

In machine learning, SVD helps find a subspace retaining most of the data's structure. Original features are replaced by coordinates along directions with large singular values.

Dimensionality reduction can lower storage and training costs, yet may also remove weak signals that are still important for the task.

### 14.3. Recommender systems

User–item matrices are usually sparse with many missing values. Low-rank SVD is used to find latent representations of users and items, thereby predicting interest levels.

Practical recommender systems usually use matrix factorization variants with regularization and missing-data handling, rather than simply applying standard SVD to a fully filled matrix.

### 14.4. Semantic search and latent space models

In text analysis, term–document matrices can be low-rank approximated. Latent directions help represent co-occurrence relationships and topic structure at a high level.

### 14.5. Anomaly detection

If normal data lies close to a low-rank subspace, the residual:

\[
R=A-A_k
\]

can highlight patterns that do not fit the common structure. This is one way to construct an anomaly signal, though k and thresholds must be chosen using validation data.

### 14.6. Solving systems and regression

SVD supports solving overdetermined, rank-deficient, or nearly singular systems via the pseudoinverse and least squares. It also helps diagnose multicollinearity through small singular values.

## 15. Computing SVD in Python

### 15.1. Using NumPy

~~~python
import numpy as np

A = np.array([
    [1.0, 1.0],
    [0.0, 0.0],
])

U, s, Vt = np.linalg.svd(A, full_matrices=True)
Sigma = np.zeros_like(A)
np.fill_diagonal(Sigma, s)

reconstructed = U @ Sigma @ Vt

print("U =")
print(U)
print("singular values =", s)
print("V transpose =")
print(Vt)
print("reconstruction error =", np.linalg.norm(A - reconstructed))
~~~

NumPy returns the vector of singular values s and \(V^T\), not the matrix \(\Sigma\) directly. For rectangular matrices, one must construct \(\Sigma\) of appropriate size if checking the full formula.

### 15.2. Thin form

~~~python
U, s, Vt = np.linalg.svd(A, full_matrices=False)
~~~

The parameter full_matrices=False returns the thin form, which usually saves more memory.

### 15.3. Rank-k approximation

~~~python
def truncated_svd(A, k):
    U, s, Vt = np.linalg.svd(A, full_matrices=False)
    if not 0 <= k <= len(s):
        raise ValueError("k is outside the available rank range")
    return (U[:, :k] * s[:k]) @ Vt[:k, :]

A_k = truncated_svd(A, k=1)
print(A_k)
~~~

The multiplication U[:, :k] * s[:k] multiplies each column of U by its corresponding singular value. Then it multiplies by the first k rows of \(V^T\).

### 15.4. Pseudoinverse

~~~python
x, residuals, rank, singular_values = np.linalg.lstsq(A, b, rcond=None)

# Hoặc:
A_pinv = np.linalg.pinv(A)
x_pinv = A_pinv @ b
~~~

The lstsq function solves the least squares problem directly. The pinv function builds the pseudoinverse based on SVD with a threshold removing small singular values.

### 15.5. Checking results

~~~python
U, s, Vt = np.linalg.svd(A, full_matrices=False)
A_rebuilt = (U * s) @ Vt

assert np.allclose(A, A_rebuilt)
assert np.allclose(U.T @ U, np.eye(U.shape[1]))
assert np.allclose(Vt @ Vt.T, np.eye(Vt.shape[0]))
~~~

In numerical checks, use allclose with an appropriate tolerance instead of comparing floating-point numbers with exact equality.

## 16. Computational cost and algorithm selection

### 16.1. Full SVD

Full SVD can take a lot of time and memory for large matrices. When only the few largest singular components are needed, truncated SVD algorithms or iterative methods can be used.

### 16.2. Approximate SVD

Randomized SVD uses random projections to find an approximate subspace containing directions with large singular values. This method is useful when the matrix is very large, sparse, or only a few components are needed.

Approximate results must be evaluated by reconstruction error or application criteria.

### 16.3. Sparse matrices

For sparse matrices, storing and manipulating dense matrices can waste memory. Sparse SVD algorithms usually find only part of the singular value spectrum, based on matrix–vector multiplications.

### 16.4. Do not compute all components by default

Choose an algorithm based on the goal:

- Need full decomposition and moderate matrix size: full or thin SVD.
- Only need k principal directions: truncated SVD.
- Very large matrix: consider randomized or iterative SVD.
- Need least squares solution: use a stable solver instead of computing an inverse manually.

## 17. Common mistakes

- **Confusing eigenvalues with singular values:** singular values are always nonnegative and relate to eigenvalues of \(A^TA\), \(AA^T\) via squares.
- **Thinking only square matrices have SVD:** every finite real matrix has an SVD.
- **Confusing matrix dimensions:** U is \(m\times m\), V is \(n\times n\) in full form; \(\Sigma\) is \(m\times n\).
- **Forgetting to sort singular values:** they usually must be in descending order to identify the most important components.
- **Blindly using \(A^TA\) to compute SVD:** this approach can square the condition number and reduce numerical stability.
- **Confusing left and right singular vectors:** right vectors belong to the input space; left vectors belong to the output space.
- **Assuming all singular values are positive:** rank-deficient matrices have zero singular values.
- **Equating algebraic rank with numerical rank:** in floating-point data, a threshold is needed to distinguish very small values from 0.
- **Truncating too aggressively:** decreasing k improves compression yet may remove important information.
- **Treating SVD as a probabilistic model:** SVD is an algebraic decomposition; statistical interpretations like PCA require additional assumptions and data normalization.
- **Forgetting to center data before PCA:** PCA is based on variance around the mean, so subtracting each feature's mean is usually needed.
- **Confusing best approximation with approximation suitable for all goals:** optimizing Frobenius or spectral norm does not guarantee optimality under a different business loss function.
- **Using the pseudoinverse with an arbitrary threshold:** discarding small singular values affects numerical rank and the solution; one must consider noise level and problem conditioning.

## 18. Workflow with SVD

When analyzing a matrix:

1. **Check dimensions:** determine that A has m rows and n columns.
2. **Choose decomposition form:** full, thin, or compact by rank.
3. **Compute SVD:** use a numerically stable algorithm or verified library.
4. **Check ordering:** confirm singular values are non-increasing.
5. **Check reconstruction:** evaluate \(\|A-U\Sigma V^T\|\).
6. **Check orthonormality:** evaluate \(U^TU\) and \(V^TV\) within tolerance.
7. **Determine rank:** choose a threshold if using floating-point arithmetic.
8. **Identify goal:** solving systems, dimensionality reduction, compression, or conditioning analysis.
9. **Choose number of components:** based on the singular value spectrum, error, and practical criteria.
10. **Evaluate results:** check residuals, reconstruction error, or performance on data not used to build the model.

## 19. Self-check

1. State the SVD of a real matrix \(A\in\mathbb R^{m\times n}\).
2. What are the dimensions of U, \(\Sigma\), V in full SVD?
3. How do singular values relate to the eigenvalues of \(A^TA\)?
4. Why is \(A^TA\) always positive semidefinite?
5. Which spaces do right and left singular vectors belong to?
6. How is the rank of A determined from singular values?
7. Geometric interpretation of \(A=U\Sigma V^T\).
8. How is the Moore–Penrose pseudoinverse constructed from SVD?
9. What is the meaning of the solution \(A^+b\) in the least squares problem?
10. Which singular values does the 2-norm condition number relate to?
11. State the Eckart–Young theorem in the Frobenius norm.
12. How does PCA relate to the SVD of a centered data matrix?
13. Why is direct SVD usually more stable than forming \(A^TA\)?
14. When should approximate SVD be used?

**Suggested answers:**

1. \(A=U\Sigma V^T\), with U and V orthogonal, \(\Sigma\) rectangular diagonal with nonnegative singular values.
2. U: \(m\times m\); \(\Sigma\): \(m\times n\); V: \(n\times n\).
3. \(\sigma_i=\sqrt{\lambda_i(A^TA)}\).
4. Because \(x^TA^TAx=\|Ax\|_2^2\geq0\) for all x.
5. Right vectors belong to \(\mathbb R^n\), left vectors belong to \(\mathbb R^m\).
6. Equal to the number of positive singular values; in floating-point arithmetic, use a threshold to determine numerical rank.
7. Orthogonal axis change in input, scaling along principal axes, then orthogonal axis change in output.
8. If \(A=U_r\Sigma_rV_r^T\), then \(A^+=V_r\Sigma_r^{-1}U_r^T\).
9. It is the least squares solution with the smallest Euclidean norm.
10. With full column rank and \(m\geq n\), \(\kappa_2(A)=\sigma_1/\sigma_n\).
11. The best rank-k approximation has Frobenius error \(\sqrt{\sum_{i>k}\sigma_i^2}\).
12. If \(X_c=U\Sigma V^T\), the columns of V are principal component directions and covariance eigenvalues are \(\sigma_i^2/(m-1)\).
13. Forming \(A^TA\) squares the condition number; stable SVD algorithms avoid amplifying this issue.
14. When the matrix is large or sparse and only a few singular values/principal directions are needed.

## 20. Connections to subsequent topics

SVD extends eigendecomposition to every rectangular matrix. Singular vectors form orthonormal bases for the row space and column space; singular values give the scaling amount along each direction. From this, one can determine rank, null spaces, the pseudoinverse, and the conditioning of a problem.

Keeping the first few components produces the best low-rank approximation in the spectral and Frobenius norms. This structure connects directly to PCA, image compression, dimensionality reduction, recommender systems, and solving least squares. When implementing, choose the right SVD form, check numerical errors, and set singular value thresholds according to precision as well as application goals.