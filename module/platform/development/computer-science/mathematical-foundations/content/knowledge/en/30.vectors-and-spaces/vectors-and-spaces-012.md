# Orthogonality, orthonormality, and projections

In computer science, we often need to decompose a vector into a component lying in a subspace and a residual difference perpendicular to that subspace. For example, when approximating data with a linear model, we seek the vector in the space spanned by the columns of a matrix whose distance to the data is smallest. When constructing an orthonormal basis, we turn linearly independent vectors into perpendicular unit-length directions so that computations are more stable and simpler.

The three concepts **orthogonality**, **orthonormality**, and **projection** are closely linked. Orthogonality describes two directions that are perpendicular with respect to the inner product; orthonormality refers to a normalized orthogonal system of vectors; projection extracts the component of a vector lying along a direction or within a subspace. These ideas are foundational to least squares, QR decomposition, signal processing, and many machine learning methods.

## 1. Dot product and vector length

In Euclidean space \(\mathbb R^n\), for two vectors:

\[
u=(u_1,\ldots,u_n),\qquad
v=(v_1,\ldots,v_n),
\]

the standard dot product is defined as:

\[
\boxed{
u\cdot v=\sum_{i=1}^{n}u_iv_i=u^Tv.
}
\]

Length (Euclidean norm) of the vector \(v\):

\[
\boxed{
\|v\|=\sqrt{v\cdot v}
=\sqrt{\sum_{i=1}^{n}v_i^2}.
}
\]

If \(v\ne0\), the unit vector in the same direction as \(v\) is:

\[
\widehat v=\frac{v}{\|v\|}.
\]

Some properties of the dot product:

- Commutative: \(u\cdot v=v\cdot u\).
- Linear in each component: \((u+v)\cdot w=u\cdot w+v\cdot w\).
- Scalar multiplication: \((cu)\cdot v=c(u\cdot v)\).
- Non-negative: \(v\cdot v\ge0\), and equals 0 when \(v=0\).

The dot product is related to the angle \(\theta\) between two nonzero vectors:

\[
u\cdot v=\|u\|\|v\|\cos\theta.
\]

Therefore the dot product equals 0 when the angle between the two vectors is \(90^\circ\).

## 2. Orthogonality

Two vectors \(u,v\) are called **orthogonal** if:

\[
\boxed{u\cdot v=0}.
\]

We also write \(u\perp v\). If both vectors are nonzero, this is equivalent to the angle between them being \(90^\circ\).

Example:

\[
u=(1,2),\qquad v=(2,-1).
\]

We have:

\[
u\cdot v=1\cdot2+2\cdot(-1)=2-2=0.
\]

Thus \(u\) and \(v\) are orthogonal.

**Note:** the zero vector is orthogonal to every vector by the dot product definition, yet has no defined direction and cannot be normalized into a unit vector. When speaking of an orthogonal system used as a basis, we usually require the component vectors to all be nonzero.

### 2.1. Orthogonality between a vector and a subspace

Let \(W\) be a subspace of \(\mathbb R^n\). A vector \(v\) is orthogonal to \(W\) if:

\[
v\cdot w=0\qquad\text{for all }w\in W.
\]

The set of all vectors orthogonal to \(W\) is called the **orthogonal complement**:

\[
\boxed{
W^\perp=\{v\in\mathbb R^n:
v\cdot w=0\text{ for all }w\in W\}.
}
\]

In finite-dimensional Euclidean space:

\[
\dim W+\dim W^\perp=n.
\]

Moreover:

\[
\mathbb R^n=W\oplus W^\perp.
\]

This means every vector in \(\mathbb R^n\) can be uniquely expressed as the sum of a vector in \(W\) and a vector in \(W^\perp\).

## 3. Orthogonal and orthonormal systems of vectors

A set of nonzero vectors \(\{v_1,\ldots,v_k\}\) is an **orthogonal system** if:

\[
v_i\cdot v_j=0
\qquad\text{when }i\ne j.
\]

If each vector also has length equal to 1:

\[
\|v_i\|=1,
\]

then the system is called an **orthonormal system** (or orthonormal set).

Combining both conditions:

