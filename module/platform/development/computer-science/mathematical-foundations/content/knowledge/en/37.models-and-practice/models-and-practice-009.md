# Representing transformations with vectors and matrices

In computer graphics, a pixel can be translated, rotated, or scaled. In robotics, the position and orientation of a part are described across multiple coordinate systems. In machine learning, data are transformed by projections, rotations, or changes of basis. These seemingly different operations can be described uniformly using **vectors** and **matrices**.

A vector represents a quantity with multiple components, such as position, velocity, or data features. A matrix represents how a transformation acts on those components. When the transformation is linear, the image of a vector is computed by multiplying the matrix by the vector. When translation needs to be added, we use affine transformations or homogeneous coordinates.

This lesson builds the representation of vectors, bases, and linear maps; how to construct a matrix from the images of basis vectors; geometric transformations in two and three dimensions; how to compose, invert, and change coordinate systems; and then applies these to graphics, robotics, data, and computational models.

## 1. Vectors represent multi-component quantities

A vector in \(n\)-dimensional space is an ordered tuple of \(n\) components:

\[
v=
\begin{bmatrix}
v_1\\
v_2\\
\vdots\\
v_n
\end{bmatrix}
\in\mathbb{R}^n
\]

For example, the vector:

\[
v=
\begin{bmatrix}
3\\
-2
\end{bmatrix}
\]

can represent a displacement of 3 units along the horizontal axis and -2 units along the vertical axis.

In three-dimensional space:

\[
p=
\begin{bmatrix}
2\\
1\\
4
\end{bmatrix}
\]

can describe a position, while:

\[
u=
\begin{bmatrix}
0\\
5\\
-1
\end{bmatrix}
\]

can describe a velocity or a direction.

Vectors can represent many types of data, provided the components are meaningful and operations on them fit the model:

- Position or displacement in space.
- Velocity, acceleration, and force.
- Color in RGB space.
- Features of a data sample.
- State of a system with multiple variables.

### Column vectors and convention

In this lesson, vectors are written in column form. Therefore, a linear transformation is represented by the convention:

\[
\boxed{v'=Av}
\]

where \(A\) is the transformation matrix and \(v'\) is the vector after transformation.

If a row-vector convention is used, the formulas and multiplication order will differ. What matters is choosing a consistent convention throughout all calculations.

## 2. Basic operations on vectors

Given two vectors of the same dimension:

\[
u=
\begin{bmatrix}u_1\\u_2\end{bmatrix},
\qquad
v=
\begin{bmatrix}v_1\\v_2\end{bmatrix}
\]

### Vector addition

\[
u+v=
\begin{bmatrix}
u_1+v_1\\
u_2+v_2
\end{bmatrix}
\]

Example:

\[
\begin{bmatrix}2\\1\end{bmatrix}
+
\begin{bmatrix}3\\-4\end{bmatrix}
=
\begin{bmatrix}5\\-3\end{bmatrix}
\]

Vector addition can describe combining two consecutive displacements.

### Scalar multiplication

For a real number \(\alpha\):

\[
\alpha v=
\begin{bmatrix}
\alpha v_1\\
\alpha v_2
\end{bmatrix}
\]

If \(\alpha>1\), the magnitude of the vector increases; if \(0<\alpha<1\), the vector shrinks; if \(\alpha<0\), the direction is reversed and the magnitude scales by \(|\alpha|\).

### Length and Euclidean norm

The Euclidean length of the vector:

\[
v=
\begin{bmatrix}v_1\\v_2\end{bmatrix}
\]

is:

\[
\boxed{\|v\|_2=\sqrt{v_1^2+v_2^2}}
\]

In \(n\)-dimensional space:

\[
\|v\|_2=\sqrt{\sum_{i=1}^{n}v_i^2}
\]

The norm indicates the magnitude of the vector. If \(\|v\|_2=1\), the vector is called a unit vector.

### Dot product

For two real vectors of the same dimension:

\[
u^Tv=\sum_{i=1}^{n}u_iv_i
\]

In two dimensions:

\[
u^Tv=u_1v_1+u_2v_2
\]

The dot product relates to the angle between two vectors:

\[
u^Tv=\|u\|_2\|v\|_2\cos\theta
\]

if both vectors are nonzero. Therefore, \(u^Tv=0\) means the two vectors are orthogonal.

## 3. Basis and coordinates of a vector

A **basis** of \(\mathbb{R}^n\) is a set of \(n\) linearly independent vectors that span the entire space.

The standard basis in \(\mathbb{R}^2\) is:

\[
e_1=
\begin{bmatrix}1\\0\end{bmatrix},
\qquad
e_2=
\begin{bmatrix}0\\1\end{bmatrix}
\]

Every vector \(v\in\mathbb{R}^2\) can be written uniquely as:

\[
v=v_1e_1+v_2e_2
\]

The coefficients \(v_1,v_2\) are the coordinates of the vector in the standard basis.

Another basis could be:

\[
b_1=
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
b_2=
\begin{bmatrix}1\\-1\end{bmatrix}
\]

These two vectors are linearly independent because the matrix formed by them has a nonzero determinant. A vector can be described by coordinates in this basis, and the coordinates will differ from those in the standard basis.

### Basis matrix

Place the basis vectors as columns:

\[
P=
\begin{bmatrix}
|&|\\
b_1&b_2\\
|&|
\end{bmatrix}
\]

If \(c\) is the coordinate vector in the basis \(b_1,b_2\), then the vector in standard coordinates is:

\[
\boxed{v=Pc}
\]

If \(P\) is invertible, we can convert back:

\[
\boxed{c=P^{-1}v}
\]

Changing basis helps express the same quantity in a coordinate system that is more convenient for the problem.

## 4. Matrices represent linear transformations

A map \(T:\mathbb{R}^n\to\mathbb{R}^m\) is called **linear** if for all vectors \(u,v\) and all scalars \(\alpha,\beta\):

\[
\boxed{T(\alpha u+\beta v)
=\alpha T(u)+\beta T(v)}
\]

This property encompasses two rules:

\[
T(u+v)=T(u)+T(v)
\]

and:

\[
T(\alpha v)=\alpha T(v)
\]

Every linear map between finite-dimensional spaces can be represented by a matrix.

If \(T:\mathbb{R}^n\to\mathbb{R}^m\), there exists a matrix:

\[
A\in\mathbb{R}^{m\times n}
\]

such that:

\[
\boxed{T(v)=Av}
\]

The matrix dimensions have \(m\) rows and \(n\) columns: the number of rows is the number of output components, and the number of columns is the number of input components.

### Constructing a matrix from the images of the standard basis

Given the standard basis \(e_1,\ldots,e_n\), the matrix of \(T\) is formed by placing the image of each basis vector as a column:

\[
\boxed{
A=
\begin{bmatrix}
|&|&&|\\
T(e_1)&T(e_2)&\cdots&T(e_n)\\
|&|&&|
\end{bmatrix}
}
\]

Reason: every vector has the form:

\[
v=\sum_{i=1}^{n}v_ie_i
\]

By linearity:

\[
T(v)=\sum_{i=1}^{n}v_iT(e_i)
\]

That is precisely the matrix multiplication \(Av\).

### Example of constructing a matrix

Suppose the transformation \(T:\mathbb{R}^2\to\mathbb{R}^2\) is defined by:

\[
T(x,y)=(2x+y,\ x-3y)
\]

We have:

\[
T(e_1)=T(1,0)=
\begin{bmatrix}2\\1\end{bmatrix}
\]

and:

\[
T(e_2)=T(0,1)=
\begin{bmatrix}1\\-3\end{bmatrix}
\]

Therefore:

\[
A=
\begin{bmatrix}
2&1\\
1&-3
\end{bmatrix}
\]

With:

\[
v=\begin{bmatrix}4\\2\end{bmatrix}
\]

we compute:

\[
Av=
\begin{bmatrix}
2&1\\
1&-3
\end{bmatrix}
\begin{bmatrix}4\\2\end{bmatrix}
=
\begin{bmatrix}10\\-2\end{bmatrix}
\]

Checking with the original formula:

\[
T(4,2)=(2\cdot4+2,\ 4-3\cdot2)=(10,-2)
\]

Both ways give the same result.

## 5. Linear transformations and affine transformations

A linear transformation always maps the zero vector to the zero vector:

\[
T(0)=0
\]

Therefore, a linear transformation cannot shift the entire space by a fixed nonzero amount.

A transformation that includes translation usually has the form:

\[
\boxed{T(x)=Ax+b}
\]

where \(b\) is the translation vector. This transformation is called **affine**.

Example:

\[
T\left(
\begin{bmatrix}x\\y\end{bmatrix}
\right)
=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix}
\begin{bmatrix}x\\y\end{bmatrix}
+
\begin{bmatrix}5\\-1\end{bmatrix}
\]

It scales by a factor of 2 along the horizontal axis and 3 along the vertical axis, then translates 5 units to the right and 1 unit down.

Affine transformations preserve straight lines, collinearity, and ratios of segments along the same line, though they do not necessarily preserve lengths or angles.

## 6. Basic transformations in the plane

In the plane, a point or vector has coordinates:

\[
v=
\begin{bmatrix}x\\y\end{bmatrix}
\]

A \(2\times2\) matrix can transform that point in many ways.

### Scaling

Scaling along the two axes with factors \(s_x,s_y\):

\[
\boxed{
S=
\begin{bmatrix}
s_x&0\\
0&s_y
\end{bmatrix}
}
\]

Then:

\[
Sv=
\begin{bmatrix}
s_xx\\
s_yy
\end{bmatrix}
\]

If \(s_x=s_y=s\), this is uniform scaling. If the two factors differ, the shape is stretched unevenly.

Example:

\[
S=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix},
\quad
v=\begin{bmatrix}1\\2\end{bmatrix}
\]

