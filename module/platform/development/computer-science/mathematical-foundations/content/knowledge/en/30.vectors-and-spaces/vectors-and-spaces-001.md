# Scalars, vectors, and coordinate representations

In mathematics and computer science, many quantities require only a single number to describe, such as temperature, runtime, or memory capacity. Other quantities require multiple components to represent, such as position in a plane, velocity, RGB color, or a feature record of data. This distinction leads to two fundamental concepts: **scalars** and **vectors**.

A scalar is represented by a single value belonging to a number set. A vector is an element of a vector space; in the familiar geometric model, we visualize it as an arrow with magnitude and direction. Once a coordinate system and basis are chosen, a vector can be represented by a sequence of numbers called the coordinates or components of the vector.

## 1. Scalars

A **scalar** is described by a single numerical value in the model under consideration. For example:

- The runtime of an algorithm: \(2.4\) seconds.
- The size of a file: \(18\) MB.
- Temperature: \(25^\circ C\).
- Electric charge: \(-3\) coulombs.
- A scaling factor in a data transformation: \(0.75\).

A scalar can be positive, negative, or equal to 0. The term “scalar” does not mean the value is always non-negative; it emphasizes that the quantity is described by a single value rather than a set of directionally related components.

In linear algebra, scalars are usually elements of a number field, most commonly the field of real numbers \(\mathbb{R}\). Some applications use complex numbers \(\mathbb{C}\), though in this lesson we mainly consider real numbers.

## 2. Vectors and geometric visualization

A **vector** is a mathematical object that can be added to another vector and multiplied by a scalar according to the rules of a vector space. In Euclidean geometry, a vector is often visualized as an arrow:

- **Magnitude** indicates the length of the arrow.
- **Direction** indicates the way the arrow points.

For example, when describing the motion of an object:

- Distance traveled is a scalar.
- Displacement from the initial position to the final position is a vector.
- Speed is a scalar.
- Directed velocity is a vector.

Two motions can have the same speed but different directions. Therefore, knowing only the speed is not enough to determine the velocity.

In a two-dimensional coordinate model, a vector can be represented by:

\[
\mathbf{v}=
\begin{bmatrix}
3\\
2
\end{bmatrix}.
\]

If we choose the horizontal axis as the \(x\)-axis and the vertical axis as the \(y\)-axis, this vector represents a displacement of 3 units along the positive \(x\)-axis and 2 units along the positive \(y\)-axis.

In abstract mathematics, not every vector is an arrow in physical space. A vector can also be a sequence of numbers, a polynomial, or a function, provided those objects belong to a vector space and obey the corresponding operations.

## 3. Coordinate space \(\mathbb{R}^n\)

For a positive integer \(n\), the space:

\[
\mathbb{R}^n
=\{(x_1,x_2,\ldots,x_n)\mid x_i\in\mathbb{R}\}
\]

consists of all ordered tuples of \(n\) real numbers. Each element is regarded as an \(n\)-dimensional vector:

\[
\mathbf{x}=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}.
\]

We usually write vectors in column form. In some texts, vectors are written in row form; the two conventions can be converted via transposition, though one must be used consistently in matrix computations.

Familiar cases:

- \(\mathbb{R}^1\): a single real number, which can be visualized on a number line.
- \(\mathbb{R}^2\): a pair of numbers \((x,y)\), which can be represented in the plane.
- \(\mathbb{R}^3\): a triple of numbers \((x,y,z)\), which can be represented in three-dimensional space.
- \(\mathbb{R}^n\): a vector with \(n\) components; when \(n\) is large, we usually work algebraically rather than visualizing directly.

Example:

\[
\mathbf{a}=
\begin{bmatrix}2\\-1\\4\end{bmatrix}
\in\mathbb{R}^3.
\]

The vector \(\mathbf{a}\) has three components: 2, \(-1\), and 4. A negative component indicates that the coordinate along the corresponding axis lies in the negative direction of the chosen axis.

