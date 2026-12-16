# Testing Zero Solutions, Multiple Solutions, and Contradictory Specifications

## 1. Why Test Solution Cardinality?

A declarative specification describes conditions, relationships, rules, or limits that a result must satisfy. Authors often care whether a returned result is valid, yet another crucial question is: how many results satisfy the specification?

A set of constraints may have:

- Zero solutions.
- Exactly one solution.
- Finitely many solutions.
- Infinitely many solutions.
- Solutions that exist, yet the solver cannot reach a conclusion within the current budget.

Each case carries a different meaning. Having no solution may signal a contradictory specification or invalid input data. Multiple solutions may be intentional, or indicate that the specification is missing a deciding condition. A solver timing out does not prove the problem is unsatisfiable.

Testing must verify feasibility, solution count according to business intent, and explainability when a specification cannot be satisfied.

## 2. Do Not Confuse an Empty Query Result with an Infeasible Problem

In SQL, a query returning zero rows usually means only that no record in the current snapshot satisfies the condition:

~~~sql
SELECT id
FROM orders
WHERE status = 'PAID'
  AND total > 1000000;
~~~

An empty result does not prove the schema, constraints, or entire system are contradictory. There may simply be no matching orders yet.

In a constraint problem, a different question is whether any variable assignment exists such that all constraints hold simultaneously.

Example:

~~~text
x is an integer
x >= 10
x <= 20
~~~

This constraint set has solutions even if a queried database table happens to contain no rows satisfying a similar condition.

Always clarify whether you are testing:

- Row count of a query over existing data.
- Number of answers inferred from a knowledge base.
- Number of assignments satisfying a constraint set.
- Number of optimal plans under an objective.

These are different kinds of outcomes.

## 3. Modeling a Problem Using Domains and Constraints

Let D be the valid domain of values for variables, and C be the set of constraints. A solution is an assignment to every variable such that all hard constraints in C hold true.

We can write:

\[
M = \{a \in D \mid \forall c \in C,\ c(a)=true\}
\]

Where M is the set of models/solutions satisfying the specification.

The number of solutions depends on:

- Each variable's domain.
- Data types and units.
- Hard constraints.
- Which variables are considered business decisions.
- How two solutions are distinguished.

If a variable is declared as an integer in the range 1 to 5, the domain has only five values. If the variable is an unbounded real number, the domain can be infinite.

You cannot determine whether there is one or multiple solutions until domains and solution distinction criteria are defined.

## 4. Three Fundamental Cases: Zero, One, and Many

| Solution Count | Terminology | Testing Question |
| --- | --- | --- |
| 0 | Unsatisfiable / infeasible | Which constraints prevent simultaneous satisfaction? |
| 1 | Unique solution | Is the solution unique with respect to business variables? |
| More than 1 | Multiple solutions | Are multiple options intentional or caused by missing constraints? |

If the domain is infinite, the number of solutions can be infinite. If the solver stops due to a timeout, the outcome may be UNKNOWN instead of any of the three conclusions above.

A good test suite needs fixtures for all three cardinalities and at least one case where the solver cannot conclude within limits, if the system handles that state.

## 5. Running Example: On-Call Staff Assignment

A team has three employees: An, Binh, and Chi. One person must be chosen for Monday on-call duty:

- Each shift has exactly one person.
- An cannot work Monday.
- Binh is available.
- Chi is available.

Specification:

~~~text
on_call in {AN, BINH, CHI}
on_call != AN
~~~

Here on_call is a single-valued enum variable, so each assignment already selects exactly one employee. If the model used three Boolean variables selected[AN], selected[BINH], selected[CHI], then a constraint requiring the sum of true variables to equal 1 would be needed.

Two valid solutions:

~~~text
on_call = BINH
on_call = CHI
~~~

This is a multiple-solutions case. If the business rule says any eligible employee is acceptable, multiple solutions are valid. If a single deterministic schedule is needed to send notifications, the specification is missing a selection rule.

Do not label multiple solutions a bug before knowing whether the business contract demands a single option or allows several.

## 6. Satisfiability (Feasibility)

A set of hard constraints is satisfiable if at least one assignment exists that satisfies every constraint.

Example:

~~~text
age >= 18
age <= 65
age is an integer
~~~

There are many solutions. A model such as age = 30 is evidence that the constraint set is satisfiable.

A constraint set is unsatisfiable if no assignment within the declared domain satisfies all constraints.

~~~text
age >= 70
age <= 65
~~~

No number satisfies both conditions simultaneously.

SAT/UNSAT is a conclusion about the model and domain given to the solver. If the domain model misses assumptions or has a wrong schema, the solver can still produce an accurate answer for a model that fails to reflect reality.

## 7. One Model Proves Existence, Not Uniqueness

