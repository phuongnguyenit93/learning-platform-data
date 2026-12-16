# Distinguishing finding one solution, all solutions, and the optimal solution

In constraint programming, we describe variables, value domains, and the conditions a solution must satisfy. A constraint solver seeks to assign values to variables so that all constraints hold. From the same model, we can ask the solver to find any single solution, enumerate all solutions, or find an optimal solution according to an objective.

These three requests have different meanings and computational costs:

- **Finding one solution:** only one valid assignment is needed to prove the model has a solution.
- **Finding all solutions:** requires exhaustively listing every valid assignment within the model's scope.
- **Finding an optimal solution:** requires finding the valid solution with the best objective value and, if a proven result is required, confirming that no better solution exists.

Clearly distinguishing these three goals helps choose the right solving mode, interpret return statuses, budget execution time, and avoid mistaking a good solution for a proven optimal one.

## 1. Constraint models and the concept of a solution

A Constraint Satisfaction Problem (CSP) usually consists of three components:

1. **Variables:** the quantities to be determined.
2. **Domains:** the values each variable is allowed to take.
3. **Constraints:** conditions restricting which value combinations are accepted.

For example, suppose three tasks must be assigned to three employees. Each task must have exactly one assignee, each employee can take at most one task, and some tasks can only be assigned to people with the corresponding skills.

We can describe this as:

- Variables: the person assigned to each task.
- Domains: the employees qualified for that task.
- Constraints: each task has an assignee and no employee is assigned twice.

~~~mermaid
flowchart TD
    A["Declare variables"] --> B["Declare value domains"]
    B --> C["Declare constraints"]
    C --> D["CSP model"]
    D --> E["Constraint solver"]
    E --> F["One solution"]
    E --> G["All solutions"]
    E --> H["Optimal solution"]
~~~

### 1.1. Assignments and feasible solutions

An assignment sets a value for each variable. An assignment is a **feasible solution** if:

- Each value belongs to the corresponding variable's domain.
- All constraints are satisfied.

For example:

~~~text
x = 2
y = 5
z = 7
~~~

If the domains of x, y, and z all contain these values and the problem's constraints all hold, this is a feasible solution. If even one constraint is violated, the assignment is not a solution.

### 1.2. The solution set

Let X be the set of all possible assignments formed from the value domains. Let C be the set of constraints. The feasible solution set is defined as:

\[
S = \{x \in X \mid \text{all constraints in C hold at } x\}
\]

From here, three cases arise:

- S is empty: the problem is infeasible/unsatisfiable.
- S has exactly one element: the problem has a unique solution.
- S has multiple elements: the problem has multiple solutions.

Requesting one solution, all solutions, or an optimal solution all start from the same set S, but ask the solver to answer different questions about that set.

## 2. Finding one solution: only one valid assignment needed

When we only need to know whether the problem is workable, we ask the solver to find one feasible solution.

For example:

- Find a schedule where no employee has overlapping shifts.
- Find an assignment satisfying all skill conditions.
- Find a resource configuration that stays within limits.
- Find a chess piece placement that violates no rules.

The solver can stop immediately after finding one assignment that satisfies all constraints. It does not need to keep checking whether other solutions exist.

### 2.1. What does a single-solution result tell us?

If the solver returns a solution, we know:

- The model has at least one valid assignment.
- The returned assignment satisfies the constraints the solver solved.
- That solution can be used as an initial plan for the next processing step.

We do not yet know:

- How many other solutions exist.
- Whether the returned solution is better than the remaining ones.
- Whether that solution is unique.
- Whether cost, time, or quality can be improved.

### 2.2. The first solution depends on the search strategy

A solver may choose variables, value orders, and search branches using heuristics. Therefore, the first solution depends on:

- The ordering of variables and values in the model.
- Variable or value selection heuristics.
- How the solver splits branches.
- Search configuration, random seed, and parallel execution.
- Solver version and execution options.

If the problem has multiple solutions, two runs may return two different solutions for the exact same model. If the business requires stable results, specify selection criteria or an optimization objective instead of relying on implicit search order.

