# Search, backtracking, and solver strategy choices

## 1. Solvers find solutions within a choice space

A Constraint Satisfaction Problem (CSP) is typically modeled with three components:

- Variable set `X = {X1, X2, ..., Xn}`.
- Value domain `D(Xi)` for each variable.
- Constraint set `C` specifying which value combinations are accepted.

A solution is an assignment of values to variables such that all constraints are satisfied. When domains are finite, every possible assignment can be pictured as a search space. If each variable has `d` values on average and there are `n` variables, raw combinations can reach `d^n`.

For example, scheduling three meetings into four time slots can be modeled with variables `M1`, `M2`, `M3`, each taking one of four values. Before considering constraints, there are `4^3 = 64` assignments. Conditions such as no room conflicts, no time overlaps, or requiring participants to attend only during working hours eliminate many combinations.

A solver combines search with inference to avoid blindly testing every combination. It picks variables, tries values, propagates consequences of choices, detects contradictions early, and backtracks when the current branch cannot lead to a solution.

## 2. Search states and search trees

A search state typically includes:

- Assignments made so far.
- Remaining domains of unassigned variables.
- Active constraints and propagation state.
- Auxiliary information such as prior decisions, value-elimination reasons, and discovered conflicts.

At each step, the solver picks an unassigned variable and branches on its values or on a domain split. Each branch produces a child state. If a child state has no valid values left or violates a constraint, that branch is pruned.

```text
                  Initial state
                        |
                Select variable X1
                 /      |      \
              X1=a    X1=b    X1=c
               |        |        |
           Propagate Propagate Propagate
               |        |        |
            Valid?  Conflict?  Valid?
             /  \       |       /  \
          Pick  ...  Backtrack Pick ...
          next                 next
```

A path from root to leaf represents a sequence of decisions. A leaf can be a complete solution, a contradictory state, or an inconclusive state due to resource limits. The solver must distinguish these cases.

## 3. Backtracking: depth-first search and retreat

Backtracking is the fundamental strategy for solving CSPs. The solver extends an assignment step by step. When the current choice makes constraints unsatisfiable, it returns to an earlier decision and tries another option.

General pseudocode:

```text
SEARCH(state):
    if all variables are assigned:
        return solution(state)

    variable = choose_unassigned_variable(state)

    for value in order_values(variable, state):
        mark = save_domain_state(state)
        assign(variable, value)

        if propagate(state) and SEARCH(state) succeeds:
            return solution

        restore_domains(state, mark)
        undo_assignment(variable)

    return failure
```

In practical implementations, solvers often use a trail (change log) to record which values were removed, which variables were assigned, and what information needs restoring. On backtrack, it restores state back to the exact point before the current branch rather than copying the entire model at every step.

### Why can backtracking still be slow?

If the solver picks the wrong variable or tries unfavorable values, it can descend deep into a huge branch before discovering a contradiction. After backtracking, it might repeat similar reasoning in another branch.

In the worst case, search still has exponential complexity. Heuristics and propagation do not eliminate all hard cases; they shrink the search space and detect failing branches sooner.

## 4. Constraint propagation: reasoning before branching

Constraint propagation uses constraints to eliminate values that a propagator can prove have no remaining support under the consistency level it maintains. Inference strength depends on constraint types and propagation algorithms; not every propagator detects every value incapable of appearing in a global solution. When a variable's domain changes, the solver wakes related constraints and propagates further.

For example, three variables `A`, `B`, `C` have domain `{1, 2, 3}` and constraints `A < B`, `B < C`. If `A = 2` is assigned, the first constraint removes `1` and `2` from `B`'s domain, leaving `B = 3`. However, when `B = 3`, `B < C` leaves no value for `C`; the solver detects the contradiction immediately and backtracks.

Propagation can be applied at multiple levels.

### Forward checking

Forward checking inspects constraints linking the newly assigned variable to unassigned variables. It removes from unassigned variables' domains any values incompatible with the new assignment.

