# When is constraint modeling better than writing your own brute-force algorithm?

When a problem has many choices combining together, the first instinct is often writing loops to test each option and discard invalid ones. This approach is easy to understand for small spaces. However, as variables, domains, and interacting conditions grow, the number of options can explode rapidly. Brute-force code also tends to turn into nested loops that are hard to modify whenever the business adds or changes a rule.

Constraint modeling fits when a problem can be described by **variables, value domains, mandatory conditions, and optimization objectives**. The solver receives the model and uses techniques such as constraint propagation, guided search, branching, backtracking, and pruning to find a solution. The author focuses on describing what makes a plan valid; the solver handles most of the search strategy.

That does not mean a solver is always faster or avoids trial and error. Many solvers still use search and backtracking internally, yet pair them with constraint propagation, heuristics, conflict learning, and specialized algorithms. The decision should rely on problem shape, rule complexity, optimization needs, explainability, and operational cost.

## 1. Why does trying every possibility quickly become difficult?

### The search space grows exponentially

Suppose there are n tasks and each task is assigned to one of m employees. Before considering constraints, the number of assignments is:

\[
m^n
\]

With 8 tasks and 4 employees, there are \(4^8 = 65,536\) assignments. With 20 tasks and 8 employees, the count is \(8^{20}\), far too large to enumerate directly in a typical application.

A scheduling problem may also choose start times, execution machines, shifts, routes, or task ordering. When each task has multiple independent choices, the product of choices grows rapidly. Adding a few seemingly small variables to a model can increase the search space by orders of magnitude.

### Nested loops mix model and algorithm

Example of assigning three tasks to three employees:

~~~java
for (int a = 0; a < employees.size(); a++) {
    for (int b = 0; b < employees.size(); b++) {
        for (int c = 0; c < employees.size(); c++) {
            if (a == b || b == c || a == c) {
                continue;
            }
            // Check skills, overlapping schedules, workload, and cost...
        }
    }
}
~~~

The code hardwires task count into loop nesting. Changing from three tasks to twenty tasks forces changing the algorithm structure. Adding rules like "employee A only works morning shifts", "each person works at most three shifts", or "these two tasks cannot go to the same person" scatters conditions across different places in the code.

In particular, interdependent conditions make it hard to know when a branch can be pruned early. A program that tests every combination and checks validity only after building a full plan can waste most of its work.

### Finding one solution differs from finding an optimal solution

If only a valid schedule is needed, we can stop as soon as one is found. However, if we need the lowest-cost, lowest-overtime, or fairest schedule, the algorithm must compare many plans and prove no better plan exists (or report bounds if unproven).

A brute-force loop can score every plan, but large plan counts make this infeasible. Constraint optimization lets us describe both validity conditions and an objective function so the solver searches, uses bounds, and prunes branches unable to improve upon the current best solution.

## 2. What is a problem suited to constraint modeling?

A Constraint Satisfaction Problem (CSP) is usually represented by a triple:

\[
CSP = (X, D, C)
\]

Where:

- **Variables X:** unknown decisions, such as who gets a task, a start time, or a region's color.
- **Domains D:** valid values each variable can take.
- **Constraints C:** conditions that assigned values must satisfy.

A solution is an assignment of values to variables such that all mandatory constraints hold. When the problem also requires optimization, we add an objective function and usually call it a Constraint Optimization Problem (COP).

### Example: shift assignment

Suppose employees must be assigned to four shifts. Each shift needs exactly one person. There are three employees with different skills and shift limits. Two shifts may overlap in time, and an employee cannot take two overlapping shifts.

We can model this as:

- Variable **worker[s]**: employee assigned to shift **s**.
- Domain **worker[s]**: employees eligible for that shift.
- Skill constraint: the assigned person must have the required skill.
- Load constraint: each employee does not exceed maximum shifts.
- Overlap constraint: one person cannot take two intersecting shifts.
- Soft objective: reduce cost, overtime hours, or shift-count imbalance across staff.

There is no need to write a separate loop per shift. The model describes relationships between decisions; the solver finds an assignment satisfying all conditions.

### Hard constraints and soft objectives

Keep two groups distinct:

- **Hard constraints:** mandatory to satisfy. For example, an employee cannot be in two locations at once.
- **Soft constraints:** desirable to satisfy when possible, usually expressed as penalties or optimization objectives. For example, preferring shifts near home, minimizing shift changes, or balancing working hours.

Do not place a mandatory requirement into the objective function with a small weight and let the solver violate it. If a condition is absolute, model it as a hard constraint. Only tradeable conditions belong in soft objectives.

## 3. What does a solver do instead of manually testing every combination?

A solver does not read the author's mind. It needs an accurate model, then applies general techniques to narrow and explore the solution space.

### Constraint propagation

When a variable is assigned or its domain shrinks, the solver can deduce values that are no longer feasible for related variables and remove them from their domains. This propagates across constraints.

For example, three tasks A, B, C must go to three distinct employees. Once A is assigned to employee 1, the **all_different(A, B, C)** constraint removes employee 1 from the domains of B and C. If B now has only employee 2 left, the solver further removes employee 2 from C's domain. Such deductions can detect contradictions before trying every combination.

### Forward checking and consistency

In CSP search, forward checking tests the impact of an assignment on unassigned variables. If any remaining variable has no valid values left, the current branch is discarded immediately.

Stronger techniques like arc consistency check whether every value in a variable's domain has at least one supporting value in a related variable's domain. If not, that value is removed. Some solvers also support global constraints with specialized propagators.

Propagation does not necessarily find a solution immediately. It reduces domains and detects hopeless branches before or during search.

### Branching and backtracking

When propagation is not enough to determine all variables, the solver picks a variable, tries a value or branch, and continues propagation. If a contradiction occurs, the solver backtracks and tries another option.

A key difference from simple brute-force loops is that the solver can prune an entire region of the search space using constraints, apply heuristics to pick variables/values, and record conflicts to avoid repeating similar branches.

### Variable and value selection heuristics

Common heuristics include:

- **Minimum Remaining Values (MRV):** pick the variable with the fewest remaining valid values, often catching contradictions early.
- **Degree heuristic:** prioritize variables involved in many constraints with unassigned variables.
- **Least Constraining Value (LCV):** try values that eliminate the fewest choices from other variables.
- **Bound-guided branching:** in optimization, prioritize branches with potential to improve the best solution.

A solver may choose heuristics automatically, allow configuration, or combine several methods. The right choice depends on problem structure and data; no single heuristic wins in every case.

### Conflict learning and pruning

Some SAT/CP-SAT solvers analyze conflict causes, generate learned constraints, and avoid re-exploring combinations proved futile. Branch and bound uses bounds to stop a branch when it cannot beat the current best objective.

These techniques explain why dedicated solvers generally outperform simple hand-written enumeration programs. Still, effectiveness depends on modeling quality, data structures, inherent difficulty, and solver configuration.

## 4. Modeling example: shift scheduling in MiniZinc

Suppose there are three employees and four shifts. Each shift needs one person. Some employees lack skills for certain shifts. Each person has a shift limit; two shifts can overlap. We want to minimize total assignment cost.

Instead of writing four nested loops to try all employee combinations per shift, we declare decision variables and constraints:

~~~minizinc
int: N_SHIFTS = 4;
int: N_WORKERS = 3;

set of int: SHIFTS = 1..N_SHIFTS;
set of int: WORKERS = 1..N_WORKERS;

array[WORKERS] of int: max_shifts;
array[SHIFTS, WORKERS] of bool: qualified;
array[SHIFTS, SHIFTS] of bool: overlaps;
array[SHIFTS, WORKERS] of int: cost;

array[SHIFTS] of var WORKERS: worker;

constraint forall(s in SHIFTS)(
    qualified[s, worker[s]]
);

constraint forall(w in WORKERS)(
    sum(s in SHIFTS)(bool2int(worker[s] = w)) <= max_shifts[w]
);

constraint forall(w in WORKERS, s1, s2 in SHIFTS where s1 < s2)(
    overlaps[s1, s2] ->
    not (worker[s1] = w /\ worker[s2] = w)
);

var int: total_cost =
    sum(s in SHIFTS)(cost[s, worker[s]]);

