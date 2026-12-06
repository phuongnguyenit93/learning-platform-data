# QR decomposition and orthonormal bases

In linear algebra, many problems become easier to handle when basis vectors are perpendicular to one another and have length 1. Such a system of vectors is called an **orthonormal basis**. QR decomposition is a way of expressing a matrix as the product of a matrix with orthonormal columns and an upper triangular matrix. With this structure, we can construct a basis for the column space, project vectors onto subspaces, solve least squares problems, and lay the foundation for eigenvalue algorithms.

This lesson belongs to the **Eigenvalues and Matrix Decompositions** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Explain orthogonality, orthonormality, and orthonormal bases in Euclidean space.
- State the full and reduced forms of QR decomposition, and check matrix dimensions.
- Use the Gram–Schmidt process to turn a linearly independent system of vectors into an orthonormal system.
- Compute matrices \(Q\) and \(R\) from a small matrix, and verify \(A=QR\) and \(Q^TQ=I\).
- Explain the role of Householder reflections and Givens rotations in computing QR.
- Use QR to compute orthogonal projections and solve least squares problems.
- Recognize the impact of linear dependence, conditioning, and rounding errors.
- Choose a decomposition form suited for dense matrices, sparse matrices, or update problems.
- Connect QR decomposition to the iterative QR algorithm used to find eigenvalues.

## 1. Orthogonality and orthonormality

Consider the real vector space \(\mathbb R^m\) with the standard inner product:

\[
\langle x,y\rangle=x^Ty=\sum_{i=1}^{m}x_i y_i.
\]

Two vectors \(x,y\) are called **orthogonal** if:

\[
x^Ty=0.
\]

If a vector has Euclidean length equal to 1, that vector is a **unit vector**:

\[
\|x\|_2=\sqrt{x^Tx}=1.
\]

A set of vectors that both have length 1 and are pairwise orthogonal is called an **orthonormal system**.

For vectors \(q_1,\ldots,q_k\), the orthonormality condition is:

\[
q_i^Tq_j=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
\]

### 1.1. Example in the plane

The two vectors:

\[
q_1=\begin{bmatrix}1\\0\end{bmatrix},
\qquad
q_2=\begin{bmatrix}0\\1\end{bmatrix}
\]

have dot product equal to 0 and both have norm equal to 1. Therefore they form an orthonormal basis of \(\mathbb R^2\).

An arbitrary vector:

\[
x=\begin{bmatrix}3\\4\end{bmatrix}
\]

can be written as:

\[
x=3q_1+4q_2.
\]

The coordinate coefficients are obtained directly via dot products:

\[
q_1^Tx=3,\qquad q_2^Tx=4.
\]

This is an important advantage of an orthonormal basis: finding coordinates and computing lengths become simple.

### 1.2. Matrices with orthonormal columns

Set:

\[
Q=\begin{bmatrix}q_1&q_2&\cdots&q_n\end{bmatrix}
\in\mathbb R^{m\times n}.
\]

The columns of \(Q\) are orthonormal if and only if:

\[
\boxed{Q^TQ=I_n.}
\]

If \(m=n\), the matrix \(Q\) is an orthogonal matrix. Then:

\[
Q^{-1}=Q^T,\qquad QQ^T=Q^TQ=I.
\]

If \(m>n\), \(Q\) only has orthonormal columns; in general \(QQ^T\ne I_m\). In that case \(QQ^T\) is the orthogonal projection onto the space spanned by the columns of \(Q\).

One must not confuse \(Q^TQ=I_n\) with \(QQ^T=I_m\) in the case of a rectangular matrix.

## 2. What is QR decomposition?

Given a real matrix:

\[
A\in\mathbb R^{m\times n}.
\]

A QR decomposition expresses \(A\) in the form:

\[
\boxed{A=QR}
\]

where:

- \(Q\) has orthonormal columns.
- \(R\) has upper triangular or upper trapezoidal structure.

For the common case \(m\geq n\) and \(A\) having full column rank \(n\), there are two main forms.

### 2.1. Full QR

The full form has:

\[
Q\in\mathbb R^{m\times m},\qquad
R\in\mathbb R^{m\times n}.
\]

The matrix \(Q\) is orthogonal:

\[
Q^TQ=QQ^T=I_m.
\]

The matrix \(R\) has upper trapezoidal form:

\[
R=
\begin{bmatrix}
r_{11}&r_{12}&\cdots&r_{1n}\\
0&r_{22}&\cdots&r_{2n}\\
\vdots&\ddots&\ddots&\vdots\\
0&\cdots&0&r_{nn}\\
0&\cdots&0&0\\
\vdots&&&\vdots\\
0&\cdots&0&0
\end{bmatrix}.
\]

