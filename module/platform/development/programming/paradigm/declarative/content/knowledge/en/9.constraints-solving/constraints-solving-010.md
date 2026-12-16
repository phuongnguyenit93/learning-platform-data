# Business interpretation of solutions and re-validating conditions

A constraint solver returns a variable assignment satisfying the declared model. However, an assignment only becomes an actionable decision when the designer understands what it represents in the business domain and re-checks conditions against real data.

For example, a solver might report that employee ID E17 is assigned to shift S03. That output is meaningful only when the system knows who E17 is, when S03 takes place, whether the employee has valid skills and availability for that shift, whether duration stays within allowed limits, and whether the current schedule has changed since solving began.

Therefore, three questions must be distinguished:

- **Did the solver solve the model?** Does the assignment satisfy the variables, domains, and constraints the solver received?
- **Does the model accurately reflect the business?** Were mandatory rules, units, scopes, and input data represented faithfully?
- **Can the result be used to execute a decision?** Has the result been independently validated, is the data still fresh, and are approvals and persistence steps ready?

This article explains how to turn mathematical results into understandable interpretations, independently re-check hard constraints, evaluate optimization objectives, handle infeasible or inconclusive outcomes, and prepare results before applying them to a real system.

## 1. Mathematical solutions and business decisions

In a CSP, a solution is a value assignment to variables such that domains and all constraints are satisfied. The solver does not inherently know the business meaning of those variables. Meaning comes from the model constructed by the author.

The processing chain can be viewed across four layers:

~~~text
Input data and business rules
          |
          v
Model of variables, domains, constraints, objectives
          |
          v
Solver finds assignment
          |
          v
Independent validator
          |
          v
Business interpretation and decision approval
          |
          v
Apply to business system
~~~

Each layer has a distinct responsibility:

| Layer | Question to answer | Example |
|---|---|---|
| Input data | What facts are used to solve? | Employees, skills, shifts, availability |
| Model | How are facts and rules represented? | Each shift has one qualified person |
| Solution | What values did the solver assign? | E17 assigned to S03 |
| Decision | Can the result be accepted and applied? | Schedule validated, approved, and recorded |

A solver can accurately solve a wrong model. For instance, if the model omits the minimum rest constraint between two shifts, the solver may still find a schedule valid under the remaining constraints yet violating labor regulations. That is a model or data bug, not a solving-algorithm bug.

Therefore, validation must examine both the assignment and the business contract that produced the model.

## 2. Translating variables and values into business language

Variable names in models are often optimized for computation. Business users need clear object names, units, times, and meanings.

### 2.1. Mapping between variables and real entities

Suppose a scheduling model has variables:

~~~text
x[employee_id, shift_id] = 1
~~~

A value of 1 means the employee is assigned to the corresponding shift; 0 means unassigned. When presenting results, do not show only a matrix of 0s and 1s. Map IDs back to meaningful details:

| Model element | Business meaning | Details to display |
|---|---|---|
| employee_id | Employee | Code, name, team, or department |
| shift_id | Shift | Date, start time, end time, location |
| x[e,s] = 1 | Assign employee e to shift s | One assignment line |
| D(e) | Employee's options | Initially eligible shifts |
| Hard constraint | Mandatory condition | Rule and check result |
| Objective value | Objective function value | Cost, time, or penalty score with units |

Mappings should rely on stable identifier keys. Avoid using array element positions as business identities if data ordering can change. If the solver returns 0-based indices, maintain an explicit lookup table mapping indices back to source IDs.

### 2.2. Units and conventions must remain consistent

A number can carry different meanings if units are unclear. For example:

- Duration 4 could mean 4 hours, 4 minutes, or 4 internal time slots.
- Cost 120 could mean thousands of VND, single VND, or penalty points.
- Load 0.8 could mean an 80% ratio or an unnormalized coefficient.
- Timestamps might be stored in UTC yet displayed in local timezone.

When exporting results to reports, state units and conventions explicitly. For schedules, specify timezones, daylight-saving transitions (if any), whether intervals are closed or half-open at endpoints, and how overnight shifts are represented.

For example, two shifts [08:00, 12:00) and [12:00, 16:00) do not overlap under half-open intervals. If the system treats both endpoints as closed, 12:00 could be seen as belonging to both shifts. The model and validator must share the same convention.

