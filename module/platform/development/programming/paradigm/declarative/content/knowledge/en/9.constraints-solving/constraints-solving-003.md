# Feasibility conditions and objective functions

In a constraint problem, we describe allowed choices, the rules a solution must follow, and the criteria used to evaluate solutions. Two questions must be kept separate: **does a solution exist that satisfies all conditions** and **among valid solutions, which one is best according to the chosen criterion**. The first question concerns feasibility; the second concerns optimization.

A solver takes a model consisting of decision variables, value domains, constraints, and optionally an objective function. It finds an assignment of values satisfying the model, or finds an optimal assignment if the problem has an objective. This style of description is declarative: the modeler states what is allowed and what is desired; the solver selects variable values and an appropriate search strategy.

## 1. Four components of a constraint model

A basic model typically has four components:

1. **Decision variables:** the values the solver needs to choose.
2. **Domains:** the set of values each variable is allowed to take.
3. **Constraints:** the conditions an assignment must satisfy.
4. **Objective function:** a measure used to rank valid solutions, if the problem requires optimization.

For example, a workshop manufactures two products A and B. We need to decide how many units of each product to manufacture in a day:

- x: number of units of product A.
- y: number of units of product B.

Production quantities must be non-negative integers. This is the value domain:

\[
x,y \in \mathbb{Z}_{\ge 0}
\]

If the workshop has raw material limits, machine-hour limits, and demand limits, we add constraints. If each unit of A yields 40 units of profit and each unit of B yields 30 units, we can maximize profit:

\[
\max \; 40x + 30y
\]

Decision variables describe what we do not yet know; domains define the scope of choices; constraints determine which choices are accepted; the objective function evaluates accepted choices.

## 2. The feasible solution set

Let D be the product of the domains of all decision variables. Each element in D is an assignment of values to all variables. Constraints eliminate invalid assignments.

If a model has inequality constraints \(g_i(x) \le 0\) and equality constraints \(h_j(x)=0\), the feasible solution set can be written:

\[
F = \{x \in D \mid g_i(x)\le 0,\; h_j(x)=0
      \text{ for all } i,j\}
\]

F is called the **feasible set** or **feasible region**.

- If \(F\) has at least one element, the problem is feasible.
- If \(F\) is empty, the problem is infeasible.
- If domains are unbounded and the objective can improve indefinitely, the problem may be unbounded, even though feasible solutions exist.

A model with only constraints and no objective function is a constraint satisfaction problem (CSP). The solver only needs to find one valid assignment. When an objective function is added, the problem becomes a constrained optimization problem.

### 2.1. Constraints narrow the choice space

Suppose:

\[
0 \le x \le 10,\qquad 0 \le y \le 8
\]

These are the initial domains. Adding the constraint:

\[
x+y \le 12
\]

eliminates pairs such as (10, 8), since their sum is 18. The pair (6, 6) remains valid. Each constraint narrows the feasible region by excluding assignments that violate it.

In continuous problems, the feasible region is often a geometric region. In linear problems, linear constraints form a convex polyhedron. With integer variables, only the integer points within that region are allowed solutions. In general CSPs, the feasible region can be discrete and lack a simple geometric shape.

### 2.2. Feasibility does not mean optimality

If (6, 6) satisfies all constraints, it is a feasible solution. However, it is not necessarily the best solution under the objective function.

For example, if profit is:

\[
P(x,y)=40x+30y
\]

then:

\[
P(6,6)=420
\]

Another assignment such as (8, 4) has profit:

\[
P(8,4)=440
\]

If (8, 4) also satisfies all constraints, it is better than (6, 6) under the profit-maximization objective. A feasible solution only guarantees validity; an optimal solution must also achieve the best objective value across the entire set F.

## 3. Hard constraints and soft constraints

### 3.1. Hard constraints

A hard constraint must be satisfied in every accepted solution. For example:

- An employee's total working hours do not exceed legal limits.
- A room cannot be assigned to two overlapping meetings.
- Product quantities cannot be negative.
- An order may only be shipped after payment is confirmed.

If an assignment violates a hard constraint, it does not belong to the feasible set, even if it achieves a very high objective score.

