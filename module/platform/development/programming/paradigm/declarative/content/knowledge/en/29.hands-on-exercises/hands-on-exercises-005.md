# Specifying a Scheduling Problem with Variables, Domains, and Constraints

## Learning Objectives

After this hands-on exercise, you will be able to:

- Translate a natural-language scheduling requirement into a declarative model.
- Identify decision variables, the domain of each variable, and the constraints among them.
- Distinguish hard constraints from preferences to optimize.
- Read a simple constraint model, understand the solver's role, and verify solutions returned by the solver.
- Recognize when a model is missing conditions, over-constrained, or fails to reflect business rules accurately.

## 1. The Problem to Solve

A training unit needs to schedule three sessions:

| Session | Attendees | Specific constraint |
|---|---:|---|
| Intro | 18 | Instructor cannot teach on Tuesday morning |
| SQL | 24 | Instructor cannot teach on Monday morning |
| ConstraintLab | 32 | Shares equipment with the SQL session |

There are two rooms:

| Room | Capacity |
|---|---:|
| Small | 20 people |
| Large | 40 people |

Available time slots are Monday morning (`MonAM`), Monday afternoon (`MonPM`), and Tuesday morning (`TueAM`). Intro and SQL share the same instructor. SQL and ConstraintLab share a single set of equipment and therefore cannot run simultaneously. Each room can host at most one session during the same time slot.

The goal is to find an assignment of a time slot and a room for each session such that all conditions hold. We do not instruct the machine to schedule Intro first or pick the Small room first. We describe what a valid schedule looks like, then let the solver find a suitable assignment.

This is the approach of *declarative programming*: describing desired results, rules, or states instead of sequencing every processing step. For scheduling problems, a constraint specification language (constraint DSL) lets us directly express relationships among unknown choices.

## 2. Three Components of the Model

### Decision Variables

A variable represents a choice the solver must find. For each session `s`, we need two variables:

- `slot[s]`: the time slot of session `s`.
- `room[s]`: the room assigned to session `s`.

For example, `slot[Intro] = MonAM` and `room[Intro] = Small` means Intro is held on Monday morning in the Small room. These are values in a solution, not fixed input data.

### Domains

A *domain* lists the values a variable is allowed to take. Initially:

- `slot[s]` can belong to `{MonAM, MonPM, TueAM}`.
- `room[s]` can belong to `{Small, Large}`.

Specific conditions can narrow domains. Intro cannot take `TueAM`; SQL cannot take `MonAM`. Considering capacity, SQL and ConstraintLab cannot use Small because they require 24 and 32 seats respectively. Thus, the effective room domain for these two sessions shrinks to `{Large}`.

The closer domains match business rules, the fewer meaningless choices the solver has to explore. However, do not eliminate a valid value just because it is less preferred; preferences should usually be modeled as optimization costs in a later step.

### Constraints

A *constraint* describes conditions that variables must satisfy simultaneously. In this problem, there are the following groups:

1. **Capacity:** the chosen room must fit the number of attendees.
2. **Availability:** Intro cannot be in `TueAM`; SQL cannot be in `MonAM`.
3. **Instructor conflict:** Intro and SQL must be in different time slots.
4. **Equipment conflict:** SQL and ConstraintLab must be in different time slots.
5. **Room conflict:** no two sessions may use the same room in the same time slot.

The last condition does not require every session to have a distinct time slot. Two sessions can still run simultaneously if they use different rooms and share neither instructor nor equipment. This is a key point when determining the exact level of constraint strictness.

## 3. Writing the Model as Relations

Let `S` be the set of sessions, `T` the set of time slots, and `R` the set of rooms. For each session `s`, we seek:

\[
t_s \in T, \qquad r_s \in R
\]

Capacity condition:

\[
capacity(r_s) \ge attendees(s) \quad \forall s \in S
\]

Availability condition:

\[
t_{Intro} \ne TueAM, \qquad t_{SQL} \ne MonAM
\]

Instructor and equipment conditions:

\[
t_{Intro} \ne t_{SQL}, \qquad
t_{SQL} \ne t_{ConstraintLab}
\]

For every pair of distinct sessions `a` and `b`, the no-room-overlap condition is written:

\[
(t_a \ne t_b) \lor (r_a \ne r_b)
\]

The disjunction `\lor` means at least one of the two must hold: either the two sessions are at different times or they are in different rooms. Therefore, a pair of sessions at the same time in different rooms remains valid.

These expressions define the set of acceptable solutions. They do not specify in what order the solver assigns variables, which search algorithm it uses, or which value it tries first.

## 4. Complete Model in MiniZinc

MiniZinc is a DSL commonly used to describe constraint problems. We declare value sets, variables, and constraints; the solver configured for the model finds a solution.