Graph coloring example: when assigning vertex `A` red, the solver removes red from the domains of unassigned adjacent vertices. If an adjacent vertex has no color left, the current branch fails.

Forward checking is relatively cheap, but often fails to detect contradictions among unassigned variables themselves. Individual domains may still contain values with no combination satisfying all constraints among those variables.

### Arc consistency

For a binary constraint between `X` and `Y`, a value `x` in `X`'s domain has support if there exists at least one `y` in `Y`'s domain such that `(x, y)` satisfies the constraint. Arc consistency requires every value in each variable's domain to have support in the other variable.

The AC-3 algorithm uses a queue of arcs to check. Removing a value from `X`'s domain may require re-queueing related arcs because narrowing `X` can eliminate support for another variable.

Arc consistency is stronger than forward checking in many models, but requires extra work. It also does not guarantee the CSP has a solution: a constraint network can be arc-consistent yet still infeasible due to contradictions emerging only across multiple variables simultaneously.

### Generalized arc consistency and global constraints

For constraints involving more than two variables, the solver can apply generalized arc consistency or specialized propagators. For instance, `all_different(X1, ..., Xn)` requires all variables to take distinct values. A global propagator can infer more strongly than splitting into all pairs `Xi != Xj`.

Common global constraints:

- `all_different`: variables must have pairwise distinct values.
- `cumulative`: tasks with durations and resource demands must not exceed capacity over time.
- `element`: selects an array element by a variable index.
- `table`: a tuple of variable values must belong to an allowed set of combinations.

When possible, use global constraint representations supported by the solver instead of manually expanding into many small conditions. The solver may have propagators specifically optimized for that structure.

## 5. Variable selection: Variable ordering

Variable assignment order strongly impacts how many branches the solver must explore. A good heuristic typically picks variables that expose contradictions early or drive significant progress.

### Minimum Remaining Values (MRV) / First Fail

MRV picks the unassigned variable with the smallest remaining domain. The idea is to tackle the "hardest" variable first: if that variable cannot take any value, the solver detects failure early instead of building out the rest of the assignment.

For example:

| Variable | Remaining domain | Value count |
| --- | --- | ---: |
| `A` | `{1, 2, 3}` | 3 |
| `B` | `{2}` | 1 |
| `C` | `{1, 3}` | 2 |

MRV picks `B` because only one value remains. If that single value causes a contradiction, the solver immediately knows the current branch fails.

MRV is often called `first_fail` in some constraint modeling languages. When domains tie in size, the solver needs a tie-breaker.

### Degree heuristic

The degree heuristic prioritizes the variable participating in the most constraints with other unassigned variables. When MRV has multiple candidates with equal domain size, picking a high-degree variable lets one decision affect many other variables and trigger more propagation.

In graph coloring, a vertex with many uncolored neighbors is usually an influential choice. If that vertex cannot take any color, early detection saves search effort elsewhere.

### Domain over Weighted Degree (dom/wdeg)

Another dynamic heuristic computes the ratio between current domain size and the sum of weights of associated unsatisfied constraints, typically preferring the variable with the smallest `dom/wdeg` ratio. Constraints that repeatedly cause conflicts can have their weights incremented, prioritizing their associated variables in subsequent selections.

The idea is learning from search history: regions that frequently fail should be checked earlier. Exact calculation and weight-update rules depend on the solver.

### Impact-based heuristic

An impact heuristic estimates how much a decision narrows the domain spaces of other variables. A variable or value with high impact can help the solver quickly separate promising branches from failure-prone ones.

Estimating impact incurs computational overhead. Complex heuristics are not always better than simple MRV; effectiveness depends on problem structure and the solver.

## 6. Value selection: Value ordering

After picking a variable, the solver must decide which value to try first. For problems needing only one solution, good value ordering can find a solution sooner.

### Least Constraining Value (LCV)

LCV prioritizes the value that eliminates the fewest options from related variables' domains. The idea is to preserve as many possibilities as possible for the rest of the problem.

For example, when coloring vertex `A`, red might remove red from five neighbors' domains, whereas green only removes green from two neighbors. All else being equal, LCV tries green first.