## 4. Coordinate systems, origin, and basis

To represent coordinates, we must choose a frame of reference. In the plane or Euclidean space, a Cartesian coordinate system typically consists of:

- **Origin** \(O\): the point chosen as the reference point.
- **Coordinate axes:** the directed lines chosen as references.
- **Unit of measurement:** defines one unit along each axis.
- **Basis:** standard vectors used to represent every vector in the space.

In \(\mathbb{R}^2\), the standard basis is:

\[
\mathbf{e}_1=
\begin{bmatrix}1\\0\end{bmatrix},
\qquad
\mathbf{e}_2=
\begin{bmatrix}0\\1\end{bmatrix}.
\]

Every vector \(\mathbf{v}=(x,y)^T\) can be written as:

\[
\boxed{\mathbf{v}=x\mathbf{e}_1+y\mathbf{e}_2}.
\]

In \(\mathbb{R}^3\), the standard basis consists of:

\[
\mathbf{e}_1=
\begin{bmatrix}1\\0\\0\end{bmatrix},\quad
\mathbf{e}_2=
\begin{bmatrix}0\\1\\0\end{bmatrix},\quad
\mathbf{e}_3=
\begin{bmatrix}0\\0\\1\end{bmatrix}.
\]

Once a basis has been chosen, the coordinates of a vector are the coefficients in its linear representation in terms of the basis vectors. With a different basis, the same geometric vector can have a different tuple of coordinates.

### Example in the plane

Given:

\[
\mathbf{v}=
\begin{bmatrix}4\\3\end{bmatrix}.
\]

In the standard basis:

\[
\mathbf{v}=4\mathbf{e}_1+3\mathbf{e}_2.
\]

We read that the vector has component 4 along the \(x\)-axis and 3 along the \(y\)-axis.

## 5. Distinguishing points and vectors

A point and a vector may use the same tuple of coordinates while representing two different meanings:

- A **point** specifies a position in space.
- A **vector** represents a displacement or a directed element in a vector space.

Once an origin \(O\) has been chosen, a point \(P\) can be associated with its position vector \(\overrightarrow{OP}\). If \(P=(2,3)\), the position vector of P in the standard basis is:

\[
\overrightarrow{OP}=
\begin{bmatrix}2\\3\end{bmatrix}.
\]

However, a point is not by itself a vector. Associating a point with a position vector depends on the chosen origin.

### Vector from two points

Given two points:

\[
P=(p_1,p_2),\qquad Q=(q_1,q_2).
\]

The displacement vector from P to Q is:

\[
\boxed{
\overrightarrow{PQ}
=
\begin{bmatrix}
q_1-p_1\\q_2-p_2
\end{bmatrix}
}.
\]

For example, \(P=(1,2)\), \(Q=(5,4)\), then:

\[
\overrightarrow{PQ}
=
\begin{bmatrix}5-1\\4-2\end{bmatrix}
=
\begin{bmatrix}4\\2\end{bmatrix}.
\]

The displacement vector depends only on the difference in coordinates. If both P and Q are translated by the same amount, the vector \(\overrightarrow{PQ}\) does not change.

## 6. Vector addition

Two vectors in the same space \(\mathbb{R}^n\) are added by adding corresponding components:

\[
\boxed{
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
+
\begin{bmatrix}
y_1\\y_2\\\vdots\\y_n
\end{bmatrix}
=
\begin{bmatrix}
x_1+y_1\\x_2+y_2\\\vdots\\x_n+y_n
\end{bmatrix}
}.
\]

Example:

\[
\begin{bmatrix}2\\3\end{bmatrix}
+
\begin{bmatrix}-1\\4\end{bmatrix}
=
\begin{bmatrix}1\\7\end{bmatrix}.
\]

Geometrically, addition can be understood using the head-to-tail rule: place the tail of the second vector at the head of the first vector; the sum vector goes from the tail of the first vector to the head of the second vector.

