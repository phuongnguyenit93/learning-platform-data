# Eigenspaces and algebraic vs. geometric multiplicity

In **Computer Science Mathematical Foundations**, eigenvalues and eigenvectors help identify one-dimensional lines kept invariant by a linear transformation: the image of an eigenvector is always a scalar multiple of itself. When an eigenvalue is repeated, we need to know how many independent directions belong to that eigenvalue. The concept of an **eigenspace** and the two types of **eigenvalue multiplicity** answer this question.

The eigenspace collects all eigenvectors corresponding to the same eigenvalue, together with the zero vector. The **algebraic multiplicity** counts how many times the eigenvalue appears as a root of the characteristic polynomial; the **geometric multiplicity** is the dimension of the eigenspace. The two multiplicities are closely related, but not necessarily equal.

This lesson defines these concepts, proves the relationship between the two multiplicities, illustrates them with matrices having repeated eigenvalues, and then explains how they determine the diagonalizability of a matrix.

## 1. Review of eigenvalues and eigenvectors

Let \(V\) be a finite-dimensional vector space over a field \(\mathbb F\), and let \(T:V\to V\) be a linear transformation. A scalar \(\lambda\in\mathbb F\) is called an **eigenvalue** of \(T\) if there exists a vector \(v\ne0\) such that:

\[
T(v)=\lambda v.
\]

A vector \(v\ne0\) satisfying the above equation is called an **eigenvector** corresponding to \(\lambda\).

If \(T\) is represented by a square matrix \(A\), the equation becomes:

\[
Av=\lambda v
\]

or:

\[
(A-\lambda I)v=0.
\]

Since \(v\ne0\), the homogeneous system must have a nonzero solution. Therefore:

\[
\det(A-\lambda I)=0.
\]

We usually define the characteristic polynomial:

\[
p_A(t)=\det(tI-A).
\]

The roots of the characteristic polynomial are the eigenvalues of \(A\), in the field under consideration or in an extension field where the polynomial splits.

## 2. Eigenspaces

For an eigenvalue \(\lambda\), the **eigenspace** of \(T\) corresponding to \(\lambda\) is the set:

\[
\boxed{
E_\lambda=\{v\in V\mid T(v)=\lambda v\}
}.
\]

From the equation \(T(v)=\lambda v\), we write:

\[
(T-\lambda I)v=0.
\]

Therefore:

\[
\boxed{E_\lambda=\ker(T-\lambda I)}.
\]

If \(T\) is represented by a matrix \(A\), we have:

\[
\boxed{E_\lambda=\ker(A-\lambda I)}.
\]

In other words, to find the eigenspace, we solve the homogeneous linear system:

\[
(A-\lambda I)v=0
\]

and take the entire solution set.

The eigenspace contains the zero vector, because \(T(0)=0=\lambda0\). However, the zero vector is **not an eigenvector** by definition; an eigenvector must be nonzero. This distinction is very important: the eigenspace is a subspace, whereas the set of eigenvectors without the zero vector is not a subspace.

## 3. Why is an eigenspace a subspace?

We prove that \(E_\lambda\) is a subspace of \(V\).

**Contains the zero vector:**

\[
T(0)=0=\lambda0,
\]

so \(0\in E_\lambda\).

**Closed under addition:**

If \(u,v\in E_\lambda\), then:

\[
T(u)=\lambda u,\qquad T(v)=\lambda v.
\]

Because \(T\) is linear:

\[
T(u+v)=T(u)+T(v)
=\lambda u+\lambda v
=\lambda(u+v).
\]

Thus \(u+v\in E_\lambda\).

**Closed under scalar multiplication:**

For \(a\in\mathbb F\) and \(u\in E_\lambda\):

\[
T(au)=aT(u)=a\lambda u=\lambda(au).
\]

Thus \(au\in E_\lambda\).

Therefore \(E_\lambda\) is a subspace. On the eigenspace, the transformation \(T\) acts simply as multiplication of every vector by the same scalar \(\lambda\).

## 4. Algebraic multiplicity

The **algebraic multiplicity** of an eigenvalue \(\lambda\), denoted \(m_a(\lambda)\), is the exponent of the factor \((t-\lambda)\) in the factorization of the characteristic polynomial:

\[
p_A(t)=(t-\lambda)^{m_a(\lambda)}q(t),
\]

where \(q(\lambda)\ne0\).

For example, if:

\[
p_A(t)=(t-2)^3(t+1)^2,
\]

