# Semantics That Describe Results and Operational Mechanisms That Produce Results

In **Declarative Programming**, the author states conditions, rules, or target states to achieve. To understand what a specification means, we must examine its **semantics**: which results count as correct, what the operations in the specification mean, and which behaviors are permissible to observe during execution.

Semantics can be viewed from two related perspectives. The first describes **result-oriented meaning**: given input data, the program defines which results satisfy the requirement. The second describes **operational meaning**: how expressions and operations are evaluated, or how the system transitions from one state to another. In declarative programming, the specification typically emphasizes results and constraints; the engine is responsible for choosing an appropriate execution mechanism, provided it preserves the behaviors committed by the semantics.

This distinction explains why the same SQL query can run using different plans, why a Java Stream pipeline can be evaluated lazily or in parallel, why a constraint solver can find multiple solutions, and why a controller in a desired-state system must continuously adjust actual state toward the desired state.

```mermaid
flowchart TD
    S[Declarative specification] --> M[Specification semantics]
    D[Input data] --> M
    M --> R[Conditions / valid result set]
    M --> O[Meaning rules for operations]
    O --> E[Engine selects execution mechanism]
    E --> T[Operational process / state transitions]
    T --> A[Observable result]
    A --> V[Compare against semantics]
    R --> V
```

## 1. What Is Semantics?

**Syntax** governs how to write a valid program. **Semantics** explains what that valid program means. Two queries with different syntax can share the same semantics; conversely, a small change in an expression can alter the result set or observable behavior.

For example, in SQL:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID';
```

Syntax tells us the statement consists of `SELECT`, `FROM`, and `WHERE`. Semantics explains that the system retrieves `customer_id` values from rows in `orders` where `status = 'PAID'` evaluates to true. It also governs how SQL handles `NULL` values, duplicate rows, and result ordering.

Semantics is not merely a verbal description of program intent. It must be precise enough to determine what is accepted and what violates the requirement. If a specification says "get paid orders," we need to know which statuses denote paid, how missing data is handled, and whether duplicate records must be eliminated.

In a declarative language, a specification may define a single result, a set of valid results, or a target state. Therefore, one should not assume every specification always corresponds to exactly one fixed output.

## 2. Result-Oriented Semantics: Defining What Counts as Correct

One way to describe semantics is to view a specification as a relation between input and result. Let `S` be the specification, `D` be the input data, and `R` be the result. We can represent the meaning of the specification by the set of accepted results:

In language theory, this view is close to **denotational semantics**: assigning an expression a value, a relation, or a solution set to describe its meaning.

\[
\llbracket S \rrbracket(D) = \{R \mid P_S(D, R)\}
\]

Where `P_S(D, R)` is the condition stating whether result `R` satisfies specification `S` on data `D`. The double-bracket notation denotes the "meaning" of an expression or program.

For example, the specification "find two positive integers whose sum is 10" can be represented by:

\[
P(x,y) \equiv x > 0 \land y > 0 \land x+y=10
\]

Valid results are all pairs `(x, y)` satisfying the condition. If the domain is integers, pairs such as `(1,9)`, `(2,8)`, and `(5,5)` are all valid. The solver can return one solution, multiple solutions, or confirm there is no solution, depending on the query requirement and tool capabilities.

Result-oriented specifications typically take three forms:

- **Value or dataset:** a query returns rows, an aggregated number, or a collection.
- **Solution set or conclusions:** a logic system derives true facts, while a solver finds values satisfying constraints.
- **Target state:** a configuration describes the state a system must reach, such as replica count, version, or access policy.

A specification may also leave certain result properties unspecified. For instance, if row order is not stated, multiple orderings may all be valid. If multiple solutions exist, any solution satisfying the constraints may be correct unless the specification adds a selection criterion or optimization objective.

## 3. Operational Semantics: Meaning of Operations and Evaluation Process

Result-oriented semantics tells us what is acceptable. **Operational semantics** explains by which transition rules a program is evaluated. It can describe how an expression is computed, how a rule is applied, or how system state changes step by step.

For example, for `filter(p)` in Java Stream, the operation's meaning is to retain elements for which predicate `p` returns `true`. For `map(f)`, each element is transformed by function `f`. These rules define the behavior of operations in the pipeline. However, they do not force the runtime to use a specific loop structure or store every intermediate collection.

We need to distinguish two layers:

1. **Operational rules at the language or API level:** defining what an operation means, when expressions are evaluated, stopping conditions, and which behaviors are observable.
2. **Physical execution mechanisms of the engine:** how the engine organizes memory, chooses indexes, partitions work, schedules tasks, streams data, or invokes system calls.

These two layers are related but not identical. The semantics of `GROUP BY` defines the meaning of grouping rows by key. The engine may use hash aggregation or sort-based aggregation. As long as the results and observable behaviors conform to SQL semantics, both plans can be valid ways to execute.

Thus, the statement "semantics describes operational mechanisms to produce results" must be understood accurately: semantics defines the meaning and allowable rules for evaluating a specification; it may describe abstract steps or state transitions. Meanwhile, physical plan details are generally decided by the engine unless the language or specification imposes specific rules on ordering or execution method.

## 4. Relationship Between Results and Execution Mechanisms

An engine is considered to execute correctly when its results and observable behaviors conform to the published semantics. The relationship can be pictured as follows:

```text
Specification + data
       |
       v