### 2.3. Distinguishing absent, unknown, and not applicable

Missing data must not be automatically turned into an arbitrary business value. For example, a skill absent from a profile could mean:

- The employee has not been assessed for the skill yet.
- Data sources have not synced yet.
- That skill does not apply to the employee.
- The employee lacks the skill.

These four cases can dictate different policies. Treating every missing entry as lacking the skill may exclude qualified staff. Treating missing as qualified may create unsafe assignments.

Before solving, normalize data and decide how each state is handled. When presenting results, state key assumptions explicitly instead of masking them behind defaults.

## 3. Running example: interpreting a staff shift schedule

A support center needs to staff three shifts in a day. Each shift requires exactly one person with the right skill.

Input data:

| Employee | Skills | Eligible shifts | Preference |
|---|---|---|---|
| Linh | Triage | S1, S2 | S1 |
| Minh | Triage | S2, S3 | S2 |
| An | Support | S3 | S3 |
| Hoa | Triage, Support | S1, S2, S3 | S1, S2 |

Shifts:

| Shift | Time | Required skill |
|---|---|---|
| S1 | 08:00–12:00 | Triage |
| S2 | 12:00–16:00 | Triage |
| S3 | 16:00–20:00 | Support |

The model uses binary variables x[e,s], equal to 1 if employee e is assigned to shift s.

Hard constraints may include:

1. Each shift has exactly one person.
2. Assigned person must hold the required skill.
3. Assigned person must be available during the shift's time window.
4. One employee cannot work two overlapping shifts.
5. An employee's total duration does not exceed the daily limit.

Model excerpt:

~~~text
For each shift s:
    sum(x[e,s] for every employee e) = 1

For each employee e:
    sum(x[e,s] for every shift s) <= 1

If employee e lacks the required skill for shift s:
    x[e,s] = 0

If employee e is unavailable for shift s:
    x[e,s] = 0
~~~

If every shift lasts four hours and each employee may work at most four hours per day, the one-shift-per-person cap also guarantees the duration limit in this example. In real models, also verify weekly hours, minimum rest, overnight shifts, and special rules.

Suppose the solver returns:

~~~text
x[Linh, S1] = 1
x[Minh, S2] = 1
x[An, S3] = 1

All other x[e,s] = 0
~~~

Interpretation for the manager:

| Time | Task | Assignee | Key checks |
|---|---|---|---|
| 08:00–12:00 | Triage | Linh | Holds Triage skill, available for S1 |
| 12:00–16:00 | Triage | Minh | Holds Triage skill, available for S2 |
| 16:00–20:00 | Support | An | Holds Support skill, available for S3 |

This output is easier to understand than a variable matrix because it shows who works what and when. Even so, a presentation table is only interpretation. It does not replace independent validation.

### 3.1. Explaining why a plan was chosen

If the model optimizes to minimize preference mismatch, explain how scores are computed. For example, each employee-shift pair carries a penalty score:

| Employee | S1 | S2 | S3 |
|---|---:|---:|---:|
| Linh | 0 | 3 | Ineligible |
| Minh | Ineligible | 0 | 2 |
| An | Ineligible | Ineligible | 0 |
| Hoa | 1 | 1 | 2 |

Smaller values represent better matches. The objective can be:

~~~text
minimize sum(preference_penalty[e,s] * x[e,s])
~~~

The plan Linh–S1, Minh–S2, An–S3 has a total penalty of 0. That shows it achieves maximum preference alignment under the provided score table. It does not prove this schedule is best across any other criteria omitted from the model.

### 3.2. Interpreting unchosen options

A value x[e,s] = 0 does not necessarily mean the employee does not want or cannot work that shift. It can be 0 because:

- Insufficient skills.
- Unavailable during that time window.
- Another constraint already assigned the employee to a different shift.
- That option worsened the overall objective.
- The solver picked another solution among multiple equivalent ones.

Reports should distinguish options excluded by hard constraints from options simply not selected in the final solution. Otherwise, readers may mistake an unused option for a forbidden one.

## 4. Independently re-validating hard constraints

After receiving a solution, run a checker on the final assignment. The checker should read raw source data and mapped results, then recompute critical conditions.

Never trust only the "feasible" status flag returned by the solver. That flag means the solver believes the assignment satisfies its model. An independent validator catches data-conversion errors, mapping mistakes, missing constraints, or integration bugs.

