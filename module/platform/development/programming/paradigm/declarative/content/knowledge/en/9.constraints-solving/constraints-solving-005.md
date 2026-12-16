# Local, global constraints, and relationships between variables

In a solution-finding problem, we often know a set of conditions a solution must satisfy, without yet knowing the specific value of each variable. For instance, when scheduling staff, we know each person must be assigned a shift, one person cannot work two overlapping shifts, some shifts require someone with the right skill, and total staff per shift must reach a minimum level. We want to find an assignment satisfying all those conditions.

*Constraint programming* expresses a problem using **variables, value domains, and constraints**. The author describes the relationships that must hold; the solver analyzes those relationships, narrows domains, and finds a satisfying assignment. A constraint may act on one variable, a pair of variables, or a whole group of variables. Understanding the scope and structure of these relationships helps make the model both accurate and conducive to efficient solver inference.

## 1. Basic model: variables, domains, and constraints

A *Constraint Satisfaction Problem* (CSP) is usually described by three components:

- **Variables** \(X = \{X_1, X_2, \ldots, X_n\}\): the quantities to be determined.
- **Domains** \(D_i\): the values that variable \(X_i\) is allowed to take.
- **Constraint set** \(C = \{C_1, C_2, \ldots, C_m\}\): conditions defining which value combinations are valid.

A solution is an assignment of values to all variables such that every constraint holds. If at least one such assignment exists, the problem is *satisfiable* or *feasible*. If no assignment satisfies all conditions, the problem is *unsatisfiable* or *infeasible*.

For example, scheduling three tasks into three time slots:

```text
startA, startB, startC are integers
startA, startB, startC belong to {1, 2, 3}
startA < startB
startB != startC
```

Here, `startA`, `startB`, `startC` are variables; `{1, 2, 3}` is the domain; the last two conditions are constraints. The solver might find an assignment such as `startA = 1`, `startB = 2`, `startC = 1`. If tasks B and C cannot share the same slot, this solution is invalid and the corresponding condition must be modeled.

Constraints describe what must be true, not necessarily the order in which each variable is updated. The solver can reason from multiple constraints simultaneously, change processing order, or backtrack when a choice leads to a contradiction.

## 2. Scope of a constraint

The *scope* of a constraint is the set of variables it references. Constraints can be classified by the number of participating variables:

| Type | Scope | Example |
|---|---|---|
| *Unary* | One variable | `age >= 18`, `color ∈ {red, blue}` |
| *Binary* | Two variables | `startA < startB`, `x != y` |
| *n-ary* (multi-variable) | Three or more variables | `x + y + z = 10`, `allDifferent(x, y, z)` |

A unary constraint typically narrows a single variable's domain directly. A binary constraint links the choices of two variables. An n-ary constraint expresses a condition over a larger combination; breaking it into many smaller conditions may require introducing intermediate variables or accepting weaker solver inference.

For example:

```text
x belongs to {1, 2, 3, 4, 5}       # domain of one variable
x >= 3                             # unary constraint
x < y                              # binary constraint
x + y + z = 12                     # three-variable constraint
```

After applying `x >= 3`, the domain of `x` becomes `{3, 4, 5}`. The condition `x < y` can further remove values lacking a supporting value in `y`'s domain. The three-variable sum condition links all three domains together.

## 3. Local constraints and global constraints

In constraint modeling, the terms "local" and "global" can be used in two closely related but not identical ways. We must distinguish **the scope of a constraint in the model** from **a global constraint as a specialized solver operator**.

### 3.1. Local constraints

A local constraint typically involves one variable or a small group of variables. It describes a concrete condition, such as:

- An employee must hold a certification to be assigned to a duty shift.
- Task A's start time must precede task B.
- Two tasks sharing a machine cannot run concurrently.
- The quantity of items in an order must be greater than 0.

Example with two variables:

```text
startA belongs to {1, 2, 3, 4}
startB belongs to {1, 2, 3, 4}
startA < startB
```

The constraint `startA < startB` links only two variables. The solver can remove value 4 from `startA`'s domain because no value of `startB` is greater than 4. If `startA`'s domain is reduced to `{3, 4}`, `startB`'s domain can be narrowed to `{4}`.

### 3.2. Global constraints by model scope

In everyday usage, a condition is called global when it couples many variables or places a bound on an entire configuration. For example:

```text
x1 + x2 + x3 + x4 = 20
```

or:

```text
Total employees in each shift >= 3
```

These conditions can depend on many parts of the model. A choice on one variable can affect the domains of many other variables through shared constraints.

### 3.3. Global constraint as a specialized operator

In constraint programming literature, **global constraint** also names a constraint with a known structure supported by a specialized inference algorithm in the solver. For example:

