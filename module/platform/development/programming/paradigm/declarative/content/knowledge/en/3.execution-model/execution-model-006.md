# Solver Search Strategy Selection and Scope of Authority

In declarative programming, the author describes a problem using variables, domains, relations, constraints, and possibly an optimization objective. A solver takes that model and searches for a solution. A key question is: who decides how to search? Must the modeler specify every step, or is the solver free to choose variable order, values, and backtracking strategies?

Typically, the model specifies which solutions are acceptable; the solver has the authority to choose how to explore the search space to find a valid solution. This autonomy allows the engine to apply heuristics, constraint propagation, parallel search, and data-driven optimizations. Yet that authority has limits: the solver must respect model semantics and the guarantees required by the application. When time limits apply, only the first solution is requested, or incomplete algorithms are used, the search strategy can also affect what guarantees the caller receives.

## 1. Separating Problem Specification from Search Strategy

Consider scheduling a set of jobs. Each job requires a duration, is assigned to a machine, must not overlap with other jobs on the same machine, and may have precedence constraints. The objective is to finish all jobs as early as possible.

The problem can be described conceptually:

```text
Decision variables:
  start[j]   = start time of job j
  machine[j] = machine assigned to job j

Domains:
  0 <= start[j] <= horizon
  machine[j] belongs to available machines

Constraints:
  - Each job is assigned to exactly one machine.
  - Two jobs on the same machine must not overlap.
  - If A must finish before B, then start[B] >= start[A] + duration[A].

Objective:
  Minimize the latest completion time across all jobs.
```

This is a declarative specification: it defines which schedules are valid and how better schedules are ranked. It does not prescribe assigning job A before B, trying machine 1 first, or backtracking in a fixed order.

An imperative implementation might specify exact steps to construct a schedule: pick a job, pick a machine, find a gap, check conflicts, and backtrack if no space remains. A declarative approach delegates most of that exploration to the solver. Both can solve the same problem, yet the boundary of responsibility differs.

## 2. How Does the Search Space Form?

Each decision variable has a domain of possible values. For instance, `machine[A]` may take one of three machines; `start[A]` may take time points within an allowed range. With many variables, the number of combinations grows rapidly. The solver must prune choices that cannot lead to a solution and organize how remaining choices are tried.

In a Constraint Satisfaction Problem (CSP), a search state usually holds the remaining candidate domains for each variable. When the solver assigns a value to a variable, it narrows that domain and propagates consequences to related variables. If any domain becomes empty, that branch is inconsistent and the solver must backtrack or prune it.

The general cycle can be pictured as follows:

```text
Model of variables, domains, and constraints
              |
              v
     Constraint propagation
              |
              v
      Conflict detected?
        /             \
      Yes              No
      |                 |
      v                 v
  Backtrack       All variables assigned?
                    /       \
                  Yes        No
                   |          |
                   v          v
             Record solution  Choose variable and value
                              |
                              v
                         Create new branch
```

This diagram is a conceptual model. Real solvers may employ much more sophisticated data structures, propagators, conflict learning, or parallel search mechanisms.

## 3. What Can a Solver Decide on Its Own?

Its scope of authority typically includes the following areas.

### Choosing the Next Variable

When multiple variables remain unassigned, the solver decides which to branch on first. Common heuristics include:

- **First fail / minimum remaining values (MRV):** select the variable with the smallest remaining domain. Tightly constrained variables are handled early to expose conflicts quickly.
- **Degree heuristic:** prefer variables participating in the most constraints with other unassigned variables, as that decision affects much of the remaining problem.
- **Combined heuristics:** weigh domain size and connectivity together when picking a variable.

For instance, if job A has only one eligible machine while job B has three, the solver may assign A first. Picking B first and choosing an incompatible machine creates unnecessary backtracking.

### Choosing the Next Value

Once a variable is chosen, the solver decides which value to try first:

- **Least constraining value:** try the value expected to eliminate the fewest options for other variables.
- **Domain order:** try smallest to largest, or follow an order specified by the model/configuration.
- **Cost-guided values:** prefer choices likely to yield better objective values.

The first value tried is not guaranteed to be valid or optimal. It is simply the next candidate in the search process.

### Choosing How to Branch

Solvers can split the problem in multiple ways. For discrete variables, one branch might test `machine[A] = M1` while another tests `machine[A] != M1`. For integer variables, the solver might bisect the domain into intervals such as `start[A] <= 5` and `start[A] >= 6`. Branching strategy affects search tree size and how fast conflicts emerge.

