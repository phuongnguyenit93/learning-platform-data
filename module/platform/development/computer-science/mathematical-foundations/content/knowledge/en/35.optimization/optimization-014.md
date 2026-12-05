# Discrete optimization modeling and limits of continuous relaxation

## 1. Why is discrete optimization needed?

Many decisions in computer science can only take discrete values. We may choose whether to deploy a server or not, assign a job to exactly one machine, enable a feature or leave it out, or choose a set of edges to form a route. These decisions cannot be split into arbitrary fractions.

A continuous optimization model allows decision variables to take any real value in a domain. That modeling approach is computationally convenient, but can produce plans that cannot be deployed, such as choosing 2.4 servers or assigning 0.6 of a job to a machine.

**Discrete optimization** models decisions using integer or binary variables. When both the objective function and constraints are linear, we obtain an integer linear programming or mixed-integer linear programming problem.

Core concepts of this lesson:

- **Integer variable:** represents a count or index that must be an integer.
- **Binary variable:** represents a yes/no decision using 0 or 1.
- **Integer model:** requires some or all variables to be integer.
- **Continuous relaxation:** drops the integrality condition to create an easier problem, often used as a bound for the original problem.

The goal is not merely writing formulas. We need to understand which variables are truly discrete, how to translate business rules into constraints, and what is lost when allowing variables to take fractional values.

## 2. Integer and binary variables

### 2.1. Integer variables

Integer variables are commonly used for count quantities:

\[
x_i\in\mathbb Z.
\]

If \(x_i\) represents the number of servers, number of processes, or number of jobs processed, the domain is typically

\[
x_i\in\mathbb Z_{\ge0}=\{0,1,2,\ldots\}.
\]

If a variable represents a quantity with an upper bound \(U_i\), we can write

\[
0\le x_i\le U_i,\qquad x_i\in\mathbb Z.
\]

Upper bounds not only reflect reality but also make the model tighter and can reduce the search effort.

### 2.2. Binary variables

A binary variable is an integer variable whose domain consists of only two values:

\[
\boxed{z_i\in\{0,1\}.}
\]

By convention, \(z_i=1\) when the choice is made and \(z_i=0\) when it is not made. For example:

- \(z_i=1\): deploy server \(i\).
- \(z_i=1\): include feature \(i\) in the product.
- \(z_i=1\): use edge \(i\) in the route.
- \(z_i=1\): assign the job to the corresponding machine.

Binary variables are especially useful for modeling logical conditions between choices.

### 2.3. Continuous variables combined with integer variables

Many problems contain both discrete decisions and divisible quantities. For example, deciding whether to open a data center is binary, while the amount of electrical power allocated to that center is continuous.

A model can have the form:

\[
x\in\mathbb Z^p,\qquad
z\in\{0,1\}^r,\qquad
y\in\mathbb R^q.
\]

When only a subset of variables must be integer, we call it **mixed-integer linear programming** (MILP). If all decision variables must be integer, it is **integer linear programming** (ILP).

## 3. Integer linear programming model

A mixed-integer maximization model can be written as:

\[
\boxed{
\begin{aligned}
\max\quad & c^Tx+d^Ty\\
\text{subject to}\quad
& Ax+By\le b,\\
& Ex+Fy=h,\\
& x\in\mathbb Z^p,\quad y\in\mathbb R^q.
\end{aligned}
}
\]

Where:

- \(x\) is the vector of integer variables.
- \(y\) is the vector of continuous variables.
- \(c,d,A,B,E,F,b,h\) are known data.
- The equalities and inequalities describe the problem's limits.

Binary variables can be declared separately or viewed as integer variables with additional bounds \(0\le z_i\le1\).

The feasible region of the model is the set of solutions satisfying all constraints and variable domain conditions. Because of the integrality condition, this region often consists of discrete points or separated continuous slices.

An important difference from continuous linear programming is that a solution with fractional coordinates may not belong to the feasible region of the integer model, even if it satisfies all linear inequalities.

## 4. Encoding selection rules with binary variables

Binary variables allow translating business rules into algebraic formulas.

### 4.1. Choosing at most one option

