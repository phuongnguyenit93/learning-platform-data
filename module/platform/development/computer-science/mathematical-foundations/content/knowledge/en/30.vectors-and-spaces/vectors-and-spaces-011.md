# Vector norms, metrics, and standard p-norms

When working with vectors, we often need to answer two questions: how large is a vector, and how far apart are two vectors or two points. In the plane, we are used to Euclidean length; however, in computer science, many problems require other ways of measuring. For example, distance in grid steps, maximum deviation in a single coordinate, or the sum of absolute deviations across features may be more suitable.

A **vector norm** is a function that measures the magnitude of a vector according to consistent axioms. From a norm, we construct a **distance** between two vectors by taking the norm of their difference. The \(L_1\), \(L_2\), \(L_p\), and \(L_\infty\) norms are common choices; each norm emphasizes a different aspect of magnitude and difference.

## 1. Vector magnitude and the concept of a norm

Consider a vector \(\mathbf{x}\in\mathbb{R}^n\):

\[
\mathbf{x}=(x_1,x_2,\ldots,x_n)^T.
\]

A **norm** is a function:

\[
\|\cdot\|:\mathbb{R}^n\to\mathbb{R}
\]

that assigns a non-negative real number to each vector, satisfying three axioms:

1. **Non-negativity and definiteness:**

\[
\|\mathbf{x}\|\geq0,\qquad
\|\mathbf{x}\|=0\iff\mathbf{x}=\mathbf{0}.
\]

2. **Absolute homogeneity under scalar multiplication:**

\[
\|\alpha\mathbf{x}\|=|\alpha|\,\|\mathbf{x}\|
\]

for every scalar \(\alpha\in\mathbb{R}\).

3. **Triangle inequality:**

\[
\|\mathbf{x}+\mathbf{y}\|
\leq\|\mathbf{x}\|+\|\mathbf{y}\|.
\]

The first axiom ensures magnitude is non-negative and only the zero vector has magnitude 0. The second axiom states that scaling a vector by \(|\alpha|\) scales its magnitude by \(|\alpha|\). The triangle inequality states that the magnitude of a sum does not exceed the sum of the magnitudes of the individual components.

A norm generalizes the geometric notion of vector length. Not every function returning a non-negative number is a norm; the function must satisfy all three axioms.

## 2. The \(L_1\) norm: sum of absolute values

The \(L_1\) norm, also called the Manhattan norm or taxicab norm, is defined as:

\[
\boxed{\|\mathbf{x}\|_1=\sum_{i=1}^{n}|x_i|}.
\]

It sums the magnitudes of all components, without letting negative signs cancel positive signs.

For example, with \(\mathbf{x}=(3,-4,2)^T\):

\[
\|\mathbf{x}\|_1=|3|+|-4|+|2|=9.
\]

In two dimensions, the set of points with the same \(L_1\) norm centered at the origin forms a diamond. This norm is often appropriate when total differences across dimensions are meaningful, or when movement is restricted to coordinate axes.

## 3. The \(L_2\) norm: Euclidean length

The \(L_2\) norm is the familiar length from the Pythagorean theorem:

\[
\boxed{
\|\mathbf{x}\|_2
=\sqrt{\sum_{i=1}^{n}x_i^2}
}.
\]

For example, with \(\mathbf{x}=(3,-4,2)^T\):

\[
\|\mathbf{x}\|_2
=\sqrt{3^2+(-4)^2+2^2}
=\sqrt{29}.
\]

In two dimensions, the set of points with the same \(L_2\) norm centered at the origin forms a circle. In three dimensions, that set of points forms a sphere.

The \(L_2\) norm is suitable when straight-line length in Euclidean space is the natural measure, such as geometric displacement or Euclidean error between properly normalized feature vectors.

## 4. The \(L_\infty\) norm: maximum component

The \(L_\infty\) norm, also called the maximum norm or Chebyshev norm, takes the largest absolute value among the components:

\[
\boxed{
\|\mathbf{x}\|_\infty=\max_{1\leq i\leq n}|x_i|
}.
\]

With \(\mathbf{x}=(3,-4,2)^T\):

\[
\|\mathbf{x}\|_\infty=\max(3,4,2)=4.
\]