### 3.2. Soft constraints

A soft constraint expresses a preference whose violation can be accepted with a penalty. For example:

- Prefer scheduling shifts according to employee preferences.
- Want to reduce room changes between meetings.
- Want to produce close to forecasted demand.
- Want to distribute workload evenly across teams.

Soft constraints are usually converted into costs or penalty terms in the objective function. This helps the solver compare valid solutions by how well they satisfy preferences.

Do not turn a mandatory requirement into a soft constraint just to make it easier for the solver to find a solution. If a rule is mandatory, violating it must disqualify the solution. Conversely, if a preference can be traded off, forcing it into a hard constraint may render the model infeasible when data changes.

### 3.3. Example of shift scheduling preferences

Suppose each shift requires one employee. The mandatory rules are that every shift must have exactly one person and an employee cannot work two overlapping shifts. The preference is for employees to be assigned to shifts they requested.

- Full shift coverage and no overlaps are hard constraints.
- Prioritizing preferences is a soft constraint.

If every preference is treated as mandatory, an understaffed week may leave the model with no solution. If preferences are scored, the solver can generate a valid schedule and maximize the number of fulfilled preferences.

## 4. What is an objective function?

An objective function assigns a numeric value to each variable assignment. The solver uses that value to determine which solution is better.

Two basic forms:

\[
\min_{x \in F} f(x)
\]

and

\[
\max_{x \in F} f(x)
\]

Where F is the feasible solution set. The objective function is only evaluated on assignments belonging to F. An assignment that violates a hard constraint does not become valid just because it has an attractive objective value.

For example:

- Minimize shipping cost.
- Maximize profit.
- Minimize total completion time.
- Maximize the number of requests served.
- Reduce load imbalance across machines.

The objective function must accurately reflect what the organization truly wants to optimize. Optimizing a proxy quantity can cause the solver to find a solution that is very good under the model but poor in business meaning.

### 4.1. Objectives need clear units and meaning

Suppose we want to reduce both cost and time. We cannot directly add 100,000 VND to 30 minutes without defining a conversion.

A weighted objective function could be:

\[
\min \; 0.8 \cdot \text{costScore}
       + 0.2 \cdot \text{timeScore}
\]

The two quantities should be normalized or converted onto a meaningful scale before combining. Weights 0.8 and 0.2 express relative priority, not default technical constants.

## 5. Complete example: maximizing manufacturing profit

A workshop produces two products A and B. Each product consumes resources and yields profit as follows:

| Quantity | Product A | Product B | Available resources |
|---|---:|---:|---:|
| Resource 1 | 2 | 1 | 100 |
| Resource 2 | 1 | 2 | 80 |
| Profit | 40 | 30 | — |
| Maximum demand | 40 | 30 | — |

Let x be the number of units of product A and y be the number of units of product B.

### 5.1. Variables and domains

\[
x,y \in \mathbb{Z}_{\ge 0}
\]

Demand limits indicate:

\[
x \le 40,\qquad y \le 30
\]

### 5.2. Resource constraints

Resource 1:

\[
2x+y \le 100
\]

Resource 2:

\[
x+2y \le 80
\]

Suppose the workshop needs to produce at least 20 units to fulfill a contract:

\[
x+y \ge 20
\]

### 5.3. Objective function

Profit to maximize:

\[
\max P=40x+30y
\]

Complete model:

\[
\begin{aligned}
\max\quad &40x+30y\\
\text{subject to}\quad
&2x+y\le100\\
&x+2y\le80\\
&x+y\ge20\\
&0\le x\le40\\
&0\le y\le30\\
&x,y\in\mathbb{Z}
\end{aligned}
\]

### 5.4. An optimal solution

The assignment \(x=40, y=20\) satisfies the constraints:

- Resource 1: \(2(40)+20=100\), exactly at the limit.
- Resource 2: \(40+2(20)=80\), exactly at the limit.
- Output: \(40+20=60\), greater than the minimum of 20.
- Demand: \(40\le40\), \(20\le30\).

Profit:

\[
P(40,20)=40(40)+30(20)=2200
\]

