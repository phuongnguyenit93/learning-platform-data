# Symmetric matrices and the spectral theorem

Symmetric matrices appear in many mathematical and computational models: covariance matrices in statistics, adjacency matrices of undirected graphs, Hessian matrices in optimization, and energy measurements in physics. The special property of a real symmetric matrix is that we can always choose an orthonormal basis consisting of its eigenvectors. In that basis, the matrix becomes a diagonal matrix.

This result is called the **spectral theorem**. It turns a matrix that may contain many interactions between coordinates into independent scaling along eigendirections. As a result, we can analyze quadratic forms, identify positive definite matrices, compute matrix powers, and understand transformations in PCA or graphs.

This lesson presents the definition of symmetric matrices, properties of their eigenvalues and eigenvectors, the statement and proof intuition of the spectral theorem, orthogonal diagonalization, computation examples, quadratic forms, and applications. The main scope is square symmetric matrices with real entries.

## 1. Symmetric matrices

A square matrix \(A\in\mathbb{R}^{n\times n}\) is called **symmetric** if:

\[
\boxed{A^T=A}
\]

This condition is equivalent to:

\[
a_{ij}=a_{ji}\quad\text{for all }i,j
\]

In other words, any two entries located symmetrically across the main diagonal must be equal.

Example:

\[
A=
\begin{bmatrix}
2&1&-3\\
1&4&0\\
-3&0&5
\end{bmatrix}
\]

is a symmetric matrix because:

- \(a_{12}=a_{21}=1\).
- \(a_{13}=a_{31}=-3\).
- \(a_{23}=a_{32}=0\).

The entries on the main diagonal are not constrained by the symmetry condition.

A rectangular matrix cannot be a symmetric matrix under this definition, because transposition changes dimensions \(m\times n\) to \(n\times m\), whereas the equality \(A^T=A\) requires the two dimensions to match.

### Quick identification

Given:

\[
B=
\begin{bmatrix}
3&-2\\
-2&7
\end{bmatrix}
\]

We have:

\[
B^T=
\begin{bmatrix}
3&-2\\
-2&7
\end{bmatrix}=B
\]

so \(B\) is symmetric.

Conversely:

\[
C=
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix}
\]

is not symmetric because \(c_{12}=2\ne3=c_{21}\).

## 2. Eigenvalues and eigenvectors

For a square matrix \(A\), a nonzero vector \(v\) is called an **eigenvector** if there exists a scalar \(\lambda\) such that:

\[
\boxed{Av=\lambda v}
\]

The scalar \(\lambda\) is called the **eigenvalue** corresponding to \(v\).

Multiplication by \(A\) keeps the eigenvector along the same line or reverses its direction, changing only its magnitude by the factor \(\lambda\):

- If \(\lambda>1\), the vector is stretched in that direction.
- If \(0<\lambda<1\), the vector is shrunk.
- If \(\lambda<0\), the vector reverses direction and is scaled by \(|\lambda|\).
- If \(\lambda=0\), the eigenvector is mapped to the zero vector.

An eigenvector must always be nonzero. The zero vector satisfies \(Av=\lambda v\) for all \(\lambda\), so it does not help identify an eigendirection.

### How to find eigenvalues

From:

\[
Av=\lambda v
\]

we move terms to one side:

\[
(A-\lambda I)v=0
\]

For the homogeneous system to have a solution \(v\ne0\), the matrix \(A-\lambda I\) must be singular. Therefore:

\[
\boxed{\det(A-\lambda I)=0}
\]

This equation is called the **characteristic equation**; the polynomial \(\det(A-\lambda I)\) is the characteristic polynomial of \(A\).

After finding the roots \(\lambda\), we solve:

\[
(A-\lambda I)v=0
\]

to find the corresponding eigenspace.

## 3. Important properties of real symmetric matrices

Real symmetric matrices have a very favorable spectral structure. The properties below are the foundation of the spectral theorem.

### All eigenvalues are real numbers

If \(A\) is a real symmetric matrix, then all eigenvalues of \(A\) are real numbers, even if we initially allow complex eigenvalues.

