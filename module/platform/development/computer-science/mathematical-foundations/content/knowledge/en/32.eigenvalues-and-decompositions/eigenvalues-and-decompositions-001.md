# Eigenvalues, eigenvectors, and characteristic equations

## 1. The idea of eigenvalues and eigenvectors

A square matrix represents a linear transformation. Usually, the transformation changes both the length and the direction of a vector. However, there are vectors that, after the transformation, still lie on the same line through the origin; they are only stretched, shrunk, or reversed. Those vectors are **eigenvectors**, and the corresponding scaling factors are **eigenvalues**.

Given a square matrix \(A\in\mathbb F^{n\times n}\), where \(\mathbb F\) is usually \(\mathbb R\) or \(\mathbb C\). A scalar \(\lambda\in\mathbb F\) is called an **eigenvalue** of \(A\) if there exists a vector \(v\ne0\) such that

\[
\boxed{Av=\lambda v.}
\]

A nonzero vector \(v\) satisfying the above equation is called an **eigenvector corresponding to the eigenvalue \(\lambda\)**.

The condition \(v\ne0\) is very important. The zero vector always satisfies \(A0=\lambda0\) for every \(\lambda\), so if the zero vector were not excluded, every number would appear to be an eigenvalue.

If \(\lambda>0\) in the real case, the transformation preserves the direction of the eigenvector and multiplies its length by \(\lambda\). If \(\lambda<0\), the vector reverses direction and is scaled by \(|\lambda|\). If \(\lambda=0\), the eigenvector is mapped to the zero vector.

## 2. The eigenvalue equation

From the definition,

\[
Av=\lambda v.
\]

Move terms to one side and factor \(\lambda\) using the identity matrix:

\[
Av-\lambda v=0
\quad\Longleftrightarrow\quad
(A-\lambda I)v=0.
\]

This is a homogeneous system of linear equations in the vector \(v\). For a nonzero solution to exist, the coefficient matrix \(A-\lambda I\) must be singular. For a square matrix, this is equivalent to its determinant being 0:

\[
\boxed{\det(A-\lambda I)=0.}
\]

This equation is called the **characteristic equation** of the matrix. We can also define the characteristic polynomial by the convention

\[
\boxed{p_A(\lambda)=\det(\lambda I-A).}
\]

The two expressions \(\det(A-\lambda I)\) and \(\det(\lambda I-A)\) differ only by a factor of \((-1)^n\), so they have the same roots. The roots of the characteristic polynomial are precisely the eigenvalues of \(A\) over the field under consideration.

An \(n\times n\) matrix has a characteristic polynomial of degree \(n\). Over the complex numbers, this polynomial has exactly \(n\) roots counting multiplicity. Over the real numbers, some roots may be complex; in that case they are not real eigenvalues, though they are still eigenvalues when viewing the matrix as a transformation over a complex space.

## 3. How to find eigenvalues and eigenvectors

For a square matrix \(A\), the basic procedure consists of two stages.

**Stage 1: Find the eigenvalues**

1. Form the matrix \(\lambda I-A\).
2. Compute the characteristic polynomial \(p_A(\lambda)=\det(\lambda I-A)\).
3. Solve the equation \(p_A(\lambda)=0\).
4. The roots found are the eigenvalues.

**Stage 2: Find the eigenvectors**

For each eigenvalue \(\lambda\):

1. Form the matrix \(A-\lambda I\).
2. Solve the homogeneous system
   \[
   (A-\lambda I)v=0.
   \]
3. Find the nonzero solution space.
4. Every nonzero vector in the solution space is an eigenvector corresponding to \(\lambda\).

The solution set of this system, including the zero vector, is called the **eigenspace** corresponding to \(\lambda\):

\[
\boxed{E_\lambda=\ker(A-\lambda I).}
\]

The eigenspace is a subspace. It always contains the zero vector, but when naming a specific vector as an eigenvector, one must choose a nonzero vector.

## 4. Complete example with a \(2\times2\) matrix

Consider the matrix

\[
A=
\begin{bmatrix}
4&1\\
2&3
\end{bmatrix}.
\]

### 4.1. Find the eigenvalues

We have

\[
\lambda I-A=
\begin{bmatrix}
\lambda-4&-1\\
-2&\lambda-3
\end{bmatrix}.
\]