We can prove this is optimal by taking a weighted combination of the two resource constraints. Multiply the first constraint by \(50/3\), the second by \(20/3\), and add them:

\[
\frac{50}{3}(2x+y)+\frac{20}{3}(x+2y)
\le \frac{50}{3}(100)+\frac{20}{3}(80)
\]

\[
40x+30y\le2200
\]

Since the solution \((40,20)\) achieves the exact upper bound of 2200, no feasible solution can have higher profit. Therefore, this is an optimal solution of the model.

## 6. Expressing the model in MiniZinc

MiniZinc is a constraint modeling language. The author describes variables, domains, constraints, and objectives; a chosen solver processes the model behind the scenes.

~~~minizinc
var 0..40: x;
var 0..30: y;

constraint 2 * x + y <= 100;
constraint x + 2 * y <= 80;
constraint x + y >= 20;

solve maximize 40 * x + 30 * y;

output [
  "A = ", show(x), "\n",
  "B = ", show(y), "\n",
  "Profit = ", show(40 * x + 30 * y), "\n"
];
~~~

In this example, domains `0..40` and `0..30` create non-negative integer variables by default in MiniZinc. Three `constraint` lines describe the resource and minimum output conditions. The `solve` line specifies maximizing profit.

The model does not instruct the solver whether to try x or y first, nor does it write loops enumerating each plan. The solver may use propagation, search, branching, or techniques suitable for the problem type.

For models requiring proof of optimality, read the solver's termination status. If the solver found a good solution but stopped due to a time limit, that solution may be feasible but is not guaranteed optimal.

## 7. Checking feasibility before optimizing

A useful modeling practice is to check whether the constraints can be simultaneously satisfied before adding complex objectives.

For example, consider simply:

\[
x\ge 8,\qquad x\le5
\]

The two conditions contradict each other so no value of x satisfies both. The feasible solution set is empty.

If a full model has many variables and constraints, contradictions may not be obvious by inspection. You can check by:

- Running the problem with constraints only, without an objective.
- Adding constraint groups incrementally to locate the group that turns the model from feasible to infeasible.
- Checking units, inequality signs, bounds, and input data.
- Using the solver's infeasibility explanation feature if available.

When a model is infeasible, changing the objective function usually does not fix the root cause. You must find the conflicting constraints or overly narrow domains.

### 7.1. Checking constraint groups

In shift scheduling:

- Each shift must have enough staff.
- Each employee works at most one shift at the same time.
- Some employees cannot work on days they requested leave.
- Each shift requires specific professional skills.

If the schedule has no solution, you can check the staffing demand group, time limit group, leave group, and skill group in turn. Grouping helps determine whether the issue stems from staff shortages, skill shortages, or a misentered rule.

### 7.2. Unsatisfiable core and IIS

Some tools can return a subset of constraints sufficient to prove the model infeasible:

- **Unsatisfiable core** commonly appears in SAT/SMT solvers and identifies a group of conditions that cannot be simultaneously true.
- **Irreducible Infeasible Subsystem (IIS)** in linear or mixed-integer optimization identifies an infeasible subsystem such that removing any single constraint from it makes the remaining subsystem no longer an IIS (i.e., feasible).

Availability and interpretation of this information depend on the solver. They help isolate conflicts, but the modeler still must decide which business rule needs adjustment.

## 8. Slack variables and violation magnitude

A slack variable (surplus or relaxation variable) helps measure the gap relative to a limit or target.

For the resource limit:

\[
2x+y\le100
\]

we can define the unused resource amount as:

\[
s=100-(2x+y),\qquad s\ge0
\]

Here s is the unused slack, not a violation. If s is large, the workshop has ample unused resources; if s equals 0, the limit is fully utilized.

To express excess beyond a soft limit, a violation variable v can be used:

\[
2x+y\le100+v,\qquad v\ge0
\]

v measures the amount exceeding the limit. When this limit is a soft constraint, we can penalize v in the objective:

\[
\min \; \text{productionCost}+\lambda v
\]

Where \(\lambda\) is the penalty per unit of violation. If the limit is a hard constraint, do not introduce v to allow exceeding it; keep the condition \(2x+y\le100\) intact.

For a minimum output target, a shortfall can be expressed with a non-negative variable u:

\[
x+y+u\ge20,\qquad u\ge0
\]

and u penalized in the objective function. When u equals 0, the requirement is met; when u is greater than 0, the model indicates the shortfall it accepts under the chosen penalty.

A slack variable is a modeling tool; it does not automatically turn a hard constraint into a soft constraint. The variable's meaning and whether to penalize it must be explicitly defined.

## 9. Choosing weights for soft constraints

Suppose scheduling has two preferences:

- Reduce shifts where employees work outside their preferences.
- Reduce room changes between work locations.

We can define:

\[
\min \; 10\cdot v_1 + 3\cdot v_2
\]

Where:

- \(v_1\) is the number of unfulfilled preferences.
- \(v_2\) is the number of room changes.

Weights 10 and 3 indicate that one unit of preference violation is treated as costlier than one room change. However, consider each quantity's value range. If \(v_1\) usually ranges from 0 to 2 while \(v_2\) can reach hundreds, total score may still be dominated by \(v_2\).

Weights should be chosen based on:

- Actual priority of each criterion.
- Units and value ranges of violation variables.
- Sensitivity analysis: how solutions change when weights change.
- Discussion with business rule owners.

Do not pick weights solely to force the solver into returning a desired outcome without being able to explain their meaning.

## 10. Multi-objective optimization

In practice, a problem may simultaneously aim to:

- Reduce cost.
- Shorten time.
- Increase quality.
- Balance load.
- Increase satisfaction.

These objectives may conflict. For instance, faster delivery often raises shipping cost. There is no single solution best on every criterion.

### 10.1. Weighted sum

One way to combine them is adding normalized objectives with weights:

\[
\min \; w_1 f_1(x)+w_2 f_2(x)+\cdots+w_n f_n(x)
\]

This method produces a single composite score. It is easy to implement, but results depend on normalization and weights. If objectives have different scales, one quantity can overshadow the others.

### 10.2. Lexicographic optimization

When there is a clear priority ordering, objectives can be optimized sequentially:

1. Maximize the number of covered shifts.
2. Among solutions achieving maximum coverage, reduce preference violations.
3. Among the remaining solutions, reduce cost.

The second objective is only considered after the first objective reaches its best value; the third only after the first two. This avoids having to pick huge weights to simulate absolute priority.

Some solvers support multi-tier or lexicographic objectives directly. If not, you can solve in stages: optimize the first objective, fix its newly found optimal value as a constraint, and then optimize the next objective.

### 10.3. Pareto frontier

A solution is Pareto optimal if one objective cannot be improved without worsening at least one other objective. The set of such solutions forms the Pareto frontier.

For example:

| Plan | Cost | Time |
|---|---:|---:|
| A | 100 | 8 hours |
| B | 120 | 6 hours |
| C | 150 | 5 hours |
| D | 160 | 7 hours |

Plan D is dominated by plan C because C is both cheaper and faster. A, B, and C can all lie on the Pareto frontier because each trades off cost against time.

The Pareto frontier is useful when decision-makers need to inspect trade-offs rather than letting a single weight decide on their behalf.

## 11. Differences between feasible, optimal, infeasible, and unbounded problems

| Status | Meaning | Appropriate action |
|---|---|---|
| Feasible | Found at least one assignment satisfying constraints | Can use the solution if only a valid plan is needed |
| Optimal | A solution exists and is proved to achieve the best objective under the model | Evaluate objective value and verify business validity |
| Infeasible | No assignment satisfies all constraints | Find conflicting constraints or erroneous domains |
| Unbounded | Objective can improve infinitely in the optimization direction | Check for missing bounds or wrong signs in the model |
| Unknown / inconclusive | Solver has not proved feasibility, infeasibility, or optimality within set limits | Check time limits, search status, and incumbent if present |

Exact status names vary across solvers. Some solvers distinguish the best currently known feasible solution from a proven optimal solution. If stopped by a timeout, distinguish "found a good solution" from "proved no better solution exists".

### 11.1. Feasible but not yet optimal

In large optimization problems, a solver may find a valid solution fairly early. Afterward, it continues trying to improve the solution and prove bounds. If interrupted midway, we may receive:

- A feasible solution (incumbent).
- That solution's objective value.
- A best proven bound.
- An optimality gap, if provided by the solver.

This information is useful for operational decisions: a valid plan can be accepted temporarily, but must not be reported as optimal without proof.

## 12. Why can a model be infeasible?

Common causes include:

**Conflicting constraints.** A variable is simultaneously required to be greater than 8 and less than 5.

**Overly narrow domains.** A variable is only allowed values 0..3 while a constraint requires at least 5.

**Resource shortages.** Total demand for staff, time, or materials exceeds supply capacity.

**Input data with wrong units.** A duration is entered in minutes while the model interprets it as hours; a monetary amount is stored in single units while the objective interprets it in thousands.

**Incorrectly modeled relationships.** A constraint uses equality instead of less-than-or-equal-to; an exclusion rule is applied to unrelated entities.

**Misunderstood business rules.** For example, an employee may work at most five shifts per week, yet the model requires assigning seven shifts to each person.

When the solver reports infeasible, do not relax many constraints at once randomly. Inspect data, units, inequality signs, and the meaning of each group of conditions.

## 13. Why can a model be unbounded?

A maximization problem can be unbounded if variables are allowed to grow infinitely without constraints bounding the objective.

For example:

\[
\max x \quad \text{subject to } x\ge0
\]

For any value of x, we can pick a larger value and still satisfy the constraint. No finite maximum exists.

In business models, this usually indicates missing demand limits, capacity limits, budget limits, or a balance condition. It can also result from entering an inequality with the wrong direction.

Unbounded differs from infeasible:

- Infeasible: no valid assignment exists.
- Unbounded: valid assignments exist, but the objective can improve without bound.

## 14. How do solvers find solutions?

Modelers do not need to specify the entire order of trying values. Solvers use algorithms suited to the model type.

### 14.1. Constraint propagation

Constraint propagation propagates consequences of constraints to narrow value domains. For example:

\[
x+y=10,\qquad x\in[0,4],\quad y\in[0,10]
\]

Since x cannot exceed 4, the solver deduces y must be at least 6. If a domain becomes empty, the current branch cannot have a solution and can be pruned.

Strong propagation eliminates choices early before testing concrete combinations.

### 14.2. Backtracking and branching

For discrete variables, a solver may choose a variable, split its domain into cases, and continue reasoning. If a branch leads to a contradiction, the solver backtracks and tries another branch.

Variable and value selection strategies strongly affect search speed. Solvers often use heuristics to prioritize difficult variables or variables influencing many constraints.

### 14.3. Branch and bound

In integer or mixed-integer optimization, branch and bound combines branching with objective bounds:

- The best current feasible solution establishes the incumbent.
- A bound indicates how good a branch can possibly get.
- If a branch's bound cannot beat the incumbent, the solver prunes that branch.
- When all remaining branches are pruned or proved unable to do better, the solver can confirm optimality.

### 14.4. Linear programming and mixed-integer programming

For continuous linear problems, solvers may use simplex or interior-point methods. When integer or binary variables are present, the problem becomes integer or mixed-integer programming; solvers typically combine relaxation, branching, and cutting planes.

Not all constraint models are linear problems. CSP, SAT, SMT, constraint programming, and nonlinear optimization have their own techniques. Selecting a model and solver should rely on variable structure, domains, and constraint expressions.

## 15. How to read solver results

Do not read only the list of variable values. A result must be understood alongside status and objective information:

- **Status:** did the solver find a solution, prove optimality, prove infeasibility, or remain inconclusive?
- **Variable assignment:** what value does each variable take?
- **Objective value:** what is the objective function value at the solution?
- **Best bound:** what is the best known bound, if any?
- **Gap:** how far is the current solution from the optimal bound?
- **Runtime:** how long did the solver run and did it stop due to any limit?

For multi-objective models, know which objective was optimized first, which weights were used, and the individual values of each objective. A single composite score can hide excessive sacrifice of one criterion.

After receiving results, re-check critical constraints using an independent validator. This helps catch errors in data conversion, variable mapping, or result interpretation.

## 16. Testing constraint models