LCV is useful when the goal is finding a feasible solution fast while keeping remaining space open. It is not always optimal: a seemingly less constraining value might lead into a hard branch, while a tightly constraining value might expose solution structure early.

### Trying smallest or largest values

Some solvers support `indomain_min`, `indomain_max`, or similar strategies. Trying smaller values first may suit problems where smaller values lead to good solutions or propagate easily; trying larger values first may suit the opposite case.

There is no universal rule that small values are always better. Consider value domains, optimization direction, and constraint relationships.

### Objective-guided value ordering

For optimization problems, a solver may prioritize values likely to produce better solutions under the objective function. For example, to minimize schedule completion time, trying earlier start times can quickly yield a good incumbent. To maximize profit, trying high-profit choices first can be helpful.

However, value-trying order is only a heuristic. The solver must still prove no better solution exists before claiming optimality if using a complete search algorithm.

## 7. Branching: trying single values or splitting domains?

For variables with finite discrete domains, a solver may use n-ary branching: each branch assigns one concrete value. For integer variables with large domains, splitting the domain into two parts can be more efficient.

Example for `start` in `[0, 1000]`:

- **Assign-and-remove:** try `start = 0`; the remaining branch excludes 0.
- **Domain split:** try `start <= 500`; the remaining branch is `start >= 501`.

Domain splitting balances the search space and suits large integer domains. Some solvers pick split points based on midpoint, objective values, or propagation-derived bounds.

For set variables, Boolean variables, or structured variables, branching differs too. For instance, the solver might pick a Boolean `takeItem` and try true/false, or branch on a literal in SAT.

## 8. Chronological backtracking and conflict-based backtracking

### Chronological backtracking

Chronological backtracking returns to the most recent decision that still has untried options. It is simple and easy to implement, but sometimes revisits decisions unrelated to the newly discovered conflict.

For example, the solver assigned `A`, `B`, `C`, `D`; the contradiction only involves `A` and `B`, yet chronological backtracking may sequentially undo `D`, `C`, and only then `B`.

### Backjumping

Backjumping uses conflict information to jump directly back to a relevant decision. If the current contradiction depends only on `A` and `B`, the solver can skip intermediate decision levels that did not participate in the cause.

Conflict-directed backjumping maintains the set of variables or decisions involved in a conflict. When a contradiction occurs, the solver identifies the appropriate decision level to jump back to instead of always stepping back one level.

### Nogood learning

A nogood is a combination of decisions that cannot appear together in any solution. When the solver discovers a conflicting combination, it can record it to avoid re-exploring the same situation in another branch.

For example, if `A = red` together with `B = red` and `C = blue` always violates constraints, the solver can learn that this combination is forbidden. Later, if another branch recreates that exact combination, the solver prunes it early.

Learning leverages information from prior failures. On the downside, memory storing nogoods or clauses can grow, so solvers need strategies to manage and prune learned information.

## 9. Conflict learning and CDCL in SAT

Modern SAT solvers commonly use Conflict-Driven Clause Learning (CDCL). When a Boolean assignment leads to a contradiction, the solver analyzes the implication graph to derive a new clause preventing the conflicting combination of decisions.

A general CDCL cycle:

1. Pick a Boolean variable and decide a value.
2. Unit propagation deduces forced literals.
3. If a clause is violated, analyze the conflict cause.
4. Learn a new clause to prevent repeating the conflict.
5. Backjump to the appropriate decision level.
6. Continue search.

A learned clause is a logical consequence of the original model, so adding it does not alter the solution set. It simply helps the solver reason faster.

Constraint Programming (CP) can use similar nogood learning or conflict explanation mechanisms, though implementation and support vary across solvers. Do not assume every CP solver uses CDCL identically to a SAT solver.

## 10. Restarts and randomization

A search branch can grow very long without finding a solution. Restarts allow the solver to abandon the current search tree and start a fresh run with a different decision order or refreshed search state.

Restarts are especially effective combined with conflict learning: the solver can retain learned clauses/nogoods across restarts, so each restart still benefits from knowledge gained in earlier failures.

