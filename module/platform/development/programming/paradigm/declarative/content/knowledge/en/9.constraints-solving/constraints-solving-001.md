# Constraint satisfaction problems and the role of solvers

A problem is often naturally described by conditions that a solution must satisfy: scheduling without room conflicts, assigning staff so that required skills are covered, filling a Sudoku grid so that no number repeats in any row or column, or allocating resources within a budget limit. Instead of writing all the loops to try every possibility manually, we can model variables, domains, and constraints, and then delegate finding a solution to a *solver*.

This approach belongs to *constraint programming*. It fits declarative thinking: the author states **the conditions that define a valid plan**, while the solver chooses how to reason and search to find a plan that satisfies those conditions.

A correct constraint model needs to express business requirements completely. A solver can find a model's solution very well, but it cannot automatically know that a business rule was omitted from the model.

## 1. What is a constraint satisfaction problem?

A *Constraint Satisfaction Problem* (CSP) is usually described by a triple:

\[
\text{CSP} = (X, D, C)
\]

Where:

- **Variables** \(X = \{X_1, X_2, \ldots, X_n\}\): the quantities to be determined.
- **Domains** \(D = \{D_1, D_2, \ldots, D_n\}\): the set of values each variable is allowed to take; \(X_i\) takes values in \(D_i\).
- **Constraints** \(C = \{C_1, C_2, \ldots, C_m\}\): conditions restricting the values of one or more variables.

A solution is an assignment of values to variables such that every variable lies within its domain and all constraints are satisfied.

For example, suppose we need to schedule two tasks A and B on the same machine. A takes 2 hours, B takes 3 hours; each task can start at an integer hour from 0 to 5. We can model this as:

\[
\begin{aligned}
start_A, start_B &\in \{0,1,2,3,4,5\} \\
start_A + 2 &\leq start_B \quad \text{or} \\
start_B + 3 &\leq start_A
\end{aligned}
\]

The last constraint ensures the two tasks do not overlap. For instance, `start_A = 0`, `start_B = 2` is a valid plan. `start_A = 1`, `start_B = 2` is invalid because the two intervals intersect.

The author describes the non-overlap condition. The solver decides which value to try first, which domains can be narrowed, and when to backtrack.

## 2. Distinguishing variables, domains, and constraints

These three components play different roles. Confusing them often leads to an incorrect or hard-to-solve model.

### 2.1. Variables represent what needs to be decided

A variable does not have to be a number. It can be:

- The room assigned to a meeting.
- The employee assigned to a shift.
- The start time of a task.
- The color assigned to a region on a map.
- The server receiving a job.
- The true/false value of a choice.

Create variables for the decisions the solver needs to make. If a quantity can be computed directly from other variables, an extra variable is sometimes unnecessary; however, auxiliary variables can make the model easier to read or improve constraint propagation.

### 2.2. Domains define allowed values

A *domain* restricts the values a variable can take. For example:

- `room` belongs to `{A101, A102, B201}`.
- `shift` belongs to `{morning, afternoon, night}`.
- `startTime` belongs to integers from 0 to 23.
- `isAssigned` belongs to `{true, false}`.

The closer the domain is to reality, the fewer impossible values the solver has to consider. For example, if an employee cannot work the night shift, remove the night shift from that employee's assignment variable domain instead of only adding an extra condition at the end.

### 2.3. Constraints define valid combinations

Constraints can apply to one variable or multiple variables:

- Unary: `age >= 18`.
- Binary: `start_A != start_B`.
- Multi-variable: the total number of assigned staff equals the demand for each shift.
- Global constraint: all values in a group of variables must be distinct (`allDifferent`).

Constraints should reflect business rules as checkable expressions. For example, "each room can host at most one meeting at a time" must be modeled over the corresponding time intervals and rooms; merely requiring two meetings to have different IDs is not enough to prevent scheduling conflicts.

## 3. Examples of modeling familiar problems

### 3.1. Sudoku

For a 9 × 9 Sudoku:

- There are 81 variables, each corresponding to a cell.
- The domain of each unknown cell is the integers from 1 to 9; a given cell has a domain containing only its fixed value.
- Each row, each column, and each 3 × 3 block must contain distinct values.

