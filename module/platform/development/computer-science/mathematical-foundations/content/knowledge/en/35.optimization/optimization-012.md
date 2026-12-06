# Newton's method and second-order curvature

Newton's method is a second-order optimization method. At each step, it uses the gradient to know in which direction the function is changing, while also using the Hessian matrix to measure curvature and adjust the step length along each direction. Therefore, Newton's method typically progresses rapidly when close to the optimal solution and the Hessian is positive definite.

The idea comes from replacing the objective function with a second-order Taylor model around the current point, then finding the minimizer of that model. The update step is determined by solving a system of linear equations. For a quadratic function with a positive definite Hessian, Newton's method finds the optimal solution in a single step if solved exactly. For nonlinear functions, the method can converge very quickly near the solution, but the pure Newton step does not always decrease the function; line search, damping, and trust region methods are used to control this behavior.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic connects multivariable derivatives, the Hessian matrix, systems of linear equations, and optimization. The lesson derives the Newton formula, explains the role of curvature, analyzes convergence conditions, and presents implementation strategies for convex, nonconvex, and constrained problems.

## 1. Unconstrained optimization problem

Consider the objective function:

\[
f:\mathbb R^n\to\mathbb R
\]

We need to find:

\[
\boxed{\min_{\mathbf x\in\mathbb R^n} f(\mathbf x)}
\]

If \(f\) is differentiable and \(\mathbf x^*\) is a local minimum in the interior of the domain, the first-order necessary condition is:

\[
\boxed{\nabla f(\mathbf x^*)=\mathbf0}
\]

A point satisfying this condition is called a stationary point. Not every stationary point is a minimum: it may be a maximum, a saddle point, or a degenerate point requiring further analysis.

If \(f\) is twice differentiable, the Hessian matrix:

\[
H_f(\mathbf x)=\nabla^2 f(\mathbf x)
\]

describes the second-order curvature. At a stationary point:

- A positive definite Hessian is a sufficient condition for a strict local minimum.
- A negative definite Hessian is a sufficient condition for a strict local maximum.
- An indefinite Hessian indicates that there are directions curving upward and directions curving downward, so the stationary point is a saddle point.
- A semidefinite Hessian may not be sufficient to classify the point.

Newton's method uses the gradient and Hessian to generate a sequence of points \(\mathbf x_0,\mathbf x_1,\ldots\) aimed at approaching an appropriate stationary point.

## 2. Second-order Taylor approximation

At the current point \(\mathbf x\), consider a displacement step \(\mathbf p\). If \(f\) has continuous second-order derivatives, we have the approximation:

\[
f(\mathbf x+\mathbf p)
\approx
f(\mathbf x)+\nabla f(\mathbf x)^T\mathbf p
+\frac12\mathbf p^TH_f(\mathbf x)\mathbf p
\]

Set:

\[
\mathbf g=\nabla f(\mathbf x),\qquad H=H_f(\mathbf x)
\]

The quadratic model is:

\[
\boxed{
m_{\mathbf x}(\mathbf p)
=f(\mathbf x)+\mathbf g^T\mathbf p
+\frac12\mathbf p^TH\mathbf p
}
\]

This model replaces the nonlinear function with a simpler quadratic function in a neighborhood of the current point.

- The term \(\mathbf g^T\mathbf p\) describes the linear change.
- The term \(\frac12\mathbf p^TH\mathbf p\) describes the effect of curvature.
- The Taylor remainder reflects the discrepancy between the true function and the local model.

Newton chooses \(\mathbf p\) by minimizing this quadratic model.

## 3. Deriving the Newton step

The gradient of the model with respect to \(\mathbf p\) is:

\[
\nabla_{\mathbf p}m_{\mathbf x}(\mathbf p)=\mathbf g+H\mathbf p
\]

Stationarity condition of the model:

\[
\mathbf g+H\mathbf p=\mathbf0
\]

Hence:

\[
H\mathbf p_N=-\mathbf g
\]

If \(H\) is invertible:

\[
\boxed{\mathbf p_N=-H^{-1}\mathbf g}
\]

This is the Newton direction. Basic update:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k-H_f(\mathbf x_k)^{-1}\nabla f(\mathbf x_k)
}
\]