Vector addition has the following properties:

- Commutative: \(\mathbf{u}+\mathbf{v}=\mathbf{v}+\mathbf{u}\).
- Associative: \((\mathbf{u}+\mathbf{v})+\mathbf{w}=\mathbf{u}+(\mathbf{v}+\mathbf{w})\).
- Zero vector \(\mathbf{0}\): \(\mathbf{v}+\mathbf{0}=\mathbf{v}\).
- Additive inverse \(-\mathbf{v}\): \(\mathbf{v}+(-\mathbf{v})=\mathbf{0}\).

## 7. Scalar multiplication

For a scalar \(c\in\mathbb{R}\) and a vector:

\[
\mathbf{v}=
\begin{bmatrix}v_1\\v_2\\\vdots\\v_n\end{bmatrix},
\]

scalar multiplication is defined as:

\[
\boxed{
c\mathbf{v}
=
\begin{bmatrix}
cv_1\\cv_2\\\vdots\\cv_n
\end{bmatrix}
}.
\]

Example:

\[
3
\begin{bmatrix}2\\-1\end{bmatrix}
=
\begin{bmatrix}6\\-3\end{bmatrix}.
\]

If \(c>1\), the magnitude of the vector is multiplied by \(c\). If \(0<c<1\), the vector shrinks. If \(c<0\), the direction is reversed and the magnitude is multiplied by \(|c|\). If \(c=0\), the result is the zero vector.

Scalar multiplication obeys:

\[
\begin{aligned}
c(\mathbf{u}+\mathbf{v})&=c\mathbf{u}+c\mathbf{v},\\
(c+d)\mathbf{v}&=c\mathbf{v}+d\mathbf{v},\\
c(d\mathbf{v})&=(cd)\mathbf{v},\\
1\mathbf{v}&=\mathbf{v}.
\end{aligned}
\]

## 8. Linear combinations

A **linear combination** of vectors \(\mathbf{v}_1,\ldots,\mathbf{v}_k\) is an expression:

\[
\boxed{
c_1\mathbf{v}_1+c_2\mathbf{v}_2+\cdots+c_k\mathbf{v}_k
}
\]

where \(c_1,\ldots,c_k\) are scalars.

Example:

\[
\mathbf{u}=
\begin{bmatrix}1\\2\end{bmatrix},
\qquad
\mathbf{v}=
\begin{bmatrix}3\\-1\end{bmatrix}.
\]

Then:

\[
2\mathbf{u}-\mathbf{v}
=2\begin{bmatrix}1\\2\end{bmatrix}
-\begin{bmatrix}3\\-1\end{bmatrix}
=\begin{bmatrix}-1\\5\end{bmatrix}.
\]

Linear combinations are the foundation for understanding bases, span, linear independence, and linear transformations in subsequent sections. The key idea is that multiple vectors can be combined via addition and scalar multiplication to produce a new vector.

## 9. Vector magnitude and the Euclidean norm

In Euclidean space, the magnitude (length) of a vector is computed using the **Euclidean norm**:

\[
\boxed{
\|\mathbf{v}\|_2
=\sqrt{v_1^2+v_2^2+\cdots+v_n^2}
}.
\]

In \(\mathbb{R}^2\), this is the Pythagorean theorem. With:

\[
\mathbf{v}=\begin{bmatrix}3\\4\end{bmatrix},
\]

we have:

\[
\|\mathbf{v}\|_2=\sqrt{3^2+4^2}=5.
\]

The Euclidean norm is non-negative and equals 0 only when the vector is the zero vector. Besides the Euclidean norm, there are other norms such as:

\[
\|\mathbf{v}\|_1=\sum_i|v_i|,
\qquad
\|\mathbf{v}\|_\infty=\max_i|v_i|.
\]

These norms measure magnitude in different ways. Unless otherwise specified, the notation \(\|\mathbf{v}\|_2\) denotes the Euclidean norm in this lesson.

