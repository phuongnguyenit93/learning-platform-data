# Gradients and direction of steepest ascent

A multivariable function describes a quantity that depends simultaneously on multiple inputs: running time depends on data size and thread count, temperature depends on spatial location, and the loss function of a machine learning model depends on thousands of parameters. When we want to know in which direction changing the input makes the quantity increase fastest, we need a tool that gathers the partial derivatives into a vector.

That tool is the **gradient**. The gradient points in the direction of steepest ascent at a point with respect to the Euclidean norm; its length gives the maximum rate of increase per unit displacement. The dot product between the gradient and a direction vector gives the **directional derivative**, enabling us to evaluate the rate of change when moving in any direction.

This lesson belongs to the **Multivariable Calculus** chapter of the module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Compute the gradient of a multivariable function from its partial derivatives.
- Explain the gradient as the direction of steepest ascent and the magnitude of the gradient as the maximum rate of increase.
- Compute the directional derivative along a given direction and distinguish a direction vector from a unit vector.
- Prove the steepest ascent result using the Cauchy–Schwarz inequality.
- Recognize the orthogonality relationship between the gradient and level curves.
- Use the gradient to determine a normal vector to a level curve or level surface.
- Apply the chain rule to compute the rate of change along a trajectory.
- Perform one update step of gradient ascent or gradient descent.
- Identify points where the gradient is 0 and the limitations of conclusions from first-order derivatives.
- Connect gradients with optimization, machine learning, signal processing, and physical modeling.

## 1. Multivariable functions and rate of change

A function of two variables has the form:

\[
f:\mathbb R^2\to\mathbb R,\qquad f(x,y).
\]

The input is a point \((x,y)\), and the output is a real number. Similarly, a three-variable function has the form \(f(x,y,z)\), and an \(n\)-variable function has the form:

\[
f:\mathbb R^n\to\mathbb R.
\]

In applications, the input variables may be coordinates, model parameters, data sizes, or control quantities.

Examples:

- \(f(x,y)\) is the temperature at position \((x,y)\).
- \(f(x,y)\) is the predicted latency when load and thread count have values \(x,y\).
- \(L(\theta_1,\ldots,\theta_n)\) is the loss function depending on the parameters of the model.

We often want to know: if the input changes by a small amount, how does the output vary?