In numerical implementations, one usually solves the system:

\[
\boxed{
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
}
\]

instead of computing the inverse matrix explicitly. Solving the system is generally cheaper and more numerically stable.

### 3.1. Single-variable case

For a function \(f:\mathbb R\to\mathbb R\), the gradient is the derivative \(f'(x)\), and the Hessian is \(f''(x)\). The Newton formula becomes:

\[
\boxed{
x_{k+1}=x_k-\frac{f'(x_k)}{f''(x_k)}
}
\]

The formula requires \(f''(x_k)\ne0\). If the second derivative is 0 or very close to 0, the step can be undefined or have a very large magnitude.

### 3.2. Multivariable case

With \(n\) variables, the Hessian is an \(n\times n\) matrix containing the second-order partial derivatives. The Newton system has \(n\) unknowns:

\[
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
\]

Off-diagonal entries represent interactions between variables. Thus Newton does not optimize each variable independently; it simultaneously accounts for the combined effect of directions.

## 4. Role of curvature in the update step

The gradient only indicates the direction of steepest ascent. The negative gradient is a local descent direction, but the gradient does not tell us whether the function curves strongly or weakly along each direction.

The Hessian supplies that information. If the Hessian is positive definite, we can decompose:

\[
H=Q\Lambda Q^T
\]

with \(Q\) orthogonal and:

\[
\Lambda=\operatorname{diag}(\lambda_1,\ldots,\lambda_n),
\qquad \lambda_i>0
\]

In the coordinate system of the eigenvectors, the Newton step is scaled according to the curvature of each direction:

\[
\mathbf p_N=-Q\Lambda^{-1}Q^T\mathbf g
\]

Along a direction with large curvature \(\lambda_i\), the step component is divided by a large number and is therefore smaller. Along a direction with small curvature, the step component can be larger.

Because of this, Newton's method can adapt the shape of the step to fit narrow, elongated valleys where gradient descent might zigzag.

### 4.1. Newton as a preconditioned gradient

If \(H\succ0\), the Newton direction has the form:

\[
\mathbf p_N=-H^{-1}\mathbf g
\]

One can view \(H^{-1}\) as a transformation that rescales the gradient according to the local geometry of the function. When \(H\) is close to a scalar multiple of the identity matrix, the Newton step is nearly in the same direction as the negative gradient. When curvature differs greatly across directions, the rescaling by \(H^{-1}\) becomes important.

### 4.2. Predicted decrease of the quadratic model

With the exact Newton step \(H\mathbf p_N=-\mathbf g\), the change in the model is:

\[
\begin{aligned}
m_{\mathbf x}(\mathbf p_N)-m_{\mathbf x}(\mathbf0)
&=\mathbf g^T\mathbf p_N
+\frac12\mathbf p_N^TH\mathbf p_N\\
&=\frac12\mathbf g^T\mathbf p_N
\end{aligned}
\]

If \(H\succ0\) and \(\mathbf g\ne\mathbf0\), we have:

\[
\mathbf g^T\mathbf p_N
=-\mathbf g^TH^{-1}\mathbf g<0
\]

so the model predicts that the function will decrease.

The predicted decrease is:

\[
\boxed{
-\frac12\mathbf g^TH^{-1}\mathbf g
}
\]

This is a result of the quadratic model; the true function still needs to be evaluated after trying the step.

## 5. When is the Newton direction a descent direction?

A direction \(\mathbf p\) is a descent direction at \(\mathbf x\) if:

\[
\nabla f(\mathbf x)^T\mathbf p<0
\]

For the Newton step:

\[
\mathbf p_N=-H^{-1}\mathbf g
\]

we have:

\[
\mathbf g^T\mathbf p_N=-\mathbf g^TH^{-1}\mathbf g
\]

If the Hessian is positive definite, then \(H^{-1}\) is also positive definite. Thus for \(\mathbf g\ne\mathbf0\):

\[
\boxed{\mathbf g^T\mathbf p_N<0}
\]

The Newton direction is a descent direction.

If the Hessian is indefinite, the expression above may be positive, negative, or zero. The pure Newton direction is then not guaranteed to be a descent direction.

If the Hessian is singular, the Newton system may have no solution or infinitely many solutions. If the Hessian is nearly singular, the computed step can be very large and sensitive to errors.

This is why practical optimization algorithms usually check curvature and use line search, damping, or trust region methods.

## 6. Newton for quadratic functions: one-step convergence

Consider the function:

\[
f(\mathbf x)=\frac12\mathbf x^TQ\mathbf x-\mathbf b^T\mathbf x+c
\]

with \(Q\) symmetric positive definite.

Gradient:

\[
\nabla f(\mathbf x)=Q\mathbf x-\mathbf b
\]

Hessian:

\[
H_f(\mathbf x)=Q
\]

The Newton step solves:

\[
Q\mathbf p=-(Q\mathbf x-\mathbf b)
\]

which yields:

\[
\mathbf p=-\mathbf x+Q^{-1}\mathbf b
\]

Therefore:

\[
\boxed{\mathbf x+\mathbf p=Q^{-1}\mathbf b}
\]

This is precisely the optimal solution. Because the second-order Taylor model coincides with the true function, one exact Newton step reaches the solution from any starting point.

### 6.1. Numerical example

Consider:

\[
f(x,y)=x^2+2y^2-2x-8y
\]

Gradient:

\[
\nabla f(x,y)=
\begin{bmatrix}
2x-2\\
4y-8
\end{bmatrix}
\]

Hessian:

\[
H=
\begin{bmatrix}
2&0\\
0&4
\end{bmatrix}
\]

The zero-gradient condition gives:

\[
x=1,\qquad y=2
\]

Choose the starting point \(\mathbf x_0=(0,0)^T\). Then:

\[
\mathbf g_0=
\begin{bmatrix}-2\\-8\end{bmatrix}
\]

The Newton step solves:

\[
\begin{bmatrix}
2&0\\0&4
\end{bmatrix}
\begin{bmatrix}p_x\\p_y\end{bmatrix}
=
\begin{bmatrix}2\\8\end{bmatrix}
\]

so:

\[
\mathbf p_0=
\begin{bmatrix}1\\2\end{bmatrix}
\]

Update:

\[
\mathbf x_1=\mathbf x_0+\mathbf p_0
=\begin{bmatrix}1\\2\end{bmatrix}
\]

We reach the optimal solution after just one step.

## 7. Newton example for a nonlinear single-variable function

Consider:

\[
f(x)=x^4-2x^2
\]

Derivatives:

\[
f'(x)=4x^3-4x,\qquad
f''(x)=12x^2-4
\]

Newton step:

\[
x_{k+1}
=x_k-\frac{4x_k^3-4x_k}{12x_k^2-4}
\]

The stationary points satisfy:

\[
4x(x^2-1)=0
\]

so:

\[
x=0,\quad x=1,\quad x=-1
\]

Second derivative:

\[
f''(0)=-4<0
\]

so \(x=0\) is a local maximum. Meanwhile:

\[
f''(1)=f''(-1)=8>0
\]

so \(x=\pm1\) are local minima.

This example shows that Newton solves the equation \(f'(x)=0\), but does not automatically distinguish which solution is a minimum. One must check the sign of the Hessian or have a suitable mechanism for selecting stationary points.

Depending on the starting point, Newton may converge to a maximum or a saddle point; an algorithm that finds stationary points is not synonymous with an algorithm guaranteed to find a global minimum.

## 8. How can pure Newton fail?

There are several situations where the Newton step is unsuitable:

- The Hessian is indefinite, so the Newton direction may not be a descent direction.
- The Hessian is singular, so the linear system does not have a unique solution.
- The Hessian is nearly singular, making the Newton step excessively large.
- The current point is far from the solution, so the second-order Taylor model may not describe the function well.
- The function has multiple stationary points, so the result depends on the starting point.
- The function is not smooth enough or the second derivative is unstable.

For example, the function:

\[
f(x)=x^4
\]

has a global minimum at \(x=0\), but:

\[
f'(x)=4x^3,\qquad f''(x)=12x^2
\]

For \(x\ne0\), Newton gives:

\[
x_{k+1}
=x_k-\frac{4x_k^3}{12x_k^2}
=\frac23x_k
\]

The method still approaches 0, but only converges linearly with rate \(2/3\), not quadratically. At the solution \(x=0\), the Hessian equals 0 and is not invertible.

This example shows that the positive definite Hessian condition at the solution is important for standard quadratic convergence guarantees.

## 9. Line search: choosing the step length

Instead of always updating with the full Newton step, we use:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k+\alpha_k\mathbf p_k
}
\]

with \(0<\alpha_k\le1\).

\(\alpha_k\) is called the step length. If \(\alpha_k=1\), we take the full Newton step. If \(0<\alpha_k<1\), we move only a fraction of the step.

Line search chooses \(\alpha_k\) so that the objective function decreases sufficiently.

### 9.1. Armijo condition

For a descent direction \(\mathbf p_k\), the Armijo condition is:

\[
\boxed{
f(\mathbf x_k+\alpha_k\mathbf p_k)
\le
f(\mathbf x_k)
+c_1\alpha_k\nabla f(\mathbf x_k)^T\mathbf p_k
}
\]

where \(0<c_1<1\), usually chosen to be a small value.

Because the inner product of the gradient and descent direction is negative, the right-hand side is strictly smaller than \(f(\mathbf x_k)\). This condition requires the actual decrease to be sufficiently large compared to the linearly predicted decrease.

One way to find a step is backtracking:

1. Start with \(\alpha=1\).
2. If the Armijo condition is not satisfied, replace \(\alpha\leftarrow\beta\alpha\), with \(0<\beta<1\).
3. Repeat until the condition is satisfied.
4. Update the point.

### 9.2. Wolfe conditions

The Wolfe conditions add a requirement on the slope at the new point. For \(0<c_1<c_2<1\):

\[
f(\mathbf x+\alpha\mathbf p)
\le
f(\mathbf x)+c_1\alpha\nabla f(\mathbf x)^T\mathbf p
\]

and:

\[
\nabla f(\mathbf x+\alpha\mathbf p)^T\mathbf p
\ge
c_2\nabla f(\mathbf x)^T\mathbf p
\]

The second condition avoids choosing a step that is too short in certain methods. Strong Wolfe replaces the slope condition with a tighter absolute-value condition.

Line search helps control actual decrease, but does not by itself guarantee convergence to a global minimum if the function is nonconvex or other assumptions are not satisfied.

## 10. Damping and modified Newton

A simple way to control the step is using a damping factor:

\[
\boxed{
\mathbf x_{k+1}
=\mathbf x_k+\alpha_k\mathbf p_N,
\qquad 0<\alpha_k\le1
}
\]

If the full step is too aggressive, choose a smaller \(\alpha_k\). When close to the solution and the local model is accurate, it can be increased toward 1 to take advantage of Newton's convergence rate.

Another way is modifying the Hessian:

\[
\boxed{
(H+\lambda I)\mathbf p=-\mathbf g
}
\]

with \(\lambda>0\). When \(H+\lambda I\) is positive definite, the system solution produces a descent direction provided \(\mathbf g\ne0\).

Increasing \(\lambda\) makes the step more conservative; decreasing \(\lambda\) brings the method closer to pure Newton. This modification is related to Levenberg–Marquardt in nonlinear least squares problems.

One should not choose \(\lambda\) arbitrarily and assume the system is already positive definite. For a Hessian with negative eigenvalues of large magnitude, one must choose a sufficiently large shift or use an appropriate modification method.

## 11. Trust region: bounding the region of trust

Line search chooses a length along an existing direction. Trust region sets a limit on the step magnitude and only trusts the Taylor model within a region around the current point.

Quadratic model:

\[
m_k(\mathbf p)
=f(\mathbf x_k)+\mathbf g_k^T\mathbf p
+\frac12\mathbf p^TH_k\mathbf p
\]

Trust region subproblem:

\[
\boxed{
\min_{\|\mathbf p\|\le\Delta_k}m_k(\mathbf p)
}
\]

Where \(\Delta_k>0\) is the trust-region radius.

After computing the trial step \(\mathbf p_k\), compare the actual reduction with the reduction predicted by the model:

\[
\boxed{
\rho_k=
\frac{
f(\mathbf x_k)-f(\mathbf x_k+\mathbf p_k)
}{
m_k(\mathbf0)-m_k(\mathbf p_k)
}
}
\]

Interpretation:

- \(\rho_k\) close to 1: the model predicts well, so the trust region can be expanded.
- \(\rho_k\) positive but small: the model prediction is inaccurate, so the region should be shrunk.
- \(\rho_k\le0\): the step does not improve the function; usually the region must be shrunk or the step rejected.

Trust region methods can handle indefinite Hessians or unreliable local models better. Trust region algorithms solve a radius-constrained subproblem instead of directly using an unrestricted Newton solution.

## 12. Newton for nonconvex problems

In nonconvex problems, the Hessian may have both positive and negative eigenvalues. In that case, the Newton step can move in a direction that increases the model.

Some ways to handle this:

### 12.1. Hessian shifting

Choose \(\lambda\) large enough so that:

\[
H+\lambda I\succ0
\]

then solve:

\[
(H+\lambda I)\mathbf p=-\mathbf g
\]

This is a way to construct a more convex quadratic model around the current point. Choosing \(\lambda\) can be based on the smallest eigenvalue, an adaptive rule, or a trust region strategy.

### 12.2. Spectral modification

Decompose:

\[
H=Q\Lambda Q^T
\]

then replace eigenvalues that are too small or negative with thresholded positive values:

\[
\widetilde\lambda_i=\max(\lambda_i,\epsilon)
\]

Construct the modified Hessian:

\[
\widetilde H=Q\widetilde\Lambda Q^T
\]

and use \(\widetilde H\) to determine the step. This method alters the curvature model, so one needs to evaluate the decrease of the true function.

### 12.3. Finding negative curvature directions

If the Hessian has negative eigenvalues, there exists a direction \(\mathbf v\) such that:

\[
\mathbf v^TH\mathbf v<0
\]

This can indicate that the current point is a saddle point or that the local model is nonconvex. Some algorithms use negative curvature directions to escape saddle points rather than trying to solve the Newton system as if the Hessian were positive definite.

## 13. Convergence conditions of Newton's method

Newton's method has no global convergence guarantee from the update formula alone. The fastest convergence rate is usually stated under local assumptions.

A typical set of assumptions:

- \(f\) has continuous second-order derivatives near the solution \(\mathbf x^*\).
- \(\nabla f(\mathbf x^*)=\mathbf0\).
- The Hessian \(H_f(\mathbf x^*)\) is positive definite.
- The Hessian varies sufficiently regularly near the solution, such as being Lipschitz.
- The starting point is sufficiently close to \(\mathbf x^*\).
- The Newton system is solved to an appropriate accuracy.

Then pure Newton with a full step can converge quadratically:

\[
\boxed{
\|\mathbf x_{k+1}-\mathbf x^*\|
\le C\|\mathbf x_k-\mathbf x^*\|^2
}
\]

for some constant \(C>0\) in a suitable neighborhood.

Quadratic convergence means that once sufficiently close to the solution, the error at the next step is proportional to the square of the current error. The number of accurate digits can grow rapidly across iterations.

### 13.1. Distinguishing local and global convergence

- **Local convergence:** guaranteed when the starting point is sufficiently close to the solution and local conditions are satisfied.
- **Global convergence:** the algorithm can start from a broader domain and still reach an appropriate solution under global assumptions.

Line search and trust region help increase global reliability, though specific guarantees still require assumptions such as smoothness, boundedness below, appropriate domain conditions, or convexity.

### 13.2. Convex functions and global minima

If \(f\) is convex on a convex domain, every stationary point is a global minimum. If \(f\) is strictly convex, the global minimum, if it exists, is unique.

Newton's method does not create convexity by itself. A positive definite Hessian at a single point only provides local information; to conclude that a twice-differentiable function is convex over the whole domain, the Hessian must be positive semidefinite at every point in the convex domain.

## 14. Stopping criteria

A practical Newton algorithm needs to determine when to stop. Some commonly used criteria:

### 14.1. Gradient norm

Stop when:

\[
\boxed{
\|\nabla f(\mathbf x_k)\|_2\le\varepsilon_g
}
\]

A small gradient indicates the point is close to satisfying the first-order stationary condition. However, a small gradient does not by itself guarantee that it is a minimum.

### 14.2. Step length

Stop when:

\[
\|\mathbf p_k\|_2\le\varepsilon_x(1+\|\mathbf x_k\|_2)
\]

A very small step indicates that updates barely change the iterate. However, small steps can also occur due to heavy damping or poor numerical conditioning.

### 14.3. Function change

Stop when:

\[
|f(\mathbf x_{k+1})-f(\mathbf x_k)|
\le\varepsilon_f(1+|f(\mathbf x_k)|)
\]

A small decrease does not necessarily mean a good optimum has been reached; it must be combined with the gradient and condition checks.

### 14.4. Newton decrement

When \(H\succ0\), define the squared Newton decrement:

\[
\boxed{
\lambda_N^2=\mathbf g^TH^{-1}\mathbf g
}
\]

This quantity relates to the predicted decrease of the quadratic model. In certain special classes of functions, such as self-concordant functions, the Newton decrement can be used to bound the distance to optimality. For general functions, avoid interpreting it as a universal guarantee without the corresponding assumptions.

## 15. Constrained Newton's method

This lesson focuses on unconstrained optimization. When constraints are present, the Newton step must respect feasibility conditions.

Consider a problem with linear equality constraints:

\[
\min_{\mathbf x} f(\mathbf x)
\quad\text{subject to}\quad C\mathbf x=\mathbf d
\]

The first-order optimality conditions are written using Lagrange multipliers \(\boldsymbol\nu\):

\[
\nabla f(\mathbf x)+C^T\boldsymbol\nu=\mathbf0
\]

\[
C\mathbf x-\mathbf d=\mathbf0
\]

A Newton system for the KKT conditions has block form:

\[
\boxed{
\begin{bmatrix}
H&C^T\\
C&0
\end{bmatrix}
\begin{bmatrix}
\mathbf p\\
\Delta\boldsymbol\nu
\end{bmatrix}
=
-
\begin{bmatrix}
\nabla f(\mathbf x)+C^T\boldsymbol\nu\\
C\mathbf x-\mathbf d
\end{bmatrix}
}
\]

where \(H\) is the Hessian of the Lagrangian with respect to \(\mathbf x\). This system simultaneously computes updates for the variables and the Lagrange multipliers.

With inequality constraints, active-set, barrier, or interior-point methods are typically needed. One cannot simply apply the unconstrained Newton formula and ignore feasibility.

## 16. Computational cost and implementation

A Newton step requires computing the gradient, the Hessian, and solving a linear system.

With \(n\) variables:

- The gradient has \(n\) components.
- The full Hessian has \(n^2\) entries.
- Storing a dense Hessian requires \(O(n^2)\) memory.
- Cholesky or LU factorization of a dense matrix typically costs on the order of \(O(n^3)\).
- Solving the system after factorization can be considerably cheaper than the initial factorization.

### 16.1. Cholesky when the Hessian is positive definite

If \(H\succ0\), we can factorize:

\[
H=LL^T
\]

with \(L\) lower triangular. Solve:

\[
LL^T\mathbf p=-\mathbf g
\]

via two steps of forward and backward substitution. Cholesky is generally more efficient than general LU for symmetric positive definite matrices.

### 16.2. Sparse Hessians

In many models, each variable interacts with only a few other variables. The Hessian can then be sparse. Exploiting sparse structure reduces memory and factorization cost.

However, factorization can introduce additional nonzero entries (fill-in). Variable ordering affects the amount of fill-in and performance.

### 16.3. Hessian-vector product

When the number of variables is very large, one can avoid storing the Hessian by computing:

\[
H(\mathbf x)\mathbf v
\]

for vectors \(\mathbf v\). Newton-CG methods use Hessian-vector products inside Krylov algorithms to approximate the Newton step.

This approach is suitable when the Hessian is dense, yet Hessian-vector products can be computed efficiently using automatic differentiation or model structure.

### 16.4. Inexact linear solves

It is not always necessary to solve:

\[
H\mathbf p=-\mathbf g
\]

to high accuracy at every iteration. Inexact Newton allows using an approximate solution if the residual:

\[
\mathbf r=H\mathbf p+\mathbf g
\]

is controlled appropriately. When far from the solution, solving the system too accurately can be wasteful; when close to the solution, higher accuracy may be needed to achieve fast convergence.

## 17. Comparing Newton with gradient descent and quasi-Newton

| Method | Information used | Characteristics |
|---|---|---|
| Gradient descent | Gradient | Each step is relatively cheap, requires choosing a learning rate |
| Newton | Gradient and Hessian | Scales step by curvature, higher cost per step |
| Quasi-Newton (BFGS, L-BFGS) | Gradient and inverse Hessian approximation | Avoids computing the full Hessian, balances cost and speed |
| Gauss–Newton | Jacobian of residuals and least-squares structure | Approximates the Hessian, useful for least squares |

Gradient descent can be suitable for very large problems when the gradient is easy to compute and the Hessian is too expensive. Newton is often effective when the number of variables is moderate, the Hessian system is solvable, and high accuracy near the solution is needed.

BFGS updates a curvature approximation from gradients across multiple iterations. L-BFGS stores only a few recent pairs of information to reduce memory, making it suitable for larger problems.

## 18. Procedure for applying Newton's method

When solving an optimization problem, one can follow this sequence:

1. **Define the objective function and domain:** specify variables, domain, and constraints if any.
2. **Compute the gradient:** determine the first-order stationarity condition.
3. **Compute the Hessian:** take second-order partial derivatives and check symmetry when smoothness conditions hold.
4. **Choose a starting point:** the initial point affects convergence and which solution the algorithm finds.
5. **Analyze curvature:** check whether the Hessian is positive definite, singular, or indefinite.
6. **Compute the direction:** solve \(H\mathbf p=-\mathbf g\), using an appropriate factorization.
7. **Check descent direction:** if \(\mathbf g^T\mathbf p\ge0\), consider modifying the Hessian or choosing another direction.
8. **Choose step length:** use a full step, damping, line search, or trust region.
9. **Update:** \(\mathbf x_{k+1}=\mathbf x_k+\alpha_k\mathbf p_k\).
10. **Check stopping criteria:** inspect gradient, step, function change, and residual.
11. **Verify the point type:** check the Hessian at the solution to distinguish minima, maxima, or saddle points.
12. **Report:** state the number of iterations, stopping criteria, function value, gradient norm, and limitations of the result.

### 18.1. Newton pseudocode with line search

~~~text
newton_minimize(f, x, tolerance, max_iterations):
    for k in 0..max_iterations-1:
        g = gradient(f, x)
        H = hessian(f, x)

        if norm(g) <= tolerance:
            return x

        solve H * p = -g

        if dot(g, p) >= 0:
            p = choose_descent_direction(H, g)

        alpha = 1
        while f(x + alpha * p) >
              f(x) + c1 * alpha * dot(g, p):
            alpha = beta * alpha

        x = x + alpha * p

    return x
~~~

Where \(0<\beta<1\) is the step shrinkage factor and \(0<c_1<1\) is the Armijo constant. The descent-direction selection function must be implemented using a method with appropriate guarantees, such as Hessian shifting or trust region; it should not be replaced arbitrarily without checking.

## 19. Common mistakes

1. **Confusing solving \(\nabla f=0\) with finding a minimum:** Newton can converge to a maximum or a saddle point.
2. **Computing the Hessian inverse explicitly:** solve the linear system \(H\mathbf p=-\mathbf g\) instead.
3. **Assuming the Hessian is always positive definite:** nonconvex functions can have indefinite Hessians.
4. **Using a full step at every iteration:** far from the solution, the Newton step can increase the function.
5. **Ignoring singular or nearly singular Hessians:** the system may be unsolvable or produce a huge step.
6. **Confusing local convergence rate with global guarantees:** quadratic convergence requires the starting point to be sufficiently close along with smoothness and nonsingularity assumptions.
7. **Using only the gradient as a stopping criterion:** curvature also needs to be checked to verify the type of stationary point.
8. **Using line search when the direction is not a descent direction:** the Armijo condition requires a direction with a negative gradient–direction inner product.
9. **Shifting the Hessian without checking the shift:** the regularization parameter must be large enough to create a suitable model.
10. **Confusing trust region with line search:** trust region bounds the model optimization region; line search chooses a step length along a fixed direction.
11. **Ignoring constraints:** constrained problems require KKT conditions or specialized methods.
12. **Not monitoring the residual of the Newton system:** an approximate linear solution can give a bad step if the system is ill-conditioned.
13. **Storing a dense Hessian for large problems:** consider sparse Hessians, HVP, or quasi-Newton methods.
14. **Concluding a global minimum from a positive definite Hessian at one point:** convexity over the entire domain or another global argument is required.

## 20. Self-check exercises

**Exercise 1.** Write the Newton step formula for a single-variable function.

**Answer:**

\[
x_{k+1}=x_k-\frac{f'(x_k)}{f''(x_k)}
\]

when \(f''(x_k)\ne0\).

**Exercise 2.** Write the linear system determining the Newton step for a multivariable function.

**Answer:**

\[
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
\]

and update \(\mathbf x_{k+1}=\mathbf x_k+\mathbf p_k\) if taking the full step.

**Exercise 3.** Why does a positive definite Hessian make the Newton direction a descent direction?

**Answer:** Because:

\[
\nabla f(\mathbf x)^T\mathbf p_N
=-\nabla f(\mathbf x)^TH^{-1}\nabla f(\mathbf x)<0
\]

when the gradient is nonzero and \(H\succ0\).

**Exercise 4.** For a quadratic function with a positive definite Hessian, how many steps does exact Newton need to reach the optimal solution?

**Answer:** One step, because the second-order Taylor model coincides with the true function.

**Exercise 5.** What is line search used for?

**Answer:** To choose a step length that ensures the actual decrease matches the predicted decrease adequately, for example via the Armijo condition.

**Exercise 6.** How does trust region differ from line search?

**Answer:** Trust region bounds the step length within a region where the local model is trusted; line search chooses a step length along an already determined direction.

**Exercise 7.** Does Newton always find a minimum?

**Answer:** No. The method can converge to a maximum or a saddle point because it solves the zero-gradient condition; one must analyze the Hessian and use appropriate mechanisms.

**Exercise 8.** State a typical set of conditions for local quadratic convergence.

**Answer:** The function has a Lipschitz Hessian near the solution, the Hessian at the solution is positive definite, and the starting point is sufficiently close to the solution so that the full Newton step lies in the convergence region.

**Exercise 9.** How is the Newton decrement defined when the Hessian is positive definite?

**Answer:**

\[
\lambda_N^2=\mathbf g^TH^{-1}\mathbf g
\]

It measures the predicted decrease under the quadratic model and has stronger interpretations in certain function classes with additional assumptions.

**Exercise 10.** If the Hessian is indefinite, how can the Newton step be handled?

**Answer:** One can use line search with an appropriate descent direction, trust region, Hessian shifting, or spectral modification to construct a suitable model.

**Exercise 11.** Why should \(H^{-1}\) not be computed explicitly at every iteration?

**Answer:** Solving the linear system is usually cheaper and more stable; computing the full inverse creates extra work and can amplify numerical errors.

## Conclusion

Newton's method finds an update step by minimizing the second-order Taylor model around the current point:

\[
H_f(\mathbf x_k)\mathbf p_k=-\nabla f(\mathbf x_k)
\]

The Hessian describes curvature along each direction and scales the step differently according to its eigenvalues. With a positive definite Hessian, the Newton direction is a descent direction; for positive definite quadratic functions, the method finds the optimal solution in one step if solved exactly.

For nonlinear functions, Newton's method has a quadratic convergence rate once sufficiently close to the solution and when smoothness and nonsingularity assumptions are met. Far from the solution or in nonconvex problems, the pure step can fail. Line search, damping, trust region, and Hessian modifications help control the step and handle unfavorable curvature.

In implementation, solve linear systems instead of computing explicit inverses, check the Hessian and descent direction, choose appropriate stopping criteria, and distinguish local convergence from global guarantees. These principles help effectively leverage curvature information in optimization and scientific computing problems.