When a solver returns SAT and an assignment, it provides a witness:

~~~text
age = 30
~~~

That assignment proves at least one solution exists once checked against all constraints.

It does not prove there is only one solution. To verify uniqueness, you must check whether another assignment exists over the business variables.

An API returning only the first solution can mask multiple solutions. Tests must not infer uniqueness simply because a solver returns one model on the first call.

## 8. Multiple Solutions Can Be Valid

A specification may intentionally describe a set of valid choices:

~~~text
meeting_room in {ROOM_A, ROOM_B, ROOM_C}
capacity(meeting_room) >= attendees
has_projector(meeting_room)
~~~

If both ROOM_A and ROOM_C satisfy the rules, both solutions can be valid.

The application may:

- Display all options for a user to choose.
- Pick one option using secondary criteria.
- Optimize cost or distance.
- Retain all solutions for a subsequent planning step.

Do not arbitrarily add constraints to force a single solution when the business genuinely needs alternatives.

## 9. Multiple Solutions Can Also Indicate Missing Constraints

Suppose the business requirement states:

"Select the meeting room closest to the team, with enough seats and a projector."

The specification only states:

~~~text
capacity(room) >= attendees
has_projector(room)
~~~

There is no variable or constraint representing distance. The solver may return every eligible room, but has no way to know what "closest" means.

Multiple solutions in this situation signal missing business intent. You need to add:

- Team location.
- Distance unit.
- Distance function or data.
- Tie-breaking rule when rooms tie on distance.

A specification can only check what it describes. A solver cannot guess missing intent.

## 10. Distinguishing Multiple Technical Models from Multiple Business Outcomes

A solver may introduce auxiliary variables to encode constraints. Two models can differ on auxiliary variables while representing the exact same business decision.

Example:

~~~text
business variable:
  assigned_room = ROOM_A

auxiliary variable:
  route_encoding = 0
~~~

and:

~~~text
business variable:
  assigned_room = ROOM_A

auxiliary variable:
  route_encoding = 1
~~~

If both assignments give the same assigned_room decision, the business may treat them as one outcome.

Therefore, define uniqueness over either:

- The entire model, or
- A projection containing the business decision variables.

If the goal is a unique assignment plan, uniqueness should be checked over the assignment variables, not necessarily over all internal variables.

## 11. Checking Uniqueness via a Second Solve

A general way to verify uniqueness:

1. Solve constraints C and obtain model M1.
2. Create a blocking constraint excluding M1's exact business assignment.
3. Solve C again together with the blocking constraint.
4. If the second solve is UNSAT, the business solution is unique.
5. If the second solve is SAT, at least one other business solution exists.
6. If the second solve is UNKNOWN or TIMEOUT, uniqueness cannot be concluded yet.

Suppose the business variables are x, y, z and the first solution is:

~~~text
x = 2
y = 5
z = RED
~~~

Blocking constraint:

~~~text
x != 2 OR y != 5 OR z != RED
~~~

This constraint requires the next solution to differ on at least one business variable.

If you only block auxiliary variables, the solver can return another model that yields the same business decision.

## 12. Counting All Solutions Can Be Expensive

Checking whether at least two solutions exist only requires finding a second model. Counting every model can be far harder, especially with large or infinite domains.

Levels of questions:

- Does at least one solution exist?
- Do at least two business solutions exist?
- Is there exactly one business solution?
- Are there at most N solutions?
- Exactly how many solutions exist?

Do not count every solution if the contract only asks for uniqueness. Stopping after the second model is usually enough to prove "more than one."

If an exact solution count is needed, define finite domains and resource bounds. For infinite domains, counting requires a different interpretation.

## 13. Underconstrained Specifications

An underconstrained specification allows more behaviors or outcomes than intended.

Example:

~~~text
discount_rate >= 0
~~~

If discount_rate is a real number with no upper bound, every non-negative value is accepted, including 1000.

If business rules only permit discounts from 0% to 30%, the specification is missing:

~~~text
0 <= discount_rate
discount_rate <= 0.30
~~~

Underconstraint is not always a solver bug. It is often a requirements or domain-modeling defect.

## 14. Overconstrained Specifications

An overconstrained specification imposes so many conditions that it eliminates all solutions or eliminates valid options.

Example:

~~~text
temperature >= 20
temperature <= 25
temperature >= 27
~~~

No value satisfies all three conditions.

Overconstraint can arise from:

- Two conflicting requirements.
- Wrong default bounds.
- Inconsistent units.
- Obsolete conditions left behind.
- Constraints applied to the wrong target group.
- An optional condition interpreted as mandatory.

The solver can prove UNSAT, yet extra diagnostics are needed so authors know which part caused the contradiction.

## 15. Direct and Indirect Contradictions

Direct contradictions are easy to spot:

~~~text
x > 10
x <= 10
~~~

Indirect contradictions can span multiple relations:

~~~text
A requires B
B requires C
C excludes A
A must be true
~~~

There is no valid choice of A/B/C satisfying all rules.

An assignment example:

~~~text
An must work Monday.
An is unavailable Monday.
~~~

However, contradictions can be buried inside data:

~~~text
An is available Monday and unavailable Tuesday through Friday.
An is unavailable Monday through Friday.
~~~

The two availability statements about Monday conflict directly; the remaining clauses show how conflicts can emerge from combining multiple data sources or policies.

Tests need both simple examples and contradictions arising from combining several constraints.

## 16. Distinguishing Hard Constraints and Soft Constraints

Hard constraints must be satisfied. Soft constraints express preferences that may be violated at some penalty.

Example on-call schedule:

Hard:

~~~text
An cannot work Monday.
Each shift has exactly one person.
~~~

Soft:

~~~text
Prefer not to assign the same person on consecutive days.
Prefer fewer total shifts for An.
~~~

If soft constraints are treated as hard constraints, the system may report no solution even though the business allows less-than-ideal schedules.

Soft constraints are usually modeled as penalties or objectives. Priorities and comparison rules among alternatives must be published.

## 17. Feasibility vs. Optimization

Feasibility asks whether any plan exists that satisfies hard constraints.

Optimization asks which valid plan minimizes or maximizes an objective.

Example:

~~~text
Hard:
  room.capacity >= attendees
  room.has_projector = true

Objective:
  minimize distance(team_location, room)
~~~

If no room satisfies the hard constraints, the problem is infeasible. If valid rooms exist, yet the objective can decrease indefinitely without reaching a minimum, the optimization problem can be unbounded or lack an optimum depending on the domain.

If several plans achieve the best objective value, there are multiple optimal solutions even though optimization succeeded.

## 18. Feasible, Optimal, Unbounded, and Infeasible

For optimization problems, distinguish:

| Status | Meaning |
| --- | --- |
| Feasible | At least one solution satisfies all hard constraints |
| Optimal | Best objective value has been found and proven |
| Feasible but not proven optimal | A valid solution exists, optimality is not yet proven |
| Infeasible | No solution satisfies hard constraints |
| Unbounded | Objective can improve without bound in the optimization direction |
| Unknown/timeout | Insufficient evidence to conclude |

A solver finding a good incumbent before a timeout does not mean optimality has been proven. The API should return both the solution and proof status if callers need quality guarantees.

## 19. Variable Domains Are Part of the Specification

Two identical constraint sets can lead to different conclusions if variable domains differ.

Example:

~~~text
x > 0
x < 1
~~~

If x is a real number, infinitely many solutions exist. If x is an integer, no solution exists.

Similarly:

~~~text
quantity >= 1
quantity <= 3
~~~

If quantity is an integer, three values exist. If real, infinitely many values exist.

Always declare:

- Integer, real, decimal, Boolean, enum, or string.
- Finite or infinite domain.
- Min/max bounds.
- Units.
- Nullability.
- Rounding and overflow rules when arithmetic is involved.

## 20. Checking Units and Data Types

Constraints can appear contradictory due to mismatched units:

~~~text
distance <= 5
distance is measured in kilometers
~~~

Another data source supplies distance in meters. Without normalization, 4000 might be interpreted as 4000 km instead of 4 km.

Comparisons require compatible dimensions:

- Meters and kilometers can be converted.
- Kilograms and grams can be converted.
- Money in USD vs. VND cannot be converted with a fixed constant if point-in-time exchange rates are required.
- Duration and Instant cannot be compared directly.

A type checker should catch mismatches before the solver runs. Tests must include unit conversions and boundary values.

## 21. Null, Missing, and Value Domains

A variable may:

- Be required to have a value.
- Have a null value.
- Be omitted from input.
- Carry a default value.

These are distinct cases.

For example, if age is missing, you cannot automatically treat age = 0 unless the schema specifies that.

In SQL, predicates on NULL can produce UNKNOWN. In constraint solvers, null may be modeled as a distinct domain value or via a Boolean presence variable.

The specification must clarify:

- Does null belong to the domain?
- Is missing rejected during validation?
- Does a constraint apply when the field is absent?
- Is unknown treated as false, invalid, or a separate state?

## 22. Arithmetic Constraints and Boundaries

Boundary mistakes often cause missing solutions or infeasibility:

~~~text
age > 18
~~~

differs from:

~~~text
age >= 18
~~~

Similarly:

- Closed intervals [a, b].
- Open intervals (a, b).
- Half-open intervals [a, b).
- Integers vs. reals.
- Integer division vs. decimal division.
- Overflow and precision.

