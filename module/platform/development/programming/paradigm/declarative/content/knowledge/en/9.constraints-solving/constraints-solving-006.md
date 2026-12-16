# Constraint propagation to narrow the search space

In a Constraint Satisfaction Problem (CSP), the author describes variables, domains of possible values, and the conditions a solution must satisfy. The solver seeks to assign values to variables so that all constraints hold.

Trying every value combination from the start can cause the search space to grow very rapidly. **Constraint propagation** reduces that space by removing from domains any values that can no longer participate in a valid solution. When a domain changes, related constraints are re-evaluated to keep narrowing other domains.

Propagation does not necessarily find a complete solution on its own. It usually works alongside backtracking search: the solver propagates first, makes a decision when multiple possibilities remain, and then propagates further on the narrowed domains. This combination clearly reflects declarative spirit: the author specifies valid conditions, while the solver organizes inference, branching, and pruning of unsuitable possibilities.

## 1. A CSP model consists of variables, domains, and constraints

A basic CSP has three components:

- **Variables:** the quantities to be determined.
- **Domains:** the set of values each variable can take.
- **Constraints:** relationships defining which value combinations are accepted.

For example, suppose three tasks A, B, and C must be scheduled into three distinct time slots:

~~~text
Variables:
    A, B, C

Domains:
    D(A) = {1, 2, 3}
    D(B) = {1, 2, 3}
    D(C) = {1, 2, 3}

Constraints:
    A != B
    B != C
    A != C
~~~

A solution is a complete assignment, such as A = 1, B = 2, C = 3, satisfying all three conditions. The assignment A = 1, B = 1, C = 3 is not a solution because it violates A != B.

In general CSPs, each constraint may involve one or more variables. The constraint A < B involves two variables; the constraint allDifferent(A, B, C) involves all three variables and requires every assigned value to be distinct.

### 1.1. A domain is a set of candidates, not a finalized state

When the solver has:

~~~text
D(A) = {1, 2, 3}
~~~

it means A still has three candidate values. It does not mean A has taken 1, 2, or 3 yet. When propagation removes 3, the domain becomes {1, 2}; the solver still does not need to commit A to a single value yet.

Distinguish between:

- **Initial domain:** values allowed by the model and input data.
- **Current domain:** values remaining after solver propagation steps and decisions.
- **Assignment:** committing a variable to one specific value.
- **Solution:** a complete assignment satisfying all constraints.

An empty domain indicates no value remains for that variable in the current branch. The solver can conclude this branch is contradictory and backtrack.

### 1.2. Constraints determine which combinations have support

For the constraint A < B, a value of A remains useful only if at least one value in B's domain makes the relation true.

Suppose:

~~~text
D(A) = {1, 2, 3}
D(B) = {2, 3}
Constraint: A < B
~~~

The value A = 3 has no value of B greater than 3. Therefore, it cannot belong to any solution of this constraint and can be removed from A's domain.

After removal:

~~~text
D(A) = {1, 2}
D(B) = {2, 3}
~~~

Each remaining value of A has at least one supporting value of B. However, that does not yet prove the entire CSP has a solution; other constraints may still introduce contradictions.

## 2. How does constraint propagation narrow domains?

Constraint propagation checks relationships between domains and eliminates values that cannot participate in any valid combination. A propagator is usually attached to a specific constraint. When a related variable's domain changes, the propagator can be re-invoked.

A sound propagator must retain every value that could still belong to a solution of the model. It is allowed to remove a value only when it proves that value has no support under the considered constraint. Removing too much can lose real solutions; keeping some values that cannot belong to a global solution merely makes the solver spend extra search effort.

Example with A < B:

~~~text
Initially:
    D(A) = {1, 2, 3, 4}
    D(B) = {2, 3}

Propagation:
    A = 3 has no B > 3
    A = 4 has no B > 4

After narrowing:
    D(A) = {1, 2}
    D(B) = {2, 3}
~~~

When A is narrowed, other constraints containing A also need to be re-examined. If there is A < C, C's domain may be narrowed further. A local change can thus ripple across many variables in the model.

### 2.1. Possible outcomes

One propagation pass can lead to one of the following outcomes:

1. **Unchanged domains:** the constraint cannot eliminate any values at the moment.
2. **One or more domains narrowed:** the solver has fewer possibilities to consider.
3. **A singleton domain:** a variable has only one value left, often called fixed.
4. **Empty domain:** the current branch contradicts and cannot yield a solution.
5. **All variables assigned:** all constraints must be checked to confirm a complete solution.

A singleton domain does not automatically mean the problem is solved. Other variables may still be undetermined, and unchecked constraints could still be violated if the model or propagator is buggy.

## 3. Levels of local consistency

Constraint propagation is commonly described via consistency levels. Each level specifies a kind of support values in a domain must have. Stronger consistency levels typically eliminate more possibilities, but may incur higher computational cost.

### 3.1. Node consistency

A variable achieves node consistency for unary constraints if every value in its domain satisfies all constraints involving only that variable.

For example:

~~~text
D(age) = {15, 16, 17, 18, 19}
Constraint: age >= 18
~~~

Propagation removes 15, 16, and 17:

~~~text
D(age) = {18, 19}
~~~

This is simple because only individual values of a single variable need checking.

### 3.2. Arc consistency

For a binary constraint between X and Y, a value x in X's domain has support if there exists at least one value y in Y's domain such that the pair (x, y) satisfies the constraint.

X is arc consistent with respect to Y if every value in X's domain has such support. Both directions must be checked: values of X supported in Y, and values of Y supported in X.

For example:

~~~text
D(X) = {1, 2, 3, 4}
D(Y) = {2, 3}
Constraint: X < Y
~~~

- X = 3 has no value of Y greater than 3.
- X = 4 also has no value of Y greater than 4.
- X = 1 can be supported by Y = 2 or Y = 3.
- X = 2 can be supported by Y = 3.

Thus, after checking X against Y:

~~~text
D(X) = {1, 2}
D(Y) = {2, 3}
~~~

In the reverse direction, each value of Y also needs a smaller value of X. Here, Y = 2 is supported by X = 1 and Y = 3 is supported by X = 1 or 2, so Y's domain stays unchanged.

Arc consistency is a local property of each binary constraint. It does not guarantee the entire constraint network has a solution.

### 3.3. Generalized arc consistency (GAC)

For constraints with three or more variables, generalized arc consistency can be used. A value of a variable has support if there exists a combination of values for the remaining variables in the constraint such that the entire constraint is satisfied.

For example, the constraint allDifferent(A, B, C) requires three variables to take three distinct values. A value is retained only if it can be extended to a valid tuple for all three variables within their current domains.

GAC generalizes arc consistency's notion of support to multi-variable constraints. Finding support can be more expensive, but specialized propagators can leverage constraint structure to reason efficiently.

### 3.4. Bounds consistency

For large integer domains or continuous domains represented as intervals, checking every individual value can be too expensive. Bounds consistency focuses on the lower and upper bounds of a domain.

Suppose:

~~~text
X in [1, 9]
Y in [4, 8]
Constraint: X + Y = 10
~~~

Since Y is at most 8, X must be at least 2. Since Y is at least 4, X cannot exceed 6. The solver can narrow:

~~~text
X in [2, 6]
Y in [4, 8]
~~~

X's domain was narrowed without testing every value in the initial interval. For discrete domains with holes or nonlinear constraints, checking only bounds can be weaker than checking individual values; the appropriate consistency level depends on the model and solver.

### 3.5. Comparing consistency levels

| Level | Primary condition | Example |
|---|---|---|
| Node consistency | Each value satisfies unary constraints | age >= 18 |
| Arc consistency | Each value has support in the linked variable's domain | X < Y |
| Generalized arc consistency | Each value has a supporting tuple in a multi-variable constraint | allDifferent(A, B, C) |
| Bounds consistency | Domain bounds can be supported by the constraint | X + Y = 10 on interval domains |

These levels do not form a single simple scale applied identically across all models. Effectiveness depends on constraint structure, domain representation, and the propagators a solver provides.

## 4. Example of propagation along a chain of relationships

Consider three variables A, B, C:

~~~text
D(A) = {1, 2, 3}
D(B) = {1, 2, 3}
D(C) = {1, 2, 3}

Constraints:
    A < B
    B < C
~~~

Initially, each variable has three values. The solver can propagate in steps:

**Step 1 — Check A < B**

- A = 3 has no B > 3, so remove A = 3.
- B = 1 has no A < 1, so remove B = 1.

Intermediate result:

~~~text
D(A) = {1, 2}
D(B) = {2, 3}
D(C) = {1, 2, 3}
~~~

**Step 2 — Check B < C**

- B = 3 has no C > 3, so remove B = 3.
- C = 1 has no B < 1, so remove C = 1.

Result:

~~~text
D(A) = {1, 2}
D(B) = {2}
D(C) = {2, 3}
~~~

**Step 3 — Re-check A < B**

B has only 2 left. A must be less than 2, so remove A = 2:

~~~text
D(A) = {1}
D(B) = {2}
D(C) = {2, 3}
~~~

**Step 4 — Re-check B < C**

B = 2 so C must be greater than 2. Remove C = 2:

~~~text
D(A) = {1}
D(B) = {2}
D(C) = {3}
~~~

All three variables are now determined. The unique solution in this model is A = 1, B = 2, C = 3.

Notably, there was no need to try every triple (A, B, C) in turn. Each time a domain changed, new information flowed to related constraints and kept eliminating unsupported values.

## 5. Arc consistency and the AC-3 algorithm

AC-3 is a classic algorithm for establishing arc consistency in CSPs with binary constraints. The idea is to maintain a queue of directed arcs to check. An arc (Xi, Xj) requires checking whether each value of Xi is supported by at least one value in Xj.

### 5.1. The revise operation

For a constraint between Xi and Xj, REVISE(Xi, Xj) performs:

1. Iterate over each value x in Xi's domain.
2. Search for at least one y in Xj's domain such that the constraint between x and y holds.
3. If no y supports x, remove x from Xi's domain.
4. Report whether Xi's domain changed.

Example with Xi < Xj:

~~~text
D(Xi) = {1, 2, 3, 4}
D(Xj) = {2, 3}

Values Xi = 3, 4 have no support.
REVISE removes 3, 4 from D(Xi).
~~~

### 5.2. AC-3 flow

Abbreviated pseudocode:

~~~text
AC3(csp):
    queue = all directed arcs (Xi, Xj)

    while queue is not empty:
        (Xi, Xj) = pop one arc from queue

        if REVISE(Xi, Xj):
            if domain(Xi) is empty:
                return FAILURE

            for each Xk that is a neighbor of Xi, Xk != Xj:
                add (Xk, Xi) to queue

    return ARC_CONSISTENT
~~~

When Xi's domain changes, arcs from neighboring variables Xk to Xi must be re-examined because values of Xk may have lost support. The arc (Xj, Xi) does not need to be re-added immediately in this way because Xi was just narrowed based on Xj; algorithms may organize queues differently while ensuring necessary arcs are eventually checked.

If a variable's domain becomes empty, the CSP cannot have a solution under the current domain state. If the queue empties with no empty domain, the constraint network has reached arc consistency over the examined arcs.

### 5.3. Complexity and optimizations

With E arcs and maximum domain size d, classic worst-case analysis of AC-3 is typically expressed around O(E d^3), depending on arc counting and constraint representation. Actual cost also depends on how often domains change, how support is checked, and data structures.

Common optimizations:

- Queue only arcs affected by domain changes.
- Remember found supports to avoid rescanning from scratch while still valid.
- Use bitsets or suitable domain structures for fast checks.
- Use specialized propagators for common constraints.
- Choose a consistency level balancing inference strength and cost.

Not every CSP needs to run AC-3 over the whole network before search. Solvers can maintain a propagation queue and activate only relevant constraints after each decision.

## 6. Global constraints can propagate more strongly than fragmented constraints

A global constraint describes a multi-variable relationship as a structured concept. Common examples are allDifferent, cumulative, element, regular, and sum constraints.

Using a global constraint helps the solver recognize problem structure to apply a stronger propagator. Splitting a constraint manually into many binary conditions can lose global information.

### 6.1. Example of allDifferent and Hall sets

Consider:

~~~text
allDifferent(X1, X2, X3)

D(X1) = {1, 2}
D(X2) = {1, 2}
D(X3) = {1, 2, 3}
~~~

