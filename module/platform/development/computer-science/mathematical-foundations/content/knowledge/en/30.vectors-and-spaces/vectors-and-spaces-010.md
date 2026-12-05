# Inner products, vector norms, and angles

Vectors represent quantities with multiple components, such as position, velocity, color, or features of a data sample. To compare two vectors, we need to know to what extent they point in the same direction, whether they are perpendicular, and how long each vector is. The **dot product** connects those three questions: from the dot product we compute length, the angle between two vectors, and the condition of orthogonality.

This lesson belongs to the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, building mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics. Dot products and vector norms appear in computational geometry, graphics, signal processing, similarity search, and machine learning.

## 1. Vectors in coordinate space

A vector in \(n\)-dimensional space \(\mathbb R^n\) can be written as:

\[
\mathbf a=(a_1,a_2,\ldots,a_n),
\]

where \(a_i\) is the \(i\)-th coordinate. We can also represent a vector in column form:

\[
\mathbf a=
\begin{bmatrix}
a_1\\a_2\\\vdots\\a_n
\end{bmatrix}.
\]

Two vectors can be added or take a dot product in the standard way only when they have the same dimension.

### Vector addition and scalar multiplication

With:

\[
\mathbf a=(a_1,\ldots,a_n),\qquad
\mathbf b=(b_1,\ldots,b_n),
\]

we define:

\[
\mathbf a+\mathbf b
=(a_1+b_1,\ldots,a_n+b_n)
\]

and for a real number \(c\):

\[
c\mathbf a=(ca_1,\ldots,ca_n).
\]

Example:

\[
(1,2,3)+(4,-1,2)=(5,1,5).
\]

These operations lay the foundation for defining the dot product and length.

## 2. Definition of the dot product

For two vectors in \(\mathbb R^n\):

\[
\mathbf a=(a_1,\ldots,a_n),\qquad
\mathbf b=(b_1,\ldots,b_n),
\]

the **dot product** (or Euclidean inner product) is the real number:

\[
\boxed{
\mathbf a\cdot\mathbf b
=\sum_{i=1}^{n}a_ib_i
=a_1b_1+\cdots+a_nb_n.
}
\]

The result of the dot product is a number, not a vector.

### Direct calculation example

Given:

\[
\mathbf a=(1,2,2),\qquad
\mathbf b=(2,0,1).
\]

Then:

\[
\begin{aligned}
\mathbf a\cdot\mathbf b
&=1\cdot2+2\cdot0+2\cdot1\\
&=2+0+2\\
&=4.
\end{aligned}
\]

### Matrix representation

If \(\mathbf a,\mathbf b\) are viewed as column vectors, the dot product can be written as:

\[
\boxed{\mathbf a\cdot\mathbf b=\mathbf a^T\mathbf b.}
\]

where \(\mathbf a^T\) is the transpose of \(\mathbf a\), turning a column vector into a row vector. This matrix multiplication produces a \(1\times1\) matrix, corresponding to a real number.

Example:

\[
\begin{bmatrix}1&2&2\end{bmatrix}
\begin{bmatrix}2\\0\\1\end{bmatrix}
=4.
\]

## 3. Algebraic properties of the dot product

For vectors \(\mathbf a,\mathbf b,\mathbf c\) in the same space \(\mathbb R^n\), and real numbers \(r,s\), the Euclidean dot product has the following properties:

### Symmetry

\[
\boxed{\mathbf a\cdot\mathbf b=\mathbf b\cdot\mathbf a.}
\]

The order of the two vectors does not change the result.

### Linearity in each argument

\[
(\mathbf a+\mathbf b)\cdot\mathbf c
=\mathbf a\cdot\mathbf c+\mathbf b\cdot\mathbf c,
\]

\[
\mathbf a\cdot(\mathbf b+\mathbf c)
=\mathbf a\cdot\mathbf b+\mathbf a\cdot\mathbf c.
\]

### Compatibility with scalar multiplication