Tests should include values just below, equal to, and just above each boundary.

## 23. Relational and Cardinality Constraints

Many specifications constrain not just one variable, but relationships across variables:

~~~text
start_time < end_time
employee != reviewer
sum(allocated_hours) <= weekly_capacity
exactly_one(selected_option)
~~~

Cardinality operators must be defined:

- At least one.
- At most one.
- Exactly one.
- At least N.
- At most N.

For instance, exactly_one generally equals at least one and at most one. Writing only at_most_one leaves choosing nobody valid.

In the expression exactly_one(selected_option), selected_option refers to a set of Boolean variables, each indicating whether an option is enabled.

Tests should cover 0, 1, and 2 selected elements to catch missing conditions.

## 24. Example of a Contradictory Assignment

Suppose three employees An, Binh, and Chi can cover a shift. Specification:

~~~text
on_call in {AN, BINH, CHI}
on_call != AN
on_call != BINH
on_call != CHI
~~~

on_call is a single-valued enum variable. Three exclusion conditions remove every domain value, leaving no assignment.

Zero solutions.

This is a genuine contradiction between the domain and the conditions, not because the solver did not search long enough.

## 25. Example of Multiple Assignment Solutions

If we only have:

~~~text
on_call in {AN, BINH, CHI}
on_call != AN
~~~

then:

~~~text
on_call = BINH
on_call = CHI
~~~

are both valid.

If the system requires one choice, add a criterion:

~~~text
prefer employee with fewer assigned shifts
~~~

or a stable tie-breaking rule. Do not rely on incidental collection ordering to produce an apparently unique outcome.

## 26. Example of a Missing Fairness Constraint

Suppose 5 shifts must be assigned across 3 employees. The specification only requires:

~~~text
each shift has exactly one employee
employee is available for assigned shift
~~~

One valid solution could give all 5 shifts to An. Another splits them 2-2-1.

If the business requires fair distribution, fairness must be modeled explicitly:

- Shift count difference between employees does not exceed 1.
- Or minimize the maximum shift count.
- Or minimize total deviation from the mean.

"Fairness" must be translated into a testable rule. If left only in prose, the solver cannot enforce it.

## 27. From Specification to Cardinality Test Cases

A minimal test suite:

| Fixture | Expectation | Purpose |
| --- | --- | --- |
| Empty domain or conflicting constraints | 0 solutions | Test infeasibility |
| One permitted choice | 1 solution | Test uniqueness |
| Two permitted choices | Multiple solutions | Test ambiguity/cardinality |
| Objective with two tied options | Multiple optimal solutions | Test ties |
| Solver budget too low | Unknown/timeout | Avoid confusing with UNSAT |

Each fixture should clarify whether it counts full models or projected business outcomes.

## 28. Testing for Omitted Constraints

A specification can yield a solution that is invalid in the real business because a rule was never included.

Example:

~~~text
employee is available
shift has exactly one employee
~~~

If you forget the constraint that an employee cannot take two overlapping shifts, the solver can still produce an unworkable schedule.

Ways to detect omissions:

- Domain checklists with subject-matter experts.
- Test cases violating each key rule.
- Mutation testing: temporarily remove a constraint and check whether tests detect it.
- Comparison against an independent oracle.
- Checking invariants on every returned solution.

Mutation testing is especially effective at spotting test suites insensitive to a removed constraint.

## 29. Testing Inverted Constraints or Wrong Operators

A common error is writing:

~~~text
age <= 18
~~~

when the requirement is:

~~~text
age >= 18
~~~

Or using OR instead of AND:

~~~text
has_license OR age >= 18
~~~

instead of:

~~~text
has_license AND age >= 18
~~~

Tests need inputs where the two expressions produce different results. A fixture where both sides are true will not catch an AND/OR mistake.

Create intentional boundary cases and counterexamples to separate nearly identical formulations.

## 30. SAT, UNSAT, and UNKNOWN

Solvers typically return a status:

| Status | Meaning | Action |
| --- | --- | --- |
| SAT | Found a model satisfying constraints | Validate model and cardinality if needed |
| UNSAT | Proven no model exists | Analyze conflicting constraints |
| UNKNOWN | Could not conclude | Check reason, increase budget, or change approach |
| TIMEOUT | Time budget exceeded | Do not conclude SAT/UNSAT |
| ERROR | Invalid input/theory or solver failure | Fix model or handle error |

Some APIs use names like FEASIBLE, INFEASIBLE, OPTIMAL, or custom statuses. Read the specific solver's contract.

Never turn a timeout into UNSAT. Neither should a temporary incumbent model be treated as proven optimal.

## 31. Unsat Cores Help Locate Contradictions

When a constraint set is UNSAT, a solver may return an unsat core: a subset of constraints that is still sufficient to prove contradiction.