### Eigenvectors corresponding to distinct eigenvalues are orthogonal

If:

\[
Av=\lambda v,\qquad Aw=\mu w
\]

with \(\lambda\ne\mu\), then:

\[
\boxed{v^Tw=0}
\]

Two eigenvectors corresponding to different eigenvalues are perpendicular with respect to the Euclidean dot product.

### Existence of an orthonormal basis of eigenvectors

For a real symmetric matrix of order \(n\), one can always choose \(n\) linearly independent and orthonormal eigenvectors. If an eigenvalue is repeated, we can choose an orthonormal basis inside the corresponding eigenspace.

This property is stronger than merely saying the matrix is diagonalizable: the matrix can be diagonalized by an orthogonal matrix.

## 4. Proof that eigenvalues of a symmetric matrix are real

We can prove this by considering complex eigenvectors. Let \(A\) be a real symmetric matrix and:

\[
Av=\lambda v,\qquad v\ne0
\]

where \(v\) may have complex entries. Denote by \(v^*\) the conjugate transpose of \(v\).

Multiply on the left by \(v^*\):

\[
v^*Av=\lambda v^*v
\]

Since \(A\) is real and symmetric, \(A^*=A\). Therefore:

\[
(v^*Av)^*=v^*A^*v=v^*Av
\]

which implies \(v^*Av\) is a real number.

On the other hand:

\[
v^*v=\sum_i|v_i|^2>0
\]

because \(v\ne0\). Thus:

\[
\lambda=\frac{v^*Av}{v^*v}
\]

is a real number.

Hence, all eigenvalues of a real symmetric matrix are real.

## 5. Proof that eigenvectors for distinct eigenvalues are orthogonal

Given:

\[
Av=\lambda v,\qquad Aw=\mu w
\]

and \(A^T=A\). Consider the inner product:

\[
v^TAw
\]

Because \(Aw=\mu w\):

\[
v^TAw=\mu v^Tw
\]

On the other hand, because \(A^T=A\):

\[
v^TAw=(Av)^Tw
\]

Substituting \(Av=\lambda v\):

\[
(Av)^Tw=\lambda v^Tw
\]

Hence:

\[
\mu v^Tw=\lambda v^Tw
\]

or:

\[
(\mu-\lambda)v^Tw=0
\]

Since \(\lambda\ne\mu\), we have:

\[
\boxed{v^Tw=0}
\]

The two eigenvectors are orthogonal.

If we need eigenvectors of length 1, we normalize:

\[
q=\frac{v}{\|v\|_2}
\]

with:

\[
\|v\|_2=\sqrt{v^Tv}
\]

Orthonormal eigenvectors form the columns of an orthogonal matrix.

## 6. The spectral theorem for real symmetric matrices

**Spectral theorem (real matrix version).** For every symmetric matrix:

\[
A\in\mathbb{R}^{n\times n},\qquad A^T=A
\]

there exist an orthogonal matrix \(Q\in\mathbb{R}^{n\times n}\) and a real diagonal matrix \(\Lambda\) such that:

\[
\boxed{A=Q\Lambda Q^T}
\]

Where:

\[
Q^TQ=QQ^T=I
\]

and:

\[
\Lambda=
\begin{bmatrix}
\lambda_1&0&\cdots&0\\
0&\lambda_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&\lambda_n
\end{bmatrix}
\]

The columns \(q_1,\ldots,q_n\) of \(Q\) form an orthonormal basis of eigenvectors of \(A\), and \(\lambda_1,\ldots,\lambda_n\) are the corresponding eigenvalues.

We have:

\[
Aq_i=\lambda_iq_i
\]

and:

\[
Q=
\begin{bmatrix}
|&|&&|\\
q_1&q_2&\cdots&q_n\\
|&|&&|
\end{bmatrix}
\]

### Meaning of orthogonal diagonalization

From:

\[
A=Q\Lambda Q^T
\]

we can interpret the transformation in three steps:

1. \(Q^T\) transforms the vector into the coordinate system along the eigendirections.
2. \(\Lambda\) scales each coordinate independently by its corresponding eigenvalue.
3. \(Q\) transforms the result back to the original coordinate system.

An orthogonal matrix preserves lengths and angles. Therefore, the change of basis here is only a rotation or reflection, without geometric distortion.

## 7. Intuition and proof sketch of the spectral theorem

One way to understand the spectral theorem is to find a direction where the transformation \(A\) only scales vectors along that very direction, and then repeat on the subspace perpendicular to the direction just found.

### Step 1: Find one eigenvector

Consider the Rayleigh quotient on the unit sphere:

\[
R(x)=x^TAx,\qquad \|x\|_2=1
\]

The unit sphere in a finite-dimensional space is a compact set and the function \(R\) is continuous, so \(R\) attains its maximum value at some unit vector \(q\).

From the constrained extremum condition \(\|q\|_2=1\), we deduce:

\[
Aq=\lambda q
\]

for some real number \(\lambda\). Thus \(q\) is a unit eigenvector.

### Step 2: Consider the subspace perpendicular to the eigenvector

Consider the subspace:

\[
W=\{x\in\mathbb{R}^n:q^Tx=0\}
\]

We prove that \(W\) is invariant under the transformation \(A\). For \(x\in W\):

\[
q^T(Ax)=(A^Tq)^Tx
\]

Since \(A^T=A\) and \(Aq=\lambda q\):

\[
q^TAx=(\lambda q)^Tx
=\lambda q^Tx=0
\]

Therefore \(Ax\in W\).

### Step 3: Induction on the dimension

The restriction of \(A\) to \(W\) remains symmetric with respect to the induced inner product. The space \(W\) has dimension \(n-1\). By the induction hypothesis, \(W\) has an orthonormal basis consisting of eigenvectors of the restricted transformation.

Combining the vector \(q\) with that orthonormal basis yields an orthonormal basis of all of \(\mathbb{R}^n\) consisting of eigenvectors of \(A\).

Placing these vectors as columns of \(Q\), we have \(Q^TQ=I\) and:

\[
AQ=Q\Lambda
\]

Multiplying on the right by \(Q^T\):

\[
\boxed{A=Q\Lambda Q^T}
\]

This is the proof sketch by induction on dimension. The result shows that the orthogonal structure arises directly from the symmetry of the matrix.

## 8. Example of diagonalizing a 2×2 symmetric matrix

Consider:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

This matrix is symmetric because \(A^T=A\).

### Find eigenvalues

Characteristic equation:

\[
\det(A-\lambda I)=0
\]

We have:

\[
\begin{aligned}
\det
\begin{bmatrix}
2-\lambda&1\\
1&2-\lambda
\end{bmatrix}
&=(2-\lambda)^2-1\\
&=\lambda^2-4\lambda+3\\
&=(\lambda-1)(\lambda-3)
\end{aligned}
\]

So the two eigenvalues are:

\[
\lambda_1=3,\qquad\lambda_2=1
\]

### Find eigenvector corresponding to \(\lambda_1=3\)

Solve:

\[
(A-3I)v=0
\]

We get:

\[
\begin{bmatrix}
-1&1\\
1&-1
\end{bmatrix}
\begin{bmatrix}
x\\y
\end{bmatrix}
=0
\]

which gives \(y=x\). Choose:

\[
v_1=
\begin{bmatrix}
1\\1
\end{bmatrix}
\]

Normalize:

\[
q_1=\frac1{\sqrt2}
\begin{bmatrix}
1\\1
\end{bmatrix}
\]

### Find eigenvector corresponding to \(\lambda_2=1\)

Solve:

\[
(A-I)v=0
\]

We have:

\[
\begin{bmatrix}
1&1\\
1&1
\end{bmatrix}
\begin{bmatrix}
x\\y
\end{bmatrix}
=0
\]

which gives \(y=-x\). Choose:

\[
v_2=
\begin{bmatrix}
1\\-1
\end{bmatrix}
\]