then the eigenvalue \(2\) has algebraic multiplicity 3, and the eigenvalue \(-1\) has algebraic multiplicity 2.

The algebraic multiplicity tells us how many times the eigenvalue appears repeatedly in the characteristic polynomial. It is determined from the polynomial, not by counting eigenvectors.

For an \(n\times n\) matrix over \(\mathbb C\), the characteristic polynomial has degree \(n\) and factors into linear factors. The sum of the algebraic multiplicities of all eigenvalues, counting repetitions, equals \(n\).

## 5. Geometric multiplicity

The **geometric multiplicity** of an eigenvalue \(\lambda\), denoted \(m_g(\lambda)\), is the dimension of the eigenspace:

\[
\boxed{
m_g(\lambda)=\dim E_\lambda
=\dim\ker(A-\lambda I)
}.
\]

We can find the geometric multiplicity by solving the system:

\[
(A-\lambda I)v=0
\]

and counting the number of free variables, or by using the matrix rank:

\[
\boxed{
m_g(\lambda)=n-\operatorname{rank}(A-\lambda I)
}
\]

where \(A\) is an \(n\times n\) matrix.

The geometric multiplicity measures the number of independent directions of eigenvectors corresponding to that eigenvalue. The number of nonzero vectors in an eigenspace depends on the scalar field (for instance, a finite field has only finitely many elements); the geometric multiplicity is always defined as the dimension of the eigenspace.

## 6. Relationship between algebraic and geometric multiplicity

For every eigenvalue \(\lambda\) of a finite-dimensional square matrix:

\[
\boxed{
1\leq m_g(\lambda)\leq m_a(\lambda)
}.
\]

The first inequality holds because an eigenvalue has at least one nonzero eigenvector, so the eigenspace has dimension at least 1.

The second inequality states that the number of independent eigendirections cannot exceed the number of times the eigenvalue appears in the characteristic polynomial.

### Proof idea for \(m_g(\lambda)\leq m_a(\lambda)\)

Let \(g=m_g(\lambda)\). Choose a basis of the eigenspace:

\[
v_1,\ldots,v_g.
\]

We have:

\[
T(v_i)=\lambda v_i
\quad\text{for }i=1,\ldots,g.
\]

Extend these vectors to a basis of all of \(V\):

\[
v_1,\ldots,v_g,w_{g+1},\ldots,w_n.
\]

In the new basis, the matrix of \(T\) has block form:

\[
[T]=
\begin{bmatrix}
\lambda I_g & B\\
0 & C
\end{bmatrix}.
\]

The bottom-left block is 0 because the image of each \(v_i\) is only \(\lambda v_i\), with no components along the vectors \(w_j\).

Hence the characteristic polynomial factors as:

\[
\begin{aligned}
p_T(t)
&=\det(tI-[T])\\
&=\det((t-\lambda)I_g)\det(tI-C)\\
&=(t-\lambda)^g\det(tI-C).
\end{aligned}
\]

Thus \((t-\lambda)^g\) is a factor of the characteristic polynomial, implying:

\[
m_a(\lambda)\geq g=m_g(\lambda).
\]

## 7. Example 1: Repeated eigenvalue yet the matrix is still diagonalizable

Consider the diagonal matrix:

\[
A=
\begin{bmatrix}
2&0&0\\
0&2&0\\
0&0&3
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_A(t)=(t-2)^2(t-3).
\]

Therefore:

- The eigenvalue \(\lambda=2\) has algebraic multiplicity \(m_a(2)=2\).
- The eigenvalue \(\lambda=3\) has algebraic multiplicity \(m_a(3)=1\).

### Eigenspace corresponding to \(\lambda=2\)

We have:

\[
A-2I=
\begin{bmatrix}
0&0&0\\
0&0&0\\
0&0&1
\end{bmatrix}.
\]

Solving \((A-2I)v=0\), with \(v=(x,y,z)^T\):

\[
z=0.
\]

Therefore:

\[
E_2=
\left\{
\begin{bmatrix}x\\y\\0\end{bmatrix}
\mid x,y\in\mathbb R
\right\}
=
\operatorname{span}\{e_1,e_2\}.
\]

Hence:

\[
m_g(2)=2=m_a(2).
\]

### Eigenspace corresponding to \(\lambda=3\)

We have:

\[
A-3I=
\begin{bmatrix}
-1&0&0\\
0&-1&0\\
0&0&0
\end{bmatrix}.
\]

