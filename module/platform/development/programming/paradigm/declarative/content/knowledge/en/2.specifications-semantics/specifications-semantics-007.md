# Determinism and Cases Where Multiple Results Are Equally Valid

A declarative specification typically describes conditions that results must satisfy. A specification may prescribe a single unique result, yet it can also allow multiple distinct results that are all valid. For instance, a SQL query can return the right set of rows without specifying order; a constraint problem can have multiple solutions; a scheduler can place the same application onto different machines while still satisfying all requirements.

It is important to distinguish **results permitted by the specification** from **the result a specific run happens to produce**. If a specification permits multiple results, having two runs return different results is not sufficient evidence of a bug. Conversely, if the program needs a stable result yet the specification does not state how to select it, hard-to-reproduce bugs can surface when data, engine, version, or parallelism changes.

In declarative programming, this distinction is especially critical for SQL, Java Stream, logic programming, constraint solvers, DSLs, and desired-state configurations. Because tools can choose plans or solutions automatically, designers must specify exactly which properties must remain stable and which are free to vary.

## 1. What Is Determinism?

A system is deterministic with respect to an input when the same input and the same relevant environmental conditions always produce the same observable result. Environmental conditions can include data, engine version, configuration, time, external state, event order, and random sources.

A specification can be modeled as a set of permitted results:

\[
S(x) = \{y \mid y \text{ satisfies specification for input } x\}
\]

Where:

- If \(S(x)\) contains exactly one observable result, the specification uniquely determines that result.
- If \(S(x)\) contains multiple results, the specification permits multiple ways to satisfy it.
- If \(S(x)\) is empty, no result satisfies it; the problem may be infeasible or the constraints contradictory.

This is a contract-level view. A specification can permit multiple concrete results while still uniquely determining certain common properties. For example, two SQL execution plans may differ yet return the same multiset of rows. Two application placement layouts may differ yet both guarantee the required replica count and resource limits. In such cases, ask at which level determinism is being evaluated.

### Concrete Results and Observational Equivalence

Not every internal difference matters to users. Two results are observationally equivalent if all properties cared about by the public contract are identical.

For instance, a database might use an index scan on one run and a sequential scan on another. If result content is identical under query semantics, plan differences do not alter the business result. Similarly, two different nodes may host the same workload while still meeting replica count, availability zone, and resource requirements.

Therefore, when calling a specification deterministic, clarify **which aspect of the result is determined**: value, element set, cardinality, order, selection of one solution, final state, or even the execution plan.

## 2. Distinguishing Multiple Valid Results from Underspecified Behavior

These two situations are often confused:

**The specification intentionally permits multiple results.** This is a deliberate design choice. The system only needs to guarantee every result satisfies the stated constraints. For instance, a scheduling problem allows any conflict-free schedule meeting resource limits.

**The specification omitted a required property.** The author may assume results always have a stable order or selection rule, yet the actual contract fails to specify it. Consequently, different implementations or runs exhibit different behaviors. This is a specification defect if the omitted property actually matters to callers.

Some platforms also distinguish *implementation-defined* behavior from *unspecified* behavior. Implementation-defined behavior is chosen by the implementation in a documented or regulated manner; unspecified behavior lets the implementation pick freely within allowed bounds without necessarily committing to a specific choice. Exact terminology depends on the language or standard under review, so consult platform documentation rather than assuming all differences are random.

**Nondeterministic does not mean random either.** A scheduler may pick a task depending on CPU scheduling timing, machine load, or which event arrives first. That choice is not necessarily sampled randomly; it is simply not pinned down to a single result by the contract.

## 3. SQL Example: Results Have No Default Order

SQL describes the data to retrieve. If a query lacks `ORDER BY`, the application must not assume rows will always appear in insertion order, primary-key order, or the order of a previous run.

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID';
```

The query above defines the row selection condition, not the display order. The database may return rows in a different order after index creation, statistics updates, data changes, version upgrades, or picking another execution plan. If the contract only requires the right matching rows, that remains a valid result.

When a UI or API requires stable ordering, state the order explicitly:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY order_id ASC;
```

