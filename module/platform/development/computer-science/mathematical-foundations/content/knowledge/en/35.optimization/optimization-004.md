# Convex sets, convex combinations, and convex functions

Optimization often begins by describing the available choices and how each choice is evaluated. In many problems, the choices form a **convex set**, and the objective function is a **convex function**. These two concepts form the foundation of convex optimization: they help us recognize the geometric structure of the feasible region, understand why a global optimal solution can be found using local conditions, and design algorithms with mathematical guarantees.

A convex set contains the entire line segment connecting any two of its points. A convex function has a graph lying below every chord connecting two points on the graph; equivalently, its value at a convex combination of inputs does not exceed the corresponding convex combination of the function values. These definitions extend naturally from plane geometry to higher-dimensional spaces.

This lesson builds the definitions of convex sets, convex combinations, and the convex hull; identifies common convex sets and operations that preserve convexity; defines convex functions and Jensen's inequality; uses derivatives and the Hessian to test convexity; and then connects these to the feasible region, global minima, strict convexity, and strong convexity in optimization.

## 1. Line segment connecting two points

Given two points \(x,y\in\mathbb{R}^n\). Every point lying on the line segment connecting \(x\) and \(y\) has the form:

\[
\boxed{z(\lambda)=\lambda x+(1-\lambda)y,\quad 0\le\lambda\le1}
\]

When \(\lambda=1\), we have \(z=x\); when \(\lambda=0\), we have \(z=y\). For intermediate values, \(z\) is a point lying between the two endpoints.

For example, in \(\mathbb{R}^2\), take:

\[
x=(0,2),\qquad y=(4,0)
\]

With \(\lambda=\frac12\):

\[
z=\frac12(0,2)+\frac12(4,0)=(2,1)
\]

This is the midpoint of the segment connecting the two points.

One way to visualize this:

~~~text
y
^
|   x •
|      \
|       • z(lambda)
|         \
|          • y
+-----------------> x
~~~

The line segment includes both endpoints and all points in between. Whether this entire line segment is contained is the core criterion for determining whether a set is convex.

## 2. Definition of a convex set

A set \(C\subseteq\mathbb{R}^n\) is called a **convex set** if for all \(x,y\in C\) and all \(\lambda\in[0,1]\), we have:

\[
\boxed{\lambda x+(1-\lambda)y\in C}
\]

In words: take any two points in the set, and the entire line segment connecting them must also lie in the set.

This condition must hold for every pair of points in the set, not just for a few chosen pairs.

### Intuitive examples

- A solid disk is a convex set.
- A solid square is a convex set.
- A solid triangle is a convex set.
- A line or a plane is a convex set.
- A closed half-plane is a convex set.
- An annulus is generally not convex because one can choose two points in the ring whose connecting segment passes through the hole in the middle.
- A C-shaped region is not convex because there are pairs of points whose connecting segment goes outside the shape.

Convexity does not require the set to be bounded. All of \(\mathbb{R}^n\), a half-space, or a ray are all convex sets.

## 3. Convex combination of two points

The expression:

\[
z=\lambda x+(1-\lambda)y,\qquad
\lambda\in[0,1]
\]

is called a **convex combination** of the two points \(x,y\).

The two important conditions are:

1. The coefficients are non-negative.
2. The sum of the coefficients equals 1.

For two points, the coefficients are \(\lambda\) and \(1-\lambda\). For multiple points \(x_1,\ldots,x_k\), a convex combination has the form:

\[
\boxed{
z=\sum_{i=1}^{k}\lambda_i x_i,\qquad
\lambda_i\ge0,\quad
\sum_{i=1}^{k}\lambda_i=1
}
\]

Example:

\[
x_1=(0,0),\quad x_2=(4,0),\quad x_3=(0,3)
\]

Choose:

\[
\lambda_1=\frac12,\quad
\lambda_2=\frac14,\quad
\lambda_3=\frac14
\]

The coefficients are non-negative and sum to 1. The convex combination point is:

\[
\begin{aligned}
z
&=\frac12(0,0)+\frac14(4,0)+\frac14(0,3)\\
&=(1,0.75)
\end{aligned}
\]

This point lies inside the triangle with the three vertices \(x_1,x_2,x_3\).

If a coefficient is negative or the sum of coefficients differs from 1, the expression is in general no longer a convex combination. For example, \(2x-y\) can lie outside the segment connecting \(x,y\).

## 4. Convex hull

Given a set \(S\subseteq\mathbb{R}^n\). The **convex hull** of \(S\), denoted \(\operatorname{conv}(S)\), is the smallest convex set containing \(S\).

Equivalently, the convex hull consists of all finite convex combinations of points in \(S\):

\[
\boxed{
\operatorname{conv}(S)=
\left\{
\sum_{i=1}^{k}\lambda_i x_i:
k\ge1,\ x_i\in S,\ 
\lambda_i\ge0,\ \sum_i\lambda_i=1
\right\}
}
\]

### Examples

- The convex hull of two distinct points is the line segment connecting the two points.
- The convex hull of three non-collinear points in the plane is the solid triangle having those three points as vertices.
- The convex hull of a finite set of points in the plane is the smallest convex polygon containing all the points.
- The convex hull of a solid disk is that disk itself.

In computational geometry, the convex hull is used to find the outer boundary of a point set, discard points lying completely in the interior, and build geometric algorithms.

### Basic properties

The convex hull of \(S\):

- Is always a convex set.
- Contains \(S\).
- Is the smallest convex set containing \(S\).
- If \(S\) is already convex, then \(\operatorname{conv}(S)=S\).
- If \(S\subseteq T\), then \(\operatorname{conv}(S)\subseteq\operatorname{conv}(T)\).

## 5. Common convex sets

### Spaces and affine sets

All of \(\mathbb{R}^n\), a line, a plane, and in general an affine set are convex. An affine set has the form:

\[
A=\{x_0+Vt:t\in\mathbb{R}^k\}
\]

where \(V\) is a fixed matrix. The segment connecting two points in \(A\) remains in \(A\).

### Half-spaces

For a vector \(a\in\mathbb{R}^n\) and a scalar \(b\in\mathbb{R}\), the set:

\[
H=\{x:a^Tx\le b\}
\]

is a closed half-space and is a convex set.

To see this, take \(x,y\in H\) and \(\lambda\in[0,1]\):

\[
\begin{aligned}
a^T(\lambda x+(1-\lambda)y)
&=\lambda a^Tx+(1-\lambda)a^Ty\\
&\le\lambda b+(1-\lambda)b=b
\end{aligned}
\]

Thus the convex combination still belongs to \(H\).

### Balls and unit balls

For a norm \(\|\cdot\|\), the ball:

\[
B(c,r)=\{x:\|x-c\|\le r\}
\]

is a convex set if the norm satisfies the triangle inequality and homogeneity.

For example, the Euclidean ball:

\[
\{x:\|x-c\|_2\le r\}
\]

is a convex set.

### Boxes and hyperrectangles

The set:

\[
C=\{x\in\mathbb{R}^n:l_i\le x_i\le u_i,\ i=1,\ldots,n\}
\]

is a convex set. This is a region bounded coordinate-by-coordinate, often appearing in box-constrained optimization.

### Polyhedra and convex polyhedra

The intersection of finitely many closed half-spaces of the form:

\[
P=\{x:Ax\le b\}
\]

is a **convex polyhedron**. If the set is also bounded, it is often called a bounded convex polyhedron or polytope.

The feasible regions of linear programming often take the form of a convex polyhedron.

## 6. Operations preserving convexity

Certain constructions from convex sets still produce convex sets. These rules help prove that a feasible region is convex without having to go back to the definition for every point.

### Intersection of convex sets

If \(C_1,\ldots,C_k\) are all convex, then:

\[
\boxed{C=\bigcap_{i=1}^{k}C_i}
\]

is also convex.