Example:

~~~text
C1: age >= 18
C2: age <= 65
C3: age < 16
C4: name is not empty
~~~

An unsat core might be:

~~~text
C1: age >= 18
C3: age < 16
~~~

C2 and C4 are unnecessary to prove this contradiction.

An unsat core narrows the investigation area. However, a core is not necessarily minimal and does not explain business meaning by itself.

## 32. Minimal Unsatisfiable Subset

A Minimal Unsatisfiable Subset (MUS) is an UNSAT set of constraints where removing any single constraint makes the remaining set SAT.

An MUS is useful for finding an inclusion-minimal conflicting group of conditions.

Minimal does not necessarily mean smallest overall by element count. Multiple distinct MUSes may exist.

Computing an MUS can be expensive. For large systems, starting from an unsat core is usually more practical, then shrinking further if needed for diagnostics.

## 33. Constraint Labels and Diagnostics

To explain results, tag each constraint with an ID and source:

~~~text
C-AVAIL-01
  employee An is unavailable on Monday
  source: schedule.dsl:12

C-REQUIRED-02
  Monday shift must be assigned to An
  source: staffing-policy.dsl:8
~~~

When the solver reports UNSAT, diagnostics can display:

~~~text
No valid schedule exists.

Conflicting constraints:
  C-AVAIL-01
  C-REQUIRED-02

Review availability and mandatory assignment rules.
~~~

Do not return just "invalid input" if the system can identify the conflicting constraint group.

## 34. Assumption Literals and Scenario-Based Checks

One way to structure a model is attaching optional constraints to assumption literals:

~~~text
if scenario_A:
  enforce C1

if scenario_B:
  enforce C2
~~~

The solver can be invoked under different assumptions without rebuilding the entire model.

This technique is useful for testing:

- Per-tenant rules.
- Day-specific policies.
- Optional conditions.
- Feature flags.
- What-if scenarios.

Diagnostics can pinpoint which assumption flips the model from SAT to UNSAT.

## 35. Relaxation: Loosening Constraints to Find Alternatives

When a problem is UNSAT, users may want to know which condition must be dropped or relaxed to obtain a solution.

Example:

~~~text
max_hours_per_employee = 20
required_total_hours = 100
available_employees = 4
~~~

If each person works at most 20 hours, total capacity is only 80 hours. Options may include:

- Raising max_hours.
- Adding employees.
- Reducing required_total_hours.

Relaxations must be proposed explicitly with associated costs or priorities. Never silently drop hard constraints just to return a solution and report success.

## 36. Soft Constraints and Weighted Optimization

A model can minimize total penalty:

~~~text
minimize:
  10 * consecutive_shifts
  + 5 * weekend_assignments
  + 2 * preference_violations
~~~

Weights express priority. However, weighted sums can obscure policy priorities if scaling is not carefully designed.

An alternative is lexicographic optimization:

1. Minimize high-priority violations.
2. Lock in the best result at priority 1.
3. Minimize violations of the next priority.

Tests must verify both feasibility and objectives/priorities, not merely whether the solver returns an assignment.

## 37. Testing Multiple Optimal Solutions

There may be many feasible solutions with only one optimal solution, or multiple solutions tying at the optimum.

Example:

~~~text
minimize travel_distance
~~~

Two rooms are both 100 meters away from the team. Without tie-breaking, both are optimal.

If the application needs a stable choice, you can:

- Return all optimal solutions.
- Add a meaningful secondary business criterion.
- Sort by a stable ID after determining the optimal set.

Never pretend the first solution returned by the solver is unique or better than the other optimal ones.

## 38. Brute-Force Testing on Small Domains

For small domains, you can enumerate every assignment and check constraints directly:

~~~text
for each assignment in finite_domain:
  if every_constraint_is_true(assignment):
    collect assignment
~~~

Brute-force outcomes serve as an oracle for the solver:

- Brute force finds 0 solutions -> solver must be UNSAT.
- Brute force finds 1 solution -> solver must be SAT and uniqueness check must be UNSAT.
- Brute force finds multiple solutions -> solver must be SAT and uniqueness check must be SAT.

This method is particularly effective for small models, intricate logic, or compilers translating a DSL into solver inputs.

Do not use brute force on large or infinite domains. Use an appropriate solver and property tests instead.

## 39. Property-Based Testing for Constraints

Property-based testing generates many inputs or assignments to verify invariants.

Examples:

- Every returned schedule assigns exactly one person per shift.
- No employee is assigned when unavailable.
- Total hours do not exceed the limit.
- No overlapping shifts belong to the same employee.
- Every returned solution satisfies all hard constraints.

If the solver returns multiple models, checking each model through an independent evaluator catches encoding bugs.

