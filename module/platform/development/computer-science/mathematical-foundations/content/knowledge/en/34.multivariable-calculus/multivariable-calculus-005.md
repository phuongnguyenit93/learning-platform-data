# Directional derivatives and unit-vector normalization

With a single-variable function, the derivative describes the rate of change as the input variable shifts along the number line. With a multivariable function, a point can be displaced in infinitely many different directions. Therefore, in addition to partial derivatives along each axis, we need a concept that describes the rate of change along a chosen direction: the **directional derivative**.

A direction vector tells us which way we are moving. The norm of a vector helps determine the step length and normalize the vector into a direction of unit length. When the function is differentiable, the gradient combines with the direction vector to compute the directional derivative. This relationship also reveals the direction of steepest ascent, the direction of steepest descent, and the sensitivity of the function to input perturbations bounded with respect to a norm.

## 1. Multivariable functions and displacement directions

Consider a function of two variables:

\[
f:\mathbb{R}^2\to\mathbb{R},\qquad f(x,y).
\]

At a point \(\mathbf{a}=(a_1,a_2)\), we can change the input along many directions. A vector:

\[
\mathbf{u}=(u_1,u_2)
\]

represents a displacement direction. The line passing through \(\mathbf{a}\) in the direction \(\mathbf{u}\) has the parameterization:

\[
\mathbf{x}(t)=\mathbf{a}+t\mathbf{u}.
\]

As \(t\) increases from 0, the point moves from \(\mathbf{a}\) in the direction of \(\mathbf{u}\). If \(t\) decreases, it moves in the opposite direction.

In \(n\)-dimensional space, the notation is analogous:

\[
\mathbf{x}(t)=\mathbf{a}+t\mathbf{u},
\qquad
\mathbf{a},\mathbf{u}\in\mathbb{R}^n.
\]

We want to know how fast \(f\) changes when moving from \(\mathbf{a}\) along the chosen direction.

## 2. Definition of the directional derivative

For a function \(f:\mathbb{R}^n\to\mathbb{R}\), the directional derivative along direction \(\mathbf{u}\) at point \(\mathbf{a}\), under the convention using a unit direction vector, is defined as:

\[
\boxed{
D_{\mathbf{u}}f(\mathbf{a})
=\lim_{t\to0}
\frac{f(\mathbf{a}+t\mathbf{u})-f(\mathbf{a})}{t}
}
\]

provided the limit exists and \(\|\mathbf{u}\|_2=1\). Here \(\|\cdot\|_2\) is the Euclidean norm.

Meaning of the formula:

- \(f(\mathbf{a})\) is the initial value.
- \(f(\mathbf{a}+t\mathbf{u})\) is the value after displacement.
- The difference between the two values is the change in the function.
- Dividing by \(t\) gives the rate of change with respect to the displacement parameter.
- Taking the limit as \(t\) approaches 0 gives the instantaneous rate of change.

If the directional derivative is positive, the function increases when moving in that direction. If negative, the function decreases. If equal to 0, the first-order variation in that direction is 0; this is not enough to conclude that the function does not change in a neighborhood.

### Convention when the direction vector is not a unit vector

Some texts define the directional derivative for an arbitrary vector \(\mathbf{v}\) by:

\[
\lim_{t\to0}
\frac{f(\mathbf{a}+t\mathbf{v})-f(\mathbf{a})}{t}.
\]

This is the rate of change with respect to the parameter \(t\), not necessarily the rate per unit distance. If \(\mathbf{v}\) is replaced by \(c\mathbf{v}\), the value of the derivative with respect to the parameter is multiplied by \(c\).

To measure the rate per unit Euclidean length, we normalize:

\[
\boxed{
\mathbf{u}=\frac{\mathbf{v}}{\|\mathbf{v}\|_2}
},\qquad \mathbf{v}\neq\mathbf{0}.
\]

Then \(\|\mathbf{u}\|_2=1\). In this lesson, the notation \(D_{\mathbf{u}}f\) defaults to a Euclidean unit direction, unless it is explicitly stated that the derivative with respect to the parameter of an arbitrary vector is being considered.

