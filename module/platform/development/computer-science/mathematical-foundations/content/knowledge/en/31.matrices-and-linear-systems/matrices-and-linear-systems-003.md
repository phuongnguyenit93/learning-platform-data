# Matrix representations of linear transformations

## 1. From transformation rules to matrices

In many problems, we need to transform an input vector into an output vector. For example, a point in the plane can be rotated, scaled, or projected onto an axis; a data record can be converted into a new feature set; a system state can be transformed into another coordinate system.

A unified way to describe such transformations is a **linear transformation** (or linear map). Once bases are chosen for the input and output spaces, every linear transformation between finite-dimensional spaces can be represented by a matrix. Matrices allow performing the transformation via matrix-vector multiplication.

The goal of this lesson is to understand why matrices represent linear transformations, how to construct a matrix from the images of basis vectors, how to use a matrix to compute outputs, and how matrices change when composing transformations.

## 2. Linear transformations

### 2.1. Definition

Given two vector spaces \(V,W\) over the same number field, usually \(\mathbb R\). A map \(T:V\rightarrow W\) is called **linear** if for all \(\mathbf u,\mathbf v\in V\) and all scalars \(a,b\):

\[
\boxed{T(a\mathbf u+b\mathbf v)=aT(\mathbf u)+bT(\mathbf v).}
\]

This condition is equivalent to two properties:

\[
T(\mathbf u+\mathbf v)=T(\mathbf u)+T(\mathbf v)
\]

and

\[
T(a\mathbf u)=aT(\mathbf u).
\]

In other words, a linear transformation preserves vector addition and scalar multiplication. It also always maps the zero vector to the zero vector:

\[
T(\mathbf 0_V)=\mathbf 0_W.
\]

The last property is a necessary condition to quickly detect some nonlinear maps: if \(T(\mathbf 0_V)\ne\mathbf 0_W\), then \(T\) is definitely not linear.

### 2.2. Example of a linear transformation

Consider the map \(T:\mathbb R^2\rightarrow\mathbb R^2\):

\[
T(x,y)=(2x-y,\ x+3y).
\]

Each output component is a linear combination of \(x,y\), with no independent additive constant. We have:

\[
\begin{aligned}
T(a(x_1,y_1)+b(x_2,y_2))
&=T(ax_1+bx_2,\ ay_1+by_2)\\
&=(2(ax_1+bx_2)-(ay_1+by_2),\\
&\quad ax_1+bx_2+3(ay_1+by_2))\\
&=aT(x_1,y_1)+bT(x_2,y_2).
\end{aligned}
\]

Thus \(T\) is a linear transformation.

### 2.3. Nonlinear examples

Consider \(S:\mathbb R^2\rightarrow\mathbb R^2\):

\[
S(x,y)=(x+1,y).
\]

We have \(S(0,0)=(1,0)\ne(0,0)\), so \(S\) is not linear. This is a translation; it is an affine transformation.

Another example is \(R(x,y)=(x^2,y)\). This map does not preserve scalar multiplication in general, because \(R(2x,2y)=(4x^2,2y)\) is not equal to \(2R(x,y)=(2x^2,2y)\) for \(x\ne0\).

Multiplying a matrix by a vector always produces a linear transformation. Therefore, a nonlinear map cannot be represented solely by multiplication with a fixed matrix in ordinary coordinates. For an affine map \(x\mapsto Ax+b\), the translation component \(b\) must be kept additionally.

## 3. Bases and coordinates of vectors

### 3.1. Standard basis of \(\mathbb R^n\)

The standard basis of \(\mathbb R^n\) consists of \(n\) vectors:

\[
\mathbf e_1=
\begin{bmatrix}1\\0\\\vdots\\0\end{bmatrix},\quad
\mathbf e_2=
\begin{bmatrix}0\\1\\\vdots\\0\end{bmatrix},\quad
\ldots,\quad
\mathbf e_n=
\begin{bmatrix}0\\0\\\vdots\\1\end{bmatrix}.
\]

Every vector \(\mathbf x=(x_1,\ldots,x_n)^T\) can be written uniquely in the form:

\[
\boxed{\mathbf x=x_1\mathbf e_1+x_2\mathbf e_2+\cdots+x_n\mathbf e_n.}
\]

