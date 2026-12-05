# Gradient descent, step-size selection, and stopping criteria

Gradient descent is an iterative method for minimizing a differentiable objective function. At each iteration, the algorithm computes the gradient at the current iterate and moves in the negative gradient direction. Two decisions that directly affect the behavior of the algorithm are the **update direction** and the **step size**. The negative gradient direction indicates the direction of steepest descent at the current point; the step size determines how far we move along that direction.

If the step is too large, the objective function may increase, or the algorithm may oscillate or become unstable. If the step is too small, progress can be very slow. The algorithm also needs a reasonable stopping criterion: stopping too early may leave a large error, while running too long may spend resources for negligible improvement. Therefore, choosing the step size and stopping criteria is a core part of implementing optimization via gradient descent.

This lesson belongs to the **Optimization** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Write the gradient descent update rule and explain the roles of the gradient, descent direction, and step size.
- Distinguish the search direction from the step size (learning rate).
- Use the descent lemma to determine a sufficiently small step-size condition for functions with Lipschitz gradients.
- Compare fixed step sizes, line search, decaying step schedules, and adaptive step-size methods.
- Apply the Armijo condition and understand the purpose of the Wolfe conditions.
- Explain the effects of curvature, condition number, and variable scaling on step-size selection.
- Choose stopping criteria based on gradient norm, iterate displacement, objective value change, residuals, and computational budget.
- Distinguish numerical stopping criteria from a proof that a solution is globally optimal.
- Adapt stopping criteria for constrained problems and stochastic gradients.
- Read, implement, and test a gradient descent loop on numerical examples.

## 1. Problem formulation and update rule

Consider the minimization problem:

\[
\min_{x\in\mathbb R^n} f(x),
\]

where \(f:\mathbb R^n\to\mathbb R\) is differentiable. At the current point \(x_k\), the gradient:

\[
\nabla f(x_k)
\]

points in the direction of steepest ascent with respect to the Euclidean norm. Therefore, the negative gradient direction:

\[
p_k=-\nabla f(x_k)
\]

is the direction of steepest descent per unit distance, provided the gradient is nonzero.

The gradient descent rule:

\[
\boxed{
x_{k+1}=x_k-\alpha_k\nabla f(x_k)
}
\]

where:

- \(x_k\): the current iterate at iteration \(k\).
- \(\nabla f(x_k)\): the gradient at the current iterate.
- \(-\nabla f(x_k)\): the update direction.
- \(\alpha_k>0\): the step length, commonly called the learning rate or step size.

The gradient determines the direction; \(\alpha_k\) determines the distance traveled. These two factors play different roles.

### 1.1. Why does the negative gradient direction decrease the function locally?

For the direction \(p=-\nabla f(x)\), the directional derivative is:

\[
D_pf(x)=\nabla f(x)^Tp
=-\|\nabla f(x)\|_2^2.
\]

If \(\nabla f(x)\ne0\), this expression is negative. Therefore, for a sufficiently small positive step, the function decreases to first order:

\[
f(x-\alpha\nabla f(x))
\approx f(x)-\alpha\|\nabla f(x)\|_2^2.
\]

This is a local conclusion. It does not claim that every step \(\alpha>0\) decreases the function; when moving too far, the curvature of the function may cause the objective value to increase again.

### 1.2. Stationary points of gradient descent

If:

\[
\nabla f(x_k)=0,
\]

then the update step equals 0 for all \(\alpha_k\). Such a point is a first-order stationary point. It may be a minimum, a maximum, a saddle point, or another flat point. Gradient descent cannot classify stationary points by itself from this condition alone.

## 2. Step size and curvature of the function

A fixed step size is simple to implement, but one needs to understand step sizes that match the curvature of the function.

Consider the single-variable function:

\[
f(x)=\frac12x^2.
\]