\[
\boxed{
v_i\cdot v_j=
\begin{cases}
1,&i=j,\\
0,&i\ne j.
\end{cases}
}
\]

### 3.1. Example in \(\mathbb R^2\)

Consider:

\[
q_1=\left(\frac1{\sqrt2},\frac1{\sqrt2}\right),
\qquad
q_2=\left(\frac1{\sqrt2},-\frac1{\sqrt2}\right).
\]

Lengths:

\[
\|q_1\|^2=\frac12+\frac12=1,
\qquad
\|q_2\|^2=\frac12+\frac12=1.
\]

Dot product:

\[
q_1\cdot q_2=\frac12-\frac12=0.
\]

Thus \(\{q_1,q_2\}\) is an orthonormal basis of \(\mathbb R^2\).

### 3.2. A nonzero orthogonal system is always linearly independent

Suppose \(v_1,\ldots,v_k\) are pairwise orthogonal and all nonzero. Consider:

\[
c_1v_1+\cdots+c_kv_k=0.
\]

Take the dot product of both sides with \(v_j\):

\[
c_1(v_1\cdot v_j)+\cdots+
c_k(v_k\cdot v_j)=0.
\]

Because the vectors are pairwise orthogonal, only one term remains:

\[
c_j\|v_j\|^2=0.
\]

Since \(v_j\ne0\), we have \(\|v_j\|^2>0\), which gives \(c_j=0\). This holds for every \(j\), so the vectors are linearly independent.

This result makes checking linear independence easy once an orthogonal system is available.

## 4. Pythagorean theorem for vectors

If \(u\perp v\), then:

\[
\|u+v\|^2
=(u+v)\cdot(u+v).
\]

Expanding:

\[
\begin{aligned}
\|u+v\|^2
&=u\cdot u+2u\cdot v+v\cdot v\\
&=\|u\|^2+\|v\|^2.
\end{aligned}
\]

Therefore:

\[
\boxed{
u\perp v
\Rightarrow
\|u+v\|^2=\|u\|^2+\|v\|^2.
}
\]

This is the Pythagorean theorem in vector language. It is the basis for decomposing the squared length of a vector into the sum of squared lengths of orthogonal components.

## 5. Projection onto a vector

Given a vector \(u\ne0\) and a vector \(v\). The **orthogonal projection** of \(v\) onto the line spanned by \(u\) is:

\[
\boxed{
\operatorname{proj}_{u}(v)
=\frac{v\cdot u}{u\cdot u}u.
}
\]

Set:

\[
p=\operatorname{proj}_{u}(v).
\]

Residual:

\[
r=v-p.
\]

From the formula:

\[
\begin{aligned}
r\cdot u
&=\left(v-\frac{v\cdot u}{u\cdot u}u\right)\cdot u\\
&=v\cdot u-\frac{v\cdot u}{u\cdot u}(u\cdot u)\\
&=0.
\end{aligned}
\]

Therefore \(r\perp u\). We have decomposed:

\[
\boxed{v=p+r}
\]

where the component \(p\) lies on the line spanned by \(u\), and \(r\) is perpendicular to that line.

### 5.1. When the direction vector is normalized

If \(q\) is a unit vector, \(\|q\|=1\), then:

\[
\boxed{
\operatorname{proj}_{q}(v)=(v\cdot q)q.
}
\]

Using a unit vector makes the formula simpler because the denominator \(q\cdot q=1\).

### 5.2. Example of projecting onto the horizontal axis

Given:

\[
v=(3,4),\qquad u=(1,0).
\]

We have:

\[
v\cdot u=3,\qquad u\cdot u=1.
\]

Thus:

\[
\operatorname{proj}_{u}(v)=3(1,0)=(3,0).
\]

Residual:

\[
r=(3,4)-(3,0)=(0,4).
\]

Check:

\[
r\cdot u=(0,4)\cdot(1,0)=0.
\]

The component \((3,0)\) is the part of \(v\) along the horizontal axis; the part \((0,4)\) is perpendicular to that axis.

### 5.3. Example of projecting onto an arbitrary line

Given:

\[
v=(4,1),\qquad u=(1,2).
\]