solve minimize total_cost;

output [
    "Shift " ++ show(s) ++ ": worker " ++ show(worker[s]) ++ "\n"
    | s in SHIFTS
] ++ ["Total cost: " ++ show(total_cost) ++ "\n"];
~~~

An illustrative dataset can be placed in a MiniZinc data file:

~~~minizinc
max_shifts = [2, 2, 2];

qualified = array2d(SHIFTS, WORKERS, [
    true,  true,  false,
    true,  true,  true,
    false, true,  true,
    true,  false, true
]);

overlaps = array2d(SHIFTS, SHIFTS, [
    false, true,  false, false,
    true,  false, false, true,
    false, false, false, false,
    false, true,  false, false
]);

cost = array2d(SHIFTS, WORKERS, [
    3, 2, 8,
    4, 3, 2,
    9, 4, 3,
    2, 8, 4
]);
~~~

In this model:

- **worker[s]** is the decision variable: the worker assigned to shift **s**.
- Its domain is **WORKERS**.
- **qualified** restricts assignments to skilled workers.
- **max_shifts** caps workload.
- **overlaps** forbids assigning the same person to overlapping shifts.
- **total_cost** is the objective to minimize.

This illustrative model assumes one worker per shift. In real problems, add valid input checks, minimum rest rules, consecutive work limits, fairness, and other business conditions. The example shows how decisions and conditions are declared independently of the search strategy.

### What happens with hand-written brute force?

With four shifts and three workers, initial assignments number \(3^4 = 81\), small enough to scan. Yet scaling to 20 shifts and 12 workers yields \(12^{20}\) assignments. Exhaustive scanning becomes impractical.

A solver can:

1. Remove unqualified workers from shift domains right at the start.
2. Once a worker reaches their max shifts, remove them from remaining shift domains.
3. When two overlapping shifts are assigned to the same person, prune that branch immediately.
4. Use current cost and lower bounds to skip branches unable to beat the best solution.
5. Continue until finding a solution or proving no solution exists in the model.

The solver may still search many branches. Gains come from using constraints to prune early and running tuned search algorithms.

## 5. When is constraint modeling worth preferring over custom algorithms?

Constraint modeling pays off when several of the following signs appear together:

### Many tightly coupled decisions

One choice affects many others. Examples include staff scheduling, machine scheduling, vehicle routing, resource allocation, or exam room assignment. Picking one value can alter domains of many other variables.

In such cases, constraint propagation exploits relationships between decisions better than generating combinations and checking at the end.

### Frequently changing business rules

When rules change often, declarative models separate "what is valid" from "what order to try". Adding a minimum rest rule or load limit can mean adding one constraint rather than editing multiple loops and check branches.

This helps especially when policy variants differ by customer, region, or time period. Constraint groups can be toggled, parameterized, or combined via configuration.

### Need to prove infeasibility or find optimal solutions

A scheduling system does not just generate schedules; it also needs to know when input requirements cannot be met. A solver can return infeasible when it proves no solution satisfies the declared conditions.

When multiple solutions exist, the solver optimizes an objective or returns the best solution found within the time limit. This helps balance cost, fairness, delays, and resource utilization.

### Rules can be expressed as variables and relations

Constraint modeling fits best when decisions have well-defined domains and conditions expressible as mathematical or logical relations. If a workflow consists mostly of sequential steps with heavy external interactions, service API calls, and complex side-effect flows, constraint modeling may solve only one subproblem.

### Need to decouple policy from algorithms

When rule models change frequently while the solver stays stable, teams can test and review constraint groups independently. This organization lets domain experts verify policy without reading search algorithms.

## 6. When is writing your own algorithm still a better choice?

A constraint solver is not the default answer for every problem with conditions.

### Small and stable search space

If there are only dozens or hundreds of options, exhaustive enumeration can be simple, easy to verify, and plenty fast. The cost of adding a solver, data model, packaging, and operations may not be worthwhile.

For instance, picking one of 8 fixed configurations by a few simple rules may just need a clear Java function.

### Simple and efficient specialized algorithms exist