## 10. Dot product and angle between two vectors

In Euclidean space, the **dot product** of two vectors of the same dimension is:

\[
\boxed{
\mathbf{u}\cdot\mathbf{v}
=\sum_{i=1}^{n}u_iv_i
}.
\]

Example:

\[
\begin{bmatrix}1\\2\\3\end{bmatrix}
\cdot
\begin{bmatrix}4\\0\\-1\end{bmatrix}
=1\cdot4+2\cdot0+3\cdot(-1)=1.
\]

The dot product is related to the angle \(\theta\) between two nonzero vectors:

\[
\boxed{
\mathbf{u}\cdot\mathbf{v}
=\|\mathbf{u}\|_2\|\mathbf{v}\|_2\cos\theta
}.
\]

If the dot product is 0, the two nonzero vectors are perpendicular. If the product is positive, the angle between them is acute; if the product is negative, the angle is obtuse.

The dot product frequently appears in computer science, for example to compute similarity between two feature vectors. However, the Euclidean dot product requires an inner product structure; not every abstract vector space comes with this operation.

## 11. Coordinates depend on the basis

A geometric vector does not change merely because we change how we describe it. However, its coordinate numbers can change when the basis changes.

Consider the geometric vector \(\mathbf{v}\) in the plane. In the standard basis:

\[
\mathbf{v}=2\mathbf{e}_1+1\mathbf{e}_2,
\]

so its coordinates are \((2,1)\).

Choose a new basis:

\[
\mathbf{b}_1=
\begin{bmatrix}1\\1\end{bmatrix},
\qquad
\mathbf{b}_2=
\begin{bmatrix}-1\\1\end{bmatrix}.
\]

We find \(a,b\) such that:

\[
\mathbf{v}=a\mathbf{b}_1+b\mathbf{b}_2.
\]

With \(\mathbf{v}=(2,1)^T\):

\[
\begin{cases}
a-b=2,\\
a+b=1.
\end{cases}
\]

Solving the system yields \(a=1.5\), \(b=-0.5\). Thus the same vector has coordinates \((1.5,-0.5)\) in the new basis.

This emphasizes that coordinates are coefficients tied to a specific basis. When comparing or adding coordinate tuples, we must ensure they are expressed in the same basis and with the same unit convention.

## 12. Applications in computer science

### Feature vectors in machine learning

An object can be described by multiple numerical features. For example, a user record can be represented by:

\[
\mathbf{x}=
\begin{bmatrix}
\text{number of sessions}\\
\text{average duration}\\
\text{number of transactions}
\end{bmatrix}.
\]

Each record becomes a point in feature space. A model can use vector operations to compute scores, distances, or predictions.

### Computer graphics

Positions, viewing directions, velocities, and surface normals are commonly represented by vectors. Addition and scalar multiplication support translation, scaling, and describing direction.

### Networks and systems

A system can be described by a load vector:

\[
\mathbf{l}=
\begin{bmatrix}
\text{CPU}\\
\text{memory}\\
\text{bandwidth}
\end{bmatrix}.
\]

This vector helps compare configurations or allocate resources. The components have different units, so when computing distances or dot products, appropriate normalization or weighting is needed.

### Image and signal processing

A digital image can be flattened into a vector of pixel intensities. A discrete signal can be represented by a sequence of samples. Operations on vectors form the foundation for compression, filtering, and data analysis.

## 13. Representing and manipulating vectors in Python

For small vectors, tuples or lists can be used to store components. Example:

~~~python
def add_vectors(u, v):
    if len(u) != len(v):
        raise ValueError("Vectors must have the same dimension")
    return tuple(a + b for a, b in zip(u, v))


def scale_vector(c, v):
    return tuple(c * value for value in v)


def dot_product(u, v):
    if len(u) != len(v):
        raise ValueError("Vectors must have the same dimension")
    return sum(a * b for a, b in zip(u, v))