The "all distinct" condition can be expressed using the global constraint `allDifferent` for each row, column, and block. Given numbers are placed into the domains or expressed as fixed constraints.

The solver finds an assignment for the empty cells so that every group satisfies the conditions. If no assignment exists, the model or input data is contradictory. If there are multiple solutions, the puzzle may lack conditions to uniquely determine a single solution.

### 3.2. Map coloring problem

Suppose each region on a map needs a color from `{red, green, yellow}` and two regions sharing a border cannot have the same color.

- Each region is a variable.
- The domain of each variable consists of the three colors.
- For each pair of adjacent regions, add a constraint that the two variables differ.

This model does not need to specify which region to color first. The solver chooses the assignment order and finds a way to satisfy all adjacency relations.

### 3.3. Staff scheduling

Suppose there are employees, shifts, and staffing demands:

- Variables can represent the employee assigned to each shift.
- Domains include only employees who have the required skills and are available for that shift.
- Constraints ensure each shift has enough staff, one person does not take two overlapping shifts, and a person's total shifts do not exceed a limit.
- Conditions to balance shift counts or prioritize preferences can be added.

The key point is to distinguish mandatory conditions from preferences. "A person cannot work two overlapping shifts" is a hard constraint. "Prefer assigning morning shifts to employee A" is usually a soft constraint or an optimization objective.

## 4. Hard constraints, soft constraints, and objective functions

Not every requirement has the same degree of enforcement.

### 4.1. Hard constraints

A *hard constraint* must be satisfied in every accepted solution. For example:

- A room cannot host two overlapping meetings.
- Total allocated goods cannot exceed inventory stock.
- An employee cannot work two overlapping shifts.
- A Sudoku cell can only take one value from its allowed domain.

If hard constraints conflict, the problem has no feasible solution (*infeasible*).

### 4.2. Soft constraints

A *soft constraint* expresses a preference or goal that should be achieved but may be violated if necessary to find a feasible plan. For example:

- Prefer employees working shifts they registered for.
- Minimize the number of room changes.
- Reduce waiting time between two tasks.
- Distribute workload evenly.

A common approach is to assign a cost or penalty score to each violation. The solver minimizes total cost or maximizes satisfaction while still satisfying all hard constraints.

### 4.3. CSP and constraint optimization problems

A pure CSP asks whether any assignment satisfies all constraints, or finds one or more such assignments. A *Constraint Optimization Problem* adds an objective function to rank feasible solutions.

For example:

\[
\text{Minimize } \sum_i penalty_i
\]

subject to all hard constraints remaining true. A feasible solution is not necessarily an optimal solution. To claim optimality, the solver must prove that no better solution exists in the given model.

## 5. What does a solver do?

A solver is an engine that takes a constraint model and searches for a solution according to a strategy. It does not simply try every combination in order. Practical solvers typically combine multiple inference and search techniques.

A general workflow may include:

1. Parsing the model, data types, domains, and constraints.
2. Normalizing or transforming the model into a suitable internal representation.
3. Propagating constraints to eliminate values that cannot belong to any solution.
4. If not yet resolved, selecting a variable or decision to branch on.
5. Trying a choice and continuing inference; if a contradiction is detected, backtracking or learning from the conflict.
6. When a complete assignment is found, checking the constraints and returning the corresponding status.

This is a general model. Different solvers may use different architectures, algorithms, and step orderings.

## 6. Constraint propagation: narrowing domains before searching

*Constraint propagation* uses known conditions to eliminate values that cannot participate in any solution consistent with the applied level of inference.

For example, given two variables:

\[
x \in \{1,2,3,4\}, \qquad y \in \{1,2,3,4\}
\]

and the constraint:

\[
x < y
\]

The value `x = 4` cannot be valid because there is no value of `y` greater than 4. The value `y = 1` cannot be valid either because there is no `x` less than 1. The solver can narrow the domains:

\[
x \in \{1,2,3\}, \qquad y \in \{2,3,4\}
\]

This narrowing does not require testing every pair exhaustively. It uses the structure of the constraint to eliminate candidates that cannot participate in a solution.

