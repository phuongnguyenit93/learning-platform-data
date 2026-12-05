# Diagonalization conditions and eigenbases

A linear transformation can be very difficult to see when represented by a matrix with many nonzero entries. If we find a basis consisting of eigenvectors, the matrix of the transformation in that basis becomes a diagonal matrix. Then each coordinate is multiplied independently by an eigenvalue, so computing matrix powers, analyzing linear dynamics, and solving certain systems of equations become simpler.

**Diagonalization** is representing a matrix in a form similar to a diagonal matrix. The core condition is that the matrix must have enough linearly independent eigenvectors to form a basis. Having distinct eigenvalues is a convenient sufficient condition, but not a necessary condition; for repeated eigenvalues, we must check the dimension of the eigenspace.

## 1. Eigenvalues, eigenvectors, and eigenspaces

Given a square matrix \(A\in\mathbb F^{n\times n}\), where \(\mathbb F\) is usually \(\mathbb R\) or \(\mathbb C\). A number \(\lambda\in\mathbb F\) is called an **eigenvalue** of \(A\) if there exists a nonzero vector \(v\in\mathbb F^n\) such that:

\[
\boxed{Av=\lambda v,\qquad v\ne0.}
\]

The vector \(v\) is called an **eigenvector** corresponding to \(\lambda\).

Moving terms to one side:

\[
(A-\lambda I)v=0.
\]

Since \(v\ne0\), the homogeneous system has a nonzero solution if and only if:

\[
\boxed{\det(A-\lambda I)=0.}
\]

The polynomial:

\[
p_A(t)=\det(tI-A)
\]

is called the **characteristic polynomial**. Its roots in the field under consideration are the eigenvalues of \(A\).

The **eigenspace** corresponding to \(\lambda\) is:

\[
\boxed{E_\lambda=\ker(A-\lambda I).}
\]

This space contains the zero vector and all eigenvectors corresponding to \(\lambda\). The dimension:

\[
\dim E_\lambda
\]

is called the **geometric multiplicity** of the eigenvalue \(\lambda\).

## 2. What is diagonalization?

A matrix \(A\) is called **diagonalizable** over a field \(\mathbb F\) if there exist an invertible matrix \(P\) and a diagonal matrix \(D\) such that:

\[
\boxed{A=PDP^{-1}.}
\]

Equivalently:

\[
\boxed{P^{-1}AP=D.}
\]

The two matrices are related by a similarity transformation. They represent the same linear transformation in two different bases.

If:

\[
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n),
\]

then the columns \(v_1,\ldots,v_n\) of \(P\) must form an eigenbasis:

\[
P=[v_1\ v_2\ \cdots\ v_n],
\qquad Av_i=\lambda_i v_i.
\]

The order of the columns of \(P\) must correspond to the order of the diagonal entries of \(D\).

### 2.1. Meaning of an eigenbasis

In the original basis, the transformation may mix many coordinates together. In an eigenbasis, each basis vector is only scaled or reversed by its own factor:

\[
T(v_i)=\lambda_i v_i.
\]

For an arbitrary vector:

\[
x=c_1v_1+\cdots+c_nv_n,
\]

we have:

\[
T(x)=c_1\lambda_1v_1+\cdots+c_n\lambda_nv_n.
\]

Therefore, the coordinate along each eigendirection is transformed independently. This is precisely why an eigenbasis makes the matrix diagonal.

## 3. Eigenbasis criterion

A square matrix \(A\in\mathbb F^{n\times n}\) is diagonalizable over \(\mathbb F\) if and only if it has \(n\) linearly independent eigenvectors over \(\mathbb F\).

In other words:

\[
\boxed{
A\text{ is diagonalizable}
\iff
\mathbb F^n\text{ has a basis of eigenvectors of }A.
}
\]

### 3.1. Why is this criterion true?

**Forward direction:** suppose \(A=PDP^{-1}\), with \(P\) invertible and \(D\) diagonal. Write the columns of \(P\) as \(v_1,\ldots,v_n\), and the diagonal entries of \(D\) as \(\lambda_1,\ldots,\lambda_n\). From:

\[
AP=PD
\]

we deduce:

\[
Av_i=\lambda_i v_i
\]

for each column \(i\). Since \(P\) is invertible, the columns of \(P\) are linearly independent. Thus \(A\) has \(n\) independent eigenvectors.