The coefficients \(x_1,\ldots,x_n\) are precisely the coordinates of \(\mathbf x\) in the standard basis.

### 3.2. Why is knowing the images of the basis vectors enough?

Suppose \(T:\mathbb R^n\rightarrow\mathbb R^m\) is a linear transformation. Because every \(\mathbf x\in\mathbb R^n\) is a linear combination of the standard basis vectors, linearity gives:

\[
\begin{aligned}
T(\mathbf x)
&=T\left(\sum_{j=1}^{n}x_j\mathbf e_j\right)\\
&=\sum_{j=1}^{n}x_jT(\mathbf e_j).
\end{aligned}
\]

Thus, knowing \(T(\mathbf e_1),\ldots,T(\mathbf e_n)\) is sufficient to determine \(T\) on every input vector. This is the foundation for constructing the matrix representing the map.

## 4. Constructing the representation matrix

### 4.1. Definition with respect to the standard basis

Given a linear transformation \(T:\mathbb R^n\rightarrow\mathbb R^m\). The matrix representing \(T\) with respect to the standard basis, denoted \(A\), is formed by placing the images of the standard basis vectors as its columns:

\[
\boxed{
A=\begin{bmatrix}
T(\mathbf e_1)&T(\mathbf e_2)&\cdots&T(\mathbf e_n)
\end{bmatrix}.
}
\]

Since each \(T(\mathbf e_j)\) belongs to \(\mathbb R^m\), the matrix \(A\) has \(m\) rows and \(n\) columns, i.e., dimensions \(m\times n\).

For all \(\mathbf x\in\mathbb R^n\):

\[
\boxed{T(\mathbf x)=A\mathbf x.}
\]

This matrix is unique for the map \(T\) once the bases used for representation are fixed.

### 4.2. Proof of the formula \(T(\mathbf x)=A\mathbf x\)

Write \(\mathbf x\) in the standard basis:

\[
\mathbf x=x_1\mathbf e_1+\cdots+x_n\mathbf e_n.
\]

By linearity of \(T\):

\[
T(\mathbf x)=x_1T(\mathbf e_1)+\cdots+x_nT(\mathbf e_n).
\]

On the other hand, multiplying the matrix \(A\) by the column vector \(\mathbf x\) also forms the exact linear combination of the columns of \(A\), with coefficients \(x_1,\ldots,x_n\):

\[
A\mathbf x
=x_1T(\mathbf e_1)+\cdots+x_nT(\mathbf e_n).
\]

Thus \(T(\mathbf x)=A\mathbf x\).

### 4.3. Example of constructing a matrix from a map

Given \(T:\mathbb R^2\rightarrow\mathbb R^3\):

\[
T(x,y)=(2x-y,\ x+3y,\ 4y).
\]

The standard basis of \(\mathbb R^2\) is

\[
\mathbf e_1=(1,0),\qquad \mathbf e_2=(0,1).
\]

Compute the image of each vector:

\[
T(\mathbf e_1)=T(1,0)=(2,1,0),
\]

\[
T(\mathbf e_2)=T(0,1)=(-1,3,4).
\]

Placing these two images as columns, we obtain:

\[
\boxed{
A=
\begin{bmatrix}
2&-1\\
1&3\\
0&4
\end{bmatrix}.
}
\]

Check with a vector \(\mathbf x=(x,y)^T\):

\[
\begin{aligned}
A\mathbf x
&=
\begin{bmatrix}
2&-1\\
1&3\\
0&4
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}\\
&=
\begin{bmatrix}
2x-y\\
x+3y\\
4y
\end{bmatrix}
=T(x,y).
\end{aligned}
\]

The matrix has 3 rows because the output has 3 components and 2 columns because the input has 2 components.

## 5. Computing the image of a vector using a matrix

Once the representation matrix \(A\) is obtained, we compute the image of an input by the multiplication \(A\mathbf x\).

Continuing the example above, with \(\mathbf x=(2,-1)^T\):

\[
\begin{aligned}
T(2,-1)
&=
\begin{bmatrix}
2&-1\\
1&3\\
0&4
\end{bmatrix}
\begin{bmatrix}2\\-1\end{bmatrix}\\
&=
\begin{bmatrix}
2(2)-(-1)\\
2+3(-1)\\
4(-1)
\end{bmatrix}\\
&=\boxed{\begin{bmatrix}5\\-1\\-4\end{bmatrix}}.
\end{aligned}
\]