The gradient is \(f'(x)=x\), so:

\[
x_{k+1}=x_k-\alpha x_k=(1-\alpha)x_k.
\]

- If \(0<\alpha<1\), the magnitude of \(x_k\) decreases monotonically toward 0.
- If \(\alpha=1\), the algorithm reaches the solution 0 in a single step.
- If \(1<\alpha<2\), the sign of \(x_k\) alternates at each step, but its magnitude still decreases.
- If \(\alpha=2\), the magnitude does not decrease.
- If \(\alpha>2\), the magnitude grows and the algorithm diverges, unless initialized right at the solution.

This example shows that a larger step is not always faster. Too large a step can overshoot the solution and amplify errors.

### 2.1. Fixed step size

Choose:

\[
\alpha_k=\alpha>0
\]

for all iterations. Advantages are simplicity, low cost, and reproducibility. A limitation is that a value suitable in one region may be too large or too small in another.

A fixed step size is usually suitable when:

- The scales of the variables and objective function are relatively stable.
- Curvature or the Lipschitz constant of the gradient can be estimated.
- Low per-iteration cost is desired.
- Convergence can be tested on representative data.

### 2.2. Iteration-varying step size

One can choose \(\alpha_k\) to vary with \(k\), for example decreasing according to a schedule. This is useful when wanting larger steps in the early stage to make fast progress and smaller steps later to refine the solution.

However, decaying the step too quickly can cause the algorithm to nearly stall before reaching the solution region. Decaying too slowly can cause oscillation around the solution or leave stochastic noise large.

## 3. Descent lemma for functions with Lipschitz gradients

A common condition used to analyze gradient descent is that the gradient of \(f\) is Lipschitz continuous with constant \(L>0\):

\[
\boxed{
\|\nabla f(x)-\nabla f(y)\|_2
\leq L\|x-y\|_2
}
\]

for all \(x,y\) in the domain under consideration.

This condition bounds the rate of change of the gradient, which corresponds to controlling curvature in an appropriate sense. For twice-differentiable functions, a sufficient condition is that the operator norm of the Hessian does not exceed \(L\) on that domain.

### 3.1. Descent lemma

If the gradient of \(f\) is \(L\)-Lipschitz, then:

\[
\boxed{
f(y)\leq f(x)+\nabla f(x)^T(y-x)
+\frac L2\|y-x\|_2^2.
}
\]

Substituting:

\[
y=x-\alpha\nabla f(x),
\]

we obtain:

\[
\begin{aligned}
f(x-\alpha\nabla f(x))
&\leq f(x)
-\alpha\|\nabla f(x)\|_2^2
+\frac L2\alpha^2\|\nabla f(x)\|_2^2\\
&=f(x)
-\alpha\left(1-\frac{L\alpha}{2}\right)
\|\nabla f(x)\|_2^2.
\end{aligned}
\]

Therefore:

\[
\boxed{
f(x_{k+1})
\leq f(x_k)
-\alpha_k\left(1-\frac{L\alpha_k}{2}\right)
\|\nabla f(x_k)\|_2^2.
}
\]

### 3.2. Step-size condition to guarantee descent

If:

\[
0<\alpha_k<\frac2L
\]

and the gradient is nonzero, the subtracted term is positive, so the lemma guarantees:

\[
f(x_{k+1})<f(x_k).
\]

A conservative and often convenient choice is:

\[
\boxed{0<\alpha_k\leq\frac1L.}
\]

Then:

\[
f(x_{k+1})
\leq f(x_k)
-\frac{\alpha_k}{2}\|\nabla f(x_k)\|_2^2.
\]

The condition \(0<\alpha<2/L\) is a sufficient condition for descent under the lemma above; it does not mean every step outside that interval fails for every function. It also does not by itself guarantee convergence to a global minimum if the function is nonconvex or other assumptions are not satisfied.

### 3.3. Proof sketch of the descent lemma

Set \(d=y-x\) and consider the single-variable function:

\[
\phi(t)=f(x+td),\qquad 0\leq t\leq1.
\]

By the chain rule:

\[
\phi'(t)=\nabla f(x+td)^Td.
\]

From the fundamental theorem of calculus:

\[
f(y)-f(x)
=\int_0^1\nabla f(x+td)^Td\,dt.
\]

Adding and subtracting \(\nabla f(x)\) inside the integral:

\[
\begin{aligned}
f(y)-f(x)
&=\nabla f(x)^Td\\
&\quad+\int_0^1
(\nabla f(x+td)-\nabla f(x))^Td\,dt.
\end{aligned}
\]

Applying Cauchy–Schwarz and Lipschitz continuity:

\[
\begin{aligned}
&|(\nabla f(x+td)-\nabla f(x))^Td|\\
&\leq
\|\nabla f(x+td)-\nabla f(x)\|_2\|d\|_2\\
&\leq Lt\|d\|_2^2.
\end{aligned}
\]

Integrating from 0 to 1 yields the bound \(L\|d\|_2^2/2\), which proves the lemma.

## 4. Choosing the step size from function structure

### 4.1. Quadratic functions

Consider:

\[
f(x)=\frac12x^TAx-b^Tx+c,
\]

with \(A\) symmetric positive definite. Gradient:

\[
\nabla f(x)=Ax-b.
\]

The Hessian equals \(A\). If the smallest and largest eigenvalues of \(A\) are respectively:

\[
0<\mu=\lambda_{\min}(A)
\leq\lambda_{\max}(A)=L,
\]

then the gradient is \(L\)-Lipschitz.

The condition:

\[
0<\alpha<\frac2L
\]

guarantees that gradient descent with a fixed step size converges to the unique solution in this positive definite quadratic case.

### 4.2. Effect of the condition number

The spectral condition number of a positive definite Hessian matrix is:

\[
\kappa=\frac{L}{\mu}.
\]

If \(\kappa\) is large, curvature differs sharply across different directions. Level sets can be elongated and narrow; gradient descent often zigzags across the valley and makes slow progress along directions of small curvature.

A large condition number is a sign that the problem is sensitive or harder to optimize. Variable scaling, preconditioning, or using second-order methods can improve speed.

### 4.3. Optimal step size for the quadratic model

For a positive definite quadratic function, the fixed step size:

\[
\alpha^\ast=\frac2{L+\mu}
\]

is the optimal choice with respect to the worst-case contraction factor of the gradient iteration in the appropriate norm. The corresponding contraction factor is:

\[
q=\frac{L-\mu}{L+\mu}
=\frac{\kappa-1}{\kappa+1}.
\]

When \(\kappa\) is close to 1, \(q\) is small and progress is fast. When \(\kappa\) is very large, \(q\) is close to 1 and progress is slow.

This formula is based on the assumption of a quadratic function with a symmetric positive definite Hessian and a constant step size. It should not be treated as a universal optimal formula for arbitrary nonlinear functions.

## 5. Numerical example with a fixed step size

Consider:

\[
f(x)=\frac12(x-3)^2.
\]

We have:

\[
f'(x)=x-3,\qquad L=1.
\]

Choose \(x_0=0\) and \(\alpha=0.5\), satisfying \(0<\alpha<2/L=2\).

Update:

\[
x_{k+1}=x_k-0.5(x_k-3).
\]

First iterations:

| \(k\) | \(x_k\) | \(f(x_k)\) |
|---:|---:|---:|
| 0 | 0 | 4.5 |
| 1 | 1.5 | 1.125 |
| 2 | 2.25 | 0.28125 |
| 3 | 2.625 | 0.0703125 |
| 4 | 2.8125 | 0.017578125 |

The optimal solution is \(x^\ast=3\), and the values steadily approach the solution. The position error halves at each iteration:

\[
|x_{k+1}-3|=0.5|x_k-3|.
\]

If \(\alpha=2.2\) is chosen, the step exceeds the guaranteed descent interval. Then the update factor is \(1-\alpha=-1.2\); the error alternates in sign and grows in magnitude at each iteration, so the algorithm diverges in this example.

## 6. Line search

Instead of fixing a step size in advance, **line search** finds a step length along the descent direction \(p_k\).

At \(x_k\), consider the single-variable function:

\[
\phi(\alpha)=f(x_k+\alpha p_k),
\qquad \alpha>0.
\]

For a descent direction:

\[
\nabla f(x_k)^Tp_k<0.
\]

Line search chooses an \(\alpha_k\) such that the step produces a sufficiently good decrease without needing to compute the exact minimizer of \(\phi\).

### 6.1. Exact line search

Exact line search chooses:

\[
\alpha_k=\arg\min_{\alpha\geq0}
f(x_k+\alpha p_k).
\]

This can be effective for some small problems or quadratic functions, but is often expensive because it requires solving a one-dimensional optimization problem at every iteration.

In practice, inexact line search usually balances reduction against function evaluation cost.

### 6.2. Armijo condition

The Armijo condition requires the actual reduction to achieve at least a fraction of the linearly predicted reduction:

\[
\boxed{
f(x_k+\alpha p_k)
\leq
f(x_k)+c_1\alpha\nabla f(x_k)^Tp_k
}
\]

with \(0<c_1<1\).

Since \(\nabla f(x_k)^Tp_k<0\), the right-hand side is strictly less than \(f(x_k)\). This condition rejects steps that do not achieve sufficient decrease according to the linear model.

For gradient descent \(p_k=-\nabla f(x_k)\):

\[
f(x_k-\alpha\nabla f(x_k))
\leq f(x_k)-c_1\alpha\|\nabla f(x_k)\|_2^2.
\]

### 6.3. Backtracking line search

Common backtracking procedure:

1. Choose an initial trial step \(\alpha_0>0\).
2. Choose a contraction factor \(\beta\in(0,1)\), usually less than 1.
3. Check the Armijo condition.
4. If the condition is not met, replace \(\alpha\leftarrow\beta\alpha\).
5. Repeat until the condition holds or a preset trial limit is reached.

Pseudocode:

~~~text
backtracking(f, grad, x, p, alpha0, beta, c1):
    alpha = alpha0

    while f(x + alpha * p) >
          f(x) + c1 * alpha * dot(grad(x), p):
        alpha = beta * alpha

    return alpha
~~~

For smooth functions and descent directions, sufficiently small steps typically satisfy Armijo. In implementations, one should set a maximum number of trials, check for finite function values, and handle the case where no valid step is found.

### 6.4. Wolfe conditions

The Wolfe conditions combine the Armijo decrease requirement with a curvature condition:

\[
\nabla f(x_k+\alpha p_k)^Tp_k
\geq c_2\nabla f(x_k)^Tp_k,
\]

where:

\[
0<c_1<c_2<1.
\]

The curvature condition prevents choosing a step that is too short when the directional derivative is still strongly negative. A strong form (strong Wolfe) uses:

\[
|\nabla f(x_k+\alpha p_k)^Tp_k|
\leq c_2|\nabla f(x_k)^Tp_k|.
\]

Wolfe conditions are often used in quasi-Newton and conjugate gradient methods. For basic gradient descent, Armijo is usually enough to build a simple line search.

## 7. Step-size decay schedules

When not using line search at every iteration, one can define a schedule \(\alpha_k\) in advance.

### 7.1. Inverse schedule

One choice is:

\[
\boxed{
\alpha_k=\frac{\alpha_0}{1+\lambda k}
}
\]

with \(\alpha_0>0\), \(\lambda>0\).

The step decreases gradually with iterations. This schedule is easy to compute and commonly used in stochastic optimization.

### 7.2. Power-law schedule

A general form:

\[
\boxed{
\alpha_k=\frac{\alpha_0}{(k+1)^\gamma}
}
\]

with \(\gamma>0\). The value \(\gamma\) determines the decay rate. If it decays too fast, the algorithm may lose the ability to make significant updates before getting close to the solution.

### 7.3. Stagewise schedule

One can keep the step fixed for a number of iterations, then reduce it by a factor:

\[
\alpha_k=\alpha_0\rho^j
\]

at stage \(j\), with \(0<\rho<1\). Stagewise schedules are commonly used when the step needs to be reduced after the loss stops improving sufficiently.

### 7.4. Cosine decay and warm-up

In deep learning model training, one may gradually increase the learning rate during a warm-up phase and then decrease it following a cosine schedule. These schedules can be useful in large-scale experiments, but do not replace convergence analysis for a specific problem. They should be evaluated on the data and architecture in use.

## 8. Stochastic gradients and learning rate

In machine learning, computing the full-dataset gradient can be very expensive. Stochastic gradient descent (SGD) uses a gradient estimated from a single sample or mini-batch:

\[
g_k=\nabla f(x_k;\xi_k),
\]

and updates:

\[
x_{k+1}=x_k-\alpha_k g_k.
\]

If \(g_k\) is an unbiased estimator of the true gradient, the conditional expectation satisfies:

\[
E[g_k\mid x_k]=\nabla f(x_k).
\]

However, individual steps may not decrease the objective function because the estimated gradient contains noise.

### 8.1. Fixed step size in SGD

A fixed step size can help move quickly to a neighborhood of the solution and maintain adaptability when data changes. However, gradient noise can cause the algorithm to oscillate around the solution instead of converging exactly to a point.

### 8.2. Decaying step size

In certain convex problems under appropriate assumptions on the gradient and noise, the classical conditions for a step-size schedule are:

\[
\sum_{k=0}^{\infty}\alpha_k=\infty,
\qquad
\sum_{k=0}^{\infty}\alpha_k^2<\infty.
\]

An infinite sum of step sizes ensures the algorithm retains the ability to travel far enough; a finite sum of squared step sizes helps control the accumulated effect of noise. These are conditions in specific convergence theorems, not independent guarantees for every model and sampling scheme.

For example:

\[
\alpha_k=\frac{\alpha_0}{k+1}
\]

satisfies both sum conditions above.

## 9. Adaptive step-size methods

Several algorithms adjust step sizes based on gradient history or per-coordinate statistics.

- **Momentum:** combines the current gradient with accumulated velocity from previous steps to smooth the update direction.
- **AdaGrad:** accumulates squared gradients per coordinate and shrinks the effective step size on coordinates that frequently have large gradients.
- **RMSProp:** uses a moving average of squared gradients to normalize the step.
- **Adam:** combines moving averages of the gradient and squared gradient, along with initial bias correction.

These methods can improve empirical performance on data with heterogeneous scales or noisy gradients. However, one should not assume they always converge faster or perform better than basic gradient descent. Choice should depend on problem structure, computational budget, and evaluation criteria.

### 9.1. Variable scaling

If one variable is on the scale of millions while another is on the scale of thousandths, the gradient can have vastly different magnitudes across coordinates. Scaling the data or variables can make the problem geometry more favorable for gradient steps.

For example, replacing variable \(x\) with a dimensionless variable \(z=x/s\), where \(s\) is a suitable reference scale, can balance coordinate magnitudes. One must transform the solution back and interpret results in the original units.

## 10. Stopping criteria: when should it terminate?

An iterative algorithm needs a checkable stopping condition. A good criterion must match the problem's meaning and not require knowing the exact solution when that solution is unknown.

One should not rely on a single indicator alone. In practice, optimality criteria, progress criteria, and resource limits are usually combined.

### 10.1. Small gradient norm

A common condition:

\[
\boxed{
\|\nabla f(x_k)\|_2\leq\varepsilon_g.
}
\]

A small gradient indicates there is no large first-order ascent or descent direction in the Euclidean norm at the current point.

A relative criterion can be used:

\[
\|\nabla f(x_k)\|_2
\leq\varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}\max(1,\|\nabla f(x_0)\|_2).
\]