### 4.1. Checking completeness and identities

First, confirm:

- Every required decision variable has a value per the result mode.
- Every employee and shift ID exists in the data snapshot used for solving.
- No duplicate IDs or unmappable IDs exist.
- Each assignment appears only once per business key.
- No value falls outside the defined domain.

If the model uses binary variables, verify every value is only 0 or 1. If using integer shift variables, verify values belong to each employee's valid shift set.

### 4.2. Checking exact staffing per shift

For each shift, count assigned staff:

~~~text
for each shift s:
    assigned = all employees e where x[e,s] = 1
    assert count(assigned) = required_staff(s)
~~~

If the rule requires at least two people, the condition is greater than or equal to two. If it requires exactly two, check equality to two. These two rules differ and must match operational policy.

If a shift requires multiple distinct skills, counting total headcount is insufficient. Check counts per skill or verify the assignment set satisfies the capability matrix.

### 4.3. Checking skills and certifications

For each assignment, match task requirements against skill records:

~~~text
for each assignment (employee e, shift s):
    required = required_skills(s)
    actual = valid_skills(e, at = shift_start(s))
    assert required is subset of actual
~~~

Account for certification expiration dates. An employee may have earned a certification that expired by the shift date. If the model uses only a `has_skill` flag without checking effective dates, results can be business-invalid.

Some skills have tiers or scopes. Checking "has skill" must evaluate the right tier and certification type, not just compare skill names.

### 4.4. Checking availability and time overlaps

An employee may be available for one shift yet already assigned to another task at the same time. The validator must check actual time intervals:

~~~text
for each employee e:
    assignments = sort_by_start_time(assignments_of(e))

    for each adjacent pair (a, b):
        assert a.end_time <= b.start_time
~~~

If travel time, handoff, or mandatory rest applies, add the buffer to the check. For instance, if at least 30 minutes of rest is required between shifts:

~~~text
a.end_time + 30 minutes <= b.start_time
~~~

Do not merely check whether two shifts share the same date code. Overnight shifts must be resolved to full timestamps before comparing.

### 4.5. Checking aggregate limits

Some constraints cannot be verified from single assignments alone. Examples:

- Total working hours per day or week.
- Consecutive night shifts.
- Weekend duty counts in a cycle.
- Total labor cost.
- Resource capacity across time intervals.
- Dependent predecessor tasks completed before successor tasks.

The validator must group by the rule's exact scope. If hour limits apply weekly, checking per day individually will miss an overtime week.

### 4.6. Validation table by condition group

| Condition group | How to re-check | Example bugs to catch |
|---|---|---|
| Completeness | Compare variable counts and required deliverables | Unstaffed shift |
| Identity | Check IDs exist and are unique | Employee missing from source |
| Skills | Cross-check skills and certification expiry | Uncertified assignee |
| Availability | Compare against leave and availability windows | Assigned on day off |
| Non-overlap | Compare time intervals | Two shifts at the same hour |
| Minimum rest | Compute gap between consecutive shifts | Rest period too short |
| Aggregate limits | Sum hours, shifts, load, or cost | Exceeding weekly cap |
| Dependencies | Check ordering and prerequisites | Successor runs before predecessor |
| Resources | Compute load at each time point | Capacity exceeded |
| Objective | Recompute objective function | Wrong reported score |

The validator should report per condition rather than returning only a single boolean. When violations are found, identify the exact entity, timestamp, rule, and actual vs. allowed values.

## 5. Separating solution validation from model validation

An independent validator can confirm an assignment satisfies the business rules encoded in the validator. However, if both validator and solver omit the same rule, both may agree on an invalid result.

Therefore, verify at two distinct levels.

### 5.1. Solution validation

Check whether a concrete solution satisfies rules:

- Each shift has enough people.
- Assignees hold required skills.
- No shifts overlap.
- Total hours stay within limits.
- Dependencies and ordering hold.

This validates an already-produced result.

### 5.2. Model validation

Check whether the model faithfully reflects policies and data:

- Were any business rules left out?
- Is a condition hard or soft?
- Is a limit scoped by day, week, or another cycle?
- Are units and time conventions consistent?
- Is any input data missing or late-arriving?
- Do constraint expressions have the right inequality direction?
- Was a one-way implication accidentally used instead of an equivalence?
- Was any variable omitted from a constraint that should govern it?