- `allDifferent(X1, ..., Xn)`: all variables must take distinct values.
- `cumulative(...)`: tasks using a limited resource must not exceed capacity at any time point.
- `noOverlap(...)`: time intervals or rectangles must not overlap as defined by the problem.
- `element(index, values, result)`: `result` equals the element selected by `index` in an array.
- `circuit(...)`: selected edges form a single cycle as defined in the model.
- `regular(sequence, automaton)`: a sequence of values must be accepted by a finite automaton.

Global constraints usually have multi-variable scope and are implemented to exploit the structure of the whole relationship. Not every multi-variable condition is automatically a specialized global constraint; an arithmetic sum expression might still be processed by a solver as an ordinary linear constraint.

## 4. Common types of relationships between variables

Constraints define which value combinations are allowed. Several relationship forms occur frequently.

### 4.1. Equality and disequality

```text
x = y
x != y
```

Equality forces two variables to share the same value. Disequality forces them not to take the same value. For example, two employees not being allowed to fill the same role in a shift can be modeled as `workerA != workerB`, if the variables represent employee IDs.

### 4.2. Ordering relationships

```text
startA < startB
finishA <= startB
priorityA >= priorityB
```

Ordering relationships often describe precedence, dependencies, or priority levels. In scheduling, `finishA <= startB` states that task B only starts after A finishes.

### 4.3. Arithmetic relationships

```text
x + y = 10
2*x + 3*y <= budget
total = price * quantity
```

These relationships describe sums, differences, ratios, or resource limits. Solvers may apply algebraic techniques, linear propagation, or equation solving depending on variable domains and constraint types.

### 4.4. Membership and allowed tables

```text
colorA belongs to {red, green, blue}
```

Or specifying allowed tuples of values:

```text
(shift, qualification) belongs to {
    (morning, basic),
    (evening, advanced),
    (night, advanced)
}
```

A *table constraint* is useful when the relationship between variables is not easily expressed as a short formula, yet the valid combinations can be enumerated.

### 4.5. Logical relationships: AND, OR, NOT, and implication

```text
(x >= 5) AND (y <= 10)
(mode = A) OR (mode = B)
(isManager = true) IMPLIES (hasApproval = true)
NOT (roomA = roomB AND timeA = timeB)
```

Logical relationships combine conditions into business rules. Implication \(A \Rightarrow B\) means if A is true then B must be true; if A is false then B may be true or false depending on other constraints.

Some solvers support **reification**, binding a Boolean variable to the truth value of a constraint. For example, `b ↔ (x < y)` means `b` is true if and only if `x < y`. This allows feeding the truth outcome of one condition into other constraints.

## 5. Example: graph coloring with local constraints

Suppose regions must be colored so that two regions sharing a border cannot share a color. Each region is a variable; each variable's domain is the set of allowed colors.

```text
colorA, colorB, colorC, colorD belong to {red, green, blue}

colorA != colorB
colorA != colorC
colorB != colorC
colorB != colorD
colorC != colorD
```

Each `!=` condition is a binary constraint. The full constraint set forms a network connecting the regions. A color choice for `colorA` can reduce choices for `colorB` and `colorC`; those choices in turn affect `colorD`.

This example shows a problem can consist of many local constraints whose combined effect spans the whole model. There is no need to write a step-by-step coloring procedure; we only declare allowed colors and pairs that cannot match.

## 6. Example: allDifferent and the power of global constraints

In an assignment problem, suppose four tasks need four distinct people:

```text
workerA, workerB, workerC, workerD belong to {1, 2, 3, 4}
allDifferent(workerA, workerB, workerC, workerD)
```

`allDifferent` states that all variables in the list must take pairwise distinct values. It can be expressed logically equivalently using binary constraints:

```text
workerA != workerB
workerA != workerC
workerA != workerD
workerB != workerC
workerB != workerD
workerC != workerD
```

In terms of solution sets, these two formulations are equivalent in this simple example. However, how the solver reasons can differ. The global constraint `allDifferent` can use matching-based algorithms to detect when a subset of variables competes for a restricted set of values, thereby eliminating values that cannot participate in any solution.

For example:

```text
x1 belongs to {1, 2}
x2 belongs to {1, 2}
x3 belongs to {1, 2, 3}
allDifferent(x1, x2, x3)
```

Variables `x1` and `x2` must consume values 1 and 2 in some order. Therefore, `x3` can only take 3. A strong propagator for `allDifferent` can deduce this immediately. Using only individual arc propagation on each pairwise disequality, each value of `x3` may still find a supporting value in each other variable considered individually, so the solver might fail to eliminate 1 and 2.

This is why available global constraints should be used when they match the problem's meaning. Splitting a relationship into many small constraints can preserve the solution set while losing structural information that specialized algorithms exploit.

## 7. Example: sums and resource limits

