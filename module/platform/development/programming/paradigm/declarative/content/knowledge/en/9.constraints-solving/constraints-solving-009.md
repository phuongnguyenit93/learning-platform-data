# Unsatisfiable, timeout, and unknown results

A constraint solver receives a model consisting of variables, domains, and conditions that must be satisfied. Its job is to find an assignment satisfying all conditions, prove no such assignment exists, or report that it cannot conclude yet. These three outcomes differ fundamentally:

- **Unsatisfiable (UNSAT):** the solver determined that no assignment satisfies the model within the considered semantics.
- **Satisfiable (SAT/FEASIBLE):** the solver found at least one assignment satisfying the constraints.
- **Unknown (UNKNOWN):** the solver has neither found a solution nor proved infeasibility; current results are insufficient to conclude.

Running out of time, running out of memory, or being stopped typically leads to an unknown status if no definite conclusion has been reached. A run that fails to find a solution before being stopped does not prove the problem has no solution. Conversely, if the solver proved UNSAT before timing out, the infeasibility conclusion remains valid.

For optimization problems, we must also distinguish **finding a feasible solution** from **proving an optimal solution**. A plan satisfying all constraints may have been found while the solver has not yet proved that no better plan exists.

This is a vital part of declarative programming. The model describes conditions and objectives; the engine searches, propagates constraints, and proves outcomes. Applications must read the solver's returned status properly so they do not turn "unknown" into "impossible" or treat a non-optimal plan as optimal.

## 1. Starting from the model: variables, domains, and constraints

A Constraint Satisfaction Problem (CSP) is usually described by three components:

1. **Variables:** the quantities to be determined.
2. **Domains:** the set of values each variable is allowed to take.
3. **Constraints:** conditions relating variables and restricting valid assignments.

For example, scheduling two tasks A and B:

- A starts at time a, B starts at time b.
- Each task has duration 3 and 2 units respectively.
- B may only start after A finishes.
- Both tasks must finish before time 8.

This can be described as:

~~~text
Variables:
    a: start time of A
    b: start time of B

Domains:
    a in 0..8
    b in 0..8

Constraints:
    a + 3 <= b
    b + 2 <= 8
~~~

A valid assignment is a = 0, b = 3. The solver can find this plan without the author specifying every step of trying values.

If we add the condition a >= 7, the model becomes contradictory: A must start at 7 or later, yet B must start after A and still finish by 8. No assignment satisfies all conditions. If the solver proves this, the result is UNSAT.

If the solver hits a time limit before finishing search, it may only return UNKNOWN. At that point, the model could still have a solution or be infeasible; there is insufficient evidence to choose either.

## 2. Three basic result types

| Status | What the solver knows | What can be concluded |
|---|---|---|
| SAT / FEASIBLE | Found at least one satisfying assignment | The problem is feasible; the returned solution must be verified per contract |
| UNSAT / INFEASIBLE | Proved no assignment exists in the model | The problem is infeasible under the declared domains and semantics |
| UNKNOWN / INDETERMINATE | Neither found a solution nor proved infeasibility | Cannot conclude feasibility or infeasibility yet |

Exact status names vary across SMT solvers, SAT solvers, CP solvers, and optimization tools. Read the API documentation instead of assuming every solver uses the same enum or conventions.

### SAT: at least one solution exists

For a satisfaction problem, a solution is a concrete assignment to all required variables such that every constraint holds.

~~~text
Variables:
    x in 0..10
    y in 0..10

Constraints:
    x + y = 10
    x >= 3
    y >= 2
~~~

The assignment x = 3, y = 7 is a solution. Another solution could be x = 4, y = 6. When the goal is simply determining whether the problem is feasible, finding one solution suffices to conclude SAT.

SAT does not mean the solution is unique. If multiple assignments satisfy the constraints, the solver may return any one of them depending on search strategy, heuristics, variable ordering, seed, or configuration.

### UNSAT: proved no solution exists

Consider the model:

~~~text
Variables:
    x is an integer

Constraints:
    x >= 8
    x <= 5
~~~