Variables X1 and X2 must take two distinct values. Because both can only take 1 or 2, they consume both values. Consequently, X3 must take 3:

~~~text
D(X1) = {1, 2}
D(X2) = {1, 2}
D(X3) = {3}
~~~

This is an example of reasoning based on a Hall set: a group of k variables has only k usable values total, so variables outside the group cannot use those values.

If expressed solely as three binary constraints X1 != X2, X1 != X3, X2 != X3, pairwise arc consistency might fail to remove 1 and 2 from X3. Each value of X3 can still find a supporting value in each other domain considered individually. A global propagator sees the group relationship and reasons more strongly.

### 6.2. Example in Sudoku

In a Sudoku row, nine cells must contain digits 1 through 9, each appearing once. The model can use:

~~~text
allDifferent(cell1, cell2, ..., cell9)
~~~

If a digit can only appear in one cell, the solver can fix that cell. If a group of cells can only use a group of digits of the same size, those digits are reserved for the group and can be removed from other cells' domains.

Strategies like naked pair, naked triple, or hidden single can be understood as forms of inference over domains and constraints. The solver can apply corresponding propagators without the author specifying the order in which cells must be checked.

### 6.3. Scheduling constraints and cumulative

In scheduling, each task may have a start time, duration, and required resource amount. The cumulative constraint states that total resource usage at any time never exceeds capacity.

For example:

~~~text
Task A: duration = 3, resource = 2
Task B: duration = 2, resource = 2
Task C: duration = 4, resource = 1

Resource capacity = 3
~~~

If A and B run together, resource demand is 4, exceeding capacity 3. The propagator can eliminate start times that cause invalid overlap or force one task to shift. A specialized scheduling propagator can reason across multiple tasks simultaneously, stronger than checking pairs of time intervals independently.

## 7. Propagating to a fixpoint

One propagator may narrow a variable's domain, giving other propagators new information. This process continues until no propagator alters any domain or a contradiction is detected.

The state where no further change occurs is called the fixpoint of the current propagation pass.

~~~text
Initial domains
     |
     v
Run relevant propagators
     |
     v
Any domain changed?
   /       \
 Yes        No
 |           |
 v           v
Queue       Reached fixpoint
related      |
constraints  v
 |          Check: all variables assigned?
 +--- loop    /       \
            Yes        No
             |          |
             v          v
         Candidate   Pick branch
         solution    and propagate further
~~~

### 7.1. Event queues avoid redundant computation

A practical solver usually does not re-run every constraint after every change. It tracks which variable's domain changed and which constraints depend on that variable.

For example, if startA's domain changes, the solver only needs to wake propagators referencing startA, such as:

- Constraint startA + durationA <= endA.
- Constraint startA < startB.
- Resource limit constraint containing task A.

If a propagator is unaffected by that change, it does not need to run again immediately. An event queue or propagation queue focuses work on constraints likely to produce further inference.

### 7.2. Properties of propagators

A useful propagator typically has these properties:

- **Sound:** never removes values belonging to a valid solution.
- **Contracting:** only keeps or shrinks domains, never adding new candidate values.
- **Monotonic:** given smaller input domains, inference output never requires restoring values removed earlier in the same branch.
- **Idempotent at fixpoint:** re-running without new information does not change domains further.

Exact properties depend on the model and solver API. When multiple propagators are scheduled fairly and each run applies valid inference, a finite process over finite domains terminates at a fixpoint or detects an empty domain.

### 7.3. A fixpoint does not equal a solution

When the queue empties, the solver only knows no more local inference under the current propagators can shrink domains further. Domains may still contain multiple values and undetected global contradictions may still exist.

Therefore, after reaching a fixpoint, the solver must:

- Confirm all variables are assigned and all constraints hold; or
- Pick an unassigned variable to branch and search.

A fixpoint is the result of the propagation phase, not a guarantee that the problem is solved.

## 8. Combining propagation with backtracking search

Propagation narrows domains; search chooses among remaining possibilities. Both mechanisms are usually combined in CSP solvers.

A common strategy is depth-first backtracking:

1. Propagate constraints to a fixpoint.
2. If any domain is empty, the current branch fails.
3. If all variables are assigned, check and return the solution.
4. If unassigned variables remain, pick a variable and a value or domain split.
5. Apply the decision and propagate again.
6. If the branch fails, undo the branch's changes and try another choice.