If there are \(n\) options and \(z_i=1\) when option \(i\) is chosen, the condition to choose at most one option is

\[
\boxed{\sum_{i=1}^{n}z_i\le1.}
\]

The condition to choose exactly one option is

\[
\boxed{\sum_{i=1}^{n}z_i=1.}
\]

The condition that at least one option must be chosen is

\[
\sum_{i=1}^{n}z_i\ge1.
\]

### 4.2. Mutually exclusive choices

If A and B cannot be chosen simultaneously:

\[
\boxed{z_A+z_B\le1.}
\]

Since each variable can only take 0 or 1, this constraint excludes the case where both equal 1.

### 4.3. One choice depending on another

If A can only be chosen when B is also chosen:

\[
\boxed{z_A\le z_B.}
\]

If \(z_A=1\), the inequality forces \(z_B=1\). If \(z_A=0\), B may or may not be chosen.

If choosing A requires choosing both B and C:

\[
z_A\le z_B,\qquad z_A\le z_C.
\]

### 4.4. Linking continuous variables to an on/off decision

Suppose \(y\) is the amount of resource allocated to a service and \(z\) indicates whether the service is activated. If the maximum resource amount is \(U\), we write

\[
\boxed{0\le y\le Uz,\qquad z\in\{0,1\}.}
\]

- If \(z=0\), the constraint forces \(y=0\).
- If \(z=1\), we allow \(0\le y\le U\).

If the service, once enabled, must receive at least \(L\) units of resource, we can add

\[
y\ge Lz.
\]

Combining the two constraints:

\[
Lz\le y\le Uz.
\]

When \(z=0\), \(y=0\); when \(z=1\), \(L\le y\le U\).

### 4.5. Fixed activation cost

Suppose each unit of resource costs \(c\), while opening the service incurs a fixed cost \(F\). Using variable \(y\) for the resource amount and \(z\) for the decision to open the service, the total cost is

\[
\boxed{cy+Fz.}
\]

The constraint \(y\le Uz\) ensures that no resource can be allocated if the service has not been activated. This is a common pattern in scheduling, facility opening, server leasing, and configuration selection.

### 4.6. Modeling an OR condition

Suppose at least one of two linear conditions \(g_1(x)\le0\) or \(g_2(x)\le0\) must hold. We can use a binary variable \(z\) and sufficiently large constants \(M_1,M_2\):

\[
\begin{aligned}
g_1(x)&\le M_1z,\\
g_2(x)&\le M_2(1-z),\\
z&\in\{0,1\}.
\end{aligned}
\]

If \(z=0\), the first condition enforces \(g_1(x)\le0\); if \(z=1\), the second condition enforces \(g_2(x)\le0\). The remaining condition is relaxed by the constant \(M\).

This encoding is only valid when \(M_1,M_2\) are large enough not to accidentally exclude valid solutions, yet they should not be chosen overly large. Overly large constants can weaken the model, cause numerical errors, and slow down the solver. Tight bounds should be derived from variable domains whenever possible.

## 5. Complete example: the 0–1 knapsack problem

A person has three items to choose to carry. Each item can only be chosen or omitted:

| Item | Value | Weight |
|---|---:|---:|
| 1 | 10 | 6 |
| 2 | 7 | 4 |
| 3 | 4 | 3 |

The maximum capacity of the knapsack is 9 weight units.

Set

\[
x_i=
\begin{cases}
1,&\text{if item }i\text{ is chosen},\\
0,&\text{if item }i\text{ is omitted}.
\end{cases}
\]

Value maximization model:

\[
\boxed{
\begin{aligned}
\max\quad &10x_1+7x_2+4x_3\\
\text{subject to}\quad
&6x_1+4x_2+3x_3\le9,\\
&x_1,x_2,x_3\in\{0,1\}.
\end{aligned}
}
\]

We check the feasible choices:

- Choose items 1 and 3: weight \(6+3=9\), value \(10+4=14\).
- Choose items 2 and 3: weight \(4+3=7\), value \(7+4=11\).
- Choose item 1 alone: value 10.
- Choose item 2 or item 3 alone: values 7 and 4, respectively.
- Cannot choose items 1 and 2 simultaneously because weight \(6+4=10>9\).

