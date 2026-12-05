# Why convexity guarantees global optimality

## 1. Why is convexity important in optimization?

An optimization problem typically requires finding an input that makes a quantity as small or as large as possible. For example, we might want to reduce processing time, reduce resource cost, reduce prediction error, or choose parameters to maximize efficiency. With many input variables, the objective function can have a complex shape and many extrema.

A major difficulty is distinguishing a **local minimum** from a **global minimum**. An algorithm might find a point better than its neighboring points while still missing a point with a lower objective value elsewhere.

Convexity provides a geometric structure that resolves this difficulty. When the objective function is convex on a convex feasible region, every local minimum is a global minimum. If the function is also strictly convex, the global optimal solution, if it exists, is unique. This is why convex problems are usually easier to analyze and come with clearer mathematical guarantees.

## 2. Convex sets and feasible regions

### 2.1. Definition of a convex set

A set \(C\subseteq\mathbb R^n\) is called a **convex set** if for any two points \(\mathbf x,\mathbf y\in C\), the entire line segment connecting those two points also lies in \(C\):

\[
\boxed{
(1-t)\mathbf x+t\mathbf y\in C
\quad\text{for all }t\in[0,1].
}
\]

When \(t=0\), we obtain \(\mathbf x\); when \(t=1\), we obtain \(\mathbf y\); intermediate values produce points lying on the segment connecting the two points.

Geometric interpretation: if you choose any two points in the set, you can move straight from one point to the other without leaving the set.

### 2.2. Examples of convex sets

The following sets are convex:

- A line or a plane.
- An interval on the number line, including open intervals, closed intervals, or half-open intervals.
- A solid disk, solid sphere, or solid ellipsoid.
- A half-space defined by a linear inequality.
- The intersection of a collection of convex sets.

For example, the set

\[
C=\{(x,y)\in\mathbb R^2:x\ge0,\ y\ge0,\ x+y\le1\}
\]

is a solid triangle. It is convex because it is the intersection of three convex half-planes.

### 2.3. Examples of non-convex sets

An annulus in the plane is not convex: one can pick two points on opposite sides of the annulus such that the segment connecting them passes through the empty region in the middle, outside the set.

Similarly, the union of two disjoint regions is generally not convex. Simply finding one pair of points in the set for which at least one point on the connecting segment does not belong to the set is enough to conclude the set is not convex.

### 2.4. Feasible region

In a constrained optimization problem, the **feasible set** is the set of all inputs satisfying all constraints:

\[
C=\{\mathbf x:g_i(\mathbf x)\le0,\ i=1,\ldots,m;
\ h_j(\mathbf x)=0,\ j=1,\ldots,p\}.
\]

The feasible region is convex when the constraints define a convex set. Several commonly used rules:

- Linear or affine constraints produce half-spaces or hyperplanes, which are convex sets.
- A sublevel set \(\{\mathbf x:g(\mathbf x)\le c\}\) of a convex function \(g\) is a convex set.
- The intersection of convex sets remains a convex set.
- An affine equality constraint \(A\mathbf x=\mathbf b\) defines a convex set.

Not every nonlinear constraint produces a convex region. For instance, the condition \(x^2+y^2\ge1\) describes the exterior of a solid disk, which is not a convex set.

## 3. Convex functions

### 3.1. Line-segment definition

Let \(C\subseteq\mathbb R^n\) be a convex set. A function \(f:C\rightarrow\mathbb R\) is called a **convex function** if for all \(\mathbf x,\mathbf y\in C\) and \(t\in[0,1]\):

\[
\boxed{
f((1-t)\mathbf x+t\mathbf y)
\le(1-t)f(\mathbf x)+tf(\mathbf y).
}
\]

The function value at a point between two inputs does not exceed the linear interpolation between the two endpoint values.

Geometrically, the line segment connecting two points on the graph lies above or coincides with the graph of the function. In one variable, the graph curves upward like a bowl, though it need not curve upward strictly everywhere.

### 3.2. Strictly convex functions

A function \(f\) is called **strictly convex** if for all \(\mathbf x\ne\mathbf y\) and \(t\in(0,1)\):