### 8.1. Choosing the variable with the smallest domain (MRV)

The Minimum Remaining Values (MRV) heuristic picks the unassigned variable with the smallest domain. This variable has the fewest options and thus tends to expose contradictions early if the current branch cannot succeed.

For example:

~~~text
D(A) = {1, 2, 3, 4}
D(B) = {2, 3}
D(C) = {1, 3, 4}
~~~

MRV picks B because B has only two values left. Deciding B can help propagate quickly to other variables.

### 8.2. Degree heuristic

If multiple variables tie on domain size, the degree heuristic prioritizes the variable participating in the most constraints with other unassigned variables. A decision on this variable is likely to influence many remaining parts of the model.

MRV and degree can be combined: pick the variable with the smallest domain, then use degree to break ties.

### 8.3. Choosing the least constraining value (LCV)

Least Constraining Value (LCV) prioritizes the value that eliminates the fewest choices from neighboring variables. For example, if assigning A = 1 removes only one value from other variables whereas A = 2 removes three values, LCV tries 1 first.

This is a heuristic for finding a solution early; it does not change the definition of a valid solution. If the solver must enumerate all solutions, it must still explore the other branches after finding the first solution.

### 8.4. Undoing domain changes on backtrack

When trying branch A = 1, propagation may remove many values from B, C, and other variables. If the branch fails, the solver must restore the domain state before trying A = 2.

A common implementation uses a trail or decision levels:

- Record each domain change along with the decision level that caused it.
- On backtrack, undo changes back to the target decision level.
- Restore relevant queues and propagator states per the solver's contract.

Do not restore by resetting every domain to its initial values if earlier-level decisions are still active. The solver must preserve inferences valid in the parent branch and undo only changes depending on the abandoned decision.

## 9. Arc consistency does not guarantee the CSP has a solution

Local consistency propagation is very useful but cannot replace search in all problems. A constraint network can be arc consistent yet still have no global solution.

For example, consider three variables A, B, C, each with two colors:

~~~text
D(A) = D(B) = D(C) = {red, blue}

Constraints:
    A != B
    B != C
    C != A
~~~

Every pair individually has support:

- If A = red, B can be blue.
- If B = blue, C can be red.
- If C = red, A can be blue.

Arc consistency on individual binary constraints removes no values. Yet the three variables form a triangle with only two colors. It is impossible to assign three distinct colors as required; the CSP is infeasible.

When the solver branches—for example, picking A = red—propagation forces B = blue and C = red. The constraint C != A is then violated. The solver detects an empty domain or contradiction, backtracks, and tries A = blue; the remaining branch also fails.

This example illustrates:

- Arc consistency checks support on each local constraint.
- A combination may be valid pairwise yet impossible to extend into a global solution.
- Search explores remaining choices and detects contradictions unseen at the current propagation level.

With stronger global propagators, the solver can detect contradictions earlier. However, no cheap propagation level guarantees efficiently solving all general CSPs.

## 10. Propagation in optimization problems

A basic CSP seeks an assignment satisfying all constraints. An optimization problem adds an objective function, such as reducing cost, time, or resource usage.

For example:

~~~text
Variables:
    startA, startB, startC

Constraints:
    tasks do not overlap
    resource usage <= capacity
    start times within allowed horizon

Objective:
    minimize total completion time
~~~

Propagation still eliminates values that cannot satisfy constraints. In optimization problems, the solver can also use bounds on the objective function to prune branches that definitely cannot beat the best solution found so far.

A simple branch-and-bound workflow:

1. Find a feasible solution and record the best objective value.
2. Branch on remaining domains.
3. Propagate constraints.
4. Estimate the best bound the branch can achieve.
5. If the bound cannot improve upon the current best solution, prune the branch.
6. Continue until no potentially improving branches remain or search limits are reached.

Distinguish two reasons for pruning:

- **Infeasible:** the branch violates constraints and cannot produce a solution.
- **Suboptimal (bound-pruned):** the branch may yield a solution, but cannot beat the best known solution.

An optimization solver can stop upon reaching optimality or a time limit. If stopped early, distinguish the best feasible solution found from proof that it is globally optimal.