This combines absolute and relative thresholds, reducing dependence on the initial scale of the gradient.

For nonconvex functions, a small gradient only indicates proximity to a first-order stationary point; it does not guarantee a global minimum.

### 10.2. Small iterate change

Track:

\[
\boxed{
\|x_{k+1}-x_k\|_2\leq\varepsilon_x.
}
\]

If the update steps are very small, the iterate barely changes. However, this can happen because the learning rate is too small, the gradient vanishes numerically, or the algorithm is stuck. Therefore, it should be combined with the gradient norm or another criterion.

### 10.3. Small objective function change

Track:

\[
|f(x_{k+1})-f(x_k)|\leq\varepsilon_f.
\]

It can be normalized relatively:

\[
\frac{|f(x_{k+1})-f(x_k)|}
{\max(1,|f(x_k)|)}
\leq\varepsilon_{\mathrm{rel},f}.
\]

A small change can indicate that the algorithm has slowed down. But it can also appear due to a step that is too small or a function that is very flat in the current region, so it is not enough to confirm a good solution.

### 10.4. Residuals or constraint violations

For problems with equations \(Ax=b\), the residual:

\[
r=Ax-b
\]

can be used to evaluate how well the equations are satisfied. For problems with inequality constraints, one can monitor the violation level:

\[
v_i(x)=\max(0,g_i(x)).
\]