### 6.1. Forward checking

During search, after assigning a variable, forward checking checks whether unassigned variables still have values compatible with the relevant constraints. If a variable's domain becomes empty, the current branch definitely cannot produce a solution and can be pruned early.

### 6.2. Arc consistency

For a binary constraint between two variables, a value in the domain of one variable is considered supported if there exists at least one value in the domain of the other variable that satisfies the constraint. Arc consistency removes unsupported values.

Arc consistency is stronger than checking only after both variables are assigned. However, it does not guarantee that every problem will be solved completely without search. A model may still have many combinations requiring branching even after reaching this consistency level.

### 6.3. Global constraints

A constraint like `allDifferent(X1, X2, ..., Xn)` states that all variables in the group must take distinct values. If expressed as multiple pairwise constraints, a solver can still process it, but a specialized propagator for `allDifferent` can reason more strongly in certain cases.

Other global constraints can describe sums, counts, resource allocation, or non-overlap. Using specialized constraints helps the solver recognize problem structure instead of having to infer it from many small, disconnected conditions.

## 7. Search, branching, and backtracking

Constraint propagation is often not enough to determine all variables. The solver needs to make a decision, assign a value or split a domain into cases, and continue reasoning.

### 7.1. Backtracking

Backtracking is a common search strategy:

1. Select an unassigned variable.
2. Select a value remaining in that variable's domain.
3. Apply the assignment and propagate related constraints.
4. If there is no contradiction, continue assigning another variable.
5. If there is a contradiction, backtrack and try another choice.

If all variables are assigned and all constraints are satisfied, we have a solution. If all branches of a complete search are eliminated, the solver can conclude there is no solution, provided the domains and algorithm fall within what the solver handles completely.

### 7.2. Choosing the variable with the smallest domain (MRV)

The *Minimum Remaining Values* heuristic prioritizes the unassigned variable with the fewest valid values. This variable is prone to contradiction; handling it early can help detect failing branches before investing many search steps.

### 7.3. Choosing the variable with the most related constraints

The *degree heuristic* prioritizes the variable involved in the most constraints with unassigned variables. Assigning that variable can affect many remaining parts and increase propagation effectiveness.

### 7.4. Choosing the value that least restricts other variables

The *Least Constraining Value* heuristic tries first the value that eliminates the fewest choices from other variables. This can help preserve more feasible search paths.

Heuristics mainly affect performance and the order in which solutions are explored. For a complete solver running to completion, they must not alter the model's set of valid solutions.

## 8. A declarative model does not dictate a single algorithm

An important aspect of constraint programming is that modeling and solving strategy are separated.

The author can declare:

- Which variables need to be determined.
- Which values each variable is allowed to take.
- Which combinations are forbidden or required.
- Which objective to optimize, if any.

The solver can choose:

- Variable assignment order.
- Which value or branch to try first.
- Propagation techniques and consistency levels.
- How to learn from conflicts.
- Branching strategies, parallelization, and resource limits.

This makes it possible to change solving strategies without rewriting the meaning of the problem. However, if time limits or incomplete solvers are used, observed results may change; the solve status must be read rather than assuming a complete conclusion is always reached.

## 9. How do CSP, SAT, and SMT differ?

These families of techniques are closely related but not identical.

| Model | Primary objects | Examples |
| --- | --- | --- |
| CSP / Constraint Programming | Variables, value domains, and general constraints | Scheduling, assignment, Sudoku. |
| SAT | Boolean variables and propositional logic formulas | Checking whether a true/false combination satisfies a formula. |
| SMT | Logic formulas combined with theories such as integers, reals, arrays, or bit-vectors | Checking arithmetic and logic conditions in programs. |

Some solvers combine SAT solving, constraint propagation, search, and specialized techniques. CP-SAT is an example of combining SAT technology with constraint modeling and integer-domain optimization. Choosing a solver depends on variable types, constraint theories, objectives, and performance requirements.

Do not choose a technology based solely on its name. First identify which value domains and types of conditions the problem needs to represent.

## 10. Modeling example in MiniZinc

