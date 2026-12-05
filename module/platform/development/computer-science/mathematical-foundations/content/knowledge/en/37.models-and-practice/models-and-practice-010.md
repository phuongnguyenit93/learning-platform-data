# Selecting calculus or optimization tools for a model

When building a mathematical model for a practical problem, we often have to answer two different questions. The first question is how the system changes when the inputs change; the second question is which decision should be chosen to achieve the best objective within given limits. Calculus provides tools to describe rates of change, sensitivity, and the local structure of a model. Optimization finds a feasible option that maximizes or minimizes an objective function.

The two groups of tools are closely related. Derivatives and gradients are often used inside continuous optimization algorithms; conversely, an optimization problem may require linear programming, graph algorithms, dynamic programming, or integer methods instead of derivatives. Choosing the right tool starts from the structure of the variables, objective, constraints, and the type of question to answer.

This lesson belongs to the **Modeling and Practice** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Translate a practical situation into variables, parameters, an objective function, constraints, and a feasible region.
- Distinguish analytical questions addressed by calculus from decision-selection questions addressed by optimization.
- Recognize when a continuous, differentiable model is suited for derivatives, gradients, Hessians, and Lagrange multipliers.
- Choose linear programming, integer programming, dynamic programming, or graph algorithms when the problem structure requires it.
- Solve a single-variable optimization model using derivatives, checking critical points and domain boundaries.
- Determine the optimal solution of a linear allocation model by examining the vertices of the feasible region.
- Explain the connection between least squares, derivatives, and optimization.
- Distinguish local optima from global optima and recognize the role of convexity.
- Evaluate sensitivity, feasibility, unboundedness, and limitations of a model.
- Establish a workflow for selecting, solving, verifying, and interpreting mathematical tools for a model.

## 1. Starting from the model's question

A mathematical model is a structured representation of part of the real world using variables, parameters, relations, and assumptions. A model does not need to describe every detail; it needs to retain the factors that affect the question being studied.

For example, when analyzing the processing time of a task, we can model:

\[
T=f(n,c),
\]

where \(n\) is the input size, \(c\) is the number of processing cores, and \(T\) is the completion time. If the question is how fast the time changes when increasing the number of cores, we need sensitivity analysis with respect to \(c\). If the question is how many cores should be allocated to each service when the total number of cores is limited, we need an optimization problem.

Before choosing a tool, write the question in one of the following forms:

- **Descriptive:** How does the output quantity depend on the input?
- **Predictive:** What value will the output have in a new state?
- **Sensitivity:** How much does the output change when an input changes slightly?
- **Optimization:** Which feasible option makes the objective largest or smallest?
- **Feasibility:** Does any option satisfy all limits?
- **Trade-off:** How do options balance multiple objectives?

A problem may contain multiple questions. We can use calculus to understand the objective function, and then use optimization to select the best option.

## 2. Basic structure of an optimization model

An optimization problem usually has four components.

### 2.1. Decision variables

Decision variables are the quantities that the solver can choose.

For example:

\[
x=\text{hours spent on task A},
\qquad
y=\text{hours spent on task B}.
\]

Variables can be:

- Continuous: time, resource proportions, quantities of material that can be subdivided.
- Integer: number of servers, number of employees, number of packages to purchase.
- Binary: on/off, select/do not select, deploy/do not deploy.
- Vector or matrix: model parameters, flows of goods, states over time.

Variable type is an important signal when choosing an algorithm. A server count variable cannot take the value 3.7 if servers can only be deployed in integer units.

### 2.2. Parameters

Parameters are input data considered known in a single model run, such as machine capacity, budget, unit price, or expected demand.

General notation:

\[
\theta=(\theta_1,\ldots,\theta_p).
\]

In practice, parameters may be estimated from data and contain errors. It is necessary to distinguish model parameters from decision variables: parameters describe the context, whereas decision variables are what we are choosing.

### 2.3. Objective function

The objective function measures the quality of an option:

\[
\min_{x\in\mathcal F} f(x)
\qquad\text{or}\qquad
\max_{x\in\mathcal F} f(x).
\]

For example:

- Minimize cost or latency.
- Maximize profit or throughput.
- Minimize forecasting error.
- Maximize service coverage.

The quantity being optimized and its units must be clearly specified. An objective function written with wrong units or failing to reflect the actual goal will produce a mathematical solution with no operational meaning.

### 2.4. Constraints and feasible region

Constraints express the limits that an option must satisfy:

\[
g_i(x)\leq0,\qquad
h_j(x)=0.
\]

The feasible region is the set:

\[
\mathcal F=
\{x:\ g_i(x)\leq0,\ h_j(x)=0,\ x\in\mathcal D\},
\]

where \(\mathcal D\) specifies the domain of the variables, such as \(x\geq0\) or \(x\in\mathbb Z\).

If \(\mathcal F\) is empty, the model has no option satisfying all conditions. If the objective function can improve indefinitely within the feasible region, the problem may be unbounded and have no finite optimal solution.

## 3. What questions does calculus answer?

Calculus studies limits, derivatives, integrals, and the behavior of functions. For a model \(y=f(x)\), the derivative:

\[
f'(x)=\lim_{h\to0}\frac{f(x+h)-f(x)}h
\]

describes the instantaneous rate of change as \(x\) varies.

Calculus is especially useful when the question relates to:

- Rate of increase or decrease.
- Sensitivity of the output to the input.
- Approximation of small changes.
- Extrema of smooth functions.
- Cumulative totals or continuous quantities over time.
- Asymptotic behavior as scale grows large.

### 3.1. Derivatives for sensitivity analysis

If \(y=f(x)\), a small change \(\Delta x\) yields the approximation:

\[
\Delta y\approx f'(x)\Delta x.
\]

A derivative with large absolute value indicates that the output is sensitive to small changes in the input at the point under consideration. A positive derivative indicates the function is increasing; a negative derivative indicates the function is decreasing.

For example, processing time by data size:

\[
T(n)=0.002n^2+3n+20.
\]

We have:

\[
T'(n)=0.004n+3.
\]

At \(n=1000\):

\[
T'(1000)=7.
\]

The local approximation indicates that when size increases by one unit near this point, time increases by about 7 time units according to the model's units. The derivative helps analyze sensitivity, but by itself does not answer what value of \(n\) to choose.

### 3.2. Derivatives for finding extrema

For a differentiable single-variable function, a local extremum inside the domain usually must satisfy:

\[
f'(x^\ast)=0.
\]

Points satisfying this condition are critical points, but not every critical point is an extremum. One must examine the second derivative, the sign of the derivative on both sides, and the domain boundaries.

For a multivariable function:

\[
\nabla f(x^\ast)=0
\]

is the first-order necessary condition for a local extremum at an interior point of the domain, when the function is differentiable.

The zero-derivative condition is only the step of finding candidates. One must still check feasibility and compare function values at the candidates along with the domain boundaries.

### 3.3. Integrals to describe accumulation

If \(r(t)\) is the resource consumption rate at time \(t\), the total amount of resource over the interval \([0,T]\) can be described by:

\[
C(T)=\int_0^T r(t)\,dt.
\]

Integrals suit questions about cumulative totals, energy, throughput, or probability over a continuous domain. If one needs to choose a resource allocation schedule to reduce total cost, an integral can produce the objective function for an optimization problem.

## 4. What questions does optimization answer?

Optimization studies choosing decision variables within a feasible region to achieve the best value of an objective function.

General form:

\[
\boxed{
\min_x f(x)
\quad\text{subject to}\quad
g_i(x)\leq0,\quad h_j(x)=0.
}
\]

Optimization requires a clear objective and feasible region. A model with only a descriptive function \(y=f(x)\) is not yet an optimization problem if the quantity to optimize and the selection conditions have not been stated.

### 4.1. Unconstrained optimization

If there are no constraints beyond the domain of definition, we find:

\[
\min_{x\in\mathcal D}f(x).
\]

For a differentiable single-variable function, the derivative helps find critical points. For a multivariable function, the gradient helps find the direction of steepest descent.

### 4.2. Constrained optimization

If variables must satisfy conditions, such as:

\[
x+y\leq B,\qquad x\geq0,\ y\geq0,
\]

then we may only choose points in the feasible region. The optimal point may lie in the interior, on the boundary, or at the intersection of multiple constraints.

Derivatives can still be useful, but constraint conditions must be considered. For smooth equality constraints, Lagrange multipliers are a common tool.

### 4.3. Discrete optimization

If variables only take integer or binary values, derivatives with respect to those variables do not describe valid selection steps. We often need integer programming, dynamic programming, combinatorial search, or graph algorithms.

For example, choosing which server to turn on is a binary variable:

\[
z_i\in\{0,1\}.
\]

Choosing \(z_i=0.4\) has no operational meaning. A continuous optimization method may produce a fractional solution, but that solution is not necessarily a deployable option.

## 5. Deciding between calculus and optimization

The two tools are not mutually exclusive. The following table helps choose a starting point by question.