## 3. Partial derivatives and the gradient

For a two-variable function \(f(x,y)\), the partial derivative with respect to x is computed by treating y as a constant:

\[
\frac{\partial f}{\partial x}.
\]

Similarly, the partial derivative with respect to y:

\[
\frac{\partial f}{\partial y}.
\]

The **gradient** of the function is the vector consisting of the partial derivatives:

\[
\boxed{
\nabla f(\mathbf{x})
=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}
}.
\]

For a two-variable function:

\[
\nabla f(x,y)=
\begin{bmatrix}
f_x(x,y)\\
f_y(x,y)
\end{bmatrix}.
\]

The gradient contains information about the rate of change along the coordinate axes. The directional derivative combines these components along the chosen displacement direction.

If \(f\) is differentiable at \(\mathbf{a}\), the directional derivative along the unit direction \(\mathbf{u}\) is:

\[
\boxed{
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}
}.
\]

The dot product on the right-hand side gives the component of the gradient along the direction \(\mathbf{u}\).

## 4. Why does the gradient formula hold?

If \(f\) is differentiable at \(\mathbf{a}\), the linear approximation of the function when \(\mathbf{h}\) is small is:

\[
f(\mathbf{a}+\mathbf{h})
=f(\mathbf{a})+\nabla f(\mathbf{a})\cdot\mathbf{h}
+o(\|\mathbf{h}\|_2).
\]

Choosing \(\mathbf{h}=t\mathbf{u}\), we obtain:

\[
\begin{aligned}
f(\mathbf{a}+t\mathbf{u})-f(\mathbf{a})
={}&t\nabla f(\mathbf{a})\cdot\mathbf{u}\\
&+o(|t|\|\mathbf{u}\|_2).
\end{aligned}
\]

Since \(\|\mathbf{u}\|_2=1\), dividing both sides by \(t\) and taking the limit \(t\to0\):

\[
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}.
\]

The differentiability condition is important here. A function can possess derivatives along every direction and still not be differentiable; in that case one cannot automatically use the gradient formula to deduce all properties of the linear approximation.

## 5. Example of computing a directional derivative

Given:

\[
f(x,y)=x^2+3xy+y^2.
\]

Compute the directional derivative from the point \(\mathbf{a}=(1,2)\) along the vector \(\mathbf{v}=(3,4)\), with the rate measured per unit Euclidean length.

**Step 1: Compute the gradient.**

\[
\nabla f(x,y)=
\begin{bmatrix}
2x+3y\\
3x+2y
\end{bmatrix}.
\]

At \((1,2)\):

\[
\nabla f(1,2)=
\begin{bmatrix}
8\\7
\end{bmatrix}.
\]

**Step 2: Normalize the direction vector.**

\[
\|\mathbf{v}\|_2=\sqrt{3^2+4^2}=5.
\]

Therefore:

\[
\mathbf{u}=\frac{\mathbf{v}}{\|\mathbf{v}\|_2}
=\begin{bmatrix}3/5\\4/5\end{bmatrix}.
\]

**Step 3: Compute the dot product.**

\[
\begin{aligned}
D_{\mathbf{u}}f(1,2)
&=\nabla f(1,2)\cdot\mathbf{u}\\
&=8\cdot\frac35+7\cdot\frac45\\
&=\boxed{\frac{52}{5}=10.4}.
\end{aligned}
\]

Thus at the point \((1,2)\), the function increases at an instantaneous rate of 10.4 function value units per unit length when moving in the direction \((3,4)\).

If \(\mathbf{v}=(3,4)\) is used directly in the path \(\mathbf{a}+t\mathbf{v}\), the derivative with respect to parameter \(t\) is \(52\). Since each unit of \(t\) moves the point by 5 units of Euclidean length, the rate per unit length is \(52/5\).

## 6. Role of the norm in normalizing direction

A direction vector can be multiplied by any positive number and still point in the same direction. However, its length changes. A norm allows separating two pieces of information:

- Direction is determined by the orientation of the vector.
- Magnitude is measured by the chosen norm.

With a norm \(\|\cdot\|\), a direction vector \(\mathbf{v}\neq0\) is normalized into:

\[
\boxed{
\mathbf{u}=\frac{\mathbf{v}}{\|\mathbf{v}\|}
}.
\]

Then \(\|\mathbf{u}\|=1\). The set of vectors with norm equal to 1 is called the unit sphere of that norm.

The Euclidean norm produces a circular unit sphere in two dimensions. The \(L_1\) norm produces a unit diamond, and the \(L_\infty\) norm produces a unit square. Therefore, the notion of "one unit of displacement" depends on the norm used.

If the goal is the rate of change per unit Euclidean distance, one must normalize using \(L_2\). If the problem measures displacement cost in terms of Manhattan distance or maximum deviation, normalizing with \(L_1\) or \(L_\infty\) may be more meaningful.

## 7. The gradient indicates the direction of steepest ascent in Euclidean geometry

Suppose \(\nabla f(\mathbf{a})\neq\mathbf{0}\) and \(\mathbf{u}\) is a vector with Euclidean norm equal to 1. By the directional derivative formula:

\[
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}.
\]

By the Cauchy–Schwarz inequality:

\[
\nabla f(\mathbf{a})\cdot\mathbf{u}
\leq
\|\nabla f(\mathbf{a})\|_2\|\mathbf{u}\|_2
=\|\nabla f(\mathbf{a})\|_2.
\]

Equality occurs when \(\mathbf{u}\) points in the same direction as the gradient. Therefore the direction of steepest ascent with respect to Euclidean distance is:

\[
\boxed{
\mathbf{u}_{\max}
=\frac{\nabla f(\mathbf{a})}
{\|\nabla f(\mathbf{a})\|_2}
}
\]

and the maximum rate of increase is:

\[
\boxed{
\max_{\|\mathbf{u}\|_2=1}
D_{\mathbf{u}}f(\mathbf{a})
=\|\nabla f(\mathbf{a})\|_2
}.
\]

The direction of steepest descent is the direction opposite to the gradient:

\[
\boxed{
\mathbf{u}_{\min}
=-\frac{\nabla f(\mathbf{a})}
{\|\nabla f(\mathbf{a})\|_2}
}
\]

with directional derivative equal to \(-\|\nabla f(\mathbf{a})\|_2\).

If the gradient equals the zero vector, every directional derivative at that point equals 0 when the function is differentiable. This point is a critical point, though not necessarily a maximum or minimum; it may be a saddle point or another form of stationary point.

## 8. Example of directions of steepest ascent and steepest descent

Given:

\[
f(x,y)=x^2+2y^2.
\]

At the point \(\mathbf{a}=(1,1)\):

\[
\nabla f(1,1)=
\begin{bmatrix}2\\4\end{bmatrix}.
\]

Magnitude of the gradient:

\[
\|\nabla f(1,1)\|_2
=\sqrt{2^2+4^2}=\sqrt{20}=2\sqrt5.
\]

Unit vector in the direction of steepest ascent:

\[
\mathbf{u}_{\max}
=\frac{1}{\sqrt{20}}
\begin{bmatrix}2\\4\end{bmatrix}
=\begin{bmatrix}1/\sqrt5\\2/\sqrt5\end{bmatrix}.
\]

The directional derivative along this direction equals:

\[
D_{\mathbf{u}_{\max}}f(1,1)=2\sqrt5.
\]

The direction of steepest descent is:

\[
\mathbf{u}_{\min}
=\begin{bmatrix}-1/\sqrt5\\-2/\sqrt5\end{bmatrix},
\]

and the directional derivative equals \(-2\sqrt5\).

## 9. Directional derivatives and parametric curves

The path need not be a straight line. Suppose a differentiable curve is described by:

\[
\mathbf{x}(t)=
\begin{bmatrix}
x_1(t)\\
\vdots\\
x_n(t)
\end{bmatrix}.
\]