Problems with special structure may have direct algorithms superior to general models. For example, non-negative shortest paths use Dijkstra; simple scheduling problems may have provably optimal greedy algorithms; continuous linear optimization uses linear programming.

Do not force every problem into a CSP when an appropriate, provable, performant specialized algorithm already exists.

### Closed-form formulas or direct transformations exist

If a solution computes directly from a formula, use the formula rather than invoking a solver. Finding the maximum in an array or allocating proportionally by a simple formula needs no general constraint model.

### Ultra-low latency and strict execution control

General solvers can have variable runtimes depending on data and configuration. If a system requires strict sub-millisecond bounds and has stable structure, a specialized algorithm with known complexity can be easier to control.

### Modeling is harder than the algorithm

If business conditions cannot be stated as clean constraints, or involve many exception rules with side effects, forcing them into a solver can create a model harder to understand than existing code. In such cases, isolate the clearly combinatorial subproblem to model while keeping workflow orchestration in the application layer.

## 7. Comparing three approaches

| Criterion | Custom brute force | Custom backtracking/heuristics | Constraint solver |
|---|---|---|---|
| Problem description | Conditions usually mixed inside loops | Conditions and search strategy intertwined | Variables, domains, constraints, and objectives declared separately |
| Pruning | Usually checks after generating a plan | Can prune early with custom conditions | Propagation, conflict learning, bounds, and heuristics |
| Adding rules | Easy to require editing many branches | Must update checks and backtracking logic | Usually add/edit constraints in the model |
| Optimization | Compare all manually or write custom logic | Can implement custom branch and bound | Many solvers support objectives and built-in optimization |
| Proving infeasibility | Must scan entire space without pruning | Can prove if search is complete | Solver can report infeasible once proved |
| Controllability | Easy to control on small problems | High control but high development cost | Depends on solver, configuration, and modeling |
| Upfront cost | Low | Medium to high | Requires learning modeling, APIs, and solver operations |

Custom backtracking can be very effective for small problems or specialized structures. Constraint solvers excel when general search techniques, model adaptability, and clear result statuses are needed.

## 8. Choosing the right solver family

"Constraint solver" is an umbrella term for multiple approaches. Pick the solver family matching the problem's structure.

| Solver family | Strengths | Examples |
|---|---|---|
| CSP/Constraint Programming (CP) | Discrete variables, finite domains, combinatorial and global constraints | Scheduling, assignment, map coloring |
| SAT | Truth/falsity of Boolean propositions and logic conditions | Configuration checking, circuit verification, Boolean-encoded scheduling |
| SMT | Logic combined with integers, reals, bit-vectors, arrays, and other theories | Program verification, arithmetic and configuration constraints |
| Linear Programming (LP) | Linear objective and linear constraints over continuous variables | Budget allocation, blending, production planning |
| Mixed Integer Linear Programming (MILP) | Continuous plus integer/binary variables in linear models | Facility location, route selection, resource allocation |
| Nonlinear optimization | Nonlinear functions or constraints | Engineering optimization, model parameters, scientific problems |

Not every problem with numbers and conditions suits the same solver. For example, "if machine A is selected then shift B must be selected" suits CP/SAT; allocating raw material quantities via linear equations may suit LP/MILP.

### CP-SAT, SAT, and SMT

SAT solvers find Boolean assignments satisfying logic formulas. CP-SAT combines SAT techniques with constraint modeling and optimization, typically fitting integer variables and combinatorial problems. SMT solvers solve logic formulas extended with theories like arithmetic, bit-vectors, or arrays.

Encoding a problem directly into SAT/SMT can be powerful yet sometimes makes models harder to read than dedicated CP. Prefer modeling languages that mirror problem structure and provide suitable global constraints.

## 9. Model quality matters more than constraint count

The solver only solves the exact problem described. If the model omits a condition, the solver may find a plan valid under the model yet wrong for the business. If the model adds overly tight conditions, the solver may report infeasible even when real-world options exist.

### Global constraints

Certain relationships appear frequently and carry special structure:

- **all_different(x1, ..., xn):** all variables must take distinct values.
- **cumulative:** caps total resource usage over time.
- **element:** selects an array element by index.
- **table:** restricts allowed value tuples.
- **circuit/subcircuit:** describes cycle structures in routing problems.