In two dimensions, the set of points with the same \(L_\infty\) norm centered at the origin forms a square with sides parallel to the coordinate axes.

This norm is useful when we care about the largest deviation in a single component, such as bounding the maximum error of each coordinate or the largest discrepancy between two configurations.

## 5. General \(L_p\) norm

For \(p\geq1\), the \(L_p\) norm is defined as:

\[
\boxed{
\|\mathbf{x}\|_p
=\left(\sum_{i=1}^{n}|x_i|^p\right)^{1/p}
}.
\]

Special cases:

- \(p=1\): the \(L_1\) norm.
- \(p=2\): the \(L_2\) norm.
- As \(p\to\infty\): the norm approaches \(L_\infty\).

The parameter \(p\) adjusts how large components contribute to the magnitude. As \(p\) increases, components with large absolute values tend to dominate the result more.

Example with \(\mathbf{x}=(3,4)\):

\[
\|\mathbf{x}\|_1=7,\qquad
\|\mathbf{x}\|_2=5,
\]

and:

\[
\|\mathbf{x}\|_3
=\sqrt[3]{3^3+4^3}
=\sqrt[3]{91}.
\]

### Why is \(p\geq1\) required?

The condition \(p\geq1\) ensures the \(L_p\) formula satisfies the triangle inequality. If \(0<p<1\), the expression can still measure a non-negative quantity, yet in general it is not a norm.

For instance, with \(p=1/2\), set \(\mathbf{x}=(1,0)\), \(\mathbf{y}=(0,1)\). Then:

\[
\|\mathbf{x}\|_{1/2}=1,\qquad
\|\mathbf{y}\|_{1/2}=1,
\]

yet:

\[
\|\mathbf{x}+\mathbf{y}\|_{1/2}
=(1+1)^2=4>2.
\]

The triangle inequality is violated. In machine learning, some functions with \(0<p<1\) are still used as sparsity-inducing penalty quantities, but they must be properly called quasi-norms or penalty functions, not norms under the definition above.

## 6. Comparing norms on a vector

With \(\mathbf{x}=(3,-4,2)^T\), we have:

| Norm | Calculation | Value |
|---|---|---:|
| \(L_1\) | \(3+4+2\) | \(9\) |
| \(L_2\) | \(\sqrt{3^2+4^2+2^2}\) | \(\sqrt{29}\approx5.385\) |
| \(L_3\) | \(\sqrt[3]{3^3+4^3+2^3}\) | \(\sqrt[3]{99}\approx4.626\) |
| \(L_\infty\) | \(\max(3,4,2)\) | \(4\) |

The values differ because each norm uses a different measurement rule. One should not compare norm values directly while ignoring their definitions and measurement purposes.

For all \(\mathbf{x}\in\mathbb{R}^n\), the following relations hold:

\[
\|\mathbf{x}\|_\infty
\leq\|\mathbf{x}\|_2
\leq\|\mathbf{x}\|_1,
\]

\[
\|\mathbf{x}\|_1
\leq\sqrt{n}\,\|\mathbf{x}\|_2,
\qquad
\|\mathbf{x}\|_2
\leq\sqrt{n}\,\|\mathbf{x}\|_\infty.
\]

These inequalities show that different norms can have different values yet still bound one another in finite-dimensional space. For a fixed \(n\), all norms on \(\mathbb{R}^n\) are equivalent in the sense that positive constants exist to bound one norm by multiples of another. That does not mean they yield the same numerical distance or the same near–far ordering in every application.

## 7. From norms to distances

A norm measures the magnitude of a vector relative to the zero vector. To measure the distance between two vectors \(\mathbf{x}\) and \(\mathbf{y}\), we take the norm of their difference:

\[
\boxed{
d(\mathbf{x},\mathbf{y})=\|\mathbf{x}-\mathbf{y}\|
}.
\]

This is the **norm-induced distance**. Two identical vectors have distance 0; if they differ, the distance is positive.

For two points with coordinates \(\mathbf{x}\) and \(\mathbf{y}\), the same formula also represents the distance between two points when using the vector structure of coordinate space.

### Example comparing three distances

Given \(\mathbf{x}=(1,2)\), \(\mathbf{y}=(4,6)\). The difference of the two vectors is:

\[
\mathbf{x}-\mathbf{y}=(-3,-4).
\]

\(L_1\) distance:

\[
d_1(\mathbf{x},\mathbf{y})=|-3|+|-4|=7.
\]

Euclidean distance:

\[
d_2(\mathbf{x},\mathbf{y})
=\sqrt{(-3)^2+(-4)^2}=5.
\]

\(L_\infty\) distance:

\[
d_\infty(\mathbf{x},\mathbf{y})=\max(3,4)=4.
\]

The same two points yield three different values under three measurement methods. Which choice is appropriate depends on the meaning of distance in the problem.

## 8. Distance as a metric

A function \(d:X\times X\to\mathbb{R}\) is called a **metric** (distance function) if for all \(x,y,z\in X\), it satisfies:

1. **Non-negativity:** \(d(x,y)\geq0\).
2. **Identity of indiscernibles:** \(d(x,y)=0\iff x=y\).
3. **Symmetry:** \(d(x,y)=d(y,x)\).
4. **Triangle inequality:** \(d(x,z)\leq d(x,y)+d(y,z)\).

The distance induced by a norm satisfies all four properties. We verify:

- Non-negativity and identity by the norm axioms:

\[
d(\mathbf{x},\mathbf{y})
=\|\mathbf{x}-\mathbf{y}\|\geq0,
\]

and equals 0 if and only if \(\mathbf{x}-\mathbf{y}=\mathbf{0}\), i.e., \(\mathbf{x}=\mathbf{y}\).

- Symmetry:

\[
d(\mathbf{x},\mathbf{y})
=\|\mathbf{x}-\mathbf{y}\|
=\|-(\mathbf{y}-\mathbf{x})\|
=\|\mathbf{y}-\mathbf{x}\|.
\]

- Triangle inequality:

\[
\begin{aligned}
d(\mathbf{x},\mathbf{z})
&=\|\mathbf{x}-\mathbf{z}\|\\
&=\|(\mathbf{x}-\mathbf{y})+(\mathbf{y}-\mathbf{z})\|\\
&\leq\|\mathbf{x}-\mathbf{y}\|
+\|\mathbf{y}-\mathbf{z}\|\\
&=d(\mathbf{x},\mathbf{y})+d(\mathbf{y},\mathbf{z}).
\end{aligned}
\]

Therefore every norm defines a metric on the corresponding vector space.

The converse is not always true: an arbitrary metric is not necessarily induced by a norm. For example, the discrete metric setting the distance between any two distinct elements to 1 can be defined on any set, even a set without vector structure.

## 9. Geometric interpretations of distance

### Manhattan distance

In a street grid allowing only horizontal and vertical movement, the distance between two intersections is the sum of units traveled along each axis. This is precisely the \(L_1\) distance:

\[
d_1(\mathbf{x},\mathbf{y})
=\sum_i|x_i-y_i|.
\]

### Euclidean distance

If straight-line movement is possible in the plane or space, the natural distance is:

\[
d_2(\mathbf{x},\mathbf{y})
=\sqrt{\sum_i(x_i-y_i)^2}.
\]

### Chebyshev distance

If each step allows changing multiple coordinates simultaneously and cost is determined by the largest number of steps along any axis, we use:

\[
d_\infty(\mathbf{x},\mathbf{y})
=\max_i|x_i-y_i|.
\]

For example, on a chessboard, if a king can move in eight directions and each square move has equal cost, the minimum number of moves between two squares is the Chebyshev distance between the coordinates of the two squares.

## 10. Weighted norms

In real data, components can have different importance or units. We can assign positive weights to adjust the contribution of each dimension.

### Weighted Euclidean norm

With \(w_i>0\):

\[
\boxed{
\|\mathbf{x}\|_{2,w}
=\sqrt{\sum_{i=1}^{n}w_i x_i^2}
}.
\]

Corresponding distance:

\[
d_{2,w}(\mathbf{x},\mathbf{y})
=\sqrt{\sum_iw_i(x_i-y_i)^2}.
\]

The weights must be positive so that the norm equals 0 only when all components equal 0. If a weight equals 0, a nonzero vector could still have measure 0, making the expression only a seminorm.

### Weighted \(L_1\) norm

With \(w_i>0\):