We compute:

\[
v\cdot u=4+2=6,\qquad
u\cdot u=1+4=5.
\]

Therefore:

\[
p=\operatorname{proj}_{u}(v)
=\frac65(1,2)
=\left(\frac65,\frac{12}5\right).
\]

Residual:

\[
r=v-p
=\left(\frac{14}5,-\frac75\right).
\]

Check orthogonality:

\[
r\cdot u
=\frac{14}5-\frac{14}5=0.
\]

## 6. Projection onto a subspace with an orthonormal basis

Let \(W\) be a subspace with an orthonormal basis:

\[
\{q_1,q_2,\ldots,q_k\}.
\]

The orthogonal projection of \(v\) onto \(W\) is:

\[
\boxed{
\operatorname{proj}_W(v)
=\sum_{i=1}^{k}(v\cdot q_i)q_i.
}
\]

Each number \(v\cdot q_i\) is the coefficient of the component of \(v\) along the direction \(q_i\).

Set:

\[
p=\operatorname{proj}_W(v),\qquad r=v-p.
\]

For each \(j\):

\[
\begin{aligned}
r\cdot q_j
&=v\cdot q_j-
\sum_{i=1}^{k}(v\cdot q_i)(q_i\cdot q_j)\\
&=v\cdot q_j-(v\cdot q_j)\\
&=0.
\end{aligned}
\]

Since the \(q_j\) span \(W\), the residual \(r\) is orthogonal to all of \(W\):

\[
r\in W^\perp.
\]

Therefore:

\[
\boxed{
v=\operatorname{proj}_W(v)
+\left(v-\operatorname{proj}_W(v)\right)
}
\]

with the first component belonging to \(W\) and the second component belonging to \(W^\perp\).

## 7. Example of projecting onto a plane

Consider the subspace:

\[
W=\{(x,y,z)\in\mathbb R^3:x+y+z=0\}.
\]

The two vectors:

\[
q_1=\frac1{\sqrt2}(1,-1,0),
\qquad
q_2=\frac1{\sqrt6}(1,1,-2)
\]

form an orthonormal basis of \(W\). Indeed, each vector has length 1, their dot product equals 0, and both satisfy the equation \(x+y+z=0\).

Project:

\[
v=(1,2,3)
\]

onto \(W\):

\[
v\cdot q_1=-\frac1{\sqrt2},
\qquad
v\cdot q_2=-\frac3{\sqrt6}.
\]

Therefore:

\[
\begin{aligned}
p
&=(v\cdot q_1)q_1+(v\cdot q_2)q_2\\
&=-\frac12(1,-1,0)-\frac12(1,1,-2)\\
&=(-1,0,1).
\end{aligned}
\]

Residual:

\[
r=v-p=(2,2,2).
\]

We have \(p\in W\) because \(-1+0+1=0\), and \(r\) is orthogonal to \(W\) because:

\[
r\cdot q_1=0,\qquad r\cdot q_2=0.
\]

This example illustrates decomposing a vector into a component lying on the plane and a component perpendicular to the plane.

## 8. Closest-point property of projection

Among all vectors \(w\in W\), the projection \(p=\operatorname{proj}_W(v)\) is the vector closest to \(v\) in the Euclidean norm:

\[
\boxed{
\|v-p\|\le\|v-w\|
\quad\text{for all }w\in W.
}
\]

### 8.1. Proof

Because \(p\in W\) and \(w\in W\), the difference \(p-w\) also belongs to \(W\). On the other hand, \(v-p\in W^\perp\), so:

\[
(v-p)\cdot(p-w)=0.
\]

Write:

\[
v-w=(v-p)+(p-w).
\]

Applying the Pythagorean theorem:

\[
\|v-w\|^2
=\|v-p\|^2+\|p-w\|^2
\ge\|v-p\|^2.
\]

Taking square roots of both sides:

\[
\|v-w\|\ge\|v-p\|.
\]

Equality holds only when \(w=p\), so the projection is the unique closest point in the subspace \(W\).

This is why projections appear in data approximation and least squares problems.

## 9. Orthogonal projection matrices