Generators should also produce empty domains, boundaries, duplicates, missing data, and interacting constraints.

## 40. Metamorphic Testing

Metamorphic testing checks relationships across runs rather than comparing only against a single fixed output.

Examples:

- Adding a redundant constraint does not alter the solution set.
- Narrowing a variable domain cannot enlarge the solution set.
- Relaxing a hard constraint cannot shrink the solution set.
- Adding an auxiliary variable does not affect the business projection if modeled properly.
- Consistently renaming variables does not alter the result.
- Reordering constraint declarations does not change semantics.

These properties are useful for testing compilers, normalizers, and solver adapters.

## 41. Mutation Testing for Specifications

Mutation testing intentionally introduces small defects in the model:

- Deleting a constraint.
- Replacing AND with OR.
- Replacing >= with >.
- Reversing an implication.
- Dropping a domain bound.
- Turning a hard constraint into a soft constraint.
- Removing a uniqueness rule.

A good test suite should detect mutations that alter business behavior.

If removing the "employee unavailable" constraint still leaves all tests passing, the suite likely lacks a case for an unavailable employee.

Not every mutation must be caught: a constraint might be redundant. Analyze whether a surviving mutation actually alters semantics.

## 42. Differential Testing Between Solver and Evaluator

If a DSL compiles to an SMT/SAT/CP model, you can write a reference evaluator for small domains:

~~~text
DSL source
   |                  |
   v                  v
Reference evaluator   Solver compiler
   |                  |
   v                  v
Expected models       Solver models
   |                  |
   +--------+---------+
            |
            v
       Compare projections
~~~

Compare on the business projection to avoid treating auxiliary variables as distinct decisions.

If the solver finds a model that fails the evaluator, there may be a bug in:

- Parser.
- Name resolution.
- Type conversion.
- Constraint encoding.
- Domain bounds.
- Null handling.
- Solver adapter.

## 43. Testing SQL Queries and Constraints Separately

SQL SELECT returns a relation that may have zero or many rows. Constraints check a set of conditions over variable domains. Do not use the row count of a query to conclude the model count of a constraint system.

SQL also has schema constraints:

- PRIMARY KEY.
- UNIQUE.
- FOREIGN KEY.
- CHECK.
- NOT NULL.

They govern data written to the database under database semantics. They do not necessarily describe an entire assignment search problem like SAT/SMT/CP.

For example, CHECK can reject an invalid row, whereas a solver finds a new assignment satisfying multiple inter-variable relations.

## 44. SQL NULL and CHECK Constraints

In SQL, CHECK expressions generally reject a row only when the condition evaluates to FALSE; UNKNOWN caused by NULL may be permitted depending on the standard/database semantics. Thus:

~~~sql
CHECK (age >= 18)
~~~

does not necessarily forbid age from being NULL.

If age must have a value, add NOT NULL:

~~~sql
age INTEGER NOT NULL CHECK (age >= 18)
~~~

Schema testing should cover:

- Valid values.
- Below-boundary values.
- NULL.
- Missing fields during insert.
- Duplicate keys.
- Foreign key violations.

Do not assume CHECK equals a two-valued Boolean constraint without considering NULL.

## 45. UNIQUE Is Not the Same as Requiring Only One Model

A UNIQUE constraint on a column or column group ensures stored rows do not duplicate according to database rules.

It does not guarantee a scheduling problem has only one valid plan.

Example table:

~~~sql
CREATE TABLE employee (
    employee_id INTEGER PRIMARY KEY,
    email TEXT UNIQUE
);
~~~

The table can hold thousands of employees as long as emails do not collide. That differs from requiring a solver to find exactly one assignment for a shift.

Clarify whether uniqueness refers to:

- A field's values.
- A relation's key.
- Row count in a query result.
- Model count of a constraint system.
- Number of distinct business decisions.

## 46. Java Predicates and Result Counts

Java Streams can filter collections:

~~~java
List<Employee> eligible = employees.stream()
    .filter(Employee::isAvailable)
    .toList();
~~~

An empty list means no element in the current collection satisfies the predicate. Multiple elements mean multiple candidates.

If the business requires exactly one candidate, check cardinality explicitly:

~~~java
if (eligible.isEmpty()) {
    throw new NoEligibleEmployeeException();
}

if (eligible.size() > 1) {
    throw new AmbiguousAssignmentException();
}

Employee selected = eligible.get(0);
~~~

Do not use findFirst to hide multiple candidates if collection ordering is not a published tie-breaker.

Java Predicates only evaluate conditions on individual objects; they do not solve a coupled constraint system across multiple variables.

## 47. Logic Programming and Multiple Answers

In logic programming, a query may have:

- No proof/answer.
- One answer.
- Multiple answers.

Example relation:

~~~prolog
eligible(anna).
eligible(binh).
eligible(chi).
~~~