No integer satisfies both conditions simultaneously. This is a direct contradiction, so the solver can prove UNSAT very quickly.

In large models, contradictions may not be obvious immediately. The solver must propagate constraints, branch, reason, or construct a proof eliminating every possibility. Only once the proof process completes can UNSAT be concluded.

UNSAT is always tied to a **specific model**: variable domains, constraints, assumptions, data version, and solver-supported theories. It does not prove a real-world business requirement is impossible if the model was built inaccurately or omitted a valid option.

### UNKNOWN: insufficient basis to conclude

UNKNOWN can occur when:

- Time runs out before finding a solution or proving infeasibility.
- Memory runs out or a resource limit is reached.
- The solver is cancelled by the application or operator.
- The tool encounters unsupported semantics or something undecidable within current limits.
- The search procedure is incomplete or uses heuristics without proof guarantees.
- A solver call is capped by step count, branch count, or API-specific limits.

UNKNOWN does not mean "no solution exists". It merely states this run did not yield a conclusion. Applications must preserve that status separately rather than mapping it to false, UNSAT, or INFEASIBLE.

## 3. Why might a solver not have found an answer yet?

Constraint solvers typically combine two families of techniques: **constraint propagation** to narrow domains and **search** to explore remaining assignments.

### Constraint propagation

Propagation deduces new bounds from existing constraints. For example:

~~~text
x in 0..10
y in 0..10
x + y = 10
x >= 7
~~~

From x >= 7 and x + y = 10, the solver deduces y <= 3. The domain of y narrows from 0..10 down to 0..3 without testing every value.

If domains become empty, the solver detects a contradiction. In the example above, adding y >= 5 lets propagation deduce y is both <= 3 and >= 5; the valid domain is empty and the model is infeasible.

### Search and branching

When propagation is not enough to determine a solution or contradiction, the solver picks a variable, splits its domain into cases, and continues searching. A strategy might try:

~~~text
x = 0
or
x != 0
~~~

After each branch, the solver continues propagation. If a branch contradicts, it backtracks and tries another branch. Some solvers use conflict learning to remember combinations of conditions causing contradictions, helping avoid repeating similar branches.

Search can be very expensive. Combinations grow rapidly with many variables, large domains, and intricately interacting constraints. A solver can find a first solution quickly yet take very long to prove no other solution exists.

### Why do finding a solution and proving infeasibility differ in difficulty?

To prove SAT, sometimes a single valid assignment is enough. To prove UNSAT, the solver typically must rule out the entire search space or produce a valid proof of contradiction.

Consequently, the same model can exhibit behavior such as:

- Finding one solution in a few seconds.
- Requiring many minutes or longer to prove that solution is unique or enumerate all solutions.
- Or requiring substantial time to prove no solution exists.

Do not judge problem difficulty solely by the time taken to find the first solution.

## 4. Timeout is an operational status, not a mathematical conclusion

Timeouts are often necessary to protect services from overly hard problems or anomalous inputs. However, a timeout only caps runtime; it does not alter the true feasibility of the model.

For instance, a solver runs for 5 seconds without finding a solution. At least three possibilities exist:

1. The model is infeasible, but the solver has not finished proving it.
2. The model has a solution, but the solver has not explored it yet.
3. The model has a solution and the solver was close to finding it, yet was stopped before finishing verification or returning output.

In all three cases, if the solver has not proved anything yet, the outcome must be handled as UNKNOWN or the API's corresponding timeout status.

### Distinguishing stopping reasons

| Reason | Meaning | Appropriate action |
|---|---|---|
| Time limit | Hit time limit | Record UNKNOWN/TIMEOUT; consider raising budget or improving model |
| Memory limit | Insufficient memory left | Shrink model size, switch strategy, or allocate adequate resources |
| User cancellation | External stop request received | Record CANCELLED status; never infer UNSAT |
| Node/branch limit | Reached search limit | Inconclusive unless a proof completed |
| Solver error | Tool failed to complete per contract | Classify error separately, save logs, and inspect version/configuration |
| Proof completed | Completed SAT or UNSAT proof | Publish the corresponding conclusion |