If the sort key is not unique, order among rows with equal values remains undetermined. For example:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY amount DESC;
```

Multiple orders can share the same `amount`. If the application needs a total, stable order, add a unique tie-breaker key:

```sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY amount DESC, order_id ASC;
```

`ORDER BY amount DESC, order_id ASC` specifies both primary and secondary criteria. For paginated queries, this is crucial: without stable ordering, a row can appear on multiple pages or be skipped when data changes. In systems with concurrent updates, also consider transaction isolation levels or snapshot mechanisms to ensure pages are read from a consistent view of data.

### Set, Multiset, and Order Are Three Different Concepts

SQL typically uses bag (multiset) semantics: a row can appear multiple times if the query produces duplicates. Only `SELECT DISTINCT` removes duplicate rows over selected columns. Thus, separate three questions:

- Which values are returned?
- How many times does each value appear?
- In what order are rows arranged?

A test comparing two results as ordered lists may fail even when the query satisfies a contract that does not require ordering. Conversely, converting results to a set for comparison can mask bugs that drop or duplicate rows. The comparison method must match the specified semantics: ordered comparison, multiset comparison, or set comparison.

## 4. Java Stream Example: Selecting One Element and Parallel Processing

Java Stream allows describing data processing pipelines. Some operations preserve encounter order for ordered sources; others let the engine freely pick results or process elements in varying orders.

For example, `findAny()` only asks for any matching element:

```java
Optional<Order> selected = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .findAny();
```

If multiple orders match, any one of them is a valid result. When the pipeline runs in parallel, `findAny()` can return whichever element is conveniently found first. If the business requires the first element in encounter order of an ordered stream, use `findFirst()`:

```java
Optional<Order> firstPaid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .findFirst();
```

`findFirst()` carries the contract of choosing the first element in encounter order; `findAny()` prioritizes flexibility. Choosing which operation to use is a semantic decision, not merely a performance choice.

### Processing Order Is Not Always Output Order

For a stream with encounter order, `forEach()` on a parallel stream does not guarantee the action is invoked in encounter order. If action order is a requirement, `forEachOrdered()` expresses that requirement:

```java
orders.parallelStream()
    .filter(order -> order.status() == Status.PAID)
    .forEachOrdered(this::publish);