We can check directly from the formula of \(T\):

\[
T(2,-1)=(4+1,\ 2-3,\ -4)=(5,-1,-4).
\]

Both calculations give the same result.

### 5.1. Interpretation as a linear combination of the columns

If \(A=[\mathbf a_1\ \mathbf a_2\ \cdots\ \mathbf a_n]\) and \(\mathbf x=(x_1,\ldots,x_n)^T\), then:

\[
\boxed{A\mathbf x=x_1\mathbf a_1+\cdots+x_n\mathbf a_n.}
\]

Therefore, the output is a linear combination of the matrix columns. Each input coordinate determines the weight used for the corresponding column.

This interpretation helps understand both matrix multiplication and systems of linear equations: finding \(\mathbf x\) such that \(A\mathbf x=\mathbf b\) is precisely finding coefficients to express \(\mathbf b\) as a linear combination of the columns of \(A\).

## 6. Some familiar geometric transformations

### 6.1. Scaling along each axis

The transformation \(T:\mathbb R^2\rightarrow\mathbb R^2\):

\[
T(x,y)=(3x,2y)
\]

has the matrix:

\[
A=\begin{bmatrix}3&0\\0&2\end{bmatrix}.
\]

The horizontal coordinate is multiplied by 3, and the vertical coordinate is multiplied by 2. Directions parallel to the two axes remain unchanged.

### 6.2. Rotation in the plane

A counterclockwise rotation around the origin by an angle \(\theta\) is represented by:

\[
\boxed{
R_\theta=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}.
}
\]

The two columns are the images of the two standard basis vectors:

\[
R_\theta\mathbf e_1=(\cos\theta,\sin\theta)^T,
\]

\[
R_\theta\mathbf e_2=(-\sin\theta,\cos\theta)^T.
\]

For example, with \(\theta=90^\circ\):

\[
R_{90^\circ}=
\begin{bmatrix}0&-1\\1&0\end{bmatrix}.
\]

The vector \((1,0)\) is transformed into \((0,1)\), and \((0,1)\) is transformed into \((-1,0)\).

### 6.3. Projection onto the horizontal axis

Projecting a vector \((x,y)\) onto the horizontal axis has the form:

\[
P(x,y)=(x,0),\qquad
P=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix}.
\]

The vertical component is discarded, while the horizontal component is preserved. This projection is linear because it preserves addition and scalar multiplication.

These examples show that a matrix is not just a table of numbers: it encodes how a transformation acts on every vector in the space.

## 7. Composition of linear transformations

### 7.1. Matrix of a composition

Suppose there are two linear transformations:

\[
T:\mathbb R^n\rightarrow\mathbb R^m,\qquad
S:\mathbb R^m\rightarrow\mathbb R^p.
\]

Let \(A\) be the matrix representing \(T\), of dimensions \(m\times n\), and \(B\) be the matrix representing \(S\), of dimensions \(p\times m\). When applying \(T\) first and then \(S\), we have:

\[
(S\circ T)(\mathbf x)=S(T(\mathbf x))
=B(A\mathbf x)=(BA)\mathbf x.
\]

Therefore the matrix representing the composition \(S\circ T\) is

\[
\boxed{[S\circ T]=BA.}
\]

The order of matrix multiplication goes from right to left: matrix \(A\) acts first, followed by matrix \(B\). The dimensions also match: \((p\times m)(m\times n)\) gives a \(p\times n\) matrix.

### 7.2. Composition example

Given

\[
A=\begin{bmatrix}1&2\\0&1\end{bmatrix},
\qquad
B=\begin{bmatrix}2&0\\-1&3\end{bmatrix}.
\]

The first map has matrix \(A\), and the second map has matrix \(B\). The matrix of applying map \(A\) first and then map \(B\) is:

\[
\begin{aligned}
BA
&=
\begin{bmatrix}2&0\\-1&3\end{bmatrix}
\begin{bmatrix}1&2\\0&1\end{bmatrix}\\
&=
\boxed{\begin{bmatrix}2&4\\-1&1\end{bmatrix}}.
\end{aligned}
\]