Reason: two points belonging to the intersection belong to each \(C_i\). Because each \(C_i\) is convex, the segment connecting the two points lies in every \(C_i\), and therefore lies in the intersection.

The result still holds for the intersection of any family of convex sets.

### Affine image

If \(C\) is convex and \(T(x)=Ax+b\) is an affine map, then:

\[
T(C)=\{Ax+b:x\in C\}
\]

is a convex set.

Indeed:

\[
\lambda T(x)+(1-\lambda)T(y)
=T(\lambda x+(1-\lambda)y)
\]

and the argument on the right-hand side belongs to \(C\).

### Affine preimage

If \(C\) is convex and \(T\) is affine, the set:

\[
T^{-1}(C)=\{x:T(x)\in C\}
\]

is also convex.

This is the basis for recognizing that linear and affine constraints produce convex regions.

### Minkowski sum

For two sets \(C,D\), the Minkowski sum is:

\[
C+D=\{x+y:x\in C,\ y\in D\}
\]

If \(C,D\) are convex, then \(C+D\) is convex.

### Unions are not necessarily convex

Although the intersection of convex sets is always convex, their union is in general not convex.

For example, the union of two disjoint solid disks does not contain the segment connecting a point in the first disk to a point in the second disk.

One must not infer the convexity of a union solely from the convexity of each component set.

## 7. Finite convex combinations and closure under combination

If \(C\) is convex, then for any finite number of points \(x_1,\ldots,x_k\in C\) and any coefficients:

\[
\lambda_i\ge0,\qquad \sum_{i=1}^{k}\lambda_i=1
\]

we have:

\[
\boxed{\sum_{i=1}^{k}\lambda_i x_i\in C}
\]

This can be proved by induction on the number of points.

- For \(k=2\), this is precisely the definition of a convex set.
- Assume the result holds for \(k-1\) points.
- If \(\lambda_k=1\), the combination equals \(x_k\in C\).
- If \(\lambda_k<1\), set:

\[
u=\sum_{i=1}^{k-1}\frac{\lambda_i}{1-\lambda_k}x_i
\]

The new coefficients are non-negative and sum to 1, so by the induction hypothesis \(u\in C\). Then:

\[
\sum_{i=1}^{k}\lambda_i x_i
=(1-\lambda_k)u+\lambda_kx_k
\]

is a convex combination of two points in \(C\), and thus belongs to \(C\).

This property explains why a convex set contains every finite convex combination of its points.

## 8. Definition of a convex function

Let \(C\subseteq\mathbb{R}^n\) be a convex set. A function \(f:C\to\mathbb{R}\) is called a **convex function** if for all \(x,y\in C\) and \(\lambda\in[0,1]\):

\[
\boxed{
f(\lambda x+(1-\lambda)y)
\le
\lambda f(x)+(1-\lambda)f(y)
}
\]

The left-hand side is the function value at a point between \(x\) and \(y\). The right-hand side is the linearly interpolated value between the two endpoints.

A convex function has a graph lying below or coinciding with the chord connecting two points on the graph.

### Interpretation

If we mix two inputs in proportions \(\lambda\) and \(1-\lambda\), the function value at the mixed input does not exceed the weighted average of the two original values.

The definition requires the domain \(C\) to be convex so that the point \(\lambda x+(1-\lambda)y\) always lies in the domain.

## 9. Examples of convex and non-convex functions

### Quadratic squaring function

The function:

\[
f(x)=x^2
\]

is convex on \(\mathbb{R}\), because:

\[
f''(x)=2\ge0
\]

It can be checked directly:

\[
(\lambda x+(1-\lambda)y)^2
\le \lambda x^2+(1-\lambda)y^2
\]

### Linear and affine functions

An affine function:

\[
f(x)=a^Tx+b
\]

is both convex and concave, because the inequality in the definition always holds with equality:

\[
f(\lambda x+(1-\lambda)y)
=\lambda f(x)+(1-\lambda)f(y)
\]

### Absolute value function

The function:

\[
f(x)=|x|
\]