MiniZinc is a constraint modeling language. It allows describing variables, domains, constraints, and objectives, and then using a compatible solver to solve them.

Example of the two-task single-machine problem:

```minizinc
int: horizon = 5;
var 0..horizon: startA;
var 0..horizon: startB;

constraint startA + 2 <= startB \/ startB + 3 <= startA;

solve satisfy;

output ["A starts at: ", show(startA), "\n",
        "B starts at: ", show(startB), "\n"];
```

The model declares two start-time variables, their domains, and the non-overlap condition. `solve satisfy` requests finding an assignment that satisfies the constraints. A compatible solver decides how to search.

This is a minimal modeling example. In a real-world scheduling problem, it is necessary to clearly define time units, completion deadlines, work calendars, shared resources, and how to handle tasks that cannot be executed.

## 11. Finding one solution, finding all solutions, and proving infeasibility

A solver may provide different modes or statuses:

- **Find one solution:** stop when a valid assignment is found.
- **Enumerate all solutions:** continue searching until no other solutions remain within the model's scope.
- **Check feasibility:** conclude whether or not an assignment exists that satisfies the constraints.
- **Optimize:** find the best solution according to an objective function, and potentially prove no better solution exists.

Finding no solution can stem from two different situations:

1. The problem is genuinely unsolvable because the constraints contradict each other.
2. The solver has not yet found a solution or lacks sufficient basis to conclude due to running out of time, memory, or search limits.

These two situations must not be equated. An `UNKNOWN` or timeout status does not mean `INFEASIBLE`.

## 12. Reading solver return statuses

Exact status names depend on the library, but many solvers distinguish similar outcomes as follows:

| Conceptual status | Meaning |
| --- | --- |
| `FEASIBLE` / `SAT` | Found at least one solution satisfying the model. |
| `OPTIMAL` | Found an optimal solution and established a proof of optimality under the model. |
| `INFEASIBLE` / `UNSAT` | Proved that no solution exists in the considered model. |
| `UNKNOWN` | No complete conclusion reached yet, for example due to time or resource limits. |
| `MODEL_INVALID` | The model is invalid according to the solver's requirements. |

For optimization problems, `FEASIBLE` may mean the solver found a valid plan but has not proved it is the best. If the application only needs a usable plan, that result can be helpful; if the contract requires global optimality, a status proving optimality is needed.

When receiving `UNKNOWN`, the application should preserve the fact that no conclusion has been reached yet. Do not automatically convert it into "no plan exists" or "already optimal".

## 13. Reasons why a model can be hard to solve

A model can be logically correct yet computationally very hard to solve. Several factors commonly increase difficulty:

- Variable domains are too wide or lack useful bounds.
- Many variable combinations interact, but constraints do not help prune branches early.
- The model lacks necessary constraints, causing the solver to explore many useless possibilities.
- Constraints are expressed as disconnected formulas that lose structure a specialized solver could exploit.
- The objective function has many near-equal solutions, making proving optimality time-consuming.
- Problem size grows rapidly with the number of variables; the search space can grow exponentially.

### 13.1. Narrow valid domains

If it is known that an employee cannot work the night shift, remove the night shift from that variable's domain. If a task must finish before hour 17 and lasts 2 hours, its latest start time is hour 15. Encoding this information directly into domains can significantly reduce the number of values to examine.

### 13.2. Declare strong, domain-aligned relationships

Use global constraints or specialized constraints when the solver supports them. For example, `allDifferent` can convey distinctness requirements more effectively than a set of hand-written conditions.

### 13.3. Avoid adding unnecessary redundant variables and constraints

Auxiliary variables can improve model readability or propagation, but they also increase model size. Redundant constraints can be helpful if they are logical consequences that improve inference; conversely, unnecessary duplicate expressions can make the model harder to maintain. Measure and compare rather than assuming more constraints are always better.

### 13.4. Distinguish modeling from solver tuning

Before changing heuristics or search parameters, check whether the model already expresses the domains and conditions properly. An incorrect model cannot be fixed by choosing a faster search strategy.

## 14. Testing constraint models

Testing a CSP is not just verifying that the solver returns a value. Both the model and the results must be validated.