Set \(g(t)=f(\mathbf{x}(t))\). The multivariable chain rule gives:

\[
\boxed{
\frac{dg}{dt}
=\nabla f(\mathbf{x}(t))\cdot\mathbf{x}'(t)
}.
\]

The vector \(\mathbf{x}'(t)\) is the velocity of the path with respect to parameter t. If \(\mathbf{x}'(t)\neq0\), the rate of change of the function per unit Euclidean length along the curve is:

\[
\boxed{
\frac{dg}{ds}
=\nabla f(\mathbf{x}(t))\cdot
\frac{\mathbf{x}'(t)}{\|\mathbf{x}'(t)\|_2}
}.
\]

Here \(s\) is arc length. The formula shows that we project the gradient onto the unit tangent direction of the curve.

### Example: Moving on a circle

Given:

\[
f(x,y)=x+y,\qquad
\mathbf{x}(t)=(\cos t,\sin t).
\]

We have:

\[
g(t)=f(\mathbf{x}(t))=\cos t+\sin t.
\]

Therefore:

\[
g'(t)=-\sin t+\cos t.
\]

On the other hand, the gradient of f is \((1,1)^T\), and the velocity of the path is:

\[
\mathbf{x}'(t)=(-\sin t,\cos t)^T.
\]

Dot product:

\[
\nabla f\cdot\mathbf{x}'(t)
=-\sin t+\cos t,
\]