Normalize:

\[
q_2=\frac1{\sqrt2}
\begin{bmatrix}
1\\-1
\end{bmatrix}
\]

The two vectors are orthogonal:

\[
q_1^Tq_2
=\frac12(1-1)=0
\]

and both have length 1.

### Form the orthogonal matrix and diagonal matrix

Set:

\[
Q=
\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix}
\]

and:

\[
\Lambda=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}
\]

We have:

\[
Q^TQ=I
\]

and:

\[
\boxed{A=Q\Lambda Q^T}
\]

Diagonalization has expressed the original matrix in terms of two perpendicular eigendirections, with scaling factors 3 and 1, respectively.

## 9. Repeated eigenvalues and eigenspaces

An eigenvalue may appear multiple times in the characteristic polynomial. The multiplicity of the root in the polynomial is called the **algebraic multiplicity**. The dimension of the solution space:

\[
E_\lambda=\{v:Av=\lambda v\}
\]

is called the **geometric multiplicity**.

For a real symmetric matrix, the algebraic multiplicity and geometric multiplicity of each eigenvalue are equal. This means a repeated eigenvalue still provides enough independent eigenvectors to construct an orthonormal basis.

Example:

\[
A=
\begin{bmatrix}
4&0\\
0&4
\end{bmatrix}
=4I_2
\]

Eigenvalue 4 has algebraic multiplicity 2 and its eigenspace is all of \(\mathbb{R}^2\). We can choose any orthonormal basis of \(\mathbb{R}^2\) as an eigenbasis.

If an eigenvalue has multiplicity greater than 1, the matrix \(Q\) in the spectral decomposition is not necessarily unique. We can choose different orthonormal bases inside the same eigenspace and still obtain a valid decomposition.

## 10. Spectral decomposition as a sum of rank-one matrices

From:

\[
A=Q\Lambda Q^T
\]

with the columns of \(Q\) being \(q_i\), we can write:

\[
\boxed{
A=\sum_{i=1}^{n}\lambda_iq_iq_i^T
}
\]

Each matrix \(q_iq_i^T\) is a rank-one matrix if \(q_i\ne0\). It projects a vector onto the direction \(q_i\).

This decomposition is called the **spectral decomposition**. It shows that a symmetric matrix is a weighted sum of orthogonal projections onto eigendirections.

### Dimension check

If \(q_i\in\mathbb{R}^{n\times1}\), then:

\[
q_iq_i^T\in\mathbb{R}^{n\times n}
\]

Hence each term \(\lambda_iq_iq_i^T\) has the same dimensions as \(A\), and the sum is well-defined.

### Projection matrices

For a unit vector \(q\), the matrix:

\[
P=qq^T
\]

is the orthogonal projection matrix onto the line spanned by \(q\). We have:

\[
P^T=P,\qquad P^2=P
\]

The property \(P^2=P\) reflects that projecting again onto the same space does not change the result.

## 11. Rayleigh quotient and eigenvalue bounds

For a real symmetric matrix \(A\), the Rayleigh quotient is defined for \(x\ne0\):

\[
\boxed{
R_A(x)=\frac{x^TAx}{x^Tx}
}
\]

If \(x\) is an eigenvector corresponding to eigenvalue \(\lambda\), then:

\[
R_A(x)=\frac{x^T(\lambda x)}{x^Tx}
=\lambda
\]

By the spectral theorem, every vector \(x\) can be expressed in an orthonormal eigenbasis:

\[
x=\sum_i c_iq_i
\]

Then:

\[
x^TAx=\sum_i\lambda_i c_i^2,\qquad
x^Tx=\sum_i c_i^2
\]

Hence:

\[
R_A(x)=
\frac{\sum_i\lambda_i c_i^2}{\sum_i c_i^2}
\]

This is a weighted average of the eigenvalues, with nonnegative weights. Therefore:

\[
\boxed{
\lambda_{\min}\le R_A(x)\le\lambda_{\max}
}
\]

for all \(x\ne0\).