The solution is \(x=0,y=0\), with \(z\) free. Therefore:

\[
E_3=\operatorname{span}\{e_3\},
\]

and:

\[
m_g(3)=1=m_a(3).
\]

The three vectors \(e_1,e_2,e_3\) are linearly independent and form a basis of eigenvectors. The matrix is already diagonal, so it is certainly diagonalizable.

This example shows that an eigenvalue having algebraic multiplicity greater than 1 does not mean the matrix is not diagonalizable.

## 8. Example 2: Geometric multiplicity smaller than algebraic multiplicity

Consider the matrix:

\[
A=
\begin{bmatrix}
2&1\\
0&2
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_A(t)=
\det
\begin{bmatrix}
t-2&-1\\
0&t-2
\end{bmatrix}
=(t-2)^2.
\]

The only eigenvalue is \(\lambda=2\), with:

\[
m_a(2)=2.
\]

Find the eigenspace:

\[
A-2I=
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix}.
\]

With \(v=(x,y)^T\), the equation \((A-2I)v=0\) gives:

\[
y=0.
\]

Therefore:

\[
E_2=
\left\{
\begin{bmatrix}x\\0\end{bmatrix}
\mid x\in\mathbb R
\right\}
=
\operatorname{span}
\left\{
\begin{bmatrix}1\\0\end{bmatrix}
\right\}.
\]

Hence:

\[
m_g(2)=1<2=m_a(2).
\]

The matrix has only one independent eigendirection, whereas the two-dimensional space requires two independent eigenvectors to form a basis. Therefore this matrix is not diagonalizable.

## 9. Comparison of the two examples

| Property | Matrix in Example 1 | Matrix in Example 2 |
|---|---|---|
| Matrix | \(\operatorname{diag}(2,2,3)\) | \(\begin{bmatrix}2&1\\0&2\end{bmatrix}\) |
| Repeated eigenvalue | Yes, \(\lambda=2\) | Yes, \(\lambda=2\) |
| Algebraic multiplicity of 2 | 2 | 2 |
| Geometric multiplicity of 2 | 2 | 1 |
| Dimension of eigenspace | 2 | 1 |
| Diagonalizable | Yes | No |

The difference lies in the dimension of the eigenspace. The first matrix has enough, namely two, independent eigendirections for the repeated eigenvalue; the second matrix has only one direction.

## 10. Eigenspaces of distinct eigenvalues

A fundamental theorem states: eigenvectors corresponding to pairwise distinct eigenvalues are always linearly independent.

If \(\lambda_1,\ldots,\lambda_k\) are distinct eigenvalues, then the corresponding eigenspaces form a direct sum:

\[
\boxed{
E_{\lambda_1}\oplus\cdots\oplus E_{\lambda_k}
}.
\]

This means that if:

\[
v_1+\cdots+v_k=0,
\qquad v_i\in E_{\lambda_i},
\]

then every \(v_i\) must equal 0.

Dimension consequence:

\[
\sum_{i=1}^{k}\dim E_{\lambda_i}\leq n.
\]

That is, the sum of the geometric multiplicities of distinct eigenvalues cannot exceed the dimension of the original space.

This theorem explains why we can combine bases of eigenspaces of different eigenvalues to produce a linearly independent set of vectors.

## 11. Diagonalizability condition via geometric multiplicity

An \(n\times n\) matrix \(A\) is called **diagonalizable** if there exist an invertible matrix \(P\) and a diagonal matrix \(D\) such that:

\[
A=PDP^{-1}.
\]

The columns of \(P\) form a basis consisting of eigenvectors of \(A\). Therefore, the core condition is that there must be \(n\) linearly independent eigenvectors.

Suppose the characteristic polynomial splits completely over the field under consideration and has distinct eigenvalues \(\lambda_1,\ldots,\lambda_k\). Then \(A\) is diagonalizable if and only if:

\[
\boxed{
\sum_{i=1}^{k}m_g(\lambda_i)=n
}.
\]

Since \(m_g(\lambda_i)\leq m_a(\lambda_i)\) and the sum of the algebraic multiplicities equals \(n\), an equivalent condition is:

\[
\boxed{
m_g(\lambda_i)=m_a(\lambda_i)
\quad\text{for all }i
}.
\]

If an eigenvalue has geometric multiplicity strictly less than its algebraic multiplicity, the sum of the dimensions of the eigenspaces will be less than \(n\), so there cannot be a basis consisting entirely of eigenvectors.