For instance, the validator confirms every employee has at most one shift per day. Yet the real policy caps total time at 40 hours per week. The validator checked its written rule accurately, but that rule is insufficient to enforce the actual policy.

### 5.3. Avoiding shared bugs between solver and validator

If solver and validator share a single buggy helper function, both sides may accept bad results. For critical conditions, use an independent calculation or an alternative representation to cross-check.

For example, the solver might use linear constraints to cap total hours. The validator can take exported assignments, sum durations per employee with an independent function, and compare against policy limits. Both checks should be reviewed and tested separately.

For small problems, you can enumerate all assignments simply and compare the solution set against the solver. This helps uncover modeling and propagation bugs within small test datasets.

## 6. Reading optimization results properly

An optimization solver typically returns more information than an assignment. Readers must distinguish a feasible solution, the best currently known solution, proven optimality, and search limits.

### 6.1. Feasible does not equal optimal

- **Feasible:** found at least one assignment satisfying hard constraints.
- **Optimal:** the solver proved no better solution exists under the declared objective function.
- **Best known:** the best solution found up to now; optimality may still be unproven.
- **Infeasible:** the solver proved no assignment satisfies the model.
- **Unknown or inconclusive:** the solver stopped due to limits or lacked enough info to conclude.

If the solver times out after finding a valid schedule, that schedule can still be used if policy allows, but must not be reported as proven optimal.

### 6.2. Objective values must include units and breakdown

Suppose the objective is:

~~~text
minimize:
    labor_cost
    + 5 * preference_penalty
    + 20 * overtime_penalty
~~~

The objective value is a weighted sum of components. Showing only "objective = 42" leaves managers unable to tell what 42 represents.

Break it down:

| Component | Value | Meaning |
|---|---:|---|
| Labor cost | 30 | Cost in chosen currency unit |
| Preference mismatch score | 2 | Penalty points |
| Overtime penalty | 0 | No overtime incurred |
| Weighted total | 40 | Value minimized by solver |

State weights and units clearly. Adding money and penalty points without explaining the conversion can mislead users into treating the objective as real monetary cost.

### 6.3. Weighted objectives can obscure trade-offs

A weighted objective allows trade-offs across criteria. For example, lowering cost may give an employee more undesirable shifts. Weights dictate relative priority.

If criteria follow a strict hierarchy, use lexicographic optimization: optimize the top-priority criterion first, then optimize the next criterion while preserving the first criterion's optimal value.

Example ordering:

1. No hard constraint violations.
2. Minimize understaffed shifts.
3. Minimize overtime hours.
4. Minimize cost.
5. Maximize preference alignment.

If understaffed shifts are actually forbidden, that must be a hard constraint rather than an objective. If the business allows understaffing in emergencies, model it with slack variables and very high penalties, and flag the result for approval.

### 6.4. Optimal holds only under the current model and data

An optimal result is only optimal with respect to:

- Declared variables and domains.
- Included hard constraints.
- Chosen objective function and weights.
- Input data at solve time.
- Solver version and relevant execution limits.

It does not prove a plan is best on unmodeled business criteria. If the model lacks a fairness criterion, optimal does not mean the schedule is fair. If input data lacks travel times, optimal does not guarantee an employee can commute in time between two sites.

## 7. Multiple solutions and choosing an acceptable plan

A CSP can have many solutions satisfying hard constraints. An optimization problem can also have multiple solutions tied for the best objective value.

If only one solution is requested, the solver may return the first one found. Search order can vary by solver version, branching strategy, data ordering, or runtime configuration.

Decide whether the business wants:

- Any single valid solution.
- All solutions within limits.
- One optimal solution.
- A list of several good plans for human selection.
- Stability relative to a previously published schedule.

### 7.1. Tie-breakers must be declared

If two schedules share the same cost, add a secondary criterion such as minimizing changes from the prior schedule or rotating weekend duty. Secondary criteria must be stated clearly so users understand why the solver picked schedule A over schedule B.

Do not rely inadvertently on ID order or database row order as a tie-breaker. If that order has no business meaning, results can shift when data is sorted differently.

### 7.2. Stability across re-solves

When re-solving schedules daily, a small data change can reshuffle many employees even if just one new shift is added. If stability is required, add an objective term minimizing changes from the published schedule.

