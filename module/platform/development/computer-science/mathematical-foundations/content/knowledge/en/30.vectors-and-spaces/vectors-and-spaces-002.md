# Vector addition and scalar multiplication

## 1. Vectors representing directed quantities

In computer science and applied mathematics, many quantities are described by an ordered list of components. A point in the plane can be represented by two coordinates; a state in three-dimensional space has three components; a data feature record can be represented by a vector of multiple real numbers.

Vectors do not merely store numbers; they also come with operations that combine and transform them. The two most fundamental operations are **vector addition** and **scalar multiplication**. They allow us to combine effects, change magnitude, reverse direction, and form linear combinations.

In this lesson, we focus on how these two operations are defined, computed, geometrically interpreted, and used in the space \(\mathbb R^n\).

## 2. Vector representations

### 2.1. Vectors in coordinate space

A vector in \(\mathbb R^n\) is an ordered tuple of \(n\) real numbers:

\[
\mathbf u=(u_1,u_2,\ldots,u_n).
\]

We usually write vectors in column form:

\[
\mathbf u=
\begin{bmatrix}
u_1\\u_2\\\vdots\\u_n
\end{bmatrix}.
\]

Each \(u_i\) is called a component or coordinate of the vector. The order of components matters: in general, \((u_1,u_2)\) differs from \((u_2,u_1)\).

Example:

\[
\mathbf u=(3,-2),\qquad
\mathbf v=(1,4)
\]

are two vectors in the plane \(\mathbb R^2\), while

\[
\mathbf w=(2,0,-1)
\]

is a vector in the space \(\mathbb R^3\).

### 2.2. Geometric vectors and coordinate vectors

In the plane or three-dimensional space, a vector can be visualized as an arrow with an initial point, a terminal point, a length, and a direction. When its initial point is placed at the origin, the vector is represented by the coordinates of its terminal point.

Two arrows with different initial points but the same length and direction represent the same free vector. Therefore, vector operations do not depend on where the arrow is placed, but on its components and direction.

Points and vectors must be distinguished:

- A point represents a location.
- A vector represents a displacement or a directed quantity.
- The coordinate difference of two points \(B-A\) forms the displacement vector from \(A\) to \(B\).

In coordinate calculations, a point and a vector may be written with the same tuple of numbers, but their geometric meanings differ.

## 3. Vector addition

### 3.1. Component-wise definition

Given two vectors in the same space \(\mathbb R^n\):

\[
\mathbf u=(u_1,u_2,\ldots,u_n),\qquad
\mathbf v=(v_1,v_2,\ldots,v_n).
\]

Their sum is the vector obtained by adding components at corresponding positions:

\[
\boxed{
\mathbf u+\mathbf v
=(u_1+v_1,u_2+v_2,\ldots,u_n+v_n).
}
\]

Addition is directly defined only between vectors with the same number of components. A vector in \(\mathbb R^2\) cannot be added to a vector in \(\mathbb R^3\) without first specifying an appropriate conversion or embedding.

### 3.2. Component-wise calculation examples

Given

\[
\mathbf u=(3,-2),\qquad \mathbf v=(1,4).
\]

We add component by component:

\[
\begin{aligned}
\mathbf u+\mathbf v
&=(3+1,-2+4)\\
&=\boxed{(4,2)}.
\end{aligned}
\]

In \(\mathbb R^3\), if

\[
\mathbf a=(2,0,-1),\qquad
\mathbf b=(-3,5,4),
\]

then

\[
\mathbf a+\mathbf b
=(2-3,0+5,-1+4)=(-1,5,3).
\]

Each component is processed independently by position; coordinates are not added crosswise.

### 3.3. Geometric interpretation: head-to-tail rule

To add two geometric vectors, translate the second vector so that its initial point coincides with the terminal point of the first vector. The sum vector is the arrow from the initial point of the first vector to the terminal point of the translated second vector.

This is the **head-to-tail rule**. Alternatively, we can place both vectors at the same initial point and construct a parallelogram; the diagonal starting from the common point represents the sum of the two vectors.

For example, if an object moves 3 meters to the right and then 2 meters upward, the total displacement is the vector \((3,2)\) meters. If the two displacements are performed in reverse order, the final result is still the same.

### 3.4. Sum of multiple vectors

For vectors \(\mathbf v_1,\ldots,\mathbf v_k\) in the same space \(\mathbb R^n\), the sum is computed component by component:

\[
\sum_{j=1}^{k}\mathbf v_j
=\left(
\sum_{j=1}^{k}v_{j1},
\ldots,
\sum_{j=1}^{k}v_{jn}
\right).
\]

For instance, the sum of the three vectors \((1,0),(2,3),(-1,4)\) is

\[
(1,0)+(2,3)+(-1,4)=(2,7).
\]

In motion modeling, this sum can represent the displacement after several consecutive steps. In data processing, it can represent adding contributions from multiple sources.

## 4. Scalar multiplication

### 4.1. Definition

A **scalar** is a real number. Given a vector

\[
\mathbf u=(u_1,u_2,\ldots,u_n)
\]

and a real number \(c\), the product of \(c\) and \(\mathbf u\) is defined by multiplying each component by \(c\):

\[
\boxed{
c\mathbf u=(cu_1,cu_2,\ldots,cu_n).
}
\]

The result remains a vector in the same space \(\mathbb R^n\).

### 4.2. Examples

Given \(\mathbf u=(3,-2)\). Multiplying by \(2\):

\[
2\mathbf u=(2\cdot3,2\cdot(-2))=(6,-4).
\]

Multiplying by \(-1\):

\[
-\mathbf u=(-3,2).
\]

Multiplying by \(0\):

\[
0\mathbf u=(0,0),
\]

which is the zero vector.

### 4.3. Geometric meaning of the scalar factor

Multiplying by \(c\) changes the length and may change the direction of the vector:

- If \(c>1\), the vector becomes longer by a factor of \(c\), keeping the same direction.
- If \(0<c<1\), the vector becomes shorter by a factor of \(c\), keeping the same direction.
- If \(c=1\), the vector is unchanged.
- If \(c=0\), the result is the zero vector.
- If \(c<0\), the direction is reversed and the length is multiplied by \(|c|\).

For example, \(3\mathbf u\) has the same direction as \(\mathbf u\) and is three times as long; \(-2\mathbf u\) has the opposite direction to \(\mathbf u\) and is twice as long.

### 4.4. Length after scalar multiplication

With the Euclidean norm:

\[
\|\mathbf u\|=\sqrt{u_1^2+\cdots+u_n^2},
\]

we have:

\[
\boxed{\|c\mathbf u\|=|c|\|\mathbf u\|.}
\]

The absolute value appears because length is always non-negative, even when \(c\) is negative.

For example, \(\mathbf u=(3,4)\) has length

\[
\|\mathbf u\|=\sqrt{3^2+4^2}=5.
\]

The vector \(-2\mathbf u=(-6,-8)\) has length \(10=|-2|\cdot5\), but points in the opposite direction to \(\mathbf u\).

## 5. Algebraic rules

Addition and scalar multiplication obey consistent rules in \(\mathbb R^n\). For vectors \(\mathbf u,\mathbf v,\mathbf w\) and real numbers \(a,b\):

| Rule | Identity |
|---|---|
| Commutativity of addition | \(\mathbf u+\mathbf v=\mathbf v+\mathbf u\) |
| Associativity of addition | \((\mathbf u+\mathbf v)+\mathbf w=\mathbf u+(\mathbf v+\mathbf w)\) |
| Zero vector | \(\mathbf u+\mathbf 0=\mathbf u\) |
| Additive inverse | \(\mathbf u+(-\mathbf u)=\mathbf 0\) |
| Multiplication by 1 | \(1\mathbf u=\mathbf u\) |
| Scalar associativity | \(a(b\mathbf u)=(ab)\mathbf u\) |
| Distributivity over vector sum | \(a(\mathbf u+\mathbf v)=a\mathbf u+a\mathbf v\) |
| Distributivity over scalar sum | \((a+b)\mathbf u=a\mathbf u+b\mathbf u\) |

### 5.1. Zero vector

The zero vector in \(\mathbb R^n\) is

\[
\mathbf 0=(0,0,\ldots,0).
\]

It is the additive identity: adding the zero vector leaves the original vector unchanged. The zero vector is also the result of multiplying any vector by 0.

### 5.2. Additive inverse

For \(\mathbf u=(u_1,\ldots,u_n)\), the additive inverse is

\[
-\mathbf u=(-u_1,\ldots,-u_n).
\]

