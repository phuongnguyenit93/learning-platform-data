# Decision variables, objective functions, and feasible regions

## 1. An optimization problem begins with a choice

Optimization is the process of choosing a best option according to a defined criterion while satisfying the constraints of the problem. In computer science, we encounter optimization problems when allocating resources, scheduling jobs, routing networks, selecting system configurations, or reducing runtime.

For example, a server has finite CPU and memory budgets. We need to decide how many tasks of each type to process in order to maximize throughput without exceeding resources. Such a problem has three core components:

- **Decision variables:** the quantities that we are allowed to choose.
- **Objective function:** a formula that measures the quality of a solution.
- **Feasible region:** the set of all solutions that satisfy the conditions and limits.

An optimization problem can be written in general form as:

\[
\boxed{
\begin{aligned}
\text{Maximize or minimize}\quad & f(x)\\
\text{subject to}\quad & x\in\mathcal F.
\end{aligned}
}
\]

Here \(x\) is the vector of decision variables, \(f(x)\) is the objective function, and \(\mathcal F\) is the feasible region.

The outcome of the problem can be an optimal solution \(x^*\), together with the objective value \(f(x^*)\). Modeling these three components accurately is often more important than choosing the solving algorithm.

## 2. Decision variables

A **decision variable** represents the unknown choices that the solver needs to determine.

If the problem has \(n\) choices, we can group them into a vector:

\[
x=(x_1,x_2,\ldots,x_n)^T.
\]

Each variable needs a clear meaning, unit of measurement, and appropriate domain of values.

### 2.1. Continuous variables

A continuous variable can take any real value within an allowed interval or domain.

Examples:

- \(x\): amount of bandwidth allocated to a service, measured in Mbps.
- \(t\): duration spent on a task, measured in seconds.
- \(r\): fraction of CPU resources assigned to a process.

A continuous variable often has the domain:

\[
x\in\mathbb R,\qquad
0\le x\le U.
\]

This form is suitable for quantities that can be subdivided or modeled as continuous allocations.

### 2.2. Integer variables

An integer variable only takes integer values. It is often used to represent counts of indivisible objects:

\[
x\in\mathbb Z.
\]

For example, the number of servers to rent, the number of virtual machines created, or the number of tasks assigned must be integers. If a variable counts the number of servers and the model allows \(x=2.6\), that solution has no practical meaning.

### 2.3. Binary variables

A binary variable only takes one of two values:

\[
\boxed{x_i\in\{0,1\}.}
\]

We usually adopt the convention:

- \(x_i=1\): select, enable, or perform option \(i\).
- \(x_i=0\): do not select, disable, or do not perform option \(i\).

For example, \(x_i=1\) if a feature is included in a software release. Binary variables are useful when a model involves yes/no, on/off, or select/skip decisions.

### 2.4. Variable domains must reflect the problem

The same quantity may require different domains depending on the context. The number of servers is a non-negative integer variable; CPU share is a continuous variable in \([0,1]\); the decision to enable a feature is a binary variable.

A model can combine multiple variable types:

\[
x_1,x_2\in\mathbb R_{\ge0},\qquad
x_3\in\mathbb Z_{\ge0},\qquad
x_4\in\{0,1\}.
\]

One should not default to treating every variable as a non-negative real number. The value domain is part of the model and can significantly change the optimal solution.

## 3. Objective function

The **objective function** measures what we want to optimize. We may want to maximize profit, throughput, or accuracy; or minimize cost, latency, energy, or error.

General notation:

\[
f:\mathbb R^n\to\mathbb R,\qquad f(x).
\]

Two basic forms:

\[
\max_{x\in\mathcal F} f(x)
\]

and

\[
\min_{x\in\mathcal F} f(x).
\]

A problem must clearly specify the optimization direction. Maximizing profit and minimizing cost are two different objectives, even though they can sometimes be converted into one another if the relationship between the two quantities is defined.

### 3.1. Example of a linear objective function