| Main question | Appropriate starting tool | Reason |
|---|---|---|
| Does the output increase or decrease when the input changes? | Derivative, gradient | Measures local rate of change |
| How sensitive is the output? | Derivative, differential, condition number | Quantifies the effect of perturbations |
| What is the cumulative total over time? | Integral | Continuously sums contributions |
| Where does a smooth function reach extrema? | Derivative, Hessian | Finds and classifies extremum candidates |
| Choose the best option under limits? | Optimization | Finds the best point in the feasible region |
| Allocate resources with linear relations? | Linear programming | Exploits linear structure |
| Choose integer quantities or on/off decisions? | Integer programming | Represents discrete choices |
| Multi-stage decisions? | Dynamic programming | Leverages state and stage structure |
| Find paths or flows on a network? | Graph algorithms | Exploits node and edge structure |
| Is there uncertainty in demand or cost? | Stochastic or robust optimization | Incorporates distributions or scenarios into the model |

A practical rule:

- If the goal is to **understand the behavior of a function**, start with calculus.
- If the goal is to **choose a best decision**, start with an optimization model.
- If the optimization problem is continuous and smooth, use calculus to formulate or solve the model.
- If the variables are discrete, the function is non-smooth, or the structure is combinatorial, choose the corresponding optimization method.

## 6. Checking the variable domain before taking derivatives

One of the easily overlooked steps is determining the valid domain of the variables. A solution where the derivative is 0 may lie outside the allowed domain or violate constraints.

For example, if \(q\) is the number of products, we may have:

\[
0\leq q\leq q_{\max}.
\]

The unconstrained solution \(q^\ast\) needs to be compared with the two boundaries 0 and \(q_{\max}\). If the solution lies outside the interval, the constrained optimal solution usually lies on a boundary.

For a continuous function on a closed interval \([a,b]\), the extreme value theorem guarantees that the function attains a maximum and a minimum. To find them, one needs to check:

1. Critical points inside the interval.
2. Points where the derivative does not exist but the function is still defined.
3. Both endpoints \(a,b\).