Some restart policies use increasing conflict thresholds; others use fixed schedules or adapt to progress. Randomization in variable/value ordering helps avoid repeating the exact same search path.

Randomness helps explore diverse regions of the solution space, but makes performance results harder to reproduce. When benchmarking or debugging, record the seed, solver version, configuration, and execution limits if supported by the solver.

## 11. Symmetry breaking: eliminating equivalent solutions

Many problems have solutions that differ only by renaming resources or permuting objects while remaining identical in business meaning. If the solver explores all of them, it can waste substantial time on symmetric branches.

For example, if three servers are completely identical, swapping labels of server 1 and server 2 yields a different assignment representation with no difference in meaning. A symmetry-breaking constraint can require the load on server 1 to be no smaller than the load on server 2 under a canonical order.

Symmetry breaking reduces equivalent solutions, but must be designed carefully. Added constraints must preserve at least one representative for every equivalence class of solutions. Imposing an unsuitable ordering can eliminate valid solutions.

Do not add a symmetry-breaking constraint just because two variables look similar. Prove that the permutation truly preserves all constraints and the objective function.

## 12. Decomposition: splitting a problem into weakly coupled parts

A CSP can be represented by a constraint graph: each node is a variable, and each edge or hyperedge represents a constraint among variables. If the graph separates into independent connected components, each component can be solved separately and the solutions combined.

For instance, two groups of meeting schedules sharing no staff, rooms, or resources can be solved separately if no constraint links them.

For graphs that do not separate completely, solvers can use separators or tree decomposition to split into regions with small interfaces. Complexity often relates strongly to the treewidth of the constraint graph; low-treewidth structures can be solved far more efficiently than dense models with the same variable count.

Decomposition is valid only if parts are truly independent or interfaces are fully modeled. Omitting a cross-region constraint can produce locally valid solutions that are globally wrong.

## 13. Optimization: Branch and Bound

If only one feasible solution is needed, the solver stops upon finding the first solution. If minimizing or maximizing an objective function, it must also determine whether any solution is better than the current best.

Branch and Bound maintains:

- **Incumbent:** the best feasible solution found so far and its objective value.
- **Bound:** the best value an incomplete branch can possibly achieve.
- **Pruning:** discarding a branch if its bound cannot beat the incumbent.

Cost-minimization example:

```text
Current incumbent: cost = 120

Branch A: lower bound = 95  -> must continue searching
Branch B: lower bound = 130 -> prune, cannot beat 120
Branch C: lower bound = 110 -> must continue searching
```

When every remaining branch has a bound no better than the incumbent, the solver can prove the current solution is optimal. If stopped by timeout before proof, the incumbent remains feasible but is not confirmed optimal.

### Bound quality strongly impacts performance

The tighter the bound, the more branches the solver can prune. A simple relaxation may be cheap yet produce a weak bound; a stronger relaxation may cost more to compute yet dramatically cut search effort.

For maximization, the solver generally needs an upper bound for each branch; for minimization, a lower bound. Keep inequality directions accurate when pruning. An erroneous bound can prune away the optimal solution.

## 14. Local search and incomplete heuristics

Not every solver uses complete backtracking. Local search starts from a candidate configuration and iteratively modifies parts of it to reduce violations or improve the objective function.

Min-conflicts example:

1. Generate an initial assignment for all variables.
2. Pick a variable participating in a violated constraint.
3. Pick a value minimizing the number of violated constraints.
4. Repeat until a solution is found or a limit is reached.

Local search can be very effective for large problems, many near-valid configurations, or goals needing a good solution fast. However, it usually cannot prove a problem infeasible. If no solution is found within the limit, the outcome is merely not found, not infeasible.

Some systems combine local search to find a strong incumbent, then use branch and bound or a complete solver to prove optimality. This combines fast solution discovery with proof capability.

## 15. MiniZinc example: choosing a strategy for N-Queens

The N-Queens problem requires placing `N` queens on an `N × N` chessboard so that no two queens share the same row, column, or diagonal. A variable `q[i]` can represent the column of the queen in row `i`.

