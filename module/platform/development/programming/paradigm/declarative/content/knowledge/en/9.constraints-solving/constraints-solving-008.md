# SAT, SMT, and optimization models at a conceptual level

## Objectives

After this lesson, you can:

- Describe problems using variables, domains, and constraints instead of writing trial-and-error algorithms manually.
- Distinguish SAT, SMT, and optimization models.
- Understand Boolean formulas, Conjunctive Normal Form (CNF), literals, clauses, and the meaning of a solution.
- Explain conceptually how SAT solvers and SMT solvers find solutions, detect contradictions, and learn from conflicts.
- Distinguish hard constraints from soft constraints, and feasibility problems from optimization problems.
- Recognize MaxSAT, Optimization Modulo Theories (OMT), MILP, and CP-SAT.
- Read solver result statuses, check models, and detect encoding mistakes.

## 1. From business problems to constraint models

In constraint programming, the designer specifies four components:

1. **Decision variables**: the values to be found.
2. **Domains**: which values each variable is allowed to take.
3. **Constraints**: conditions that must be satisfied simultaneously.
4. **Objective** if optimization is needed: the quantity to minimize or maximize.

The solver receives the model and finds an assignment satisfying the constraints, or determines that no such assignment exists within the model's scope.

For example, suppose two tasks A and B must be scheduled on one machine. A takes 3 hours, B takes 2 hours. The machine runs only one task at a time. We can describe:

- Variable startA: start time of A.
- Variable startB: start time of B.
- Both start at or after time 0.
- A runs before B or B runs before A.
- If needed, minimize the completion time of both tasks.

Conceptual model:

~~~text
startA, startB are integers

startA >= 0
startB >= 0

(startA + 3 <= startB)
    OR
(startB + 2 <= startA)

makespan >= startA + 3
makespan >= startB + 2

Minimize makespan
~~~

The author describes the conditions of a valid schedule and the desired goal. The solver chooses how to find suitable values. The model does not require the author to iterate through all schedule permutations, backtrack manually, or predetermine the order of trying each value.

This is the declarative spirit of constraint solving: **describe what must hold, and let the engine find a way to make all conditions hold together**.

## 2. What is SAT?

SAT (Boolean Satisfiability) is the problem of determining whether a Boolean logic formula can evaluate to TRUE.

Formulas are built from:

- **Boolean variables**: take only TRUE or FALSE.
- **Literals**: a variable or the negation of a variable.
- **Clauses**: the OR of one or more literals.
- **Formula**: typically the AND of multiple clauses.

A SAT formula can be written in Conjunctive Normal Form (CNF):

~~~text
(A OR B) AND (NOT A OR C) AND (NOT B OR NOT C)
~~~

A SAT formula is satisfiable if there exists an assignment of TRUE/FALSE to variables such that all clauses are true.

### 2.1. Example: choosing exactly one of two options

Suppose:

- A: choose option A.
- B: choose option B.

Require choosing at least one option:

~~~text
A OR B
~~~

Require not choosing both simultaneously:

~~~text
NOT A OR NOT B
~~~

Combined into:

~~~text
(A OR B) AND (NOT A OR NOT B)
~~~

Valid solutions are:

| A | B | Result |
|---|---|---|
| TRUE | FALSE | Valid |
| FALSE | TRUE | Valid |
| TRUE | TRUE | Invalid |
| FALSE | FALSE | Invalid |

The solver may return either of the two solutions. Receiving one solution does not mean it is unique or better than the other.

### 2.2. Representing CNF with DIMACS

Some SAT solvers accept input in DIMACS CNF format. Variables are numbered as integers; positive numbers represent variables, negative numbers represent negations, and 0 terminates a clause.

The formula for choosing exactly one of A and B:

~~~text
p cnf 2 2
1 2 0
-1 -2 0
~~~

Meaning:

- There are 2 variables and 2 clauses.
- The first clause requires A or B to be true.
- The second clause requires at least one of the two variables to be false.

DIMACS is merely an encoding format. The business meaning of variable 1 or 2 must be managed by the application or model documentation.

### 2.3. SAT and UNSAT

Basic outcomes of a SAT problem:

- **SAT**: at least one assignment satisfies the formula. The solver can return a model.
- **UNSAT**: no assignment satisfies the entire formula.
- **UNKNOWN / undetermined**: some systems report this status when the solver cannot conclude, e.g., due to time limits, resource limits, or limits of the solving procedure.

UNSAT does not mean the solver crashed. It can indicate business requirements contradict one another. For instance, a variable is required to be both TRUE and FALSE.

Some solvers can output an UNSAT proof or information about conflicting clauses if configured. Not every interface provides proofs or detailed explanations by default.

## 3. How do SAT solvers find solutions?

There is no need to write search algorithms manually, yet understanding how solvers work helps design better models and diagnose performance.

Modern SAT solvers are commonly based on the DPLL and CDCL algorithm families.

### 3.1. Unit propagation

If a clause has only one undecided literal left that can make it true, the solver can force that literal to be true.

For example:

~~~text
(A OR B)
(NOT A)
~~~

Because A is already FALSE, the first clause leaves only B to make it true. The solver deduces B must be TRUE.

This forced deduction process is called unit propagation. It can cascade through many clauses to deduce further values without random guessing.

### 3.2. Decision and branching

When unit propagation can deduce no more, the solver picks an unknown variable and tentatively decides its value.

~~~text
Choose A = TRUE
Propagate consequences
If conflict, consider branch A = FALSE
~~~

Variable selection strategy (branching heuristic) heavily influences solve time. Modern solvers use heuristics and information learned from conflicts to prioritize variables likely to find a solution or expose a contradiction early.

### 3.3. Conflict analysis and clause learning

If a decision leads to a contradiction, the solver analyzes the cause and may create a new clause recording the condition that caused the conflict.

Learned clauses help the solver avoid repeating the same futile search work. In CDCL (Conflict-Driven Clause Learning), the solver often does not backtrack chronologically to the immediately preceding decision, but jumps back to an appropriate decision level to resume searching.

General cycle:

~~~text
Pick variable
   |
   v
Assign value
   |
   v
Unit propagation
   |
   +---- No conflict ----> continue
   |
   +---- Conflict
              |
              v
       Analyze conflict
              |
              v
       Learn new clause
              |
              v
       Backjump / backtrack
              |
              v
       Continue search
~~~

This is a conceptual description. Solvers may add restarts, preprocessing, heuristics, and many other techniques.

### 3.4. Why does a good model matter?

A solver can be very powerful yet still struggle if the model:

- Contains too many unnecessary Boolean variables.
- Encodes a complex relationship into many redundant clauses.
- Lacks constraints that help prune impossible branches early.
- Creates many symmetric variables forcing the solver to test equivalent representations.
- Misencodes semantics, causing the solver to solve a different problem from actual requirements.

Model optimization usually starts by clarifying variables and constraints before tuning heuristics or solver configuration.

## 4. What is SMT?

SMT (Satisfiability Modulo Theories) extends SAT by allowing formulas to use theories over data domains and operations.

Pure SAT mainly operates on Boolean variables and logic formulas. SMT allows combining Boolean logic with expressions such as:

- Integers and reals.
- Comparisons and arithmetic.
- Fixed-width bit-vectors.
- Arrays and array read/write operations.
- Uninterpreted functions.
- Other structures and theories depending on the solver.

For example, instead of encoding every number into Boolean bits, we can declare integer variables and write conditions directly:

~~~text
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
~~~

The solver must find values for x and y so that all arithmetic conditions hold simultaneously.

### 4.1. Example in SMT-LIB

SMT-LIB is a common language format for describing problems to SMT solvers.

~~~lisp
(set-logic QF_LIA)

(declare-const x Int)
(declare-const y Int)

(assert (and (<= 0 x) (<= x 10)))
(assert (and (<= 0 y) (<= y 10)))
(assert (= (+ x y) 10))
(assert (< x y))

(check-sat)
(get-model)
~~~

Explanation:

- QF_LIA is quantifier-free linear integer arithmetic.
- declare-const declares variables.
- assert adds constraints.
- check-sat requests checking satisfiability.
- get-model requests returning a satisfying interpretation if a solution exists.

One valid solution is x = 0, y = 10. The solver may return another solution, such as x = 4, y = 6, since the formula admits multiple solutions.