Hence the optimal integer solution is

\[
\boxed{x^*=(1,0,1),\qquad z_{\mathrm{IP}}=14.}
\]

The value 14 is the best outcome among valid integer choices.

## 6. What is continuous relaxation?

To solve an integer problem, we often create an easier problem by dropping the integrality condition on the variables. This operation is called **continuous relaxation** (LP relaxation).

For the knapsack problem above, we replace

\[
x_i\in\{0,1\}
\]

with

\[
0\le x_i\le1.
\]

The relaxed problem becomes:

\[
\boxed{
\begin{aligned}
\max\quad &10x_1+7x_2+4x_3\\
\text{subject to}\quad
&6x_1+4x_2+3x_3\le9,\\
&0\le x_1,x_2,x_3\le1.
\end{aligned}
}
\]

Now the model allows choosing a fraction of an item. For instance, \(x_1=5/6\) can be interpreted as taking five-sixths of item 1 in the mathematical model, even though that choice is invalid if the item cannot be divided.

In this example, the value-to-weight ratio of item 2 is \(7/4=1.75\), item 1 is \(10/6=5/3\), and item 3 is \(4/3\). For a fractional knapsack problem with only a single capacity constraint, the optimal LP solution takes items in decreasing order of value/weight ratio. Thus, we take all of item 2 first, then use the remaining capacity for item 1:

\[
x_2=1,\qquad x_1=\frac56,\qquad x_3=0.
\]

The weight equals

\[
4+6\cdot\frac56=9,
\]

and the objective value is

\[
7+10\cdot\frac56
=7+\frac{25}{3}
=\frac{46}{3}
\approx15.333.
\]

Therefore,

\[
\boxed{z_{\mathrm{LP}}=\frac{46}{3}>14=z_{\mathrm{IP}}.}
\]

Continuous relaxation achieves a higher value because it is allowed to use fractional solutions that the integer problem forbids.

## 7. Why does relaxation produce a bound?

When dropping the integrality condition while keeping the other linear constraints unchanged, every feasible integer solution remains a feasible solution of the relaxed problem. Therefore:

\[
\boxed{\mathcal F_{\mathrm{IP}}\subseteq\mathcal F_{\mathrm{LP}}.}
\]

The relaxed problem optimizes over a domain larger than or equal to the original domain. The bound direction depends on the optimization direction.

### 7.1. Maximization problems

For a maximization problem, the relaxed domain is larger, so the optimal value cannot be lower than the integer optimal value:

\[
\boxed{z_{\mathrm{IP}}\le z_{\mathrm{LP}}.}
\]

The LP solution is an **upper bound** for the optimal value of the integer problem. In the knapsack example:

\[
14\le15.333.
\]

The LP solution is not a valid integer solution, but its value tells us that no integer solution can be better than this upper bound.

### 7.2. Minimization problems

For a minimization problem, the larger relaxed domain can contain additional solutions with lower cost. Therefore:

\[
\boxed{z_{\mathrm{LP}}\le z_{\mathrm{IP}}.}
\]

The LP solution is a **lower bound** for the integer optimal value.

### 7.3. Summary of bound directions

| Problem type | Relation | Role of LP solution |
|---|---|---|
| Maximization | \(z_{\mathrm{IP}}\le z_{\mathrm{LP}}\) | Upper bound |
| Minimization | \(z_{\mathrm{LP}}\le z_{\mathrm{IP}}\) | Lower bound |

We must distinguish between the objective value and the solution itself. The LP solution can provide a very useful bound even when its solution vector violates integrality.

If the relaxed problem has no feasible solution, then the integer problem has none either, because every feasible integer solution must belong to the LP domain. Conversely, the LP having a feasible solution does not guarantee that the integer problem has a feasible solution. For example, the system \(2x=1\) has the LP solution \(x=1/2\), but has no solution if \(x\in\mathbb Z\) is required.

## 8. Integrality gap

The difference between the optimal value of the integer problem and the relaxed problem is called the **integrality gap**.

For a maximization problem with a positive integer optimal value, one can use the ratio