### 14.1. Check all constraints on the solution

Write an independent checker to verify:

- Every variable lies within its allowed domain.
- All hard constraints hold.
- Important business conditions have not been omitted.
- The objective function is computed accurately from the solution.

An independent checker helps catch modeling bugs or integration bugs between the application and the solver.

### 14.2. Test edge cases

Test scenarios such as:

- A variable domain containing only one value.
- Empty domains or contradictory input data.
- Zero solutions, exactly one solution, and multiple solutions.
- Resources lower than minimum demand.
- All tasks sharing the same deadline or the same resource.
- A time limit too low, causing the solver to return an inconclusive status.

### 14.3. Test optimality separately from feasibility

If there is an objective function, check whether the solution satisfies hard constraints and whether the objective value is computed correctly. If the solver reports `OPTIMAL`, verify the status via the API. If it only reports `FEASIBLE`, do not record the result as proven optimal.

### 14.4. Compare against a simple solver on small instances

For small models, you can enumerate every assignment using an independent brute-force program and compare the solution set with the solver. This helps validate the model and solver configuration before running on large datasets.

### 14.5. Measure performance and record configuration

Record the solver version, seed if applicable, number of variables, domain sizes, number of constraints, runtime, termination status, and resource limits. When the solver supports it, inspect statistics on branches, conflicts, propagations, and the *optimality gap*.

## 15. Side effects and integrating a solver into an application

The CSP solving part is typically a computation over a model and input data. However, the surrounding application may have side effects such as reading from a database, persisting schedules, sending notifications, or updating task statuses.

Separate these steps:

1. Fetch data and build the model from a well-defined snapshot.
2. Invoke the solver with the chosen limits and configuration.
3. Interpret the returned status.
4. Independently validate the solution before using it.
5. Only persist results or trigger external effects when the status meets business requirements.

If the solver returns `UNKNOWN` or times out, do not write an incomplete assignment as a confirmed schedule. If multiple users concurrently update source data, check consistency between the solved snapshot and current state before applying the solution.

For problems with multiple solutions, results may change when solver version, seed, thread count, or heuristics change. If the application requires reproducibility, record those factors and add an appropriate solution-selection rule.

## 16. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| CSP is just enumerating every combination. | Solvers typically combine constraint propagation, heuristics, search, and conflict learning. |
| Having variables and domains is enough. | Constraints must fully express the problem's validity conditions. |
| Constraint propagation always finds a solution. | Propagation can narrow domains, but branching or search is often still required. |
| The solver returning one solution means it is unique. | Multiple solutions may exist; uniqueness requires checking or adding conditions. |
| Finding no solution means the problem is infeasible. | Timeout or `UNKNOWN` only indicates no conclusion was reached yet. |
| Having a feasible solution means it is optimal. | Feasibility and optimality are two different conclusions. |
| The solver automatically understands business rules. | The solver only solves the declared model; omitted rules will not be added automatically. |
| Declarative models always run fast. | The search space can be huge; domains and constraints must be designed carefully and performance measured. |

## 17. Workflow for building a CSP model

When translating business requirements into a model, you can follow this sequence:

1. **Clarify the decisions to be made:** which variables need to be determined?
2. **Define valid domains:** which values can each variable take, and why?
3. **List hard constraints:** which conditions must never be violated?
4. **Identify soft constraints or objectives:** which plans are preferred over others?
5. **Choose solver and representation:** does the problem use finite domains, Booleans, integers, reals, or specialized structures?
6. **Run and read the status:** feasible, optimal, infeasible, or inconclusive?
7. **Independently validate the solution:** verify all constraints and business rules.
8. **Evaluate operations:** runtime, memory, reproducibility, and timeout handling.

## Conclusion

A constraint satisfaction problem models a problem using variables, value domains, and constraints. A solver takes that model and uses constraint propagation and search strategies to find one or more valid assignments, or reach a conclusion within the engine's capabilities and limits.

Constraint programming separates problem meaning from search algorithms. To use it effectively, model requirements accurately, distinguish hard constraints from soft objectives, understand propagation and search, read solver statuses properly, and validate solutions before causing side effects in a real system.