\[
\boxed{
f((1-t)\mathbf x+t\mathbf y)
<(1-t)f(\mathbf x)+tf(\mathbf y).
}
\]

The strict inequality means the graph lies strictly below the chord connecting any two distinct points. Strict convexity rules out flat segments on the graph, though it does not require the curvature to have a uniform positive lower bound.

### 3.3. Examples of convex functions

The function

\[
f(x)=x^2
\]

is convex on \(\mathbb R\), because \(f''(x)=2\ge0\). It is also strictly convex because \(f''(x)>0\).

The function

\[
g(x,y)=x^2+y^2
\]

is strictly convex on \(\mathbb R^2\). This function has a single lowest point at \((0,0)\).

An affine function

\[
h(\mathbf x)=\mathbf a^T\mathbf x+b
\]

is both convex and concave, because the defining inequality always holds with equality.

### 3.4. Examples of non-convex functions

The function

\[
f(x)=-x^2
\]

is a strictly concave function, not a convex function on \(\mathbb R\). For instance, taking the two points \(-1\) and \(1\), the value at the midpoint is \(f(0)=0\), whereas the average of the two endpoint values equals \(-1\). The convex function inequality is not satisfied.

A function can be convex on one domain but not convex on another. Therefore, when calling a function convex, one must specify the domain under consideration.

## 4. Recognizing convexity via derivatives

The line-segment definition applies even when the function is not differentiable. If the function is sufficiently smooth, derivatives provide more convenient criteria.

### 4.1. Single-variable functions

Let \(f\) be differentiable on a convex interval. If the derivative \(f'\) is non-decreasing, then \(f\) is convex. If \(f\) is twice differentiable, the equivalent condition is

\[
\boxed{f''(x)\ge0}
\]

on that interval.

If \(f''(x)>0\) at every point in the interval, then \(f\) is strictly convex. This is a commonly used sufficient condition; it is not a necessary condition in all cases.

Example:

\[
f(x)=x^4,\qquad f''(x)=12x^2\ge0.
\]

The function \(x^4\) is strictly convex on \(\mathbb R\), even though \(f''(0)=0\). Thus, one cannot conclude that a function is not strictly convex merely because the second derivative equals 0 at a few points.

### 4.2. Gradient and the tangent inequality

If \(f\) is differentiable on an open convex set, then for all \(\mathbf x,\mathbf y\) in the domain:

\[
\boxed{
f(\mathbf y)\ge
f(\mathbf x)+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x).
}
\]

The right-hand side is the linear approximation of the function at \(\mathbf x\). For a convex function, the graph always lies above or coincides with the tangent plane at the point under consideration.

This is a useful criterion for proving convexity and for deriving optimality conditions.

### 4.3. The Hessian matrix

For a twice-differentiable function \(f:\mathbb R^n\rightarrow\mathbb R\), the Hessian matrix is the matrix of second-order partial derivatives:

\[
\nabla^2 f(\mathbf x)=
\begin{bmatrix}
\frac{\partial^2 f}{\partial x_1^2}
&\cdots&
\frac{\partial^2 f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2 f}{\partial x_n\partial x_1}
&\cdots&
\frac{\partial^2 f}{\partial x_n^2}
\end{bmatrix}.
\]

If the Hessian is positive semidefinite at every point of an open convex domain, that is,

\[
\boxed{
\mathbf v^T\nabla^2f(\mathbf x)\mathbf v\ge0
\quad\text{for all }\mathbf v,
}
\]

then \(f\) is convex on that domain.

If the Hessian is positive definite at every point, the function is strictly convex. Again, this is a sufficient condition; a strictly convex function can have a degenerate Hessian at some points.

### 4.4. Example of checking via the Hessian

Consider

\[
f(x,y)=x^2+3xy+3y^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+3y\\
3x+6y
\end{bmatrix}.
\]

Hessian:

\[
H=
\begin{bmatrix}
2&3\\
3&6
\end{bmatrix}.
\]

The leading principal minors are \(2>0\) and

\[
\det(H)=2\cdot6-3\cdot3=3>0.
\]