\[
(r\mathbf a)\cdot\mathbf b
=r(\mathbf a\cdot\mathbf b),
\]

\[
\mathbf a\cdot(s\mathbf b)
=s(\mathbf a\cdot\mathbf b).
\]

### Positive definiteness

\[
\boxed{\mathbf a\cdot\mathbf a\geq0.}
\]

Moreover:

\[
\mathbf a\cdot\mathbf a=0
\iff\mathbf a=\mathbf0.
\]

The last property distinguishes the Euclidean dot product from an arbitrary product between coordinates.

## 4. Length or Euclidean norm of a vector

The length of a vector \(\mathbf a\), also called the **Euclidean norm**, is defined as the square root of the dot product of the vector with itself:

\[
\boxed{
\|\mathbf a\|_2
=\sqrt{\mathbf a\cdot\mathbf a}
=\sqrt{a_1^2+\cdots+a_n^2}.
}
\]

The notation \(\|\mathbf a\|\) is often used in place of \(\|\mathbf a\|_2\) when the context is clear.

### Examples

With \(\mathbf a=(1,2,2)\):

\[
\begin{aligned}
\|\mathbf a\|
&=\sqrt{1^2+2^2+2^2}\\
&=\sqrt{9}=3.
\end{aligned}
\]

With \(\mathbf b=(2,0,1)\):

\[
\|\mathbf b\|=\sqrt{2^2+0^2+1^2}=\sqrt5.
\]

### Norm of the zero vector

The zero vector:

\[
\mathbf0=(0,0,\ldots,0)
\]

has length:

\[
\|\mathbf0\|=0.
\]

Every nonzero vector has positive length.

### Unit vectors

A vector of length 1 is called a **unit vector**. If \(\mathbf a\neq\mathbf0\), the vector:

\[
\boxed{\widehat{\mathbf a}=\frac{\mathbf a}{\|\mathbf a\|}}
\]

is the unit vector in the same direction as \(\mathbf a\).

For example, with \(\mathbf a=(1,2,2)\) and \(\|\mathbf a\|=3\):

\[
\widehat{\mathbf a}=\left(\frac13,\frac23,\frac23\right).
\]

One can verify that the length of this vector equals 1.

## 5. Distance between two points or two vectors

The Euclidean distance between two vectors \(\mathbf a\) and \(\mathbf b\) is defined as:

\[
\boxed{d(\mathbf a,\mathbf b)=\|\mathbf a-\mathbf b\|.}
\]

Written in coordinates:

\[
d(\mathbf a,\mathbf b)
=\sqrt{\sum_{i=1}^{n}(a_i-b_i)^2}.
\]

For example, with \(\mathbf a=(1,2)\), \(\mathbf b=(4,6)\):

\[
d(\mathbf a,\mathbf b)
=\sqrt{(1-4)^2+(2-6)^2}
=\sqrt{9+16}=5.
\]

When viewing the two vectors as coordinates of two points, this formula is the shortest straight-line distance between two points in Euclidean space.

## 6. Cauchy–Schwarz inequality

A foundational result of the dot product is the **Cauchy–Schwarz inequality**:

\[
\boxed{
|\mathbf a\cdot\mathbf b|
\leq\|\mathbf a\|\,\|\mathbf b\|.
}
\]

It holds for any two vectors in \(\mathbb R^n\).

### Proof

If \(\mathbf b=\mathbf0\), both sides equal 0 and the inequality holds.

Consider \(\mathbf b\neq\mathbf0\). For every real number \(t\):

\[
\|\mathbf a-t\mathbf b\|^2\geq0.
\]

Expanding using properties of the dot product:

\[
\begin{aligned}
0
&\leq(\mathbf a-t\mathbf b)\cdot(\mathbf a-t\mathbf b)\\
&=\|\mathbf a\|^2-2t(\mathbf a\cdot\mathbf b)
+t^2\|\mathbf b\|^2.
\end{aligned}
\]

Choose:

\[
t=\frac{\mathbf a\cdot\mathbf b}{\|\mathbf b\|^2}.
\]