### 4.2. Adding a constraint can make the problem infeasible

If we add:

~~~lisp
(assert (> x 4))
~~~

to the integer model above, the problem becomes UNSAT.

Reason:

- x is an integer and x > 4, so x is at least 5.
- x + y = 10, so y is at most 5.
- The condition x < y cannot hold simultaneously.

This example shows a small model change can make the solution set vanish. When a problem suddenly flips from SAT to UNSAT, examine the newly added constraints and their relationships.

## 5. Common theories in SMT

SMT is not just SAT plus arithmetic. Each theory has its own semantics and decision procedures.

| Theory | Description | Usage examples |
|---|---|---|
| Linear Integer Arithmetic (LIA) | Integers with linear expressions | Budgets, quantities, work schedules |
| Linear Real Arithmetic (LRA) | Reals with linear expressions | Ratios, durations, continuous allocation |
| Bit-vector | Fixed-width bit numbers | Registers, machine-level operations, binary encoding |
| Arrays | Arrays with read and write operations | Memory models or lookup structures |
| Uninterpreted Functions (UF) | Functions with only basic congruence rules | Relational constraints between components without defining functions |
| Strings / sequences | Strings and sequences, if supported by solver | Format checks or string conditions |

Not every solver supports every theory, or supports them with equal completeness and performance. Choose a logic suited to the expressions in your model and check solver documentation.

### 5.1. Integers differ from reals

With Int variables:

~~~text
x + y = 10
x < y
~~~

x and y take only integer values.

With Real variables, x and y can take fractional values. A constraint like x > 4 alongside x + y = 10 and x < y can have real solutions such as x = 4.5 and y = 5.5, even when the corresponding integer version becomes infeasible upon adding further conditions.

Picking the wrong domain can alter the solution set. If the business quantity is product units, staff count, or shift count, integers are usually required. If it is ratios or continuous time, reals may fit better.

### 5.2. Bit-vectors differ from mathematical integers

A bit-vector represents a value using a fixed number of bits, such as 8-bit or 32-bit. Addition may follow modular arithmetic by bit-width, meaning overflow follows bit-vector semantics.

For example, adding two 8-bit values can wrap around instead of yielding an unbounded integer. This suits modeling hardware behavior or machine integer types, but does not suit non-overflowing mathematical arithmetic.

In SMT-LIB, bit-vector operations have dedicated operators such as bvadd; do not confuse them with integer addition +.

### 5.3. Quantifiers and solver limits

Some SMT formulas include quantifiers like FORALL or EXISTS. They express universal or existential conditions over a domain, but can be harder to solve than quantifier-free formulas.

Many quantifier-free SMT logics are well supported by specialized decision procedures. With quantifiers, a solver may need heuristics, instantiation, or incomplete procedures for certain theories. UNKNOWN outcomes may arise.

If a model can be expressed using finite domains and explicit constraints, that encoding is sometimes easier to solve and test. However, finite expansion can bloat the model; weigh the trade-off.

## 6. How do SMT solvers work?

A common approach is DPLL(T): combining a SAT solver with theory solvers.

Conceptually:

1. The formula is decomposed into its Boolean structure and theory atoms.
2. The SAT solver explores true/false combinations of those atoms.
3. Theory solvers check whether those choices are consistent under the theories.
4. If a contradiction occurs, conflict information is fed back to the SAT solver.
5. The solver continues seeking another combination until finding a model or proving no model exists in the target logic.

For example:

~~~text
x > 5
x < 3
~~~

These two expressions can be treated as two Boolean literals. The SAT solver might assign both TRUE, but the integer or real theory solver detects they contradict each other.

Theory solvers can also propagate consequences. For instance, from x = y and x > 5, the solver can deduce y > 5.

This combination enables SMT to handle data structures and arithmetic at a higher level while still leveraging SAT's Boolean search techniques.

## 7. Models, solutions, and interpreting results

In SAT/SMT, a **model** is an interpretation of variables and symbols that makes the formula true. A model is not necessarily an application data object; it is a solution to the logic expression.

For example:

~~~text
x = 4
y = 6
~~~

is a model of the constraint system:

~~~text
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
~~~