Some APIs express timeout as UNKNOWN with a reason; others provide distinct TIMEOUT or INTERRUPTED statuses. Keep both the primary status and reason metadata if provided by the tool.

### Timeout after already finding a solution

For problems needing only one solution, if the solver already returned a valid solution before timing out, the application can use that solution after validation. However, distinguish the moment the solver confirmed the solution from the moment the application received the result.

For optimization problems, a feasible solution found before timeout is merely an incumbent (best currently known solution). The solver may not have proved it optimal. The status should reflect:

- Whether a feasible solution exists.
- The objective value of the best currently known solution.
- Proven lower or upper bound, if provided by the solver.
- Whether optimality was proved.

Do not discard a feasible solution simply because the solver failed to prove optimality, but never present it as confirmed optimal.

## 5. Optimization problems: feasible differs from optimal

An optimization problem seeks a solution satisfying constraints while minimizing or maximizing an objective function.

Scheduling example:

~~~text
Variables:
    startA, startB are start times of two tasks

Constraints:
    startA >= 0
    startB >= 0
    startA + durationA <= startB
    startB + durationB <= deadline

Objective:
    minimize startB + durationB
~~~

A schedule satisfying the constraints is feasible. The schedule with the earliest completion time among all feasible schedules is optimal.

Suppose the solver finds a schedule finishing at time 12. Later it proves no completion is possible before time 10. Then:

- Incumbent = 12.
- Best bound = 10.
- Optimality is not proved because a gap remains between the current solution and the bound.

If the solver later finds a schedule finishing at time 10 and proves the best bound is also 10, it has proved optimality.

### Optimality gap

In numerical optimization, solvers typically maintain the best feasible solution and a bound on the optimal solution. The distance between the two values is the optimality gap. Calculation and reporting depend on min/max formulation and the solver.

For a minimization problem:

- The incumbent is a feasible objective value, e.g., 120.
- The lower bound is the proven lower bound, e.g., 100.
- The absolute gap is 20; the solver cannot claim 120 is optimal yet.

If a time limit stops execution here, the result can be feasible but not proven optimal. This is neither UNSAT nor "no solution exists".

### Infeasibility in optimization problems

If the solver proves no assignment satisfies the constraints, the optimization problem also has an empty feasible region. There is no optimal value to return.

If the solver fails to find a solution before timing out, we cannot yet distinguish:

- The model is genuinely infeasible.
- The model has a solution not yet found.

Therefore, never report "cannot schedule" just because the solver did not find a schedule within the time budget.

## 6. SMT examples: SAT, UNSAT, and UNKNOWN

An SMT solver checks satisfiability of formulas over one or more theories, such as integers, reals, arrays, bit-vectors, or uninterpreted functions.

A simple UNSAT example:

~~~lisp
(declare-const x Int)
(assert (>= x 8))
(assert (<= x 5))
(check-sat)
~~~

No integer is both greater than or equal to 8 and less than or equal to 5. The solver can return unsat.

A SAT example:

~~~lisp
(declare-const x Int)
(assert (>= x 3))
(assert (<= x 5))
(check-sat)
~~~

The solver can return sat and provide a model, such as x = 3. A model is an interpretation of constants/variables making all assertions true.

For more complex formulas, the solver may return unknown if the theory or problem structure exceeds what the active configuration can decide, or due to resource limits. UNKNOWN is an intentional solver answer: the tool asserts neither SAT nor UNSAT.

In SMT-LIB, you can query reason-unknown after receiving unknown if supported by the solver. During integration, store both the reason and status rather than logging only a generic "failed" message.

## 7. Investigating UNSAT: where is the contradiction?

When the solver returns UNSAT, the next step is usually finding which subset of conditions makes the model infeasible. This is especially important in business models with hundreds or thousands of constraints.

### Unsatisfiable core

Some SMT/SAT solvers can return an unsatisfiable core: a subset of assertions sufficient to prove the model infeasible. The core narrows the investigation scope.

For example:

~~~text
Constraint A: age >= 18
Constraint B: age <= 15
Constraint C: country = "VN"
Constraint D: status = "ACTIVE"
~~~