**Converse direction:** suppose \(v_1,\ldots,v_n\) are \(n\) linearly independent eigenvectors, with:

\[
Av_i=\lambda_i v_i.
\]

Set:

\[
P=[v_1\ \cdots\ v_n],\qquad
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

The columns of \(P\) are independent, so \(P\) is invertible. From the eigenvector equations:

\[
AP=PD.
\]

Multiplying on the right by \(P^{-1}\):

\[
\boxed{A=PDP^{-1}.}
\]

Thus \(A\) is diagonalizable.

## 4. Algebraic multiplicity and geometric multiplicity

Suppose \(\lambda\) is an eigenvalue of \(A\).

- **Algebraic multiplicity**, denoted \(m_a(\lambda)\), is the number of times the root \(\lambda\) appears in the characteristic polynomial.
- **Geometric multiplicity**, denoted \(m_g(\lambda)\), is the dimension of the eigenspace:
  \[
  m_g(\lambda)=\dim\ker(A-\lambda I).
  \]

For each eigenvalue:

\[
\boxed{1\le m_g(\lambda)\le m_a(\lambda).}
\]

Algebraic multiplicity tells how many times the eigenvalue appears in the characteristic polynomial; geometric multiplicity tells how many independent eigenvectors can be chosen for that eigenvalue.

### 4.1. Diagonalization condition via multiplicities

Suppose the characteristic polynomial of \(A\) splits completely into linear factors over \(\mathbb F\). Then \(A\) is diagonalizable over \(\mathbb F\) if and only if for every eigenvalue \(\lambda\):

\[
\boxed{m_g(\lambda)=m_a(\lambda).}
\]

The sum of the algebraic multiplicities of all eigenvalues equals \(n\). If the geometric multiplicity equals the algebraic multiplicity at each eigenvalue, the sum of the dimensions of the eigenspaces equals \(n\), so we have enough \(n\) independent eigenvectors to form a basis.

Conversely, if \(A\) is diagonalizable, the number of times an eigenvalue appears on the diagonal of \(D\) equals the number of independent eigenvectors in the corresponding eigenspace; therefore the two multiplicities are equal.

If the characteristic polynomial does not split into linear factors over \(\mathbb F\), the matrix cannot be diagonalized over that field, even though it may be diagonalizable over an extension field such as \(\mathbb C\).

## 5. Simple sufficient condition: having enough distinct eigenvalues

If an \(n\times n\) matrix has \(n\) distinct eigenvalues over the field \(\mathbb F\), then it is diagonalizable over \(\mathbb F\).

The reason is that eigenvectors corresponding to distinct eigenvalues are always linearly independent. One can prove this result by induction on the number of vectors: in a linear combination equal to 0, applying \(A-\lambda_kI\) eliminates the component corresponding to \(\lambda_k\); the remaining eigenvalues are still distinct, so by the induction hypothesis the corresponding coefficients equal 0, and then the last coefficient also equals 0.

This is a **sufficient condition**, not a necessary condition. A matrix can still be diagonalizable even with repeated eigenvalues, as long as the eigenspaces have sufficient dimension.

## 6. Example of a diagonalizable matrix with repeated eigenvalues

Consider:

\[
A=
\begin{bmatrix}
2&0&0\\
0&2&0\\
0&0&3
\end{bmatrix}.
\]

The matrix is already diagonal. Characteristic polynomial:

\[
p_A(t)=(t-2)^2(t-3).
\]

Eigenvalue 2 has algebraic multiplicity 2 and eigenspace:

\[
E_2=\operatorname{span}\{(1,0,0),(0,1,0)\},
\]

so its geometric multiplicity is 2.

Eigenvalue 3 has algebraic multiplicity 1 and eigenspace:

\[
E_3=\operatorname{span}\{(0,0,1)\},
\]

so its geometric multiplicity is 1.

At each eigenvalue, geometric multiplicity equals algebraic multiplicity. The matrix is diagonalizable even though it does not have three distinct eigenvalues.

This example shows that one must not use “having repeated eigenvalues” to conclude that a matrix is not diagonalizable.

## 7. Example of a non-diagonalizable matrix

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
p_A(t)=(t-2)^2.
\]

The only eigenvalue is \(\lambda=2\), with algebraic multiplicity 2.

Eigenspace:

\[
\begin{aligned}
E_2
&=\ker(A-2I)\\
&=\ker
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix}.
\end{aligned}
\]

The condition is \(v_2=0\), so:

\[
E_2=\operatorname{span}\{(1,0)\}.
\]

Since:

\[
m_g(2)=1<2=m_a(2),
\]

the matrix has only one independent eigenvector direction, not enough for two vectors to form a basis of \(\mathbb R^2\). Therefore \(A\) is not diagonalizable.

A matrix of this form is called a defective matrix. In Jordan form, the off-diagonal entry 1 represents a Jordan block of size greater than 1.

## 8. Example of constructing a diagonalization

Consider:

\[
A=
\begin{bmatrix}
1&1\\
0&2
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_A(t)=(t-1)(t-2).
\]

The two distinct eigenvalues are 1 and 2.

For \(\lambda_1=1\):

\[
(A-I)v=0
\Rightarrow
\begin{bmatrix}
0&1\\
0&1
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}=0,
\]

so \(y=0\). Choose:

\[
v_1=(1,0)^T.
\]

For \(\lambda_2=2\):

\[
(A-2I)v=0
\Rightarrow
\begin{bmatrix}
-1&1\\
0&0
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}=0,
\]

so \(y=x\). Choose:

\[
v_2=(1,1)^T.
\]

Form the matrix with eigenvectors as columns:

\[
P=
\begin{bmatrix}
1&1\\
0&1
\end{bmatrix},
\qquad
D=
\begin{bmatrix}
1&0\\
0&2
\end{bmatrix}.
\]

We have:

\[
P^{-1}=
\begin{bmatrix}
1&-1\\
0&1
\end{bmatrix}.
\]

Therefore:

\[
\boxed{A=PDP^{-1}.}
\]

One can verify by multiplying \(PDP^{-1}\) to recover the exact matrix \(A\).

## 9. The real field and the complex field

Diagonalizability depends on the field under consideration. A real matrix may not have enough real eigenvectors yet be diagonalizable over \(\mathbb C\).

Consider the rotation matrix:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Characteristic polynomial:

\[
p_R(t)=t^2+1.
\]

Over \(\mathbb R\), the polynomial has no roots, so \(R\) has no real eigenvalues and cannot be diagonalized over \(\mathbb R\).

Over \(\mathbb C\), the two eigenvalues are \(i\) and \(-i\). The vectors:

\[
v_1=(1,-i)^T,\qquad v_2=(1,i)^T
\]

satisfy respectively:

\[
Rv_1=iv_1,\qquad Rv_2=-iv_2.
\]

The two eigenvalues are distinct so the two eigenvectors are independent over \(\mathbb C\), and \(R\) is diagonalizable over \(\mathbb C\).

When saying a matrix is “diagonalizable”, one should specify the field \(\mathbb R\) or \(\mathbb C\) if that could affect the conclusion.

## 10. Real symmetric matrices and orthogonal diagonalization

A particularly important result is the **spectral theorem**:

> Every real symmetric matrix \(A=A^T\) is diagonalizable by an orthogonal matrix.

That is, there exist an orthogonal matrix \(Q\), satisfying:

\[
Q^TQ=I,
\]

and a diagonal matrix \(D\) such that:

\[
\boxed{A=QDQ^T.}
\]

The columns of \(Q\) form an orthonormal basis of eigenvectors of \(A\); all eigenvalues are real numbers.

Unlike general diagonalization \(A=PDP^{-1}\), orthogonal diagonalization has:

\[
Q^{-1}=Q^T.
\]

This ensures that the coordinate transformation preserves dot products, lengths, and angles.

### 10.1. Example of a symmetric matrix

Consider:

\[
A=
\begin{bmatrix}
2&1\\
1&2
\end{bmatrix}.
\]

Eigenvalues:

\[
\lambda_1=3,\qquad \lambda_2=1.
\]

Eigenvectors can be chosen as:

\[
v_1=(1,1)^T,\qquad v_2=(1,-1)^T.
\]

Normalize:

\[
q_1=\frac1{\sqrt2}(1,1)^T,\qquad
q_2=\frac1{\sqrt2}(1,-1)^T.
\]

Set:

\[
Q=\frac1{\sqrt2}
\begin{bmatrix}
1&1\\
1&-1
\end{bmatrix},
\qquad
D=
\begin{bmatrix}
3&0\\
0&1
\end{bmatrix}.
\]

Then \(Q^TQ=I\) and:

\[
A=QDQ^T.
\]

## 11. Criterion via the minimal polynomial