However, never preserve an old schedule at all costs. Safety, skill, rest, and availability constraints must still hold. Stability is usually a soft objective subordinate to hard constraints.

### 7.3. Fairness must be defined concretely

"Fairness" can mean different things:

- Balanced total weekend shifts.
- Evenly distributed overtime hours.
- Rotated night shifts.
- Employees in the same role receiving comparable load.
- Personal preferences respected under a transparent policy.

Minimizing total cost alone does not teach the solver fairness. Choose the metric, comparison group, time window, and exception handling before encoding constraints or objectives.

## 8. When the solver reports infeasible or inconclusive

A no-solution result must be interpreted carefully. At least three situations exist:

1. **Truly infeasible model:** the solver proved no assignment satisfies all hard constraints.
2. **Solution not yet found:** the solver stopped due to timeout, node limit, or resource limits; feasibility remains undetermined.
3. **Invalid data or model:** missing input, type mismatch, initially empty domain, or inconsistent rules.

Do not show all three cases under a single generic message like "cannot generate schedule".

### 8.1. Finding conflict causes

If the solver supports unsatisfiable cores or conflict explanations, use them to locate a subset of constraints causing contradiction. A conflict set helps designers see which conditions cannot hold together.

For example:

- Shift S1 requires certification X.
- Only employee A holds a valid certification X.
- A is unavailable during S1.
- No substitute employee exists.

These facts explain why S1 cannot be filled.

An unsat core is not necessarily the smallest conflict set, nor does it tell which rule to change. It is technical diagnostic evidence; policy relaxation decisions belong to an authorized business owner.

### 8.2. Relax conditions only under approved policy

When a problem is infeasible, never drop a hard constraint automatically just to get a solution. Classify rules:

- Legal, safety, or security conditions: must never be relaxed arbitrarily.
- Contractual or SLA conditions: change only through an approval workflow.
- Operational conditions with exceptions: may use slack variables or emergency mode if policy permits.
- Personal preferences: can be soft constraints if agreed upon.

If slack variables are used, results must show exactly which condition was relaxed, by how much, and who approved it. A solution with approved violations must carry a distinct status and never be reported as fully satisfying all hard constraints.

### 8.3. Unknown is not infeasible

If the solver stops due to limits, it may return unknown, feasible-but-not-proven-optimal, or best-known depending on the API. Reports should include:

- Elapsed runtime.
- Stopping limit hit.
- Whether a feasible solution was found.
- Best objective value found.
- Best bound if provided by the solver.
- Optimality gap if meaningful for the problem type.

This helps users decide whether to use the current solution, allocate more solve time, or adjust the model.

## 9. Checking data freshness before applying a solution

A solution reflects only the data snapshot the solver saw. While solving runs, an employee might request leave, equipment might break, an order might be cancelled, or a resource might be booked by another system.

This is the stale-solution and time-of-check to time-of-use (TOCTOU) problem: conditions true at solve time may no longer hold at execution time.

### 9.1. Version or fingerprint input data

Each solve run should record:

- Snapshot capture timestamp.
- Versions or revisions of source tables.
- IDs of relevant entities.
- Model and rule-set version.
- Solver parameters and configuration.

When preparing to apply a solution, compare current versions with the snapshot. If relevant data changed, re-validation or re-solving may be needed.

### 9.2. Revalidate immediately before commit

Do not validate data only once before invoking the solver. Right before writing a schedule or booking resources, verify mutable conditions:

- Assigned person is still available.
- Certifications remain valid.
- Resources remain free.
- Entities have not been cancelled or changed status.
- Dependencies remain satisfied.
- No new conflicting schedule or reservation was created.

Where possible, use transactions, optimistic concurrency versions, or conditional updates so checking and persisting are protected against concurrent changes.

### 9.3. When data changes, determine the re-solve scope

A change may affect only part of the model or alter the entire solution. Solvers supporting incremental solving can reuse prior state, yet related constraints must still be checked.

For example, an employee cancelling shift S2 might affect only nearby shifts if there are no monthly aggregate limits. However, if the model caps night shifts across the entire month, that change can ripple across many days. Re-solve scope must follow model dependencies, not just the single mutated object.

## 10. From solution to controlled action

Even a validated assignment should not trigger side effects automatically if the system requires approval or carries persistence risk.