The minimum and maximum values are attained at eigenvectors corresponding to the smallest and largest eigenvalues, respectively.

This result is used in optimization, stability analysis, and algorithms for finding extreme eigenvalues.

## 12. Quadratic forms

For a symmetric matrix \(A\), the expression:

\[
\boxed{q(x)=x^TAx}
\]

is called a **quadratic form**.

If:

\[
A=Q\Lambda Q^T
\]

and we set \(y=Q^Tx\), then:

\[
x^TAx
=x^TQ\Lambda Q^Tx
=y^T\Lambda y
\]

Because \(\Lambda\) is a diagonal matrix:

\[
\boxed{
q(x)=\sum_{i=1}^{n}\lambda_i y_i^2
}
\]

Thus, changing to the eigencoordinate system eliminates all cross-product terms \(y_iy_j\).

### Example

With:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

the quadratic form is:

\[
q(x)=2x_1^2+2x_1x_2+2x_2^2
\]

In the eigencoordinate system of the previous example, we have:

\[
q(x)=3y_1^2+y_2^2
\]

with:

\[
y=Q^Tx
\]

Both expressions describe the same function, but the second separates the contributions along two orthogonal directions.

## 13. Positive definite, positive semidefinite, and negative matrices

The spectral theorem helps classify symmetric matrices by the signs of their eigenvalues.

### Positive definite

A symmetric matrix \(A\) is called positive definite, denoted \(A\succ0\), if:

\[
x^TAx>0\quad\text{for all }x\ne0
\]

This is equivalent to all eigenvalues being positive:

\[
\boxed{\lambda_i>0\quad\forall i}
\]

### Positive semidefinite

A matrix \(A\) is positive semidefinite, denoted \(A\succeq0\), if:

\[
x^TAx\ge0\quad\text{for all }x
\]

Equivalently:

\[
\boxed{\lambda_i\ge0\quad\forall i}
\]

### Negative definite and negative semidefinite

Similarly:

- \(A\prec0\) if all eigenvalues are negative.
- \(A\preceq0\) if all eigenvalues are nonpositive.

If there are both positive and negative eigenvalues, the quadratic form takes both positive and negative values; the matrix is called indefinite.

### Classification table

| Type of symmetric matrix | Eigenvalue condition | Quadratic form condition |
|---|---|---|
| Positive definite | All \(\lambda_i>0\) | \(x^TAx>0\) for \(x\ne0\) |
| Positive semidefinite | All \(\lambda_i\ge0\) | \(x^TAx\ge0\) |
| Negative definite | All \(\lambda_i<0\) | \(x^TAx<0\) for \(x\ne0\) |
| Negative semidefinite | All \(\lambda_i\le0\) | \(x^TAx\le0\) |
| Indefinite | Eigenvalues of opposite signs | Quadratic form takes both positive and negative values |

A positive definite matrix has all nonzero eigenvalues and is therefore invertible. A positive semidefinite matrix can be singular if there is an eigenvalue equal to 0.

## 14. Classification examples using eigenvalues

Consider three symmetric matrices:

\[
A=
\begin{bmatrix}
2&0\\
0&5
\end{bmatrix},
\quad
B=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix},
\quad
C=
\begin{bmatrix}
2&0\\
0&-3
\end{bmatrix}
\]

- For \(A\), the eigenvalues are 2 and 5, both positive. Therefore \(A\) is positive definite.
- For \(B\), the eigenvalues are 1 and 0, both nonnegative. Therefore \(B\) is positive semidefinite but not positive definite.
- For \(C\), the eigenvalues are 2 and -3, of opposite signs. Therefore \(C\) is indefinite.

We can also check directly:

\[
x^TAx=2x_1^2+5x_2^2>0
\]

for all \(x\ne0\), while:

\[
x^TBx=x_1^2\ge0
\]

and:

\[
x^TCx=2x_1^2-3x_2^2
\]

can be positive or negative depending on the vector \(x\).

## 15. Covariance matrices and positive semidefiniteness

The covariance matrix is an important example of a symmetric positive semidefinite matrix.