then:

\[
Sv=\begin{bmatrix}2\\6\end{bmatrix}
\]

### Rotation around the origin

Counterclockwise rotation by angle \(\theta\) is represented as:

\[
\boxed{
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}
}
\]

Example of a 90-degree rotation:

\[
R\left(\frac{\pi}{2}\right)=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

With \(v=(2,1)^T\):

\[
R\left(\frac{\pi}{2}\right)v
=
\begin{bmatrix}-1\\2\end{bmatrix}
\]

The vector is rotated 90 degrees counterclockwise without changing its length.

### Reflection

Reflection across the horizontal axis:

\[
F_x=
\begin{bmatrix}
1&0\\
0&-1
\end{bmatrix}
\]

Reflection across the vertical axis:

\[
F_y=
\begin{bmatrix}
-1&0\\
0&1
\end{bmatrix}
\]

Reflection across the line \(y=x\):

\[
F_{y=x}=
\begin{bmatrix}
0&1\\
1&0
\end{bmatrix}
\]

Each reflection matrix keeps the component parallel to the reflection axis and flips the sign of the perpendicular component.

### Shear

Horizontal shear with factor \(k\):

\[
\boxed{
H_x=
\begin{bmatrix}
1&k\\
0&1
\end{bmatrix}
}
\]

It maps:

\[
(x,y)\mapsto(x+ky,y)
\]

Horizontal lines remain horizontal, while points with different \(y\) values are shifted horizontally by different amounts.

Vertical shear:

\[
H_y=
\begin{bmatrix}
1&0\\
k&1
\end{bmatrix}
\]

maps:

\[
(x,y)\mapsto(x,y+kx)
\]

## 7. Projections with matrices

A projection maps a vector onto a subspace, such as a line or a plane.

Given a unit vector \(u\). The orthogonal projection matrix onto the line spanned by \(u\) is:

\[
\boxed{P=uu^T}
\]

For any vector \(x\), the projection is:

\[
Px=uu^Tx
\]

If \(u\) is not a unit vector but is nonzero, the formula is:

\[
\boxed{P=\frac{uu^T}{u^Tu}}
\]

An orthogonal projection matrix has two important properties:

\[
P^T=P,\qquad P^2=P
\]

The property \(P^2=P\) states that projecting twice in a row onto the same space does not change the result after the first projection.

### Example of projecting onto the horizontal axis

Choose:

\[
u=\begin{bmatrix}1\\0\end{bmatrix}
\]

Then:

\[
P=uu^T=
\begin{bmatrix}
1&0\\
0&0
\end{bmatrix}
\]

With \(v=(3,4)^T\):

\[
Pv=
\begin{bmatrix}3\\0\end{bmatrix}
\]

The vertical-axis component is removed, while the horizontal-axis component is kept intact.

## 8. Matrix multiplication and transformation order

If \(A\) and \(B\) are two transformation matrices, we can apply them sequentially:

\[
v'=Av
\]

and then:

\[
v''=Bv'=BAv
\]

Thus, the composite transformation is represented by:

\[
\boxed{v''=(BA)v}
\]

The matrix closest to the vector is applied first. Therefore, if we want to apply \(A\) first and then \(B\), the product order is \(BA\).

### Transformations do not commute

In general:

\[
AB\ne BA
\]

For example, take:

\[
S=
\begin{bmatrix}
2&0\\
0&1
\end{bmatrix},
\qquad
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

With \(v=(1,1)^T\):

- Rotate first, then scale: \(SRv=(-2,1)^T\).
- Scale first, then rotate: \(RSv=(-1,2)^T\).

The two results are different. Therefore, the order of operations in graphics and simulation must be clearly specified.

### Composing multiple transformations

If \(A_1,A_2,\ldots,A_k\) are applied in sequence, the result is:

\[
\boxed{
v'=A_kA_{k-1}\cdots A_2A_1v
}
\]

We can multiply the matrices beforehand to create a single composite matrix, then apply this matrix to many vectors or points.

## 9. Identity matrix and inverse transformations

The identity matrix of order \(n\):

\[
I_n=
\begin{bmatrix}
1&0&\cdots&0\\
0&1&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&1
\end{bmatrix}
\]

satisfies:

\[
I_nv=v
\]

It represents the transformation that leaves the vector unchanged.

If a square matrix \(A\) is invertible, there exists \(A^{-1}\) such that:

\[
A^{-1}A=AA^{-1}=I
\]

When \(v'=Av\), we can recover the original vector:

\[
\boxed{v=A^{-1}v'}
\]

An invertible transformation does not lose information about the input vector.

### Example

With:

\[
S=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix}
\]

we have:

\[
S^{-1}=
\begin{bmatrix}
1/2&0\\
0&1/3
\end{bmatrix}
\]

If \(v=(1,2)^T\), after scaling:

\[
v'=(2,6)^T
\]

Applying \(S^{-1}\):

\[
S^{-1}v'=(1,2)^T
\]

we recover the original vector.

## 10. Determinant and geometric meaning

For a square matrix \(A\), the determinant \(\det(A)\) describes the signed area or volume scaling factor caused by the linear transformation.

In two dimensions:

- \(|\det(A)|\) is the area scaling factor.
- \(\det(A)>0\): the transformation preserves orientation.
- \(\det(A)<0\): the transformation reverses orientation.
- \(\det(A)=0\): area is collapsed to 0 along at least one direction and the matrix is not invertible.

Example:

\[
S=
\begin{bmatrix}
2&0\\
0&3
\end{bmatrix}
\]

has:

\[
\det(S)=6
\]

A shape with area 4 after this scaling has a new area of 24.

The rotation matrix:

\[
R(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta\\
\sin\theta&\cos\theta
\end{bmatrix}
\]

has:

\[
\det(R(\theta))=1
\]

so rotation preserves area and orientation.

A reflection matrix has determinant \(-1\), so it preserves area but reverses orientation.

## 11. Orthogonal matrices and length-preserving transformations

A square matrix \(Q\) is called **orthogonal** if:

\[
\boxed{Q^TQ=QQ^T=I}
\]

Then:

\[
Q^{-1}=Q^T
\]

For every vector \(x\):

\[
\|Qx\|_2^2
=(Qx)^T(Qx)
=x^TQ^TQx
=x^Tx
\]

Hence:

\[
\boxed{\|Qx\|_2=\|x\|_2}
\]

Orthogonal matrices preserve length and dot products, so they also preserve angles.

Rotations and reflections in Euclidean space are represented by orthogonal matrices. In graphics, these transformations change orientation without stretching or shrinking shapes.

## 12. Affine transformations using homogeneous coordinates

A linear matrix cannot represent a position-independent translation because \(A0=0\). To combine scaling, rotation, and translation in a single matrix multiplication, we use **homogeneous coordinates**.

A two-dimensional point:

\[
p=
\begin{bmatrix}x\\y\end{bmatrix}
\]

is extended to:

\[
\widetilde{p}=
\begin{bmatrix}x\\y\\1\end{bmatrix}
\]

In homogeneous coordinates, points and direction vectors are distinguished by the last component:

- A point has the form \((x,y,1)^T\), so translation can change its position.
- A direction or displacement vector has the form \((d_x,d_y,0)^T\), so the translation component does not act on it.

This distinction is useful when simultaneously transforming vertex positions and directions of edges, normals, or velocities in graphics and simulation.

The affine transformation:

\[
p'=Ap+b
\]

is represented by a \(3\times3\) matrix:

\[
\boxed{
\widetilde{p}'=
\begin{bmatrix}
A&b\\
0&1
\end{bmatrix}
\widetilde{p}
}
\]

Written explicitly:

\[
\begin{bmatrix}
a_{11}&a_{12}&b_1\\
a_{21}&a_{22}&b_2\\
0&0&1
\end{bmatrix}
\begin{bmatrix}x\\y\\1\end{bmatrix}
=
\begin{bmatrix}
a_{11}x+a_{12}y+b_1\\
a_{21}x+a_{22}y+b_2\\
1
\end{bmatrix}
\]

Homogeneous coordinates allow composing affine transformations via ordinary matrix multiplication.

### Translation matrix

Translating by \((t_x,t_y)\):

\[
\boxed{
T=
\begin{bmatrix}
1&0&t_x\\
0&1&t_y\\
0&0&1
\end{bmatrix}
}
\]

When multiplied by \((x,y,1)^T\), we get:

\[
(x+t_x,\ y+t_y,\ 1)^T
\]

### Homogeneous rotation matrix

Rotation around the origin:

\[
R_h(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta&0\\
\sin\theta&\cos\theta&0\\
0&0&1
\end{bmatrix}
\]

### Homogeneous scaling matrix

\[
S_h=
\begin{bmatrix}
s_x&0&0\\
0&s_y&0\\
0&0&1
\end{bmatrix}
\]

These matrices can be multiplied together to form a composite affine transformation.

## 13. Rotation around an arbitrary center

The standard rotation matrix rotates around the origin. If we need to rotate a point around a center \(c=(c_x,c_y)\), we perform three steps:

1. Translate center \(c\) to the origin.
2. Rotate around the origin.
3. Translate back to the original position.

In homogeneous coordinates:

\[
\boxed{
M=T(c_x,c_y)\,R_h(\theta)\,T(-c_x,-c_y)
}
\]

Because the matrix closest to the vector is applied first, the point is translated to the origin first, then rotated, and then translated back.

### Example

Rotate the point \(p=(3,2)\) around the center \(c=(1,1)\) by 90 degrees counterclockwise:

- Translate to the origin relative to the center: \((3,2)-(1,1)=(2,1)\).
- Rotate 90 degrees: \((2,1)\mapsto(-1,2)\).
- Translate back: \((-1,2)+(1,1)=(0,3)\).

Thus the transformed point is:

\[
\boxed{p'=(0,3)}
\]

## 14. Transformations in three-dimensional space

A three-dimensional vector has the form:

\[
v=
\begin{bmatrix}x\\y\\z\end{bmatrix}
\]

A linear transformation matrix is a \(3\times3\) matrix.

### Three-dimensional scaling

\[
S=
\begin{bmatrix}
s_x&0&0\\
0&s_y&0\\
0&0&s_z
\end{bmatrix}
\]

### Rotation around the \(z\)-axis

\[
R_z(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta&0\\
\sin\theta&\cos\theta&0\\
0&0&1
\end{bmatrix}
\]

### Rotation around the \(x\)-axis

\[
R_x(\theta)=
\begin{bmatrix}
1&0&0\\
0&\cos\theta&-\sin\theta\\
0&\sin\theta&\cos\theta
\end{bmatrix}
\]

### Rotation around the \(y\)-axis

\[
R_y(\theta)=
\begin{bmatrix}
\cos\theta&0&\sin\theta\\
0&1&0\\
-\sin\theta&0&\cos\theta
\end{bmatrix}
\]

These rotation matrices are orthogonal and have determinant equal to 1. When composing multiple rotations, order still matters because matrix multiplication is not commutative.

### Three-dimensional homogeneous coordinates

A three-dimensional point is extended to:

\[
\widetilde{p}=
\begin{bmatrix}x\\y\\z\\1\end{bmatrix}
\]

A three-dimensional affine transformation uses a \(4\times4\) matrix:

\[
\boxed{
\begin{bmatrix}
A&b\\
0&1
\end{bmatrix}
}
\]

where \(A\) is a \(3\times3\) matrix and \(b\) is a three-component translation vector.

## 15. Changing coordinate systems and changing basis

Two operations must be distinguished:

- **Active geometric transformation:** changes the actual vector or point, such as rotating an object.
- **Passive coordinate change:** keeps the geometric vector fixed while describing it in a different basis.

Suppose the matrix \(P\) has columns that are the new basis vectors written in the old basis. If \(v_{\mathrm{new}}\) are the coordinates in the new basis and \(v_{\mathrm{old}}\) are the coordinates in the old basis:

\[
v_{\mathrm{old}}=Pv_{\mathrm{new}}
\]

It follows that:

\[
v_{\mathrm{new}}=P^{-1}v_{\mathrm{old}}
\]

If a transformation has matrix \(A_{\mathrm{old}}\) in the old basis, the matrix of the same transformation in the new basis is:

\[
\boxed{
A_{\mathrm{new}}=P^{-1}A_{\mathrm{old}}P
}
\]

This is a similarity transformation.

This formula frequently appears when choosing an eigenbasis to simplify a transformation, or when describing positions in the coordinate frames of a robot, camera, and world.

## 16. Combined example: rotate then translate

Given the point:

\[
p=
\begin{bmatrix}2\\1\\1\end{bmatrix}
\]

in homogeneous coordinates. We want to rotate 90 degrees counterclockwise around the origin, then translate by the vector \((3,-2)\).

Rotation matrix:

\[
R_h=
\begin{bmatrix}
0&-1&0\\
1&0&0\\
0&0&1
\end{bmatrix}
\]

Translation matrix:

\[
T=
\begin{bmatrix}
1&0&3\\
0&1&-2\\
0&0&1
\end{bmatrix}
\]

Since rotation is applied first and then translation, the composite matrix is:

\[
M=TR_h
\]

We compute:

\[
M=
\begin{bmatrix}
0&-1&3\\
1&0&-2\\
0&0&1
\end{bmatrix}
\]

Applying it:

\[
p'=Mp
=
\begin{bmatrix}
0&-1&3\\
1&0&-2\\
0&0&1
\end{bmatrix}
\begin{bmatrix}2\\1\\1\end{bmatrix}
=
\begin{bmatrix}2\\0\\1\end{bmatrix}
\]

Step-by-step check:

- Rotating \((2,1)\) gives \((-1,2)\).
- Translating by \((3,-2)\) gives \((2,0)\).

Both ways give the same result.

## 17. Applications in computer graphics

A graphical object is often described by a set of vertices. Each vertex is a coordinate vector. Transformation matrices are applied to all vertices to translate, rotate, scale, or deform the object.

If a model has \(N\) vertices:

\[
V=
\begin{bmatrix}
|&|&&|\\
v_1&v_2&\cdots&v_N\\
|&|&&|
\end{bmatrix}
\]

and the linear transformation is \(A\), we compute:

\[
V'=AV
\]

Each column is transformed independently, and a single matrix multiplication can process all vertices.

In 3D graphics, model, camera, and projection matrices are typically composed to map object coordinates to camera coordinates and then to display space. One must maintain consistent column/row-vector conventions and matrix multiplication order throughout the pipeline.

## 18. Applications in robotics and coordinate frames

A robot has many joints and links. The position of the end-effector can be described in the coordinate frame of a joint, an arm, the robot body, or the environment.

A homogeneous transformation matrix combines rotation and translation:

\[
T=
\begin{bmatrix}
R&t\\
0&1
\end{bmatrix}
\]

Where:

- \(R\) describes the orientation of the coordinate frame.
- \(t\) describes the position of the frame's origin.
- The last row allows rotation and translation to be combined in a single multiplication.

If frame A is transformed to B by \(T_{BA}\), and B to C by \(T_{CB}\), then:

\[
\boxed{T_{CA}=T_{CB}T_{BA}}
\]

This formula helps chain together a robot's coordinate frames.

The inverse matrix allows going in the reverse direction:

\[
T_{AB}=T_{BA}^{-1}
\]

With orthogonal \(R\), the inverse has the form:

\[
T^{-1}=
\begin{bmatrix}
R^T&-R^Tt\\
0&1
\end{bmatrix}
\]

## 19. Applications in data processing and machine learning

A dataset with \(N\) samples and \(d\) features can be represented by a matrix:

\[
X\in\mathbb{R}^{N\times d}
\]

Each row is a sample, and each column is a feature.

A linear transformation on the feature space can be performed as:

\[
Z=XW
\]

with:

\[
W\in\mathbb{R}^{d\times k}
\]

The result is:

\[
Z\in\mathbb{R}^{N\times k}
\]

where each sample is mapped from \(d\) features to \(k\) new features.

Examples include:

- Projecting data into a lower-dimensional space.
- Changing basis to represent data along principal directions.
- Combining or transforming features.
- Standardizing and rotating the data coordinate system.

A linear transformation does not automatically guarantee that the data become more meaningful; the matrix \(W\) must be determined according to the objective, optimization criterion, or data structure.

## 20. Common mistakes when representing transformations

- **Confusing vectors with points:** displacement vectors and position points have different geometric interpretations. Homogeneous coordinates help represent translation of points.
- **Inconsistent row and column vectors:** the formula \(Av\) assumes column vectors.
- **Reversing matrix multiplication order:** applying \(A\) first and then \(B\) must be written as \(BA\).
- **Assuming linear transformations can translate:** every linear transformation maps the zero vector to itself.
- **Using matrices of the wrong dimensions:** if the input has \(n\) components and the output has \(m\) components, the matrix must have size \(m\times n\).
- **Assuming every transformation is invertible:** projections or collapses to one dimension can lose information.
- **Confusing orthogonal matrices with symmetric matrices:** an orthogonal matrix satisfies \(Q^TQ=I\), whereas a symmetric matrix satisfies \(A^T=A\).
- **Assuming rotation changes length:** Euclidean rotations preserve norms and angles.
- **Overlooking the center of rotation:** the standard rotation matrix rotates around the origin; rotating around another center requires translating to the origin and translating back.
- **Confusing active transformations with coordinate changes:** one operation changes the object, while the other only changes the representation.
- **Overlooking order in coordinate-frame chains:** one must clearly specify which frame a matrix transforms from and to.

## 21. Workflow for constructing and applying transformation matrices

When modeling a transformation, one can follow this sequence:

1. **Identify the object:** point, displacement vector, velocity, set of points, or data matrix.
2. **Identify the space:** two-dimensional, three-dimensional, or \(n\)-dimensional space.
3. **Choose the coordinate system and convention:** column or row vectors; units of measurement; positive direction of rotation angle.
4. **Identify the transformation type:** linear or affine; scaling, rotation, reflection, shear, projection, or translation.
5. **Construct the matrix:** use images of the basis vectors to build the linear matrix; add a translation column if using homogeneous coordinates.
6. **Check dimensions:** ensure matrix products are well-defined and the output has the right number of components.
7. **Determine the order:** write the matrix product in the order of application, remembering that the transformation closest to the vector acts first.
8. **Verify properties:** determinant, invertibility, orthogonality, preservation of length or area depending on the goal.
9. **Compute and check an example:** apply to a simple vector to verify direction, signs, and convention.
10. **Interpret the result:** identify which quantities are preserved, which change, and whether any information is lost.

## 22. Self-check

**Problem 1.** A column vector \(v=(2,-1)^T\) is multiplied by a \(3\times2\) matrix \(A\). What is the size of the result?

The result \(Av\) is a column vector with 3 components, because \(A\) has 3 rows.

**Problem 2.** A linear map \(T:\mathbb{R}^2\to\mathbb{R}^2\) satisfies:

\[
T(e_1)=
\begin{bmatrix}2\\1\end{bmatrix},
\qquad
T(e_2)=
\begin{bmatrix}0\\3\end{bmatrix}
\]

What is the matrix of \(T\)?

\[
A=
\begin{bmatrix}
2&0\\
1&3
\end{bmatrix}
\]

**Problem 3.** What is the matrix for a 90-degree counterclockwise rotation in the plane?

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}
\]

**Problem 4.** Why cannot a \(2\times2\) matrix directly represent a fixed translation on all points?

Because every linear map \(T(v)=Av\) satisfies \(T(0)=0\). Translation requires adding a vector \(b\), or using homogeneous coordinates.

**Problem 5.** If \(A\) is applied first and then \(B\), what is the composite matrix?

\[
BA
\]

**Problem 6.** What is the condition for a matrix \(Q\) to be orthogonal?

\[
Q^TQ=QQ^T=I
\]

**Problem 7.** What properties does an orthogonal projection matrix \(P\) have?

\[
P^T=P,\qquad P^2=P
\]

**Problem 8.** If \(P\) has columns that are the new basis vectors written in the old basis, what is the matrix of the transformation in the new basis?

\[
A_{\mathrm{new}}=P^{-1}A_{\mathrm{old}}P
\]

with \(P\) invertible.

**Problem 9.** What does a linear transformation in the plane with determinant equal to 0 indicate?

The matrix is not invertible; space is collapsed in dimension along at least one direction, and the signed area of a transformed shape becomes 0.

**Problem 10.** In robotics, why are \(4\times4\) homogeneous matrices used?

Because they combine \(3\times3\) rotation and three-component translation in a single matrix multiplication, making it easy to chain transformations across multiple coordinate frames.

Vectors provide a compact representation for positions, directions, and multi-component data; matrices describe the rules that transform those vectors. Linear matrices are constructed from the images of basis vectors, while translation is incorporated via affine models or homogeneous coordinates. When composing multiple transformations, the matrix multiplication order determines the result. Understanding bases, invertibility, determinants, orthogonality, and coordinate conventions helps build accurate models in graphics, robotics, data processing, and other computational applications.