Substituting into the expression above:

\[
0\leq
\|\mathbf a\|^2
-\frac{(\mathbf a\cdot\mathbf b)^2}{\|\mathbf b\|^2}.
\]

Multiplying by \(\|\mathbf b\|^2>0\):

\[
(\mathbf a\cdot\mathbf b)^2
\leq\|\mathbf a\|^2\|\mathbf b\|^2.
\]

Taking the square root of both non-negative sides:

\[
|\mathbf a\cdot\mathbf b|
\leq\|\mathbf a\|\,\|\mathbf b\|.
\]

Thus the inequality is proved.

### When does equality hold?

Equality holds when the two vectors are linearly dependent, meaning one vector is a scalar multiple of the other. The case involving the zero vector also satisfies equality.

If two nonzero vectors point in the same or opposite directions, we have:

\[
|\mathbf a\cdot\mathbf b|
=\|\mathbf a\|\,\|\mathbf b\|.
\]

## 7. Angle between two vectors

In Euclidean geometry, the angle between two nonzero vectors is determined via the dot product:

\[
\boxed{
\cos\theta
=\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}.
}
\]

By the Cauchy–Schwarz inequality:

\[
-1\leq
\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}
\leq1,
\]

so there exists an angle \(\theta\in[0,\pi]\) whose cosine equals this ratio.

We can compute the angle:

\[
\boxed{
\theta=\arccos\left(
\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}
\right).
}
\]

Condition: both vectors must be nonzero, since one cannot divide by length zero.

### Interpreting the sign of the dot product

For two nonzero vectors:

| Dot product | Angle | Geometric relationship |
|---|---|---|
| \(\mathbf a\cdot\mathbf b>0\) | \(0\leq\theta<90^\circ\) | Acute angle |
| \(\mathbf a\cdot\mathbf b=0\) | \(\theta=90^\circ\) | Perpendicular |
| \(\mathbf a\cdot\mathbf b<0\) | \(90^\circ<\theta\leq180^\circ\) | Obtuse angle |

If two vectors point in the same direction, \(\theta=0\) and the cosine equals 1. If they point in opposite directions, \(\theta=\pi\) and the cosine equals -1.

### Angle calculation example

Given:

\[
\mathbf a=(1,2,2),\qquad
\mathbf b=(2,0,1).
\]

We have computed:

\[
\mathbf a\cdot\mathbf b=4,\qquad
\|\mathbf a\|=3,\qquad
\|\mathbf b\|=\sqrt5.
\]

Therefore:

\[
\cos\theta=\frac{4}{3\sqrt5}\approx0.5963.
\]

It follows that:

\[
\theta=\arccos(0.5963)\approx53.4^\circ.
\]

The angle is acute because the dot product is positive.

## 8. Orthogonality

Two vectors are called **orthogonal** if their dot product equals 0:

\[
\boxed{\mathbf a\perp\mathbf b
\iff\mathbf a\cdot\mathbf b=0.}
\]

If both vectors are nonzero, this condition is equivalent to the angle between them being \(90^\circ\).

### Example

Given:

\[
\mathbf a=(1,2,-1),\qquad
\mathbf b=(2,0,2).
\]

Dot product:

\[
\mathbf a\cdot\mathbf b
=1\cdot2+2\cdot0+(-1)\cdot2
=2-2=0.
\]

Therefore the two vectors are orthogonal.

### The zero vector and orthogonality

By algebraic definition, the zero vector has dot product 0 with every vector:

\[
\mathbf0\cdot\mathbf a=0.
\]

Thus, the zero vector is orthogonal to every vector in the dot-product sense. However, one cannot say the angle between the zero vector and another vector is \(90^\circ\), because the angle of the zero vector is undefined.

### Orthonormal sets of vectors

A set of vectors is **orthonormal** if:

1. Each vector has length equal to 1.
2. Any two distinct vectors in the set have dot product equal to 0.