A team has four employees, each assigned a number of hours from 0 to 8. Total hours must equal 24:

```text
h1, h2, h3, h4 belong to {0, 1, ..., 8}
h1 + h2 + h3 + h4 = 24
```

This is a multi-variable sum constraint. If `h1 = 8`, the remaining domains must sum to 16. If `h2` also equals 8, the remaining two variables must sum to 8. The solver can narrow domains based on minimum and maximum sum bounds.

If each shift requires at least two employees:

```text
count(assignedToShift1) >= 2
count(assignedToShift2) >= 2
```

This is a cardinality constraint. If the solver has a specialized global constraint for counting variables satisfying a condition, it can reason better than building a chain of Boolean expressions and summing them manually.

In scheduling with durations, `cumulative` commonly expresses multiple tasks with start times, durations, and resource consumption. Total consumption at any time point must not exceed capacity:

```text
cumulative(
    tasks = [taskA, taskB, taskC],
    capacity = 2
)
```

If each task occupies one machine, `capacity = 2` allows at most two tasks to run concurrently. This is a global relationship over time; checking pairwise tasks can be verbose and fails to leverage shared resource structure.

## 8. Constraint networks and coupling between variables

A CSP can be viewed as a *constraint network*:

- Nodes represent variables.
- Edges represent binary constraints.
- *Hyperedges* represent constraints with scope of three or more variables.

The connectivity of the network influences how the solver can decompose the problem and pick variable assignment order. A model with nearly independent groups of variables can be easier to solve than one where every variable couples with every other.

```mermaid
flowchart TD
    X1[Variable X1] --- C1((X1 != X2))
    X2[Variable X2] --- C1
    X2 --- C2((X2 < X3))
    X3[Variable X3] --- C2
    X1 --- C3((X1 + X3 <= 10))
    X3 --- C3
    X1 --- C4{{allDifferent X1, X2, X3}}
    X2 --- C4
    X3 --- C4
```

The diagram shows a variable can participate in multiple constraints. When `X1`'s domain changes, information can propagate through `C1`, `C3`, and `C4` to affect other variables.

## 9. Constraint propagation: eliminating values that cannot participate in a solution

Solvers typically try to narrow variable domains before or during search. This process is called *constraint propagation*.

For example:

```text
x belongs to {1, 2, 3, 4, 5}
y belongs to {1, 2, 3, 4, 5}
x < y
y <= 3
```

From `y <= 3`, `y`'s domain becomes `{1, 2, 3}`. Because `x < y`, `x` cannot be 3, 4, or 5; `x`'s domain becomes `{1, 2}`. The value `y = 1` also has no support from `x` because no value of `x` is less than 1; `y`'s domain narrows further to `{2, 3}`.

Propagation steps can trigger one another. When a domain changes, the solver queues related constraints for re-evaluation. The process continues until no more values can be eliminated or an empty domain is detected.

### 9.1. Node consistency

Node consistency requires every value in a variable's domain to satisfy the unary constraints involving that variable. For example, `x >= 3` removes values less than 3 from `x`'s domain.

### 9.2. Arc consistency

For a binary constraint `C(X, Y)`, arc consistency in the direction of X requires every value in X's domain to have at least one supporting value in Y's domain so that the pair satisfies the constraint. If no support exists, that value is removed.

For `x < y`, if `x`'s domain is `{1, 2, 3}` and `y`'s domain is `{2, 3}`, `x = 3` has no larger value in `y`, so it is removed. `y = 2` still has support `x = 1`.

Arc consistency does not mean a solution has been found. It only guarantees a local consistency level for each pair of variables and constraint. A model can achieve arc consistency and still be infeasible due to combined contradictions across multiple variables.

### 9.3. Generalized arc consistency

For multi-variable constraints, generalized arc consistency (GAC) requires every value of every variable in the constraint's scope to have at least one supporting tuple of values for all remaining variables such that the constraint holds. Stronger propagation algorithms can eliminate more values, but usually incur higher computational cost.

The level of propagation a solver supports depends on the constraint type and algorithm. Specialized global constraints are often designed to achieve stronger inference than handling individual binary conditions separately.

## 10. Combining local and global constraints in one problem

Consider assigning three shifts to three employees. Each person gets one shift; each shift needs exactly one person; some people cannot work the night shift; and only a certified employee can handle a special shift.

```text
shiftA, shiftB, shiftC belong to {morning, evening, night}

allDifferent(shiftA, shiftB, shiftC)
shiftA != night
shiftC != night
shiftB = evening IMPLIES hasCertificateB = true
```

`allDifferent` is a global constraint over the three shift variables. `shiftA != night` and `shiftC != night` are local constraints. The implication links the certification condition to employee B's shift choice.