Characteristic polynomial:

\[
\begin{aligned}
p_A(\lambda)
&=\det(\lambda I-A)\\
&=(\lambda-4)(\lambda-3)-2\\
&=\lambda^2-7\lambda+10\\
&=(\lambda-5)(\lambda-2).
\end{aligned}
\]

The characteristic equation has two roots:

\[
\boxed{\lambda_1=5,\qquad\lambda_2=2.}
\]

These are the two eigenvalues of \(A\).

### 4.2. Find eigenvectors corresponding to \(\lambda_1=5\)

Solve

\[
(A-5I)v=0.
\]

We have

\[
A-5I=
\begin{bmatrix}
-1&1\\
2&-2
\end{bmatrix}.
\]

Let \(v=(x,y)^T\); the system of equations becomes

\[
-x+y=0,\qquad 2x-2y=0.
\]

Hence \(y=x\). Choosing \(x=1\), we get an eigenvector:

\[
v_1=
\begin{bmatrix}
1\\1
\end{bmatrix}.
\]

Every eigenvector corresponding to the eigenvalue 5 has the form \(t(1,1)^T\), with \(t\ne0\). The eigenspace is

\[
E_5=\operatorname{span}
\left\{
\begin{bmatrix}1\\1\end{bmatrix}
\right\}.
\]

Direct check:

\[
A
\begin{bmatrix}1\\1\end{bmatrix}
=
\begin{bmatrix}5\\5\end{bmatrix}
=5
\begin{bmatrix}1\\1\end{bmatrix}.
\]

### 4.3. Find eigenvectors corresponding to \(\lambda_2=2\)

Solve

\[
(A-2I)v=0.
\]

We have

\[
A-2I=
\begin{bmatrix}
2&1\\
2&1
\end{bmatrix}.
\]

The system of equations is

\[
2x+y=0.
\]

Choosing \(x=1\) gives \(y=-2\). An eigenvector is

\[
v_2=
\begin{bmatrix}
1\\-2
\end{bmatrix}.
\]

Eigenspace:

\[
E_2=\operatorname{span}
\left\{
\begin{bmatrix}1\\-2\end{bmatrix}
\right\}.
\]

Check:

\[
A
\begin{bmatrix}1\\-2\end{bmatrix}
=
\begin{bmatrix}2\\-4\end{bmatrix}
=2
\begin{bmatrix}1\\-2\end{bmatrix}.
\]

Thus, the two eigenvalues are 5 and 2, with eigendirections \((1,1)^T\) and \((1,-2)^T\), respectively.

## 5. Characteristic formula for a \(2\times2\) matrix

With

\[
A=
\begin{bmatrix}
a&b\\
c&d
\end{bmatrix},
\]

we have

\[
\begin{aligned}
p_A(\lambda)
&=\det
\begin{bmatrix}
\lambda-a&-b\\
-c&\lambda-d
\end{bmatrix}\\
&=(\lambda-a)(\lambda-d)-bc\\
&=\lambda^2-(a+d)\lambda+(ad-bc).
\end{aligned}
\]

Therefore,

\[
\boxed{
p_A(\lambda)
=\lambda^2-\operatorname{tr}(A)\lambda+\det(A),
}
\]

where \(\operatorname{tr}(A)=a+d\) is the trace of the matrix.

If the discriminant

\[
\Delta=(a+d)^2-4(ad-bc)
\]

is nonnegative, the two real eigenvalues (possibly repeated) are

\[
\boxed{
\lambda_{1,2}
=\frac{a+d\pm\sqrt{\Delta}}{2}.
}
\]

If \(\Delta<0\), the real matrix has two complex conjugate eigenvalues. This formula allows quick computation of eigenvalues for \(2\times2\) matrices, whereas for larger matrices we need to solve higher-degree characteristic polynomials or use numerical algorithms.

## 6. Zero eigenvalue and invertibility

The number \(\lambda=0\) is an eigenvalue of \(A\) if and only if

\[
\det(A-0I)=\det(A)=0.
\]

Therefore,

\[
\boxed{
0\text{ is an eigenvalue of }A
\iff A\text{ is singular}
\iff A\text{ is not invertible}.
}
\]