```

Requiring order preservation can reduce parallel execution opportunities. Impose it only when ordering matters to the contract, such as emitting events that must be serialized. If elements are independent, letting the pipeline process freely helps the runtime utilize more cores.

### Reductions Must Match How Work Is Partitioned

A reduction used in parallel processing must have appropriate algebraic properties, especially associativity and an identity value matching the API contract. For example, non-overflowing integer addition is associative:

\[
(a+b)+c = a+(b+c)
\]

Thanks to this, the engine can split data into groups, compute partial sums, and combine results. For floating-point numbers, addition may not be associative due to rounding error:

\[
(a+b)+c \ne a+(b+c)
\]

in certain cases. Therefore, changing grouping during parallel execution can slightly alter floating-point sums. If business requirements demand exact reproducibility, choose an appropriate numeric representation and computation strategy, or define acceptable error tolerances.

Furthermore, avoid lambdas with side effects on shared state in parallel pipelines without explicit synchronization and a clear contract. A readable declarative pipeline can still produce unpredictable results if internal actions depend on execution order.

## 5. Logic and Constraints: Multiple Solutions Can All Be Valid

In logic programming and constraint solving, specifications typically define relations among variables. The engine searches for values satisfying those relations. Not every problem has exactly one solution.

Consider the constraint system:

\[
x+y=10, \quad x\geq 0, \quad y\geq 0
\]

If \(x\) and \(y\) are integers, pairs \((0,10)\), \((1,9)\), ..., \((10,0)\) are all solutions. If the specification only requires finding a solution, a solver returning any of those pairs satisfies it. If the business wants to balance the two values, add an optimization criterion or constraint:

\[
\text{minimize } |x-y|
\]

Now the problem has a selection objective. If multiple equivalent optimal solutions still remain and a single result is needed, add a tie-breaking rule, such as preferring the smallest \(x\).

In Prolog, a relation can generate multiple solutions:

```prolog
member(X, [red, green, blue]).
```

The query `member(X, [red, green, blue]).` can yield `red`, `green`, and `blue` sequentially as the caller asks for more solutions. Enumeration order can be influenced by clause order and the system's search strategy. If the contract cares only about the satisfying set, do not treat enumeration order as a business rule unless environment documentation commits to it.

### First Solution Is Not Necessarily the Best Solution

A solver may be asked to:

- Find any solution to confirm the problem is feasible.
- Enumerate all solutions for the user or a downstream step to choose from.
- Optimize an objective function to find the best solution.
- Find a good solution within time or resource limits.

These requests are different. "Has a solution" does not mean "found an optimal solution." "Found an optimal solution" still might not uniquely identify a single configuration if multiple solutions share the same objective value. The specification must state stopping conditions, optimization criteria, and how ties among optimal solutions are handled.

## 6. Desired State: Same Goal, Multiple Valid Deployments

A desired-state configuration describes the target state. A controller or orchestrator works to move the actual state toward that state. Multiple deployment layouts can satisfy the same specification.

For instance, requiring three replicas of a service can be satisfied by many placements across different nodes, as long as resource constraints, availability zones, affinity, and deployment policies are satisfied. If the specification does not pin specific nodes, the scheduler is free to pick suitable locations.

This is advantageous because the system can adapt when nodes fail, load shifts, or resources are added. However, applications should not depend on a replica always living on a specific node unless the configuration declares that requirement.

### Convergence Does Not Mean Every Step Is Identical

The controller can observe actual state, compute drift, and apply changes. Step ordering can differ across reconciliation loops; what matters is whether the final state satisfies invariants and targets.

A system is convergent when repeated rule applications eventually bring state to a suitable stable state under resource and failure assumptions. A related concept is order-independent convergence (confluence): multiple application orders of steps lead to the same final state. This property is useful, though not automatically present in every controller or pipeline.

Do not confuse convergence with idempotency. An operation is idempotent when repeated application does not alter the outcome after the first application according to the operation's definition. Idempotency makes retries safer, yet a set of idempotent operations can still be order-dependent if they overwrite the same state. For stable convergence, examine conflicts, ordering, retries, and conflict-resolution rules together.

## 7. When Are Multiple Results an Advantage vs. a Problem?

Permitting multiple results is good design when the system gains freedom to optimize or adapt while preserving requirements. Common benefits include:

- The engine can pick query plans matching current statistics and resources.
- A solver can answer feasibility problems without expensive optimization.
- A scheduler can distribute workloads flexibly as infrastructure changes.
- A parallel runtime can choose execution orders that boost throughput.

However, multiple results become a problem when callers implicitly rely on an unspecified choice:

- A UI displays stable row order even though the query has no `ORDER BY`.
- Code uses `findAny()` while business logic expects the latest order.
- A solver returns a feasible solution when the system needs an optimal solution.
- A scheduler places workloads anywhere while an undeclared data-residency zone is required.
- Tests run once and accidentally depend on the engine's choice in that environment.

A useful question is: **if the engine picks a different valid result tomorrow, is the system still correct according to business requirements?** If yes, keeping the specification flexible may be a good choice. If no, add the missing selection rule or constraint property.

## 8. Designing Clear Specifications When Multiple Results Exist

When writing a specification, describe correctness conditions first, then decide whether result selection must be pinned down.

### State Invariants and Validity Conditions Explicitly

For example, instead of saying "pick a good node," state verifiable conditions:

- The node must have sufficient free CPU and memory.
- The workload must run in an allowed zone.
- Do not place two replicas of the same fault group on a single failure domain when high availability is required.
- Ready replica count must meet the required threshold.

These conditions define the valid choice set. If multiple nodes still qualify, the scheduler can choose via its own strategy.

### Add Tie-Breaking Rules When a Unique Result Is Needed

If stable ordering is needed, use a unique secondary sort key. If picking one record is needed, state the priority criterion and tie-handling rule. If a unique optimal solution is needed, add tie-breakers among solutions sharing the same objective value.

For instance, the requirement "order with the largest amount" can still return multiple orders if amounts tie. A unique specification could be: pick the order with the largest `amount`, and if tied, pick the smallest `order_id`. Secondary rules turn ambiguous selection into a testable rule.

### Distinguish Result Requirements from Implementation Requirements

Specifications should generally focus on what callers can observe. Fix execution order, query plans, or deployment placement only when they carry business, operational, or compliance significance. Over-constraining internal details can deprive the engine of optimization opportunities and make tool upgrades harder.

## 9. Testing Determinism and Multiple Valid Results

Testing strategies must match the contract. If a specification permits multiple results, tests should not compare against a single hardcoded output. Check the properties that every valid result must uphold.

| Contract Type | Appropriate Testing Approach | What to Avoid |
|---|---|---|
| Unique result | Exact comparison against expected result | Ignoring environment or data influencing the result |
| Unordered element set | Compare as set if duplicates are absent, or as multiset if counts matter | Comparing list order when the contract does not specify it |
| One of many valid solutions | Verify returned solution satisfies all constraints | Hardcoding one arbitrary solution as the sole standard |
| Multiple solutions needing full enumeration | Verify solution set with no omissions or invalid solutions | Checking only the first few solutions |
| Optimal result | Verify feasibility and optimal objective value | Equating feasible solutions with optimal solutions |
| Converged state | Verify invariants, readiness conditions, and recovery capability | Assuming all intermediate steps always occur in the same order |

Supporting techniques:

- **Property-based testing:** generate diverse inputs and verify invariants instead of checking only one example.
- **Repeated and parallel testing:** run under varying concurrency levels, input orders, or configurations to surface hidden dependencies.
- **Compatibility testing:** run across supported engine versions to uncover implementation-dependent assumptions.
- **Differential testing:** compare implementations under the same contract, normalizing outputs according to exact semantics before comparing.
- **Boundary testing:** check no-solution cases, multi-solution cases, tied elements, empty data, and duplicate data.

For results involving randomness or execution-schedule dependencies, record the seed, inputs, versions, and environment info for reproduction when needed. However, a seed only helps reproducibility when other sources of variation are also controlled; it does not by itself turn a parallel algorithm or a multi-result contract into a deterministic algorithm.

## 10. Checklist When Reading or Writing a Declarative Specification

Before judging a result right or wrong, answer:

1. Which inputs are considered identical? Are there dependencies on data, time, external state, version, or configuration?
2. Does the specification define a value, cardinality, order, solution, final state, or execution plan?
3. Can multiple results satisfy it simultaneously? If so, in which properties are they equivalent?
4. Are multiple results intentional or caused by an omitted critical criterion?
5. Does the caller need a unique result, cross-run stability, or optimization against a specific criterion?
6. If multiple results exist, which invariant will tests verify instead of relying on one example output?
7. Can the engine change its choice upon upgrade, data change, or parallel execution?

When reproducibility is required, clarify the scope that must be reproducible: same business value, same output order, same solution, or same execution plan. Each level demands different constraints. Do not demand absolute determinism across the entire system if only one output property needs stability.

## Conclusion

Determinism is a property of a contract at a specific observation level. A specification can permit multiple results that are all valid; that creates room for the engine to optimize, parallelize, and adapt. Problems arise when callers rely on a choice the specification never committed to. Define invariants, distinguish a unique result from a valid result set, add tie-breaking rules when business logic requires them, and test faithfully to the contract's semantics.