Query:

~~~prolog
?- eligible(Person).
~~~

can yield multiple solutions as the engine backtracks.

Having no answer might mean a fact has not been declared or rules cannot derive a conclusion. Under an incomplete knowledge base, that does not automatically prove the proposition false in the real world.

Distinguish failure to prove from proof of falsehood if the system uses an open-world assumption.

## 48. SAT/SMT/CP Solvers and Model Enumeration

Solvers can support:

- SAT: finding Boolean assignments.
- SMT: solving formulas with arithmetic, bit-vectors, arrays, or other theories.
- Constraint Programming: solving finite-domain variables and combinatorial constraints.
- Optimization solvers: finding optimal solutions under an objective.

To enumerate multiple solutions, a common workflow is:

1. Solve to find the first model.
2. Record the business projection.
3. Add a blocking constraint excluding that projection.
4. Solve again.
5. Repeat until UNSAT, solution limit reached, or budget exhausted.

If stopped due to a limit, the outcome is "found at least N solutions," not "only N solutions exist."

## 49. Testing Enumeration Limits

An API may return at most 20 options to avoid oversized payloads.

Results must distinguish:

- 0 solutions and proven UNSAT.
- 1 solution and proven unique.
- Found 20 solutions, more may exist.
- Found 20 solutions and solver proved no more exist.
- Stopped due to timeout after finding 7 solutions.

Do not report the number of solutions returned on a page as the total solution count when enumeration was capped.

## 50. Testing Determinism and Tie-Breaking

If the system needs one result, the selection rule must be stable:

- Business priority order.
- Explicit objective.
- Tie-break by ID or contracted order.
- Version of input data.

Do not rely on:

- HashMap iteration order.
- Thread scheduling order.
- Arbitrary order in which the solver returns models.
- Process execution time.

Tests should run multiple times with the same inputs and verify results per contract. When any valid solution is permitted, tests should assert validity rather than forcing one specific assignment.

## 51. API Testing and Caller Notifications

Callers need meaningful status responses:

~~~json
{
  "status": "UNSAT",
  "solutionCount": 0,
  "diagnostics": [
    "C-AVAIL-01 conflicts with C-REQUIRED-02"
  ]
}
~~~

Multiple solutions case:

~~~json
{
  "status": "MULTIPLE",
  "solutionsFound": 2,
  "exhaustive": false
}
~~~

These are illustrative payloads. Real APIs must distinguish solutionsFound from total count and exhaustive status.

Do not return HTTP 200 with the exact same empty object for every scenario if callers need to distinguish no-match, UNSAT, timeout, and invalid input.

## 52. Classifying Errors for Proper Handling

| Category | Meaning | Action |
| --- | --- | --- |
| Empty query result | Snapshot has no matching rows | May be a normal outcome |
| UNSAT | No assignment satisfies constraints | Analyze contradictions |
| Multiple solutions | Multiple valid assignments exist | Accept, prompt further, or optimize |
| Underconstrained | Missing rules relative to intent | Add domain rules |
| Invalid model | Wrong source/schema/types | Fix specification or data |
| UNKNOWN/TIMEOUT | Inconclusive | Adjust budget or solver |
| Infeasible optimization | No solution meets hard constraints | Review hard rules |
| Unbounded objective | Objective improves indefinitely | Add bounds or review objective |

Clear classification prevents silently relaxing constraints or picking an arbitrary solution when the system encounters errors.

## 53. Investigation Workflow When Zero Solutions Exist

A practical workflow:

1. Verify domains and types of all variables.
2. Verify the input snapshot/version.
3. Check which constraints are enabled per scenario.
4. Run the solver and confirm UNSAT rather than UNKNOWN.
5. Extract an unsat core if supported.
6. Map constraints back to source locations and owners.
7. Check units, nulls, boundaries, and default data.
8. Discuss hard/soft requirements with the domain owner.
9. Experiment with relaxations on a copy of the model to assess impact.
10. Update source under review and add a regression test.

Never fix production by deleting a constraint directly just to "get a solution."

## 54. Investigation Workflow When Multiple Solutions Exist

When solution count exceeds expectations:

1. Decide whether uniqueness applies to the full model or business projection.
2. Retrieve two different solutions and compare business variables.
3. Identify unconstrained variables or overly broad domains.
4. Check whether optional constraints were skipped.
5. Verify objectives and tie-breakers.
6. Ask the domain owner whether multiple alternatives are acceptable.
7. If a single option is needed, add selection rules.
8. Add tests proving no unintended ambiguity remains.

Do not add arbitrary constraints just to force the solver to emit one model.

## 55. End-to-End Example: Testing an On-Call Schedule

### Specification

~~~text
Employees = {AN, BINH, CHI}
Days = {MON, TUE}