\[
\boxed{
\text{Gap ratio}=\frac{z_{\mathrm{LP}}}{z_{\mathrm{IP}}}\ge1.
}
\]

We can also examine the additive gap:

\[
z_{\mathrm{LP}}-z_{\mathrm{IP}}\ge0.
\]

For a minimization problem with a positive optimal value, a commonly used ratio convention is

\[
\frac{z_{\mathrm{IP}}}{z_{\mathrm{LP}}}\ge1.
\]

The ratio definition needs to be stated clearly because sources may use different conventions. When the optimal value is 0 or can be negative, the ratio is no longer appropriate; in that case one should use the additive difference or a separately specified definition.

In the knapsack example:

\[
z_{\mathrm{LP}}=\frac{46}{3},\qquad z_{\mathrm{IP}}=14.
\]

The additive gap is

\[
\frac{46}{3}-14=\frac43.
\]

The ratio is

\[
\frac{z_{\mathrm{LP}}}{z_{\mathrm{IP}}}
=\frac{46/3}{14}
=\frac{23}{21}
\approx1.0952.
\]

The relaxation has an upper bound about 9.52% higher than the integer solution according to this ratio. The smaller the gap, the more useful the LP bound usually is for assessing the quality of an integer solution.

## 9. Why can't we just round the LP solution?

A natural idea is to solve the LP problem and then round fractional variables to 0 or 1. This approach does not guarantee preserving feasibility or achieving a good solution.

In the knapsack example, the LP solution is

\[
(x_1,x_2,x_3)=\left(\frac56,1,0\right).
\]

If we round \(x_1=5/6\) up to 1, we get \((1,1,0)\), which has weight

\[
6+4=10>9,
\]

thus violating the capacity constraint.

If we round \(x_1\) down to 0, we get \((0,1,0)\), whose value is only 7, lower than the optimal integer solution of 14.

Therefore, rounding can:

- Produce a solution that violates constraints.
- Produce a feasible solution of low quality.
- Fail to exploit the combinatorial structure of the problem.

A rounding algorithm with guarantees must be designed according to the specific structure of the problem and must have proofs of both feasibility and solution quality. There is no universal rounding rule that correctly solves every integer problem.

## 10. Using relaxation in branch-and-bound

A common method for solving integer programming is **branch-and-bound**. The idea is to use LP solutions to produce bounds, then partition the problem into subproblems to gradually prune regions that cannot contain a better solution.

General procedure:

1. Solve the LP relaxation of the current model.
2. If the LP is infeasible, prune the current node.
3. If the LP solution satisfies all integrality conditions, it is a feasible integer solution and can update the best solution found so far.
4. If there are fractional integer variables, choose one variable to branch on.
5. For an integer variable \(x_j=2.4\), create two branches:
   \[
   x_j\le2,\qquad x_j\ge3.
   \]
6. Solve the child LP subproblems and use bounds to prune branches that cannot improve on the best known solution.
7. Continue until every branch has been processed or pruned by a valid rule.

For a maximization problem, if a node's upper bound does not exceed the value of the best currently known integer solution, that node can be pruned. For a minimization problem, if a node's lower bound is no better than the best currently known integer solution, that node can also be pruned.

Some solvers also add **cutting planes**: adding linear constraints that are valid for all integer solutions yet cut off part of the fractional region. These constraints tighten the LP relaxation without removing any valid integer solutions.

Branch-and-bound is an exact search framework. In the worst case, the number of nodes can grow very large; however, good bounds and tight models often help prune many branches early.

## 11. When does continuous relaxation give an exact integer solution?

There are problems where the optimal solution of the LP relaxation is automatically integer. In such cases, continuous relaxation does not change the optimal value and we can solve the integer problem with an LP solver.

An important sufficient condition involves **total unimodularity** (TU).

A matrix \(A\) is called totally unimodular if the determinant of every square submatrix of \(A\) takes only one of three values:

\[
\{-1,0,1\}.
\]

For a model of the form

\[
Ax\le b,\qquad x\ge0,
\]