Suppose each unit of type-A work yields 3 value points and each unit of type-B work yields 2 points. Let \(x\) and \(y\) be the numbers of units chosen. The total value is

\[
\boxed{f(x,y)=3x+2y.}
\]

If we want to achieve the maximum total value, we need to solve

\[
\max 3x+2y.
\]

The coefficients 3 and 2 are problem data, while \(x,y\) are decision variables.

### 3.2. Nonlinear objective functions

Not every objective is a linear combination. For instance, if energy cost rises rapidly with load level \(x\), we can model it as:

\[
f(x)=ax^2+bx+c,\qquad a>0.
\]

If we want to reduce energy cost, we minimize \(f(x)\) over the allowed domain of values.

Another model may contain products between variables, exponential functions, logarithms, or other nonlinear functions. The shape of the objective function affects the solution method and the guarantees on the solution.

### 3.3. Units and optimization direction must be consistent

If the objective function sums multiple quantities, the components must be converted to the same unit or given weights reflecting priority levels. For example, one cannot directly add milliseconds and MB and treat the sum as a meaningful cost without defining a conversion.

If multiple criteria such as latency and energy need to be optimized, one must specify how to handle the trade-off, such as choosing one primary criterion, setting a bound on the other, or constructing a weighted objective function. One should not blindly add criteria with different units.

## 4. Constraints and feasible region

A **constraint** describes the conditions that a solution must satisfy. Constraints may arise from resource limits, business rules, dependency relationships, or technical requirements.

Common forms:

- Inequality constraints:
  \[
  g_i(x)\le b_i.
  \]
- Equality constraints:
  \[
  h_j(x)=c_j.
  \]
- Variable domain constraints:
  \[
  x_i\ge0,\quad x_i\in\mathbb Z,\quad x_i\in\{0,1\}.
  \]

The **feasible region** (or feasible set) is the set of all decision variable vectors that simultaneously satisfy all constraints:

\[
\boxed{
\mathcal F=
\{x\in\mathcal D:
g_i(x)\le b_i,\ 
h_j(x)=c_j
\text{ for all }i,j\}.
}
\]

Here \(\mathcal D\) is the initial domain of definition of the variables, including continuous, integer, or binary conditions.

A solution \(x\) belonging to \(\mathcal F\) is called a **feasible solution**. If it violates at least one constraint, that solution is infeasible, even if its objective function value may be very good.

### 4.1. Resource constraints

Suppose two task types A and B use 2 and 1 units of CPU, respectively. The server has at most 10 CPU units. If \(x,y\) are the numbers of tasks processed, the CPU limit is

\[
2x+y\le10.
\]

If the memory of each task A and B is 1 and 2 GB, respectively, with an 8 GB budget, we also have:

\[
x+2y\le8.
\]

If the numbers of tasks are non-negative:

\[
x\ge0,\qquad y\ge0.
\]

The two resource inequalities and the non-negativity conditions together define the feasible region.

### 4.2. Relationship constraints between decisions

Some constraints do not describe resources but rather logic between choices.

If feature A can only be enabled when feature B is enabled, with binary variables \(x_A,x_B\), we write:

\[
x_A\le x_B.
\]

If two features are mutually exclusive:

\[
x_A+x_B\le1.
\]

If exactly one of the two must be chosen:

\[
x_A+x_B=1.
\]

These expressions turn business rules into mathematical conditions that can be checked.

## 5. General optimization model

An optimization model is commonly presented in the form:

\[
\boxed{
\begin{aligned}
\text{min or max}\quad & f(x_1,\ldots,x_n)\\
\text{subject to}\quad
&g_i(x_1,\ldots,x_n)\le0,
&&i=1,\ldots,m,\\
&h_j(x_1,\ldots,x_n)=0,
&&j=1,\ldots,r,\\
&x\in\mathcal D.
\end{aligned}
}
\]

Where:

- \(x_1,\ldots,x_n\) are the decision variables.
- \(f\) is the objective function.
- \(g_i\) and \(h_j\) describe the constraints.
- \(\mathcal D\) specifies the domain and type of the variables.

An inequality of the form \(g_i(x)\le b_i\) can be put into the form \(g_i(x)-b_i\le0\). This standardization helps present models in the same structure.

## 6. Complete example: allocating tasks to maximize value

A system can process two types of tasks, A and B. Let:

- \(x\): number of units of task A.
- \(y\): number of units of task B.

Each unit of A produces 3 value points, and each unit of B produces 2 points. CPU and memory resources are limited:

- Each unit of A uses 1 unit of CPU, and each unit of B uses 1 unit of CPU; the total is at most 4.
- Each unit of A uses 1 unit of the second resource, and each unit of B uses 2 units; the total is at most 6.
- Negative quantities cannot be processed.

Model:

\[
\boxed{
\begin{aligned}
\max\quad & z=3x+2y\\
\text{subject to}\quad
&x+y\le4,\\
&x+2y\le6,\\
&x\ge0,\quad y\ge0.
\end{aligned}
}
\]

The decision variables are \(x,y\), the objective function is \(z=3x+2y\), and the inequalities form the feasible region.

If \(x,y\) are integer task counts, we must add \(x,y\in\mathbb Z_{\ge0}\). If the model treats them as divisible amounts of work, a continuous domain is appropriate.

### 6.1. Checking a solution

Consider the solution \((x,y)=(2,2)\):

\[
x+y=4\le4,\qquad
x+2y=6\le6.
\]

Since \(x,y\ge0\), this solution is feasible. Objective value:

\[
z=3(2)+2(2)=10.
\]

Consider \((x,y)=(3,2)\):

\[
x+y=5>4.
\]

This solution violates the first constraint, so it is infeasible, even though the objective value of 13 is greater than 10.

Key point: only compare the objective function after ensuring the solution belongs to the feasible region.

## 7. Geometry of the feasible region in two variables

When there are two real variables \(x,y\), each linear constraint represents a half-plane or a line. The intersection of all these regions is the feasible region.

For the model in the previous section:

\[
\begin{aligned}
x+y&\le4,\\
x+2y&\le6,\\
x&\ge0,\quad y\ge0,
\end{aligned}
\]

the feasible region lies in the first quadrant and below the two lines.

Boundary intersections:

- With the \(x\)-axis: \(y=0\), so \(x\le4\) and \(x\le6\); the farthest point is \((4,0)\).
- With the \(y\)-axis: \(x=0\), so \(y\le4\) and \(y\le3\); the farthest point is \((0,3)\).
- Intersection of the two lines:
  \[
  \begin{cases}
  x+y=4,\\
  x+2y=6
  \end{cases}
  \Longrightarrow (x,y)=(2,2).
  \]

The vertices of the feasible region are

\[
(0,0),\quad(4,0),\quad(2,2),\quad(0,3).
\]

Evaluating the objective function at the vertices:

| Vertex | \(z=3x+2y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((4,0)\) | 12 |
| \((2,2)\) | 10 |
| \((0,3)\) | 6 |

Therefore, the optimal solution of the continuous model is

\[
\boxed{x^*=4,\quad y^*=0,\quad z_{\max}=12.}
\]

This example illustrates that the optimal solution does not necessarily lie at the intersection of all constraints. We must examine feasible solutions and evaluate the objective.

For a two-variable linear program whose feasible region is a non-empty bounded polygon, at least one optimal solution always exists at a vertex of the polygon. If the objective function is parallel to an optimal edge, there may be multiple optimal solutions along that edge.

## 8. Feasibility, boundedness, and existence of optimal solutions

These three concepts need to be distinguished.

### 8.1. Empty feasible region

A problem is **infeasible** if there exists no solution that satisfies all constraints:

\[
\mathcal F=\varnothing.
\]

Example:

\[
x\le0,\qquad x\ge1.
\]

No real number satisfies both conditions simultaneously, so the feasible region is empty.

### 8.2. Unbounded objective function

A maximization problem is **unbounded above** if one can find feasible solutions with arbitrarily large objective values. Example:

\[
\max x\quad\text{with }x\ge0.
\]

The feasible region is non-empty, but the objective function increases without bound. Therefore there is no finite maximum value.

Similarly, a minimization problem can be unbounded below.

### 8.3. Feasible solutions exist, yet an extremum may not be attained

Consider the problem:

\[
\min x\quad\text{with }x>0.
\]

The feasible region is non-empty and the objective value has a lower bound of 0. However, \(x=0\) does not belong to the feasible region, so no point attains the minimum value. The infimum is 0, but the minimum does not exist.

In many practical optimization models, constraints are written using non-strict inequalities and the feasible region is closed. That helps avoid some cases where the extremum is not attained, though one still needs to check solution existence conditions.

### 8.4. Sufficient condition for an optimal solution to exist

A fundamental result from analysis and topology is: if the feasible region \(\mathcal F\) is non-empty and compact (closed and bounded in a finite-dimensional space), and the objective function \(f\) is continuous, then \(f\) attains both its minimum and maximum values on \(\mathcal F\).

This is a consequence of the Weierstrass theorem. Compactness is a sufficient condition, not a necessary condition for every specific problem.

## 9. Global and local optimal solutions

A feasible solution \(x^*\) is a **global optimal solution** (global minimizer) of a minimization problem if

\[
f(x^*)\le f(x)
\quad\text{for all }x\in\mathcal F.
\]

For a maximization problem, the inequality reverses:

\[
f(x^*)\ge f(x)
\quad\text{for all }x\in\mathcal F.
\]

A solution is a **local optimal solution** if it is optimal compared to feasible solutions sufficiently close to it. Specifically, there exists \(\varepsilon>0\) such that the optimality condition holds for all \(x\in\mathcal F\) satisfying \(\|x-x^*\|<\varepsilon\).

A local optimal solution may not be a global optimal solution. This commonly occurs in nonlinear problems with multiple extrema.

### 9.1. Example with multiple local extrema

Consider the single-variable function

\[
f(x)=x^4-2x^2
\]

on the interval \([-2,2]\). Derivative:

\[
f'(x)=4x^3-4x=4x(x^2-1).
\]

The stationary points are \(x=-1,0,1\). We have:

\[
f(-1)=f(1)=-1,\qquad f(0)=0.
\]

The two points \(-1\) and \(1\) are global minima on the interval, while \(0\) is a local maximum. This example shows that merely finding a stationary point is not enough to identify the global optimal solution.

### 9.2. Multiple optimal solutions

A problem can have multiple different solutions that all achieve the same best objective value. For instance, if

\[
\max x+y
\]

subject to \(x+y\le1,\ x,y\ge0\), every point on the segment \(x+y=1\) in the first quadrant is optimal with value 1.

When there are multiple optimal solutions, additional secondary criteria may be needed to pick a solution that is easier to deploy, less risky, or fairer.

## 10. Convexity and its role in optimization

A set \(\mathcal F\) is called **convex** if for all \(x,y\in\mathcal F\) and all \(t\in[0,1]\),

\[
tx+(1-t)y\in\mathcal F.
\]

This means the line segment connecting any two points in the set lies entirely within the set.

A function \(f\) is **convex** if

\[
f(tx+(1-t)y)
\le tf(x)+(1-t)f(y)
\]

for all \(x,y\) in the domain and \(t\in[0,1]\). A concave function satisfies the reverse inequality.

A very useful property:

- For minimizing a convex function over a convex region, every local minimum is a global minimum.
- For maximizing a concave function over a convex region, every local maximum is a global maximum.

If the function is strictly convex on a convex region, the global minimum, if it exists, is unique.

Linear programming is a special case: the objective function is linear and the feasible region is formed by linear constraints. Its feasible region is a convex set.

## 11. Linear programming and other problem types

Based on the structure of the objective function, constraints, and variable domains, we commonly distinguish:

| Model type | Characteristics |
|---|---|
| Linear programming (LP) | Objective function and all constraints are linear; variables are usually continuous |
| Integer programming (IP) | Some or all variables must take integer values |
| Binary integer programming | Decision variables belong to \(\{0,1\}\) |
| Nonlinear programming (NLP) | Objective function or at least one constraint is nonlinear |
| Convex optimization | Objective function and constraint region have convex structure matching the optimization direction |

A model with a linear objective function but integer variables is still integer programming, not continuous linear programming in the usual sense.

Integer or binary constraints can make the feasible region discrete, no longer a continuous region. In that case, geometric results for continuous linear programming cannot be applied directly.

## 12. Application example: selecting software features within a budget limit

A development team has \(n\) candidate features. Feature \(i\) has:

- Expected value \(v_i\).
- Implementation cost \(c_i\).
- Decision variable \(x_i\in\{0,1\}\), equal to 1 if the feature is selected and 0 if not.

The maximum implementation budget is \(B\). The model for selecting the set of features with the highest total value:

\[
\boxed{
\begin{aligned}
\max\quad &\sum_{i=1}^{n}v_ix_i\\
\text{subject to}\quad
&\sum_{i=1}^{n}c_ix_i\le B,\\
&x_i\in\{0,1\},\quad i=1,\ldots,n.
\end{aligned}
}
\]

If feature A requires feature B to be selected, we add:

\[
x_A\le x_B.
\]

If two features cannot be deployed together:

\[
x_A+x_B\le1.
\]

If at least one feature must be selected:

\[
\sum_{i=1}^{n}x_i\ge1.
\]

This model shows that binary decision variables can directly represent selection choices, while constraints turn business rules into formulas.

## 13. Distinguishing input data from decision variables

A clear model must separate **known parameters** from **variables to be found**.

Example in a resource allocation problem:

| Symbol | Meaning | Role |
|---|---|---|
| \(x_i\) | Amount of resource allocated to service \(i\) | Decision variable |
| \(c_i\) | Cost per unit of resource | Parameter |
| \(B\) | Total budget | Parameter |
| \(v_i\) | Value per unit | Parameter |
| \(x_i\ge0\) | Non-negative resource | Domain constraint |
| \(\sum c_ix_i\le B\) | Total cost does not exceed budget | Constraint |

Parameters are supplied by the data or assumptions of the problem. Decision variables are the values the optimization algorithm must choose.

If parameters are mistaken for variables, the model may allow the solver to alter real-world data that cannot be controlled, leading to meaningless results.

## 14. Process of building an optimization model

When turning a real-world situation into a mathematical model, one can follow these steps:

1. **Identify the goal:** which quantity do we want to increase or decrease? Clearly define the unit and measurement method.
2. **Choose decision variables:** each variable must represent a controllable choice; clearly state its unit and value domain.
3. **Collect parameters:** separate known data from the quantities to be found.
4. **Write the objective function:** express the criterion to optimize as a formula in terms of the decision variables.
5. **Write constraints:** translate resource limits, business rules, and logical conditions into equations or inequalities.
6. **Determine the feasible region:** combine all constraints and variable domains.
7. **Test a few solutions:** try substituting values to spot sign errors, unit errors, or missing conditions.
8. **Analyze feasibility and boundedness:** check whether any solution exists and whether the objective function can increase or decrease without bound.
9. **Choose a solution method:** based on linear, nonlinear, continuous, integer, or binary structure.
10. **Interpret the solution:** translate mathematical results into practical decisions, re-checking constraints and assumptions.

A good model needs to accurately reflect the goal and important limits. An optimal solution of a model is only meaningful within the scope of the assumptions put into it.

## 15. Common misconceptions

- **Confusing decision variables with parameters:** variables are what need to be chosen; parameters are input data treated as known.
- **Writing only the objective function and forgetting constraints:** a solution with a high objective value that violates limits is not a valid solution.
- **Failing to specify variable domains:** the number of servers cannot be an arbitrary real number; on/off decisions require binary variables.
- **Confusing the feasible region with the optimal solution set:** the feasible region contains all valid solutions; optimal solutions are only those achieving the best value.
- **Assuming every problem has an optimal solution:** the feasible region may be empty, the objective may be unbounded, or the extremum may not be attained.
- **Confusing local optima with global optima:** a point that is best in a neighborhood is not necessarily best over the entire region.
- **Ignoring units:** quantities in the objective function or constraints must be combined meaningfully.
- **Using a continuous model for discrete decisions:** fractional solutions may be impossible to implement if object counts must be integers.
- **Optimizing one quantity while forgetting side effects:** if multiple goals must be balanced, trade-offs must be modeled or appropriate constraints added.

## 16. Self-check exercises

**Exercise 1.** A system processes two types of tasks. Each task A generates 5 value points and uses 2 units of CPU; each task B generates 3 value points and uses 1 unit of CPU. Total CPU cannot exceed 10. Let \(x,y\) be the numbers of tasks A and B. Write the model to maximize value, and determine the domain of the variables if tasks cannot be subdivided.

**Exercise 2.** For the model in Exercise 1, check whether the solution \((x,y)=(3,4)\) is feasible. If feasible, compute the objective value.

**Exercise 3.** A project has three features with costs 4, 3, 5 and values 8, 6, 10, respectively. The maximum budget is 8. Define binary variables and write the model to select features maximizing value.

**Exercise 4.** Explain the difference between an empty feasible region and a problem that has a feasible region but an objective function unbounded above.

**Exercise 5.** Consider the problem \(\min x\) with \(x>0\). Does the problem have a feasible solution? Does it have an optimal solution? What is the infimum value?

**Exercise 6.** Distinguish between local and global optimal solutions. Why does convex optimization play an important role?

**Exercise 7.** A variable represents the number of servers to launch. Should a continuous, integer, or binary domain be chosen? Explain.

**Check answers:**

- Exercise 1: The model is

\[
\begin{aligned}
\max\quad &z=5x+3y\\
\text{subject to}\quad
&2x+y\le10,\\
&x,y\in\mathbb Z_{\ge0}.
\end{aligned}
\]

- Exercise 2: For \((3,4)\), the CPU usage is \(2(3)+4=10\), which does not exceed the limit. The solution is feasible and the objective value is \(5(3)+3(4)=27\).

- Exercise 3: Let \(x_i=1\) if feature \(i\) is selected, and 0 otherwise. Model:

\[
\begin{aligned}
\max\quad &8x_1+6x_2+10x_3\\
\text{subject to}\quad
&4x_1+3x_2+5x_3\le8,\\
&x_1,x_2,x_3\in\{0,1\}.
\end{aligned}
\]

- Exercise 4: An empty feasible region means there is no solution satisfying all constraints. A problem unbounded above has at least one feasible solution but can produce arbitrarily large objective values, so there is no finite maximum.

- Exercise 5: There are feasible solutions because every \(x>0\) is valid. There is no minimum value attained because 0 does not belong to the domain. The infimum equals 0.

- Exercise 6: A local solution is only best within a neighborhood; a global solution is best over the entire feasible region. For minimizing a convex function over a convex region, every local minimum is a global minimum, making finding and verifying solutions more reliable.

- Exercise 7: A non-negative integer variable should be used because the number of servers is a discrete count that can be 0, 1, 2, ... If only modeling the decision of whether or not to deploy a fixed server cluster, a binary variable may be appropriate.

A clear optimization model must identify what we are allowed to choose, which quantity we want to optimize, and which limits must be respected. Decision variables describe choices, the objective function measures solution quality, and the feasible region filters out invalid solutions. These three components form the foundation for studying linear, integer, and nonlinear optimization methods.