A model specification can have multiple solutions. If the application needs only one solution, the solver may return any solution per its strategy. If the best solution is needed, an optimization objective must be included in the model.

### 7.1. Independent model validation

After receiving a model, the application should verify critical conditions using independent logic or a business-domain validator:

- Do values lie within allowed domains?
- Are all hard constraints satisfied?
- Do values have the right units and data types?
- Were any conditions left out of the model?
- Are any business rules checked only at the application layer?

The solver only guarantees the expressions placed into the model. It knows nothing about unencoded requirements.

### 7.2. UNSAT core

Some SMT solvers can provide an **unsat core**: a subset of labeled constraints sufficient to produce a contradiction in the formula.

For example, a schedule may contain constraints:

- Task A must finish before 10:00.
- A starts no earlier than 9:00.
- A lasts 3 hours.

These three conditions contradict if time is measured in the same unit without interruption.

An unsat core helps locate the group of constraints involved in a contradiction. However:

- It might not be the smallest subset.
- It does not automatically explain the business meaning of the error.
- Constraints should carry names or provenance so messages are useful to users.
- Some solvers require enabling options or using a dedicated API to extract an unsat core.

### 7.3. UNKNOWN is not UNSAT

If the solver runs out of time, runs out of resources, or encounters an inadequately supported theory, the result may be UNKNOWN.

Never treat UNKNOWN as "no solution exists". Never use a solution whose optimality is unconfirmed as if it were already optimal.

Applications should clearly separate SAT, UNSAT, UNKNOWN, timeout, feasible, and optimal per the solver API.

## 8. From feasibility problems to optimization problems

Basic SAT and SMT answer the question: **does an assignment exist that satisfies all constraints?**

An optimization problem adds an objective function to pick the best solution from the feasible solution set.

For example, a work schedule might have thousands of valid schedules. We may want to:

- Finish earliest.
- Use the fewest employees.
- Reduce total waiting time.
- Reduce operating cost.
- Distribute workload more fairly.

An optimization model consists of:

~~~text
Variables
Domains
Hard constraints
Objective function
~~~

Constraints define the feasible solution set. The objective function ranks solutions within that set.

If only asking for a SAT solution, the solver has no obligation to pick the cheapest or fastest solution.

### 8.1. Example: minimizing completion time

Two tasks:

- A lasts 3 time units.
- B lasts 2 time units.
- They run on the same machine and cannot overlap.

Variables and constraints:

~~~text
startA >= 0
startB >= 0

(startA + 3 <= startB)
    OR
(startB + 2 <= startA)

makespan >= startA + 3
makespan >= startB + 2

Minimize makespan
~~~

The optimal solution has makespan 5: the two tasks run back-to-back with zero idle time. If only requesting SAT without an objective function, the solver might return a schedule that starts later yet remains valid.

### 8.2. Optimization can have multiple optimal solutions

If multiple schedules share the same makespan of 5, the solver may return any one of them. If task A is preferred before B when solutions tie on objective value, add a secondary objective or tie-breaking constraint.

Do not confuse:

- **Feasible**: satisfies all constraints.
- **Optimal**: feasible and no better solution exists under the defined objective.
- **Unique optimum**: only one solution achieves the optimal value.

Finding a feasible solution does not prove that solution is optimal.

## 9. Hard constraints and soft constraints

In practical problems, not all wishes carry equal enforcement.

- **Hard constraint**: mandatory to satisfy. Violating it makes the solution invalid.
- **Soft constraint**: desired to satisfy if possible; violating it incurs a cost or penalty.

Scheduling example:

| Condition | Type |
|---|---|
| An employee cannot work two shifts simultaneously | Hard |
| A shift must have at least one assignee | Hard |
| Employee prefers morning shift | Soft |
| Minimize consecutive shift changes | Soft |
| Reduce total overtime hours | Objective or soft constraint |

Turning all wishes into hard constraints can make the model UNSAT even when acceptable work schedules exist. Turning every condition into a soft constraint can cause the solver to return a schedule violating mandatory regulations.

Proper classification is an important business step before choosing a solver.

## 10. MaxSAT and Weighted MaxSAT

MaxSAT extends SAT by finding an assignment that satisfies the most clauses or maximizes the weight of satisfied clauses.

We can distinguish:

- **Hard clauses**: mandatory to be true.
- **Soft clauses**: encouraged to be true; violating them incurs cost.
- **Weighted MaxSAT**: each soft clause has a weight; the solver maximizes total satisfied weight or minimizes total violated weight, depending on formulation.

For example:

~~~text
Hard:
  A OR B
  NOT A OR NOT B

Soft:
  A       weight 10
  B       weight 4
~~~

Hard constraints require picking exactly one option. Soft constraints express preferring A over B. MaxSAT picks A because it satisfies the higher weight while upholding hard conditions.

MaxSAT is useful when choices are represented by Booleans, such as:

- Selecting features or service plans.
- Scheduling conditional tasks.
- Selecting hardware configurations.
- Resolving conflicting preferences or priorities.

With a few soft constraints, penalty scores work well. With weights, explain their meaning clearly: does weight 10 mean twice as important as weight 5, or merely a relative priority order?

## 11. Optimization Modulo Theories (OMT)

OMT combines SMT solving with optimizing one or more expressions within the corresponding theories.

For example, a model has:

~~~text
x, y are integers
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y

Maximize x
~~~

The problem must both satisfy arithmetic constraints and find the largest value of x. Over integers, the optimal solution is x = 4, y = 6.

OMT is useful when variables and constraints go beyond Booleans to include arithmetic, bit-vectors, or other solver-supported theories.

Depending on the solver, the optimization API may return:

- A current feasible solution.
- The best objective value found so far.
- A status confirming optimality was proved.
- A status indicating optimality could not be concluded due to time or resource limits.

Read the solver's status carefully before using results for business decisions.

## 12. MILP and CP-SAT in the optimization landscape

SAT, SMT, MaxSAT, and OMT are not different names for the same algorithm. Multiple model and solver families address constraint and optimization problems.

### 12.1. Mixed Integer Linear Programming (MILP)

MILP uses:

- Continuous variables.
- Integer or Boolean variables.
- Linear constraints.
- A linear objective function.

For example:

~~~text
Minimize 5x + 3y

Subject to:
  2x + y >= 10
  x + 3y >= 12
  x >= 0
  y >= 0
  x, y are integers
~~~

MILP typically uses techniques like branch-and-bound, cutting planes, and relaxation to find optimal solutions or prove bounds.

MILP suits production planning, resource allocation, transportation, and linear optimization problems with integer variables.

MILP is a separate optimization model family. It can connect to SAT/SMT via encodings or hybrid solvers, but it is not synonymous with SMT.

### 12.2. Constraint Programming and CP-SAT

Constraint Programming (CP) describes variables, value domains, and constraints. Solvers use constraint propagation, search, and heuristics to narrow domains or explore branches.

CP-SAT is an approach combining SAT with constraint programming and integer optimization. For instance, OR-Tools CP-SAT uses Boolean and integer variables alongside specialized constraints to solve scheduling, assignment, and combinatorial problems.

CP-SAT is not a general-purpose SMT solver. It has its own modeling rules and data type limits; integer expressions must obey the API's ranges and semantics.

### 12.3. High-level comparison

| Model / solver | Primary representation | Typical question |
|---|---|---|
| SAT | Boolean variables and logic formulas | Is there a TRUE/FALSE assignment satisfying all clauses? |
| SMT | Boolean logic combined with theories | Do arithmetic, bit-vector, array... values satisfy the formula? |
| MaxSAT | Hard and soft clauses | How to satisfy the maximum Boolean preferences? |
| OMT | SMT plus an objective function | Which theory-satisfying solution optimizes the objective? |
| MILP | Continuous/integer variables, linear constraints | Which optimal linear plan satisfies limits? |
| CP / CP-SAT | Finite-domain variables, combinatorial constraints; CP-SAT combines SAT and integer optimization | Which schedule or assignment satisfies constraints and is best? |

No single solver wins on every problem. Model structure, domains, variable count, constraint complexity, and objectives determine the right choice.

## 13. Multiple objectives and priority policies

A problem can have multiple objectives:

- Reduce cost.
- Shorten time.
- Increase fairness.
- Reduce schedule changes.
- Prioritize certain special requests.

Several ways exist to combine objectives.