For vectors \(\mathbf q_1,\ldots,\mathbf q_k\):

\[
\mathbf q_i\cdot\mathbf q_j=
\begin{cases}
1,&i=j,\\
0,&i\neq j.
\end{cases}
\]

Orthonormal vectors make coordinate representation, signal analysis, and matrix computations convenient.

## 9. Triangle inequality for vector length

Euclidean length satisfies the **triangle inequality**:

\[
\boxed{\|\mathbf a+\mathbf b\|
\leq\|\mathbf a\|+\|\mathbf b\|.}
\]

Geometric meaning: going directly from the start point to the end point is no longer than going through an intermediate point.

### Proof

Square the length of the sum:

\[
\begin{aligned}
\|\mathbf a+\mathbf b\|^2
&=(\mathbf a+\mathbf b)\cdot(\mathbf a+\mathbf b)\\
&=\|\mathbf a\|^2
+2\mathbf a\cdot\mathbf b
+\|\mathbf b\|^2.
\end{aligned}
\]

By Cauchy–Schwarz:

\[
\mathbf a\cdot\mathbf b
\leq|\mathbf a\cdot\mathbf b|
\leq\|\mathbf a\|\,\|\mathbf b\|.
\]

It follows that:

\[
\begin{aligned}
\|\mathbf a+\mathbf b\|^2
&\leq\|\mathbf a\|^2
+2\|\mathbf a\|\,\|\mathbf b\|
+\|\mathbf b\|^2\\
&=(\|\mathbf a\|+\|\mathbf b\|)^2.
\end{aligned}
\]

Both sides are non-negative, so taking square roots gives:

\[
\|\mathbf a+\mathbf b\|
\leq\|\mathbf a\|+\|\mathbf b\|.
\]

## 10. Projection of one vector onto another

The dot product allows decomposing a vector into a component parallel to and a component perpendicular to a chosen direction.

For \(\mathbf b\neq\mathbf0\), the **vector projection** of \(\mathbf a\) onto the direction \(\mathbf b\) is:

\[
\boxed{
\operatorname{proj}_{\mathbf b}\mathbf a
=\frac{\mathbf a\cdot\mathbf b}
{\mathbf b\cdot\mathbf b}\mathbf b.
}
\]

The projection is a vector collinear with \(\mathbf b\). The remainder:

\[
\mathbf r=\mathbf a-\operatorname{proj}_{\mathbf b}\mathbf a
\]

is orthogonal to \(\mathbf b\).

### Example

Given \(\mathbf a=(3,2)\), \(\mathbf b=(1,0)\). Then:

\[
\mathbf a\cdot\mathbf b=3,\qquad
\mathbf b\cdot\mathbf b=1.
\]

Therefore:

\[
\operatorname{proj}_{\mathbf b}\mathbf a=(3,0).
\]

Perpendicular component:

\[
\mathbf r=(3,2)-(3,0)=(0,2).
\]

We check:

\[
\mathbf r\cdot\mathbf b=(0,2)\cdot(1,0)=0.
\]

## 11. Cosine similarity

In data processing, one often wants to compare the directions of two vectors with little dependence on their magnitudes. **Cosine similarity** is precisely the cosine of the angle between two nonzero vectors:

\[
\boxed{
\operatorname{cosSim}(\mathbf a,\mathbf b)
=\frac{\mathbf a\cdot\mathbf b}
{\|\mathbf a\|\,\|\mathbf b\|}.
}
\]

Values lie in the interval \([-1,1]\):

- Near 1: the two vectors point in similar directions.
- Near 0: the two vectors are nearly perpendicular.
- Near -1: the two vectors point in nearly opposite directions.

For non-negative features, such as word frequencies, cosine similarity typically lies in \([0,1]\).

### Example

Given two vectors:

\[
\mathbf a=(1,1,0),\qquad
\mathbf b=(2,2,0).
\]

We have:

\[
\mathbf a\cdot\mathbf b=4,\quad
\|\mathbf a\|=\sqrt2,\quad
\|\mathbf b\|=2\sqrt2.
\]