With one variable, the derivative \(f'(x)\) measures the rate of change along the number line. With multiple variables, there are many different directions of displacement, so we need to describe change along each coordinate and along any general direction.

## 2. Partial derivatives

For a two-variable function \(f(x,y)\), the partial derivative with respect to \(x\) at the point \((a,b)\) is defined by holding \(y=b\) fixed:

\[
\boxed{
f_x(a,b)=
\lim_{h\to0}
\frac{f(a+h,b)-f(a,b)}h
}
\]

if the limit exists.

Similarly, the partial derivative with respect to \(y\):

\[
\boxed{
f_y(a,b)=
\lim_{h\to0}
\frac{f(a,b+h)-f(a,b)}h.
}
\]

When differentiating with respect to one variable, treat the remaining variables as constants.

### 2.1. Example of computing partial derivatives

Given:

\[
f(x,y)=x^2y+3xy^2.
\]

Derivative with respect to \(x\):

\[
f_x(x,y)=2xy+3y^2.
\]

Derivative with respect to \(y\):

\[
f_y(x,y)=x^2+6xy.
\]

At the point \((1,2)\):

\[
f_x(1,2)=4+12=16,
\]

\[
f_y(1,2)=1+12=13.
\]

Interpretation:

- If only \(x\) increases by a small amount while holding \(y=2\), the first-order rate of change of \(f\) is 16 output units per unit of \(x\).
- If only \(y\) increases by a small amount while holding \(x=1\), the first-order rate of change is 13 output units per unit of \(y\).

### 2.2. Partial derivatives do not describe every direction

The two partial derivatives measure change along the coordinate axes. However, an arbitrary direction may change multiple coordinates simultaneously.

For example, when moving in the direction \((1,1)\), both \(x\) and \(y\) increase together. The rate of change in this direction must combine both partial derivatives. The gradient provides the exact structure to perform that combination.

## 3. What is the gradient?

For a differentiable function \(f:\mathbb R^n\to\mathbb R\), the **gradient** at a point \(x\) is the vector consisting of all first-order partial derivatives:

\[
\boxed{
\nabla f(x)=
\begin{bmatrix}
\frac{\partial f}{\partial x_1}\\
\frac{\partial f}{\partial x_2}\\
\vdots\\
\frac{\partial f}{\partial x_n}
\end{bmatrix}.
}
\]

For a two-variable function:

\[
\boxed{
\nabla f(x,y)=
\begin{bmatrix}
f_x(x,y)\\
f_y(x,y)
\end{bmatrix}.
}
\]

For a three-variable function:

\[
\nabla f(x,y,z)=
\begin{bmatrix}
f_x\\f_y\\f_z
\end{bmatrix}.
\]

The gradient is a vector, not a scalar. It contains information about the direction and first-order rate of change of the function at the point under consideration.

### 3.1. Example

Given:

\[
f(x,y)=x^2+2xy+3y^2.
\]

We have:

\[
f_x=2x+2y,\qquad f_y=2x+6y.
\]

Thus:

\[
\boxed{
\nabla f(x,y)=
\begin{bmatrix}
2x+2y\\
2x+6y
\end{bmatrix}.
}
\]

At \((1,-1)\):

\[
\nabla f(1,-1)=
\begin{bmatrix}
0\\-4
\end{bmatrix}.
\]

At this point, the \(x\)-component is 0 while the \(y\)-component is negative. Therefore, a small change along the \(y\)-axis has a first-order effect, whereas a change solely along the \(x\)-axis does not change the function to first order at that point.

### 3.2. The gradient depends on the point

The gradient generally changes as the input point changes. For the example above:

\[
\nabla f(x,y)=(2x+2y,\ 2x+6y)^T.
\]

We must evaluate the gradient at the point of interest before drawing conclusions about the direction of ascent. There is no single fixed direction of steepest ascent for the entire function in general.

## 4. Total differential and linear approximation

If \(f\) is differentiable at \(a\in\mathbb R^n\), for a small displacement \(h\), we have the approximation:

\[
f(a+h)\approx f(a)+\nabla f(a)^Th.
\]

The linear part:

\[
df=\nabla f(a)^T h
\]

is called the total differential at point \(a\).

For a two-variable function:

\[
\boxed{
df=f_x(a,b)\,dx+f_y(a,b)\,dy.
}
\]

This is the formula combining small changes along each coordinate.

### 4.1. Example of change approximation

With:

\[
f(x,y)=x^2+2xy+3y^2
\]

at \((1,-1)\), we have:

\[
f(1,-1)=2,\qquad \nabla f(1,-1)=(0,-4)^T.
\]

If the displacement is:

\[
h=(0.01,0.02)^T,
\]

the predicted linear change is:

\[
\Delta f\approx\nabla f^Th
=0(0.01)-4(0.02)=-0.08.
\]

Therefore:

\[
f(1.01,-0.98)\approx2-0.08=1.92.
\]

The linear approximation is usually good when the displacement is sufficiently small and the function is stably differentiable in the region under consideration. It is not an exact equality for a finite change.

### 4.2. Geometric meaning

The gradient is the coefficient vector of the linear approximation. The tangent plane to the graph \(z=f(x,y)\) at \((a,b,f(a,b))\) has the equation:

\[
z=f(a,b)+f_x(a,b)(x-a)+f_y(a,b)(y-b).
\]

The slopes of the tangent plane along each axis are given by the partial derivatives. The gradient combines those two slopes into a vector in the input plane.

## 5. Directional derivatives

Given a direction vector \(v\ne0\). To measure the rate of change per unit distance along that direction, we normalize:

\[
u=\frac{v}{\|v\|_2}.
\]

The vector \(u\) is a unit vector.

The **directional derivative** of \(f\) at \(a\) along the unit direction \(u\) is defined as:

\[
\boxed{
D_uf(a)=
\lim_{t\to0}
\frac{f(a+tu)-f(a)}t
}
\]

if the limit exists.

If \(f\) is differentiable at \(a\), we have:

\[
\boxed{
D_uf(a)=\nabla f(a)^Tu.
}
\]

For a two-variable function and \(u=(u_1,u_2)^T\):

\[
D_uf(a,b)=f_x(a,b)u_1+f_y(a,b)u_2.
\]

### 5.1. Proof of the directional derivative formula

Since \(f\) is differentiable at \(a\), linear approximation tells us:

\[
f(a+tu)=f(a)+t\nabla f(a)^Tu+o(t).
\]

Subtracting \(f(a)\) and dividing by \(t\):

\[
\frac{f(a+tu)-f(a)}t
=
\nabla f(a)^Tu+\frac{o(t)}t.
\]

As \(t\to0\), the last term approaches 0. Therefore:

\[
D_uf(a)=\nabla f(a)^Tu.
\]

### 5.2. Unnormalized direction vectors

If a problem gives a vector \(v\) without stating that it is a unit vector, the rate of change per unit distance is:

\[
\boxed{
D_{\frac v{\|v\|}}f(a)
=
\frac{\nabla f(a)^Tv}{\|v\|}.
}
\]

If we consider the parametric line \(a+tv\), the derivative with respect to the parameter \(t\) is:

\[
\frac{d}{dt}f(a+tv)\bigg|_{t=0}
=\nabla f(a)^Tv.
\]

The two quantities differ when \(\|v\|\ne1\): one is measured per unit of the parameter \(t\), and the other is measured per unit distance.

## 6. Example of computing a directional derivative

Given:

\[
f(x,y)=x^2+2xy+3y^2
\]

and the point:

\[
a=(1,-1).
\]

We already computed:

\[
\nabla f(a)=
\begin{bmatrix}0\\-4\end{bmatrix}.
\]

Consider the direction:

\[
v=(3,4).
\]

Norm:

\[
\|v\|_2=\sqrt{3^2+4^2}=5.
\]

Unit vector:

\[
u=\left(\frac35,\frac45\right).
\]

Directional derivative:

\[
\begin{aligned}
D_uf(a)
&=\nabla f(a)^Tu\\
&=0\cdot\frac35-4\cdot\frac45\\
&=-\frac{16}{5}.
\end{aligned}
\]

The negative result indicates that when moving from \((1,-1)\) in the direction \(v=(3,4)\), the function decreases to first order at a rate of \(16/5\) output units per unit distance.

If the unnormalized vector \(v=(3,4)\) is used directly, the derivative with respect to the parameter is:

\[
\nabla f(a)^Tv=-16.
\]

It is 5 times larger because each unit of the parameter \(t\) displaces the point by a distance of 5.

## 7. Direction of steepest ascent

From the directional derivative formula:

\[
D_uf(a)=\nabla f(a)^Tu.
\]

For any unit vector \(u\), the Cauchy–Schwarz inequality gives:

\[
\nabla f(a)^Tu
\leq
\|\nabla f(a)\|_2\|u\|_2
=\|\nabla f(a)\|_2.
\]

Therefore:

\[
\boxed{
D_uf(a)\leq\|\nabla f(a)\|_2.
}
\]

If \(\nabla f(a)\ne0\), equality is achieved when \(u\) points in the same direction as the gradient:

\[
\boxed{
u_{\max}
=
\frac{\nabla f(a)}{\|\nabla f(a)\|_2}.
}
\]

Thus:

- **The direction of steepest ascent** is the direction of the gradient.
- **The maximum rate of increase per unit distance** equals the norm of the gradient.

\[
\boxed{
\max_{\|u\|_2=1}D_uf(a)=\|\nabla f(a)\|_2.
}
\]

### 7.1. Proof via Cauchy–Schwarz and equality condition

The Cauchy–Schwarz inequality gives:

\[
|\nabla f(a)^Tu|
\leq\|\nabla f(a)\|_2\|u\|_2.
\]

Since \(\|u\|_2=1\):

\[
D_uf(a)\leq\|\nabla f(a)\|_2.
\]

Equality above occurs when \(u\) is a positive multiple of \(\nabla f(a)\). Normalizing so that \(\|u\|=1\), we obtain:

\[
u=\frac{\nabla f(a)}{\|\nabla f(a)\|}.
\]

This is the direction that maximizes the directional derivative.

### 7.2. Direction of steepest descent

To minimize the directional derivative, choose the unit vector opposite to the gradient:

\[
\boxed{
u_{\min}
=
-\frac{\nabla f(a)}{\|\nabla f(a)\|_2}.
}
\]

Then:

\[
\boxed{
\min_{\|u\|_2=1}D_uf(a)
=-\|\nabla f(a)\|_2.
}
\]

This is the direction of steepest descent at the point under consideration.

### 7.3. When the gradient is 0

If:

\[
\nabla f(a)=0,
\]

then for every unit direction \(u\):

\[
D_uf(a)=0.
\]

Every first-order directional derivative equals 0. Then there is no direction of steepest ascent determined by the gradient at first order.

This does not mean that point \(a\) is necessarily a maximum or minimum. That point could be:

- A local minimum.
- A local maximum.
- A saddle point.
- A stationary point that is not an extremum.

One must examine second-order derivatives, neighborhood structure, or other conditions to classify it.

## 8. Angle between the gradient and the displacement direction

Let \(\theta\) be the angle between the gradient and the unit vector \(u\). When the gradient is nonzero:

\[
\nabla f(a)^Tu
=
\|\nabla f(a)\|_2\cos\theta.
\]

Therefore:

\[
\boxed{
D_uf(a)=\|\nabla f(a)\|_2\cos\theta.
}
\]

This formula allows us to read off the sign of the rate of change:

- If \(0\leq\theta<\pi/2\), the directional derivative is positive: the function increases.
- If \(\theta=\pi/2\), the directional derivative is 0: there is no first-order change.
- If \(\pi/2<\theta\leq\pi\), the directional derivative is negative: the function decreases.
- If \(\theta=0\), the maximum rate of increase is attained.
- If \(\theta=\pi\), the steepest rate of decrease is attained.

### 8.1. Illustration

Suppose:

\[
\|\nabla f(a)\|=10.
\]

If the displacement direction makes a \(60^\circ\) angle with the gradient:

\[
D_uf(a)=10\cos60^\circ=5.
\]

If the direction is perpendicular to the gradient:

\[
D_uf(a)=10\cos90^\circ=0.
\]

If the direction is opposite to the gradient:

\[
D_uf(a)=10\cos180^\circ=-10.
\]

Thus, not only the magnitude of the gradient but also the angle of the displacement direction determines the rate of change.

## 9. The gradient is perpendicular to level curves

For a two-variable function, the **level curve** at value \(c\) is the set of points satisfying:

\[
f(x,y)=c.
\]

For a three-variable function, the set \(f(x,y,z)=c\) is typically a level surface.

If a curve \(\gamma(t)\) lies on a level curve, then:

\[
f(\gamma(t))=c.
\]

Differentiating with respect to \(t\) via the chain rule:

\[
\nabla f(\gamma(t))^T\gamma'(t)=0.
\]

The vector \(\gamma'(t)\) is a tangent vector to the level curve. Since its dot product with the gradient is 0, the gradient is perpendicular to the tangent.

Therefore, at a point where the gradient is nonzero:

\[
\boxed{
\nabla f\text{ is perpendicular to the level curve }f(x,y)=c.
}
\]

In three-dimensional space, the gradient is perpendicular to the tangent plane of the level surface.

### 9.1. Circle example

Consider:

\[
f(x,y)=x^2+y^2.
\]

The level curve \(f(x,y)=r^2\) is the circle of radius \(r\):

\[
x^2+y^2=r^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}2x\\2y\end{bmatrix}.
\]

This vector points radially outward from the center, meaning it is perpendicular to the tangent of the circle at every point except the origin.

This matches intuition: moving radially changes the distance to the center fastest; moving along the circle does not change the value \(x^2+y^2\) to first order.

### 9.2. The gradient as a normal vector

If a level curve is described by:

\[
F(x,y)=0,
\]

then at a regular point, \(\nabla F\) is a normal vector to the curve. In three dimensions, it is a normal vector to the surface:

\[
F(x,y,z)=0.
\]

The regularity condition typically requires the gradient to be nonzero at the point under consideration. If the gradient equals 0, the level equation may have a singular point and a normal cannot be determined by this simple formula.

## 10. Chain rule and rate along a trajectory

The inputs of a multivariable function may vary with time. Suppose:

\[
x=x(t),\qquad y=y(t),
\]

and:

\[
z(t)=f(x(t),y(t)).
\]

The chain rule gives:

\[
\boxed{
\frac{dz}{dt}
=
f_x\frac{dx}{dt}
+
f_y\frac{dy}{dt}.
}
\]

Written using the gradient:

\[
\boxed{
\frac{dz}{dt}
=
\nabla f(x(t),y(t))^T
\begin{bmatrix}x'(t)\\y'(t)\end{bmatrix}.
}
\]

In \(n\) dimensions:

\[
\frac{d}{dt}f(x(t))
=
\nabla f(x(t))^Tx'(t).
\]

If the velocity vector \(x'(t)\ne0\), the derivative along the direction of motion per unit distance equals:

\[
D_uf=\nabla f^T\frac{x'(t)}{\|x'(t)\|}.
\]

### 10.1. Example of motion in a temperature field

Suppose the temperature is:

\[
T(x,y)=x^2+xy.
\]

An object moves along the trajectory:

\[
x(t)=t,\qquad y(t)=2t.
\]

We have:

\[
T_x=2x+y,\qquad T_y=x.
\]

At time \(t=1\), the position is \((1,2)\), so:

\[
\nabla T(1,2)=
\begin{bmatrix}4\\1\end{bmatrix}.
\]

Velocity:

\[
x'(1)=1,\qquad y'(1)=2.
\]

Rate of change of temperature with respect to time:

\[
\frac{dT}{dt}
=4(1)+1(2)=6.
\]

The temperature increases by 6 units per unit time at that instant.

### 10.2. Distinguishing rate with respect to time and with respect to distance

If the object moves twice as fast while following the same direction, the time derivative also doubles. The directional derivative with respect to unit direction does not change because it measures the rate of change per unit distance.

This is important when comparing a geometric direction with trajectories having different speeds of motion.

## 11. Gradients and unconstrained optimization

The gradient is the foundation of many optimization algorithms.

Suppose we want to find the minimum of a differentiable function:

\[
\min_{x\in\mathbb R^n}f(x).
\]

If \(x^\ast\) is a local minimum lying in the interior of the domain and \(f\) is differentiable there, the first-order necessary condition is:

\[
\boxed{\nabla f(x^\ast)=0.}
\]

Points satisfying this condition are called stationary points.

This condition is necessary but not sufficient. A stationary point may be a maximum or a saddle point. To classify it, one usually examines the Hessian matrix consisting of second-order partial derivatives.

### 11.1. Gradient descent

To decrease the objective function, we move in the direction of steepest descent:

\[
-\nabla f(x).
\]

One gradient descent update step:

\[
\boxed{
x_{k+1}=x_k-\eta_k\nabla f(x_k),
}
\]

where \(\eta_k>0\) is the learning rate or step size.

With a sufficiently small step and suitable conditions, the objective function usually decreases locally. However, too large a step may overshoot the good region, oscillate, or make the function increase.

### 11.2. Gradient ascent

If we want to increase the objective function, we use:

\[
\boxed{
x_{k+1}=x_k+\eta_k\nabla f(x_k).
}
\]

Gradient ascent is commonly used to maximize a score or objective function.

### 11.3. Why plus and minus signs?

The gradient points in the direction of steepest ascent:

- Maximizing: add a step along the gradient.
- Minimizing: subtract a step along the gradient.

One should not confuse the gradient of a function with the update direction. The update direction depends on the optimization goal.

## 12. Gradient descent example

Consider the function:

\[
f(x,y)=x^2+2y^2.
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}2x\\4y\end{bmatrix}.
\]

Start at:

\[
x_0=(2,1)^T
\]

and choose learning rate \(\eta=0.1\).

We have:

\[
\nabla f(x_0)=
\begin{bmatrix}4\\4\end{bmatrix}.
\]

Update:

\[
\begin{aligned}
x_1
&=x_0-0.1\nabla f(x_0)\\
&=
\begin{bmatrix}2\\1\end{bmatrix}
-
\begin{bmatrix}0.4\\0.4\end{bmatrix}\\
&=
\begin{bmatrix}1.6\\0.6\end{bmatrix}.
\end{aligned}
\]

Initial function value:

\[
f(2,1)=4+2=6.
\]

After the update step:

\[
f(1.6,0.6)=1.6^2+2(0.6)^2
=2.56+0.72=3.28.
\]

The function value decreases from 6 to 3.28. This is an effective descent step for the chosen starting point and learning rate.

### 12.1. Effect of learning rate

For the same function, if \(\eta\) is chosen too large, the update step may overshoot the minimum point and cause the function to increase. If \(\eta\) is too small, progress in decreasing may be slow.

In practice, one may use:

- Fixed learning rate.
- Learning rate decaying over time.
- Line search to select a suitable step.
- Adaptive methods based on gradient history.

The gradient determines the local direction, while the step-size rule determines how far to move.

## 13. Gradients in machine learning

A machine learning model typically has a loss function:

\[
L(\theta_1,\ldots,\theta_n).
\]

Parameter vector:

\[
\theta=
\begin{bmatrix}
\theta_1\\\vdots\\\theta_n
\end{bmatrix}
\]

and gradient:

\[
\nabla_\theta L
=
\begin{bmatrix}
\frac{\partial L}{\partial\theta_1}\\
\vdots\\
\frac{\partial L}{\partial\theta_n}
\end{bmatrix}.
\]

Each component indicates the first-order change of the loss when varying one parameter while holding the other parameters fixed.

Gradient descent updates:

\[
\theta_{k+1}=\theta_k-\eta\nabla_\theta L(\theta_k).
\]

In neural networks, backpropagation uses the chain rule to compute the gradient of the loss function across multiple layers of parameters.

### 13.1. Full-dataset gradient and mini-batch

If the loss function is the average over \(N\) samples:

\[
L(\theta)=\frac1N\sum_{i=1}^N\ell_i(\theta),
\]

then:

\[
\nabla L(\theta)=\frac1N\sum_{i=1}^N\nabla\ell_i(\theta).
\]

Computing the gradient over the entire dataset can be very costly. Mini-batch uses a subset to estimate the gradient, reducing the cost per step while introducing random noise.

Although algorithms differ, the basic idea remains using the gradient to choose a direction that decreases the loss function.

### 13.2. Gradients do not guarantee finding a global minimum

If the loss function is non-convex, there may exist many local minima, saddle points, and flat regions. Gradient descent is a local method; the result depends on the initialization point, learning rate, and function structure.

Therefore, computing the gradient accurately is an important condition, but does not by itself guarantee that the algorithm finds the global solution.

## 14. Constrained optimization and feasible directions

If the input must lie on a constraint curve or surface, not every direction is permitted.

For example, wanting to increase \(f(x,y)\) while requiring:

\[
g(x,y)=0.
\]

A feasible displacement direction at a regular point must lie in the tangent space of the constraint curve. The gradient of \(g\) is perpendicular to the tangent space.

At a constrained optimal solution and under suitable regularity conditions, the gradient of the objective must be parallel to the gradient of the constraint:

\[
\boxed{
\nabla f=\lambda\nabla g.
}
\]

This is the Lagrange multiplier condition for a single equality constraint.

### 14.1. Circle example

Suppose we want to maximize:

\[
f(x,y)=x
\]

on the circle:

\[
g(x,y)=x^2+y^2-1=0.
\]

We have:

\[
\nabla f=(1,0)^T,\qquad
\nabla g=(2x,2y)^T.
\]

Condition:

\[
(1,0)=\lambda(2x,2y).
\]

From the second component, \(y=0\). Combined with \(x^2+y^2=1\), we get \(x=\pm1\). The maximum point is \((1,0)\), where \(f=1\); the minimum point is \((-1,0)\), where \(f=-1\).

The gradient of the objective need not be 0 at a constrained solution. Instead, it is perpendicular to feasible tangent directions.

### 14.2. Projecting the gradient onto the tangent space

For linear constraints or a known tangent subspace, a feasible ascent direction can be formed by projecting the gradient onto the tangent space. The component of the gradient perpendicular to the feasible set does not produce a valid displacement.

This is the basis of projected gradient methods in constrained optimization.

## 15. Gradients in geometry and physics

### 15.1. Scalar fields

A function \(f(x,y,z)\) can represent a scalar field, such as temperature, pressure, or potential energy at each point.

The gradient:

\[
\nabla f=
\begin{bmatrix}
f_x\\f_y\\f_z
\end{bmatrix}
\]

points in the direction of steepest increase of the field quantity.

For example, the temperature gradient points in the direction in which temperature increases fastest at the position under consideration.

### 15.2. Potential energy and force

If \(U(x,y,z)\) is potential energy, force in classical mechanics is described by:

\[
\boxed{\mathbf F=-\nabla U.}
\]

Force points in the direction of steepest decrease of potential energy. The minus sign expresses the tendency of the system to move toward lower potential energy regions in the corresponding conservative model.

### 15.3. Contour lines and topographic maps

If \(h(x,y)\) is terrain elevation, contour lines represent points of equal elevation. The gradient is perpendicular to contour lines and points in the steepest uphill direction.

The magnitude \(\|\nabla h\|\) measures the maximum slope per unit horizontal distance in the Euclidean coordinate model.

## 16. Numerical gradients and finite differences

When a function can only be evaluated by a program or lacks an explicit derivative formula, we can estimate the gradient using finite differences.

For a two-variable function:

\[
f_x(x,y)\approx
\frac{f(x+h,y)-f(x-h,y)}{2h},
\]

\[
f_y(x,y)\approx
\frac{f(x,y+h)-f(x,y-h)}{2h}.
\]

These are central difference formulas. The truncation error is typically of order \(O(h^2)\) if the function is sufficiently smooth, though when \(h\) is too small, rounding error may dominate.

### 16.1. Comparing forward difference and central difference

Forward difference:

\[
f_x(x,y)\approx\frac{f(x+h,y)-f(x,y)}h
\]

has truncation error of order \(O(h)\) for sufficiently smooth functions.

Central difference:

\[
f_x(x,y)\approx\frac{f(x+h,y)-f(x-h,y)}{2h}
\]

is usually more accurate for the same step size because its truncation error is of order \(O(h^2)\).

However, the central difference requires two function evaluations per coordinate, whereas the forward difference requires one new evaluation in addition to the value at the base point.

### 16.2. Choosing step h

- \(h\) too large: approximation error due to function curvature increases.
- \(h\) too small: subtracting two nearly equal numbers can cause loss of significant digits; rounding error increases.
- Appropriate \(h\): balances truncation error and arithmetic error.

In gradient checking for machine learning programs, finite differences are often used to compare against gradients computed by automatic differentiation on a small number of parameters and data.

### 16.3. Pseudocode for gradient estimation

~~~text
finite_difference_gradient(f, x, h):
    g = zero_vector(length(x))

    for i = 1 to length(x):
        x_plus = copy(x)
        x_minus = copy(x)

        x_plus[i] = x_plus[i] + h
        x_minus[i] = x_minus[i] - h

        g[i] = (f(x_plus) - f(x_minus)) / (2 * h)

    return g
~~~

For large high-dimensional problems, evaluating the function many times can be expensive. When differentiable expressions or computation graphs are available, automatic differentiation is usually more efficient and accurate than finite differences.

## 17. Some limitations when interpreting the gradient

### 17.1. The gradient depends on coordinate system and scale

The gradient is defined with respect to the Euclidean inner product in the chosen coordinate system. If input axes have very different units, component magnitudes may also reflect the scale.

For example, one input measured in milliseconds and another measured in bytes. Changing units can scale the gradient components by corresponding factors. In optimization, one should consider normalizing inputs or choosing an appropriate metric.

### 17.2. The steepest ascent direction depends on the norm

The steepest ascent conclusion:

\[
u_{\max}=\frac{\nabla f}{\|\nabla f\|_2}
\]

is stated under the condition \(\|u\|_2=1\), i.e., using the Euclidean norm. If displacement length is measured with another norm or metric, the optimal direction may change.

In this lesson, all conclusions about the direction of steepest ascent use the Euclidean norm.

### 17.3. The gradient may be 0 while the function still varies around the point

Consider:

\[
f(x,y)=x^2-y^2.
\]

At the origin:

\[
\nabla f(0,0)=(0,0).
\]

Yet along the \(x\)-axis, the function is positive when \(x\ne0\); along the \(y\)-axis, the function is negative when \(y\ne0\). The origin is a saddle point, neither a maximum nor a minimum.

### 17.4. A large gradient does not mean the output always increases fast at a finite distance

The gradient is local first-order information. When moving a large distance, the gradient can change substantially; the path may pass through regions where the function grows slowly, decreases, or has extrema.

Therefore, the gradient direction at the current point only guarantees the greatest instantaneous rate of increase according to the differential approximation.

## 18. Procedure for solving gradient and steepest ascent problems

When encountering a problem, one can proceed in order:

1. **Identify the function and point.** Clearly state which variables \(f\) depends on and where to evaluate.
2. **Compute partial derivatives.** Differentiate with respect to each variable, holding the remaining ones fixed.
3. **Form the gradient.** Assemble the partial derivatives into a column vector.
4. **Substitute point coordinates.** Evaluate the gradient at the exact requested point.
5. **Normalize the direction vector if needed.** For \(v\ne0\), use \(u=v/\|v\|\) when asked for rate per unit distance.
6. **Compute the directional derivative.** Use \(D_uf=\nabla f^Tu\).
7. **Find the direction of steepest ascent.** If the gradient is nonzero, normalize the gradient.
8. **Find the direction of steepest descent.** Take the unit vector opposite to the gradient.
9. **Interpret sign and magnitude.** Sign indicates increase/decrease; magnitude indicates rate along the normalized direction.
10. **Check special cases.** If the gradient is 0, do not conclude an extremum solely from first-order derivatives.
11. **If there are constraints, examine feasible directions.** Use the tangent space or appropriate Lagrange conditions.

## 19. Common mistakes

**Confusing the gradient with a single partial derivative.** The gradient is a vector containing all first-order partial derivatives, not just \(f_x\) or \(f_y\).

**Forgetting to plug the point into the gradient.** The direction of steepest ascent is the direction of the gradient at the point under consideration; the gradient can change direction at another point.

**Using an unnormalized direction vector.** The directional derivative per unit distance requires a unit vector. If an arbitrary \(v\) is used, the dot product must be divided by \(\|v\|\).

**Confusing the derivative with respect to a parameter with the derivative per unit distance.** On the trajectory \(a+tv\), the derivative with respect to \(t\) is \(\nabla f^Tv\); the rate per unit distance is \(\nabla f^Tv/\|v\|\).

**Choosing the unnormalized gradient as the unit direction of steepest ascent.** The gradient gives the direction; the unit vector in the same direction is \(\nabla f/\|\nabla f\|\).

**Forgetting the norm of the gradient in the maximum rate of increase.** The maximum value of the unit directional derivative is \(\|\nabla f\|\), not the gradient vector.

**Assuming a zero gradient means a minimum.** A stationary point can be a maximum, a minimum, or a saddle point.

**Assuming the gradient is always perpendicular to every path.** The gradient is perpendicular to tangents of level curves, not to every curve.

**Confusing a level curve with the gradient vector.** A level curve is a set of points with the same function value; the gradient is a normal vector at regular points.

**Ignoring the norm being used.** The steepest ascent conclusions stated in this lesson rely on the Euclidean norm. Changing the metric can change the optimal direction.

**Assuming a gradient descent step always reduces loss.** Too large a step or a complex function structure can make the function value increase. One must choose a suitable learning rate.

**Using first-order gradients to classify all stationary points.** Second-order information or neighborhood analysis is needed when the gradient is 0.

**Ignoring input scales.** Widely differing units can make gradient components hard to compare and affect the optimization process.

## 20. Self-check exercises

**Exercise 1 — Computing the gradient.** Given:

\[
f(x,y)=3x^2y+y^3.
\]

Compute \(\nabla f(x,y)\).

**Exercise 2 — Gradient at a point.** For the function in Exercise 1, compute the gradient at \((1,2)\).

**Exercise 3 — Directional derivative.** Given:

\[
f(x,y)=x^2+y^2
\]

at the point \((1,2)\), in the direction \(v=(3,4)\). Compute the directional derivative per unit distance.

**Exercise 4 — Direction of steepest ascent.** For the function and point in Exercise 3, find the unit vector pointing in the direction of steepest ascent and the maximum rate of increase.

**Exercise 5 — Direction of steepest descent.** For the function in Exercise 3, find the direction of steepest descent at \((1,2)\).

**Exercise 6 — Angle between gradient and direction.** At a point, \(\|\nabla f\|=8\). A unit direction makes a \(60^\circ\) angle with the gradient. Compute the directional derivative.

**Exercise 7 — Orthogonality to level curves.** Given \(f(x,y)=x^2+4y^2\). Compute the gradient at \((1,1)\) and state a normal vector to the level curve through that point.

**Exercise 8 — Chain rule.** Given \(f(x,y)=xy\), \(x(t)=t^2\), \(y(t)=3t\). Compute \(df/dt\) at \(t=1\).

**Exercise 9 — Gradient descent.** Given \(f(x,y)=x^2+2y^2\), initial point \((2,1)\), and learning rate \(\eta=0.1\). Compute one gradient descent update step and the new function value.

**Exercise 10 — Stationary point.** Given \(f(x,y)=x^2-y^2\). Compute the gradient at the origin and explain why the origin is not a local extremum.

**Exercise 11 — Constraint.** We want to maximize \(f(x,y)=x\) on the circle \(x^2+y^2=1\). Write the Lagrange condition and determine the maximum point.

**Exercise 12 — Finite differences.** Write the central difference formula to approximate \(f_x(x,y)\), and state one reason why choosing \(h\) too small makes the result inaccurate.

**Suggested answers:**

1. \(f_x=6xy\), \(f_y=3x^2+3y^2\), so \(\nabla f=(6xy,3x^2+3y^2)^T\).
2. \(\nabla f(1,2)=(12,15)^T\).
3. \(\nabla f=(2x,2y)^T\), at \((1,2)\) it is \((2,4)^T\). Unit vector \(u=(3/5,4/5)\). Derivative \(=2(3/5)+4(4/5)=22/5\).
4. Direction of steepest ascent \(u=(1/\sqrt5,2/\sqrt5)\); maximum rate of increase \(\sqrt{2^2+4^2}=2\sqrt5\).
5. Direction of steepest descent \(u=(-1/\sqrt5,-2/\sqrt5)\).
6. \(D_uf=8\cos60^\circ=4\).
7. \(\nabla f=(2x,8y)^T\), at \((1,1)\) it is \((2,8)^T\); this is a normal vector to the level curve at the point.
8. \(z(t)=x(t)y(t)=3t^3\), so \(z'(1)=9\). One can verify via \(f_x=y=3\), \(f_y=x=1\), \(x'(1)=2\), \(y'(1)=3\): \(3(2)+1(3)=9\).
9. \(\nabla f(2,1)=(4,4)^T\). New point \((1.6,0.6)\); \(f=1.6^2+2(0.6)^2=3.28\).
10. \(\nabla f(0,0)=(0,0)\). Along the \(x\)-axis, the function is positive; along the \(y\)-axis, the function is negative, so the origin is a saddle point.
11. \((1,0)=\lambda(2x,2y)\), combined with \(x^2+y^2=1\) gives stationary points \((1,0)\) and \((-1,0)\); maximum at \((1,0)\).
12. \(f_x(x,y)\approx[f(x+h,y)-f(x-h,y)]/(2h)\). If \(h\) is too small, rounding error and subtraction of two nearly equal numbers can dominate.

## 21. Learning summary

The gradient of a differentiable multivariable function is the vector of partial derivatives:

\[
\nabla f=
\begin{bmatrix}
f_{x_1}\\
\vdots\\
f_{x_n}
\end{bmatrix}.
\]

For a unit vector \(u\), the directional derivative is:

\[
D_uf=\nabla f^Tu.
\]

The Cauchy–Schwarz inequality shows that the directional derivative attains its maximum when \(u\) points in the same direction as the gradient. Therefore:

\[
u_{\max}=\frac{\nabla f}{\|\nabla f\|},
\qquad
\max_{\|u\|=1}D_uf=\|\nabla f\|.
\]

The gradient is also perpendicular to level curves at regular points, is the central component of the chain rule, and provides the update direction for gradient ascent/descent algorithms. When the gradient is 0, further analysis is needed to determine the nature of the stationary point.

In computer science, the gradient helps optimize loss functions, analyze sensitivity, model scalar fields, and control quantities depending on multiple inputs. When applying it, normalize direction vectors when rate per unit distance is needed, clearly specify the norm being used, choose an appropriate update step, and do not deduce extrema solely from the condition that the gradient is 0.