```minizinc
int: n = 8;
array[1..n] of var 1..n: q;

constraint all_different(q);
constraint forall(i, j in 1..n where i < j) (
    abs(q[i] - q[j]) != j - i
);

solve :: int_search(q, first_fail, indomain_min, complete)
    satisfy;

output [show(q[i]) ++ if i < n then " " else "\n" endif | i in 1..n];
```

In this example:

- `all_different(q)` prevents two queens from sharing a column.
- Diagonal constraints prevent any two queens from having equal column difference and row difference.
- `first_fail` picks the variable with the smallest remaining domain.
- `indomain_min` tries smaller values first.
- `complete` requests a complete search strategy within the context of solvers supporting that annotation.

MiniZinc search annotations may be interpreted or supported differently across solvers. The model and strategy should be verified against the target solver. Changing `first_fail` or value order can change solve time and the order in which solutions are discovered, but with complete search and no early-stop limits, the model's valid solution set does not change.

## 16. Choosing a strategy by goal

A good strategy depends on whether you need one solution, proof of infeasibility, or optimization. The table below is a starting guide:

| Problem characteristics | Strategy to try | Reason |
| --- | --- | --- |
| Small domains, tight constraints | MRV + strong propagation | Detect empty domains early |
| Variables affecting many others | Degree tie-breaker | Decision impacts broader scope |
| Certain constraints frequently conflict | dom/wdeg or conflict learning | Focus on hard parts |
| Only need one feasible solution | LCV or domain-informed value heuristic | Increase odds of finding a solution early |
| Need optimality proof | Branch and bound with tight bounds | Prune branches unable to beat incumbent |
| Many symmetric solutions | Symmetry breaking | Avoid exploring equivalent solutions |
| Model splits into independent regions | Decomposition | Shrink subproblem sizes |
| Large problem, need good solution fast | Local search or heuristics | Find good configurations without full tree traversal |
| Data with large integer structure | Domain splitting | Split domains instead of trying single values |

This is not a rigid formula. Benchmark several configurations on representative datasets, record seeds and limits, and compare both solution quality and proof time.

## 17. Result statuses and the meaning of search limits

A solver can terminate with different statuses. Do not collapse all of them into "success" or "failure".

| Status | Meaning |
| --- | --- |
| `SAT` / `FEASIBLE` | Found at least one solution satisfying constraints |
| `UNSAT` / `INFEASIBLE` | Proved no solution exists in the model |
| `OPTIMAL` | Found a solution and proved optimal objective value |
| `UNKNOWN` | Could not determine whether a solution exists within execution limits |
| `FEASIBLE, NOT PROVEN OPTIMAL` | Has a feasible solution but has not proved optimality |
| `TIMEOUT` / `INTERRUPTED` | Process stopped by limit or external request; check whether solver has an incumbent |

If the solver times out after finding a solution, that solution can be returned with a non-optimal status. If it times out before finding a solution, infeasibility cannot be concluded. In real applications, store runtime, explored node count, conflict count, incumbent, best bound, and optimality gap if provided by the solver.

## 18. Optimize the model before changing heuristics

Search heuristics matter, but good modeling usually makes a bigger difference than tweaking a minor parameter.

Ways to improve:

1. Use the tightest valid variable domains instead of declaring overly wide domains.
2. Add valid implied constraints so propagation detects contradictions early.
3. Use appropriate global constraints instead of many disconnected expressions if the solver has good propagators.
4. Filter invalid input data before invoking the solver.
5. Identify symmetric structures and add proven symmetry breaking.
6. Partition the model into independent parts or use separators where possible.
7. Supply an initial objective bound or initial feasible solution when the solver API supports it.
8. Avoid creating redundant variables and constraints that bloat the model without strengthening inference.

Do not add a constraint merely because it seems to speed up the solver. Every added constraint must be a consequence of business requirements or a permitted condition; otherwise, it may eliminate valid solutions.

## 19. Measuring and reading search traces