if \(A\) is totally unimodular and \(b\) has integer entries, the vertices of the corresponding polyhedral region are integer points. When the LP problem has an optimal solution attained at a vertex, an integer optimal LP solution exists.

This creates a class of problems where we do not need to branch to enforce integrality.

Structures that often have the TU property or are related to it include some network flow and bipartite matching models. However, not every constraint matrix of a graph problem automatically has the TU property; the specific structure must be checked.

### 11.1. Example: network flow problem

In a flow problem, flow conservation constraints at nodes have the form total incoming flow equals total outgoing flow. The node-edge incidence matrix of a directed graph is a totally unimodular matrix.

If edge capacities and supply/demand amounts are all integers, the linear flow model can have an integer optimal solution. Thus, even if we solve via continuous LP, the resulting flow on each edge remains integer under standard conditions.

This is an important example showing that continuous relaxation does not always produce fractional solutions. The mathematical structure of the constraints can guarantee integrality of the optimal solution.

## 12. Computational difficulty of discrete optimization

Linear programming has algorithms that solve it efficiently in the theoretical sense under the standard model. In contrast, general integer linear programming can be very hard.

The 0–1 knapsack problem is a classic example of an NP-hard combinatorial optimization problem. As the number of binary variables increases, the number of potential choice combinations can reach \(2^n\).

This does not mean every integer problem is equally hard. Certain special structures, such as network flows or bipartite matching, have efficient specialized algorithms. Some problems can be solved well in practice thanks to tight bounds, sparse structure, or a small number of integer variables.

LP relaxation plays an important role because it:

- Usually solves faster than the integer problem.
- Provides an upper or lower bound to evaluate solutions.
- Supports branch-and-bound and branching methods.
- Helps detect overly weak models if the integrality gap is large.
- Can suggest initial solutions or structure for specialized rounding algorithms.

However, an LP solution is not automatically deployable, and a weak LP bound can make solving the integer problem time-consuming.

## 13. How to make a discrete model tighter

A logically correct model with overly loose bounds can be very hard to solve. Several principles help improve a model:

1. **Use the right variable domains:** counts of objects use integer variables; yes/no decisions use binary variables; divisible resource quantities use continuous variables.
2. **Include reasonable bounds:** if the maximum quantity is known to be \(U\), explicitly write \(x\le U\).
3. **Avoid overly large Big-M constants:** derive \(M\) from realistic bounds on variables and constraints.
4. **Encode logic directly:** use simple binary constraints such as \(z_A\le z_B\) or \(z_A+z_B\le1\) when appropriate.
5. **Check units and semantics:** ensure each equation accurately reflects resource quantities or business conditions.
6. **Find lower and upper bounds:** good bounds help the solver prune branches earlier.
7. **Examine special structure:** networks, flows, matchings, and TU matrices may allow solving by LP while still obtaining integer solutions.

A tight model not only makes the solver faster; it also helps readers clearly understand the actual limits of the system.

## 14. Modeling workflow and relaxation evaluation

When solving a discrete optimization problem, one can follow this sequence:

1. Identify which decisions are yes/no choices, which are counts, and which are continuous quantities.
2. Define variables and explicitly state each variable's value domain.
3. Write the objective function in terms of the decision variables.
4. Translate resource limits, dependencies, and exclusions into constraints.
5. Verify a few plans by substituting them directly into the model.
6. Form the LP relaxation by replacing integrality conditions with the appropriate continuous domain.
7. Compare the LP optimal value with a found integer solution to understand bound quality.
8. If an exact solution is needed, use an integer solver or branch-and-bound / cutting planes methods.
9. If rounding is desired, feasibility must be checked and a problem-specific guarantee must hold.
10. Report the solution, objective value, resource usage, and optimality bound if available.

For a maximization problem, a feasible integer solution gives a lower bound on the optimal value, while the LP relaxation gives an upper bound. For a minimization problem, a feasible integer solution gives an upper bound on the optimal cost, while the LP relaxation gives a lower bound. When the two bounds are equal, the current integer solution is proven globally optimal.

## 15. Common misconceptions