When a solver supports a global constraint, using it is usually better than expanding into pairwise constraints because the solver can run specialized propagation algorithms. Still, check the exact semantics and performance of the specific API.

### Symmetry breaking

When multiple variables or resources are equivalent, a model may have many solutions differing only by renaming resources. For instance, two identical machines create equivalent schedules when their labels are swapped.

Symmetry breaking adds conditions to retain one representative per equivalence class. This can shrink the search space considerably, but you must prove the added condition never eliminates every representative of a valid solution.

### Choosing appropriate domains and variables

Overly wide domains inflate search. If a variable can only be one of 12 employees, do not model it as an integer from 1 to 1,000,000. If start times are chosen only in 15-minute increments, use an appropriate discrete domain rather than a continuous real number when business rules allow.

At the same time, never shrink domains with unconfirmed assumptions. A smaller domain speeds up the solver but can eliminate real solutions.

## 10. Optimization models and trade-offs between objectives

When multiple valid plans exist, an objective function expresses selection criteria. For example:

\[
\min \quad 5 \times \text{overtime} + 2 \times \text{preferenceViolations}
\]

Weight coefficients represent trade-offs. If weights cannot be explained, optimal results may be hard for business users to accept.

### Hierarchical prioritization

Some requirements should not be collapsed into a weighted sum. For example:

1. First ensure full staffing for every shift.
2. Then minimize overtime hours.
3. Finally balance shift counts across employees.

This is lexicographic optimization. The solver or model optimizes each objective sequentially, fixing the prior objective's best value before optimizing the next. This prevents a small weight from accidentally allowing violations of a higher-priority goal.

### Do not turn every wish into a hard constraint

Requiring schedules to satisfy every personal preference can leave some days with no solution. Typically, clearly separate mandatory legal/safety rules from tradeable preferences. Models should report soft-objective violation levels so managers understand why a schedule was chosen.

## 11. Solver statuses and result interpretation

Outcomes go beyond just "has solution" or "no solution". An optimization solver can return distinct statuses:

| Status | Meaning | How the application should handle |
|---|---|---|
| SAT / Feasible | Found an assignment satisfying constraints | Validate and use if any valid solution suffices |
| Optimal | Found a solution and proved no better one exists under objective | Can report as optimal under the model |
| Infeasible / UNSAT | Proved no assignment satisfies conditions | Analyze conflicts, inspect data and policies |
| Unknown / Timeout | Inconclusive within time/resource limits | Must not be interpreted as infeasible; consider raising limits or adjusting model |
| Feasible, not yet optimal | Has a best current solution without proof of optimality | Clearly report current quality and optimality bounds |

APIs use varying status names. Read the documentation of your solver and distinguish "found a solution" from "proved optimality".

### Independent solution validation

After the solver responds, have an independent validator check critical invariants: no shift overlaps, sufficient skills, within load limits, total cost accurately computed. This protects the system from modeling bugs, integration bugs, data conversion errors, or API misuse.

If the solver returns infeasible, you may need an unsatisfiable core if supported by the tool. Otherwise, test constraint groups in a diagnostic environment to pinpoint conflicting conditions. Never drop hard constraints automatically to force an answer.

## 12. Workflow for applying a constraint solver in an application

### Step 1: Write specifications before picking a solver

List decision variables, domains, hard constraints, soft objectives, input data, and stopping criteria. Clarify units, timezones, effective dates, and edge cases.

### Step 2: Build a small hand-checkable model

Pick a small example with a few variables and narrow domains. Compute solutions by hand or a simple reference program. Use it to verify the solver model expresses requirements faithfully.

### Step 3: Choose a solver matching problem structure

Discrete variables with many combinatorial constraints generally suit CP/CP-SAT. Boolean logic suits SAT; logic with arithmetic or bit-vectors suits SMT. Linear models suit LP/MILP. If there are only a few options, a custom algorithm may suffice.

### Step 4: Build models from real data

Keep business data separate from constraint definitions. Convert data into model parameters with type, domain, and unit validation. Avoid feeding invalid data into the solver and misinterpreting errors as "no solution".

