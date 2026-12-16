# Hard constraints, soft preferences, and trade-offs between objectives

In constraint programming, a model often contains many conditions that must be satisfied simultaneously. Some conditions are mandatory: a work schedule must have enough staff on duty, a room cannot host two meetings at the same time, and employees must have minimum rest time. Other conditions merely express preferences: an employee prefers morning shifts, meetings should sit close to attendees' working hours, and workload should be shared evenly.

If all conditions are treated alike, a solver may produce unusable results or fail to know what to trade off when preferences conflict. Therefore, a model must distinguish **hard constraints** that define valid solutions from **soft constraints** that evaluate which valid solutions are preferable. When multiple objectives exist, the designer must also specify how to compare them: using a weighted sum, priority ordering, or a Pareto solution set.

## 1. Problems with a solution space and evaluation criteria

Consider scheduling three employees into two shifts: morning and evening. Each shift needs exactly one person; one employee cannot work both shifts; the assigned person must have suitable skills and cannot be scheduled on a shift they requested off. Beyond mandatory rules, employees may indicate preferred shifts and the manager wants a fair distribution.

A constraint model typically has three components:

1. **Decision variables:** the values the solver needs to find, e.g., `assigned[employee, shift]` indicating which employee is assigned to which shift.
2. **Domains and constraints:** the allowed values and relationships that must hold.
3. **Objective:** a measure used to rank valid solutions, if the problem includes optimization.

Let `D` be the set of all assignments within variable domains. Each hard constraint `H_i(x)` is a true/false proposition. The feasible solution set is:

\[
F = \{x \in D \mid H_i(x)=\mathrm{true}\;\text{for all }i\}.
\]

The solver must first find \(x\) in \(F\). If we need to pick the best solution, we use penalty functions or soft objectives to compare elements within \(F\). This is a critical boundary: hard constraints determine whether a plan is valid; soft preferences determine which valid plan is preferred.

## 2. Hard constraints define what must never be violated

Hard constraints represent laws, resource limits, or safety conditions that every accepted solution must satisfy. In scheduling, for example:

- Each shift has exactly one qualified employee.
- Each employee is assigned at most one shift per day.
- Employees cannot be scheduled during requested leave.
- Employees must hold the required certification for the shift type.
- The rest interval between two consecutive shifts must meet the regulated minimum.

If a model has only hard conditions, the problem is a feasibility problem. The solver needs to find an assignment satisfying all conditions; ranking solutions is unnecessary if the application does not require it.

For example, mandatory conditions can be described in pseudocode:

```text
for each shift:
    exactly_one(assigned[employee, shift]
                where employee is qualified)

for each employee:
    sum(assigned[employee, shift] for shift in shifts) <= 1

for each unavailable employee-shift pair:
    assigned[employee, shift] = 0
```

This describes relationships and limits, not a step-by-step shift assignment procedure. The solver is free to choose which variable to try first, which value to try first, and how to propagate constraints, as long as the result obeys the model.

## 3. Soft preferences describe what is desirable

A soft preference is a condition the system tries to satisfy, but is allowed to violate if satisfying it prevents meeting other objectives or hard constraints.

In scheduling, for example:

- Employees want to work morning or evening shifts.
- Employees want to avoid two consecutive night shifts.
- The schedule should balance weekend shifts across everyone.
- Changes relative to the published schedule should be minimized.
- Travel time between two work locations should be reduced.

Each soft preference needs a way to measure the degree to which it is unmet. For a binary preference, we can define:

\[
p_j(x)=
\begin{cases}
0 & \text{if preference }j\text{ is satisfied},\\
1 & \text{if preference }j\text{ is violated}.
\end{cases}
\]

For graded preferences, the penalty function can be waiting minutes, deviation from desired shift counts, or workload imbalance. The larger the penalty value, the less preferred the plan is on that criterion.

Crucially, a soft preference still must be stated precisely. "The schedule should be fair" is not enough for a solver to compute; fairness must be defined by shift count, working hours, weekend shifts, deviation from the mean, or another metric.