An application workflow may look like:

1. Save the solution in draft state.
2. Run the independent validator and store check results.
3. Generate a business-language explanation report.
4. Request authorized approval if policy requires it.
5. Revalidate latest data and versions right before commit.
6. Record the decision using transactions or conditional operations.
7. Publish events via an outbox or reliable messaging mechanism.
8. Monitor outcomes and support rollback or re-solving on failure.

### 10.1. Do not mix solver output with data writes

The solver should return result data. A separate orchestration component handles persisting schedules, creating reservations, or sending notifications.

This separation enables:

- Running dry-runs without mutating production systems.
- Comparing multiple candidate plans before approval.
- Testing the validator without calling external services.
- Controlling transactions, retries, and idempotency.
- Keeping an audit trail of who approved and who applied results.

### 10.2. Idempotency and retry handling

If an apply-schedule request times out, the client might not know whether the schedule was saved. A retry could create duplicate records or repeat notifications without a stable identifier.

Assign a decision_id or application_id to each application attempt. Databases can enforce unique constraints to prevent the same decision from being applied twice unintentionally. If events must be emitted, a transactional outbox keeps state writes and message emission in sync; consumers still need idempotent duplicate handling.

### 10.3. Recording partial success and failure

In distributed systems, not every action completes simultaneously. Some reservations may succeed while another service fails. The system needs clear statuses such as:

- Draft: newly generated solution.
- Validated: confirmed by validator.
- Pending approval: awaiting sign-off.
- Approved: authorized to apply.
- Applying: execution in progress.
- Applied: fully persisted successfully.
- Partially applied: part of the actions succeeded.
- Failed or needs reconciliation: requires error handling or reconciliation.

Never mark an entire decision as Applied just because some operations completed.

## 11. Solution reports must help readers inspect and verify

A useful report does more than list assignments. It must state which data and model produced the solution, the solve status, and whether business checks passed.

A report structure may include:

| Field | Content |
|---|---|
| solution_id | Solve run identifier |
| created_at | Timestamp when solution was created |
| input_snapshot | Data version or fingerprint |
| model_version | Model and rule version |
| solver_status | Feasible, optimal, infeasible, or unknown |
| objective_value | Objective value and component breakdown |
| best_bound / gap | Bound and optimality gap if applicable |
| assignments | Decisions mapped to business entities |
| hard_constraint_checks | Per-rule verification results |
| soft_constraint_scores | Soft criteria and violation levels |
| assumptions | Key input assumptions |
| approval_status | Approval status |
| application_status | System persistence status |

For every violation or warning, include actionable details: which rule, which entity, which timestamp, actual value, and allowed limit.

### 11.1. Explaining conclusions with evidence

A good explanation might state:

- Shift S1 is assigned to Linh because Linh holds a valid Triage certification and is available for the entire shift.
- Shift S2 is assigned to Minh because Minh has the required skill and no overlapping shifts.
- Shift S3 is assigned to An because An holds the Support skill, is available, and has preference penalty 0; Hoa also holds the skill and availability but carries a higher penalty for this shift.
- Total hours per person stay within declared limits.
- The objective reaches 0 under the preference score table.

Distinguish direct facts from data from speculation. If the model lacks a rule explaining why an option was excluded, the report should not fabricate a reason from the final output alone.

### 11.2. Explaining by rule version

If policies change, identical input data can produce different results. Reports must store rule versions and objective configurations to reproduce or explain past decisions.

For audits, it must be possible to trace:

- Which data was used.
- Which rules were active.
- What status the solver returned.
- What the validator checked.
- Who approved.
- Which actions were applied.

## 12. Testing models, validators, and application workflows

Testing must not stop at checking whether the solver returns a solution. Independent test layers are required.

### 12.1. Testing each hard constraint

For each mandatory condition, create at least:

- One valid case.
- One clear violation case.
- One boundary case.
- One missing or undefined data case if possible in practice.

Example for 30-minute minimum rest:

- Prior shift ends 11:30, next shift starts 12:00: valid.
- Prior shift ends 11:45, next shift starts 12:00: violation.
- Overnight shift: verify using full timestamps.
- Timestamp missing timezone: must be rejected or normalized per contract.

### 12.2. Testing the validator with independent synthetic data

Create deliberately crafted assignments:

- One unstaffed shift.
- One shift with two people when only one is needed.
- Underqualified assignee.
- Two overlapping shifts.
- Exceeded weekly hour limit.
- Expired certification used.
- Non-existent IDs in data.

The validator must report the exact violated rule and entity. Test cases where one assignment violates multiple conditions to ensure reporting does not stop at the first error when full diagnostics are intended.

### 12.3. Brute-force testing on small models

With small domains, a simple program can enumerate every assignment. Comparing results with the solver catches discrepancies:

- Solver reports infeasible while brute force finds a solution.
- Solver returns a solution violating a hard constraint.
- Solution set misses solutions when full enumeration is requested.
- Objective function computes differently between the two approaches.

Brute force does not replace large-scale testing, but serves as a valuable oracle for small models.

### 12.4. Testing stopping statuses and optimization

Simulate scenarios where the solver stops in different states:

| Scenario | Expected result |
|---|---|
| Solution found and optimality proved | Report optimal |
| Solution found but timed out before proof | Report feasible or best-known, not optimal |
| Proved no solution exists | Report infeasible |
| Timed out with no solution | Report unknown or equivalent status |
| Multiple solutions tie on objective | Apply declared tie-break or report multiple options |

### 12.5. Testing data changes between solve and apply

Simulate this scenario:

1. Solver generates a schedule from data snapshot V1.
2. An employee requests leave and data moves to V2.
3. The system prepares to apply solution V1.

Expected result: revalidation detects the relevant change and blocks blind application. The system can request a re-solve or route to an exception-approval workflow.

## 13. Common mistakes when interpreting and validating solutions

- **Displaying variable codes without business mapping:** users cannot tell who or which resource a decision affects.
- **Confusing feasible with optimal:** having a valid solution does not mean optimality was proved.
- **Treating the objective as an absolute quality metric:** results are only optimal under declared criteria and weights.
- **Skipping hard-constraint re-validation:** mapping bugs or missing rules can slip through even if the solver reports feasible.
- **Sharing checking logic between solver and validator:** the same implementation bug can make both accept wrong outputs.
- **Ignoring units and timezones:** durations, costs, or intervals can be misinterpreted.
- **Treating the first solution as unique:** the solver may have many alternative solutions.
- **Relaxing hard constraints without approval to get a solution:** outcomes may violate safety, legal, or contractual rules.
- **Applying solutions built on stale data:** conditions changed after solving.
- **Triggering side effects immediately when the solver returns:** makes testing alternatives, approvals, and safe retries hard.
- **Failing to version data and models:** makes explaining or reproducing past decisions impossible.
- **Marking Applied when only partially succeeded:** operational state misrepresents actual outcome.

## 14. Standard workflow from solve to decision

The following sequence suits scheduling, resource allocation, routing, or plan-selection systems:

1. **Snapshot input data.** Record source, version, timestamp, and assumptions.
2. **Build a versioned model.** Record variables, domains, hard constraints, soft constraints, and objective function.
3. **Run the solver.** Save solve status, assignments, objective, bound, and limit metadata.
4. **Map the solution.** Translate internal IDs and values into entity names, times, units, and business actions.
5. **Validate independently.** Run the validator against raw data and mapped assignments; report per condition.
6. **Interpret trade-offs.** Explain objective criteria, assumptions, unchosen options, and remaining uncertainties.
7. **Approve.** Require the proper approver role when policy or risk demands it.
8. **Check latest data.** Revalidate conditions that could have changed since solve time.
9. **Apply under control.** Use transactions, version checks, idempotency, and outboxes appropriately.
10. **Reconcile and audit.** Record actual status, partial errors, versions, and verification evidence.

## 15. Key principles to remember

A solver's solution is an assignment satisfying the model. Turning it into a business decision requires mapping variables back to real entities, preserving units and conventions, independently verifying all hard constraints, and explaining objectives under declared criteria.

A feasible result is not necessarily optimal; an optimal result is only optimal within the current model and data. When the solver reports infeasible or inconclusive, distinguish proof of infeasibility from timeouts or invalid data. Before applying, check data freshness, approval authority, and safe execution guarantees.

**The solver finds the assignment; the validator verifies conditions; the business owner interprets and decides whether to apply.** Keeping these three roles distinct makes results explainable, verifiable, auditable, and reliable to use.