### Case of pairwise distinct eigenvalues

If an \(n\times n\) matrix has \(n\) pairwise distinct eigenvalues in the field under consideration, each eigenvalue has algebraic multiplicity 1 and geometric multiplicity 1. Eigenvectors corresponding to different eigenvalues are linearly independent, so the matrix is diagonalizable.

## 12. Repeated eigenvalues do not mean non-diagonalizable

One must distinguish two statements:

- **Having repeated eigenvalues:** at least one root of the characteristic polynomial has algebraic multiplicity greater than 1.
- **Non-diagonalizable:** the sum of the dimensions of the eigenspaces is less than \(n\).

The diagonal matrix \(\operatorname{diag}(2,2,3)\) has a repeated eigenvalue yet is diagonalizable. The matrix \(\begin{bmatrix}2&1\\0&2\end{bmatrix}\) also has a repeated eigenvalue, yet is not diagonalizable.

Therefore, one cannot conclude diagonalizability simply by checking whether the characteristic polynomial has repeated roots. One must compute the geometric multiplicity as well.

## 13. How to find eigenspaces and both multiplicities

For an \(n\times n\) square matrix \(A\), one can follow this procedure:

1. **Compute the characteristic polynomial:**
   \[
   p_A(t)=\det(tI-A).
   \]
2. **Find the eigenvalues:** solve \(p_A(\lambda)=0\).
3. **Compute algebraic multiplicity:** factor the polynomial and record the exponent of each factor \((t-\lambda)\).
4. **Form the matrix \(A-\lambda I\):** perform separately for each eigenvalue.
5. **Solve the homogeneous system:**
   \[
   (A-\lambda I)v=0.
   \]
6. **Write a basis of the eigenspace:** express the general solution as a linear combination of independent vectors.
7. **Compute geometric multiplicity:** count the number of vectors in the basis or use:
   \[
   m_g(\lambda)=n-\operatorname{rank}(A-\lambda I).
   \]
8. **Compare the two multiplicities:** verify:
   \[
   1\leq m_g(\lambda)\leq m_a(\lambda).
   \]
9. **Check diagonalizability:** sum the geometric multiplicities of the distinct eigenvalues; if the sum equals \(n\), the matrix is diagonalizable provided the eigenvalues split completely over the field under consideration.

## 14. Quick computation example using matrix rank

Consider:

\[
A=
\begin{bmatrix}
4&0&0\\
0&4&0\\
0&0&1
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_A(t)=(t-4)^2(t-1).
\]

For \(\lambda=4\):

\[
A-4I=
\begin{bmatrix}
0&0&0\\
0&0&0\\
0&0&-3
\end{bmatrix}.
\]

The matrix has rank 1. Since \(n=3\):

\[
m_g(4)=3-1=2.
\]

The algebraic multiplicity of 4 is also 2, so the two multiplicities are equal.

For \(\lambda=1\):

\[
A-I=
\begin{bmatrix}
3&0&0\\
0&3&0\\
0&0&0
\end{bmatrix}
\]

has rank 2, so:

\[
m_g(1)=3-2=1.
\]

The algebraic multiplicity of 1 is 1. The sum of geometric multiplicities is \(2+1=3\), which equals the matrix size, hence \(A\) is diagonalizable.

## 15. The real field and complex eigenvalues

A real matrix can have complex eigenvalues. For example:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

has characteristic polynomial:

\[
p_R(t)=t^2+1,
\]

with two roots \(i\) and \(-i\).

Over the field \(\mathbb R\), this polynomial has no roots, so the matrix has no real eigenvalues. If we extend the space from \(\mathbb R^2\) to \(\mathbb C^2\), the two complex eigenvalues appear.

For a real matrix, non-real complex eigenvalues occur in conjugate pairs and have the same algebraic multiplicity. When stating that a matrix is diagonalizable over \(\mathbb R\) or over \(\mathbb C\), it is necessary to specify the field under consideration; the two conclusions may differ.

## 16. Geometric meaning and applications

### Invariant directions

If \(v\in E_\lambda\), then:

\[
T(v)=\lambda v.
\]

Therefore the one-dimensional space spanned by \(v\) is mapped into itself. For the entire eigenspace \(E_\lambda\), the transformation only multiplies every vector in it by the same \(\lambda\). This is an invariant subspace of \(T\).

### Decomposition of a transformation

When a matrix is diagonalizable, we can represent the transformation in an eigenbasis as a diagonal matrix. Each eigencoordinate is multiplied by a corresponding eigenvalue, which simplifies computing matrix powers:

\[
A^k=PD^kP^{-1}.
\]

### Graph and data analysis

Eigenvalues and eigenspaces appear in analyzing adjacency matrices, graph Laplacian matrices, dimensionality reduction, principal component analysis, and spectral-based algorithms.

### Linear dynamical systems

For a discrete system \(x_{k+1}=Ax_k\), eigenvalues help describe the rates of growth, decay, or oscillation along eigendirections. Multiplicities and eigenspace structure affect the form of solutions and the decomposability of the system.

## 17. Common mistakes

| Mistake | Correct understanding |
|---|---|
| Treating the zero vector as an eigenvector | An eigenvector must be nonzero; the zero vector only belongs to the eigenspace. |
| Equating algebraic multiplicity with the number of eigenvectors | Algebraic multiplicity is the exponent of the factor in the characteristic polynomial. |
| Equating geometric multiplicity with the count of eigenvectors | Geometric multiplicity is the dimension of the eigenspace. |
| Thinking geometric multiplicity can exceed algebraic multiplicity | It always holds that \(1\leq m_g(\lambda)\leq m_a(\lambda)\). |
| Thinking repeated eigenvalues make a matrix non-diagonalizable | A repeated eigenvalue can still have geometric multiplicity equal to algebraic multiplicity. |
| Solving only the characteristic polynomial and concluding diagonalizability | One must find a basis of the eigenspace or compare the two multiplicities. |
| Miscounting free variables when solving the system | The number of free variables of \((A-\lambda I)v=0\) equals the geometric multiplicity. |
| Not specifying the scalar field when examining eigenvalues | A matrix may have complex eigenvalues without having real eigenvalues. |
| Summing geometric multiplicities while missing an eigenvalue | One must consider all eigenvalues over the chosen field and check that the sum equals \(n\). |

## 18. Self-check

**Question 1.** How is the eigenspace corresponding to an eigenvalue \(\lambda\) defined?

**Hint:** \(E_\lambda=\ker(A-\lambda I)\), consisting of all solutions to the homogeneous system including the zero vector.

**Question 2.** Is the zero vector an eigenvector?

**Hint:** No. It belongs to the eigenspace, but the definition of an eigenvector requires a nonzero vector.

**Question 3.** Where is the algebraic multiplicity determined from?

**Hint:** The exponent of the factor \((t-\lambda)\) in the characteristic polynomial.

**Question 4.** How is the geometric multiplicity computed?

**Hint:** By the dimension of \(\ker(A-\lambda I)\), or \(n-\operatorname{rank}(A-\lambda I)\).

**Question 5.** What is the relationship between the two multiplicities?

**Hint:** \(1\leq m_g(\lambda)\leq m_a(\lambda)\).

**Question 6.** What does an eigenvalue with algebraic multiplicity 3 and geometric multiplicity 1 indicate?

**Hint:** The eigenspace has only one independent direction, fewer than the number of times the eigenvalue appears in the characteristic polynomial.

**Question 7.** Does a repeated eigenvalue necessarily make a matrix non-diagonalizable?

**Hint:** No. For example, a diagonal matrix can have repeated eigenvalues and still have a complete basis of eigenvectors.

**Question 8.** What is the condition in terms of geometric multiplicities for an \(n\times n\) matrix to be diagonalizable?

**Hint:** The sum of the geometric multiplicities of all distinct eigenvalues equals \(n\), with the characteristic polynomial splitting completely over the field under consideration.

**Question 9.** Why must we specify the field \(\mathbb R\) or \(\mathbb C\) when finding eigenvalues?

**Hint:** Roots of the characteristic polynomial may be complex numbers not belonging to \(\mathbb R\).

## 19. Connections to subsequent topics

Eigenspaces describe all directions along which a linear transformation only scales by a factor. Algebraic multiplicity describes how many times an eigenvalue appears in the characteristic polynomial; geometric multiplicity measures the number of independent eigendirections. The inequality between the two multiplicities and the direct sum of eigenspaces provide the criterion for deciding whether a matrix has enough eigenvectors to form a basis.

In computer science, these concepts support analyzing matrices, dynamical systems, graphs, high-dimensional data, and decompositions. When solving problems, compute the characteristic polynomial to find algebraic multiplicities, solve \((A-\lambda I)v=0\) to find eigenspaces and geometric multiplicities, and only then draw conclusions about diagonalizability.