## 11. Good modeling enables effective propagation

Propagation effectiveness depends heavily on how the author expresses the problem. The same business requirement can be modeled with different constraint sets, producing different inference strength and computational cost.

### 11.1. Declare relationships directly

If the problem requires each employee to be assigned a shift and each shift to have a capacity limit, describe:

- Variables representing each employee's shift.
- Domains consisting of eligible shifts.
- Constraints on availability, skills, and capacity.
- Balancing or cost-reduction objectives if needed.

Avoid writing step-by-step instructions like "try morning shift for the first employee, then afternoon shift..." when the solver can search over the relational model itself. Decisions like prioritizing employees with fewer eligible shifts can be left to heuristics.

### 11.2. Use global constraints whenever possible

Instead of writing many separate binary constraints for a global relationship, use a global constraint if the solver supports it. For example:

- allDifferent for distinct values.
- cumulative for resource limits over time.
- element to link an index with an array element.
- table to express allowed combinations.
- Sum or cardinality constraints for counts of variables taking a value.

Specialized propagators can exploit this structure for stronger inference than naive decomposition.

### 11.3. Avoid overly wide domains when valid bounds are known

If a task's start time can only fall within the work shift from 8:00 to 17:00, the initial domain should not include arbitrary integers. Sensible domains reduce the values the solver must consider right from the start.

However, never narrow domains based on an unverified assumption. If night shifts or exceptions can occur, include them in the model or handle them explicitly during input validation.

### 11.4. Distinguish hard constraints and soft constraints

A hard constraint is a mandatory condition. A solution violating a hard constraint is invalid.

A soft constraint expresses a tradeable preference, such as preferring familiar shifts, minimizing shift changes, or balancing workload across staff. Soft constraints are usually placed into the objective function or a weighted optimization model.

Do not turn a preference into a hard constraint if the business permits exceptions. Doing so can cause the problem to be reported infeasible even when acceptable plans exist.

## 12. How does an engine organize propagation?

A CSP solver typically coordinates several components:

| Component | Responsibility |
|---|---|
| Model | Stores variables, domains, and constraints |
| Domain store | Manages current domains and narrowing operations |
| Propagator | Infers which values no longer have support |
| Propagation queue | Schedules propagators that need to re-run |
| Search strategy | Selects variables, values, or domain splits |
| Trail/undo manager | Restores changes upon backtracking |
| Solution checker | Verifies complete assignments |
| Objective manager | Tracks bounds and best solution in optimization problems |

An execution flow typically looks like:

1. Initialize domains from the model and input data.
2. Enqueue initial propagators.
3. Run propagation to a fixpoint or detect a contradiction.
4. If variables remain unassigned, the search strategy picks a decision.
5. Record state for backtracking.
6. Narrow domains per the decision and continue propagation.
7. When a branch fails, undo changes and try another branch.
8. When a complete assignment is found, verify the solution and update results.

The solver can optimize waking propagators, caching supports, and managing domains with bitsets, intervals, or discrete structures. Authors usually do not need to direct these operations; they need to describe relationships accurately and understand the guarantees of the solver in use.

## 13. Evaluating propagation cost vs. strength

Stronger propagation usually shrinks the search tree, but propagators themselves consume time and memory. Thus, "eliminating the most values" does not always mean "solving the fastest".

For example:

- A simple propagator may run very fast yet eliminate only a few values.
- A global propagator may eliminate many more values yet require complex computation.
- A good model can help strong propagators detect contradictions early.
- A redundant or under-constrained model may waste evaluations while gaining little information.

When evaluating a solver, measure separately:

- Propagation time.
- Propagator invocation count.
- Number of values removed.
- Search node count and backtrack count.
- Number of solutions found.
- Ratio of branches pruned by contradiction vs. objective bounds.
- Memory used by domains, queues, and trail.

These metrics help pinpoint whether the bottleneck lies in the model, propagators, or search strategy. Looking only at total runtime may obscure the cause.

## 14. Testing correctness of propagation and solvers

A solver returning a solution does not prove the model accurately represents business requirements. Both the model, propagation correctness, and search behavior must be tested.

### 14.1. Check complete solutions

For each returned solution:

- All required variables have values.
- Values lie within declared domains.
- All hard constraints are satisfied.
- The objective function is computed accurately if optimizing.
- Auxiliary conditions such as uniqueness, capacity, or dependencies hold.

Have a solution checker independent of the propagators to catch modeling or implementation bugs.

### 14.2. Verify propagators do not drop valid solutions

For small CSPs with finite domains, you can enumerate every assignment before propagation. Then compare the solution set against the solution set remaining after applying propagators.

A sound propagator must preserve all valid solutions. It may leave behind some values that do not belong to any global solution because inference is only local, but it must never delete a value needed for a valid solution.

### 14.3. Test edge cases

| Case | What to verify |
|---|---|
| Empty initial domain | Solver reports contradiction or invalid input |
| Single-value variable | Related constraints propagate properly |
| Conflicting constraints | Empty domain or failure is detected |
| Multiple solutions | Solver returns the right count per search mode |
| No solution | Solver concludes infeasible or reports inconclusive status per limits |
| Global constraint | Propagator properly exploits multi-variable relationships |
| Failing branch | Domains restore accurately on backtrack |
| Optimization problem | Best solution and optimality status are clearly distinguished |

### 14.4. Test behavior under search limits

General CSPs can have enormous search spaces. If a solver is bounded by time or node limits, results can be:

- Found a feasible solution.
- Proved infeasible.
- Proved optimal.
- Found no solution yet, without proving infeasibility.
- Found a best current solution, without proving optimality.

APIs or result reports must distinguish these statuses. Do not interpret a timeout as proof that the problem has no solution.

## 15. Common mistakes when using constraint propagation

- **Confusing remaining domains with a solution:** a smaller domain only shows narrowed possibilities, not a complete assignment.
- **Assuming arc consistency proves a solution exists:** local consistency does not guarantee an assignment satisfying the whole network.
- **Using binary constraints instead of a global constraint when global inference is needed:** the solver may miss strong domain-narrowing opportunities.
- **Narrowing domains based on unverified assumptions:** an incorrect bound can eliminate valid solutions.
- **Running every propagator after every change:** increases overhead when only a few constraints are affected.
- **Failing to restore domains on backtrack:** later branches can be corrupted by decisions from earlier branches.
- **Mixing side effects into propagators:** the solver may invoke propagators multiple times or in varying orders; I/O and external updates may repeat.
- **Failing to distinguish hard constraints from soft constraints:** a problem can be reported infeasible because a preference was modeled as mandatory.
- **Confusing timeout with infeasibility:** a search limit only shows the solver has not finished proving.

## 16. Workflow for designing a CSP with propagation

1. **Define variables and each variable's meaning.** Each variable represents a concrete decision, such as an employee's shift or a task's start time.
2. **Define initial domains.** List valid values according to data and business rules.
3. **Describe hard constraints.** State mandatory relationships between variables, resource limits, uniqueness, and dependencies.
4. **Select appropriate global constraints.** Use allDifferent, cumulative, table, or specialized constraints if supported by the solver.
5. **Choose propagation level.** Determine whether arc consistency, GAC, bounds consistency, or specific propagators suit the structure and domain scale.
6. **Choose search strategy.** Use MRV, degree, LCV, or branching strategies matching the goal.
7. **Test soundness and results.** Compare with brute force on small models, validate solutions independently, and test edge cases.
8. **Measure performance.** Track propagation counts, values removed, search nodes, and memory cost.
9. **Report solve status.** Distinguish feasible, infeasible, optimal, and inconclusive due to limits.

## 17. Key principles to remember

Constraint propagation uses declared relationships to eliminate unsupported values from variable domains. When a domain changes, related propagators re-run until reaching a fixpoint or detecting a contradiction. Levels such as arc consistency, generalized arc consistency, and bounds consistency provide different inference strengths.

Propagation is typically paired with backtracking search. Variable and value heuristics decide which branch to try first; propagation narrows domains within each branch; the trail enables restoring state on backtrack. Global constraints help the solver see multi-variable structure and eliminate possibilities that pairwise checks miss.

**The author describes the conditions of a solution; the solver uses propagation to narrow domains and search to explore remaining choices.** For a reliable system, model accurately, pick suitable propagators, verify soundness, manage backtracking state, and clearly separate proven results from unfinished ones.