### 2.3. When is finding one solution enough?

Finding one solution is usually appropriate when:

- The goal is solely to verify feasibility.
- All valid plans are equally valuable to the business.
- Any single plan is sufficient to continue the workflow.
- Fast feedback is needed so a user can adjust or confirm.
- We want to find an initial solution before running optimization.

Do not request enumerating all solutions just to confirm that scheduling or assignment is possible. The number of solutions can grow very rapidly as variables and domain sizes increase.

## 3. Finding all solutions: enumerating the entire feasible space

When we need to know every valid plan, we ask the solver to continue searching after each solution, exclude the newly found solution from the remaining search space, and repeat until no solutions remain.

For example:

- List all valid work schedules for a manager to choose from.
- Find all employee assignments meeting the rules.
- Find all configurations satisfying a set of test criteria.
- Determine how many ways there are to schedule or partition groups.

~~~mermaid
flowchart TD
    A["Start search"] --> B{"Remaining branches to explore?"}
    B -->|Yes| C["Find one feasible solution"]
    C --> D["Output solution"]
    D --> E["Backtrack and explore remaining branches"]
    E --> B
    B -->|No| F["All solutions enumerated"]
~~~

### 3.1. Finding all solutions differs from finding one solution multiple times

Running the solver multiple times on the same model does not automatically produce a complete list:

- The solver may return the exact same solution again.
- Heuristics may keep favoring the same search region.
- Changing the seed does not guarantee no solutions are missed.
- Some solutions may be very hard to reach and never appear within a limited number of runs.

To enumerate completely, the solver or orchestration layer must have a supported enumeration mechanism. After each solution, it must continue searching the remaining space until it proves no solutions remain.

### 3.2. Conditions to claim all solutions have been found

A list can only be concluded to be complete when:

1. The search space is modeled accurately.
2. The enumeration mechanism covers all assignments to be considered.
3. The solver completes the search without stopping due to a timeout or solution limit.
4. No output filter inadvertently drops valid solutions.
5. Deduplication and symmetry rules are clearly defined.

If the solver is stopped midway, the list found so far is only a subset of solutions. It must not be called all solutions.

### 3.3. There can be very many solutions

With n variables, each having d values and before considering constraints, the assignment space can have d to the power of n combinations. Constraints narrow the space, but the number of feasible solutions can still grow exponentially.

When the number of solutions is large, it may be necessary to:

- Limit the number of output solutions.
- Paginate or stream solutions in batches.
- Count solutions instead of storing every solution.
- Find representative solutions by group.
- Use symmetry-breaking constraints if plans differ only by equivalent permutations.
- Replace the enumeration request with an existence query or optimization query if the business allows.

Limiting the number of solutions is an application-layer decision. When stopping after k solutions, the result is only the k solutions found, not proof that only k solutions exist.

### 3.4. Finite domains vs. continuous domains

Enumerating all solutions is best suited to CSPs with finite, discrete domains. If variables take real values over an interval, the solution set can be infinite. For example:

\[
0 \leq x \leq 1
\]

Every real number in the interval from 0 to 1 is a solution. It is impossible to enumerate each solution individually in the usual way.

With continuous domains, solvers typically find a single solution, an optimal solution, or represent the solution region using intervals, polytopes, or another mathematical structure. Check the problem type and solver capabilities before requesting enumeration.

## 4. Finding an optimal solution: adding an objective function

When feasible solutions vary in quality, we add an **objective function** to rank them.

For example:

- Minimize total staffing cost.
- Minimize task completion time.
- Maximize revenue or coverage level.
- Minimize the number of shift changes.
- Maximize the number of requests fulfilled within resource limits.

Let f(x) be the objective function. For a minimization problem, an optimal solution is a feasible solution with the smallest value of f:

\[
x^* \in S,\qquad f(x^*) = \min_{x \in S} f(x)
\]

For a maximization problem:

\[
x^* \in S,\qquad f(x^*) = \max_{x \in S} f(x)
\]