- **Using continuous variables for indivisible quantities:** the model might suggest 2.5 servers or 0.4 features.
- **Assuming every variable must be integer:** many resource quantities remain continuous; only truly discrete decisions need integrality conditions.
- **Confusing the LP solution with an integer solution:** fractional solutions of the relaxation are usually invalid for the original problem.
- **Reversing bound directions:** LP gives an upper bound in maximization and a lower bound in minimization.
- **Arbitrary rounding:** rounding can violate constraints or produce low-quality solutions.
- **Choosing Big-M too large:** can weaken the relaxation and cause numerical issues.
- **Assuming LP relaxation always has a positive integrality gap:** some models have integral structure so the LP solution is already integer.
- **Assuming a feasible LP solution guarantees the integer problem is feasible:** that is false; the integer domain may contain no points at all.
- **Assuming every integer problem is practically unsolvable:** structure, size, and model quality determine practical difficulty.
- **Reporting only the objective value:** one must check whether the solution satisfies all conditions and matches the actual decision types.

## 16. Self-check exercises

**Exercise 1.** A team can choose at most one of three vendors. Let \(z_1,z_2,z_3\) be binary variables. Write the constraint representing this condition and the condition that exactly one vendor must be chosen.

**Exercise 2.** A service is allocated resource \(y\) only if activated by binary variable \(z\). Given \(0\le y\le100\), write the constraint linking the two variables.

**Exercise 3.** A maximization problem has an integer optimal value of 80 and an LP relaxation optimal value of 92. Compute the additive gap and the integrality gap ratio under the convention \(z_{\mathrm{LP}}/z_{\mathrm{IP}}\).

**Exercise 4.** A minimization problem has an LP optimal value of 15 and an integer optimal value of 18. Which bound does the LP value serve as?

**Exercise 5.** Why might an LP solution \((x_1,x_2)=(0.5,1)\) of a two-project selection problem not be a valid plan? State one reason why rounding this solution does not guarantee optimality.

**Exercise 6.** Describe the two branches created when branch-and-bound selects the integer variable \(x_j=3.7\).

**Exercise 7.** State a sufficient condition involving a totally unimodular matrix for the LP relaxation to have an integer optimal solution.

**Exercise 8.** Why can the LP relaxation of a maximization problem be used as an upper bound for the integer problem?

**Check answers:**

- Exercise 1: At most one vendor:
  \[
  z_1+z_2+z_3\le1.
  \]
  Choosing exactly one:
  \[
  z_1+z_2+z_3=1,\qquad z_i\in\{0,1\}.
  \]

- Exercise 2:
  \[
  0\le y\le100z,\qquad z\in\{0,1\}.
  \]
  When \(z=0\), \(y=0\); when \(z=1\), the resource can lie in \([0,100]\).

- Exercise 3: The additive gap is \(92-80=12\). The ratio is
  \[
  \frac{92}{80}=1.15.
  \]

- Exercise 4: This is a minimization problem, so the LP value of 15 is a lower bound for the integer optimal value of 18.

- Exercise 5: Project selection variables usually must belong to \(\{0,1\}\), so \(x_1=0.5\) does not represent a valid choose/omit decision. Rounding up may violate the budget; rounding down may miss a high-value combination. There is no general optimality guarantee without an appropriate rounding algorithm.

- Exercise 6: Create two branches:
  \[
  x_j\le3,\qquad x_j\ge4.
  \]
  The two branches cover all possible integer values of \(x_j\).

- Exercise 7: If the constraint matrix is totally unimodular and the right-hand side vector is integer, the vertices of the polyhedral region are integer. When the LP has an optimal solution attained at a vertex, an integer optimal solution exists.

- Exercise 8: The integer feasible region is a subset of the LP relaxation feasible region. Maximizing over a larger set cannot yield a smaller optimal value, so \(z_{\mathrm{IP}}\le z_{\mathrm{LP}}\).

Discrete optimization models indivisible decisions using integer and binary variables. Continuous relaxation enlarges the feasible region to create an easier problem and provides bounds for the original problem. The usefulness of the bound depends on the integrality gap; structures such as total unimodularity can make this gap zero, while general models typically require branch-and-bound or specialized integer methods to find valid solutions and prove optimality.