Since the Hessian is symmetric positive definite, \(f\) is strictly convex. The function has a unique stationary point when:

\[
\begin{cases}
2x+3y=0,\\
3x+6y=0,
\end{cases}
\]

that is, \((x,y)=(0,0)\). This point is the unique global minimum.

## 5. Local minima and global minima

### 5.1. Local minimum

A feasible point \(\mathbf x^*\) is a **local minimum** of \(f\) on a domain \(C\) if there exists a radius \(\varepsilon>0\) such that

\[
f(\mathbf x^*)\le f(\mathbf x)
\]

for all \(\mathbf x\in C\) satisfying \(\|\mathbf x-\mathbf x^*\|<\varepsilon\).

We only compare \(\mathbf x^*\) against feasible points sufficiently close to it.

### 5.2. Global minimum

A feasible point \(\mathbf x^*\) is a **global minimum** if

\[
\boxed{
f(\mathbf x^*)\le f(\mathbf x)
\quad\text{for all }\mathbf x\in C.
}
\]

This point has the smallest function value over the entire feasible region.

Every global minimum is a local minimum, but the converse does not hold in general optimization problems.

### 5.3. Key theorem: a local minimum of a convex function is global

**Theorem.** If \(C\) is a convex set and \(f:C\rightarrow\mathbb R\) is a convex function, then every local minimum of \(f\) on \(C\) is a global minimum.

**Explanation of the proof idea.** Suppose \(\mathbf x^*\) is a local minimum but not a global minimum. Then there exists a feasible point \(\mathbf y\in C\) such that

\[
f(\mathbf y)<f(\mathbf x^*).
\]

Because \(C\) is convex, every point on the segment connecting \(\mathbf x^*\) and \(\mathbf y\) is feasible:

\[
\mathbf x_t=(1-t)\mathbf x^*+t\mathbf y,\qquad 0\le t\le1.
\]

By convexity:

\[
\begin{aligned}
f(\mathbf x_t)
&\le(1-t)f(\mathbf x^*)+tf(\mathbf y)\\
&<f(\mathbf x^*)\qquad(0<t\le1).
\end{aligned}
\]

When \(t\) is sufficiently small and positive, \(\mathbf x_t\) lies close to \(\mathbf x^*\), yet has a smaller function value. This contradicts the assumption that \(\mathbf x^*\) is a local minimum. Hence \(\mathbf x^*\) must be a global minimum.

This theorem is the core significance of convexity in optimization: there is no need to compare a candidate point with distant points in the domain once convex structure and local optimality have been established.

### 5.4. Role of a convex feasible region

The theorem requires both conditions: a convex objective function and a convex feasible region. If the feasible region is not convex, a point can be a local minimum relative to the domain without being a global minimum, even if the objective function is convex.

For example, \(f(x)=x^2\) is convex on \(\mathbb R\), yet consider the discrete feasible region \(C=\{-2,1\}\). Each point is a local minimum relative to \(C\), because one can choose a neighborhood that does not contain the other feasible point. However, \(f(-2)=4\), whereas \(f(1)=1\), so \(-2\) is not a global minimum.

## 6. Derivative conditions at an optimal solution

### 6.1. Unconstrained problems

Consider the problem

\[
\min_{\mathbf x\in\mathbb R^n}f(\mathbf x),
\]

with \(f\) differentiable and convex. If \(\mathbf x^*\) satisfies

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0,}
\]

then \(\mathbf x^*\) is a global minimum.

Indeed, applying the tangent inequality for convex functions:

\[
f(\mathbf y)\ge f(\mathbf x^*)
+\nabla f(\mathbf x^*)^T(\mathbf y-\mathbf x^*)
=f(\mathbf x^*)
\]

for all \(\mathbf y\) in the domain. Thus no point has a smaller function value.

If \(f\) is strictly convex, this stationary point is the unique global minimum.

### 6.2. Constrained problems

Consider

\[
\min_{\mathbf x\in C}f(\mathbf x),
\]

where \(C\) is a convex set and \(f\) is differentiable and convex. The first-order optimality condition at \(\mathbf x^*\in C\) is