The critical condition is that the optimal solution must still satisfy all constraints. A plan with very low cost that violates staffing limits is not an optimal solution of the model; it does not belong to S.

### 4.1. Constraints and objectives have two distinct roles

Distinguish between:

- **Constraint:** a mandatory condition. Violating it makes the plan invalid.
- **Objective:** a criterion for comparing valid plans.

Scheduling example:

| Requirement | Expression |
|---|---|
| Each shift must have at least two employees | Constraint |
| An employee cannot work two overlapping shifts | Constraint |
| Employees can only work shifts matching their skills | Constraint |
| Reduce total allowance cost | Minimization objective |
| Reduce shift changes between two days | Minimization objective |

If a mandatory requirement is turned into a small penalty in the objective, the solver may violate it in exchange for a better objective score. Penalties should only be used for conditions that can genuinely be traded off.

### 4.2. Best solution found vs. proven optimal solution

During optimization, a solver may find a feasible solution with good cost. However, that does not yet prove no better solution exists.

For a minimization problem, we can picture:

- **Incumbent:** the cost of the best feasible solution found so far.
- **Lower bound:** for minimization, a lower bound indicates that the objective of any unexplored solution cannot be smaller than this value.
- **Optimality gap:** the gap between the best solution currently found and the proven bound.

When the lower bound equals the incumbent's cost (within the solver's precision and conventions), the solver can conclude optimality is proved. If time runs out before the gap reaches 0, the solver may return a feasible solution along with a status indicating optimality has not been proved.

For example, a minimization problem has found a plan with cost 42, while the current lower bound is 37. The plan with cost 42 is the best known feasible solution; there may still be a plan with cost 40 or 37. We cannot call 42 optimal without proof.

### 4.3. There can be multiple optimal solutions

An optimal solution is not necessarily unique. If two different plans achieve the same best objective value, both are optimal solutions.

Let the set of optimal solutions be:

\[
S^* = \{x \in S \mid f(x) = f(x^*)\}
\]

If only one optimal plan is needed, the solver can stop after proving one plan achieves the best value. If all optimal plans are needed, enumeration must continue within the set of solutions sharing that optimal objective value.

## 5. Running example: assigning three tasks

Suppose there are three tasks T1, T2, T3 and three employees An, Binh, Chi. Each task must be assigned to exactly one employee; each employee takes only one task. Some tasks restrict who can perform them:

| Task | Eligible employees |
|---|---|
| T1 | An or Binh |
| T2 | An or Chi |
| T3 | Binh or Chi |

Variables:

- assigned[T1] is the employee assigned to T1.
- assigned[T2] is the employee assigned to T2.
- assigned[T3] is the employee assigned to T3.

Constraints:

- assigned[T1] belongs to {An, Binh}.
- assigned[T2] belongs to {An, Chi}.
- assigned[T3] belongs to {Binh, Chi}.
- The three assigned variables must be pairwise distinct.

In the MiniZinc model below, cost entries equal to 0 correspond to ineligible task/employee pairs. Those combinations are already excluded by the domain constraints above so the value 0 cannot be chosen in a solution.

Two valid assignments:

| Plan | T1 | T2 | T3 |
|---|---|---|---|
| A | An | Chi | Binh |
| B | Binh | An | Chi |

There is no third valid plan: if T1 is assigned to An then T2 must be Chi and T3 must be Binh; if T1 is assigned to Binh then T2 must be An or Chi, but T3 must be the remaining person in {Binh, Chi}, and since Binh is already used, T3 is Chi and T2 must be An.

### 5.1. Finding only one solution

Ask the solver to find a satisfying assignment. The solver may return plan A or B depending on its search strategy.

We only confirm that at least one valid assignment exists. If the application only needs to initialize a schedule for a manager to review, one solution may suffice.

### 5.2. Finding all solutions

Ask the solver to enumerate all plans. The result must contain both A and B. Once enumeration completes and the solver confirms no valid branches remain, we know the model has exactly two solutions.

### 5.3. Adding costs and finding the optimal solution