When a solver is slow, inspect metrics instead of randomly changing heuristics. Useful metrics include:

- Number of variables and constraints after preprocessing.
- Average domain size and number of narrowed domains.
- Branch count, search node count, and maximum depth.
- Conflict count, backtrack count, and learned nogoods/clauses.
- Propagation time versus branching time.
- Time to first solution and incumbent quality.
- Best bound, optimality gap, and stopping reason.
- Memory, restart count, and per-strategy effectiveness.

Diagnostic examples:

- Many nodes but few conflicts may indicate weak propagation or missing implied constraints.
- Many repeated conflicts on the same group of variables may suggest conflict learning or weighted-degree heuristics.
- Fast first solution but slow optimality proof may indicate a weak bound.
- Propagation dominating runtime may indicate an overly expensive propagator or a global constraint mismatched to the data structure.
- Large numbers of symmetric solutions may suggest symmetry breaking.

## 20. Independent testing of solutions and strategies

Never trust that a solver returning a configuration means it is correct. Build an independent validator to check every constraint on the returned solution.

A sound testing workflow includes:

1. Check input schemas and value domains.
2. Run the solver with the recorded strategy configuration.
3. If a solution exists, independently verify all constraints and the objective function.
4. On small problems, compare with brute force or another solver to verify the solution set.
5. Test known infeasible cases and multi-solution cases.
6. Run with different seeds or heuristics to uncover unintended dependencies.
7. Test timeouts, task cancellation, and incumbent states.
8. Ensure invoking the solver never writes or mutates business resources before the solution is accepted.

Search strategies can alter solution discovery order and completion time. For a complete solver running to completion without pruning limits, changing heuristics must not alter the model's solution set. If results differ, check randomness, stopping limits, model bugs, or solver bugs.

## 21. Separating solution finding from business actions

The solver should return a solution or solve status. Applying the solution to a real system requires separate validation and execution steps.

For example, a solver finding a shift schedule:

1. Receives employee lists, shifts, skills, and hour limits.
2. Builds variables and constraints.
3. Finds a feasible or optimal schedule.
4. A validator checks the schedule against current business data.
5. The application displays the schedule for authorized confirmation if required by workflow.
6. Only after acceptance is the schedule written to the system and notifications sent.

Do not send emails or write schedules to the database inside a search callback or whenever the solver finds a temporary solution. The solver may find multiple solutions, backtrack, or replace the incumbent during optimization. Side effects belong behind the boundary of an accepted solution, with transactions, idempotency, and proper retry handling.

## 22. Workflow for choosing and tuning a strategy

You can follow this sequence:

1. **Clarify the goal:** need one solution, all solutions, infeasibility proof, or optimization?
2. **Characterize the model:** variable count, domain sizes, constraint density, global constraints, symmetries, and graph structure.
3. **Establish a baseline:** use complete backtracking with suitable propagation.
4. **Test variable ordering:** MRV/first-fail, degree, dom/wdeg, or impact.
5. **Test value ordering:** LCV, min/max, or objective-informed heuristics.
6. **Enable learning/restarts if supported:** compare conflict counts and time to solution.
7. **Consider symmetry/decomposition:** add only when proven to preserve solutions.
8. **For optimization:** improve incumbent and bound; monitor gap.
9. **Controlled benchmarking:** fix datasets, seeds, versions, resources, and time limits.
10. **Independent verification:** check solutions and termination statuses before using results.

## Conclusion

Solvers find solutions by combining branching, propagation, and backtracking. Backtracking provides the complete search foundation; MRV, degree, dom/wdeg, and LCV determine exploration order; forward checking and arc consistency eliminate unusable values; backjumping and nogood learning exploit conflict information; restarts, symmetry breaking, and decomposition avoid wasted search regions.

For optimization problems, branch and bound uses the incumbent and bounds to prune branches unable to improve results. Local search can find good solutions quickly but typically cannot prove infeasibility or optimality. The right strategy depends on model structure and goals, so measure performance, record termination statuses, and independently validate solutions before applying them to a real system.