Models need to be tested just like program code. Useful test categories include:

### 16.1. Known feasible solution tests

Create a small dataset for which a human can determine a valid solution. Verify the solver finds a solution satisfying all constraints.

### 16.2. Intentional infeasibility tests

Create data with two clearly contradictory conditions. Verify the solver reports infeasible. This tests that the constraints were actually added to the model.

### 16.3. Boundary tests

Test values equal to the limit, one unit below, one unit above, empty domains, and empty datasets. These cases easily expose mistakes such as confusing `<`, `<=`, `>`, or `>=`.

### 16.4. Invariant tests

After the solver returns a solution, verify:

- Integer variables have integer values.
- Variables lie within allowed domains.
- Every hard constraint holds.
- Total resource usage does not exceed capacity.
- Auxiliary and violation variables relate properly to the quantities they represent.
- Recomputed objective value matches the solver result within allowed tolerance.

### 16.5. Stability tests

If there are multiple optimal solutions, the solver may return different solutions across runs or versions. If the business requires stable output, add a tie-break criterion or secondary selection rule rather than relying on the solver's internal traversal order.

## 17. Numerical precision and units

Linear solvers often process floating-point numbers with floating-point error and numerical tolerances. Therefore, a theoretical equality condition may be evaluated within a certain tolerance.

Good practices:

- Use integers when quantities are inherently discrete, such as headcount, product units, or whole minutes.
- Normalize units before building the model.
- Avoid excessively large or small coefficients if they can be re-expressed on a sensible scale.
- Do not compare floating-point numbers expecting exact equality if the solver uses tolerances.
- Check solutions after converting from internal numeric types to business types.

For currency, the smallest appropriate unit (such as dong or cents) can be used as integers if precision and range allow. For time, integer minutes or seconds can be used instead of decimal hours.

## 18. Objective modeling can produce unintended behavior

The solver optimizes the exact expression provided; it does not automatically understand the organization's deeper intent. If the objective function omits a factor, the solver may exploit that gap.

For example:

- Maximizing the number of scheduled meetings without penalizing overly dense schedules, leading to schedules with no breaks.
- Minimizing cost without a quality floor, leading to low-quality plans.
- Maximizing output without accounting for inventory holding cost, leading to overproduction beyond demand.
- Balancing load by reducing variance without capping total load, causing every team to be overloaded.

To reduce risk:

1. List undesirable outcomes that could arise.
2. Turn mandatory requirements into hard constraints.
3. Turn tradeable preferences into objectives or soft constraints.
4. Check solutions using business metrics outside the objective function.
5. Test different data scenarios and weights.
6. Have rule owners confirm the trade-offs.

## 19. Workflow for building a problem from business requirements

A practical workflow can follow these steps:

1. **Identify the decisions to be made.** Clearly write down the values the system must choose.
2. **Define domains.** Is each variable integer, real, Boolean, finite set, or another structure?
3. **List mandatory rules.** Convert each rule into a checkable hard constraint.
4. **List tradeable preferences.** Specify penalties, weights, or priority orders.
5. **Define the objective.** Choose min/max, units, and calculation method.
6. **Check feasibility.** Run the model with constraints only and test sample cases.
7. **Choose an appropriate solver.** Consider variable types, constraint structure, scale, and response time.
8. **Evaluate results.** Inspect status, variable values, objective, bound, and optimality gap.
9. **Validate independently.** Re-check constraints and business metrics.
10. **Monitor as data changes.** Previously feasible constraints can conflict when demand or resources shift.

## 20. Conclusion

Feasibility conditions define the set of accepted assignments; objective functions rank those assignments according to the criterion to optimize. Hard constraints protect mandatory rules, while soft constraints represent tradeable preferences. Slack variables, weights, lexicographic optimization, and the Pareto frontier are tools that make violation degrees and trade-offs explicit.

Solvers find solutions using techniques such as constraint propagation, search, branching, bounds, and mathematical optimization. Modelers must distinguish a feasible solution from a proven optimal solution, diagnose infeasibility or unboundedness, test boundary cases, and validate results against business meaning. A good model makes clear what is mandatory, what is traded off, and what constitutes a good outcome.