Suppose the columns of a matrix \(Q\in\mathbb R^{n\times k}\) form an orthonormal basis of \(W\):

\[
Q=[q_1\ q_2\ \cdots\ q_k].
\]

Because the columns are orthonormal:

\[
Q^TQ=I_k.
\]

The projection onto \(W\) can be written as:

\[
\boxed{p=QQ^Tv}.
\]

The matrix:

\[
\boxed{P=QQ^T}
\]

is called the orthogonal projection matrix onto \(W\).

### 9.1. Properties of projection matrices

The matrix \(P\) satisfies:

**Symmetry**

\[
P^T=(QQ^T)^T=QQ^T=P.
\]

**Idempotence**

\[
\begin{aligned}
P^2
&=QQ^TQQ^T\\
&=Q(Q^TQ)Q^T\\
&=Q I_k Q^T\\
&=P.
\end{aligned}
\]

**The image of \(P\) is \(W\):** for every \(v\), \(Pv\) is a linear combination of the columns of \(Q\), so \(Pv\in W\). Conversely, if \(w=Qc\in W\), then:

\[
Pw=QQ^TQc=Q c=w.
\]

Therefore \(P\) leaves every vector in \(W\) unchanged.

**The residual is orthogonal to \(W\):**

\[
Q^T(v-Pv)=Q^Tv-Q^TQQ^Tv=0.
\]

### 9.2. Projection onto a line

If \(u\ne0\) is a direction vector of the line, the projection matrix is:

\[
\boxed{
P=\frac{uu^T}{u^Tu}.
}
\]

Then \(Pv\) is precisely \(\operatorname{proj}_u(v)\).

## 10. Projection matrix when the basis is not orthonormal

Suppose the columns of \(A\in\mathbb R^{n\times k}\) are linearly independent yet not orthonormal. The column space:

\[
W=\operatorname{Col}(A).
\]

The orthogonal projection matrix onto \(W\) is:

\[
\boxed{
P=A(A^TA)^{-1}A^T.
}
\]

The matrix \(A^TA\) is invertible because the columns of \(A\) are linearly independent.

If the columns are not linearly independent, this inverse formula cannot be used directly; one can use a full-rank decomposition, the Moore–Penrose pseudoinverse, or remove dependent columns.

This projection matrix is still symmetric and idempotent:

\[
P^T=P,\qquad P^2=P.
\]

In numerical computation, one should usually not compute the inverse of \(A^TA\) explicitly. QR decomposition or more stable methods are usually preferred.

## 11. Orthonormalization via Gram–Schmidt

If we have linearly independent vectors that are not yet orthogonal, the **Gram–Schmidt** algorithm turns them into an orthonormal system spanning the same subspace.

Given linearly independent vectors:

\[
a_1,a_2,\ldots,a_k.
\]

First:

\[
u_1=a_1,\qquad q_1=\frac{u_1}{\|u_1\|}.
\]

For step \(j\ge2\):

\[
u_j=a_j-\sum_{i=1}^{j-1}(a_j\cdot q_i)q_i,
\]

\[
\boxed{q_j=\frac{u_j}{\|u_j\|}}.
\]

We subtract from \(a_j\) all components along the orthonormal directions already constructed. The remaining part \(u_j\) is orthogonal to \(q_1,\ldots,q_{j-1}\), and is then normalized to have length 1.

If the input vectors are linearly independent, \(u_j\ne0\) at every step.

### 11.1. Gram–Schmidt example

Given:

\[
a_1=(1,1),\qquad a_2=(1,0).
\]

Step 1:

\[
u_1=(1,1),\qquad
q_1=\frac1{\sqrt2}(1,1).
\]

Step 2:

\[
\begin{aligned}
u_2
&=a_2-(a_2\cdot q_1)q_1\\
&=(1,0)-\frac1{\sqrt2}\frac1{\sqrt2}(1,1)\\
&=(1,0)-\left(\frac12,\frac12\right)\\
&=\left(\frac12,-\frac12\right).
\end{aligned}
\]

Length:

\[
\|u_2\|=\sqrt{\frac14+\frac14}=\frac1{\sqrt2}.
\]

Normalize:

\[
q_2=\frac1{\sqrt2}(1,-1).
\]

Check:

\[
q_1\cdot q_2=\frac12-\frac12=0,
\qquad
\|q_1\|=\|q_2\|=1.
\]

Thus \(\{q_1,q_2\}\) is an orthonormal system spanning the same \(\mathbb R^2\) as the two initial vectors.

## 12. Connection to least squares

Given a system of linear equations:

\[
Ax=b,
\]

where \(A\in\mathbb R^{m\times n}\), \(b\in\mathbb R^m\). If the system has no exact solution, we seek \(\widehat x\) such that:

\[
\boxed{
\widehat x=\arg\min_x\|Ax-b\|^2.
}
\]

The vector \(A\widehat x\) is the orthogonal projection of \(b\) onto the column space \(\operatorname{Col}(A)\). Therefore the residual:

\[
r=b-A\widehat x
\]

must be orthogonal to every column of \(A\):

\[
\boxed{A^Tr=0}.
\]

Substituting \(r=b-A\widehat x\):

\[
A^T(b-A\widehat x)=0.
\]

This yields the **normal equations**:

\[
\boxed{
A^TA\widehat x=A^Tb.
}
\]

If \(A\) has full column rank, the least squares solution is:

\[
\widehat x=(A^TA)^{-1}A^Tb.
\]

In computational practice, QR decomposition is often used to solve least squares problems more stably than forming \(A^TA\) and inverting it.

### 12.1. Example: approximating by a constant

We have three observations:

\[
b=(1,2,2)^T.
\]

To approximate all three values by the same constant \(c\), set:

\[
A=
\begin{bmatrix}
1\\1\\1
\end{bmatrix},
\qquad x=c.
\]

Problem:

\[
\min_c\left\|
\begin{bmatrix}1\\2\\2\end{bmatrix}
-
\begin{bmatrix}c\\c\\c\end{bmatrix}
\right\|^2.
\]

Normal equation:

\[
A^TAc=A^Tb.
\]

We have:

\[
A^TA=3,\qquad A^Tb=1+2+2=5.
\]

Therefore:

\[
\widehat c=\frac53.
\]

Approximation vector:

\[
p=A\widehat c=
\left(\frac53,\frac53,\frac53\right)^T.
\]

Residual:

\[
r=b-p=
\left(-\frac23,\frac13,\frac13\right)^T.
\]

Check:

\[
A^Tr=-\frac23+\frac13+\frac13=0.
\]

Thus the residual is orthogonal to the column space of \(A\), matching the projection property.

## 13. QR decomposition

If the columns of \(A\) are linearly independent, we can write:

\[
\boxed{A=QR},
\]

where:

- The columns of \(Q\) are orthonormal.
- \(R\) is an invertible upper triangular matrix.

QR decomposition is constructed by orthonormalizing the columns (such as Gram–Schmidt or Householder transformations).

It is useful because:

- It helps solve least squares systems without inverting \(A^TA\).
- It separates orthonormal directions \(Q\) from combination coefficients \(R\).
- It supports numerical algorithms in linear algebra.

With \(A=QR\), the problem:

\[
\min_x\|Ax-b\|
\]

becomes:

\[
\min_x\|QRx-b\|.
\]

Because \(Q\) has orthonormal columns, we can project \(b\) onto the column space of \(Q\), and then solve a triangular system for \(R\).

## 14. Other applications

### 14.1. Decorrelation and data representation

Orthogonal directions help separate components that do not overlap under the dot product. In data analysis, the principal components of PCA are chosen to be orthogonal; after normalization, they form orthonormal directions.

Geometric orthogonality does not automatically imply statistical independence. Two uncorrelated random variables are independent only under additional conditions, such as when they follow a joint normal distribution.

### 14.2. Signal processing

A signal can be represented in terms of orthogonal basis functions. Projection coefficients indicate the amount of the signal component along each basis direction. With an orthonormal basis, reconstructing the signal or computing its energy becomes convenient.

### 14.3. Optimization

In optimization, a gradient can be decomposed into a component along the feasible space and a component orthogonal to that space. Projection helps bring a point back onto a set of linear constraints or a subspace.