def euclidean_norm(v):
    return sum(value * value for value in v) ** 0.5


u = (3, 4)
v = (1, -2)

print(add_vectors(u, v))  # (4, 2)
print(scale_vector(2, u))  # (6, 8)
print(dot_product(u, v))  # -5
print(euclidean_norm(u))  # 5.0
~~~

The code assumes the components are numeric and the two vectors in addition or dot product have the same dimension. For large data, numerical array libraries like NumPy provide more efficient vectorized operations, though the mathematical rules remain the same.

## 14. Common mistakes

- **Confusing scalars with vectors:** a single number describes one value; a vector has multiple components or is an element of a vector space.
- **Assuming every vector is a physical arrow:** in linear algebra, a vector can be a sequence of numbers, a polynomial, or a function.
- **Confusing points with vectors:** a point describes a location; the difference of two points produces a displacement vector.
- **Adding vectors of different dimensions:** addition in \(\mathbb{R}^n\) requires both vectors to have the same number of components.
- **Adding coordinates from two different bases:** they must be converted to the same basis before performing operations.
- **Ignoring units:** components with incompatible units should not be directly added or compared without normalization.
- **Treating coordinates as an intrinsic fixed property of a vector:** coordinates depend on the basis and frame of reference.
- **Confusing speed with velocity:** speed is a scalar, whereas directed velocity is a vector.
- **Using the dot product in every vector space:** a dot product must be defined as an additional structure; an abstract vector space does not automatically have one.

## 15. Self-check exercises

**Exercise 1.** Classify the following quantities as scalars or vectors: temperature, displacement, speed, velocity, file size.

**Answer:** Temperature, speed, and file size are scalars. Displacement and velocity are vectors.

**Exercise 2.** Given \(\mathbf{u}=(2,-1)\) and \(\mathbf{v}=(3,4)\). Compute \(\mathbf{u}+\mathbf{v}\).

**Answer:**

\[
\mathbf{u}+\mathbf{v}=(2+3,-1+4)=(5,3).
\]

**Exercise 3.** With \(\mathbf{v}=(3,4)\), compute \(2\mathbf{v}\) and \(\|\mathbf{v}\|_2\).

**Answer:**

\[
2\mathbf{v}=(6,8),\qquad
\|\mathbf{v}\|_2=\sqrt{3^2+4^2}=5.
\]

**Exercise 4.** Given two points \(P=(2,1)\), \(Q=(-1,5)\). Find the displacement vector \(\overrightarrow{PQ}\).

**Answer:**

\[
\overrightarrow{PQ}
=Q-P=(-1-2,5-1)=(-3,4).
\]

**Exercise 5.** Given \(\mathbf{u}=(1,2,0)\) and \(\mathbf{v}=(3,-1,4)\). Compute the dot product.

**Answer:**

\[
\mathbf{u}\cdot\mathbf{v}
=1\cdot3+2\cdot(-1)+0\cdot4=1.
\]

**Exercise 6.** A vector has coordinates \((2,1)\) in the standard basis. If the new basis is \(\mathbf{b}_1=(1,1)\), \(\mathbf{b}_2=(-1,1)\), find the new coordinates.

**Answer:** Solving:

\[
a-b=2,\qquad a+b=1
\]

gives \(a=1.5\), \(b=-0.5\). The coordinates in the new basis are \((1.5,-0.5)\).

**Exercise 7.** A feature vector has three components: number of sessions, session duration, and number of transactions. Why should normalization be considered before using Euclidean distance?

**Answer:** The components have different units and scales. A component with large numerical values can dominate the distance. Normalization or weighting helps the distance reflect the appropriate importance of each feature.

Scalars and vectors provide two ways of representing different kinds of information. Once a coordinate system and basis are chosen, a vector is described by numerical components so that computations can be performed. Mastering the meaning of coordinates, addition, scalar multiplication, and magnitude is the first step toward learning vector spaces, matrices, and linear transformations.