Suppose assignment costs are as follows:

| Task | An | Binh | Chi |
|---|---:|---:|---:|
| T1 | 3 | 2 | Ineligible |
| T2 | 1 | Ineligible | 4 |
| T3 | Ineligible | 2 | 1 |

Costs of the two plans:

- Plan A: T1 -> An, T2 -> Chi, T3 -> Binh. Total cost = 3 + 4 + 2 = 9.
- Plan B: T1 -> Binh, T2 -> An, T3 -> Chi. Total cost = 2 + 1 + 1 = 4.

If the objective is to minimize total cost, plan B is the optimal solution with cost 4.

~~~mermaid
flowchart TD
    M["Assignment model"] --> S["Feasible solution set: A, B"]
    S --> C["Compute cost of each solution"]
    C --> A["A: cost 9"]
    C --> B["B: cost 4"]
    B --> O["Optimal solution: B"]
~~~

This example shows that the same set of constraints can answer three different questions. Finding one solution stops once A or B is found; finding all solutions must return both A and B; optimization must compare costs and confirm B has the lowest cost.

## 6. Illustrative MiniZinc model

MiniZinc is a constraint modeling language. The example below expresses the assignment problem from the previous section:

~~~minizinc
include "globals.mzn";

enum Employee = {An, Binh, Chi};
enum Task = {T1, T2, T3};

array[Task] of var Employee: assigned;

constraint assigned[T1] = An \/ assigned[T1] = Binh;
constraint assigned[T2] = An \/ assigned[T2] = Chi;
constraint assigned[T3] = Binh \/ assigned[T3] = Chi;
constraint all_different(assigned);

array[Task, Employee] of int: cost =
    [| 3, 2, 0
     | 1, 0, 4
     | 0, 2, 1 |];

var int: total_cost =
    sum(task in Task)(cost[task, assigned[task]]);

solve satisfy;

output [
    "T1 -> ", show(assigned[T1]), "\n",
    "T2 -> ", show(assigned[T2]), "\n",
    "T3 -> ", show(assigned[T3]), "\n",
    "Total cost = ", show(total_cost), "\n"
];
~~~

The solve line can be changed according to the solving goal:

**Find one feasible solution:**

~~~minizinc
solve satisfy;
~~~

**Find the optimal solution by cost:**

~~~minizinc
solve minimize total_cost;
~~~

**Enumerate all feasible solutions:** keep `solve satisfy` and use the MiniZinc CLI option to list all solutions, for example:

~~~text
minizinc --all-solutions assignment.mzn
~~~

CLI options and how solvers display output may vary by version or backend. For optimization models, read the termination status to know whether the solver proved optimality or only found an incumbent.

## 7. One solution, all solutions, and all optimal solutions

There are three concepts to keep separate (and four query variants):

| Request | Result set | Meaningful stopping condition |
|---|---|---|
| One feasible solution | Any single element of S | Found one solution or proved S is empty |
| All feasible solutions | Entire set S | Exhausted the entire space to consider |
| One optimal solution | One element of S* | Found an optimal solution and proved no better solution exists |
| All optimal solutions | Entire set S* | Proved the optimal value and listed all solutions achieving that value |

All optimal solutions is a stronger requirement than simply finding one optimal solution. A solver can prove the optimal value without listing every way to achieve it.

For example, suppose 20 assignments all achieve a cost of 100. If only one best schedule is needed, any one of the 20 plans suffices. If a manager needs to choose among every schedule costing 100, all 20 plans must be enumerated.

## 8. Solver statuses and how to interpret results

Exact status names differ across solvers, but common meanings include:

| Status | Meaning | What can be concluded? |
|---|---|---|
| SAT / FEASIBLE | Found a solution satisfying constraints | At least one solution exists |
| UNSAT / INFEASIBLE | Proved no solution exists | Current model has no solution |
| OPTIMAL | Found and proved a solution achieves the best objective | The objective value is optimal under the model |
| UNKNOWN | Not determined within execution limits | Cannot conclude whether a solution exists or not |
| TIMEOUT / INTERRUPTED | Stopped due to time limit or interruption | A solution may have been found, but the request is not necessarily complete |
| UNBOUNDED | Objective value can improve infinitely in the optimization direction | No finite optimal value exists in the current model |