```minizinc
enum SESSION = { Intro, SQL, ConstraintLab };
enum SLOT = { MonAM, MonPM, TueAM };
enum ROOM = { Small, Large };

array[SESSION] of int: attendees = [18, 24, 32];
array[ROOM] of int: capacity = [20, 40];

array[SESSION] of var SLOT: slot;
array[SESSION] of var ROOM: room;

% The chosen room must have sufficient capacity.
constraint forall(s in SESSION) (
    capacity[room[s]] >= attendees[s]
);

% Instructor availability.
constraint slot[Intro] != TueAM;
constraint slot[SQL] != MonAM;

% Intro and SQL share the same instructor.
constraint slot[Intro] != slot[SQL];

% SQL and ConstraintLab share equipment.
constraint slot[SQL] != slot[ConstraintLab];

% No two sessions in the same room and the same time slot.
constraint forall(a in SESSION, b in SESSION where a != b) (
    slot[a] != slot[b] \/ room[a] != room[b]
);

solve satisfy;

output [
    show(s) ++ ": " ++ show(slot[s]) ++ " / " ++ show(room[s]) ++ "\n"
    | s in SESSION
];
```

Several points to note:

- `enum` creates named value sets, avoiding confusion among integers representing time slots or rooms.
- `var SLOT` and `var ROOM` declare decision variables whose values the solver will find.
- `forall` applies a condition to every element or every pair of elements in the specified set.
- `solve satisfy` asks for a solution satisfying all constraints. It does not ask for the best solution by a secondary criterion.
- In the room conflict condition, `a != b` excludes pairing a session with itself. Checking both orderings of a pair only repeats the same condition and does not change the solution set.

One valid solution might be:

| Session | Time slot | Room | Verification |
|---|---|---|---|
| Intro | MonAM | Small | 18 ≤ 20; instructor available |
| SQL | MonPM | Large | 24 ≤ 40; instructor available |
| ConstraintLab | TueAM | Large | 32 ≤ 40; no time overlap with SQL |

The solver may return a different solution. What matters is that every accepted solution must satisfy the same set of constraints, not necessarily match the illustrative table.

## 5. How Does the Solver Execute the Model?

A declarative model does not execute sequentially in the order of `constraint` lines. A solver typically performs these core tasks:

1. **Model parsing:** check syntax, data types, index sets, and constraint expressions.
2. **Constraint propagation:** use known conditions to narrow variable domains. For instance, capacity restricts `room[SQL]` and `room[ConstraintLab]` to `Large`.
3. **Search:** if not all values can be deduced yet, pick a variable, try a value in its domain, and propagate further.
4. **Backtracking:** if a choice leads to a contradiction, prune that branch and try another choice.
5. **Return result:** the solver may find a solution, prove no solution exists, or stop without reaching a conclusion, depending on solver type and runtime limits.

The declaration order of constraints in code is not a mandatory execution schedule. The solver can reorder inferences, choose variables heuristically, and exploit model structure. Consequently, two logically equivalent models may have different solving times even though they describe the same solution set.

When only a valid schedule is needed, `solve satisfy` suffices. When multiple valid schedules exist and we want to pick a better one, an objective function is needed.

## 6. Hard Constraints vs. Preferences to Optimize

**Hard constraints** must always hold, such as room capacity, instructor working hours, and not using the same equipment for two simultaneous sessions. Violating a hard constraint makes the schedule invalid.

**Preferences** describe what should be favored, such as an instructor preferring morning classes or the unit wanting to limit Tuesday sessions. Do not turn a preference into a hard constraint if business rules still allow exceptions.

Costs can be assigned to each choice. For example, the table below illustrates penalties for placing each session in each time slot; smaller numbers indicate more preferred choices:

| Session | MonAM | MonPM | TueAM |
|---|---:|---:|---:|
| Intro | 0 | 1 | 3 |
| SQL | 3 | 0 | 1 |
| ConstraintLab | 1 | 2 | 0 |

In MiniZinc, you can add the following declarations and replace `solve satisfy;` with `solve minimize total_cost;`:

```minizinc
array[SESSION, SLOT] of int: preference_cost =
    array2d(SESSION, SLOT, [0, 1, 3, 3, 0, 1, 1, 2, 0]);

var int: total_cost =
    sum(s in SESSION)(preference_cost[s, slot[s]]);
```

The solver must still satisfy every hard constraint, then find a solution with the minimum total preference cost. If no solution satisfies the hard constraints, optimization cannot make a schedule valid. In that case, review the input data or business policy rather than silently dropping conditions.

## 7. Relationship to Other Declarative Approaches

| Approach | What do we describe? | Common execution mechanism |
|---|---|---|
| SQL | Rows to retrieve or conditions data must satisfy | Database optimizer picks a query plan |
| Java Stream | Filter, map, and combine operations on an element stream | Pipeline triggered by a terminal operation |
| Logic/constraint | Unknown variables, domains, and relations to satisfy | Logic engine or constraint solver infers and searches for solutions |
| DSL | Rules in a domain-specific language | DSL engine interprets or compiles the specification |
| Desired-state configuration | Desired system state | Controller compares actual state and continuously reconciles |

These approaches share declarativeness to varying degrees, yet do not replace one another. SQL typically queries existing data; Java Stream describes transformations on input elements; a constraint solver finds values for unknown variables so global conditions hold simultaneously. Desired-state configuration is typically converged onto a live system by a controller.