which exactly matches the result from direct calculation. The unit circle has speed \(\|\mathbf{x}'(t)\|_2=1\), so the parameter t is also the arc length measured from the starting point.

## 10. Dual norm and maximum rate of change

The result "the magnitude of the gradient equals the maximum rate of increase" in the previous section uses the Euclidean norm. With another norm, the quantity measuring the maximum increase is not necessarily the ordinary norm of the gradient under that same norm.

For a vector \(g\), the **dual norm** is defined as:

\[
\boxed{
\|g\|_*=
\sup_{\|\mathbf{u}\|\leq1}|g\cdot\mathbf{u}|
}.
\]

It measures the magnitude of the linear functional \(\mathbf{u}\mapsto g\cdot\mathbf{u}\) when the input is restricted to the unit ball of the chosen norm.

Hölder's inequality gives:

\[
\boxed{
|g\cdot\mathbf{u}|
\leq\|g\|_*\|\mathbf{u}\|
}.
\]

Therefore, if \(\|\mathbf{u}\|=1\), the absolute rate of change is bounded by the dual norm of the gradient:

\[
|D_{\mathbf{u}}f(\mathbf{a})|
\leq\|\nabla f(\mathbf{a})\|_*.
\]

The maximum value of the directional derivative on the unit sphere is:

\[
\boxed{
\max_{\|\mathbf{u}\|=1}
\nabla f(\mathbf{a})\cdot\mathbf{u}
=\|\nabla f(\mathbf{a})\|_*
}.
\]

In finite-dimensional space, the unit ball is closed and bounded, so the maximum is attained. The direction achieving the maximum depends on the norm; for some norms, there may be multiple directions achieving the maximum simultaneously.

## 11. \(L_p\) norm pairs and dual norms

For \(1\leq p\leq\infty\), the conjugate exponent \(q\) satisfies:

\[
\frac1p+\frac1q=1.
\]

With the convention \(1/\infty=0\). The dual norm of \(L_p\) is \(L_q\):

\[
\boxed{
\|\mathbf{g}\|_q
=\sup_{\|\mathbf{u}\|_p\leq1}
|\mathbf{g}\cdot\mathbf{u}|
}.
\]

Important pairs:

| Norm used to bound direction | Dual norm measuring gradient |
|---|---|
| \(L_1\) | \(L_\infty\) |
| \(L_2\) | \(L_2\) |
| \(L_\infty\) | \(L_1\) |

Examples:

- If the direction is bounded by \(\|\mathbf{u}\|_2=1\), the maximum rate of increase is \(\|\nabla f\|_2\).
- If the direction is bounded by \(\|\mathbf{u}\|_1=1\), the maximum rate of increase is \(\|\nabla f\|_\infty\).
- If the direction is bounded by \(\|\mathbf{u}\|_\infty=1\), the maximum rate of increase is \(\|\nabla f\|_1\).

This explains why one cannot simply replace the \(L_2\) norm with an arbitrary norm in the steepest ascent formula. The norm of the direction and the dual norm of the gradient must be paired properly.

## 12. Example comparing steepest directions under different norms

Given the gradient at a point:

\[
\mathbf{g}=(3,-2).
\]

**If the direction is bounded in \(L_2\):**

\[
\|\mathbf{g}\|_2=\sqrt{3^2+(-2)^2}=\sqrt{13}.
\]

The direction of steepest ascent is:

\[
\mathbf{u}=\frac{1}{\sqrt{13}}(3,-2).
\]

**If the direction is bounded in \(L_1\):**

\[
\max_{\|\mathbf{u}\|_1=1}\mathbf{g}\cdot\mathbf{u}
=\|\mathbf{g}\|_\infty=3.
\]

A direction achieving the maximum is \(\mathbf{u}=(1,0)\). This direction allocates the entire \(L_1\) budget to the component with the largest absolute gradient value.

**If the direction is bounded in \(L_\infty\):**

\[
\max_{\|\mathbf{u}\|_\infty=1}\mathbf{g}\cdot\mathbf{u}
=\|\mathbf{g}\|_1=5.
\]

A direction achieving the maximum is \(\mathbf{u}=(1,-1)\), because:

\[
\mathbf{g}\cdot\mathbf{u}=3\cdot1+(-2)(-1)=5.
\]

The three maximization problems have the same gradient yet yield different steepest directions and maximum rates of increase, because the displacement budget is defined by different norms.

## 13. Sensitivity and variation bounds of a function

When the input changes by a small amount \(\Delta\mathbf{x}\), linear approximation gives:

\[
\Delta f
\approx\nabla f(\mathbf{x})\cdot\Delta\mathbf{x}.
\]

By Hölder's inequality:

\[
\boxed{
|\Delta f|
\approx
|\nabla f(\mathbf{x})\cdot\Delta\mathbf{x}|
\leq
\|\nabla f(\mathbf{x})\|_*
\|\Delta\mathbf{x}\|
}.
\]

Therefore, if input noise is bounded by \(\|\Delta\mathbf{x}\|\leq\varepsilon\), the maximum first-order change is bounded by:

\[
|\Delta f|
\lesssim\varepsilon\|\nabla f(\mathbf{x})\|_*.
\]

This is a quantitative interpretation of sensitivity. The norm defines what kind of noise is considered small; the dual norm of the gradient indicates how strongly the function can react to that type of noise.

If on a convex domain, the gradient satisfies:

\[
\|\nabla f(\mathbf{x})\|_*\leq L
\]

at every point in the domain, then for any two points \(\mathbf{x},\mathbf{y}\) in the domain:

\[
|f(\mathbf{x})-f(\mathbf{y})|
\leq L\|\mathbf{x}-\mathbf{y}\|.
\]

Then f is a Lipschitz function with constant L with respect to the metric induced by the norm under consideration. Boundedness of the gradient is a sufficient way to prove Lipschitz continuity on a convex domain.

## 14. Applications in computer science

### Optimization and gradient descent

To decrease a loss function \(f(\mathbf{x})\), the gradient descent method updates:

\[
\mathbf{x}_{k+1}
=\mathbf{x}_k-\eta\nabla f(\mathbf{x}_k),
\]

where \(\eta>0\) is the learning rate. With Euclidean geometry, the direction \(-\nabla f\) is the direction of steepest descent in terms of rate of change per unit length. In practice, the update step also depends on the learning rate, function curvature, constraints, and convergence conditions.

If a different norm or geometry is used to bound the update step, the optimal direction may change. Thus, the norm is not merely a way of measuring after computation; it can directly influence the algorithm.

### Robustness against input perturbations

In machine learning models, the input \(\mathbf{x}\) may be altered by a perturbation \(\Delta\mathbf{x}\). If the perturbation budget is:

\[
\|\Delta\mathbf{x}\|_p\leq\varepsilon,
\]

then the maximum linear change of the scalar output is approximately:

\[
\varepsilon\|\nabla f(\mathbf{x})\|_q,
\qquad \frac1p+\frac1q=1.
\]

Hence, choosing \(L_1\), \(L_2\), or \(L_\infty\) describes different types of perturbations. For example, \(L_\infty\) bounds the maximum change on each individual feature; \(L_2\) bounds the overall Euclidean magnitude.

### System sensitivity evaluation

If \(f(\mathbf{x})\) is latency, cost, or quality score depending on many parameters, the gradient reveals which parameters have strong influence at the current state. Dual norms help aggregate sensitivity when parameters have different fluctuation budgets.

### Numerical stability checks

In a computation, input errors can propagate into output errors. Linear approximation combined with norms allows constructing a local bound:

\[
|\Delta f|\lesssim
\|\nabla f(\mathbf{x})\|_*
\|\Delta\mathbf{x}\|.
\]

This bound does not replace a full error analysis, but helps identify regions where the output is sensitive to input noise.

## 15. Computing directional derivatives in Python

For a differentiable function, we can compute the gradient and then take the dot product with the unit direction vector. Example:

~~~python
from math import sqrt


def f(x, y):
    return x * x + 3 * x * y + y * y


def gradient_f(x, y):
    return (2 * x + 3 * y, 3 * x + 2 * y)


def directional_derivative(x, y, direction):
    norm = sqrt(sum(value * value for value in direction))
    if norm == 0:
        raise ValueError("Direction must be non-zero")

    unit = tuple(value / norm for value in direction)
    grad = gradient_f(x, y)
    return sum(g * u for g, u in zip(grad, unit))


print(directional_derivative(1, 2, (3, 4)))  # 10.4
~~~

The function normalizes the direction vector using the Euclidean norm before taking the dot product. If another norm must be used, both the normalization rule and the directional optimization problem must be changed accordingly; one cannot just rename the norm function and keep all steepest direction conclusions unchanged.

We can also numerically check the directional derivative using central differences:

\[
D_{\mathbf{u}}f(\mathbf{a})
\approx
\frac{f(\mathbf{a}+h\mathbf{u})
-f(\mathbf{a}-h\mathbf{u})}{2h}.
\]

Example:

~~~python
def directional_difference(function, point, unit_direction, h=1e-5):
    plus = tuple(
        x + h * u for x, u in zip(point, unit_direction)
    )
    minus = tuple(
        x - h * u for x, u in zip(point, unit_direction)
    )
    return (function(*plus) - function(*minus)) / (2 * h)
~~~

Central differences are a numerical approximation. Choosing h too large causes truncation error; choosing h too small can allow rounding error to dominate.

## 16. Procedure for solving directional derivative problems

When asked to compute a directional derivative at a point:

1. **Identify the function and point:** clearly state \(f\) and \(\mathbf{a}\).
2. **Identify the direction convention:** does the problem specify a unit vector or an arbitrary direction vector?
3. **Choose the norm for normalization:** usually the Euclidean norm is used if no other norm is specified.
4. **Compute the gradient:** compute all partial derivatives and substitute the point coordinates.
5. **Normalize the direction vector:** divide by its norm if measuring rate per unit length is required.
6. **Compute the dot product:** use \(D_{\mathbf{u}}f=\nabla f\cdot\mathbf{u}\) when the function is differentiable.
7. **Interpret sign and magnitude:** sign tells whether it increases or decreases; magnitude tells the local rate along the chosen direction.
8. **If the problem uses another norm:** identify the dual norm before finding the maximum rate of increase or sensitivity bound.

## 17. Common mistakes

- **Not normalizing the direction vector:** the parametric derivative of a longer vector is not the rate per unit distance.
- **Normalizing with the wrong norm:** if the problem specifies Manhattan distance, do not automatically use the Euclidean norm.
- **Confusing the gradient with the directional derivative:** the gradient is a vector; the directional derivative is a scalar.
- **Missing a gradient component:** in \(n\) variables there must be all \(n\) partial derivatives.
- **Using the dot product when the function is not differentiable:** the gradient formula for all directions relies on differentiability at the point.
- **Assuming derivatives in all directions imply differentiability:** the existence of individual directional derivatives is not enough to guarantee linear approximation.
- **Assuming the gradient is always the steepest direction under every norm:** this conclusion uses the Euclidean norm; other norms require considering dual norms.
- **Confusing rate with respect to parameter with rate per arc length:** one must divide by the speed of the path when converting to per unit length.
- **Treating a zero gradient as a minimum:** points with zero gradient require further analysis.
- **Interpreting sensitivity without specifying a norm:** "small perturbation" depends on how the perturbation magnitude is measured.

## 18. Self-check exercises

**Exercise 1.** Given \(f(x,y)=x^2+y^2\). Compute the gradient at the point \((1,2)\).

**Answer:**

\[
\nabla f(x,y)=
\begin{bmatrix}2x\\2y\end{bmatrix},
\qquad
\nabla f(1,2)=
\begin{bmatrix}2\\4\end{bmatrix}.
\]

**Exercise 2.** For the function in Exercise 1, compute the directional derivative along the unit direction \(\mathbf{u}=(3/5,4/5)\) at \((1,2)\).

**Answer:**

\[
D_{\mathbf{u}}f(1,2)
=2\cdot\frac35+4\cdot\frac45
=\frac{22}{5}.
\]

**Exercise 3.** A direction vector is \(\mathbf{v}=(6,8)\). Find the unit direction vector under the Euclidean norm.

**Answer:**

\[
\|\mathbf{v}\|_2=10,\qquad
\mathbf{u}=(3/5,4/5).
\]

**Exercise 4.** If the gradient at a point is \(\mathbf{g}=(2,-1)\), what is the direction of steepest ascent under the Euclidean norm and what is the maximum rate of increase?

**Answer:**

\[
\|\mathbf{g}\|_2=\sqrt5,\qquad
\mathbf{u}_{\max}=\frac{1}{\sqrt5}(2,-1).
\]

The directional derivative along this direction equals \(\sqrt5\).

**Exercise 5.** For the gradient \(\mathbf{g}=(3,-2)\), if the direction is bounded by \(\|\mathbf{u}\|_1=1\), what is the maximum rate of increase?

**Answer:** The dual norm of \(L_1\) is \(L_\infty\), so:

\[
\max_{\|\mathbf{u}\|_1=1}\mathbf{g}\cdot\mathbf{u}
=\|\mathbf{g}\|_\infty=3.
\]

A direction achieving the maximum is \((1,0)\).

**Exercise 6.** Given \(f(x,y)=x+y\) and the path \(\mathbf{x}(t)=(\cos t,\sin t)\). Compute the rate of change of f with respect to t.

**Answer:**

\[
g(t)=\cos t+\sin t,
\qquad
g'(t)=-\sin t+\cos t.
\]

**Exercise 7.** If \(\nabla f(\mathbf{a})=\mathbf{0}\) and f is differentiable at \(\mathbf{a}\), what are the unit directional derivatives at that point? Can one conclude it is a minimum?

**Answer:** For every unit direction \(\mathbf{u}\):

\[
D_{\mathbf{u}}f(\mathbf{a})
=\nabla f(\mathbf{a})\cdot\mathbf{u}=0.
\]

One cannot conclude it is a minimum. That point could be a maximum, a minimum, or a saddle point; further analysis is needed, such as examining second-order derivatives or the behavior of the function in a neighborhood.

Directional derivatives describe the rate of change of a function when moving in a specific direction. The gradient enables computing that rate via a dot product, while norms determine how length is measured and directions are normalized. When the norm changes, the problem of finding the direction of steepest ascent also changes according to the dual norm. These concepts connect multivariable calculus with optimization, sensitivity, and perturbation analysis in computer science.