Do not merge FEASIBLE and OPTIMAL into a single status. For an optimization problem, FEASIBLE may indicate the solver found a plan but has not proved it is the best.

### 8.1. Distinguishing infeasible from not yet found

The following two cases differ:

- The solver explored enough space and proved no valid assignment exists: UNSAT.
- The solver ran out of time before finding a solution or proving infeasibility: UNKNOWN/TIMEOUT.

A timeout does not prove the problem has no solution. Likewise, a solver failing to return a solution within a short window does not mean the model has no solution.

### 8.2. Status when optimization hits a time limit

Suppose the solver finds a plan with cost 4, but has not yet proved that no plan of cost 3 exists. The plan with cost 4 is the best feasible solution found so far, yet optimality is not confirmed.

The application should store separately:

- The best feasible solution currently available.
- The solution's objective value.
- Lower or upper bound if provided by the solver.
- Optimality gap.
- Termination status and the limit reached.

This informs users that an actionable plan is available while making clear that certainty about optimality remains limited.

## 9. How solvers search and prove

Solvers do not necessarily try every combination naively. They typically combine propagation, branching, search, and pruning techniques.

### 9.1. Constraint propagation

Propagation uses constraints to narrow variable domains. When a variable is assigned or its domain shrinks, the solver updates related variables.

For example:

- A, B, C are three employees.
- Task T1 can only be assigned to A or B.
- If T1 is assigned to A, the all-different constraint removes A from the domains of the remaining tasks.
- The narrowed domains may leave another task with only one choice.

Propagation helps detect contradictions early and reduces the number of branches to search.

### 9.2. Branching and backtracking

When propagation is insufficient to determine a solution, the solver picks a variable and splits into branches, such as:

- Branch 1: assigned[T1] = An.
- Branch 2: assigned[T1] = Binh.

The solver continues propagation within each branch. If a branch leads to a contradiction, it backtracks and tries another branch.

### 9.3. Finding one solution

In satisfaction mode, the solver can stop at the first branch that yields a solution. It does not need to prove the remaining branches have no solution.

### 9.4. Finding all solutions

In enumeration mode, the solver must backtrack after each solution to continue exploring the remaining branches. Only when no branch can yield another solution is enumeration complete.

### 9.5. Optimization and branch-and-bound

For a minimization problem, branch-and-bound maintains the best known solution and a lower bound for unexplored branches. If a branch's lower bound cannot improve upon the current solution, the solver can prune that branch.

For example:

- Best feasible solution currently available has cost 20.
- An unexplored branch has a lower bound of 23.
- Since that branch cannot produce a cost below 20, the solver can discard it.

When all remaining branches have been pruned or proved unable to beat the incumbent, the solver can confirm optimality.

~~~mermaid
flowchart TD
    A["Select branch"] --> B["Propagation"]
    B --> C{"Contradiction?"}
    C -->|Yes| D["Prune branch"]
    C -->|No| E{"Solution found?"}
    E -->|Yes| F["Update best solution"]
    E -->|No| G["Branch further"]
    F --> H["Compare bound with incumbent"]
    H --> I{"Can improve?"}
    I -->|No| D
    I -->|Yes| G
    D --> J["Continue remaining branches"]
    G --> A
    J --> K["No branches left: check optimality"]
~~~

This is a conceptual model. CP, SAT, SMT, and MILP solvers differ in algorithms, bound representations, and search strategies.

## 10. Counting solutions, checking uniqueness, and breaking symmetry

### 10.1. Checking for a unique solution

One way to check uniqueness:

1. Find a solution x.
2. Add a constraint excluding the exact assignment x just found.
3. Run the solver again.
4. If no solution remains, x is unique; if another solution is found, the problem has at least two solutions.