The first columns of \(Q\) form an orthonormal basis for the column space of \(A\); the remaining columns complete them to an orthonormal basis of \(\mathbb R^m\).

### 2.2. Reduced QR

The reduced form, also called economy QR or thin QR, keeps only the \(n\) necessary columns:

\[
Q\in\mathbb R^{m\times n},\qquad
R\in\mathbb R^{n\times n}.
\]

We have:

\[
Q^TQ=I_n
\]

and:

\[
R=
\begin{bmatrix}
r_{11}&r_{12}&\cdots&r_{1n}\\
0&r_{22}&\cdots&r_{2n}\\
\vdots&\ddots&\ddots&\vdots\\
0&\cdots&0&r_{nn}
\end{bmatrix}.
\]

Because \(A\) has full column rank, the diagonal entries of \(R\) are nonzero. Then \(R\) is invertible.

In most least squares problems with tall full-rank matrices, reduced QR is the most convenient form.

### 2.3. Dimensions to check

| Matrix | Full QR | Reduced QR |
|---|---:|---:|
| \(A\) | \(m\times n\) | \(m\times n\) |
| \(Q\) | \(m\times m\) | \(m\times n\) |
| \(R\) | \(m\times n\) | \(n\times n\) |
| Orthonormality condition | \(Q^TQ=I_m\) | \(Q^TQ=I_n\) |
| Product | \(QR=A\) | \(QR=A\) |

This table assumes \(m\geq n\). If the matrix is wide \(m<n\), we can still construct QR with appropriate dimension conventions, or transpose/LQ decomposition when the goal requires it. One must specify the decomposition form before multiplying matrices.

### 2.4. Why is it called QR?

The name comes from the two factors:

- \(Q\): orthogonal matrix.
- \(R\): upper triangular matrix (from "right" triangular).

This decomposition separates the orthogonal geometric part from the triangular coefficient part, allowing many calculations to be performed via projections and solving triangular systems.

## 3. Connection to an orthonormal basis of the column space

Suppose the columns of \(A\) are linearly independent:

\[
A=\begin{bmatrix}a_1&a_2&\cdots&a_n\end{bmatrix}.
\]

The column space:

\[
\operatorname{Col}(A)
=\operatorname{span}\{a_1,\ldots,a_n\}
\]

has dimension \(n\).

If we have the reduced QR decomposition:

\[
A=QR,
\]

then \(R\) is invertible and:

\[
\operatorname{Col}(A)=\operatorname{Col}(Q).
\]

Because the columns of \(Q\) are orthonormal, they form an orthonormal basis of \(\operatorname{Col}(A)\).

### 3.1. Proof that the two column spaces are equal

From \(A=QR\), every column of \(A\) is a linear combination of the columns of \(Q\). Therefore:

\[
\operatorname{Col}(A)\subseteq\operatorname{Col}(Q).
\]

On the other hand, \(R\) is invertible so:

\[
Q=AR^{-1}.
\]

Each column of \(Q\) is a linear combination of the columns of \(A\), hence:

\[
\operatorname{Col}(Q)\subseteq\operatorname{Col}(A).
\]

Mutual inclusion gives:

\[
\boxed{\operatorname{Col}(A)=\operatorname{Col}(Q).}
\]

This is why \(Q\) can be used as an orthonormal basis for the original column space.

## 4. The Gram–Schmidt process

**Gram–Schmidt** transforms a linearly independent system of vectors into an orthonormal system spanning the same space.

Given linearly independent columns \(a_1,\ldots,a_n\). We construct sequentially:

\[
u_1=a_1,\qquad q_1=\frac{u_1}{\|u_1\|_2}.
\]

For the \(j\)-th column, remove the component lying in the space already spanned by the previous orthonormal vectors:

\[
u_j=a_j-\sum_{i=1}^{j-1}(q_i^Ta_j)q_i.
\]

Then normalize:

\[
q_j=\frac{u_j}{\|u_j\|_2}.
\]

The projection coefficients are placed into \(R\):

\[
r_{ij}=q_i^Ta_j\quad(i<j),
\qquad
r_{jj}=\|u_j\|_2.
\]

For \(i>j\), set \(r_{ij}=0\).

Upon completion:

\[
Q=[q_1,\ldots,q_n],\qquad
R=(r_{ij})
\]

and:

\[
A=QR.
\]

### 4.1. Why does subtraction remove the projection component?

For a unit vector \(q\), the projection of \(a\) onto the line spanned by \(q\) is:

\[
\operatorname{proj}_{q}(a)=(q^Ta)q.
\]

The remainder:

\[
a-(q^Ta)q
\]

is orthogonal to \(q\), because:

\[
q^T(a-(q^Ta)q)
=q^Ta-(q^Ta)(q^Tq)=0.
\]