Stopping criteria need to check both objective quality and feasibility. A point with a good objective value that violates constraints is not a valid solution.

### 10.5. Iteration and time limits

Setting:

\[
k\geq k_{\max}
\]

or exceeding a time budget is a necessary operational stopping condition. When this limit is reached before convergence criteria are satisfied, one should report the status as "stopped due to limit" rather than recording it as converged.

## 11. Stopping criteria for constrained problems

For constrained problems, the gradient can be nonzero at an optimal solution because not every direction is feasible.

For example, minimize:

\[
f(x)=x
\]

subject to \(x\geq0\). The optimal solution is \(x^\ast=0\), but the gradient is \(f'(0)=1\ne0\). The descent direction along the number line is negative, yet that direction violates the constraint.

Therefore, a small \(\|\nabla f(x)\|\) criterion is not directly appropriate for all constrained problems.

### 11.1. Projected gradient

For a closed, convex feasible set \(\mathcal C\), a projected gradient update takes the form:

\[
\boxed{
x_{k+1}
=\Pi_{\mathcal C}(x_k-\alpha\nabla f(x_k)),
}
\]

where \(\Pi_{\mathcal C}\) is the Euclidean projection onto the feasible set.

A commonly used stopping quantity is the gradient mapping:

\[
\boxed{
G_\alpha(x)
=\frac1\alpha
\left(x-\Pi_{\mathcal C}(x-\alpha\nabla f(x))\right).
}
\]

If \(G_\alpha(x)=0\), the point \(x\) satisfies the first-order optimality condition for a differentiable convex problem on a convex set under the corresponding assumptions. For nonconvex problems, this is a first-order projected stationarity condition and does not guarantee global optimality.

## 12. Convergence rates and the meaning of stopping criteria

Stopping criteria tell us when the algorithm terminates at runtime; convergence analysis tells us how the error decreases as the number of iterations grows.

### 12.1. Convex functions with Lipschitz gradient

For a convex function with an \(L\)-Lipschitz gradient and an appropriate step size, gradient descent can achieve an objective error decrease rate on the order of:

\[
f(x_k)-f(x^\ast)=O(1/k)
\]

for a choice of initialization and standard conditions. This is an asymptotic rate in order, not an exact formula for every problem.

### 12.2. Strongly convex functions

If the function is also \(\mu\)-strongly convex, the minimizer is unique and gradient descent with an appropriate step size can converge linearly:

\[
f(x_k)-f(x^\ast)\leq C\rho^k,
\qquad 0<\rho<1,
\]

with the constant and factor depending on \(L,\mu\), the step size, and the norm used.

Strong convexity creates a minimum curvature in every direction, helping avoid elongated flat regions.

### 12.3. Nonconvex functions

For nonconvex functions, the practical goal is usually finding a first-order stationary point or a point satisfying an approximate optimality criterion. If the function is bounded below and appropriate smoothness conditions hold, descent analysis can guarantee that the sum of squared gradient norms is finite; hence the gradient norm is small at least at one iteration within a number of steps growing with the budget.

One cannot conclude a solution is a global minimum solely because the algorithm stopped or the gradient is small.

## 13. Backtracking example with the Armijo condition

Consider:

\[
f(x)=\frac12x^2,\qquad x_0=2.
\]

Gradient at the initial point:

\[
f'(2)=2.
\]

Choose descent direction \(p=-2\), trial step \(\alpha_0=2\), contraction factor \(\beta=0.5\), and \(c_1=0.1\).

Armijo condition:

\[
f(2+2p)\leq f(2)+0.1(2)(2p).
\]

Left-hand side:

\[
f(-2)=2.
\]

Right-hand side:

\[
f(2)+0.2(-4)=2-0.8=1.2.
\]

Since \(2\leq1.2\) is false, the step \(\alpha=2\) is rejected.

Reduce the step to \(\alpha=1\):

\[
f(2+1(-2))=f(0)=0.
\]

Right-hand side:

\[
2+0.1(1)(-4)=1.6.
\]

Since \(0\leq1.6\), the step is accepted. Update:

\[
x_1=0.
\]

The example shows that line search checks the actual decrease rather than assuming the initial trial step is always suitable.

## 14. Implementing a gradient descent loop

### 14.1. Pseudocode with fixed step size and multiple stopping criteria

~~~text
gradient_descent(f, grad, x, alpha,
                 grad_tol, step_tol, max_iter):
    for k = 0 to max_iter - 1:
        g = grad(x)

        if norm(g) <= grad_tol:
            return x, "converged_by_gradient", k

        x_new = x - alpha * g
        step_norm = norm(x_new - x)

        if step_norm <= step_tol:
            return x_new, "small_step", k + 1

        x = x_new

    return x, "max_iterations", max_iter
~~~

The pseudocode illustrates the structure. In practical applications, one should add checks for function value, objective change, finite numbers, constraints, and stopping conditions suitable for the model.

### 14.2. Python example

~~~python
import math

def f(x):
    return 0.5 * (x - 3.0) ** 2

def grad(x):
    return x - 3.0

def gradient_descent(
    x0,
    alpha=0.5,
    grad_tol=1e-8,
    step_tol=1e-12,
    max_iter=1000,
):
    x = float(x0)

    for k in range(max_iter):
        g = grad(x)

        if not math.isfinite(g) or not math.isfinite(f(x)):
            return x, "non_finite", k

        if abs(g) <= grad_tol:
            return x, "converged_by_gradient", k

        x_new = x - alpha * g
        step = abs(x_new - x)

        if not math.isfinite(x_new):
            return x, "non_finite", k

        if step <= step_tol:
            return x_new, "small_step", k + 1

        x = x_new

    return x, "max_iterations", max_iter


solution, status, iterations = gradient_descent(x0=0.0)
print(solution, f(solution), status, iterations)
~~~

For this example, \(L=1\), so the step \(\alpha=0.5\) lies inside the guaranteed descent region. The algorithm proceeds toward \(x^\ast=3\).

### 14.3. Checks that should be included in implementation

- Check that the gradient and objective function are not NaN or infinite.
- Record function values and gradient norms across iterations to observe progress.
- Distinguish stopping due to convergence from stopping due to running out of time or iterations.
- Check constraints after each update if the problem has a feasible region.
- Use tolerances appropriate for the units and precision of the data.
- Do not use a single stopping criterion for every type of model.

## 15. Diagnosing when gradient descent makes no progress

### 15.1. Objective function increases or oscillates strongly

Common causes are a step size that is too large, an incorrect gradient, or inappropriate variable scaling.

How to handle:

- Reduce the step size or use backtracking.
- Check the sign in the update rule.
- Verify the gradient using finite differences on a small example.
- Scale variables or use an appropriate adaptive step-size method.

### 15.2. Very slow progress

The step size may be too small, the function may have a large condition number, or the gradient may be very small in the current region.

How to handle:

- Estimate the curvature or Lipschitz constant.
- Use line search to avoid overly conservative steps.
- Scale data or apply preconditioning.
- Consider momentum, quasi-Newton, or Newton methods when cost and assumptions permit.

### 15.3. Small step but large gradient

This can be a sign that the learning rate is too small, the step is restricted by constraints, or calculations suffer from roundoff. One should not conclude convergence just because \(\|x_{k+1}-x_k\|\) is small.

### 15.4. Small gradient but unsatisfactory solution quality

The function may have saddle points, undesirable local minima, or very flat regions. One should inspect the objective value, convex structure, multiple initializations, and application requirements.

### 15.5. With mini-batch gradients

Stochastic gradients contain noise. The gradient norm of an individual mini-batch may not decrease monotonically. One can track a moving average, evaluate on a fixed dataset, or use criteria based on multiple batches.

## 16. Workflow for choosing step sizes and stopping criteria

A practical workflow may include:

1. **Inspect the model.** Identify the objective function, variable domain, constraints, and differentiability.
2. **Verify the gradient.** Confirm the gradient formula analytically, with automatic differentiation, or with finite differences on a small example.
3. **Assess scales.** Scale variables and data if coordinates have vastly different units or magnitudes.
4. **Estimate curvature.** If the Lipschitz constant \(L\) is known or can be estimated, try a step not exceeding \(1/L\) as a conservative choice.
5. **Choose a step-size strategy.** Use a fixed step for stable problems; Armijo/backtracking when adaptation is needed; decaying schedules or SGD when gradients are noisy.
6. **Choose stopping criteria.** Combine gradient norm, objective change, iterate displacement, and resource limits.
7. **Run and log.** Monitor loss, gradient, step size, and constraint violations.
8. **Diagnose if stalled.** Check step size, gradient, condition number, scaling, and convexity.
9. **Verify the result.** Check feasibility, objective quality, and appropriate optimality conditions.
10. **Report the status.** State clearly whether it stopped due to convergence, a practical threshold, or a computational limit.

## 17. Common mistakes

**Confusing the update direction with the step size.** The gradient determines the direction; the learning rate determines the displacement distance.

**Choosing the largest possible learning rate.** A large step can overshoot the descent region, causing oscillation or divergence.

**Using \(0<\alpha<2/L\) as a universal guarantee.** This condition relies on the \(L\)-Lipschitz gradient assumption and the descent lemma; it does not by itself guarantee global optimality for nonconvex functions.

**Failing to distinguish exact and inexact line search.** Finding the exact minimum along a line can be expensive; Armijo/Wolfe only require suitable acceptance conditions.

**Using Armijo with a non-descent direction.** One needs \(\nabla f(x)^Tp<0\); otherwise, the right-hand side does not describe an expected decrease.

**Decaying the learning rate too fast.** The algorithm may lose the ability to make meaningful progress before reaching the desired quality.

**Stopping solely because the iterate change is small.** Small steps can be caused by a small learning rate or numerical stalling while the gradient is still large.

**Stopping solely because the function change is small.** The function may be flat or the update step too small; it must be combined with other criteria.

**Treating a small gradient as proof of a global minimum.** For nonconvex functions, a small gradient is only a first-order stationary condition.

**Using the ordinary gradient norm for constrained problems.** At a boundary solution, the gradient can be nonzero; one must check KKT conditions or the gradient mapping.

**Ignoring SGD noise.** An individual batch can increase the loss even while average progress remains good.

**Not recording the stopping status.** Reaching the iteration limit does not mean convergence. The reason for stopping must be reported clearly.

**Not checking for non-finite values.** Too large a step can produce NaN or infinity; the algorithm should detect and handle this.

## 18. Self-check exercises

**Exercise 1 — One gradient descent step.** Given \(f(x)=\frac12(x-4)^2\), \(x_0=0\), \(\alpha=0.25\). Compute the gradient and \(x_1\).

**Exercise 2 — Descent condition.** If the gradient of \(f\) is \(L\)-Lipschitz, write the sufficient condition from the descent lemma for a gradient descent step to decrease the function when the gradient is nonzero.

**Exercise 3 — Choosing the step size for a quadratic.** For \(f(x)=\frac12x^2\), determine the interval of \(\alpha\) for gradient descent to converge to 0.

**Exercise 4 — Condition number.** A positive definite Hessian has smallest eigenvalue \(\mu=2\) and largest eigenvalue \(L=10\). Compute the spectral condition number and the fixed step size \(\alpha^\ast=2/(L+\mu)\).

**Exercise 5 — Armijo.** Given \(f(x)=\frac12x^2\), \(x=2\), \(p=-2\), \(c_1=0.1\). Check whether the step \(\alpha=2\) satisfies Armijo.

**Exercise 6 — Backtracking.** With the data from Exercise 5, test \(\alpha=1\). Is the step accepted under Armijo?

**Exercise 7 — Decay schedule.** Given \(\alpha_k=0.2/(k+1)\). Compute \(\alpha_0,\alpha_1,\alpha_4\).

**Exercise 8 — SGD.** State the two classical sum conditions on a step-size schedule in certain SGD convergence theorems and explain the intuitive role of each condition.

**Exercise 9 — Stopping criteria.** The current gradient norm is \(0.0008\), with threshold \(\varepsilon_g=0.001\). Is the gradient criterion met? Does this prove the solution is globally optimal?

**Exercise 10 — Small step.** An algorithm has \(\|x_{k+1}-x_k\|=10^{-10}\) but \(\|\nabla f(x_k)\|=5\). Should one conclude convergence? Explain.

**Exercise 11 — Constraints.** Minimize \(f(x)=x\) subject to \(x\geq0\). The optimal solution is \(x=0\), but the gradient equals 1. Why is the zero-gradient criterion not directly suitable?

**Exercise 12 — Stopping status.** An algorithm stops after 500 iterations because it hits the iteration limit, while the gradient norm is still larger than the threshold. Which status should be reported, and what should be done next?

**Suggested answers:**

1. \(f'(x)=x-4\), so \(g_0=-4\). \(x_1=0-0.25(-4)=1\).
2. \(0<\alpha<2/L\) is a sufficient condition for descent by the lemma; the conservative choice \(\alpha\leq1/L\) gives a decrease of at least \(\alpha\|\nabla f(x)\|^2/2\).
3. \(0<\alpha<2\), since \(x_{k+1}=(1-\alpha)x_k\).
4. \(\kappa=L/\mu=10/2=5\); \(\alpha^\ast=2/(10+2)=1/6\).
5. \(f(2-2\alpha)=f(-2)=2\). Right-hand side \(f(2)+c_1\alpha f'(2)p=2+0.1(2)(-4)=1.2\). \(2\leq1.2\) is false, so reject.
6. \(f(0)=0\). Right-hand side \(2+0.1(1)(-4)=1.6\). \(0\leq1.6\) is true, so accept.
7. \(\alpha_0=0.2\), \(\alpha_1=0.1\), \(\alpha_4=0.04\).
8. \(\sum_k\alpha_k=\infty\) so the total step length does not become finite too early; \(\sum_k\alpha_k^2<\infty\) to control the cumulative effect of noise under the corresponding theorem assumptions.
9. Yes, since \(0.0008\leq0.001\). No; for nonconvex functions, a small gradient only indicates being near a first-order stationary point.
10. Not yet. A small step can result from too low a learning rate or the algorithm being stuck; the gradient is still large, so one must check step selection, constraints, and numerics.
11. The descent direction along the number line is negative, which is infeasible. A boundary solution satisfies constrained optimality conditions; use KKT conditions or the gradient mapping.
12. Report stopped due to iteration limit, not convergence. Check the learning rate, gradient, and condition number, and increase the budget if appropriate.

## 19. Learning conclusion

Gradient descent updates:

\[
x_{k+1}=x_k-\alpha_k\nabla f(x_k).
\]

The gradient determines the local descent direction; \(\alpha_k\) determines the step length. For an \(L\)-Lipschitz gradient, the descent lemma gives the sufficient condition \(0<\alpha_k<2/L\), while \(\alpha_k\leq1/L\) is a conservative choice often convenient for analysis.

Step sizes can be chosen as fixed, via line search such as Armijo/Wolfe, via a decaying schedule, or via adaptive methods. SGD needs to balance progress against gradient noise; constrained problems require appropriate stopping criteria such as the gradient mapping.

A practical stopping criterion usually combines gradient norm, iterate change, objective function change, and resource limits. One must distinguish stopping due to convergence from stopping due to exhausting iterations, and distinguish first-order stationary points from globally optimal solutions. When choosing step sizes, rely on curvature, scale, smoothness, and model structure; when terminating, check feasibility and report clearly which condition was met.