The blocking constraint must apply to the decision variables that define a business plan. If the model has auxiliary variables that can take multiple values for the same plan, blocking all variables may cause an alternative representation of the same plan to be miscounted as a second solution.

For variables x1, x2, ..., xn, a constraint excluding a specific assignment has the form:

\[
(x_1 \ne a_1) \lor (x_2 \ne a_2) \lor \cdots \lor (x_n \ne a_n)
\]

This is commonly called a no-good constraint or blocking clause. It excludes the exact combination just found while preserving other solutions.

### 10.2. Counting solutions

If only the number of solutions is needed without storing all of them, a solver or supporting tool can count solutions. However, exact counting can still take as much or more time than enumeration depending on the problem and algorithm.

If stopped after a time limit, the count obtained is the number of solutions found up to that point, not the total number of solutions.

### 10.3. Symmetry in solutions

Some models have multiple solutions that differ only by renaming or permuting equivalent objects. For example, if three identical machines are assigned to three tasks, relabeling the machines produces different assignments with the same business meaning.

**Symmetry breaking** adds constraints to keep only one representative from each equivalence class of solutions. This reduces search, but alters the meaning of enumeration:

- If all labeled assignments are wanted, do not exclude those permutations.
- If only meaningfully distinct plans are needed, symmetry can be broken after clearly defining the equivalence relation.

Do not add symmetry-breaking constraints arbitrarily, as they may eliminate valid plans that the business distinguishes.

## 11. Multiple optimal solutions and multi-criteria objectives

### 11.1. Multiple solutions with the same best value

If multiple solutions share the same optimal objective value, they are all optimal solutions. For example, two schedules have the same total cost and both satisfy all constraints.

If all optimal solutions are needed:

1. Find and prove the optimal value f*.
2. Add the condition f(x) = f*.
3. Enumerate all solutions satisfying the new condition.

This is only practical when domains and solution counts allow enumeration.

### 11.2. Weighted sum

When there are multiple criteria, they can be combined into a weighted objective:

\[
\min \; 5 \cdot Cost + 2 \cdot Overtime + 10 \cdot PreferencePenalty
\]

Weights express relative priority. However, note:

- Criteria may have different units and scales.
- Too small a weight makes a criterion nearly ineffective.
- Too large a weight can dominate the entire result.
- A particular weight choice can obscure other balanced plans.

Weighted sum fits when the business accepts trade-offs between criteria and can explain the weights.

### 11.3. Lexicographic optimization

Lexicographic optimization handles objectives in priority order:

1. Minimize the number of understaffed shifts.
2. Among plans achieving the best level on criterion 1, minimize overtime.
3. Among the remaining plans, minimize the number of shift changes.

A higher-priority criterion is never traded off to improve a lower-priority one. This fits when business priority ordering is strict.

### 11.4. Pareto optimality

In multi-objective optimization, there may not be a single best solution across all criteria. A solution is Pareto-optimal if no other solution improves at least one criterion without worsening any other criterion.

The Pareto set helps decision-makers see trade-offs, such as a lower-cost schedule with many night shifts versus a costlier but better-balanced schedule. It differs from a single weighted-sum optimal solution, which depends on the chosen weights.

## 12. Choosing solving mode by business question

| Business question | Appropriate mode | What to confirm |
|---|---|---|
| Can a schedule be made? | Find one solution | At least one valid plan exists |
| What valid schedules exist? | Find all solutions | Enumeration completes and solution scope is defined |
| Is the schedule unique? | Find one solution then search for a second | No second solution exists after blocking the first |
| Which plan costs the least? | Minimize objective | Solver proves optimality |
| Which plan has the highest revenue? | Maximize objective | Objective function and bounds are modeled correctly |
| How many assignments exist? | Count solutions | Counting completed without hitting limits |
| Which plans are tied for best? | Optimize then enumerate optimal solutions | Optimal value proved and all solutions reaching it listed |
| What are the cost-quality trade-offs? | Pareto or multi-objective optimization | Clear criteria and priority relations |