\[
\boxed{
\nabla f(\mathbf x^*)^T(\mathbf y-\mathbf x^*)\ge0
\quad\text{for all }\mathbf y\in C.
}
\]

This condition states that every feasible displacement direction from \(\mathbf x^*\) produces no instantaneous decrease in the objective function. For a convex function, this condition is sufficient for \(\mathbf x^*\) to be a global minimum.

If the solution lies in the interior of a feasible region that has interior points in \(\mathbb R^n\), one can move in both directions along every direction, so the condition reduces to a zero gradient. On the boundary, the gradient need not equal 0.

### 6.3. Example of an optimal solution on the boundary

Consider the problem:

\[
\min_{x,y}\quad f(x,y)=x^2+y^2
\]

subject to:

\[
x+y\ge2.
\]

The objective function is strictly convex because its Hessian is \(2I\). The feasible region is a convex half-plane.

From the inequality:

\[
x^2+y^2\ge\frac{(x+y)^2}{2}\ge2,
\]

every feasible point has an objective value of at least 2. Equality holds at \((x,y)=(1,1)\), so this is the unique global optimal solution.

The gradient at the solution is

\[
\nabla f(1,1)=(2,2)\ne(0,0).
\]

The solution is still optimal because it lies on the constraint boundary; one cannot move in a direction that decreases the function while remaining feasible.

## 7. Strict convexity and uniqueness of solutions

### 7.1. A strictly convex function has at most one minimum

Suppose \(C\) is convex and \(f\) is strictly convex on \(C\). If there exist two distinct global optimal points \(\mathbf x^*\ne\mathbf y^*\) having the same minimum value \(m\), then their midpoint belongs to \(C\). By strict convexity:

\[
\begin{aligned}
f\left(\frac{\mathbf x^*+\mathbf y^*}{2}\right)
&<\frac12f(\mathbf x^*)+\frac12f(\mathbf y^*)\\
&=\frac12m+\frac12m=m.
\end{aligned}
\]

This contradicts \(m\) being the minimum value. Therefore, if an optimal solution exists, it is unique.

Strict convexity guarantees **at most one** optimal solution; it does not by itself guarantee that a solution exists.

### 7.2. Convex but not strictly convex functions

Consider

\[
f(x,y)=x^2.
\]

The Hessian is

\[
\nabla^2f=
\begin{bmatrix}2&0\\0&0\end{bmatrix},
\]

which is positive semidefinite but not positive definite. The function is convex, yet every point of the form \((0,y)\) is a global minimum with value 0. The solution is not unique.

This example shows that convexity suffices to make local minima global, but a stronger condition is needed to guarantee uniqueness.

### 7.3. Strong convexity

A function is called **strongly convex** with parameter \(\mu>0\) if

\[
\boxed{
f(\mathbf y)\ge f(\mathbf x)
+\nabla f(\mathbf x)^T(\mathbf y-\mathbf x)
+\frac{\mu}{2}\|\mathbf y-\mathbf x\|_2^2
}
\]

for all \(\mathbf x,\mathbf y\) in the appropriate domain.

Strong convexity is stronger than strict convexity: it requires the curvature to have a uniform positive lower bound. If the function is twice differentiable, the condition

\[
\nabla^2f(\mathbf x)\succeq\mu I
\]

on the domain is a sufficient criterion for strong convexity.

Strong convexity guarantees a unique optimal solution if a solution exists, and shows that the function value grows at least quadratically with distance when moving away from the solution. This property is useful in analyzing the convergence rate of algorithms.

## 8. Convexity does not automatically guarantee existence of a solution

Convexity describes the structure of solutions, but is not enough to conclude that a problem has an optimal solution.

Example:

\[
\min_{x\in\mathbb R}e^x.
\]

The function \(e^x\) is convex and always positive, yet as \(x\to-\infty\), its value approaches 0 without reaching 0 at any finite \(x\). The problem has a lower bound of 0 but no minimum solution.

A familiar sufficient condition to guarantee existence of a solution is Weierstrass's theorem:

> If the feasible region is nonempty and compact, and the objective function is continuous on that region, then the function attains its minimum and maximum values on the region.