is convex on \(\mathbb{R}\), by the triangle inequality:

\[
|\lambda x+(1-\lambda)y|
\le\lambda|x|+(1-\lambda)|y|
\]

### Norm function

For any norm \(\|\cdot\|\), the function \(f(x)=\|x\|\) is a convex function:

\[
\|\lambda x+(1-\lambda)y\|
\le\lambda\|x\|+(1-\lambda)\|y\|
\]

### Exponential function

The function \(f(x)=e^x\) is convex on \(\mathbb{R}\), because:

\[
f''(x)=e^x>0
\]

### Non-convex examples

The function:

\[
f(x)=-x^2
\]

is a concave function, not convex on \(\mathbb{R}\), because \(f''(x)=-2<0\).

The function \(f(x)=x^3\) is not convex on all of \(\mathbb{R}\), because its second derivative \(6x\) changes sign. It is convex on \([0,\infty)\) and concave on \((-\infty,0]\).

## 10. Jensen's inequality

The definition of a convex function for two points extends to an inequality for finitely many points.

If \(f\) is convex on a convex set \(C\), \(x_1,\ldots,x_k\in C\), and:

\[
\lambda_i\ge0,\qquad \sum_{i=1}^{k}\lambda_i=1
\]

then:

\[
\boxed{
f\left(\sum_{i=1}^{k}\lambda_i x_i\right)
\le
\sum_{i=1}^{k}\lambda_i f(x_i)
}
\]

This is **Jensen's inequality**.

Meaning: the function value at the weighted average of the inputs is no greater than the weighted average of the function values.

### Example

With \(f(x)=x^2\), two points \(x_1=1,x_2=5\), and coefficients \(\lambda_1=\lambda_2=1/2\):

\[
f\left(\frac{1+5}{2}\right)=f(3)=9
\]

Whereas:

\[
\frac12f(1)+\frac12f(5)
=\frac12(1)+\frac12(25)=13
\]

We have \(9\le13\), in agreement with Jensen's inequality.

### Application in probability

If \(X\) is a random variable and the expectations exist, the expectation form of Jensen's inequality is:

\[
\boxed{f(E[X])\le E[f(X)]}
\]

under appropriate conditions so that both sides are defined and \(f\) is convex on a domain containing the values of \(X\).

This inequality appears in probability, statistics, machine learning, and the analysis of randomized algorithms.

## 11. Single-variable convex functions and the second derivative

For a twice-differentiable function \(f\) on a convex interval \(I\), we have the criterion:

\[
\boxed{f''(x)\ge0\ \forall x\in I
\quad\Longrightarrow\quad f\text{ is convex on }I}
\]

Conversely, if \(f\) is convex and twice differentiable on an open interval, then \(f''(x)\ge0\).

Therefore, for a sufficiently smooth single-variable function, the sign of the second derivative is a tool for testing convexity.

### Example

Consider:

\[
f(x)=x^4-2x^2+3
\]

We have:

\[
f'(x)=4x^3-4x
\]

\[
f''(x)=12x^2-4
\]

The second derivative is negative when \(|x|<1/\sqrt3\) and positive when \(|x|>1/\sqrt3\). Thus the function is not convex on all of \(\mathbb{R}\), but it is convex on intervals outside the central region, such as \([1/\sqrt3,\infty)\).

## 12. First-order criterion

If \(f\) is differentiable on a convex set \(C\), then \(f\) is convex if and only if:

\[
\boxed{
f(y)\ge f(x)+\nabla f(x)^T(y-x)
}
\]

for all \(x,y\in C\), in cases where the domain and differentiability satisfy the standard conditions of the theorem.

The right-hand side is the value of the tangent plane at \(x\), evaluated at \(y\). The inequality states that the graph of a convex function always lies above all of its tangent planes.

### Single-variable case

For a differentiable single-variable function:

\[
f(y)\ge f(x)+f'(x)(y-x)
\]

For example, \(f(x)=x^2\). We have:

\[
y^2\ge x^2+2x(y-x)
\]

Difference between the two sides:

\[
y^2-x^2-2x(y-x)=(y-x)^2\ge0
\]

so the inequality holds.

### Why is the condition sufficient?

If the tangent inequality holds for all \(x,y\), we can apply it at the point \(z=\lambda x+(1-\lambda)y\), and then combine the two inequalities corresponding to \(x\) and \(y\) to obtain the definition of a convex function. This connects tangent geometry with the chord definition.

## 13. The Hessian and the multivariable second-order criterion

For a twice-differentiable function \(f:\mathbb{R}^n\to\mathbb{R}\), the **Hessian matrix** is the matrix of second-order partial derivatives:

\[
\boxed{
\nabla^2 f(x)=
\begin{bmatrix}
\frac{\partial^2f}{\partial x_1^2}&
\frac{\partial^2f}{\partial x_1\partial x_2}&
\cdots\\
\frac{\partial^2f}{\partial x_2\partial x_1}&
\frac{\partial^2f}{\partial x_2^2}&
\cdots\\
\vdots&\vdots&\ddots
\end{bmatrix}
}
\]

If the second-order partial derivatives are continuous, the Hessian is symmetric.

When \(C\) is an open convex set and \(f\) is of class \(C^2\) on \(C\), we have the criterion:

\[
\boxed{
f\text{ is convex on }C
\iff
\nabla^2 f(x)\succeq0
\quad\forall x\in C
}
\]

The notation \(\succeq0\) means the matrix is positive semidefinite:

\[
v^T\nabla^2 f(x)v\ge0
\quad\text{for all }v
\]

If the Hessian is positive definite at every point on an open convex set, the function is strictly convex on that set. This is a sufficient condition; strict convexity does not require the Hessian to be positive definite at every point.

### Quadratic function example

Consider:

\[
f(x)=\frac12x^TQx+b^Tx+c
\]

with \(Q\) symmetric. We have:

\[
\nabla f(x)=Qx+b
\]

and:

\[
\nabla^2 f(x)=Q
\]

Because the Hessian does not depend on \(x\):

- If \(Q\succeq0\), \(f\) is convex.
- If \(Q\succ0\), \(f\) is strictly convex and has positive curvature in every direction.
- If \(Q\) has both positive and negative eigenvalues, \(f\) is not convex on the whole space.

## 14. Example of checking the Hessian

Consider the function:

\[
f(x,y)=x^2+2xy+3y^2
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+2y\\
2x+6y
\end{bmatrix}
\]

Hessian:

\[
H=
\begin{bmatrix}
2&2\\
2&6
\end{bmatrix}
\]

Check the determinants of the principal minors:

\[
2>0,\qquad
\det(H)=12-4=8>0
\]

Since \(H\) is positive definite, the function is strictly convex on \(\mathbb{R}^2\).

Conversely, consider:

\[
g(x,y)=x^2-y^2
\]

Hessian:

\[
\nabla^2g=
\begin{bmatrix}
2&0\\
0&-2
\end{bmatrix}
\]

This matrix has one positive eigenvalue and one negative eigenvalue, so it is indefinite. The function is not convex on \(\mathbb{R}^2\).

## 15. Sublevel sets and epigraph

For a function \(f:C\to\mathbb{R}\), the sublevel set at threshold \(\alpha\) is:

\[
S_\alpha=\{x\in C:f(x)\le\alpha\}
\]

If \(f\) is convex on a convex set \(C\), then every sublevel set \(S_\alpha\) is convex.

Indeed, take \(x,y\in S_\alpha\). For \(\lambda\in[0,1]\), convexity gives:

\[
\begin{aligned}
f(\lambda x+(1-\lambda)y)
&\le\lambda f(x)+(1-\lambda)f(y)\\
&\le\lambda\alpha+(1-\lambda)\alpha\\
&=\alpha
\end{aligned}
\]

Hence the convex combination belongs to \(S_\alpha\).

### Epigraph

The **epigraph** of a function \(f\) is the set:

\[
\boxed{
\operatorname{epi}(f)=
\{(x,t):x\in C,\ f(x)\le t\}
}
\]

A function \(f\) is convex if and only if its epigraph is a convex set, with a convex domain \(C\).

This property turns a question about the shape of a function's graph into a question about the convexity of a set in a space with one additional dimension.

## 16. Strictly convex functions

A function \(f\) is called **strictly convex** on a convex set \(C\) if for all \(x\ne y\) and all \(\lambda\in(0,1)\):

\[
\boxed{
f(\lambda x+(1-\lambda)y)
<
\lambda f(x)+(1-\lambda)f(y)
}
\]

The difference from ordinary convexity is that the inequality sign must be strict when the two points are distinct and the coefficient lies in the interior of the interval.

Examples:

- \(f(x)=x^2\) is strictly convex on \(\mathbb{R}\).
- \(f(x)=|x|\) is convex but not strictly convex, because on the interval \([0,\infty)\) the function is linear.
- An affine function is both convex and concave, but not strictly convex on a domain with more than one point.

If a strictly convex function attains a minimum on a convex set, that minimum point is unique.

## 17. Strongly convex functions

A differentiable function \(f\) is called **strongly convex** with constant \(\mu>0\) on a convex set \(C\) if:

\[
\boxed{
f(y)\ge f(x)+\nabla f(x)^T(y-x)
+\frac{\mu}{2}\|y-x\|_2^2
}
\]

for all \(x,y\in C\).

The squared-distance term adds a minimum amount of curvature. Strong convexity implies strict convexity and ordinary convexity.

If \(f\) is of class \(C^2\) on an open convex set, the equivalent condition is:

\[
\nabla^2 f(x)\succeq\mu I
\]

for all \(x\in C\).

Example:

\[
f(x)=\frac12x^TQx
\]

is strongly convex if \(Q\succeq\mu I\) with \(\mu>0\). The strong convexity constant can be chosen equal to the smallest eigenvalue of \(Q\), if that eigenvalue is positive.

Strong convexity often helps prove uniqueness of the optimal solution and bound the convergence rate of optimization algorithms.

## 18. Why is convex optimization important?

An optimization problem has the form:

\[
\min_{x\in C} f(x)
\]

where \(C\) is the feasible region and \(f\) is the objective function.

If \(C\) is convex and \(f\) is convex on \(C\), the problem is a convex optimization problem. This structure yields an important result:

**Every local minimum is a global minimum.**

If \(x^*\) is a local minimum of a convex function on a convex set, but not a global minimum, there will exist \(y\in C\) with \(f(y)<f(x^*)\). On the segment connecting \(x^*\) and \(y\), points sufficiently close to \(x^*\) have the form:

\[
z_\lambda=(1-\lambda)x^*+\lambda y
\]

with small \(\lambda>0\). By convexity:

\[
f(z_\lambda)
\le(1-\lambda)f(x^*)+\lambda f(y)
<f(x^*)
\]

This contradicts the local minimality of \(x^*\). Thus \(x^*\) must be a global minimum.

If \(f\) is strictly convex on \(C\), the global minimum, if it exists, is unique.

Note: convexity does not automatically guarantee that an optimal solution exists. For example, the function \(f(x)=e^x\) is convex on \(\mathbb{R}\), but does not attain a minimum on \(\mathbb{R}\); the infimum of 0 is only approached as \(x\to-\infty\). Compactness of the domain and continuity are a commonly used sufficient condition to guarantee existence of a solution.

## 19. Convex feasible regions in linear programming

A linear programming problem has the form:

\[
\min_x c^Tx
\]

with constraints:

\[
Ax\le b,\qquad Ex=d
\]

The feasible region is the intersection of half-spaces and affine sets, and is therefore convex.

The objective function \(c^Tx\) is affine, hence both convex and concave. Therefore this is a convex optimization problem.

### Example

Consider:

\[
\min_{x,y} 2x+y
\]

with:

\[
x\ge0,\quad y\ge0,\quad x+y\ge3
\]

The feasible region is the intersection of three closed half-planes and is thus convex. The objective function is linear. We can find the optimal point on the boundary of the region, specifically at a point where \(x+y=3\) and the cost is minimized.

Under the constraints above, \(2x+y=2x+(3-x)=3+x\) when \(0\le x\le3\), so the minimum value is attained at \(x=0,y=3\), equal to 3.

This example illustrates that the convex structure of the feasible region and the objective function allows analyzing the problem geometrically and algebraically.

## 20. Convex constraints and convex functions

A convex optimization problem is often written as:

\[
\begin{aligned}
\min_x\quad &f_0(x)\\
\text{subject to}\quad
&f_i(x)\le0,\quad i=1,\ldots,m\\
&Ax=b
\end{aligned}
\]

Where:

- \(f_0\) is a convex function.
- Each \(f_i\) is a convex function.
- \(Ax=b\) is an affine constraint.

The feasible region is the intersection of the sublevel sets \(\{x:f_i(x)\le0\}\) and the affine set \(\{x:Ax=b\}\), so it is a convex set.

Not every way of writing a nonlinear constraint produces a convex region. One must check the solution set of the constraint, not just look at a formula that appears simple.

## 21. Examples of convex functions in computer science

### Squared error

The squared loss function:

\[
L(w)=\frac12\|Xw-y\|_2^2
\]

is a convex function of the parameter vector \(w\). Hessian:

\[
\nabla^2L(w)=X^TX
\]

For any vector \(v\):

\[
v^TX^TXv=\|Xv\|_2^2\ge0
\]

so the Hessian is positive semidefinite. If \(X\) has full column rank, \(X^TX\) is positive definite and the function is strictly convex.

### Squared regularization

Adding the term:

\[
\frac{\lambda}{2}\|w\|_2^2,\qquad\lambda>0
\]

turns the Hessian into:

\[
X^TX+\lambda I\succ0
\]

Consequently, the objective function becomes strongly convex and has a unique optimal solution when the domain is nonempty, closed, and the appropriate existence conditions hold.

### Hinge loss

The hinge function for binary classification:

\[
\ell(w;x,y)=\max(0,1-yw^Tx)
\]

is a convex function of \(w\), because it is the maximum of two affine functions \(0\) and \(1-yw^Tx\). The function is not differentiable at the point where the two branches are equal, yet it is still convex.

This shows that a convex function does not necessarily have to be differentiable at every point.

## 22. Convexity and concavity

A function \(f\) is called **concave** if \(-f\) is a convex function. Equivalently:

\[
f(\lambda x+(1-\lambda)y)
\ge\lambda f(x)+(1-\lambda)f(y)
\]

If \(f\) is convex, then \(-f\) is concave, and vice versa.

A problem of maximizing a concave function over a convex set has a structure corresponding to a problem of minimizing a convex function:

\[
\max_{x\in C} f(x)
\quad\Longleftrightarrow\quad
\min_{x\in C} -f(x)
\]

Convexity and concavity help choose how to formulate a problem so that optimization guarantees apply.

## 23. Testing convexity: a practical procedure

When needing to determine whether a set or function is convex, one can follow these steps:

1. **Identify the domain:** state clearly the set under consideration and the space containing it.
2. **Test set convexity:** take two arbitrary points and examine the combination \(\lambda x+(1-\lambda)y\).
3. **For sets described by inequalities:** check whether they are half-spaces, sublevel sets of a convex function, or intersections of convex sets.
4. **For twice-differentiable single-variable functions:** compute \(f''\) and check its sign on the entire domain.
5. **For twice-differentiable multivariable functions:** compute the Hessian and check positive semidefiniteness at every point.
6. **For once-differentiable functions:** try the first-order tangent inequality.
7. **For non-differentiable functions:** use the definition directly, Jensen's inequality, or convexity-preserving constructions.
8. **If wanting to refute convexity:** find two points and a coefficient \(\lambda\in[0,1]\) that violate the inequality.
9. **When formulating an optimization problem:** check both the objective function and the feasible region.
10. **Distinguish convexity from solution existence:** a convex problem may fail to attain a minimum if the domain or function does not satisfy existence conditions.