If the core contains only A and B, the contradiction clearly lies in the age conditions. C and D are unnecessary to prove the contradiction in this case.

An unsat core is not necessarily minimal (minimum unsatisfiable subset). It only needs to be sufficient to prove contradiction per the API contract. Some tools offer functions to find minimal cores or support assumptions, though at higher cost.

### Conflict explanation in CSP

In constraint programming, a solver can record the causes leading a branch to fail. Conflict learning uses this information to avoid repeating combinations of choices known to be impossible.

At the application level, technical constraints can map to business codes, such as:

- RESOURCE_CAPACITY: total demand exceeds resources.
- DEADLINE: minimum duration exceeds deadline.
- MUTUAL_EXCLUSION: two tasks cannot run concurrently.
- ELIGIBILITY: subject fails participation criteria.

This lets user-facing messages explain conflicting condition groups without exposing internal solver details.

## 8. Checking SAT: is the returned solution truly valid?

When a solver returns SAT or FEASIBLE, do not blindly trust a result object without verifying against the application contract.

A useful verification workflow:

1. Confirm solver status is SAT/FEASIBLE.
2. Read the complete assignment for required variables.
3. Check the domain of each value.
4. Re-evaluate key constraints with an independent validator if possible.
5. Check business invariants not encoded in the solver.
6. Store model version, data, and configuration for reproducibility.

For example, a scheduling solver might return:

~~~text
startA = 2
startB = 5
durationA = 3
durationB = 2
deadline = 8
~~~

An independent validator checks:

- startA >= 0.
- startA + durationA <= startB.
- startB + durationB <= deadline.

If all conditions hold, the plan is feasible under the checked constraints. The validator can also catch unit-conversion bugs, rounding errors, or mapping errors between solver and business models.

## 9. Distinguishing genuine infeasibility from mismodeling

UNSAT is a precise conclusion about the model given to the solver. However, the model might not accurately reflect real requirements.

Common causes:

- Overly narrow variable domains, inadvertently excluding valid plans.
- Wrong units, such as minutes vs. hours.
- Boundary constraints using `<` instead of `<=`.
- Omitting a valid state or resource type.
- Encoding a business relation backward.
- Input data containing default or stale values.
- Two business rules genuinely conflicting.

For example, the business allows a task to finish right at the deadline, yet the model writes:

~~~text
finishTime < deadline
~~~

instead of:

~~~text
finishTime <= deadline
~~~

A schedule ending right at the deadline is excluded from the model. If that is the only plan, returning UNSAT is right for the model, yet the modeling misrepresents the business rule.

Upon receiving UNSAT, review data and constraints before concluding a business requirement is impossible. Unsat cores or conflict explanations help locate errors faster.

## 10. Handling UNKNOWN and timeout in applications

Applications should design result types with explicit statuses instead of returning just a boolean.

Illustrative result types:

~~~java
enum SolveStatus {
    SAT,
    UNSAT,
    UNKNOWN,
    TIMEOUT,
    CANCELLED,
    ERROR
}

record SolveResult<T>(
    SolveStatus status,
    T solution,
    String reason
) {}
~~~

This is an illustrative design; actual statuses must match the solver and API in use. For optimization problems, results should also include incumbent, objective value, best bound, optimality gap, and a flag indicating whether optimality was proved.

### Policy per status

| Result | How the application should respond |
|---|---|
| SAT | Validate and return feasible solution |
| UNSAT | Report no plan exists in the model; provide reasons or constraint groups if available |
| UNKNOWN | Clearly state inconclusive; may try another configuration or request additional info |
| TIMEOUT | Record stop time, retain feasible solution if any, and report conclusion unproven |
| CANCELLED | Record cancellation request; do not convert into UNSAT |
| ERROR | Classify solver/system error, save logs, and do not interpret as mathematical result |

Do not auto-retry infinitely. Retries require budgets, concurrency limits, and backoff policies. A problem that repeatedly times out may need remodeling, adding heuristics, partitioning, or changing search strategy instead of just increasing timeouts.

### What to log for diagnostics?