\[
\|\mathbf{x}\|_{1,w}=\sum_iw_i|x_i|.
\]

Large weights make differences along the corresponding dimension contribute more to magnitude or distance.

### Feature scaling example

Suppose a record has two features:

- Response time in milliseconds, typically in the range 0–1000.
- Error rate, lying in the range 0–1.

If Euclidean distance is used directly, a difference of a few hundred milliseconds can completely overwhelm differences in error rate. One can normalize features to an appropriate scale or choose weights based on the meaning of the problem. The choice of weights must be justified; there is no single set of weights that is right for every goal.

## 11. Norms and distances in high-dimensional spaces

In machine learning, each object is often represented by a feature vector:

\[
\mathbf{x}=(x_1,x_2,\ldots,x_n).
\]

Distances between two objects can be used to:

- Find nearby data points.
- Cluster objects.
- Find nearest neighbors.
- Detect anomalous points.
- Evaluate the error between a predicted vector and a target vector.

The choice of norm affects the results:

- \(L_1\) sums absolute differences and is usually less dominated by a single very large difference than \(L_2\).
- \(L_2\) squares differences before summing, so large differences have a strong influence.
- \(L_\infty\) cares only about the component with the largest difference.

In high dimensions, distances can become less discriminative: the nearest and farthest distances between points can become relatively close in certain data distributions. This is one aspect of the **curse of dimensionality**. Feature scaling, feature selection, and understanding the data distribution are just as important as choosing the distance formula.

Dot products and cosine similarity are sometimes used to compare the directions of two vectors. However, cosine similarity is not a norm; the expression \(1-\text{cosine similarity}\) is also not always a metric. Similarity measures must be distinguished from norms and metrics.

## 12. Computing norms and distances in Python

The following code implements several basic norms and distances without external libraries:

~~~python
from math import sqrt


def validate_same_dimension(x, y):
    if len(x) != len(y):
        raise ValueError("Vectors must have the same dimension")


def norm_l1(x):
    return sum(abs(value) for value in x)


def norm_l2(x):
    return sqrt(sum(value * value for value in x))


def norm_linf(x):
    return max((abs(value) for value in x), default=0)


def norm_lp(x, p):
    if p < 1:
        raise ValueError("A p-norm requires p >= 1")
    if p == float("inf"):
        return norm_linf(x)
    return sum(abs(value) ** p for value in x) ** (1 / p)


def distance(x, y, norm=norm_l2):
    validate_same_dimension(x, y)
    difference = [a - b for a, b in zip(x, y)]
    return norm(difference)


x = (1, 2)
y = (4, 6)

print(distance(x, y, norm_l1))   # 7
print(distance(x, y, norm_l2))   # 5.0
print(distance(x, y, norm_linf)) # 4
print(norm_lp((3, 4), 3))        # 91 ** (1/3)
~~~

The `distance` function accepts a norm function as a parameter, allowing the same pair of vectors to be measured in multiple ways. In production code, empty vectors, non-numeric data, infinite values, or NaN must be handled explicitly according to the application's input contract.

Weighted Euclidean norm example:

~~~python
def weighted_l2(x, weights):
    if len(x) != len(weights):
        raise ValueError("Weights and vector must have the same dimension")
    if any(weight <= 0 for weight in weights):
        raise ValueError("All weights must be positive")
    return sqrt(sum(
        weight * value * value
        for value, weight in zip(x, weights)
    ))


print(weighted_l2((3, 4), (4, 1)))  # sqrt(52)
~~~

## 13. Procedure for choosing an appropriate norm

When selecting a norm or metric for a problem, consider:

1. **Meaning of differences:** is the total difference, straight-line length, or largest difference what needs to be measured?
2. **Movement structure:** is movement allowed in all directions or only along axes?
3. **Units and scales:** do components have the same units and comparable magnitudes?
4. **Sensitivity to outliers:** should a single very large difference dominate the entire measure?
5. **Dimension:** is the data so high-dimensional that distances lose discriminative power?
6. **Usage goal:** do we need a mathematical norm, a metric satisfying the triangle inequality, or just a similarity score function?

There is no universally best norm for all cases. One should choose based on the data structure and the question to answer, then check whether the results are stable and interpretable.

## 14. Common mistakes