The minimal polynomial \(m_A(t)\) of a matrix \(A\) is the monic polynomial of lowest degree such that:

\[
m_A(A)=0.
\]

An equivalent criterion for diagonalization is:

\[
\boxed{
A\text{ is diagonalizable over }\mathbb F
\iff
m_A(t)\text{ splits into a product of distinct linear factors over }\mathbb F.
}
\]

That is, it can be written as:

\[
m_A(t)=(t-\lambda_1)(t-\lambda_2)\cdots(t-\lambda_s),
\]

where the \(\lambda_i\) are pairwise distinct and belong to \(\mathbb F\).

No linear factor is repeated. This criterion is especially useful in theory because it packages the diagonalization condition into a single polynomial; in concrete computations, checking eigenspaces is usually more direct.

## 12. Why is diagonalization useful?

If:

\[
A=PDP^{-1},
\]

then for any integer \(k\ge0\):

\[
\boxed{A^k=PD^kP^{-1}.}
\]

Because \(D\) is diagonal:

\[
D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k).
\]

Instead of multiplying the matrix \(A\) by itself many times, we only need to raise each eigenvalue to the \(k\)-th power and change bases.

Similarly, for the matrix exponential:

\[
e^{At}=Pe^{Dt}P^{-1},
\]

where:

\[
e^{Dt}=\operatorname{diag}(e^{\lambda_1t},\ldots,e^{\lambda_nt}).
\]

This is useful when solving systems of linear differential equations:

\[
\frac{dx}{dt}=Ax.
\]

The solution can be expressed as:

\[
x(t)=e^{At}x(0).
\]

Diagonalization also helps analyze long-term behavior:

- If \(|\lambda_i|<1\) for all eigenvalues, the eigencomponents shrink as \(A^k\) is iterated.
- If there is an eigenvalue with magnitude greater than 1, the component along the corresponding eigendirection can grow.
- An eigenvalue equal to 1 or with magnitude 1 can create a non-decaying component; the specific behavior also depends on the other eigenvalues and the initial vector.

For non-diagonalizable matrices, Jordan form or other methods still allow analyzing powers and matrix functions.

## 13. Procedure to check whether a matrix is diagonalizable

For \(A\in\mathbb F^{n\times n}\):

1. **Compute the characteristic polynomial**
   \[
   p_A(t)=\det(tI-A).
   \]
2. **Determine the eigenvalues** in the field under consideration and the algebraic multiplicity of each eigenvalue.
3. **Find the eigenspaces**
   \[
   E_\lambda=\ker(A-\lambda I).
   \]
4. **Compute geometric multiplicity**
   \[
   m_g(\lambda)=n-\operatorname{rank}(A-\lambda I).
   \]
5. **Compare multiplicities:** if the characteristic polynomial splits completely over the field under consideration, check \(m_g(\lambda)=m_a(\lambda)\) for every eigenvalue.
6. **Conclusion:** if the sum of the dimensions of the eigenspaces equals \(n\), the matrix is diagonalizable.
7. **Construct the diagonalization:** choose an eigenbasis, place the vectors as columns of \(P\), place the corresponding eigenvalues on the diagonal of \(D\), and verify \(AP=PD\).

When the matrix has distinct eigenvalues, the multiplicity comparison step can be replaced by directly concluding that eigenvectors corresponding to distinct eigenvalues are linearly independent.

## 14. Diagonalization in numerical computing

The diagonalization condition is an exact algebraic concept. In floating-point computation, one must also pay attention to stability:

- The matrix \(P\) may be nearly singular or have a very large condition number.
- Rounding errors when computing eigenvectors may make the transformation \(PDP^{-1}\) inaccurate.
- A nearly defective matrix may be very sensitive to small perturbations even if it is theoretically diagonalizable.
- For real symmetric matrices, eigenvalue algorithms usually have good stability and can use an orthonormal basis.