Semantics: truth conditions, valid results, guaranteed behaviors
       |
       v
Engine: planning and choosing execution method
       |
       v
Runtime process: reading, computing, inferring, or mutating state
       |
       v
Observable result
       |
       v
Verification: does it satisfy semantics and requirements?
```

If multiple execution plans preserve semantics equally, the engine can choose a lower-cost plan given current data and resources. This is the foundation of query optimization, pipeline evaluation, and many solver search techniques.

However, the engine is only free to change how it executes within the bounds permitted by semantics. If ordering matters, the engine must preserve that order. If operations have side effects, reordering can alter behavior. If a program depends on time or external state, an optimization valid for pure expressions may no longer be valid.

## 5. SQL Example: Same Meaning, Multiple Query Plans

Suppose we need to find paid orders with a value greater than one million:

```sql
SELECT order_id, customer_id, total_amount
FROM orders
WHERE status = 'PAID'
  AND total_amount > 1000000;
```

The result-oriented semantics is to retrieve rows satisfying both conditions simultaneously. For each row, the `WHERE` expression is evaluated under SQL's three-valued logic: `TRUE`, `FALSE`, or `UNKNOWN`. Only rows whose final condition evaluates to `TRUE` are kept. If `status` or `total_amount` is `NULL`, comparisons may evaluate to `UNKNOWN`, and that row does not pass the `WHERE` condition.

The database management system can choose among several mechanisms:

- Scan the entire table and check the condition on each row.
- Use an index on `status` or `total_amount` to narrow the data range to read.
- Combine multiple indexes if the DBMS and data structures support it.
- Push predicates closer to the data source in a plan involving multiple joins or subqueries.

These choices are physical plans. They can vary with table size, predicate selectivity, statistics, and indexes. If observable results follow query semantics, the SQL author does not need to know which plan the engine chose in order to understand the data requirement.

Several details remain part of semantics and cannot be arbitrarily ignored:

- SQL typically treats results under bag (multiset) semantics, so duplicate rows may be preserved; `DISTINCT` changes that.
- Without `ORDER BY`, row order is not guaranteed.
- `NULL` is not like an ordinary value, and comparing with `NULL` does not simply yield `TRUE` or `FALSE`.
- Write operations, transaction isolation levels, and concurrent data visibility can affect observable behavior.

## 6. Java Stream Example: Pipeline Meaning and Evaluation

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .distinct()
    .sorted()
    .toList();
```

The semantics of this pipeline is to take names of active users, eliminate duplicate names, and sort the result. Each operation has its own meaning:

- `filter`: keeps elements satisfying the predicate.
- `map`: transforms each element into another value.
- `distinct`: eliminates duplicate elements according to element equality rules.
- `sorted`: sorts according to a comparator or natural order.
- `toList`: performs the terminal operation and collects the result into a list.

Intermediate operations are evaluated lazily. Until a terminal operation is present, the pipeline does not need to traverse the source. The runtime can fuse steps into a single pass instead of creating intermediate lists after each operation. If `parallelStream()` is used, the engine can partition work into chunks and combine results, but only when ordering, processing functions, and terminal operations permit.

Pipeline semantics also place limits on optimization. A pure mapping function can easily be computed independently per element. A function updating external variables or calling services with side effects means reordering or parallelizing can alter results. Thus, designing pipelines requires understanding both operation meaning and contracts regarding state and order.

## 7. Logic and Constraint Example: Results Can Be Multiple Solutions

Consider the constraint system:

\[
x + y = 10, \quad x > 0, \quad y > 0, \quad x,y \in \mathbb{Z}
\]

The semantics of the specification is the set of positive integer pairs satisfying all conditions. Without an optimization objective or selection rule, the specification does not say `(5,5)` must be chosen over `(2,8)`.

A solver may use constraint propagation, backtracking search, branching, or a combination of techniques. Those techniques are solution-finding mechanisms. A correct solver must return only solutions satisfying the conditions; if it claims the problem is infeasible or that all solutions have been found, it must also uphold the corresponding completeness guarantees.

In logic programming, facts and rules determine derivable conclusions. For example:

```prolog
reachable(X, Y) :- edge(X, Y).
reachable(X, Y) :- edge(X, Z), reachable(Z, Y).
```

The meaning of the rules is that the `reachable` relation holds when there is a direct edge or a path through an intermediate node. The engine may use a specific search strategy and rule application order. That strategy affects performance and the order in which answers are found; in some logic systems, it also affects termination. Therefore, one must distinguish the logical meaning of a program from the operational behavior of a specific implementation.