## 4. Example model combining hard and soft

Suppose there are three employees `An`, `Binh`, `Chi` and two shifts `Morning`, `Evening`. Each shift needs one person; each person works at most one shift. An and Binh both prefer the morning shift, while Chi prefers the evening shift. Preferences can conflict because there is only one slot in each shift.

Pseudocode of the model:

```text
decision variable:
    assigned[e, s] in {0, 1}

HARD:
    assigned[An, Morning]
  + assigned[Binh, Morning]
  + assigned[Chi, Morning] = 1

    assigned[An, Evening]
  + assigned[Binh, Evening]
  + assigned[Chi, Evening] = 1

    for each employee e:
        assigned[e, Morning] + assigned[e, Evening] <= 1

SOFT:
    penalty_an_morning = 1 - assigned[An, Morning]
    penalty_binh_morning = 1 - assigned[Binh, Morning]
    penalty_chi_evening = 1 - assigned[Chi, Evening]
```

Hard constraints ensure both shifts are staffed and nobody works two shifts. Three soft expressions measure unmet preferences. Because An and Binh both want the morning shift yet it has only one spot, at least one of those two preferences must be violated. The solver cannot satisfy all desires simultaneously; the model must specify an acceptable trade-off.

If each preference has a weight, we can minimize total penalty. If An's preference is twice as important as Binh's, corresponding weights can be set. However, weights are a business decision, not something the solver infers from data.

Suppose the weight for An's morning preference is 5, Binh's is 3, and Chi's evening preference is 4. Some illustrative plans:

| Plan | Morning shift | Evening shift | Violated preferences | Total penalty |
|---|---|---|---|---:|
| A | An | Chi | Binh wants morning | 3 |
| B | Binh | Chi | An wants morning | 5 |
| C | An | Binh | Binh wants morning; Chi wants evening | 7 |

Among these three plans, weighted sum picks A because total penalty is 3. All three still satisfy the hard constraints. If the weights of An and Binh are changed, the choice between A and B may change; that is why weights must be confirmed to reflect actual business priorities.

## 5. Weighted sum: converting multiple preferences into one objective function

A common approach is assigning weights `w_j` to each penalty function `p_j(x)` and minimizing the sum:

\[
P(x)=\sum_{j=1}^{m} w_j p_j(x),\qquad w_j\geq 0.
\]

For example, a schedule has three criteria:

- `p_1`: number of times employees do not get their preferred shift.
- `p_2`: working-hour deviation across employees.
- `p_3`: total travel time between locations.

We can use:

\[
\min P(x)=10p_1(x)+3p_2(x)+p_3(x).
\]

In this model, violating one preference has weight 10; one unit of hour deviation has weight 3; one unit of travel time has weight 1. The solver picks a feasible solution with the smallest total penalty.

### Advantages

- Easy to express as a single objective function.
- Allows trade-offs among multiple criteria in a single optimization pass.
- Many solvers directly support linear objectives or weighted sums.
- Criteria can be added or removed without altering the core problem structure.

### Risks when choosing weights

A weight that is too small may cause an important preference to be sacrificed to improve several minor ones. A weight that is too large can leave other criteria with almost no impact. If penalty functions use different units—such as violation counts, hours, and monetary costs—directly comparing raw numbers may be nonsensical.

Before choosing weights, you should:

1. Identify the units and possible value ranges of each penalty function.
2. Normalize or convert onto a business-meaningful scale when needed.
3. Discuss how many units of improvement on one criterion are worth one unit of another.
4. Test solutions on multiple datasets and vary weights to see how sensitive the results are.

Weighted sum allows compensation: worsening on one criterion can be offset by improvement on another. If the business prohibits that, a different prioritization method is needed.

## 6. Lexicographic optimization: hierarchical prioritization

In lexicographic optimization, objectives are ordered by importance. The solver optimizes the first objective; among solutions achieving the best value for that objective, it optimizes the second; and so on for subsequent objectives.