Therefore, theoretical diagonalizability does not mean every computation based on \(P^{-1}\) is numerically stable. In applications, one should use well-tested linear algebra libraries and choose an appropriate decomposition.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming having eigenvalues is enough to diagonalize | Having eigenvalues does not guarantee enough independent eigenvectors | Check the sum of the dimensions of the eigenspaces |
| Assuming repeated eigenvalues make a matrix non-diagonalizable | A repeated eigenvalue can still have geometric multiplicity equal to algebraic multiplicity | Compare \(m_g\) and \(m_a\) |
| Using the condition of \(n\) distinct eigenvalues as a necessary condition | This is only a sufficient condition | Use the eigenbasis criterion or multiplicities |
| Confusing algebraic multiplicity with geometric multiplicity | One counts polynomial roots, the other counts eigenspace dimension | Compute each multiplicity separately |
| Ignoring the scalar field under consideration | A real matrix may only be diagonalizable over \(\mathbb C\) | Specify \(\mathbb R\) or \(\mathbb C\) |
| Placing eigenvectors as rows of \(P\) while using \(A=PDP^{-1}\) | The correct convention is eigenvectors in columns | Check the identity \(AP=PD\) |
| Placing eigenvalues in the wrong order in \(D\) | The columns of \(P\) and diagonal entries must match | Keep the same order when forming \(P,D\) |
| Confusing \(P^{-1}AP=D\) with \(PAP^{-1}=D\) | Matrix multiplication order does not commute | Start from \(AP=PD\) |
| Assuming every symmetric matrix can just use an arbitrary \(P\) | The spectral theorem guarantees a suitable orthogonal matrix \(Q\) | Find an orthonormal basis of eigenvectors |
| Ignoring numerical conditioning when inverting \(P\) | A matrix may be diagonalizable yet numerically sensitive | Check the condition number and use stable algorithms |

## 16. Self-check exercises

**Question 1.** State the definition of diagonalization of a square matrix.

**Question 2.** State the necessary and sufficient condition for an \(n\times n\) matrix to be diagonalizable in terms of an eigenbasis.

**Question 3.** Distinguish algebraic multiplicity and geometric multiplicity of an eigenvalue.

**Question 4.** Why is a matrix with \(n\) distinct eigenvalues diagonalizable?

**Question 5.** Is the matrix \(\operatorname{diag}(2,2,3)\) diagonalizable despite having a repeated eigenvalue? Explain.

**Question 6.** Consider \(A=\begin{bmatrix}2&1\\0&2\end{bmatrix}\). Find the algebraic multiplicity and geometric multiplicity of the eigenvalue and draw a conclusion.

**Question 7.** Why is the rotation matrix \(\begin{bmatrix}0&-1\\1&0\end{bmatrix}\) not diagonalizable over \(\mathbb R\) yet diagonalizable over \(\mathbb C\)?

**Question 8.** State the spectral theorem for real symmetric matrices.

**Question 9.** If \(A=PDP^{-1}\), write the formula for \(A^k\) in terms of \(P,D\).

### Answer hints

1. There exist an invertible matrix \(P\) and a diagonal matrix \(D\) such that \(A=PDP^{-1}\).
2. The matrix has \(n\) linearly independent eigenvectors forming a basis of \(\mathbb F^n\).
3. Algebraic multiplicity is how many times the root appears in the characteristic polynomial; geometric multiplicity is \(\dim\ker(A-\lambda I)\).
4. Eigenvectors corresponding to distinct eigenvalues are linearly independent; \(n\) such vectors form a basis.
5. Yes. Eigenvalue 2 has both algebraic and geometric multiplicity equal to 2; eigenvalue 3 has both multiplicities equal to 1.
6. The characteristic polynomial is \((t-2)^2\), algebraic multiplicity 2; the eigenspace is \(\operatorname{span}\{(1,0)^T\}\), geometric multiplicity 1; the matrix is not diagonalizable.
7. The characteristic polynomial \(t^2+1\) has no real roots but has two distinct complex roots \(i,-i\).
8. Every real symmetric matrix is orthogonally diagonalizable: \(A=QDQ^T\), with \(Q^TQ=I\) and \(D\) real diagonal.
9. \(A^k=PD^kP^{-1}\), with \(D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k)\).

## Conclusion

A square matrix is diagonalizable if and only if it has \(n\) linearly independent eigenvectors to form a basis. When the characteristic polynomial splits completely over the field under consideration, the equivalent condition is that the geometric multiplicity equals the algebraic multiplicity at every eigenvalue. Having \(n\) distinct eigenvalues is a convenient sufficient condition, but repeated eigenvalues do not prevent diagonalization if the eigenspaces still have sufficient dimension. An eigenbasis turns the transformation into independent scaling along each coordinate, helping compute powers, matrix functions, and analyze linear systems. For real symmetric matrices, the spectral theorem further guarantees an orthonormal eigenbasis and orthogonal diagonalization.