For each day:
  assign exactly one employee.

Availability:
  AN unavailable MON.
  AN available TUE.
  BINH available MON and TUE.
  CHI available MON and TUE.

No employee works both days.
~~~

### Constraint Representation

~~~text
availableEmployees[MON] = {BINH, CHI}
availableEmployees[TUE] = {AN, BINH, CHI}

assigned[day] in availableEmployees[day]
assigned[MON] != assigned[TUE]
~~~

Each assigned[day] is a single-valued enum variable, inherently representing exactly one employee for that day. Each day's variable domain is the set of employees available that day.

### Case A: Multiple Solutions

Valid schedules include:

~~~text
MON = BINH, TUE = CHI
MON = CHI, TUE = BINH
~~~

Expectations:

- SAT.
- At least two business solutions.
- If the policy has no tie-breaker, return status MULTIPLE.

### Case B: Zero Solutions

In fixture B, replace Monday's eligible employee set with an empty set:

~~~text
availableEmployees[MON] = {}
~~~

No employee can cover Monday, so no valid assignment exists for that day.

Expectations:

- UNSAT.
- Diagnostics point to the relevant availability constraints.

### Case C: Exactly One Solution

In fixture C, set eligible employee sets to:

~~~text
availableEmployees[MON] = {BINH}
availableEmployees[TUE] = {CHI}
~~~

Then the unique schedule is:

~~~text
MON = BINH
TUE = CHI
~~~

Expectations:

- SAT.
- Adding a blocking constraint on assigned[MON] and assigned[TUE] makes the second solve return UNSAT.
- The business solution is unique.

### Case D: Solver Timeout

To test the API contract deterministically, use a solver adapter simulating TIMEOUT/UNKNOWN status. In a separate integration test, you can run a large model with a low time budget, though you cannot assume every run must time out because the solver may reach a conclusion early.

Expectations:

- UNKNOWN or TIMEOUT per API.
- Must not report UNSAT.
- If an incumbent exists, distinguish feasible solutions from optimality proof.

## 56. Testing Specification Changes Across Versions

When constraints change:

- Record the source version.
- Record the schema/domain data version.
- Record solver and encoding versions if they affect results.
- Re-run SAT/UNSAT/MULTIPLE fixtures.
- Compare business projections of solutions.
- Inspect unsat cores and diagnostics.
- Document hard/soft constraint changes.

A tiny change such as changing <= to < can eliminate solutions right at a boundary. Regression suites must retain boundary values to catch this.

## 57. Logging and Data Protection

Diagnostics are helpful, yet models can contain sensitive data:

- Salaries.
- Work schedules.
- Addresses.
- Account numbers.
- Health conditions or personal information.

You should log:

- Model ID and version.
- Constraint ID.
- Solver status.
- Runtime and resource usage.
- Source location.
- Hash or reference to input snapshot.

Log variable values only when necessary and permitted. Unsat cores can often be shared more safely than full models, though constraint names may still reveal internal rules.

## 58. Review Checklist for Solution Testing

Before accepting a specification, ask:

- Are the domains of all variables clear?
- Are hard and soft constraints separated?
- Are solutions distinguished by the full model or business projection?
- Are there fixtures for 0, 1, and multiple solutions?
- Is there a case for multiple optimal solutions?
- Have underconstraint and overconstraint been checked?
- Have direct and indirect contradictions been tested?
- Are boundary, null, missing, unit, and type tests present?
- Are SAT, UNSAT, UNKNOWN, TIMEOUT, and ERROR distinguished?
- Is there a uniqueness check using blocking constraints?
- Are unsat cores or source-located diagnostics provided?
- Are there tests that drop constraints or invert operators?
- Is there a brute-force oracle for small domains?
- Are property, metamorphic, and differential tests present?
- Does the API distinguish empty results from infeasibility?
- Does enumeration state clearly whether results are exhaustive or capped?
- Does optimization distinguish feasible from optimal?
- Do regression suites track model and input versions?

## Conclusion

Testing declarative specifications must confirm not only whether a solution satisfies the rules, but also how many solutions exist and what that cardinality means. Zero solutions can indicate a true contradiction, a misdeclared domain, or unsuitable input data. Multiple solutions can be a valid outcome, a symptom of missing constraints, or tied optimal alternatives.

Define variable domains, hard/soft constraints, and business decision variables before testing. Use the first model to prove existence, blocking constraints to verify uniqueness, unsat cores to investigate contradictions, and property/mutation/differential tests to detect omitted or misencoded constraints. Clearly distinguish UNSAT from UNKNOWN/TIMEOUT, feasibility from optimization, and empty query results from constraint inconsistency. Doing so ensures the system returns accurate, explainable results without hiding specification ambiguity.