### Choosing Propagation Strength

Constraint propagation infers unusable values from current constraints. For example, if A occupies machine M1 from time 2 to 5, other jobs cannot overlap that interval on the same machine.

Different propagation algorithms trade pruning strength for speed. A strong propagator removes more invalid values but takes longer per update. A lighter propagator runs faster per step yet may leave more branches to search. As long as propagation removes only values provably absent from any valid solution, varying propagation strength does not change the solution set.

### Backtracking, Conflict Learning, and Restarts

When a branch reaches a conflict, the solver backtracks to an earlier decision and tries another option. Some solvers analyze the root cause of conflicts and learn new constraints (conflict learning or nogood learning) to rule out similar combinations later. Solvers may also restart search after a threshold of conflicts while keeping learned information.

These techniques alter how the search space is explored. For a complete solver running to completion, they must never discard a valid solution or falsely claim infeasibility.

## 4. Heuristics Guide Search Order; They Do Not Replace Business Objectives

A heuristic is a rule of thumb helping the solver decide what to try first. For example, picking the variable with the smallest domain often detects conflicts early; picking the least-constraining value keeps more options open for the rest.

A heuristic is not synonymous with an objective function. In scheduling, the objective may be to minimize the final completion time. A heuristic may try long-duration jobs first to quickly construct a decent schedule, yet that does not prove the first schedule found has the minimum makespan.

Distinguish three concepts:

| Concept | Role | Example |
|---|---|---|
| Hard constraint | Defines what must hold | Two jobs on the same machine must not overlap |
| Objective function | Ranks valid solutions | Minimize final completion time |
| Search heuristic | Chooses exploration order | Try jobs with fewer options first |

If a business requirement matters, express it as a constraint or objective. Do not encode it merely as a heuristic expecting the solver to pick right, because heuristics can change across versions, settings, or runs.

## 5. Finding a Solution vs. Proving Optimality

For constraint satisfaction problems, a solver can stop upon finding one valid solution if the contract allows "any valid solution." For optimization problems, finding a good solution is not enough to conclude it is the best.

A common strategy is branch and bound:

1. Find a feasible solution and record its objective value as the current best (incumbent).
2. Split remaining space into branches.
3. Compute a lower or upper bound for each branch depending on minimization or maximization.
4. If the bound proves the branch cannot improve upon the incumbent, prune the branch.
5. Continue until no branch can improve the solution, at which point optimality is proven.

For example, a solver finds a schedule finishing in 12 hours. That is a feasible solution with makespan 12. Until the solver proves no schedule exists finishing in 11 hours or less, the application should only state that a 12-hour schedule was found, not claim it is optimal.

With local search or incomplete heuristics, a solver may find good solutions without guaranteeing it will find a solution if one exists, nor proving optimality. This can be appropriate for large problems needing quick results, provided the application understands and accurately communicates the guarantee level.

## 6. Scope of the Solver's Authority

Responsibilities can be divided into three layers:

| Actor | Key Decisions | What Must Be Preserved |
|---|---|---|
| Modeler | Variables, domains, hard constraints, objective, acceptance criteria | Business accuracy and all required rules |
| Solver / engine | Variable/value selection, branching, propagators, heuristics, restarts, parallelism | Model semantics and promised algorithmic guarantees |
| Calling application | Time budget, memory limits, threads, seed, solution count, optimization mode | Proper handling of return status and operational bounds |

Modelers may provide search hints—such as preferring variables with small domains or a value ordering. Hints are meant to improve performance; they must not silently turn into business rules. If the application requires a specific choice, add explicit constraints or tie-breaking objectives.

Solver autonomy also depends on the API. One library may expose custom branching strategies or propagators; another may accept only a model and a few high-level options. Do not assume every engine offers the same degree of user control.

## 7. When Does Search Strategy Change What the Caller Receives?

If a solver is sound, complete, and runs to completion, changing variable or value order changes only solve time and the order in which solutions are discovered; the final solution set stays the same. However, applications rarely run with unbounded resources. Time budgets, node limits, memory limits, or stopping at the first solution mean search strategy affects observed outputs.

Distinguish common return statuses. Exact names vary by library, yet their meanings are typically:

- **Feasible:** at least one solution satisfying all constraints was found.
- **Optimal:** a solution was found and proven best under the objective.
- **Infeasible:** proven that no solution satisfies the model.
- **Unknown / Inconclusive:** timed out or exhausted resources before proving optimality or infeasibility; a feasible solution may or may not have been found.

Never interpret "unknown" as "infeasible." Nor interpret a feasible solution as "optimal" without an optimality proof.

For example, two strategies can yield different outcomes within the same 10-second limit:

| Strategy | Possible Outcome Before Timeout |
|---|---|
| Prioritize branches finding solutions fast | Finds a valid schedule, with an unproven optimality gap |
| Prioritize bounds and promising subtrees | Has not yet found a feasible solution, though pruned much of the search space |

This is not necessarily a solver bug. The application asked to stop within a finite budget, so result handling must match the desired guarantees.

## 8. Reproducibility and Non-Determinism

Two runs of the same model may find different solutions when multiple valid solutions exist. This can stem from heuristics, random seeds, domain iteration order, thread counts, or solver version differences.

If the contract accepts any valid solution, those differences do not mean incorrect results. If the application needs reproducible outputs for comparison, auditing, or build determinism, specify requirements explicitly:

- If only the optimal objective value matters, verify the optimality-proven status and objective value.
- If a single unique optimal solution is required, add a deterministic tie-breaking criterion—for example, lexicographically minimizing the decision vector by key order.
- If the exact same search trajectory is needed, fix the seed, solver version, configuration, and parallelism level. This is an operational reproducibility measure, not a substitute for a clear output contract.

A fixed seed does not guarantee identical outcomes across solver versions or platforms. Changes in algorithms, data structures, or thread scheduling can still alter exploration order. If result stability is a business requirement, model the selection rule instead of merely pinning a seed.

## 9. Logic Programming and Other Declarative Engines

The idea of separating specification from execution strategy spans many declarative paradigms, though exact authority depends on each system's semantics.

In logic programming, a program describes relations and a query asks for values satisfying them. A typical Prolog engine uses depth-first search and left-to-right goal evaluation; clause and goal ordering can thus affect answer order, termination, and performance. This is an operational characteristic of that specific engine, which authors must understand when programs depend on it.

In Datalog, engines typically evaluate derived relations to a fixed point. Strategies such as semi-naive evaluation, indexing, and join ordering alter computational cost. Under proper set semantics, equivalent strategies must yield the same final derived relations.

In SQL, the query planner picks join order, table access paths, and join algorithms. In constraint programming, the solver picks variables, values, and propagation methods. In desired-state systems, controllers choose how to reconcile actual state with target state. Each engine has different autonomy; the common thread is that internal strategies are free only within the contract defined by the system.

## 10. Testing the Model vs. Testing the Strategy

Separate testing model correctness from testing search strategy performance.

**Testing the model:**

- Create small instances where all solutions can be enumerated to compare against solver output.
- Verify every returned solution satisfies all hard constraints.
- Create infeasible instances to confirm the solver distinguishes infeasibility from timeouts.
- Verify objective values by recomputing them from the solution independently of the solver.
- For optimization problems, inspect optimality status and remaining gap if exposed by the API.

**Testing the strategy:**

- Compare search node counts, runtime, memory, and backtracks across heuristics.
- Use diverse representative datasets, including easy instances and large-domain instances.
- Re-run while varying seeds or thread counts if supported to understand variance.
- Log solver version, configuration, seed, budget, and termination status so results remain explainable.

Do not write tests asserting that the solver always returns one specific solution if the model permits multiple equivalent solutions. If a specific solution is wanted, add tie-breaking rules to the model and test that contract.

## 11. Choosing the Appropriate Level of Autonomy

Let the solver choose its search strategy when the primary goal is finding a valid or optimal solution under the model and exploration order has no business meaning. This lets the engine leverage heuristics, propagation, conflict learning, and parallelism.

Supply search hints or tuning options when measurements prove a strategy fits your problem family. Treat them as operational tuning requiring ongoing monitoring, because data shifts or engine upgrades can make old heuristics less effective.

Put a rule directly into the model whenever it governs which solutions are valid or preferred. Hard constraints define validity; objective functions define quality; tie-breakers define stable selection among equal-valued solutions. Never leave those requirements to accidental search order.

When designing a declarative system, the right question is not "should the solver have freedom?" but rather "within what boundaries is the solver free, and what guarantees must the system uphold when search stops?" Answering both clearly harnesses the engine's power while preserving correctness, explainability, and application expectations.