Direct explanation: if \(Av=0\) with \(v\ne0\), the linear map defined by \(A\) sends a nonzero vector to the zero vector, so it cannot be one-to-one. Conversely, if \(A\) is singular, the system \(Av=0\) has a nonzero solution, and that solution is an eigenvector corresponding to the eigenvalue 0.

Therefore, an invertible square matrix has no eigenvalue equal to 0. If a matrix has 0 as an eigenvalue, its inverse cannot exist.

## 7. Algebraic multiplicity and geometric multiplicity

An eigenvalue may appear multiple times in the characteristic polynomial. We distinguish two types of multiplicity.

- **Algebraic multiplicity** of \(\lambda\) is the number of times the factor \((t-\lambda)\) appears in the characteristic polynomial \(p_A(t)\).
- **Geometric multiplicity** of \(\lambda\) is the dimension of the eigenspace \(E_\lambda=\ker(A-\lambda I)\).

For each eigenvalue,

\[
\boxed{
1\le
\dim E_\lambda
\le
\text{algebraic multiplicity of }\lambda.
}
\]

The geometric multiplicity cannot be 0 because an eigenvalue is defined as a value for which \((A-\lambda I)v=0\) has a nonzero solution. That the geometric multiplicity does not exceed the algebraic multiplicity is a fundamental result of linear algebra.

### 7.1. Example: repeated eigenvalue with only one eigendirection

Consider

\[
A=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_A(\lambda)
=\det
\begin{bmatrix}
\lambda-1&-1\\
0&\lambda-1
\end{bmatrix}
=(\lambda-1)^2.
\]

The only eigenvalue is \(\lambda=1\), with algebraic multiplicity 2.

Find the eigenvectors:

\[
A-I=
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix}.
\]

The system \((A-I)v=0\) requires \(y=0\), while \(x\) is arbitrary. Therefore,

\[
E_1=\operatorname{span}
\left\{
\begin{bmatrix}1\\0\end{bmatrix}
\right\},
\]

so the geometric multiplicity is 1.

A repeated eigenvalue does not guarantee enough linearly independent eigenvectors.

### 7.2. Example: the identity matrix

For the identity matrix \(I_2\),

\[
p_{I_2}(\lambda)=(\lambda-1)^2.
\]

The eigenvalue 1 has algebraic multiplicity 2. On the other hand,

\[
(I_2-I_2)v=0
\]

holds for all \(v\in\mathbb R^2\), so the eigenspace is all of \(\mathbb R^2\), which has dimension 2. The geometric multiplicity is also 2.

The two examples show that the same characteristic polynomial can accompany different eigenspace structures.

## 8. Useful properties of eigenvalues

For an \(n\times n\) square matrix \(A\), the eigenvalues counted with algebraic multiplicity satisfy several important relations.

### 8.1. Sum of eigenvalues equals the trace

If eigenvalues are considered over the complex numbers and counted with algebraic multiplicity, we have

\[
\boxed{
\sum_{i=1}^{n}\lambda_i=\operatorname{tr}(A).
}
\]

This is a consequence of the fact that the coefficient of \(\lambda^{n-1}\) in the characteristic polynomial is \(-\operatorname{tr}(A)\).

### 8.2. Product of eigenvalues equals the determinant

Similarly,

\[
\boxed{
\prod_{i=1}^{n}\lambda_i=\det(A).
}
\]

Consequently, if at least one eigenvalue equals 0, then the determinant equals 0, which matches the invertibility criterion in the previous section.

### 8.3. Triangular and diagonal matrices

If \(A\) is upper triangular, lower triangular, or diagonal, the characteristic polynomial is the product of the factors corresponding to the main diagonal entries:

\[
p_A(\lambda)=\prod_{i=1}^{n}(\lambda-a_{ii}).
\]

Therefore, the eigenvalues are precisely the entries on the main diagonal, counted with repetition.

Example:

\[
A=
\begin{bmatrix}
2&1&0\\
0&-1&3\\
0&0&4
\end{bmatrix}
\]

has eigenvalues \(2,-1,4\).

### 8.4. Eigenvectors corresponding to distinct eigenvalues are linearly independent

If \(v_1,\ldots,v_k\) are eigenvectors corresponding to pairwise distinct eigenvalues \(\lambda_1,\ldots,\lambda_k\), then the vectors \(v_1,\ldots,v_k\) are linearly independent.