Therefore:

\[
\operatorname{cosSim}(\mathbf a,\mathbf b)
=\frac4{4}=1.
\]

The two vectors have different lengths yet point in the same direction, so cosine similarity equals 1.

### Comparison with Euclidean distance

Euclidean distance considers both direction and magnitude:

\[
d(\mathbf a,\mathbf b)=\|\mathbf a-\mathbf b\|.
\]

Cosine similarity focuses on direction. For example, \((1,1)\) and \((100,100)\) have cosine similarity equal to 1 yet a large Euclidean distance.

Therefore, choosing which measure to use depends on the question:

- If magnitude is meaningful, Euclidean distance may be appropriate.
- If only direction or proportional patterns among components matter, cosine similarity may be appropriate.

Cosine similarity is undefined if either vector is the zero vector.

## 12. Applications of the dot product

### Physics: work of a force

If a force \(\mathbf F\) displaces an object by \(\mathbf d\), mechanical work in the constant-force case is:

\[
\boxed{W=\mathbf F\cdot\mathbf d
=\|\mathbf F\|\,\|\mathbf d\|\cos\theta.}
\]

Only the component of force along the displacement does work. The component perpendicular to the displacement contributes nothing to work.

### Computer graphics

The dot product between a surface normal vector and a lighting direction helps compute how strongly a surface faces a light source. For unit vectors, the cosine component gives the geometric illumination intensity in a simple model.

### Search and recommender systems

A document or user can be represented by a feature vector. Cosine similarity helps compare two representations based on direction, commonly used in semantic search, document retrieval, and recommendations.

### Machine learning

In linear models, the expression:

\[
\mathbf w\cdot\mathbf x+b
\]

is used to compute a score from a feature vector \(\mathbf x\), weights \(\mathbf w\), and bias \(b\). The dot product measures the weighted sum of features.

### Orthogonality checks in computation

In numerical algorithms, orthogonality helps separate independent components along geometric directions. Methods such as Gram–Schmidt construct orthonormal vector systems from linearly independent vectors.

## 13. Computation in Python

The following code computes the dot product, norm, and angle between two vectors. It checks that dimensions match and rejects angle calculation if there is a zero vector.

~~~python
import math

def dot(a, b):
    if len(a) != len(b):
        raise ValueError("Vectors must have the same dimension")
    return sum(x * y for x, y in zip(a, b))

def norm(a):
    return math.sqrt(dot(a, a))

def angle_radians(a, b):
    norm_a = norm(a)
    norm_b = norm(b)
    if norm_a == 0 or norm_b == 0:
        raise ValueError("Angle is undefined for the zero vector")

    cosine = dot(a, b) / (norm_a * norm_b)
    # Clamp small floating-point overshoots into [-1, 1].
    cosine = max(-1.0, min(1.0, cosine))
    return math.acos(cosine)

a = [1, 2, 2]
b = [2, 0, 1]

print(dot(a, b))                    # 4
print(norm(a))                      # 3.0
print(norm(b))                      # approximately 2.236
print(math.degrees(angle_radians(a, b)))  # approximately 53.4
~~~

If each vector has \(n\) coordinates, the above operations take \(O(n)\) time. Auxiliary memory is \(O(1)\), excluding storage of the two input vectors.

Clamping the cosine value to \([-1,1]\) handles floating-point rounding errors. In exact mathematics, the Cauchy–Schwarz inequality already guarantees the ratio lies in this interval.

## 14. Common mistakes