- Problem ID or request ID.
- Model hash or version.
- Input data version and snapshot timestamp.
- Solver, version, configuration, seed, and worker count.
- Time limit, memory limit, and search limits.
- Termination status and reason code.
- Runtime, search node count, conflict count, or solver-provided metrics.
- Best feasible solution and bound if available.

This information helps distinguish hard problems, conflicting models, bad data, and operational errors.

## 11. Improving models when solvers frequently return UNKNOWN

If many problems frequently time out or return UNKNOWN, inspect both the model and how it is run.

### Justified domain narrowing

Overly wide domains enlarge the search space. Add bounds grounded in confirmed business rules, but never cut domains just to speed up the solver if doing so excludes valid solutions.

### Stronger constraint encodings

A better representation helps propagation detect contradictions early. For example, instead of encoding a complex condition with many fragmented expressions, use suitable global constraints like all-different, cumulative, or scheduling constraints if supported by the solver.

### Variable and value ordering

Heuristics such as Minimum Remaining Values, choosing variables involved in many constraints, or trying values likely to yield solutions early can improve performance. These guide search without changing the solution set when applied properly.

### Using initial solutions or warm starts

For optimization problems, a good initial feasible solution gives an early incumbent. The solver still must prove optimality if the application requires global optimality.

### Partitioning the problem

If parts can be solved independently or hierarchically, solve in stages. However, partitioning must preserve interactions between constraints; dropping linking constraints can yield partial solutions that fail to combine into a global solution.

### Tuning budgets by criticality

Not every request needs the same time limit. Use short budgets for quick checks, longer budgets for critical scheduling, or background runs to refine solutions. The API contract must specify when feasible solutions are returned, when optimality proof is awaited, and when UNKNOWN is returned.

## 12. Testing solver statuses

Tests should not cover only a single SAT case. Build a representative test suite:

| Test case | Goal |
|---|---|
| Clearly satisfiable model | Verify solver returns SAT/FEASIBLE and valid solution |
| Directly contradictory model | Verify UNSAT |
| Hard model with low timeout | Verify timeout is not mapped to UNSAT |
| Optimization model with incumbent | Verify distinction between feasible and optimal |
| Multi-solution problem | Do not assume returned solution is unique |
| Empty domain or boundary data | Catch errors in domain creation and boundary constraints |
| Cancellation request | Verify CANCELLED is handled separately |
| Solver error | Verify ERROR is not interpreted as a mathematical outcome |

In addition:

- Test the independent validator against returned solutions.
- Check consistency when varying seeds or worker counts.
- Re-run with new solver versions to catch performance or status regressions.
- For UNSAT, inspect unsat cores or proof artifacts if supported by the tool.
- For optimization, confirm objective value, bound, and gap are interpreted correctly.

A timeout test should not depend on exact CI machine timing. Instead, use controlled limits or mock the integration layer to verify the application handles TIMEOUT/UNKNOWN statuses properly; some real integration tests are still needed to measure actual solver behavior.

## 13. Pre-publication result checklist

Before returning results to users or calling systems, verify:

1. Did the solver return SAT, UNSAT, UNKNOWN, TIMEOUT, or a solver-specific status?
2. Was a feasible solution returned?
3. Was the solution verified against domains and constraints?
4. If UNSAT, which exact model and data version does the conclusion apply to?
5. If UNKNOWN, was the cause timeout, resource limit, cancellation, or theory limit?
6. If optimizing, was optimality proved or is there only an incumbent?
7. Are bound and optimality gap available to report?
8. Can an unsat core or understandable business reason be provided?
9. Does the application keep UNKNOWN separate from false/UNSAT?
10. Do logs capture enough info to reproduce and investigate?

## Conclusion

UNSAT is a proven conclusion about the model; TIMEOUT and UNKNOWN merely indicate the solver did not reach a conclusion in that run. SAT means at least one valid assignment was found, yet in optimization problems a feasible solution is not necessarily optimal. Separate mathematical status from operational causes, verify solutions, retain evidence, and design APIs to keep unknown cases distinct. Only then can a declarative system honestly report what has been proved, what has been found, and what remains undetermined.