- **Treating every magnitude-measuring function as a norm:** one must check non-negativity and definiteness, scalar homogeneity, and the triangle inequality.
- **Forgetting absolute value in \(L_1\) or \(L_p\):** negative components must not be allowed to cancel positive components.
- **Confusing \(L_2\) with the sum of squares:** the \(L_2\) norm is the square root of the sum of squares.
- **Using the \(L_p\) formula with \(0<p<1\) and calling it a norm:** the triangle inequality can be violated.
- **Measuring distance using the norm of a single point:** the distance between two points must use the difference \(\mathbf{x}-\mathbf{y}\).
- **Assuming norm and metric are the same concept:** a norm measures vector magnitude; a metric measures distance between two elements.
- **Ignoring feature scale:** a dimension with large numeric values can dominate distance even if it is not more important in the domain.
- **Assuming Euclidean distance is always suitable:** the geometry of the problem may fit Manhattan, Chebyshev, or another metric better.
- **Assuming cosine distance is always a metric:** a similarity measure does not automatically satisfy all metric axioms.

## 15. Self-check exercises

**Exercise 1.** Given \(\mathbf{x}=(2,-3,1)\). Compute the \(L_1\), \(L_2\), and \(L_\infty\) norms.

**Answer:**

\[
\|\mathbf{x}\|_1=2+3+1=6,
\]

\[
\|\mathbf{x}\|_2=\sqrt{2^2+(-3)^2+1^2}
=\sqrt{14},
\]

\[
\|\mathbf{x}\|_\infty=\max(2,3,1)=3.
\]

**Exercise 2.** Given two points \(\mathbf{x}=(1,2)\), \(\mathbf{y}=(4,6)\). Compute the Manhattan, Euclidean, and Chebyshev distances.

**Answer:**

\[
d_1=|1-4|+|2-6|=7,
\]

\[
d_2=\sqrt{(-3)^2+(-4)^2}=5,
\]

\[
d_\infty=\max(3,4)=4.
\]

**Exercise 3.** Why is the expression \(L_{1/2}\) not a norm? Point out the violated axiom.

**Answer:** With \(\mathbf{x}=(1,0)\), \(\mathbf{y}=(0,1)\), we have:

\[
\|\mathbf{x}+\mathbf{y}\|_{1/2}=4
>1+1
=\|\mathbf{x}\|_{1/2}+\|\mathbf{y}\|_{1/2}.
\]

It violates the triangle inequality.

**Exercise 4.** Given \(d(\mathbf{x},\mathbf{y})=\|\mathbf{x}-\mathbf{y}\|_2\). Explain why \(d\) is symmetric.

**Answer:** Because \(\mathbf{x}-\mathbf{y}=-(\mathbf{y}-\mathbf{x})\) and the norm satisfies \(\|-\mathbf{v}\|_2=|-1|\|\mathbf{v}\|_2=\|\mathbf{v}\|_2\), so \(d(\mathbf{x},\mathbf{y})=d(\mathbf{y},\mathbf{x})\).

**Exercise 5.** A system has deviations across three components of \((2,-5,3)\). If the goal is to bound the largest deviation on any component, which norm should be used and what is its value?

**Answer:** Use the \(L_\infty\) norm:

\[
\|(2,-5,3)\|_\infty=\max(2,5,3)=5.
\]

**Exercise 6.** Given \(\mathbf{x}=(3,4)\) and weights \(w=(4,1)\). Compute the weighted Euclidean norm.

**Answer:**

\[
\|\mathbf{x}\|_{2,w}
=\sqrt{4\cdot3^2+1\cdot4^2}
=\sqrt{52}.
\]

**Exercise 7.** Why should normalization be considered before computing distance between two records having features of time in milliseconds and error rate from 0 to 1?

**Answer:** The two features have very different scales. Without normalization or weighting, time differences can dominate the distance and render the error rate nearly negligible. A transformation should be chosen based on the domain meaning and analysis goal.

Norms provide ways to measure vector magnitude, while metrics provide ways to measure distance between two objects. The \(L_1\), \(L_2\), \(L_p\), and \(L_\infty\) norms have distinct properties and interpretations. When selecting a measure for a problem, geometry, units, scale, and intended use must be considered so that the results are meaningful.