For example:

1. First, minimize staffing shortfalls in mandatory positions (if understaffing is permitted by the model as a controlled violation variable).
2. Once the first objective is optimal, minimize overtime shifts.
3. Once the first two objectives are optimal, minimize unmet personal preferences.

This can be expressed as a vector objective:

\[
\min_{lex}\;(f_1(x),f_2(x),f_3(x)).
\]

Comparison proceeds left to right: a plan with smaller `f_1` is always preferred, regardless of subsequent values. Only when `f_1` ties is `f_2` compared; only when both tie is `f_3` compared.

Lexicographic optimization fits when the priority hierarchy is strict. It prevents a small gain in a lower-priority objective from trading off a worse result in a higher-priority one.

If a solver does not directly support multi-tier hierarchical objectives, you can solve sequentially: optimize `f_1`, fix `f_1` to the optimal value found, then optimize `f_2`, then fix both and optimize `f_3`. This approach requires confirming each step proved optimality before fixing its value; if only a time-limited feasible solution was found, that value cannot be treated as globally optimal.

## 7. When to use large weights to simulate hierarchy?

Sometimes designers use a very large weight for a high-priority criterion to simulate lexicographic optimization with a weighted sum. This is equivalent only when the chosen weight is strictly larger than the maximum total improvement achievable across all lower-priority criteria.

Suppose \(f_1\) is the number of high-priority violations, and the maximum total value of lower-priority criteria does not exceed \(B\). If all values are integers, picking a weight for \(f_1\) greater than \(B\) can guarantee that one unit of improvement in \(f_1\) outweighs any improvement in lower-priority criteria. Without an accurate bound for \(B\), however, a "very large weight" is just guesswork.

Extremely large weights can also cause numerical issues, overflow, or make the model harder to solve. When a solver supports multi-objective optimization or sequential solving, using an explicit hierarchy is usually easier to explain and less dependent on picking an arbitrary large constant.

## 8. Pareto optimization: there is not always a single best solution

When multiple objectives conflict and you do not want to impose arbitrary weights or hierarchies, Pareto solutions can be examined.

A solution `x` is dominated by solution `y` if `y` is no worse than `x` on every objective and strictly better on at least one objective. A solution not dominated by any other solution is called a Pareto solution (Pareto-optimal or non-dominated).

For example, a system balances delivery cost and delivery time. Suppose feasible plans yield:

| Plan | Cost | Time |
|---|---:|---:|
| A | 100 | 8 hours |
| B | 120 | 6 hours |
| C | 130 | 9 hours |
| D | 90 | 11 hours |

Assume both criteria are to be minimized. Plan C is dominated by A because A is both cheaper and faster. A, B, and D do not dominate one another: A is cheaper than B but slower; D is cheapest but slowest. They form part of the Pareto frontier.

The Pareto frontier helps decision-makers see real trade-offs. Rather than forcing the solver to pick one solution using unagreed weights, the system can present several non-dominated plans for users to choose from based on context.

The Pareto set can be large. In practice, you may need to limit the number of objectives, apply acceptability thresholds, or keep only representative solutions. If the end user still needs a single plan, an additional selection rule is required.

## 9. Hard constraints and soft preferences must not be confused

A common mistake is putting a mandatory condition into the penalty function with a finite weight. When that happens, the solver may violate that condition if gains on other criteria are large enough.

For example, if the regulated minimum rest time is 11 hours, model it as a hard constraint:

```text
rest_hours(employee, shift_a, shift_b) >= 11
```

Do not merely set a 100-point penalty per violation if the business forbids violations. A plan violating a regulation does not become valid just because its total score is low.

Conversely, if someone merely "prefers" the morning shift, do not make it a hard constraint. If everyone wants the same shift, the model may become infeasible even though valid schedules meeting operational needs exist.

Use these questions to classify conditions:

- If the condition is violated, is the plan allowed to be used? If not, it is usually a hard constraint.
- If the condition is violated, is the plan still usable though less attractive? That is usually a soft constraint.
- If the condition only applies when another situation occurs, model the triggering condition explicitly rather than assigning a generic weight.

## 10. Soft constraints can use violation variables

A common representation creates an indicator variable (violation indicator) or deviation variable (slack/deviation variable) for each soft preference.

For example, if employee `An` wants the morning shift, we can define:

```text
assigned_An_Morning in {0, 1}
violation_An_Morning in {0, 1}

violation_An_Morning = 1 - assigned_An_Morning
```

When An is assigned the morning shift, the violation variable equals 0. If An is not assigned the morning shift, the violation variable equals 1. The objective can minimize the weighted sum of violation variables.

For a target range goal, such as each employee's workload being close to 40 hours, non-negative deviation variables can be used:

```text
deviation[e] >= hours[e] - 40
deviation[e] >= 40 - hours[e]
deviation[e] >= 0
```

Minimizing `deviation[e]` forces it to equal the absolute difference at an optimal solution. To reduce total difference, minimize the sum of `deviation[e]`; to prevent anyone from deviating too far, minimize the maximum deviation or use another suitable objective.

For tiered penalties—for instance, 0–5 minutes late is negligible, 6–15 minutes incurs a light penalty, and over 15 minutes incurs a heavy penalty—auxiliary variables and linearized constraints or piecewise expressions (if supported by the solver) can be used. Ensure the penalty formula matches business intent.

## 11. What happens when hard constraints conflict?

If the feasible set \(F\) is empty, the problem has no solution under the current model. The solver cannot produce a plan satisfying all hard constraints because no such assignment exists.

For example:

- A shift requires exactly one employee.
- Only one employee is qualified.
- That employee has requested leave.
- Leave rules are a hard constraint.

There is no valid plan. Increasing soft preference weights cannot resolve this contradiction.

Resolutions must come from the business side:

1. Check input data for missing employees, skills, or leave records.
2. Identify which group of constraints conflicts. Some solvers can provide an unsatisfiable core or conflict explanation; this is usually a subset of constraints sufficient to prove infeasibility, not necessarily the unique conflict set.
3. See whether resources can be added, times changed, or data corrected.
4. Only when business rules allow, explicitly determine which conditions may be relaxed and at what penalty.

Never automatically turn a hard constraint into a soft constraint just to get the solver to return a result. If a mandatory rule must be relaxed in an emergency, the model must explicitly represent exceptions, approval authority, and an audit trail.

## 12. Relaxation: controlled loosening

In some problems, users want to know which conditions need to be relaxed the least to obtain a solution. A relaxation model can be built using violation variables for conditions allowed to loosen, then minimizing total violation.

For example, if staffing demand may fall short in an emergency, you can use:

```text
assigned_count[shift] + shortage[shift] = required_count[shift]
shortage[shift] >= 0
```

Then minimize `shortage`. This model no longer enforces full staffing as an absolute hard constraint; instead, it measures allowable shortfall under policy. If understaffing is strictly forbidden, this relaxation must not be used.

Relaxation should retain information on which condition was loosened, the magnitude of violation, the reason, and the approver if any. A "best among plans with violations" result must still be flagged differently from a solution complying with all original requirements.

## 13. Trade-offs among objectives must tie to real decisions

Objectives can conflict:

- Reducing cost can increase delivery time.
- Balancing workload can increase shift changes.
- Reducing trips can make some customers wait longer.
- Maximizing capacity utilization can shrink incident buffers.

Before choosing an optimization method, identify which objective is:

- **Acceptance limit:** value must not cross a threshold; can be expressed as a hard constraint if the threshold is mandatory.
- **Compensable preference:** willing to worsen one criterion to improve another; weighted sum may fit.
- **Strict hierarchical priority:** higher-tier objective is always optimized first; lexicographic fits.
- **Peer alternatives needing a human decision:** produce a Pareto frontier or representative set of solutions to compare.