## 8. Desired State Example: Semantics of Target State and Reconciliation Loop

A configuration may require a service to maintain three replicas:

```yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: example/api:2.0
```

Semantics at the declarative level is the target state to maintain: the service has three replicas matching the stated template. The cluster's current state is the data observed by the controller. The controller compares current state against desired state and performs create, delete, or update operations on resources to reduce drift.

This process is iterative. Applying a configuration once does not necessarily make the target state appear instantly. The controller may need multiple adjustment rounds; resources may not be ready yet, operations may fail, or another actor may modify current state. Therefore, operational semantics of the system must be understood alongside concepts such as:

- **Convergence:** actual state approaches a state satisfying the specification when necessary conditions are met.
- **Idempotency:** reapplying the same request does not create unintended changes once the system has reached the target state.
- **Readiness and timing:** requested resources may exist yet not be ready to serve.
- **Side effects:** creating, deleting, restarting, or modifying resources are actions with external impact.

In this case, a correct result is not merely a valid YAML structure. We need to observe system state and define criteria proving that the target state has been reached.

## 9. When Is the Engine Allowed to Optimize or Reorder?

An engine may optimize when a transformation preserves the semantics the user is entitled to observe. Some key principles:

| Situation | Execution Flexibility |
|---|---|
| Pure expression, independent of external state | Often has wide opportunities for reordering, fusing, or parallelizing. |
| Selection and projection in relational queries | Can be pushed down or reordered if conditions remain equivalent and `NULL`, data type, and error rules are preserved. |
| Result has an explicit ordering requirement | Engine must preserve committed order, though it can still optimize internally. |
| Function has side effects or reads mutable state | Reordering, skipping calls, or running in parallel can change behavior; must obey the API contract. |
| Solver returning any valid solution | Can change search strategy if returned solution remains valid and no specific selection rule applies. |
| Desired-state controller | Can split or retry operations, but must maintain invariants and published convergence guarantees. |

Not every change producing the same result on one example is a valid optimization. Consider all valid inputs, edge cases, errors, ordering, transactions, and side effects. Two execution methods may produce identical data on typical cases yet diverge on `NULL`, type conversion errors, duplicate records, or concurrent state.

## 10. Testing Semantics Instead of Just Checking Whether the Program Runs

To verify a specification and engine, check both results and meaningful behaviors:

1. **Example-based testing:** create small inputs and determine valid results beforehand. Include empty data, duplicate records, missing values, and boundary values right at thresholds.
2. **Property-based testing:** check invariants that must always hold, such as every returned row having `status = 'PAID'`, or every solution satisfying all constraints.
3. **Differential testing across execution methods:** if the same specification can run on multiple engines or plans, compare results under exact semantic rules, including ordering and duplicate handling.
4. **Empty-result testing:** confirm the engine properly distinguishes between an empty result set, no solution found, execution error, and an unconverged state.
5. **Side-effect testing:** monitor write operations, network calls, resource creation/deletion, and retry behavior.
6. **Measure performance separately from correctness:** use representative data to measure time, memory, access counts, and resource cost. A fast plan only has value when semantics remain intact.

For SQL, compare results of equivalent plans or queries on data containing `NULL` and duplicates. For Java Stream, test both sequential and parallel pipelines, especially with ordering requirements or collectors. For constraints, check every returned solution and completeness when enumerating all solutions. For desired state, check both post-convergence state and behavior upon reapplying configuration.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Semantics is only the final result | Semantics also defines operation meanings, guaranteed ordering, errors, and observable side effects. |
| Declarative semantics dictates the exact steps the engine must run | Specifications usually define guaranteed results and behaviors; the engine picks physical plans within those bounds. |
| Two programs returning the same result on one dataset are equivalent | All valid inputs must be considered, along with ordering, errors, duplicates, timing, state, and side effects. |
| Having multiple solutions means the engine did something wrong | If the specification states only constraints, multiple solutions can all be valid. |
| Optimization only needs to make the program faster | Optimization must preserve semantics before considering performance. |
| A syntactically valid desired-state config means the system reached target state | Observe the controller and actual state to confirm convergence. |

## 12. Self-Check Questions

Consider the requirement: "Return the names of customers whose total paid order value is greater than one million, sorted descending by total value."

- Which part of the requirement defines the **valid result set**?
- Why is descending order part of the semantics that must be preserved?
- Which physical steps can the database engine change when executing the query?
- If two customers have the same total value, has the specification determined the order between them?
- If the data contains `NULL` or duplicate orders, what needs to be added or verified?

Next, consider a Stream pipeline whose `map` function calls an external service. Why can running the pipeline in parallel or skipping a call alter observable behavior, even if the final list of values looks the same?

Being able to answer these questions allows us to clearly distinguish the meaning committed by a specification from how the engine organizes execution. That is the foundation for reading, designing, optimizing, and testing declarative programs soundly.