This result explains why a matrix with \(n\) distinct eigenvalues has \(n\) linearly independent eigenvectors, and why that is important when examining matrix diagonalizability.

## 9. Real matrices can have complex eigenvalues

Not every matrix with real entries has real eigenvalues.

Consider the 90-degree rotation matrix:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_R(\lambda)
=\det
\begin{bmatrix}
\lambda&1\\
-1&\lambda
\end{bmatrix}
=\lambda^2+1.
\]

The roots are

\[
\lambda_1=i,\qquad\lambda_2=-i.
\]

Because the equation \(\lambda^2+1=0\) has no real solutions, this matrix has no real eigenvalues. Geometrically in the real plane, a 90-degree rotation leaves no real line through the origin invariant.

When extending the space from \(\mathbb R^2\) to \(\mathbb C^2\), the eigenvalues \(i,-i\) and corresponding eigenvectors exist. This is very important when studying non-symmetric real matrices or dynamical systems with oscillations.

## 10. Real symmetric matrices

A particularly useful result is the **spectral theorem**: every real symmetric matrix has real eigenvalues and can be diagonalized by an orthogonal matrix.

If \(A=A^T\), there exist an orthogonal matrix \(Q\) and a diagonal matrix \(D\) such that

\[
\boxed{A=QDQ^T.}
\]

The columns of \(Q\) form an orthonormal basis of eigenvectors of \(A\); the diagonal entries of \(D\) are the corresponding eigenvalues.

This result is stronger than merely knowing the eigenvalues. It allows representing the transformation in a coordinate system consisting of mutually orthogonal eigendirections.

Example:

\[
A=
\begin{bmatrix}
2&0\\
0&5
\end{bmatrix}
\]

is already a diagonal matrix. The two standard basis vectors are eigenvectors, with eigenvalues 2 and 5, respectively.

## 11. Geometric meaning and applications in computer science

If \(Av=\lambda v\), the line spanned by \(v\) is kept invariant by the transformation \(A\). Vectors on that line only change by a scalar factor.

Eigenvalues help identify the directions on which the transformation acts most simply:

- \(|\lambda|>1\): the component along the eigendirection is amplified when applying the transformation.
- \(0<|\lambda|<1\): the component along the eigendirection is shrunk.
- \(\lambda=1\): the component along the eigendirection is preserved.
- \(\lambda=-1\): the component reverses direction while keeping its length.
- \(\lambda=0\): the component along the eigendirection is annihilated.

In a discrete linear system

\[
x_{k+1}=Ax_k,
\]

we have \(x_k=A^kx_0\). If \(A\) is diagonalizable, expressing \(x_0\) in terms of the eigenvectors helps us understand how each component evolves according to powers \(\lambda_i^k\). When all eigenvalues have modulus less than 1, \(A^k\) approaches the zero matrix; the system approaches the zero state for every initial state.

Some applications:

- **Stability analysis:** eigenvalues help assess whether a linear system amplifies or dampens perturbations.
- **Graphics and geometric transformations:** eigenvalues describe special directions under scaling or linear transformations.
- **Data analysis:** eigenvalues of the covariance matrix indicate the directions of largest variance in principal component analysis (PCA).
- **Graphs and networks:** eigenvalues of the adjacency matrix or Laplacian matrix provide information about structure, connectivity, and spectral properties of the network.

In PCA, the eigenvectors of the covariance matrix define the principal component axes; the corresponding eigenvalues represent the variance along each axis. Because a covariance matrix is symmetric and positive semidefinite, its eigenvalues are nonnegative real numbers.

## 12. Common mistakes when computing eigenvalues

- **Using a non-square matrix:** eigenvalues and eigenvectors as defined by \(Av=\lambda v\) apply to square matrices.
- **Forgetting the nonzero eigenvector condition:** the solution \(v=0\) is not considered an eigenvector.
- **Sign errors when forming the determinant:** choosing either \(\det(\lambda I-A)\) or \(\det(A-\lambda I)\) is valid, but one must use it consistently.
- **Solving only the characteristic equation:** finding eigenvalues is not enough; one must solve \((A-\lambda I)v=0\) to find eigenvectors.
- **Confusing eigenvalues with eigenvectors:** an eigenvalue is a scalar; an eigenvector is a nonzero vector.
- **Assuming a repeated eigenvalue always has multiple independent eigenvectors:** algebraic multiplicity can be greater than geometric multiplicity.
- **Assuming all eigenvalues of a real matrix are real:** a non-symmetric real matrix can have complex eigenvalues.
- **Confusing the eigenspace with the set of eigenvectors:** the eigenspace contains the zero vector as well, whereas an eigenvector must be nonzero.