Determine whether the user needs one actionable plan, a list to choose from, or proof that a plan achieves the best quality. This is a product requirements decision before choosing a solver.

## 13. Risks of incorrect modeling

A solver only solves the exact model provided. It cannot automatically know which business requirement was left out.

### 13.1. Missing mandatory constraints

If you forget the constraint that each employee can work only one shift at a time, the solver may return a schedule violating the real rule. The result can still be OPTIMAL for the incomplete model.

### 13.2. Turning a mandatory condition into a penalty

If the condition "each shift must have an assignee" is only penalized with points, the solver may choose an understaffed plan when gains in other criteria outweigh the penalty. Non-violable conditions should be modeled as hard constraints.

### 13.3. Wrong units or objective coefficients

Mixing hourly costs with monthly costs without normalization renders the objective meaningless. Unreasonable weights can yield a mathematically optimal solution that misaligns with business priorities.

### 13.4. Confusing timeout status with infeasibility

When a solver is interrupted, never conclude the model is infeasible merely because no solution was received yet. Inspect the status, incumbent, and search statistics.

### 13.5. Dropping equivalent solutions unintentionally

Symmetry breaking or application-level deduplication can drop plans that users need to distinguish. Clearly define which variables distinguish one solution from another.

## 14. Diagnosing when the solver finds no solution

If the solver returns UNSAT or INFEASIBLE, check:

1. Did a value domain accidentally become empty?
2. Do two constraints directly contradict each other?
3. Are keys, identifiers, or assignment conditions correct?
4. Does any constraint use the wrong sign, wrong threshold, or wrong unit?
5. Are resource limits too tight relative to demand?
6. Is input data missing or inconsistent?

Some solvers provide an unsatisfiable core or conflict explanation to point out a set of constraints involved in the contradiction. That set may not be the sole cause or minimal set, but it helps narrow the investigation.

If the solver returns UNKNOWN or TIMEOUT, check:

- Domain sizes and variable counts.
- Number of constraints and coupling between variables.
- Branching and propagation strategies.
- Time, memory, and thread limits.
- Branch count, conflict count, incumbent, and bound statistics.
- Whether the model contains symmetries or weak constraints making inference hard for the solver.

Do not relax constraints just to get a result without confirming which conditions can genuinely change under business rules.

## 15. Testing the three solving modes

A model must be tested for both semantics and solving modes.

| Test | Approach | Expected result |
|---|---|---|
| Satisfiable | Use sample data with a known plan | Solver finds at least one solution |
| Infeasible | Create data causing domains or constraints to conflict | Solver proves UNSAT |
| Multiple solutions | Use a small model verifiable by hand | Enumeration returns all solutions |
| Uniqueness | Block the first solution and search again | No second solution exists |
| Optimal | Build a small model with a hand-computable objective | Objective value matches answer |
| Multiple optimal solutions | Create two plans tying for best value | Optimization and enumeration identify both |
| Timeout | Set a small limit for a large problem | Incomplete status is interpreted properly |
| Data changes | Add or remove an option | Solution set changes accurately per model |

For small models, build a dataset verifiable manually. For example, the three-task assignment above has exactly two solutions and one optimal solution costing 4. Such a dataset validates both enumeration and the objective.

### 15.1. Independent solution validation

After the solver returns a solution, re-check critical conditions with an independent validator:

- Every variable has a value in its allowed domain.
- All mandatory constraints hold.
- Resource and time limits are respected.
- The objective is recomputed from raw data.
- Results map accurately back to business entities.

A validator helps catch bugs in data transformation, model representation, or result interpretation. It does not replace the solver's proof of optimality, but it verifies the validity of the solution received by the application.

## 16. Performance and practical limits

The computational cost of the three solving modes usually differs:

| Mode | Primary work | Typical cost |
|---|---|---|
| One solution | Find one feasible branch | May stop early; still, hard problems can require long search |
| All solutions | Find and output every valid assignment | Can be very large due to solution count and output cost |
| Optimal | Find incumbent and prove no better solution exists | May explore many branches even after finding a good solution |
| All optimal solutions | Prove best value then list all solutions reaching it | Combines optimization cost and enumeration cost |