### Step 5: Set search limits and policies

Specify timeouts, memory limits, worker counts, random seeds if reproducibility is needed, stopping criteria, and status reporting. For optimization, define whether feasible-but-not-optimal results are acceptable.

### Step 6: Validate solutions and explain

Run the independent validator. Save decisions, objectives, solver status, model version, and reproducibility metadata. If users need explanations, provide primary reasons such as which constraint forced an assignment or which objective drove a trade-off.

### Step 7: Trigger side effects only after confirmation

The solver should output a proposed plan. Writing schedules to databases, booking resources, sending notifications, or charging money belongs in a separate step after validation and approval. Re-running the solver must not automatically repeat side effects. Use transactions, version checks, and idempotency keys as needed.

## 13. Testing and operations

### Correctness testing

Create datasets with:

- A unique solution.
- Multiple equivalent solutions.
- No solution due to two conflicting constraints.
- A solution existing only when a boundary condition is applied properly.
- Missing, duplicate, or out-of-domain data.
- Large instances to test timeouts and resource usage.

For every solution, independently verify all hard constraints and recompute the objective. Do not merely check that the solver returned a success status.

### Model quality testing

Vary one input parameter under control and observe results. Adding skilled staff should not unexpectedly shrink the solution space. Raising the cost of an option should not make the optimal solution choose it more often under otherwise equal conditions. Such properties can be checked with property-based or metamorphic testing.

### Performance measurement

Record modeling time, presolve time, solve time, branch count, conflict count, memory, and termination status. Benchmark on datasets matching realistic size and distribution. A model fast on small random data may stall unexpectedly on data with heavy symmetry or tightly coupled constraints.

### Reproducibility

Some solvers use randomization or multithreading, so discovery order and first solutions may vary across runs. When reproducibility matters, save solver version, model, parameters, seed, and input data. Even then, the same seed does not always guarantee identical results across different versions or hardware.

### Monitoring as business rules evolve

When adding a new constraint, measure its impact on infeasibility rate, solve time, and objective quality. A new rule can noticeably harden a model or conflict only on certain data slices. Version models and maintain regression datasets for critical scenarios.

## 14. Common misconceptions

**"Constraint solvers don't try possibilities."** False. Many solvers still branch and backtrack, yet pair them with propagation, heuristics, conflict learning, and pruning to avoid blind exhaustive enumeration.

**"Using a solver always finds solutions fast."** False. CSPs and combinatorial optimization have many hard instances; solvers can time out or return only non-optimal solutions.

**"The more constraints in a model, the better."** False. Redundant or poorly expressed constraints make models slow and hard to understand. Missing constraints produce business-invalid solutions.

**"The solver reporting feasible means it's optimal."** False. Feasible only says a valid solution was found. Claiming optimality requires the corresponding optimality status and proof.

**"Finding no solution means the problem is infeasible."** False if the solver stopped due to timeout or resource limits. Distinguish infeasible from unknown.

**"Objectives can replace all constraints."** False. Mandatory conditions must be hard constraints. Objectives express only permitted trade-offs.

**"A model that runs without errors is a right model."** False. The solver faithfully solves the model provided, even if it misses rules or misreads data. Independent validators and tests are essential.

## 15. Self-check questions

1. Why does the number of assignments of n tasks to m employees grow as \(m^n\)?
2. What components make up a CSP? How is a valid solution defined?
3. How does constraint propagation reduce the number of search branches?
4. What decision do MRV and least constraining value differ on?
5. When is custom brute force or backtracking still more sensible than introducing a solver?
6. Distinguish hard constraints and soft constraints using a scheduling example.
7. The solver returns UNKNOWN after a timeout. Why must we not tell the user "no valid schedule exists"?
8. When should you pick CP-SAT, SAT, SMT, or MILP?
9. Why is independent solution validation required before persisting schedules or sending notifications?

Consider constraint modeling when a problem involves many coupled discrete decisions, frequently changing rules, and requirements to find or optimize solutions under clear conditions. For small spaces, closed-form formulas, or specialized algorithms, custom code can be simpler and more effective. Whichever path you choose, measure on realistic data and verify the model faithfully captures business rules.