Gram–Schmidt repeats this removal for all previously constructed directions, so the new vector is orthogonal to all previous vectors.

### 4.2. Proof of orthogonality by induction

Suppose \(q_1,\ldots,q_{j-1}\) are already orthonormal. By the formula:

\[
u_j=a_j-\sum_{i=1}^{j-1}(q_i^Ta_j)q_i.
\]

For some \(k<j\):

\[
\begin{aligned}
q_k^Tu_j
&=q_k^Ta_j-\sum_{i=1}^{j-1}(q_i^Ta_j)q_k^Tq_i\\
&=q_k^Ta_j-(q_k^Ta_j)\\
&=0.
\end{aligned}
\]

Thus \(u_j\) is orthogonal to all previous \(q_k\). Normalizing \(u_j\) does not alter orthogonality. By induction, all \(q_1,\ldots,q_n\) form an orthonormal system.

### 4.3. Classical and modified forms

Classical Gram–Schmidt (CGS) computes the projection coefficients from the original vector \(a_j\), then subtracts the sum of projections:

\[
u_j=a_j-\sum_{i<j}(q_i^Ta_j)q_i.
\]

Modified Gram–Schmidt (MGS) sequentially updates the remaining vector after each projection:

\[
v\leftarrow a_j,
\]

\[
r_{ij}=q_i^Tv,\qquad
v\leftarrow v-r_{ij}q_i
\]

for \(i=1,\ldots,j-1\), and then normalizes \(v\).

In exact arithmetic, both approaches give the same mathematical result. In floating-point arithmetic, MGS usually preserves orthogonality better than CGS, especially when columns are nearly linearly dependent. For ill-conditioned matrices, reorthogonalization or Householder QR may be needed.

## 5. Example of computing QR using Gram–Schmidt

Consider:

\[
A=
\begin{bmatrix}
1&1\\
1&0\\
0&1
\end{bmatrix}
=
\begin{bmatrix}
a_1&a_2
\end{bmatrix}.
\]

The two columns are linearly independent.

### 5.1. Find the first orthonormal vector

We have:

\[
a_1=\begin{bmatrix}1\\1\\0\end{bmatrix},
\qquad
\|a_1\|_2=\sqrt2.
\]

Therefore:

\[
q_1=\frac{a_1}{\sqrt2}
=
\frac1{\sqrt2}
\begin{bmatrix}1\\1\\0\end{bmatrix}.
\]

First entry:

\[
r_{11}=\sqrt2.
\]

### 5.2. Remove the projection of the second column

Second column:

\[
a_2=\begin{bmatrix}1\\0\\1\end{bmatrix}.
\]

Projection coefficient:

\[
r_{12}=q_1^Ta_2=\frac1{\sqrt2}.
\]

Vector orthogonal to \(q_1\):

\[
\begin{aligned}
u_2
&=a_2-r_{12}q_1\\
&=
\begin{bmatrix}1\\0\\1\end{bmatrix}
-\frac12
\begin{bmatrix}1\\1\\0\end{bmatrix}\\
&=
\begin{bmatrix}1/2\\-1/2\\1\end{bmatrix}.
\end{aligned}
\]

Its norm:

\[
\|u_2\|_2
=\sqrt{\frac14+\frac14+1}
=\frac{\sqrt6}{2}.
\]

Hence:

\[
q_2=\frac{u_2}{\|u_2\|_2}
=\frac1{\sqrt6}
\begin{bmatrix}1\\-1\\2\end{bmatrix}
\]

and:

\[
r_{22}=\frac{\sqrt6}{2}.
\]

### 5.3. Write the two matrices Q and R

We obtain:

\[
\boxed{
Q=
\begin{bmatrix}
1/\sqrt2&1/\sqrt6\\
1/\sqrt2&-1/\sqrt6\\
0&2/\sqrt6
\end{bmatrix}
}
\]

and:

\[
\boxed{
R=
\begin{bmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt6/2
\end{bmatrix}.
}
\]

### 5.4. Check orthonormality

Norms of the two columns:

\[
q_1^Tq_1=1,\qquad q_2^Tq_2=1.
\]

Dot product:

\[
q_1^Tq_2
=\frac{1-1+0}{\sqrt{12}}=0.
\]

Therefore:

\[
Q^TQ=
\begin{bmatrix}1&0\\0&1\end{bmatrix}.
\]

### 5.5. Check the product QR

Multiply the two matrices:

\[
QR=
\begin{bmatrix}
1&1\\
1&0\\
0&1
\end{bmatrix}
=A.
\]

We have verified both core conditions: \(Q\) has orthonormal columns and \(QR=A\).

## 6. From orthonormal basis to coordinates and projections

Suppose the columns of \(Q\in\mathbb R^{m\times n}\) form an orthonormal basis of a subspace \(S\subseteq\mathbb R^m\).

If \(x\in S\), there exists a unique coordinate vector \(c\in\mathbb R^n\) such that:

\[
x=Qc.
\]

Multiply on the left by \(Q^T\):

\[
Q^Tx=Q^TQc=Ic=c.
\]

Thus:

\[
\boxed{c=Q^Tx.}
\]

### 6.1. Projecting an arbitrary vector onto the subspace

If \(x\) does not necessarily belong to \(S\), the vector in \(S\) closest to \(x\) in the Euclidean norm is:

\[
\boxed{\hat x=QQ^Tx.}
\]

The matrix:

\[
\boxed{P=QQ^T}
\]

is the orthogonal projection matrix onto \(S\).

Properties:

\[
P^T=P,\qquad P^2=P.
\]

Symmetry reflects orthogonal projection; idempotence indicates that projecting again does not change the result.

### 6.2. Orthogonal residual

Set:

\[
r=x-\hat x=(I-QQ^T)x.
\]

Since:

\[
Q^Tr=Q^Tx-Q^TQQ^Tx=0,
\]

the residual \(r\) is orthogonal to every column of \(Q\), i.e., orthogonal to the entire subspace \(S\).

This is the defining feature of orthogonal projection: the original vector is split into a component lying in the subspace and a component perpendicular to the subspace.

## 7. QR and the least squares problem

A linear system \(Ax=b\) may have no exact solution if \(b\) does not lie in the column space of \(A\). Then we find \(x\) minimizing the error:

\[
\boxed{
\min_x\|Ax-b\|_2.
}
\]

This is the **least squares** problem.

Suppose \(m\geq n\), \(A\) has full column rank, and has reduced QR:

\[
A=QR.
\]

We have:

\[
\|Ax-b\|_2=\|QRx-b\|_2.
\]

Decompose \(b\) into two orthogonal components:

\[
b=QQ^Tb+(I-QQ^T)b.
\]

Because \(Q\) has orthonormal columns:

\[
\|QRx-b\|_2^2
=
\|Rx-Q^Tb\|_2^2
+
\|(I-QQ^T)b\|_2^2.
\]

The second term does not depend on \(x\). Therefore, the minimum value is achieved when:

\[
Rx=Q^Tb.
\]

Since \(R\) is upper triangular and invertible, we solve the system by back substitution:

\[
\boxed{x_{\mathrm{LS}}=R^{-1}Q^Tb.}
\]

In numerical implementations, one should not explicitly invert \(R^{-1}\); solve the triangular system \(Rx=Q^Tb\).

### 7.1. Optimality condition and normal equations

The least squares solution satisfies:

\[
A^T(Ax-b)=0.
\]

This is the condition that the residual is orthogonal to the column space of \(A\), also called the normal equations:

\[
A^TAx=A^Tb.
\]

If \(A=QR\), then:

\[
A^TA=R^TQ^TQR=R^TR
\]

and:

\[
A^Tb=R^TQ^Tb.
\]

Substituting into the normal equations:

\[
R^TRx=R^TQ^Tb.
\]

Because \(R\) is invertible, we obtain:

\[
Rx=Q^Tb.
\]

QR therefore solves the least squares problem without forming \(A^TA\).

### 7.2. Why are the direct normal equations usually avoided?

The 2-norm condition number of \(A^TA\) equals the square of the condition number of \(A\), when \(A\) has full column rank:

\[
\kappa_2(A^TA)=\kappa_2(A)^2.
\]

This can amplify numerical issues when \(A\) is already nearly singular. QR via Householder is usually more numerically stable than solving the normal equations directly.

## 8. Least squares example using QR

Use the matrix:

\[
A=
\begin{bmatrix}
1&1\\
1&0\\
0&1
\end{bmatrix}
\]

and vector:

\[
b=\begin{bmatrix}1\\2\\0\end{bmatrix}.
\]

From the Gram–Schmidt example:

\[
Q=
\begin{bmatrix}
1/\sqrt2&1/\sqrt6\\
1/\sqrt2&-1/\sqrt6\\
0&2/\sqrt6
\end{bmatrix},
\qquad
R=
\begin{bmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt6/2
\end{bmatrix}.
\]

Compute:

\[
Q^Tb=
\begin{bmatrix}
3/\sqrt2\\
-1/\sqrt6
\end{bmatrix}.
\]

Solve the triangular system:

\[
\begin{bmatrix}
\sqrt2&1/\sqrt2\\
0&\sqrt6/2
\end{bmatrix}
\begin{bmatrix}x_1\\x_2\end{bmatrix}
=
\begin{bmatrix}3/\sqrt2\\-1/\sqrt6\end{bmatrix}.
\]

From the second row:

\[
\frac{\sqrt6}{2}x_2=-\frac1{\sqrt6}
\quad\Longrightarrow\quad
x_2=-\frac13.
\]

Substitute into the first row:

\[
\sqrt2x_1-\frac1{3\sqrt2}=\frac3{\sqrt2}
\quad\Longrightarrow\quad
x_1=\frac53.
\]

The solution is:

\[
\boxed{
x_{\mathrm{LS}}=
\begin{bmatrix}5/3\\-1/3\end{bmatrix}.
}
\]

We have:

\[
Ax_{\mathrm{LS}}
=
\begin{bmatrix}4/3\\5/3\\-1/3\end{bmatrix}
\]

and residual:

\[
r=b-Ax_{\mathrm{LS}}
=
\begin{bmatrix}-1/3\\1/3\\1/3\end{bmatrix}.
\]

Check orthogonality:

\[
A^Tr=
\begin{bmatrix}
-1/3+1/3\\
-1/3+1/3
\end{bmatrix}
=
\begin{bmatrix}0\\0\end{bmatrix}.
\]

Residual norm:

\[
\|r\|_2=\frac1{\sqrt3}.
\]

The residual is orthogonal to every column of \(A\), so the solution found is the least squares solution.

## 9. Methods for computing QR

Gram–Schmidt helps understand the essence of the decomposition, but numerical algorithms usually use orthogonal transformations to produce an upper triangular matrix.

Three common methods:

1. Gram–Schmidt: directly constructs orthonormal vectors.
2. Householder: uses orthogonal reflections to zero out entries below the diagonal.
3. Givens: uses rotations in coordinate planes to zero out individual entries.

### 9.1. Householder reflections

A Householder matrix has the form:

\[
H=I-2\frac{vv^T}{v^Tv}
\]

with \(v\ne0\).

This matrix is symmetric and orthogonal:

\[
H^T=H,\qquad H^TH=I.
\]

It reflects a vector across a hyperplane passing through the origin. We choose \(v\) so that when multiplied by a column, the entries below the first entry are zeroed out.

For vector \(x\), choose:

\[
\alpha=-\operatorname{sign}(x_1)\|x\|_2,
\]

\[
v=x-\alpha e_1.
\]

Then the appropriate reflection turns \(x\) into a vector with only the first component nonzero, with the sign chosen to avoid numerical cancellation from subtracting two nearly equal quantities. In implementations, the form \(H=I-\tau vv^T\) is often used and vectors are normalized in a stable way.

Applying reflections successively to matrix \(A\), we eliminate entries below the diagonal one column at a time to obtain \(R\). Because a product of orthogonal matrices remains orthogonal, we have:

\[
A=QR.
\]

**Advantage:** Householder QR has good numerical stability and is the standard choice for dense matrices in many linear algebra libraries.

### 9.2. Givens rotations

A Givens rotation acts on two coordinates \(i,j\), using the submatrix:

\[
G_{ij}=
\begin{bmatrix}
c&s\\
-s&c
\end{bmatrix},
\qquad c^2+s^2=1.
\]

For two values \(a,b\), choose:

\[
r=\sqrt{a^2+b^2},\qquad
c=\frac ar,\qquad s=\frac br
\]

when \(r\ne0\). Multiplying gives:

\[
\begin{bmatrix}
c&s\\
-s&c
\end{bmatrix}
\begin{bmatrix}a\\b\end{bmatrix}
=
\begin{bmatrix}r\\0\end{bmatrix}.
\]

Thus one rotation zeroes out a chosen entry without changing the Euclidean norm.

**Advantage:** Givens is useful when the matrix is sparse, when only a few rows/columns need updating, or when processing data sequentially. It can avoid destroying sparsity if the rotation order is chosen appropriately.

### 9.3. Comparison of methods

| Method | How orthogonality is created | Strengths | Notes |
|---|---|---|---|
| Classical Gram–Schmidt | Subtract projections then normalize | Easy to understand, easy to present | May lose orthogonality when columns are nearly dependent |
| Modified Gram–Schmidt | Sequentially update remaining vector | Usually more stable than classical form | May need reorthogonalization |
| Householder | Reflection across a hyperplane | Stable, efficient for dense matrices | Usually stores reflectors rather than full \(Q\) |
| Givens | Rotate pairs of coordinates | Suitable for sparse matrices and local updates | Requires many rotations if matrix is dense |

## 10. Matrix rank and pivoted QR

Standard Gram–Schmidt assumes the columns are linearly independent. If a column lies in the span of previous columns, the vector after removing projections will be 0 in exact arithmetic. Then one cannot divide by a zero norm to create a new unit vector.

In floating-point arithmetic, a very small vector instead of 0 can appear. Normalizing that vector will amplify noise.

### 10.1. Column-pivoted QR

One way to handle this is to order columns by relative independence and use a permutation matrix \(P\):

\[
\boxed{AP=QR.}
\]

This is column-pivoted QR decomposition.

Columns are selected sequentially so that the residual after projection has the largest magnitude or is large according to a pivot criterion. This helps detect numerical rank and avoids selecting a nearly dependent column too early.

### 10.2. Recognizing rank from R

If \(A\) has full column rank, the diagonal entries of \(R\) are nonzero in exact arithmetic.

If some diagonal entries are very small compared to the scale of the matrix, that can be a sign of nearly linearly dependent columns. However, deciding numerical rank requires a threshold depending on machine precision, matrix norm, and application purpose.

One should not use exact equality comparison with 0 for floating-point real numbers.

### 10.3. QR and SVD when the matrix is nearly singular

Pivoted QR is useful for rank estimation and solving least squares problems. When a more accurate analysis of nearly singular directions or very small singular values is needed, Singular Value Decomposition (SVD) usually provides more reliable information, though computational cost may be higher.

## 11. QR in floating-point arithmetic

Computers represent real numbers with finite precision. Addition, multiplication, and division can create rounding errors. A good QR algorithm needs to control the accumulation of such errors.

### 11.1. Loss of orthogonality

In Gram–Schmidt, if two columns are nearly parallel, subtracting projections can lose many significant digits. The computed vectors \(q_i\) may no longer be well orthogonal:

\[
Q^TQ\not\approx I.
\]

One way to measure orthogonality error is:

\[
\|I-Q^TQ\|_2
\]

or using the Frobenius norm for empirical verification.

### 11.2. Backward stability

An algorithm is called backward stable if the computed result is the exact solution of a slightly perturbed problem compared to the original problem.

Householder QR has good backward stability under normal conditions. This does not mean the result is always completely accurate; if the matrix has a very bad condition number, the original problem remains sensitive to input noise.

### 11.3. Reorthogonalization

With Gram–Schmidt, one can perform an additional pass to remove remaining projection components:

1. Compute the residual after the first pass.
2. Project the residual onto the already constructed vectors.
3. Subtract the remaining components.
4. Re-normalize.

This improves orthogonality in many cases, though it does not replace choosing an algorithm appropriate to the matrix conditioning.

## 12. Connection of QR decomposition to eigenvalues

QR decomposition does not only create an orthonormal basis. It is also the foundation of the **QR iteration algorithm** for approximating matrix eigenvalues.

Start with a square matrix \(A_0=A\). At step \(k\), decompose:

\[
A_k=Q_kR_k.
\]

Then set:

\[
A_{k+1}=R_kQ_k.
\]

Because \(Q_k\) is orthogonal:

\[
A_{k+1}
=Q_k^TA_kQ_k.
\]

The two matrices are related by a similarity transformation so they have the same characteristic polynomial and the same eigenvalues. Repeating the process, the matrices generally approach upper triangular form (or Schur form in the general real case), from which approximate eigenvalues can be read on the diagonal or diagonal blocks.

In practice, the QR algorithm for eigenvalues usually requires reduction to Hessenberg form, shifts, and acceleration techniques. This lesson focuses on basic QR decomposition and orthonormal bases; the full eigenvalue algorithm requires additional specialized numerical techniques.

## 13. Implementing and using QR

### 13.1. Modified Gram–Schmidt pseudocode

~~~text
modified_gram_schmidt(A):
    m, n = shape(A)
    Q = zero_matrix(m, n)
    R = zero_matrix(n, n)

    for j = 1 to n:
        v = A[:, j]

        for i = 1 to j - 1:
            R[i, j] = dot(Q[:, i], v)
            v = v - R[i, j] * Q[:, i]

        R[j, j] = norm(v)

        if R[j, j] is numerically zero:
            report rank deficiency

        Q[:, j] = v / R[j, j]

    return Q, R
~~~

The pseudocode uses 1-based indexing for easy comparison with the formulas. In real programs, one must choose a near-zero check threshold according to the scale of the matrix.

### 13.2. Python implementation with NumPy

~~~python
import numpy as np

A = np.array([
    [1.0, 1.0],
    [1.0, 0.0],
    [0.0, 1.0],
])

Q, R = np.linalg.qr(A, mode="reduced")

print("Q =")
print(Q)

print("R =")
print(R)

print("QR close to A:", np.allclose(Q @ R, A))
print("Q^T Q close to I:",
      np.allclose(Q.T @ Q, np.eye(A.shape[1])))
~~~

NumPy typically uses the Householder algorithm for QR. The signs of columns of \(Q\) and corresponding rows of \(R\) may differ from the Gram–Schmidt example, yet the product \(QR\) still equals \(A\), and the columns of \(Q\) remain orthonormal.

### 13.3. Solving least squares with QR

~~~python
import numpy as np

A = np.array([
    [1.0, 1.0],
    [1.0, 0.0],
    [0.0, 1.0],
])
b = np.array([1.0, 2.0, 0.0])

Q, R = np.linalg.qr(A, mode="reduced")
c = Q.T @ b
x = np.linalg.solve(R, c)

residual = b - A @ x

print("x =", x)
print("residual =", residual)
print("residual norm =", np.linalg.norm(residual))
print("orthogonality check =", A.T @ residual)
~~~

Approximate results:

- \(x_1=5/3\).
- \(x_2=-1/3\).
- Residual norm \(1/\sqrt3\).
- \(A^T(b-Ax)\) close to the zero vector within rounding error.

### 13.4. Practical result verification

After computing QR, one should check two quantities:

\[
\varepsilon_{\mathrm{factor}}
=
\frac{\|A-QR\|_F}{\|A\|_F}
\]

and:

\[
\varepsilon_{\mathrm{orth}}
=
\|I-Q^TQ\|_F.
\]

Small errors indicate that the decomposition reconstructs the matrix well and the columns of \(Q\) are nearly orthonormal. For ill-conditioned matrices, one must interpret the errors alongside machine precision and data scale.

## 14. Cases and implementation choices

| Situation | Appropriate approach |
|---|---|
| Learning principles, small matrices | Gram–Schmidt |
| Dense matrix, need good stability | Householder QR |
| Sparse matrix, need local entry elimination | Givens or sparse QR |
| Columns nearly linearly dependent | Pivoted QR, consider SVD |
| Tall full-rank least squares | Reduced QR |
| Need to complete basis of entire space | Full QR |
| Updating matrix when adding rows or columns | Givens/Householder updates |

There is no single optimal QR form for all problems. Choosing a method depends on size, sparsity structure, rank, condition number, number of updates, and accuracy requirements.

## 15. Procedure for solving QR problems

When asked to find a QR decomposition or an orthonormal basis, you can follow these steps:

1. **Determine dimensions.** State \(m,n\) and choose full or reduced QR.
2. **Check column rank.** Determine whether the columns are linearly independent.
3. **Choose algorithm.** Use Gram–Schmidt for hand calculation; prefer Householder for dense matrices in numerical computation.
4. **Construct \(Q\).** Build orthonormal vectors or products of orthogonal transformations.
5. **Construct \(R\).** Compute projection coefficients \(r_{ij}=q_i^Ta_j\) or obtain them from the transformations.
6. **Check orthonormality.** Verify \(Q^TQ\approx I\).
7. **Check reconstruction.** Verify \(QR\approx A\).
8. **Use the structure.** If projecting, use \(QQ^T\); if solving least squares, solve \(Rx=Q^Tb\).
9. **Numerical assessment.** Check errors, numerical rank, and conditioning of the matrix.

## 16. Common mistakes

**Confusing orthogonal with orthonormal.** Orthogonal only requires dot products equal to 0; orthonormal also requires each vector to have norm 1.

**Assuming every rectangular matrix Q satisfies \(QQ^T=I\).** For \(Q\in\mathbb R^{m\times n}\), \(m>n\), the correct condition is \(Q^TQ=I_n\). The product \(QQ^T\) is a projection matrix, not the identity matrix.

**Confusing dimensions of full QR and reduced QR.** One must explicitly write down the dimensions of \(Q,R\) before multiplying or using the result.

**Ignoring the linear independence assumption in Gram–Schmidt.** If the vector after subtracting projections has norm 0, it cannot be normalized into a unit vector.

**Normalizing before removing projection components.** Doing things out of order can cause the new vector not to be orthogonal to previous vectors.

**Confusing projection coefficients.** When \(q_i\) is a unit vector, the coefficient is \(q_i^Ta_j\). If the vector is not normalized, the projection formula must divide by the squared norm.

**Assuming QR is unique without a sign convention.** One can flip the sign of a column of \(Q\) and the corresponding row of \(R\) without changing \(QR\). Requiring a positive diagonal on \(R\) fixes the decomposition when the matrix has full column rank.

**Using classical Gram–Schmidt on ill-conditioned matrices without checking.** Rounding errors can destroy orthogonality. Consider MGS with reorthogonalization or Householder.

**Inverting R to solve the system.** Solve the triangular system by back substitution to reduce cost and numerical error.

**Using the normal equations without considering conditioning.** The matrix \(A^TA\) can have the squared condition number compared to \(A\), making the problem more sensitive.

**Assuming \(R\) always has positive diagonal in all libraries.** Signs may vary by implementation convention; what matters is \(A=QR\) and \(Q\) orthonormal.

**Using standard QR for rank-deficient matrices without pivoting.** One must check rank, use pivoted QR, or consider SVD.

**Confusing the least squares residual with zero error.** When \(b\notin\operatorname{Col}(A)\), the optimal residual is generally nonzero yet must be orthogonal to the column space.

## 17. Self-check exercises

**Exercise 1 — Orthonormality.** Given \(q_1=(1,0,0)^T\), \(q_2=(0,1,0)^T\). Check whether the two vectors are orthonormal.

**Exercise 2 — Checking matrix Q.** Given:

\[
Q=\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix}.
\]

Compute \(Q^TQ\) and conclude.

**Exercise 3 — One Gram–Schmidt step.** Given \(a_1=(1,1,0)^T\), \(a_2=(1,0,1)^T\). Compute \(q_1\), \(r_{12}\), and vector \(u_2\).

**Exercise 4 — Completing QR.** For the two vectors in Exercise 3, compute \(q_2\), \(r_{11}\), \(r_{22}\) and write \(Q,R\).

**Exercise 5 — Distinguishing QR forms.** For \(A\in\mathbb R^{6\times3}\) with full column rank, state the dimensions of \(Q,R\) in full QR and reduced QR.

**Exercise 6 — Projection.** Let \(Q\) have orthonormal columns. Write the projection matrix onto the column space of \(Q\), then state two algebraic properties of it.

**Exercise 7 — Coordinates.** If \(x=Qc\) and \(Q^TQ=I\), prove \(c=Q^Tx\).

**Exercise 8 — Least squares.** With \(A=QR\), \(A\) having full column rank, write the triangular system to solve to find the least squares solution.

**Exercise 9 — Residual.** Explain why the optimal residual \(r=b-Ax_{\mathrm{LS}}\) satisfies \(A^Tr=0\).

**Exercise 10 — Algorithm comparison.** State one advantage of Householder QR over classical Gram–Schmidt in floating-point arithmetic.

**Exercise 11 — Column pivoting.** Write the pivoted QR form and explain the purpose of the permutation matrix \(P\).

**Exercise 12 — Eigenvalue connection.** If \(A_k=Q_kR_k\) and \(A_{k+1}=R_kQ_k\), prove \(A_{k+1}=Q_k^TA_kQ_k\). Why do the two matrices have the same eigenvalues?

**Suggested answers:**

1. Yes. Each vector has norm 1 and \(q_1^Tq_2=0\).
2. \(Q^TQ=I_2\), so the columns of \(Q\) are orthonormal.
3. \(q_1=(1,1,0)^T/\sqrt2\), \(r_{12}=1/\sqrt2\), \(u_2=(1/2,-1/2,1)^T\).
4. \(q_2=(1,-1,2)^T/\sqrt6\), \(r_{11}=\sqrt2\), \(r_{22}=\sqrt6/2\); \(Q\) and \(R\) are as in the example in Section 5.
5. Full QR: \(Q\) has size \(6\times6\), \(R\) is \(6\times3\). Reduced QR: \(Q\) is \(6\times3\), \(R\) is \(3\times3\).
6. \(P=QQ^T\); \(P^T=P\) and \(P^2=P\).
7. Multiply \(x=Qc\) by \(Q^T\): \(Q^Tx=Q^TQc=Ic=c\).
8. Solve \(Rx=Q^Tb\) by back substitution.
9. The optimality condition of least squares is \(A^T(Ax_{\mathrm{LS}}-b)=0\), equivalent to \(A^Tr=0\).
10. Householder generally maintains orthogonality well and has better backward stability for dense matrices.
11. \(AP=QR\); \(P\) reorders columns to select better independent directions and support numerical rank estimation.
12. Because \(Q_k^TQ_k=I\), \(Q_k^TA_kQ_k=Q_k^T(Q_kR_k)=R_kQ_k=A_{k+1}\). This is a similarity transformation, so it preserves eigenvalues.

## 18. Learning summary

QR decomposition writes a matrix as:

\[
A=QR,
\]

where \(Q\) has orthonormal columns and \(R\) is upper triangular or upper trapezoidal. For a tall matrix with full column rank, reduced QR provides an orthonormal basis for the column space of \(A\).

Gram–Schmidt shows how to construct an orthonormal basis by successively removing projections. Householder and Givens accomplish the same goal via orthogonal transformations, usually better suited for numerical computation depending on matrix structure.

An orthonormal basis makes coordinates, projections, and least squares simple. In least squares problems, we solve the triangular system \(Rx=Q^Tb\), while avoiding squaring the condition number as happens when forming \(A^TA\) directly. QR decomposition is also the foundation of the iterative QR algorithm for finding eigenvalues.

When using it in computer science, choose the decomposition form according to matrix dimensions and rank, verify \(Q^TQ\approx I\) along with \(QR\approx A\), and account for rounding errors.