## 13. Procedure for solving an eigenvalue problem

When given a specific matrix, you can present the solution following this template:

1. State the matrix \(A\) and its size \(n\times n\).
2. Form \(p_A(\lambda)=\det(\lambda I-A)\).
3. Expand and factor the characteristic polynomial.
4. List the eigenvalues, including multiplicities if any.
5. For each eigenvalue \(\lambda\), solve \((A-\lambda I)v=0\).
6. Write the eigenspace in terms of a basis or span.
7. Verify an eigenvector by direct multiplication \(Av=\lambda v\).
8. If needed, determine the algebraic multiplicity, geometric multiplicity, or check the number of independent eigenvectors.

When computing with software, eigenvalues of large matrices are usually found by numerical algorithms. Rounding errors may prevent closely spaced values from being displayed identically; one should distinguish exact repeated eigenvalues from eigenvalues that are merely numerically close.

## 14. Self-check exercises

**Exercise 1.** Given

\[
A=
\begin{bmatrix}
3&0\\
0&-2
\end{bmatrix}.
\]

Find the eigenvalues and one corresponding eigenvector for each eigenvalue.

**Exercise 2.** Given

\[
B=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}.
\]

Form the characteristic polynomial, find the eigenvalues, and find the eigenspaces.

**Exercise 3.** A square matrix has an eigenvalue equal to 0. What can be concluded about the determinant and invertibility of the matrix?

**Exercise 4.** What eigenvalue does the matrix

\[
C=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix}
\]

have? What are the algebraic multiplicity and geometric multiplicity of that eigenvalue?

**Exercise 5.** Given the rotation matrix

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Find the characteristic polynomial and explain why \(R\) has no real eigenvalues.

**Exercise 6.** State the relationship between the sum of eigenvalues, the product of eigenvalues, the trace, and the determinant of a square matrix. Under what convention are the eigenvalues counted?

**Check answers:**

- Exercise 1:

\[
p_A(\lambda)=(\lambda-3)(\lambda+2).
\]

The eigenvalues are \(3\) and \(-2\). For \(\lambda=3\), we can choose \(v_1=(1,0)^T\); for \(\lambda=-2\), we can choose \(v_2=(0,1)^T\).

- Exercise 2:

\[
\begin{aligned}
p_B(\lambda)
&=\det
\begin{bmatrix}
\lambda-2&-1\\
-1&\lambda-2
\end{bmatrix}\\
&=(\lambda-2)^2-1\\
&=(\lambda-3)(\lambda-1).
\end{aligned}
\]

The eigenvalues are 3 and 1. For \(\lambda=3\), the system gives \(x=y\), so \(E_3=\operatorname{span}\{(1,1)^T\}\). For \(\lambda=1\), the system gives \(x=-y\), so \(E_1=\operatorname{span}\{(1,-1)^T\}\).

- Exercise 3: \(\det(A)=0\), so the matrix is singular and not invertible.

- Exercise 4: The characteristic polynomial is \((\lambda-1)^2\), so the eigenvalue 1 has algebraic multiplicity 2. The system \((C-I)v=0\) requires \(y=0\), hence the eigenspace has basis \((1,0)^T\) and geometric multiplicity 1.

- Exercise 5:

\[
p_R(\lambda)=\lambda^2+1.
\]

The roots are \(i,-i\), which are not real numbers. Since the characteristic equation has no real roots, the matrix has no real eigenvalues.

- Exercise 6: When eigenvalues are counted over the complex numbers with algebraic multiplicity, the sum of the eigenvalues equals \(\operatorname{tr}(A)\), and the product of the eigenvalues equals \(\det(A)\).

Eigenvalues are the scaling factors associated with the special directions whose spanned lines are preserved by a linear transformation. The characteristic equation helps find the eigenvalues; the homogeneous system \((A-\lambda I)v=0\) gives the eigenvectors. Distinguishing eigenvalues, eigenvectors, eigenspaces, and the two types of multiplicity provides the foundation for studying diagonalization and matrix decompositions.