For example, "deliver within 24 hours," if a service-level commitment, must be a hard constraint. "Deliver as early as possible" is a soft objective. "Lowest cost, provided delivery is within 24 hours" is cost optimization with a hard time constraint. "Prioritize fast delivery over any cost savings" is a hierarchical objective. These similar-sounding statements yield different mathematical models.

## 14. Choosing the right optimization approach

| Approach | How solutions are compared | Suitable when | Caveats |
|---|---|---|---|
| Feasibility | Only need to satisfy all hard constraints | Any valid plan is usable | Many different solutions may exist |
| Weighted sum | Minimize weighted sum of penalties | Objectives can compensate for one another | Requires calibrating and testing weights |
| Lexicographic | Optimize in order from highest to lowest tier | Strict priority hierarchy exists | Needs exact optimization per tier or proper bounds |
| Pareto | Keep non-dominated solutions | Trade-offs need to be visible | Can produce many solutions for users to choose from |
| Goal programming | Minimize deviation from preset targets | Target levels and acceptable deviations exist | Must specify positive/negative deviations and hierarchy or weights |

No single optimization approach is always best. The right choice depends on whether objectives can trade off, whether hierarchy is absolute, whether users need to inspect multiple plans, and what objective types the solver supports.

## 15. Guarantees of solver results

When running a solver with time or resource limits, distinguish result statuses:

- **Feasible:** found at least one solution satisfying hard constraints.
- **Optimal:** found a solution and proved no better solution exists under the declared objective.
- **Infeasible/Unsatisfiable:** proved no solution satisfies the model.
- **Unknown/Timeout:** stopped before proving optimality or infeasibility; a feasible solution may or may not have been found.

For optimization problems, the solver may find a good solution without proving optimality. Applications should report both the current solution value and the optimal bound if provided by the solver. The distance between incumbent and bound (optimality gap) helps assess how far the solution remains from optimal.

With hierarchical objectives, verify whether each tier was proved optimal. If a higher-priority tier is not yet optimal before moving to a lower-priority tier, the result lacks full lexicographic guarantees.

## 16. Testing hard constraints and soft objectives

Do not check only the final total score. Validity and quality must be verified independently:

| Test type | Verification method |
|---|---|
| Hard constraints | Every accepted solution satisfies each mandatory condition |
| Soft penalties | Recompute each penalty from the solution, do not just trust the total objective |
| Weighted sum | Confirm units, weights, and total score match definitions |
| Lexicographic | Verify higher-tier objectives are not sacrificed to improve lower-tier ones |
| Pareto | No retained solution is dominated by another solution |
| Infeasibility | Create known conflicting data and confirm infeasible status |
| Timeout | Distinguish an already-found feasible solution from unproven optimality |
| Relaxation | Explicitly record which constraint was loosened and actual violation level |

For small models, you can enumerate all assignments and compute the objective with independent code for cross-checking. For large models, verify each constraint on the solution, compare against known business cases, and monitor the solver's proof status. Also test zero-solution cases, multiple equivalent solutions, and tied multi-objective values.

## 17. Expressing requirements before passing them to a solver

Before modeling, turn natural-language requirements into concrete questions:

1. What must never be violated? List as hard constraints.
2. What is merely desirable? Define soft constraints and how violation is measured.
3. Can one preference be traded off against multiple other preferences?
4. If there is a hierarchy, what priority ordering is strict?
5. What units do the objectives use, and is normalization needed?
6. Does the user want a single plan or want to review Pareto alternatives?
7. If no solution exists, which conditions are allowed to relax and who has approval authority?
8. On timeout, how should the application report feasible, optimal, infeasible, or unknown statuses?

A good model cleanly separates validity from desirability. Hard constraints define the boundary of permitted plans; soft preferences measure quality inside that boundary; optimization strategy dictates how plans are compared. When these three layers are expressed transparently, the solver can freely choose how to search and optimize while upholding business rules, and users understand why a plan was chosen and what trade-offs it made.