### 13.1. Weighted sum

Combine objectives into one weighted function:

~~~text
Minimize:
  10 * cost
  + 3 * waiting_time
  + 2 * schedule_changes
~~~

This is easy to express, but weights must be chosen carefully. If quantities have different units or scales, one objective can dominate the others.

Weights can also make policy hard to explain to business users. Test edge scenarios to see how changing weights affects decisions.

### 13.2. Lexicographic optimization

Optimize in priority order:

1. First reduce safety violations.
2. Among solutions optimal on the first objective, reduce cost.
3. If still tied, reduce completion time.

The second objective is considered only after the first reaches its optimal value, rather than trading off arbitrarily with weights.

### 13.3. Pareto trade-off

Some problems have no single best solution because objectives conflict. For example, lower cost may lengthen delivery time.

A Pareto-optimal solution is one where no objective can be improved without worsening at least one other objective. The system can then return a set of plans for an authorized person to choose from based on policy or circumstances.

Do not force every multi-objective problem into a single number if the business needs to see trade-offs.

## 14. Designing models solvers can solve

### 14.1. Name variables after business meaning

Variable names should indicate what they represent:

~~~text
start_time_task_A
assigned_employee_shift_3
selected_product_package
~~~

Avoid overly short names or undocumented numeric codes. When the solver returns a model, users need to understand the solution.

### 14.2. Declare tight value domains

If employee count is a non-negative integer and at most 100, declare the corresponding domain. The tighter the domain matches reality, the fewer impossible values the solver examines.

Do not impose arbitrary bounds just to make the solver fast. An erroneous bound can eliminate valid solutions.

### 14.3. Distinguish implication and equivalence

These two expressions differ:

~~~text
A -> B
A <-> B
~~~

- Implication: if A is true then B must be true; B can still be true when A is false.
- Equivalence: A is true if and only if B is true; both sides must share the same truth value.

Confusing these two relationships when encoding business conditions can create constraints that are too strong or too weak.

### 14.4. Avoid overconstraining and underconstraining

- **Overconstraint**: adding conditions absent from business rules, losing valid solutions or making the problem UNSAT.
- **Underconstraint**: omitting required conditions, causing the solver to return a solution valid under the model yet invalid in business terms.

For example, staff scheduling might omit minimum rest-hour constraints. The solver still finds a SAT schedule, but the schedule is invalid in practice.

### 14.5. Reduce symmetry when needed

If two employees have identical skills and conditions, swapping their names produces two equivalent solutions. The solver might explore many variants differing only in labeling.

Symmetry breaking adds valid constraints to eliminate redundant equivalent representations, such as requiring an employee with a smaller ID to be considered first when two people are completely interchangeable.

Apply only when you have proved that breaking symmetry does not remove meaningfully distinct business options.

### 14.6. Attach provenance to constraints

Each constraint should trace back to the requirement or policy that created it. This supports:

- Explaining why a solution was chosen.
- Analyzing UNSAT cores.
- Identifying conflicting requirements.
- Reviewing policy changes.
- Auditing and reproducing results.

A model with thousands of anonymous constraints is very hard to maintain.

## 15. Testing and verifying models

### 15.1. Testing encoding correctness

Create small cases solvable by hand. Compare the model's solution set with expected results.

Example of choosing exactly one of two options:

| Input | Expected result |
|---|---|
| Both A and B allowed | Two solutions: pick A or B |
| A forbidden, B allowed | Only the solution picking B |
| Both A and B forbidden | UNSAT |
| Required to pick both while prohibited simultaneously | UNSAT |

Small cases catch encoding mistakes before running large models.

### 15.2. Checking models with an independent validator

When the solver returns a model, re-check business conditions with an independent validator. Do not reuse the exact constraint-generation code as the validator, because the same bug could appear on both sides.

The validator should verify key invariants:

- No two tasks share the same resource simultaneously.
- Total allocation does not exceed capacity.
- All mandatory requirements are satisfied.
- Values lie within domains and use proper units.
- The objective is recomputed from actual results.

### 15.3. Testing solver statuses

The application should handle separately:

- SAT with a valid model.
- UNSAT with explanation info if available.
- UNKNOWN.
- Timeout or cancellation due to resource limits.
- Feasible but not proven optimal.
- Proven optimal.
- Unbounded if an optimization model lacks appropriate bounds and the solver supports that status.