For a random vector \(X\in\mathbb{R}^n\), the covariance matrix:

\[
\Sigma=E[(X-\mu)(X-\mu)^T]
\]

is symmetric because:

\[
\Sigma^T=\Sigma
\]

For every vector \(a\):

\[
\begin{aligned}
a^T\Sigma a
&=a^TE[(X-\mu)(X-\mu)^T]a\\
&=E[a^T(X-\mu)(X-\mu)^Ta]\\
&=E[((X-\mu)^Ta)^2]\\
&\ge0
\end{aligned}
\]

Therefore:

\[
\boxed{\Sigma\succeq0}
\]

All eigenvalues of a covariance matrix are nonnegative. A zero eigenvalue can appear if there is a linear combination of the variables with zero variance, for instance due to an exact linear relationship among attributes.

## 16. Application in PCA

Principal Component Analysis (PCA) finds the directions along which data varies the most.

Suppose the data has had its mean subtracted and the covariance matrix is \(\Sigma\). Because \(\Sigma\) is symmetric positive semidefinite, the spectral theorem gives:

\[
\Sigma=Q\Lambda Q^T
\]

The columns \(q_i\) of \(Q\) are the principal directions, while the eigenvalue \(\lambda_i\) gives the data variance along the corresponding direction.

If sorted:

\[
\lambda_1\ge\lambda_2\ge\cdots\ge\lambda_n\ge0
\]

then the first principal component is the direction with the largest variance. Keeping the first \(k\) eigenvectors helps represent the data in a \(k\)-dimensional subspace.

The proportion of variance explained by the first \(k\) components is:

\[
\boxed{
\frac{\lambda_1+\cdots+\lambda_k}
{\lambda_1+\cdots+\lambda_n}
}
\]

PCA uses orthogonality to construct linearly uncorrelated coordinate axes in data processed under appropriate assumptions.

## 17. Application to undirected graphs

The adjacency matrix of an unweighted undirected graph is a symmetric matrix:

\[
A_{ij}=A_{ji}
\]

because an edge connecting vertex \(i\) and \(j\) also connects vertex \(j\) and \(i\).

The spectrum of the adjacency matrix contains information about graph structure, such as the number of connected components, expansion properties, and substructures under specific conditions.

Another important matrix is the **graph Laplacian**:

\[
L=D-A
\]

Where \(D\) is the diagonal matrix containing the degree of each vertex, and \(A\) is the adjacency matrix. For an undirected graph, \(L\) is symmetric and positive semidefinite.

For a vector \(x\) assigning a value to each vertex:

\[
\boxed{
x^TLx=\sum_{\{i,j\}\in E}(x_i-x_j)^2
}
\]

for an unweighted undirected graph. This expression is nonnegative, so all eigenvalues of \(L\) are nonnegative.

The number of zero eigenvalues of the Laplacian equals the number of connected components of the graph. This is an example showing how eigenvalues can reflect the combinatorial structure of a network.

## 18. Computing powers and functions of symmetric matrices

If:

\[
A=Q\Lambda Q^T
\]

then for a nonnegative integer \(k\):

\[
\boxed{A^k=Q\Lambda^kQ^T}
\]

because \(Q^TQ=I\). The matrix \(\Lambda^k\) remains a diagonal matrix, with entries \(\lambda_i^k\).

If all eigenvalues are positive, we can define the symmetric matrix square root:

\[
A^{1/2}=Q\Lambda^{1/2}Q^T
\]

with:

\[
\Lambda^{1/2}
=\operatorname{diag}(\sqrt{\lambda_1},\ldots,\sqrt{\lambda_n})
\]

Similarly, for a suitable function \(f\), we can define:

\[
f(A)=Qf(\Lambda)Q^T
\]

where:

\[
f(\Lambda)=
\operatorname{diag}(f(\lambda_1),\ldots,f(\lambda_n))
\]

For example, if \(A\) is positive definite, one can define the real symmetric matrix logarithm:

\[
\log(A)=Q\operatorname{diag}(\log\lambda_i)Q^T
\]