In this exercise, MiniZinc is a DSL for constraint problems. It describes a valid schedule while the solver handles search. After receiving a solution, the application must still check the latest data before writing the schedule to a room-booking or calendar system. Persisting data is an external side effect outside the model; a solution valid at computation time does not guarantee the resource remains free at booking time.

## 8. Testing and Evaluating the Model

Do not merely check that the solver returns a table of results. Verify both the model and individual solutions.

### Verifying Each Solution

For every returned solution, independently check:

- Each session has exactly one time slot and one room within valid domains.
- Room capacity is not less than attendee count.
- Intro and SQL do not share a time slot.
- SQL and ConstraintLab do not share a time slot.
- No two sessions use the same room in the same time slot.

An independent checker helps catch bugs when the model is edited, input data changes, or results are transferred to another system.

### Recommended Test Cases

| Test case | Change or scenario | Expected outcome |
|---|---|---|
| Initial data | Use stated capacities and conditions | At least one solution exists |
| Instructor conflict | Try scheduling Intro and SQL in the same slot even in different rooms | Rejected by constraint |
| Equipment conflict | Try scheduling SQL and ConstraintLab in the same slot in different rooms | Rejected by constraint |
| Valid slot sharing | Schedule Intro and ConstraintLab in the same slot in different rooms | Allowed if other conditions hold |
| Insufficient capacity | Lower Large capacity to 30 while ConstraintLab needs 32 seats | No valid solution |

The final test confirms the model does not accidentally let a session exceed capacity. The valid slot-sharing test detects over-constraining errors, such as adding `all_different(slot)` across all sessions even though business rules allow two rooms to operate in parallel.

When reading solver status, distinguish **no solution exists** from **no solution found within the runtime limit**. An infeasible/unsatisfiable status concludes the model has no solution; an unknown or timeout status may only mean the solver could not prove a result in time. Exact status names depend on the engine used.

## 9. Common Modeling Mistakes

1. **Missing decision variables:** assigning only time slots while forgetting rooms, even though capacity and room conflicts affect validity.
2. **Domains not reflecting data:** allowing SQL to use Small despite insufficient capacity, or excluding a time slot that is actually usable.
3. **Overly broad constraints:** requiring all sessions to be in distinct slots, causing the system to miss parallel scheduling across separate rooms.
4. **Overly weak constraints:** checking only capacity while forgetting shared instructors or shared equipment.
5. **Confusing preferences with mandatory conditions:** turning a soft preference into a hard constraint can make the problem infeasible when data changes.
6. **Not modeling duration:** if a session spans multiple consecutive slots, a single `slot` variable may be insufficient. In that case, model start time, duration, or time intervals with non-overlap constraints.
7. **Treating a solution as a booking operation:** the solver only computes a candidate plan. Before committing the schedule, the application must confirm resources remain available and handle concurrent data changes.

When the solver reports no solution, inspect input data, each constraint group, and business assumptions. If the engine supports conflict explanation or finding minimal unsatisfiable constraint subsets, use that capability to isolate the cause.

## 10. Extended Hands-On Exercises

### Exercise 1 — Add a Session

Add a `Python` session with 28 attendees. This session shares a projector with ConstraintLab, so the two sessions cannot happen at the same time.

Update the model:

1. Add `Python` to `SESSION` and add its corresponding attendee count.
2. Ensure `slot[Python]` and `room[Python]` variables are created via array declarations over `SESSION`.
3. Add the constraint `slot[Python] != slot[ConstraintLab]`.
4. Run the solver and verify all capacity, availability, and conflict conditions.

**Self-check:** Python cannot use the Small room because it needs 28 seats. If Python and ConstraintLab are scheduled in the same slot in different rooms, the schedule is still invalid because both sessions share a projector.

### Exercise 2 — Add Preferences

Suppose the unit prefers Intro on Monday morning, SQL on Monday afternoon, and ConstraintLab on Tuesday morning. Create a cost table for the choices, compute total cost, and switch the model from `solve satisfy` to `solve minimize`.

**Self-check:** the optimal solution must satisfy all hard constraints before considering cost. If a preferred choice violates an availability condition, the solver must still exclude it.

### Exercise 3 — Create an Infeasible Scenario

Reduce the Large room's capacity to 30 people. Keep ConstraintLab's attendee count unchanged.

**Self-check:** no room can accommodate ConstraintLab, so the valid domain of `room[ConstraintLab]` is empty and the problem has no solution. Explain the difference between this outcome and the case where the solver times out before reaching a conclusion.

### Reflection Questions

- Why should you avoid a constraint requiring every session to have a distinct time slot in the initial problem?
- If a session lasts two consecutive slots, how must the variables and constraints change?
- Which conditions must be re-verified immediately before writing the schedule into a real booking system?

## Conclusion

A declarative scheduling model consists of decision variables representing choices, domains bounding valid choices, and constraints describing relations that must hold among them. The solver uses these conditions to propagate, search, and return a solution or problem status. Result quality depends first and foremost on whether the model accurately and completely captures business rules; therefore, test valid cases, conflicts, valid parallelism, and infeasibility before applying a schedule to a live system.