One cannot simply solve \(f'(x)=0\) and ignore the boundaries.

## 7. Example 1: using calculus to maximize profit

A business sells a product. Suppose the selling price depends on the quantity sold \(q\) according to the model:

\[
p(q)=100-2q,
\]

variable cost per unit is 20, and fixed cost is 100. Assume \(q\) is continuous in the approximate model and:

\[
0\leq q\leq50
\]

so that the price is non-negative.

Revenue:

\[
R(q)=p(q)q=(100-2q)q.
\]

Total cost:

\[
C(q)=100+20q.
\]

Profit:

\[
\begin{aligned}
P(q)
&=R(q)-C(q)\\
&=(100-2q)q-(100+20q)\\
&=80q-2q^2-100.
\end{aligned}
\]

### 7.1. Finding candidates with derivatives

Derivative:

\[
P'(q)=80-4q.
\]

Solve:

\[
P'(q)=0
\quad\Longrightarrow\quad q^\ast=20.
\]

Second derivative:

\[
P''(q)=-4<0.
\]

Because the function is concave on the entire domain, the point \(q=20\) is the global maximum on the real domain under consideration.

### 7.2. Checking domain boundaries

Compute:

\[
P(0)=-100,
\]

\[
P(20)=80(20)-2(20)^2-100=700,
\]

\[
P(50)=80(50)-2(50)^2-100=-1100.
\]

The value at \(q=20\) is the largest, so the optimal solution is:

\[
\boxed{q^\ast=20.}
\]

Corresponding selling price:

\[
p(20)=100-40=60.
\]

Revenue equals \(60\times20=1200\), total cost equals \(100+20\times20=500\), and profit equals 700.

### 7.3. If there is a lower production limit

Suppose capacity only allows \(q\leq15\). The unconstrained maximum \(20\) is infeasible. Since \(P'(q)>0\) on \([0,15]\), profit increases throughout the interval, so the constrained optimal solution is:

\[
q^\ast=15.
\]

This is why the feasible region must be checked after finding a solution using calculus.

### 7.4. If the number of products must be an integer

If \(q\in\mathbb Z_{\geq0}\), we cannot sell 20.4 products. In this example, the continuous solution \(q=20\) is already an integer, so it remains valid. In general, however, one needs to compare neighboring integer values or use integer optimization methods when there are multiple variables and complex constraints.

## 8. Example 2: using linear programming to allocate resources

A team has two types of tasks, A and B. Let:

\[
x=\text{units of task A},
\qquad
y=\text{units of task B}.
\]

Each unit of A generates 40 value points and uses 2 hours of resource type 1 and 1 hour of resource type 2. Each unit of B generates 30 value points and uses 1 hour of type 1 and 2 hours of type 2.

The team has at most 100 hours of type 1 and 80 hours of type 2. The model:

\[
\max 40x+30y
\]

subject to:

\[
\begin{cases}
2x+y\leq100,\\
x+2y\leq80,\\
x\geq0,\ y\geq0.
\end{cases}
\]

This is a linear program because both the objective function and the constraints are linear.

### 8.1. Identifying the vertices of the feasible region

The vertices are formed by the intersections of the boundary lines:

- Origin \((0,0)\).
- On the \(x\)-axis: \(y=0\), implying \(x\leq50\), giving vertex \((50,0)\).
- On the \(y\)-axis: \(x=0\), implying \(y\leq40\), giving vertex \((0,40)\).
- Intersection of the two resource constraints:

\[
\begin{cases}
2x+y=100,\\
x+2y=80.
\end{cases}
\]

From the first equation, \(y=100-2x\). Substitute into the second equation:

\[
x+2(100-2x)=80
\]

\[
-3x=-120
\quad\Longrightarrow\quad x=40,
\]

and:

\[
y=100-2(40)=20.
\]

The intersection is \((40,20)\).

### 8.2. Comparing the objective function at the vertices

| Point \((x,y)\) | Value \(40x+30y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((50,0)\) | 2000 |
| \((0,40)\) | 1200 |
| \((40,20)\) | 2200 |

Optimal solution:

\[
\boxed{(x^\ast,y^\ast)=(40,20)}
\]

with objective value 2200.

### 8.3. Why are derivatives not needed to solve this example?

The linear objective function has a constant gradient:

\[
\nabla f=(40,30)^T.
\]

The gradient gives the direction in which the objective value increases, but it does not by itself determine the optimal point in a constrained region. For a linear program with a polyhedral feasible region and a finite optimal solution, an optimal solution exists at least at one vertex. Therefore, the simplex method or interior-point methods can solve large-scale problems; small examples can be solved by checking the vertices.

If \(x,y\) must be integers, the problem becomes an integer linear program. One cannot automatically round a continuous solution because rounding may violate constraints or lose optimality.

## 9. Example 3: when decision variables are discrete

A system has 4 services, each placed on either server A or server B. Set:

\[
z_i=
\begin{cases}
1,&\text{if service }i\text{ is placed on A},\\
0,&\text{if placed on B}.
\end{cases}
\]

The variables \(z_i\) only take 0 or 1. If the cost and load of each service are known, we can set the objective to reduce total cost or balance load, together with capacity constraints.

For example, total load on A:

\[
L_A=\sum_{i=1}^{4}a_i z_i,
\]

and on B:

\[
L_B=\sum_{i=1}^{4}a_i(1-z_i).
\]

Capacity conditions:

\[
L_A\leq C_A,\qquad L_B\leq C_B.
\]

This is a discrete model. Derivatives with respect to \(z_i\) do not have an interpretation as a continuous change between two deployment locations. We can use integer programming, branch-and-bound search, or an appropriate combinatorial algorithm.

If the number of services is small, we can enumerate \(2^4=16\) options and check each option. When the number of services is large, brute force grows exponentially and better methods are needed.

## 10. Example 4: combining calculus and optimization in regression

Suppose we have observations \((x_i,y_i)\), and we want to find the line:

\[
\hat y_i=ax_i+b
\]

such that the sum of squared errors is minimized:

\[
\min_{a,b}
L(a,b)=\sum_{i=1}^{N}(ax_i+b-y_i)^2.
\]

This is an optimization problem. The objective function is differentiable and quadratic in \(a,b\), so we can use derivatives to find stationary points.

Compute the partial derivatives:

\[
\frac{\partial L}{\partial a}
=
2\sum_{i=1}^{N}x_i(ax_i+b-y_i),
\]

\[
\frac{\partial L}{\partial b}
=
2\sum_{i=1}^{N}(ax_i+b-y_i).
\]

At the unconstrained optimal solution, the gradient equals 0:

\[
\nabla L(a,b)=0.
\]

We obtain the system of normal equations. Written in matrix form \(X\theta\approx y\), with:

\[
X=
\begin{bmatrix}
x_1&1\\
x_2&1\\
\vdots&\vdots\\
x_N&1
\end{bmatrix},
\qquad
\theta=
\begin{bmatrix}a\\b\end{bmatrix},
\]

the problem is:

\[
\min_\theta\|X\theta-y\|_2^2.
\]

It can be solved using QR or SVD to avoid forming \(X^TX\) when the problem is numerically sensitive. This is a typical example where optimization defines the objective, while calculus and linear algebra provide the solution tools.

## 11. Common optimization tools

The structure of the model determines the method.

| Model type | Characteristics | Common tools |
|---|---|---|
| Unconstrained smooth continuous optimization | Differentiable function, real variables | Gradient descent, Newton, quasi-Newton |
| Constrained continuous optimization | Has inequalities or equalities | Lagrange, KKT, interior-point methods |
| Linear programming | Linear objective and constraints | Simplex, interior-point |
| Quadratic programming | Quadratic objective, usually linear constraints | Quadratic programming |
| Integer programming | Some integer or binary variables | Branch-and-bound, cutting planes |
| Dynamic programming | Stage-by-stage decisions, with states | Dynamic programming |
| Network problems | Nodes, edges, flows, paths | Shortest path, max-flow, min-cost flow |
| Stochastic optimization | Random data or outcomes | Stochastic programming, stochastic gradient |
| Robust optimization | Uncertain parameters over a scenario set | Robust optimization |

One should not choose an algorithm merely because its name is familiar. One must verify whether the mathematical assumptions of the algorithm match the variables, objective function, and constraints.

## 12. Continuous optimization: gradient, Hessian, and convexity

For a multivariable function \(f:\mathbb R^n\to\mathbb R\), the gradient:

\[
\nabla f(x)
\]

points in the direction of steepest ascent under the Euclidean norm. The direction of steepest descent is opposite to the gradient.

One gradient descent step:

\[
\boxed{x_{k+1}=x_k-\eta_k\nabla f(x_k)}
\]

where \(\eta_k>0\) is the learning rate.

### 12.1. Role of the Hessian

The Hessian is the matrix of second-order partial derivatives:

\[
\nabla^2f(x)=
\begin{bmatrix}
\frac{\partial^2f}{\partial x_1^2}&\cdots&
\frac{\partial^2f}{\partial x_1\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial^2f}{\partial x_n\partial x_1}&\cdots&
\frac{\partial^2f}{\partial x_n^2}
\end{bmatrix}.
\]

The Hessian describes local curvature. For a stationary point of a twice-differentiable function:

- Positive definite Hessian: strict local minimum.
- Negative definite Hessian: strict local maximum.
- Indefinite Hessian: usually a saddle point.
- Semidefinite or singular Hessian: the second-order test is inconclusive.

### 12.2. Convexity and global solutions

A function \(f\) is convex on a convex domain if for all \(x,y\) in the domain and \(0\leq\lambda\leq1\):

\[
f(\lambda x+(1-\lambda)y)
\leq\lambda f(x)+(1-\lambda)f(y).
\]

For a differentiable function on a convex domain, the condition:

\[
\nabla f(x^\ast)=0
\]

is sufficient for \(x^\ast\) to be a global minimum. If the function is strictly convex, the minimum, if it exists, is unique.

Convexity makes a problem easier to analyze because every local minimum is a global minimum. For non-convex functions, gradient algorithms may stop at a local minimum or another stationary point.

### 12.3. Step size selection and convergence

The gradient gives the direction but does not automatically choose the step length. A step that is too large can cause the function to increase or oscillate; a step that is too small makes progress slow. Methods such as line search, trust region, or adaptive learning rate rules help control the step size.

Stopping criteria are usually based on the gradient norm, change in the objective function, or change in the solution between iterations. A small numerical stopping threshold does not automatically prove that a global optimum has been found if the model is non-convex.

## 13. Constrained optimization and Lagrange multipliers

Consider the problem:

\[
\min_x f(x)
\quad\text{subject to}\quad g(x)=0.
\]

At a regular optimal solution, the gradient of the objective is parallel to the gradient of the constraint:

\[
\boxed{\nabla f(x^\ast)=\lambda\nabla g(x^\ast).}
\]

We construct the Lagrangian:

\[
\mathcal L(x,\lambda)=f(x)-\lambda g(x)
\]

and solve the system:

\[
\nabla_x\mathcal L=0,\qquad g(x)=0.
\]

The sign of \(\lambda\) depends on the sign convention defining the Lagrangian; it must be used consistently throughout the entire calculation.

### 13.1. Two-variable allocation example with fixed sum

We want to maximize:

\[
f(x,y)=xy
\]

subject to:

\[
x+y=10,\qquad x,y\geq0.
\]

Lagrangian:

\[
\mathcal L(x,y,\lambda)=xy-\lambda(x+y-10).
\]

Stationarity conditions:

\[
\frac{\partial\mathcal L}{\partial x}=y-\lambda=0,
\]

\[
\frac{\partial\mathcal L}{\partial y}=x-\lambda=0,
\]

\[
x+y=10.
\]

From the first two equations, \(x=y\). Therefore:

\[
x=y=5,\qquad f(5,5)=25.
\]

At the boundaries \(x=0\) or \(y=0\), the function value is 0. Thus the point \((5,5)\) is the maximum on the feasible segment.

### 13.2. Inequality constraints

For constraints \(g_i(x)\leq0\), general optimality conditions are usually described by the Karush–Kuhn–Tucker (KKT) conditions, including:

- Feasibility of variables and constraints.
- Stationarity of the Lagrangian.
- Non-negativity of inequality multipliers under the standard convention.
- Complementary slackness: a multiplier can be positive only when the corresponding constraint is active.

KKT conditions are necessary under suitable regularity assumptions; in convex problems with appropriate feasibility conditions, they can become sufficient conditions for global optimality.

## 14. Non-smooth models or piecewise objective functions

Not every practical model is differentiable. For example:

\[
f(x)=|x|
\]

has no derivative at \(x=0\), even though the function is continuous and has a minimum there.

A cost model may contain fixed fees, thresholds, or on/off choices, creating piecewise or discontinuous functions. In such cases, solving \(f'(x)=0\) may miss kinks or be inapplicable.

Suitable tools may include:

- Directly checking kink points and boundaries.
- Non-smooth or subgradient optimization methods.
- Linear programming with auxiliary variables to represent absolute values.
- Integer programming if discrete choices appear.

For example, to minimize \(|x-3|\) on \([0,10]\), the optimal point is \(x=3\), where the function is not differentiable. We recognize this from geometric structure or an equivalent representation, without needing to solve \(f'(x)=0\).

## 15. Multiple objectives and trade-offs

A model may need to minimize both cost and latency simultaneously, or maximize both throughput and reliability. Two objectives may conflict.

There are two common approaches:

1. **Weighted combination:**

\[
\min_x \alpha C(x)+\beta T(x)
\]

where \(\alpha,\beta\geq0\) express relative priorities.

2. **Multi-objective optimization:** finding Pareto solutions, where one objective cannot be improved without worsening at least one other objective.

Weights must be chosen meaningfully. If cost is measured in currency units while latency is measured in milliseconds, adding the two quantities directly can be meaningless without normalizing or interpreting the weights with proper units.

There is no single "best" option unless the trade-off between objectives has been specified.

## 16. Uncertainty and practical models

Parameters in a model are often uncertain. Demand, system load, processing time, or input prices may vary.

### 16.1. Expected-value optimization

If cost \(C(x,\omega)\) depends on a random scenario \(\omega\), one can minimize expected cost:

\[
\min_x E[C(x,\omega)].
\]

This approach is suitable when the goal is average efficiency and the probability distribution can be reasonably modeled.

### 16.2. Robust optimization

If one needs to guarantee that an option works across many scenarios, one can optimize for the worst case:

\[
\min_x\max_{\omega\in\Omega}C(x,\omega).
\]

This approach is usually more conservative but can lead to higher costs. Choosing expected value or worst case depends on risk tolerance and the consequences of system failure.

### 16.3. Sensitivity analysis of the solution

After finding a solution \(x^\ast\), vary parameter \(\theta\) within a reasonable range and observe the solution:

\[
x^\ast(\theta).
\]

If the solution changes sharply when the parameter changes very slightly, the decision may be sensitive and require collecting better data or building contingency plans.

Sensitivity analysis checks the robustness of the decision, not merely the accuracy of the solving procedure.

## 17. How to evaluate an optimal solution

A solver returning an "optimal" status does not replace checking the model and results. One must examine:

### 17.1. Feasibility

Substitute the solution into each constraint:

\[
g_i(x^\ast)\leq0,\qquad h_j(x^\ast)=0.
\]

In numerical computation, constraints may be satisfied within a tolerance. One must check the actual violation level, not just trust the status label.

### 17.2. Objective value

Recompute the objective function from the solution and original units. Check whether the correct optimization direction was used: maximization and minimization are easily inverted when converting between profit and cost.

### 17.3. Optimality

- For convex problems, check optimality conditions and convexity assumptions.
- For linear programming, check the solution and optimality status of the solver.
- For integer problems, check upper/lower bounds and the optimality gap if the solver has not proven absolute optimality.
- For heuristic algorithms, distinguish a good found option from a proven optimal solution.

### 17.4. Checking units and scale

A solution may satisfy equations yet be wrong due to confusing minutes with seconds, bytes with bits, or thousands of units with single units. Dimensional checking often catches modeling errors before running an algorithm.

### 17.5. Cross-checking with reality

Compare predictions and decisions with observed data or experiments. If the model's predictions do not match, revisit assumptions, parameters, omitted variables, and measurement methods.

## 18. Workflow for choosing tools for a model

The following workflow can be used in a practical problem:

1. **State the decision question.** Do we need to describe, predict, analyze sensitivity, or choose the best option?
2. **Identify variables.** Which variables are inputs, which are decisions, and which are states?
3. **Identify variable types.** Continuous, integer, binary, vector, or time-varying?
4. **Build relation functions.** Describe outputs in terms of variables and parameters.
5. **Choose the objective.** Clearly state the quantity to maximize or minimize and its units.
6. **Write constraints.** Express budget, capacity, value domains, and logical conditions.
7. **Check structure.** Is the function smooth, linear, convex, discrete, or stochastic?
8. **Choose tools.** Derivatives/gradients for sensitivity and smooth optimization; LP, IP, DP, or graph algorithms for the corresponding structures.
9. **Solve and check candidates.** Check critical points, boundaries, constraints, and solver status.
10. **Evaluate sensitivity.** Vary parameters within reasonable ranges and observe how the solution changes.
11. **Verify the model.** Cross-check against real data or scenarios.
12. **Interpret the decision.** State the solution, objective value, assumptions, limits, and trade-offs.

## 19. Quick decision table

| Observable characteristic | Question to ask | Tool direction |
|---|---|---|
| Continuous, differentiable function | Do the derivative and gradient exist stably? | Calculus, smooth optimization |
| Convex function, convex domain | Can global optimality be guaranteed? | Convex optimization |
| Linear function, linear constraints | Is the feasible region a polyhedron? | Linear programming |
| Integer or binary variables | Must choices be made in discrete units? | Integer programming |
| Sequential decisions over time | Can states and recurrence equations be described? | Dynamic programming |
| Path or flow relations | Is there a network structure? | Graph algorithms |
| Function with kinks | Does the derivative exist at the solution? | Non-smooth optimization or auxiliary modeling |
| Uncertain parameters | Is the goal average or scenario guarantee? | Stochastic/robust optimization |
| Only rate of change needed | Is choosing an optimal decision required? | Derivative, gradient, sensitivity |
| Need to choose an option under limits | Are the feasible region and objective clear? | Optimization model |

## 20. Common mistakes

**Using derivatives before determining the variable domain.** Critical points may lie outside the feasible region or violate constraints. Determine the domain before drawing conclusions.

**Assuming calculus and optimization are mutually exclusive choices.** Calculus often provides conditions and search directions for continuous optimization.

**Optimizing a function that does not reflect the real goal.** A mathematical solution is only good according to the written objective function. If reliability, fairness, or operational cost is omitted, the result may be unsuitable.

**Omitting constraints.** Missing capacity, non-negativity, time, or integrality limits can produce unimplementable solutions.

**Treating all variables as continuous.** Number of servers, headcount, and on/off choices are usually integer or binary variables.

**Using gradients for non-differentiable functions without adjustment.** Kink points such as absolute values can be optimal solutions even though the derivative does not exist.

**Only solving the zero-derivative equation.** One must check boundaries, non-differentiable points, and active constraints.

**Confusing stationary points with global minima.** Non-convex functions can have multiple stationary points and saddle points.

**Using linear programming for nonlinear relations without valid transformation.** A linearized model may be an approximation; its error or applicability conditions must be stated.

**Rounding a continuous solution to get an integer solution.** Rounding can violate constraints and does not guarantee optimality. An integer problem must be solved if integrality is a real requirement.

**Choosing an algorithm without examining structure.** Brute force can grow exponentially; a graph algorithm or dynamic programming can exploit structure more efficiently.

**Ignoring units and scales.** Quantities with different units cannot be added arbitrarily; normalization or meaningful weights are required.

**Trusting solver solutions without verification.** Constraints, objective value, tolerances, and optimality status must be verified.

**Equating a model's optimal solution with a good real-world decision.** A model depends on assumptions and data. Verification, sensitivity analysis, and updates when context changes are needed.

## 21. Self-check exercises

**Exercise 1 — Classifying questions.** A team wants to know how processing time changes when increasing the number of CPU cores. Which tool should they start with? Explain.

**Exercise 2 — Choosing tools by variables.** A system needs to decide whether to turn each server on or off. Why might a continuous-variable model and derivatives be unsuitable?

**Exercise 3 — Finding a maximum with calculus.** Given:

\[
f(x)=12x-x^2,\qquad 0\leq x\leq10.
\]

Find the maximum point and the maximum value.

**Exercise 4 — Checking boundaries.** Given:

\[
g(x)=x^2-4x,\qquad 1\leq x\leq5.
\]

Find the minimum value on the interval. State the points that need to be checked.

**Exercise 5 — Profit model.** With:

\[
P(q)=60q-q^2-100,\qquad 0\leq q\leq50,
\]

find the optimal product quantity and maximum profit.

**Exercise 6 — Capacity constraint.** If the model in Exercise 5 adds \(q\leq20\), how does the optimal solution change?

**Exercise 7 — Linear programming.** Solve the problem:

\[
\max 3x+2y
\]

subject to:

\[
x+y\leq4,\quad x\leq2,\quad y\leq3,\quad x,y\geq0.
\]

Identify the vertices to examine and the optimal solution.

**Exercise 8 — Integer variables.** If \(x,y\) in Exercise 7 must be integers, why is the continuous solution not enough to conclude? State an appropriate handling method.

**Exercise 9 — Least squares.** Write a mathematical model to find parameters \(\theta\) such that \(X\theta\) is closest to the observation vector \(y\) in the Euclidean norm. Which tools can be used?

**Exercise 10 — Convexity.** Why does convexity of the objective function over a convex domain help distinguish global optima from local optima?

**Exercise 11 — Multiple objectives.** A system needs to reduce both cost and latency. State one way to combine the two objectives and one limitation to watch out for when choosing weights.

**Exercise 12 — Model analysis.** A solver returns a solution with a very good objective value that violates server capacity. Can that solution be accepted? What needs to be checked?

**Suggested answers:**

1. Use derivatives or sensitivity if the core count is modeled continuously to understand the rate of change; if the core count is an integer, note the discrete domain.
2. On/off variables only take 0 or 1. Intermediate values have no deployment meaning; use integer/binary programming.
3. \(f'(x)=12-2x=0\) gives \(x=6\). Since \(f''(x)=-2<0\), this is a maximum; \(f(6)=36\).
4. \(g'(x)=2x-4=0\) gives \(x=2\). Check \(x=1,2,5\): \(g(1)=-3\), \(g(2)=-4\), \(g(5)=5\). The minimum value is \(-4\) at \(x=2\).
5. \(P'(q)=60-2q=0\), so \(q=30\). Since \(P''(q)=-2<0\), this is a maximum; \(P(30)=60(30)-30^2-100=800\). According to the given model, the maximum value on the interval is 800 at \(q=30\).
6. The new domain is \([0,20]\). Since \(P'(q)=60-2q>0\) on this interval, the optimal solution is bounded at \(q=20\), with value \(P(20)=60(20)-20^2-100=700\).
7. The feasible vertices are \((0,0),(2,0),(2,2),(1,3),(0,3)\). Corresponding objective values: 0, 6, 10, 9, 6. Optimal solution \((2,2)\), value 10.
8. The continuous solution may contain decimals and rounding can break constraints. Use integer programming or enumerate integer options if the domain is small.
9. \(\min_\theta\|X\theta-y\|_2^2\). Derivatives can be used to form normal equations, or QR or SVD to solve stably.
10. For a convex function on a convex domain, every local minimum is a global minimum; the zero-gradient condition is sufficient for a global minimum when the function is differentiable and the point is feasible.
11. For example, \(\min \alpha C(x)+\beta T(x)\), with non-negative weights. Units must be normalized and weights chosen according to actual priorities; the result depends on the choice of weights.
12. No. An infeasible solution does not satisfy the model. Check each constraint, numerical tolerance, units, and input data; then review the model or solver status.

## 22. Learning summary

Calculus and optimization solve two related classes of questions. Calculus describes rates of change, sensitivity, accumulation, and extremum structure of functions. Optimization chooses a best option within a feasible region according to a defined objective.

For continuous, smooth models with suitable structure, derivatives, gradients, Hessians, and Lagrange multipliers are often important tools for analyzing or solving optimization problems. For linear, discrete, multi-stage, or network models, linear programming, integer programming, dynamic programming, and graph algorithms may be more suitable.

Decision quality depends on model quality: variables must have the right type, objectives must reflect the right meaning, constraints must be complete, and units must be consistent. After solving, one must check feasibility, optimality conditions, sensitivity, and agreement with real data.