We have \(\mathbf u+(-\mathbf u)=\mathbf 0\). Geometrically, two additive inverses have the same length but opposite directions.

The difference of two vectors is defined via the additive inverse:

\[
\boxed{\mathbf u-\mathbf v=\mathbf u+(-\mathbf v).}
\]

Example:

\[
(5,2)-(1,7)=(5,2)+(-1,-7)=(4,-5).
\]

### 5.3. Explaining the rules via coordinates

The rules above follow from the corresponding properties of real numbers. For instance:

\[
\begin{aligned}
a(\mathbf u+\mathbf v)
&=a(u_1+v_1,\ldots,u_n+v_n)\\
&=(a(u_1+v_1),\ldots,a(u_n+v_n))\\
&=(au_1+av_1,\ldots,au_n+av_n)\\
&=a\mathbf u+a\mathbf v.
\end{aligned}
\]

Similarly, associativity of vector addition holds because real number addition is associative in each coordinate. Thus we can group additions in any convenient way without changing the result.

## 6. Linear combinations

An expression of the form

\[
\boxed{
\mathbf w=a_1\mathbf v_1+a_2\mathbf v_2+\cdots+a_k\mathbf v_k
}
\]

is called a **linear combination** of the vectors \(\mathbf v_1,\ldots,\mathbf v_k\), with scalar coefficients \(a_1,\ldots,a_k\).

It is evaluated by multiplying each vector by its corresponding coefficient and then adding the results.

### 6.1. Example

Given

\[
\mathbf u=(1,2),\qquad \mathbf v=(3,-1).
\]

Compute \(2\mathbf u-3\mathbf v\):

\[
\begin{aligned}
2\mathbf u&=(2,4),\\
3\mathbf v&=(9,-3),\\
2\mathbf u-3\mathbf v
&=(2,4)-(9,-3)\\
&=\boxed{(-7,7)}.
\end{aligned}
\]

### 6.2. Which vectors do linear combinations produce?

The set of all linear combinations of a family of vectors is called the **span** of that family. For example, in \(\mathbb R^2\):

- Linear combinations of \((1,0)\) produce only vectors of the form \((a,0)\), lying on the horizontal axis.
- Linear combinations of \((1,0)\) and \((0,1)\) produce every vector \((a,b)\) in \(\mathbb R^2\).

This idea is the foundation for studying bases, dimension, and systems of linear equations in subsequent lessons.

## 7. Matrix representation

If we place the vectors as columns in a matrix:

\[
A=\begin{bmatrix}\mathbf v_1&\mathbf v_2&\cdots&\mathbf v_k\end{bmatrix},
\]

and the coefficients into a vector

\[
\mathbf c=
\begin{bmatrix}
c_1\\c_2\\\vdots\\c_k
\end{bmatrix},
\]

then the linear combination is written compactly as:

\[
\boxed{A\mathbf c=c_1\mathbf v_1+\cdots+c_k\mathbf v_k.}
\]

Matrix-vector multiplication packages multiple scalar multiplications and vector additions. When data sizes are large, this representation is convenient for numerical computation and implementation using linear algebra libraries.

Example:

\[
A=
\begin{bmatrix}
1&3\\
2&-1
\end{bmatrix},\qquad
\mathbf c=
\begin{bmatrix}
2\\-3
\end{bmatrix}.
\]

Then:

\[
A\mathbf c=
\begin{bmatrix}
1\cdot2+3\cdot(-3)\\
2\cdot2+(-1)\cdot(-3)
\end{bmatrix}
=
\begin{bmatrix}
-7\\7
\end{bmatrix}.
\]

The result matches the combination \(2(1,2)-3(3,-1)=(-7,7)\) from the previous section.

## 8. Applications in computer science

### 8.1. Combining displacements or state changes

In motion simulation, position can be updated by adding displacement vectors. If an agent moves along the vector \((2,1)\) and then continues along the vector \((-1,3)\), the total displacement is

\[
(2,1)+(-1,3)=(1,4).
\]

In state models, changes across multiple components can be added to produce a new state, provided they are in the same space and share the same interpretation.

### 8.2. Combining data features

An object can be described by a feature vector:

\[
\mathbf x=(x_1,x_2,\ldots,x_n),
\]

such as number of visits, active duration, storage used, and error count. Vector addition can combine contributions of the same kind across sources or time intervals.