These operations are used in statistics, signal processing, optimization, and scientific computing.

## 19. Uniqueness and choice of eigenvectors

The spectral decomposition \(A=Q\Lambda Q^T\) is not always unique in individual eigenvectors.

- If all eigenvalues are distinct, each eigenspace is one-dimensional; a unit eigenvector can still change sign.
- If there are repeated eigenvalues, we can choose different orthonormal bases inside that eigenspace.
- The ordering of the columns of \(Q\) can be changed if the ordering of the corresponding entries in \(\Lambda\) is changed simultaneously.

Although \(Q\) may not be unique, the eigenvalues and their multiplicities are invariants of the matrix. The eigenspaces are also uniquely determined by the matrix, even though the orthonormal basis inside each eigenspace may vary.

In PCA, if two consecutive eigenvalues are equal, the principal component directions inside the corresponding eigenspace do not have a unique choice. The subspace they span is the stable object.

## 20. Symmetric matrices vs. diagonalizable matrices

Not every diagonalizable matrix is symmetric. For example:

\[
B=
\begin{bmatrix}
1&0\\
0&2
\end{bmatrix}
\]

is symmetric, whereas:

\[
C=
\begin{bmatrix}
1&1\\
0&2
\end{bmatrix}
\]

is not symmetric even though it has two distinct eigenvalues and is diagonalizable.

The special feature of real symmetric matrices is that they can be diagonalized by an **orthogonal matrix**. For a general matrix, if diagonalizable, it usually takes the form:

\[
A=PDP^{-1}
\]

but \(P\) is not necessarily orthogonal, eigenvalues can be complex, and eigenvectors are not necessarily orthogonal.

Therefore, the spectral theorem is a stronger result than merely knowing that a matrix is diagonalizable.

## 21. Numerical computation and practical notes

In numerical computing, eigenvalues of real symmetric matrices are usually computed by specialized algorithms that exploit symmetry, such as the symmetric QR method or Jacobi rotations for suitable problems.

Some practical notes:

- The input matrix may be symmetric only up to rounding errors. One can check the deviation \(\|A-A^T\|\) before using symmetric algorithms.
- If the theoretical data is symmetric but small errors appear, a common preprocessing step is \((A+A^T)/2\). This should only be done when the discrepancy is regarded as numerical noise, not real information.
- Numerical eigenvectors are usually only approximately orthogonal within tolerance.
- For closely spaced eigenvalues, individual eigenvectors can be sensitive to noise; the eigensubspace may be more stable.
- When checking results, evaluate the residual:
  
  \[
  \|AQ-Q\Lambda\|
  \]
  
  and orthogonality deviation:
  
  \[
  \|Q^TQ-I\|
  \]

Small values for both quantities indicate that the diagonalization result nearly satisfies the theoretical relations, according to the chosen norm and tolerance.

## 22. Procedure for solving symmetric matrix problems

When given a problem on symmetric matrices and the spectral theorem, you can follow this procedure:

1. **Check dimensions:** the matrix must be square.
2. **Check symmetry:** verify \(A^T=A\).
3. **Form the characteristic equation:** solve \(\det(A-\lambda I)=0\).
4. **Find the eigenspaces:** solve \((A-\lambda I)v=0\) for each eigenvalue.
5. **Normalize eigenvectors:** divide each vector by its Euclidean length.
6. **Check orthogonality:** eigenvectors of distinct eigenvalues must be orthogonal; for repeated eigenvalues, orthonormalize a basis in the eigenspace.
7. **Form \(Q,\Lambda\):** place the orthonormal eigenvectors as columns of \(Q\), and the corresponding eigenvalues on the diagonal of \(\Lambda\).
8. **Verify decomposition:** confirm \(Q^TQ=I\) and \(A=Q\Lambda Q^T\).
9. **Interpret:** use the signs and magnitudes of eigenvalues to analyze quadratic forms or applications.
10. **If computed by machine:** check residuals and orthogonality deviation rather than blindly trusting the output.

## 23. Common mistakes