- **Confusing dot product with cross product:** the dot product yields a number; the cross product in \(\mathbb R^3\) yields a vector.
- **Multiplying mismatched coordinates:** corresponding coordinates must be multiplied and then all products summed.
- **Adding vectors of different dimensions:** standard addition and dot product require two vectors of the same dimension.
- **Forgetting the square root when computing length:** \(\mathbf a\cdot\mathbf a\) is the squared length; length is its square root.
- **Omitting absolute value in Cauchy–Schwarz:** the full form is \(|\mathbf a\cdot\mathbf b|\leq\|\mathbf a\|\|\mathbf b\|\).
- **Computing an angle with the zero vector:** the angle formula is undefined if a vector has length 0.
- **Assuming dot product 0 always means a 90-degree angle:** this holds only when both vectors are nonzero.
- **Assuming a positive dot product means the same direction:** it only indicates an acute angle; two vectors point in the exact same direction when the angle is 0.
- **Omitting normalization when computing cosine similarity:** the dot product must be divided by the product of lengths.
- **Confusing cosine similarity with distance:** cosine measures direction, whereas Euclidean distance also depends on magnitude.
- **Ignoring floating-point error:** when using arccos in a program, the cosine value should be clamped into \([-1,1]\) to avoid rounding errors.

## 15. Self-check exercises

**Exercise 1.** Compute the dot product of \(\mathbf a=(2,-1,3)\) and \(\mathbf b=(1,4,2)\).

**Exercise 2.** Compute the length of the vector \(\mathbf u=(3,4)\).

**Exercise 3.** Normalize the vector \(\mathbf v=(2,0,-2)\) into a unit vector in the same direction.

**Exercise 4.** Are the two vectors \(\mathbf a=(1,2)\) and \(\mathbf b=(2,-1)\) orthogonal?

**Exercise 5.** Compute the cosine of the angle between \(\mathbf a=(1,0)\) and \(\mathbf b=(1,1)\).

**Exercise 6.** Two nonzero vectors have a negative dot product. Is the angle between them acute, right, or obtuse?

**Exercise 7.** Given \(\mathbf a=(3,2)\), \(\mathbf b=(1,0)\). Find the projection of \(\mathbf a\) onto \(\mathbf b\).

**Exercise 8.** Compute the cosine similarity between \(\mathbf a=(1,1)\) and \(\mathbf b=(5,5)\).

**Exercise 9.** State the Cauchy–Schwarz inequality and the condition for equality.

**Exercise 10.** Why is the angle between the zero vector and any vector undefined?

### Suggested answers

1. \(\mathbf a\cdot\mathbf b=2\cdot1+(-1)\cdot4+3\cdot2=4\).
2. \(\|\mathbf u\|=\sqrt{3^2+4^2}=5\).
3. \(\|\mathbf v\|=\sqrt8=2\sqrt2\), so \(\widehat{\mathbf v}=(1/\sqrt2,0,-1/\sqrt2)\).
4. Yes. \(\mathbf a\cdot\mathbf b=1\cdot2+2\cdot(-1)=0\).
5. \(\cos\theta=(1)/(1\cdot\sqrt2)=1/\sqrt2\), so \(\theta=45^\circ\).
6. Obtuse angle, because the cosine of the angle equals the dot product divided by two positive lengths, giving a negative value.
7. \(\operatorname{proj}_{\mathbf b}\mathbf a=((3,2)\cdot(1,0))/1\cdot(1,0)=(3,0)\).
8. Cosine similarity equals \(1\), because the two vectors point in the same direction.
9. \(|\mathbf a\cdot\mathbf b|\leq\|\mathbf a\|\|\mathbf b\|\). Equality holds when the two vectors are linearly dependent, including the case with the zero vector.
10. The angle formula divides by the product of the two lengths; the length of the zero vector is 0, making the denominator 0. Geometrically, the zero vector has no direction.

## Conclusion

The dot product of two Euclidean vectors is the sum of products of corresponding coordinates. The dot product of a vector with itself gives its squared length; the dot product between two nonzero vectors determines the cosine of the angle between them. The Cauchy–Schwarz inequality guarantees the cosine lies in \([-1,1]\), while a dot product equal to 0 indicates orthogonality. These concepts lead to Euclidean distance, projections, and cosine similarity, and are foundational tools in graphics, physics, search, and machine learning. In computation, attention must be paid to dimension, normalization, and the zero-vector case.