Local constraints can narrow domains first: `shiftA` and `shiftC` retain only `morning` or `evening`. Combined with `allDifferent`, the solver can deduce `shiftB` must take `night` if each person needs a distinct shift. However, B's certification condition is not modeled properly if `hasCertificateB` does not reflect actual data. Solver output is only accurate within the scope of the provided model.

## 11. Modeling constraints accurately and completely

The solver does not automatically understand business meaning behind variable names. If a condition is missing, the solver may return a mathematically valid solution that is invalid in practice.

For example, the requirement "each employee can take only one shift" must be expressed by an appropriate constraint. If you only declare that each shift variable picks one employee without constraining employees from being assigned twice, the solver can assign the same person to multiple shifts.

Common modeling mistakes:

- **Missing constraints:** solutions satisfy the model but violate undeclared business rules.
- **Overly tight constraints:** a condition is written more strictly than real requirements, losing valid solutions.
- **Wrong domains:** omitting valid values or allowing impossible ones.
- **Wrong units:** mixing minutes with hours, integer currency with fractional currency, or timestamps with durations.
- **Wrong boundary signs:** using `<` instead of `<=`, or vice versa.
- **Wrong conditional operators:** using AND when the business requires OR, or writing implication backward.
- **Confusing reflexive relations:** failing to specify whether a node can relate to itself.
- **Splitting global constraints prematurely:** replacing specialized constraints with many small conditions, depriving the solver of strong inference.

Rewrite each business requirement as a checkable proposition, identify relevant variables and domains, and only then translate into constraints. For critical rules, document the natural-language interpretation so reviewers can cross-check.

## 12. Constraints in solvers vs. data constraints in databases

Constraints in CSPs and data integrity constraints in SQL share a similarity: both describe conditions that must hold. However, their roles differ.

| Aspect | CSP / constraint solver | SQL database constraints |
|---|---|---|
| Goal | Find an assignment satisfying many conditions | Protect validity of stored data |
| Variables | Decision variables to be found | Data columns and rows |
| Examples | `allDifferent`, resource sums, non-overlapping schedules | `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK` |
| Result | One or more solutions, or proof of infeasibility | Accept or reject write operations violating constraints |
| Propagation/search | Solver narrows domains and searches for solutions | DBMS checks constraints when executing data operations |

For instance, `UNIQUE(email)` in SQL ensures stored rows do not violate uniqueness under DBMS rules. It does not automatically search for alternative email assignments for users. A solver can use a similar constraint to find an assignment of unique values across many variables.

Both kinds of constraints can work together: the solver finds a valid schedule, the application persists it to the database, and SQL keys and constraints protect data invariants under concurrent updates. Solver output does not replace integrity checks at storage.

## 13. Testing constraint models

Testing is not just confirming the solver returns a solution. You must verify that the solution meets requirements, the model contains all conditions, and the solver handles zero-solution or multi-solution cases properly.

Cases to test:

1. **Feasible case:** at least one assignment satisfies all constraints.
2. **Infeasible case:** create an intentional contradiction, e.g., `x < 2` and `x > 5` with finite integer domains.
3. **Multiple solutions:** verify the solver is not mistakenly assumed to produce a unique first solution.
4. **Empty domain:** detect immediately when a variable has no valid values left.
5. **Boundary values:** test right at upper/lower bounds and equality conditions.
6. **Global constraints:** test `allDifferent`, sums, or resource cases involving multi-variable interactions.
7. **Missing or invalid data:** ensure the model does not assign arbitrary meaning to undefined data.
8. **Independence:** verify results remain valid when changing constraint declaration order or solver traversal, within contract limits.

For every returned solution, an independent checker function can re-evaluate all conditions on the final assignment. This helps detect modeling errors or translation bugs between input data and the solver.

## 14. Checklist when designing constraints

1. Which variables need to be determined and what is each variable's valid domain?
2. Does each condition involve one, two, or multiple variables?
3. Is the relationship between variables equality, disequality, ordering, arithmetic, logic, or an allowed table?
4. Is there a specialized global constraint that directly expresses the business rule?
5. Does splitting a global constraint into small constraints weaken propagation?
6. Are variable groups relatively independent or coupled into a dense network?
7. Can invalid values be eliminated via node, arc, or generalized arc consistency?
8. Do constraints have the right direction, boundary signs, and units?
9. Are any conditions missing or accidentally making the model too tight?
10. Are solutions independently validated and infeasible/multi-solution cases tested?

Local constraints describe conditions on one or a small group of variables; global constraints can couple many variables and exploit the structure of the entire group. When scope, domains, and variable relationships are modeled accurately, the solver can propagate information, eliminate values that cannot belong to any solution, and find a configuration satisfying all requirements. Solution quality depends directly on model quality: every important business condition must be stated clearly and verifiably.