- **Assuming every square matrix is symmetric:** one must check \(A^T=A\).
- **Confusing eigenvectors with the zero vector:** an eigenvector must be nonzero.
- **Forgetting to solve the characteristic equation:** eigenvalues must satisfy \(\det(A-\lambda I)=0\).
- **Assuming eigenvalues of every matrix are real:** this is guaranteed for real symmetric matrices, not for general matrices.
- **Assuming all eigenvectors are always orthogonal:** orthogonality is automatically guaranteed for distinct eigenvalues of a symmetric matrix; within the same repeated eigenspace, one must choose an orthonormal basis.
- **Not normalizing eigenvectors:** to form an orthogonal matrix \(Q\), the columns must have length 1.
- **Confusing \(Q^{-1}\) with \(Q^T\) for every matrix:** only for orthogonal matrices is \(Q^{-1}=Q^T\).
- **Reversing the decomposition order:** the correct form is \(A=Q\Lambda Q^T\), with columns of \(Q\) matching the order of eigenvalues in \(\Lambda\).
- **Confusing algebraic and geometric multiplicity for general matrices:** they are equal for real symmetric matrices, but not necessarily equal for all matrices.
- **Assuming \(R_A(x)\) can exceed the smallest or largest eigenvalue:** for a symmetric matrix, the Rayleigh quotient lies between the two extreme eigenvalues.
- **Inferring positive definiteness from positive diagonal entries alone:** positive diagonal entries alone are insufficient; one must examine eigenvalues or an appropriate equivalent criterion.
- **Treating a covariance matrix as always positive definite:** it is always positive semidefinite, but can be singular.
- **Ignoring numerical errors:** computational results should be checked using residuals and orthogonality.

## 24. Self-check

**Exercise 1.** What condition defines a real square matrix \(A\) as symmetric?

\[
A^T=A
\]

Equivalently \(a_{ij}=a_{ji}\) for every pair of indices.

**Exercise 2.** If \(A\) is real symmetric, can the eigenvalues of \(A\) be complex numbers?

No. The spectral theorem guarantees that all eigenvalues of a real symmetric matrix are real numbers.

**Exercise 3.** What is the relationship between two eigenvectors of a symmetric matrix corresponding to two distinct eigenvalues?

They are orthogonal:

\[
v^Tw=0
\]

**Exercise 4.** State the spectral theorem for real symmetric matrices.

There exist an orthogonal matrix \(Q\) and a real diagonal matrix \(\Lambda\) such that:

\[
A=Q\Lambda Q^T
\]

**Exercise 5.** Given:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}
\]

What are the eigenvalues?

\[
\det(A-\lambda I)
=(2-\lambda)^2-1
=(\lambda-1)(\lambda-3)
\]

So the eigenvalues are 1 and 3.

**Exercise 6.** A symmetric matrix has eigenvalues \(2,0,5\). What type of matrix is it?

All eigenvalues are nonnegative and one eigenvalue equals 0, so the matrix is positive semidefinite but not positive definite.

**Exercise 7.** Can a covariance matrix have negative eigenvalues in exact arithmetic?

No. A covariance matrix is positive semidefinite so all eigenvalues are nonnegative. Small negative eigenvalues in practical computation may be numerical errors or a sign of issues in the data/implementation.

**Exercise 8.** Why is the spectral decomposition useful in PCA?

The eigenvectors of the covariance matrix give orthogonal principal directions; the eigenvalues give the variance along each direction. We can keep directions with large eigenvalues to reduce dimensionality while retaining most of the variance.

Real symmetric matrices have a special structure: all eigenvalues are real, eigenspaces corresponding to distinct eigenvalues are orthogonal, and an orthonormal basis of eigenvectors exists. The spectral theorem represents the matrix as \(A=Q\Lambda Q^T\), turning the transformation into independent scalings along orthogonal directions. From this decomposition, we can analyze quadratic forms, definiteness, covariance matrices, and graph spectra; at the same time, we must check the symmetry assumption and numerical errors when applying it to real data.