### 14.4. Computer graphics

Projections onto directions or planes are used in coordinate transformations, computing normal components, and motion analysis. Orthogonal unit vectors form a convenient coordinate frame for describing positions and orientations.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Confusing orthogonal with orthonormal | Orthogonal requires only dot product 0; orthonormal also requires length 1 | Check both dot product and norm |
| Normalizing the zero vector | Cannot divide by norm 0 | Normalize only nonzero vectors |
| Using the projection formula while forgetting the denominator \(u\cdot u\) | The formula simplifies only when \(u\) is a unit vector | Use \((v\cdot u)/(u\cdot u)\,u\) |
| Confusing \(v-p\) with the projection component | \(p\) is the component in the space; \(v-p\) is the orthogonal residual | Check \(p\in W\) and \(v-p\in W^\perp\) |
| Using a sum of projection coefficients when the basis is not orthonormal | The simple sum formula assumes orthonormal basis vectors | Orthonormalize or use the matrix \(A(A^TA)^{-1}A^T\) |
| Assuming \(P^2=P\) suffices for an orthogonal projection | Oblique projections can also be idempotent | For an orthogonal projection, also check \(P^T=P\) |
| Inverting \(A^TA\) when columns of \(A\) are dependent | The matrix \(A^TA\) is singular | Check rank or use QR/SVD |
| Confusing the least squares residual with the zero vector | The system \(Ax=b\) may have no exact solution | The residual only needs to be orthogonal to the column space of \(A\) |
| Treating two orthogonal vectors as two independent random variables | Orthogonality is an algebraic/geometric property | Distinguish dot product from probabilistic independence |
| Ignoring numerical errors in classical Gram–Schmidt | Computed vectors can lose orthogonality due to rounding | Use modified Gram–Schmidt or Householder when numerical stability is needed |

## 16. Self-check exercises

**Question 1.** Define two orthogonal vectors using the dot product.

**Question 2.** Check whether \(u=(2,1)\) and \(v=(1,-2)\) are orthogonal.

**Question 3.** Distinguish an orthogonal system from an orthonormal system.

**Question 4.** Compute the projection of \(v=(3,4)\) onto the line spanned by \(u=(1,0)\).

**Question 5.** Let \(q_1,q_2\) be an orthonormal basis of \(W\). Write the formula for projecting \(v\) onto \(W\).

**Question 6.** State two algebraic properties of an orthogonal projection matrix \(P\).

**Question 7.** Given \(a_1=(1,1)\), \(a_2=(1,0)\). Compute an orthonormal system using Gram–Schmidt.

**Question 8.** Why is the residual in the least squares problem orthogonal to every column of \(A\)?

### Suggested answers

1. \(u\perp v\) when \(u\cdot v=0\).
2. \(u\cdot v=2-2=0\), so they are orthogonal.
3. An orthogonal system has pairwise orthogonal vectors; an orthonormal system also requires each vector to have norm 1.
4. \(\operatorname{proj}_u(v)=(v\cdot u)/(u\cdot u)\,u=(3,0)\).
5. \(\operatorname{proj}_W(v)=(v\cdot q_1)q_1+(v\cdot q_2)q_2\).
6. \(P^T=P\) and \(P^2=P\).
7. \(q_1=(1,1)/\sqrt2\), \(q_2=(1,-1)/\sqrt2\).
8. At the optimal solution, the residual \(r=b-A\widehat x\) is perpendicular to the column space; equivalently \(A^Tr=0\), which is the optimality condition for least squares.

## Conclusion

Two vectors are orthogonal when their dot product equals 0; an orthonormal system consists of pairwise orthogonal vectors all having length 1. Orthogonal projection decomposes a vector into a component belonging to a subspace and a residual perpendicular to that subspace; the projection component is the closest point in the subspace under the Euclidean norm. When the basis is orthonormal, projection has a sum-of-coefficients formula and matrix \(P=QQ^T\), satisfying \(P^T=P\) and \(P^2=P\). Gram–Schmidt produces orthonormal bases, while projection properties explain the normal equations and least squares solutions. These are core tools in linear algebra, data processing, and scientific computing.