In finite-dimensional Euclidean space, compact is equivalent to closed and bounded.

Another commonly used condition is a continuous, strongly convex function on a closed, convex, and nonempty feasible region. Strong convexity forces the function to grow unboundedly as the norm of the input grows unboundedly, so a minimum solution exists and is unique.

When analyzing a problem, three questions must be answered separately:

1. Does an optimal solution exist?
2. If it exists, is the solution global?
3. Is the solution unique?

Convexity, strict convexity, and compactness or unbounded-growth conditions address different questions.

## 9. Examples of convex optimization problems

### 9.1. Minimizing a quadratic function

Consider

\[
f(x,y)=3x^2+2y^2-6x+8y+5.
\]

Hessian:

\[
\nabla^2f=
\begin{bmatrix}
6&0\\
0&4
\end{bmatrix}\succ0.
\]

Hence \(f\) is strictly convex. Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
6x-6\\
4y+8
\end{bmatrix}.
\]

Solving the zero-gradient system:

\[
6x-6=0,\qquad4y+8=0,
\]

yields \((x^*,y^*)=(1,-2)\). Because the function is strictly convex, this is the unique global minimum.

Value at the solution:

\[
f(1,-2)=3+8-6-16+5=-6.
\]

### 9.2. Optimization with a linear constraint

Consider

\[
\min_{x,y}\quad (x-2)^2+(y-1)^2
\]

with

\[
x+y\le2.
\]

The objective function is strictly convex; the feasible region is a convex half-plane. The unconstrained point \((2,1)\) is infeasible because \(2+1>2\). The feasible point closest to it in Euclidean distance lies on the boundary line \(x+y=2\); we determine that point by minimizing the function along the boundary line.

We can check by substituting \(y=2-x\) on the boundary:

\[
\begin{aligned}
f(x,2-x)
&=(x-2)^2+(1-x)^2\\
&=2x^2-6x+5.
\end{aligned}
\]

The derivative with respect to \(x\) is \(4x-6\), which equals 0 at \(x=3/2\). Thus the projection point is

\[
\boxed{(x^*,y^*)=(3/2,1/2).}
\]

Optimal value:

\[
f(3/2,1/2)=\frac14+\frac14=\frac12.
\]

This is the unique global solution because the objective function is strictly convex and the feasible region is convex.

## 10. Implications for optimization algorithms

### 10.1. Avoiding getting trapped at non-global local minima

For a non-convex function, an algorithm relying on local information may stop at a local minimum whose value is suboptimal. For a convex problem, every local minimum is global, eliminating this kind of trap.

This does not mean every algorithm automatically finds the solution quickly or encounters no numerical difficulties. An algorithm may still converge slowly, face ill-conditioning, choose an unsuitable step size, or have to handle complex constraints.

### 10.2. Convergence guarantees require additional assumptions

Convexity is the foundation for proving algorithm properties, yet convergence rates also depend on conditions such as:

- Whether the function is differentiable or non-differentiable.
- Whether the gradient is Lipschitz.
- Whether the function is strongly convex or only ordinarily convex.
- Whether the feasible region has constraints.
- Step-size rules, stopping criteria, and numerical precision.

For example, gradient descent with a sufficiently small step size has convergence guarantees for many classes of smooth convex functions. With a strongly convex function and a Lipschitz gradient, linear convergence in error can be achieved in standard settings. One should not infer a specific convergence rate merely from knowing that the function is convex.

### 10.3. Convexity in machine learning

Several machine learning problems have loss functions that are convex in the parameters, such as linear regression with squared error and logistic regression with standard loss functions. When the feasible parameter set is also convex, a local optimal solution is globally optimal.

However, deep neural network models in general have non-convex objective functions in the parameters. Therefore, the strong conclusions of convex optimization cannot be applied as-is to all deep learning models.

## 11. Procedure for analyzing an optimization problem

When given a problem, follow this sequence:

1. Identify the decision variables, objective function, and feasible region.
2. Check whether the feasible region is convex using the definition or the structure of the constraints.
3. Check whether the objective function is convex on that region; if the function is twice differentiable, check whether the Hessian is positive semidefinite.
4. Distinguish convexity from strict convexity or strong convexity to know what can be concluded about uniqueness.
5. Check solution existence conditions, such as a compact feasible region and continuous function, or an appropriate unbounded-growth condition.
6. Find candidate points using the gradient, constrained optimality conditions, or an appropriate method.
7. Use convexity theorems to confirm that the candidate is a global solution.
8. If the solution is not unique, describe the entire solution set instead of naming only one point.
9. State the model assumptions and the limitations of the conclusions clearly.

## 12. Common confusions

1. **Assuming every local minimum is global.** This is guaranteed only under appropriate structure, such as a convex function on a convex feasible region.
2. **Checking only the objective function while forgetting the feasible region.** A convex function on a non-convex region is not enough to apply the theorem that local minima are global.
3. **Equating convexity with strict convexity.** A convex function can have multiple optimal solutions; strict convexity guarantees at most one solution.
4. **Assuming strict convexity guarantees a solution exists.** It only guarantees uniqueness if a solution exists; existence conditions are also needed.
5. **Assuming the gradient must equal 0 at every constrained solution.** A solution may lie on the boundary with a nonzero gradient.
6. **Treating a positive definite Hessian as a necessary condition for strict convexity.** It is a sufficient condition in the twice-differentiable case, not a necessary condition.
7. **Inferring that an algorithm is certain to converge fast from convexity alone.** Speed also depends on smoothness, curvature, step size, and conditioning.

## 13. Self-check exercises

**Exercise 1.** Is the set \(C=\{(x,y):x\ge0,\ y\ge0,\ x+y\le1\}\) convex?

Yes. It is the intersection of three convex half-planes. The intersection of convex sets is a convex set.

**Exercise 2.** Is the function \(f(x)=x^2+4x+7\) convex? Find its minimum point.

We have \(f''(x)=2>0\), so the function is strictly convex. Solving \(f'(x)=2x+4=0\) gives \(x^*=-2\). This is the unique global minimum.

**Exercise 3.** Is the function \(g(x,y)=x^2\) strictly convex on \(\mathbb R^2\)? What is its set of minimum solutions?

The Hessian is

\[
\begin{bmatrix}2&0\\0&0\end{bmatrix},
\]

which is positive semidefinite but not positive definite. The function is not strictly convex on \(\mathbb R^2\). The minimum value equals 0 and is attained at every point \((0,y)\).

**Exercise 4.** Why is a local minimum of a convex function on a convex domain a global minimum?

If there were another feasible point with a smaller value, convexity of the domain would allow moving along the line segment toward that point. Convexity of the function would force points immediately near the local minimum on this segment to have smaller values, contradicting the definition of a local minimum.

**Exercise 5.** Find the minimum of \(f(x,y)=x^2+y^2\) subject to \(x+y\ge2\).

We have

\[
x^2+y^2\ge\frac{(x+y)^2}{2}\ge2.
\]

Equality holds at \(x=y=1\). Thus the unique global optimal solution is \((1,1)\), with value 2.

**Exercise 6.** Does strict convexity guarantee that the problem has a solution?

No. For example, \(\min_{x\in\mathbb R}e^x\) has a strictly convex function yet does not attain its minimum at any finite point. Strict convexity guarantees at most one solution if a solution exists.

**Exercise 7.** For \(f(x)=x^4\), the second derivative equals 0 at \(x=0\). Can we conclude the function is not strictly convex?

No. We have \(f''(x)=12x^2\ge0\), so the function is convex; moreover, \(x^4\) is strictly convex on \(\mathbb R\). A strictly positive Hessian everywhere is a sufficient condition, not a necessary condition.

**Exercise 8.** An objective function is convex, but the feasible region is not convex. Can we conclude every local minimum is global?

No. For example, \(f(x)=x^2\) on the region \(C=\{-2,1\}\). The point \(-2\) is a local minimum relative to the discrete region, but not a global minimum because \(f(1)<f(-2)\).

These exercises test the convexity of domains and functions, the role of the Hessian, distinguishing local and global minima, uniqueness conditions, and solution existence conditions.