If the order is reversed, we get:

\[
AB=
\begin{bmatrix}0&6\\-1&3\end{bmatrix},
\]

which differs from \(BA\). This illustrates that matrix multiplication is in general not commutative, and the order of transformations matters.

## 8. Identity matrix and identity map

The identity map on \(\mathbb R^n\) leaves every vector unchanged:

\[
I(\mathbf x)=\mathbf x.
\]

Its representation matrix is the identity matrix:

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}.
\]

For all \(\mathbf x\), we have \(I_n\mathbf x=\mathbf x\). Under composition, the identity matrix acts as the identity element:

\[
AI_n=A,\qquad I_mA=A
\]

when dimensions are compatible.

The zero map sending every vector to the zero vector is represented by the zero matrix with the same dimensions \(m\times n\) as the map \(T:\mathbb R^n\rightarrow\mathbb R^m\).

## 9. Representation matrix under change of basis

The representation matrix depends on the bases chosen in both the input space and the output space. The same linear transformation can have different matrices when changing coordinate representations.

Given a basis \(B=(\mathbf b_1,\ldots,\mathbf b_n)\) of the input space and a basis \(C=(\mathbf c_1,\ldots,\mathbf c_m)\) of the output space. The matrix representing \(T\) with respect to these two bases has its \(j\)-th column equal to the coordinates of \(T(\mathbf b_j)\) in basis \(C\):

\[
\boxed{
[T]_{C\leftarrow B}
=\begin{bmatrix}
[T(\mathbf b_1)]_C&[T(\mathbf b_2)]_C&\cdots&[T(\mathbf b_n)]_C
\end{bmatrix}.
}
\]

Here \([T(\mathbf b_j)]_C\) is the coordinate vector of \(T(\mathbf b_j)\) in basis \(C\). If the standard basis is used on both sides, the formula reduces to the matrix constructed in section 4.

### 9.1. Example of changing basis in the input space

Consider \(T:\mathbb R^2\rightarrow\mathbb R^2\) with matrix in the standard basis:

\[
A=\begin{bmatrix}2&0\\0&1\end{bmatrix}.
\]

Choose a new basis for the input \(B=(\mathbf b_1,\mathbf b_2)\), with

\[
\mathbf b_1=(1,1),\qquad \mathbf b_2=(1,-1),
\]

and still use the standard basis for the output. We compute:

\[
T(\mathbf b_1)=(2,1),\qquad
T(\mathbf b_2)=(2,-1).
\]

Therefore the matrix with respect to input basis \(B\) and standard output basis is

\[
[T]_{\mathrm{standard}\leftarrow B}
=\begin{bmatrix}2&2\\1&-1\end{bmatrix}.
\]

The new matrix differs from \(A\), yet describes the same map; only the input coordinates are expressed in a different basis.

## 10. Kernel, image, and the meaning of columns

For a matrix \(A\) representing \(T:\mathbb R^n\rightarrow\mathbb R^m\):

- The **kernel** of \(T\) is the set of inputs mapped to the zero vector:

\[
\ker(T)=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf 0\}.
\]

- The **image** of \(T\) is the set of achievable outputs:

\[
\operatorname{Im}(T)=\{A\mathbf x:\mathbf x\in\mathbb R^n\}.
\]

The image of \(T\) is precisely the space spanned by the columns of \(A\). Therefore, the columns indicate which output directions the map can produce; the kernel indicates which inputs are annihilated.

For example, projection onto the horizontal axis has the matrix

\[
P=\begin{bmatrix}1&0\\0&0\end{bmatrix}.
\]

We have \(\ker(P)=\{(0,y):y\in\mathbb R\}\), which is the vertical axis, and \(\operatorname{Im}(P)=\{(x,0):x\in\mathbb R\}\), which is the horizontal axis.

The concepts of kernel, image, matrix rank, and dimension will help analyze solutions of linear systems in subsequent sections.

## 11. Procedure for finding the matrix representing a map

When given a linear transformation \(T:\mathbb R^n\rightarrow\mathbb R^m\), do the following:

1. Identify the input and output spaces to know that the required matrix has dimensions \(m\times n\).
2. Write the standard basis vectors \(\mathbf e_1,\ldots,\mathbf e_n\) of the input.
3. Compute \(T(\mathbf e_j)\) one by one for each \(j\).
4. Place the image vectors as columns in the exact basis order.
5. Verify by multiplying the matrix by a general vector \(\mathbf x\) and comparing with the original formula for \(T(\mathbf x)\).
6. If the problem uses other bases, compute the coordinates of each image in the output basis before placing them as columns.
7. If there are multiple successive maps, verify that domains and codomains match; multiply matrices according to the order in which the maps are applied.

## 12. Common mistakes

1. **Placing basis images as rows instead of columns.** Under the convention that coordinate vectors are column vectors, the image \(T(\mathbf e_j)\) is the \(j\)-th column of the matrix.
2. **Confusing the number of rows and columns.** A map from \(\mathbb R^n\) to \(\mathbb R^m\) has an \(m\times n\) matrix.
3. **Assuming every function has a linear representation matrix.** Only linear transformations can be represented by multiplication with a fixed matrix with respect to chosen bases.
4. **Ignoring the basis.** A matrix is a coordinate representation of a map; changing bases can change the matrix entries.
5. **Multiplying composition matrices in the wrong order.** Applying \(T\) first and then \(S\) corresponds to \(BA\), if \(A\) represents \(T\) and \(B\) represents \(S\).
6. **Not checking dimensions.** The product \(BA\) is defined only when the number of columns of \(B\) equals the number of rows of \(A\).
7. **Confusing a matrix with a map.** A matrix encodes a map after choosing bases; a map is an abstract transformation rule.

## 13. Self-check exercises

**Exercise 1.** Given \(T:\mathbb R^2\rightarrow\mathbb R^2\), \(T(x,y)=(x+2y,3x-y)\). Find its representation matrix with respect to the standard basis.

We have:

\[
T(\mathbf e_1)=T(1,0)=(1,3),\qquad
T(\mathbf e_2)=T(0,1)=(2,-1).
\]

Place the two images as columns:

\[
A=\begin{bmatrix}1&2\\3&-1\end{bmatrix}.
\]

**Exercise 2.** Using the matrix in Exercise 1, compute \(T(2,1)\).

\[
A\begin{bmatrix}2\\1\end{bmatrix}
=\begin{bmatrix}1&2\\3&-1\end{bmatrix}
\begin{bmatrix}2\\1\end{bmatrix}
=\begin{bmatrix}4\\5\end{bmatrix}.
\]

**Exercise 3.** A map \(T:\mathbb R^3\rightarrow\mathbb R^2\) is represented by a matrix of what dimensions?

The matrix has 2 rows and 3 columns, i.e., dimensions \(2\times3\), because the output has two coordinates and the input has three coordinates.

**Exercise 4.** Given \(T(x,y)=(x+1,y)\). Is there a matrix \(A\) such that \(T(\mathbf x)=A\mathbf x\) for all \(\mathbf x\)?

No. Because \(T(0,0)=(1,0)\ne(0,0)\), the map is not linear; every map of the form \(\mathbf x\mapsto A\mathbf x\) sends the zero vector to the zero vector.

**Exercise 5.** If \(A\) represents \(T:\mathbb R^2\rightarrow\mathbb R^3\) and \(B\) represents \(S:\mathbb R^3\rightarrow\mathbb R^4\), what product is the matrix of \(S\circ T\) and what are its dimensions?

The matrix of \(T\) has dimensions \(3\times2\), and that of \(S\) has dimensions \(4\times3\). Applying \(T\) first and then \(S\), the composite matrix is \(BA\), with dimensions \(4\times2\).

**Exercise 6.** Why do the columns of the matrix representing \(T\) span the image of the map?

For all \(\mathbf x=(x_1,\ldots,x_n)^T\), we have \(T(\mathbf x)=A\mathbf x=x_1\mathbf a_1+\cdots+x_n\mathbf a_n\), where \(\mathbf a_j\) is the \(j\)-th column of \(A\). Thus every output is a linear combination of the columns; conversely, every linear combination of the columns is obtained from a coefficient vector \(\mathbf x\).

The exercises test how to build a matrix from basis images, matrix-vector multiplication, matrix dimensions, linearity conditions, and the order of map composition.