Do not turn every non-SAT status into "no plan exists". UNKNOWN and timeout do not prove a problem has no solution.

### 15.4. Sensitivity testing

Vary selected input parameters:

- Increase the number of tasks.
- Reduce resource capacity.
- Change deadlines.
- Add a hard constraint.
- Adjust objective weights.
- Allow or forbid an option.

Observe how SAT/UNSAT status, solve time, and optimal solutions change. This exposes overly sensitive models or missing constraints.

### 15.5. Performance tracking

Record:

- Variable and constraint counts.
- Preprocessing and solving times.
- Decisions, conflicts, or search nodes if provided by the solver.
- Result status.
- Objective value and optimal bound.
- Memory and timeout duration.
- Solver version and configuration.

When comparing two models, use identical data, resource limits, and stopping criteria.

## 16. Common misconceptions

**"SAT and SMT are the same thing."** Not quite. SAT works on Boolean formulas; SMT extends this with theories such as arithmetic, bit-vectors, and arrays.

**"SAT returns the best plan."** Incorrect. Basic SAT only needs to find one satisfying assignment. Optimization requires a model with an objective function.

**"UNSAT means the solver failed to run."** Incorrect. UNSAT concludes no solution exists in the model. UNKNOWN or timeout indicates an inconclusive run.

**"The model returned by a solver is unique."** Incorrect. Multiple models can satisfy the constraints.

**"Adding more constraints always makes the solver faster."** Not always true. Correct, helpful constraints can narrow search; redundant or complexly encoded constraints can increase overhead.

**"Integers and reals are interchangeable."** Incorrect. Value domains and arithmetic semantics differ, so solution sets can change.

**"MaxSAT, OMT, and MILP only differ in name."** Incorrect. They have distinct representations, semantics, and algorithm families.

**"If the solver found a model, the business logic is right."** Incorrect. The solver only solves what was encoded. Missing or misencoded constraints can still yield a valid model that is unusable.

**"A feasible solution is an optimal solution."** Incorrect. Concluding optimality requires proof or the corresponding optimality status under the solver contract.

## 17. Workflow for choosing a model and solver

When starting a new problem, follow these steps:

1. **Clarify the question**: do you only need to know whether a plan exists, or do you need the best plan?
2. **Identify variables**: which values need finding, of what type, and with what domains?
3. **Write hard constraints**: mandatory conditions that must hold.
4. **Classify soft wishes**: which conditions can be violated and at what violation cost?
5. **Choose a model**:
   - Pure Boolean and clauses: consider SAT.
   - Boolean combined with arithmetic or data theories: consider SMT.
   - Boolean with soft preferences: consider MaxSAT.
   - SMT with an objective function: consider OMT.
   - Linear with integer/continuous variables: consider MILP.
   - Scheduling and finite-domain combinatorial constraints: consider CP or CP-SAT.
6. **Encode the model**: name variables, bound domains, and attach provenance to constraints.
7. **Solve small problems first**: check SAT/UNSAT and models by hand.
8. **Run the solver on representative data**: monitor time, memory, and status.
9. **Validate solutions independently**: verify business invariants.
10. **Handle inconclusive outcomes**: UNKNOWN, timeout, or feasible-not-optimal must be surfaced clearly to the application.
11. **Save audit trails**: input data, model version, solver, configuration, and objective for reproducibility.

## Conclusion

SAT checks satisfiability of Boolean formulas. SMT extends models with theories such as integers, reals, bit-vectors, and arrays. Optimization models add an objective function to select the best plan from the feasible solution set.

MaxSAT handles weighted Boolean preferences; OMT optimizes expressions within SMT models; MILP and CP-SAT solve combinatorial optimization classes using their own models and algorithms. Choosing the right tool depends on variable types, constraint forms, objectives, and data scale.

Solution quality starts with model quality. Define variable domains accurately, distinguish hard and soft constraints, avoid missing or redundant conditions, understand SAT/UNSAT/UNKNOWN statuses, and verify models against independent business rules. Only then does a solver become a reliable engine turning declarative descriptions into verifiable plans.