Scalar multiplication allows changing the weight or scale of a vector. For example, multiplying a load vector by 0.5 describes half the load level under a linear model.

### 8.3. Combining embeddings

In language processing and search, a word or data item can be mapped to an embedding vector. A weighted sum of multiple embeddings can be used to create a combined representation:

\[
\mathbf e=0.7\mathbf e_1+0.3\mathbf e_2.
\]

This operation produces a vector of the same dimension. The semantic interpretation of the result depends on the embedding model and how it was trained; one cannot assume every embedding addition corresponds exactly to a meaningful combination in natural language.

### 8.4. Linear interpolation

Given two vectors \(\mathbf u,\mathbf v\). For \(t\in[0,1]\), the expression

\[
\mathbf p(t)=(1-t)\mathbf u+t\mathbf v
\]

is a linear combination lying on the line segment connecting the two vectors in coordinate space. When \(t=0\), the result is \(\mathbf u\); when \(t=1\), the result is \(\mathbf v\); intermediate values produce interpolated points.

Linear interpolation is used in graphics, animation, parameter transitions, and certain representation blending operations.

## 9. Common mistakes

1. **Adding vectors of different dimensions.** Two vectors must belong to the same coordinate space to be added component by component.
2. **Adding components at mismatched positions.** The \(i\)-th component must only be added to the \(i\)-th component, never crosswise across coordinates.
3. **Confusing scalars with vectors.** A scalar is a single number; multiplying a vector by a scalar changes every component by the same factor.
4. **Forgetting the sign of a negative scalar.** A negative factor reverses the direction of the vector; when computing coordinates, both negative and positive components must be multiplied.
5. **Using \(c\) instead of \(|c|\) when computing length.** The length after scaling is \(|c|\|\mathbf u\|\), which is always non-negative.
6. **Confusing points with vectors.** A point is a position, whereas a vector is a displacement or directed quantity. Operations must be interpreted properly according to context.
7. **Assuming vector addition always has physical meaning.** Coordinate operations can always be carried out, but meaningful application requires components to be compatible in units and interpretation.

## 10. Computation procedure

When performing vector addition or scalar multiplication, follow these steps:

1. Check whether the vectors have the same dimension and the same coordinate system.
2. Write the components in the same order.
3. For addition or subtraction, compute each coordinate separately.
4. For scalar multiplication, multiply all components by the same real number.
5. If an expression contains multiple operations, perform scalar multiplication first and then add the vectors using associativity and distributivity.
6. If a geometric interpretation is needed, check direction and length, especially when the scalar factor is negative.
7. Verify the units and meaning of each component in the practical application.

## 11. Self-check exercises

**Exercise 1.** Given \(\mathbf u=(2,-1,3)\) and \(\mathbf v=(4,5,-2)\). Compute \(\mathbf u+\mathbf v\).

\[
\mathbf u+\mathbf v=(2+4,-1+5,3-2)=(6,4,1).
\]

**Exercise 2.** Given \(\mathbf a=(-2,3)\). Compute \(3\mathbf a\) and \(-\mathbf a\).

\[
3\mathbf a=(-6,9),\qquad -\mathbf a=(2,-3).
\]

**Exercise 3.** If \(\|\mathbf u\|=7\), compute \(\|-4\mathbf u\|\).

\[
\|-4\mathbf u\|=|-4|\|\mathbf u\|=4\cdot7=28.
\]

**Exercise 4.** Given \(\mathbf u=(1,2)\), \(\mathbf v=(3,-1)\). Compute \(2\mathbf u-3\mathbf v\).

\[
2\mathbf u-3\mathbf v=(2,4)-(9,-3)=(-7,7).
\]

**Exercise 5.** Find \(t\) such that \((1-t)(2,0)+t(6,4)=(4,2)\).

Comparing each coordinate:

\[
2(1-t)+6t=4,\qquad 4t=2.
\]

Both equations give \(t=1/2\). The point \((4,2)\) is the midpoint of the two given vectors.

**Exercise 6.** Why can \((1,2)\) not be added directly to \((3,4,5)\)?

The first vector belongs to \(\mathbb R^2\) and the second belongs to \(\mathbb R^3\). They have different dimensions, so component-wise addition is undefined. A conversion or embedding into the same space must be specified before adding.

The exercises test component-wise addition, scalar multiplication, length, linear combinations, interpolation, and the same-dimension requirement.