There is no rule that finding one solution is always fast or optimization is always slower by a fixed factor. Difficulty depends on constraint structure, domains, heuristics, and the solver. An optimization problem with tight bounds can be proved fast; a satisfaction CSP can be very hard to find a first solution for.

### 16.1. Intentional early stopping

Applications may set limits:

- Maximum time.
- Maximum number of solutions.
- Acceptable optimality gap.
- Quality threshold good enough for use.

These limits must be stored alongside the result status. For example, "found the first 100 solutions" does not equal "total number of solutions is 100"; "gap under 2%" does not equal "proven optimal" if the solver has not finished under the required condition.

### 16.2. Reusing feasible solutions

In some optimization problems, an initial feasible solution (warm start or hint) can be provided so the solver starts from a known good plan. This can help improve the incumbent early and increase the chance of obtaining a useful result under limited time.

A warm start does not prove the initial solution is optimal. The solver still needs to improve it or prove no better plan exists.

## 17. Workflow for designing solving requirements

Before implementation, answer:

1. **What is a solution?** Fully define the variables and assignment considered a plan.
2. **Which constraints are mandatory?** Separate hard constraints from tradeable preferences.
3. **Are domains finite?** This affects enumeration feasibility.
4. **What does the user need?** One solution, all solutions, unique solution, one optimal solution, or all optimal solutions?
5. **If optimizing, what is the objective?** Minimize, maximize, weighted sum, lexicographic, or Pareto?
6. **Is optimality proof required?** Or is a good plan within a time limit sufficient?
7. **What are the execution limits?** Time, memory, solution count, threads, and gap.
8. **What if there is no result?** Distinguish UNSAT from UNKNOWN/TIMEOUT.
9. **Is result explanation needed?** Store objective, bound, status, and key constraints.
10. **Who validates the solution?** Are an independent validator and reference test data in place?

This workflow helps select the solving mode based on real needs while clarifying what is guaranteed in the output.

## 18. Self-check exercises

### Exercise 1: One solution or all solutions?

A team has three employees and two shifts. Each shift needs one person and one employee cannot work both shifts. Determine when finding one solution is enough and when all assignments must be enumerated.

### Exercise 2: Checking uniqueness

After finding a valid schedule, describe how to add a no-good constraint to check whether a second schedule exists. What condition allows concluding the initial schedule is unique?

### Exercise 3: Cost optimization

There are three tasks with costs for assigning each employee. Model the variables, domains, and constraints, then write the objective to minimize total cost. Explain why the cheapest plan that violates skill eligibility is unacceptable.

### Exercise 4: Distinguishing FEASIBLE and OPTIMAL

The solver finds a solution with cost 120 and then times out when the lower bound is 105. Describe what has been proved and what remains unproved.

### Exercise 5: Multiple optimal solutions

Two plans tie for the minimum cost of 50. If the application only needs one plan, which solving mode suffices? If the user needs every plan with cost 50, what extra step is required?

### Exercise 6: Symmetry

Three identical machines are assigned to three tasks. Renaming machines creates different assignments without changing operational meaning. Explain how symmetry breaking helps and why the enumeration goal must be clarified before applying it.

### Exercise 7: Timeout and infeasibility

A model has not found a solution after a 10-second limit. Can we conclude the model is infeasible? Which statuses and information must be read to draw the right conclusion?

## 19. Takeaways

Finding one solution returns a valid assignment and can stop early. Finding all solutions must exhaustively list the solution set within the defined scope. Finding an optimal solution adds an objective function and requires distinguishing the best current solution from a proven optimal solution. If multiple solutions share the optimal value, listing all optimal solutions also requires a separate enumeration step.

When designing a model, keep variables, domains, constraints, and objectives clearly separated; understand the meanings of SAT, UNSAT, FEASIBLE, OPTIMAL, and UNKNOWN; validate solutions independently; and set appropriate execution limits. A solver can only guarantee what the model and solving mode actually request.