## 24. Common mistakes

- **Checking only the two endpoints:** a convex set must contain the entire segment connecting any two points.
- **Using negative coefficients in a convex combination:** coefficients must be non-negative and sum to 1.
- **Assuming only bounded sets are convex:** convexity does not require boundedness.
- **Assuming the union of convex sets is always convex:** intersection preserves convexity, whereas union does not in general.
- **Assuming a convex function must have a derivative:** the absolute value and hinge functions are examples that are convex but not differentiable at every point.
- **Checking the Hessian at a single point:** to prove a function is convex on a domain, one must check that the Hessian is positive semidefinite over the entire domain under the applicable hypotheses.
- **Confusing a positive semidefinite Hessian with positive definite:** positive semidefiniteness suffices for convexity; positive definiteness is a stronger condition.
- **Assuming \(f''(x)\ge0\) at a few points is enough:** it must hold over the entire interval under consideration.
- **Confusing strict convexity with strong convexity:** strong convexity has a quantitative positive curvature lower bound; strict convexity does not necessarily have a global positive strong constant.
- **Assuming a convex problem always has a solution:** convexity guarantees the local/global minimum structure, but a minimum might not be attained.
- **Assuming every stationary point is an optimal solution when the function is non-convex:** the strong conclusion about global minima relies on the convexity of the problem.
- **Ignoring the domain:** a convex function must be considered on a convex domain; a function's formula cannot be separated from its domain.

## 25. Self-check exercises

**Exercise 1.** Define a convex set.

A set \(C\) is convex if for all \(x,y\in C\) and \(\lambda\in[0,1]\), the point \(\lambda x+(1-\lambda)y\) also belongs to \(C\).

**Exercise 2.** Which coefficients form a convex combination?

The coefficients must be non-negative and sum to 1.

**Exercise 3.** What is the convex hull of two distinct points?

It is the closed line segment connecting the two points.

**Exercise 4.** Is the intersection of two convex sets convex?

Yes. The segment connecting two points in the intersection will lie in each component set, and therefore lies in the intersection.

**Exercise 5.** State the definition of a convex function.

\[
f(\lambda x+(1-\lambda)y)
\le\lambda f(x)+(1-\lambda)f(y)
\]

for \(x,y\) in a convex domain and \(\lambda\in[0,1]\).

**Exercise 6.** If \(f''(x)\ge0\) on an interval, what can we conclude when \(f\) is twice differentiable?

The function \(f\) is convex on that interval.

**Exercise 7.** For a \(C^2\) multivariable function, what Hessian condition guarantees convexity?

The Hessian must be positive semidefinite at every point in the convex domain under consideration.

**Exercise 8.** Why is every local minimum of a convex function on a convex domain a global minimum?

If there were another point giving a smaller value, the segment connecting the two points would lie in the domain, and convexity would produce points near the local minimum with lower values, yielding a contradiction.

**Exercise 9.** What consequence does a strictly convex function have for a minimum solution?

If a global minimum exists on a convex domain, it is unique.

**Exercise 10.** What condition must the matrix \(Q\) in the quadratic function \(f(x)=\frac12x^TQx+b^Tx+c\) satisfy for the function to be convex?

One can take \(Q\) symmetric and positive semidefinite. When \(Q\) is positive definite, the function is strictly convex.

A convex set is a region containing every segment connecting two of its points; convex combinations produce points lying between multiple points; the convex hull is the smallest convex set containing a given set. Convex functions satisfy Jensen's inequality and can be identified by derivative or Hessian conditions when sufficiently smooth. When both the objective function and the feasible region are convex, every local minimum is a global minimum; strict convexity further guarantees a unique optimal solution if one exists. This is why convex concepts play a central role in optimization, machine learning, and algorithm analysis.