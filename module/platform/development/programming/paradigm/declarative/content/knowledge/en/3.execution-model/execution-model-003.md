# Logical Plan and Physical Plan

## Objectives

After this lesson, you will be able to:

- Explain why a declarative description can be translated into multiple different ways of executing.
- Distinguish a **logical plan**, which describes the computation to perform, from a **physical plan**, which describes the concrete algorithms and resources used.
- Read an SQL query plan, recognizing relational operations and physical execution operators.
- Understand how Java Stream pipelines, logic/constraint engines, and desired-state reconcilers organize execution.
- Evaluate the impact of statistics, cost, ordering, parallelism, and side effects when an engine selects or changes a plan.

## 1. Why Separate the Two Kinds of Plans?

Declarative programming allows the author to describe results, relations, rules, constraints, or a desired state. The execution system must interpret that description and then decide how to produce the result.

For example, an SQL statement may ask for paid orders, joined with customers, summed by region, and sorted by total amount. The author focuses on the result set and computation rules. The database must decide how to read tables, how to join data, how to group, where to store intermediate results, and how to distribute work.

Those are two distinct levels:

- **Logical plan** answers: which operations must be performed and how do they relate to produce a semantically correct result?
- **Physical plan** answers: which algorithms, data structures, processing order, and resources will be used to perform those operations?

The conversion process can be pictured as follows:

```text
Declarative description
      |
      v
Parsing and semantic checking
      |
      v
Logical operation tree / graph
      |
      v
Logical rewriting and optimization
      |
      v
Selection of physical operators and strategies
      |
      v
Physical plan
      |
      v
Execution engine
      |
      v
Observable result
```

Not every technology exposes both plans or has a separate optimizer like a database management system. This is a very useful analytical model for understanding the difference between **meaning that must be preserved** and **implementation that can vary**.

## 2. Logical Plan: Describing the Computation to Perform

A logical plan is an intermediate representation of a program or query at the semantic level. It describes the operations and dependencies between them, relatively independent of storage details and concrete algorithms.

In relational data querying, common logical operations include:

| Operation | Meaning |
|---|---|
| Scan / Relation | Retrieve data from a relation or data source |
| Selection / Filter | Retain rows satisfying a condition |
| Projection | Retain only required columns |
| Join | Combine relations based on a condition |
| Aggregate / Group | Group rows and compute sum, count, average, etc. |
| Distinct | Remove duplicate rows according to defined semantics |
| Sort | Require ordering by a key |
| Limit | Bound the number of rows returned |
| Union | Combine results from branches under set or multiset rules |

Names and representations vary across engines. A system may use a tree, a graph, or another intermediate structure.

### 2.1. Example of a Query and Logical Tree

Suppose we need the top 20 regions by total paid order value, counting only active customers:

```sql
SELECT c.region, SUM(o.amount) AS total
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE c.active = TRUE
  AND o.status = 'PAID'
GROUP BY c.region
HAVING SUM(o.amount) > 1000000
ORDER BY total DESC
LIMIT 20;
```

An initial logical representation can be shown as the following tree:

```text
Limit(20)
  |
Sort(total DESC)
  |
Filter(total > 1000000)       -- HAVING
  |
Aggregate(
  group by c.region,
  sum(o.amount) -> total
)
  |
Join(c.id = o.customer_id)
  |                         |
Filter(c.active = TRUE)   Filter(o.status = 'PAID')
  |                         |
Scan(customers)           Scan(orders)
```

The tree shows the required relationships among filtering, joining, grouping, group filtering, sorting, and limiting. It does not yet state whether tables are read via index or full scan, whether the join uses hash or merge, or where intermediate data is stored.

In this example, `WHERE` conditions are placed near their respective data sources. The `HAVING` condition sits after grouping because it checks the aggregated value. This is a semantic distinction: a group-filter condition cannot arbitrarily be moved into a per-row filter.

### 2.2. A Logical Tree Is Not a Sequential Translation of the SQL Text

An SQL statement is written with clauses such as `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `HAVING`, and `ORDER BY`. This syntactic order helps the reader describe the query. It does not force the engine to run strictly in textual order.

The engine parses the query into an internal representation and checks table names, columns, data types, access permissions, and semantic rules. Afterward, it can rewrite that representation.

For example, the optimizer can:

- Push filter conditions closer to the data source.
- Drop unnecessary columns from intermediate steps.
- Change table join order.
- Combine or eliminate certain intermediate operations.
- Transform how limits and sorting are performed when semantics permit.

The post-optimization logical plan may look structurally different from the initial tree, yet it must preserve the observable results promised by the query contract.

### 2.3. Logical Rewriting Must Preserve Semantics

A valid rewrite must preserve what the program or query promises. One cannot simply glance at two similar-looking expressions and conclude they can be swapped.

For example, an optimizer can push `status = 'PAID'` closer to the `orders` source before joining with `customers`. That usually reduces the number of rows entering the join.

However, pushing predicates across an *outer join*, expressions involving `NULL`, impure functions, functions whose output varies over time, or limit/sort operations requires careful examination. A transformation is valid only if it preserves semantics in all relevant cases.

Some common rewrites:

**Predicate pushdown**

```text
Filter(condition)
  |
Join(A, B)

can be transformed into:

Join(
  Filter(condition_A, A),
  B
)
```

This helps when the condition depends only on data from A and the transformation is valid for the join type.

**Projection pruning**

If the output needs only `customer_id` and `amount`, the engine can avoid reading or passing columns unused by subsequent steps, provided the data source and storage format support it.

**Join reordering**

For suitable inner joins, the engine may join A with B first or B with C first. The better order depends on post-filter row counts, data sizes, indexes, partitioning, and data exchange costs.

These rewrites are logical-level decisions. They reduce work or alter the representation structure before the engine picks physical algorithms.

## 3. Physical Plan: How Operations Are Executed

A physical plan binds logical operations to concrete algorithms, data structures, and execution mechanisms.

For example, the logical `Join` operation can be implemented using several algorithms:

| Physical Operator | High-Level Behavior | Typically Suitable When |
|---|---|---|
| Nested-loop join | For each row on one side, find matching rows on the other side | One side is small; an appropriate lookup index exists |
| Hash join | Build a hash table from one side and probe by key from the other side | Equality join condition; data fits in memory or has a spill-to-disk strategy |
| Merge join | Read two sides already sorted by key and advance together | Both sides already share suitable order or sorting cost is acceptable |

Similarly, a data read operation can use:

- **Table scan**: read many or all rows of a table.
- **Index scan / index seek**: use an index to locate matching ranges or rows.
- **Partition scan**: read only relevant partitions when partition pruning applies.
- **Remote scan**: read data over the network from an external source.

Aggregation can use hash aggregate or sort-based aggregate. Sorting can use full sort, top-N sort, or exploit existing order. The engine must also decide whether to materialize intermediate results, use memory or spill to disk, execute in parallel, or exchange data across nodes.

### 3.1. An Illustrative Physical Plan

For the earlier query, a physical plan might take this conceptual form:

```text
Top-N Sort(total DESC, 20)
  |
Filter(total > 1000000)
  |
Hash Aggregate(group by region, sum(amount))
  |
Hash Join(customer_id = id)
  |                            |
Filter active = TRUE        Filter status = 'PAID'
  |                            |
Scan customers              Scan orders
```

This is just one illustrative option. Another engine—or the same engine with different statistics—might choose:

- Reading `orders` via an index on `status`, or a table scan.
- Reading `customers` via sequential scan or index.
- Using a nested-loop join if one side is very small and has an efficient lookup path.
- Using sort aggregate if data is already ordered by the grouping key.
- Performing partial aggregation across multiple workers and then merging results.
- Combining sorting and limiting via top-N rather than sorting the entire result.

The physical plan reflects execution decisions. It can change based on data, statistics, indexes, configuration, system load, and engine version.

### 3.2. Pipelining, Materialization, and Data Exchange

Physical operators can transfer data in several ways:

- **Pipelining**: an upstream operator emits rows or batches one by one to the next operator, limiting intermediate storage.
- **Materialization**: write or hold intermediate results for a subsequent step to read again.
- **Blocking operator**: must collect most or all of its input before emitting output, such as a full sort or certain aggregations.
- **Exchange / shuffle**: redistribute data across threads or machines in a parallel/distributed system.

Pipelining can reduce memory usage and time-to-first-row latency. Materialization may be necessary when data must be reread, sorted, or used to build a lookup structure. Shuffling enables work distribution but incurs network and synchronization overhead.

No single option is always best. For instance, a hash join needs to build a hash table; if it exceeds memory, the engine may have to partition and spill to disk. A parallel plan can reduce CPU time yet become bottlenecked by network, skewed data distribution, or resource contention.

## 4. How Does the Engine Choose a Plan?

Optimizers usually combine rewrite rules with cost estimation. Some systems use multiple phases or different search strategies.

### 4.1. Rule-Based Optimization

The optimizer relies on transformation rules known to be valid under specific conditions. For example:

- Push filters closer to the source.
- Prune unnecessary columns.
- Fuse compatible transformations.
- Simplify constant expressions.
- Remove operations that do not affect the result.

The advantage is that rules are usually easy to explain and have low optimization overhead. The limitation is that rules alone cannot always pick the best strategy among multiple physical alternatives.

### 4.2. Cost-Based Optimization

The optimizer generates or considers alternative plans and estimates their cost. For data queries, factors may include:

- Estimated row counts after each filter or join.
- Number of data pages to read.
- CPU cost for comparisons, hashing, sorting, and aggregation.
- Memory required for hash tables or intermediate data.
- Disk read/write cost when spilling from memory.
- Network and data exchange cost in distributed systems.
- Degree of parallelism and ability to utilize available resources.

A conceptual model:

```text
EstimatedCost(plan) =
    I/O cost
  + CPU cost
  + memory / spill cost
  + network / exchange cost
  + coordination cost
```

This is a categorization of cost components, not a fixed formula shared by all DBMSs. Each engine has its own model, units, and calibration.

The optimizer may pick the plan with the lowest estimated cost among the alternatives it considered. That does not guarantee the chosen plan will always be the fastest in practice, because estimates can be wrong and the execution environment can change.

### 4.3. Statistics and Cardinality Estimation

Statistics help the engine estimate row counts, value distributions, predicate selectivity, and key duplication.

Suppose a table has 10 million orders. The predicate `status = 'PAID'` might retain 5% of rows or 95% of rows. Choosing between a full table scan and an index depends on selectivity, storage layout, random access cost, and many other factors.

If statistics are stale or fail to capture skewed distributions, the engine can misestimate. An estimation error at one filter can propagate through joins and aggregations, leading to poor join order or algorithm choices.

Therefore, when a query is slow, do not look only at the SQL text. Compare:

- Estimated rows versus actual rows.
- The chosen plan against the data and filter conditions.
- Existing indexes, partitions, and statistics.
- Steps with unusual time, memory, or intermediate data volume.

### 4.4. Adaptive Optimization and Runtime Plans

Some engines can adjust parts of a strategy once actual data is observed, such as switching join methods or redistributing work when initial estimates no longer fit.

Adaptive optimization helps mitigate some estimation errors, though it does not erase the cost of initial decisions. Moreover, not every engine supports it, and the scope of adaptation varies by system.

Distinguish:

- **Plan generated before execution**: the approach the engine intends to take based on available information.
- **Actual plan at runtime**: the operators, branches, and adjustments that actually occurred.
- **Actual results**: observed rows, time, memory, I/O, network, and errors.

Reading only the estimated plan without runtime measurements can miss problems caused by real data or system load.

## 5. Inspecting Plans in SQL

Databases typically provide commands or interfaces to inspect query plans. Exact syntax depends on the DBMS:

```sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Some systems offer a runtime analysis form, such as `EXPLAIN ANALYZE`, to show actual row counts and operator timings. Consult the documentation of the DBMS in use because option syntax, meanings, and side effects differ.

When reading a plan, look for:

1. **Access path**: how tables are scanned, which indexes are used, and whether partitions are pruned?
2. **Join strategy**: nested-loop, hash join, or merge join?
3. **Estimated rows vs. actual rows**: are estimates close to reality?
4. **Filter placement**: are predicates applied early and in the right place?
5. **Sort and aggregate**: are there large sorts, memory-heavy hash aggregates, or disk spills?
6. **Parallelism and exchange**: is there data redistribution, synchronization waits, or worker skew?
7. **Actual time and resource usage**: which operator takes the time, and what do I/O and memory look like?

Do not conclude a plan is good merely because it shows many index scans, few rows displayed, or a low cost number. Interpret numbers in context: data size, caching, concurrent load, and latency requirements.

Analysis commands may actually execute the query. For statements with side effects or impure functions, check documentation and environment before using an executing option. Do not run live analysis directly on data-modifying operations without clearly determining scope and rollback capability.

## 6. Execution Plans in Java Stream

Java Stream embodies a declarative style at the API level: the caller describes a sequence of transformations on a data source. Stream is not a clone of an SQL query optimizer. It has its own pipeline model and execution contract.

Example:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .sorted()
    .limit(20)
    .toList();
```

The pipeline can be described at the logical level:

```text
Source(users)
  |
Filter(User::isActive)
  |
Map(User::name)
  |
Sorted
  |
Limit(20)
  |
Terminal(toList)
```

At the execution level, the Stream engine organizes source traversal, invokes transformation functions, and collects results. Key points:

- Intermediate operations are typically lazy; they build the pipeline and are processed only when a terminal operation runs.
- Operations like `filter` and `map` typically process elements through the pipeline one by one.
- Stateful operations like `sorted` must retain information about multiple elements before emitting sorted results.
- Short-circuiting operations like `limit`, `findFirst`, or `anyMatch` can stop early once enough results are obtained.
- `stream()` and `parallelStream()` differ in how work is divided; parallel streams rely on source splittability, usually via `Spliterator`, and the library's parallel execution mechanism.

Do not assume Stream has a global optimizer that can freely reorder any operations like a query optimizer. Pipeline order is often part of the semantics. For example, swapping `filter` and `map` is only valid when expressions and types permit while preserving guaranteed results and behavior.

For parallel streams, combining operations must satisfy the reduction contract, especially associativity of the combiner. A transformation function with shared mutable state or side effects can cause race conditions, unpredictable results, or negate parallelism benefits.

Prefer pure transformations, avoid mutating the source during processing, and do not rely on callback invocation counts outside the contract. When element order is required, use operations and terminal operations with matching guarantees—such as `forEachOrdered` when preserving encounter order during iteration actions.

## 7. Logic and Constraint Engines: From Rules to Search Strategy

In logic programming, the author describes facts, relations, and rules. The engine searches for answers. The logical-level plan expresses which rules and relations apply; the physical strategy reflects how the engine searches and reasons.

Example:

```prolog
parent(alice, bob).
parent(bob, carol).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).

?- ancestor(alice, Who).
```

The logical description asks for `Who` values satisfying the `ancestor` relation. A Prolog engine may use unification, depth-first search, backtracking, and goal ordering to find solutions.

The same relation can be organized or evaluated using different strategies in a Datalog system or another inference engine. For example, forward chaining can derive new facts from known data; backward chaining starts from the query and seeks conditions to prove. For recursive queries over large datasets, some engines use semi-naive evaluation to avoid recomputing already-known results.

In constraint programming, the author describes variables, domains, and constraints. The solver must decide variable selection order, value trial order, constraint propagation algorithms, and search-space pruning.

Example:

```text
x, y are integers
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
```

The constraint model is the logical description. A solving strategy might:

1. Propagate constraints to narrow domains.
2. Pick the next variable using a heuristic.
3. Split the domain or try a value.
4. Continue propagating constraints.
5. Backtrack if the current branch hits a conflict.
6. Stop when enough solutions are found or a stopping condition is met.

Variable selection, value ordering, and propagation strategies are solver decisions. They can make solve times vary dramatically even when the constraint model is unchanged.

When evaluating results, distinguish:

- Satisfiable (*satisfiable*).
- Unsatisfiable (*unsatisfiable*).
- Found one solution vs. enumerated all solutions.
- Proven optimal vs. best solution found within a time limit.
- Normal solver termination vs. stopping due to timeout or resource limit.

A declarative model does not automatically guarantee the engine will find every solution within every time limit. Read the solver's contract carefully.

## 8. Desired State: From Target State to Reconciliation

In a desired-state system, the user describes the state that should exist. A controller observes actual state, compares it with desired state, and performs corrective actions.

For example, a Deployment requests three replicas of an application. Desired state is represented in a manifest; the Kubernetes API stores the object; controllers watch and reconcile related resources.

Three layers can be distinguished:

| Layer | Question |
|---|---|
| Desired description | What state should the system be in? |
| Reconciliation decision | What changes need to happen to move closer to that state? |
| Execution and observation | Have resources been created/updated, and what is the current actual state? |

Unlike a query planner that usually builds a plan for a single execution, a desired-state controller typically runs a repeated reconciliation loop. Each pass observes current state and addresses discrepancies. Therefore, the "plan" may be a sequence of reconciliation decisions over time, not necessarily a fixed physical operator tree.

Key points to note:

- Actual state may converge gradually rather than instantaneously.
- An action may be retried after an error or timeout.
- A controller may execute the same logic many times.
- Multiple controllers may act on related resources concurrently.
- Some changes may be delayed due to quotas, permissions, insufficient resources, or unready dependencies.

Accordingly, corrective operations should be safe to repeat (*idempotent*) whenever possible. Design controllers to observe state before changing it and handle resources that are already in the desired state. Test both final state and behavior when reconciliation is re-invoked, fails mid-way, or encounters drifted state.

## 9. DSLs and Declarative APIs: Where Can a Plan Exist?

A DSL or declarative API may produce an intermediate representation before execution. For example, a query builder can construct a query tree, and then a compiler or engine translates it into logical and physical plans.

However, not every API constructs an explicit plan. Three common cases exist:

1. **Build description first, execute later**: the API builds an AST, query object, graph, or configuration; the engine can validate and optimize before running.
2. **Direct interpretation**: the engine reads the descriptive structure and executes piece by piece without exposing a separate physical plan.
3. **Immediate operation calls**: each API call performs an action or mutates state; a chain of calls may look descriptive yet offer little separation between declaration and execution.

When evaluating a DSL or API, ask:

- Is an intermediate representation created?
- Can that representation be inspected, printed, saved, or previewed?
- Does the engine rewrite or optimize the representation before execution?
- Can a plan be reused with different parameters?
- Which ordering belongs to semantics and which is merely an implementation choice?
- Do side-effecting actions happen when building the description or during execution?

These questions help determine how strongly an API separates description from execution.

## 10. Reading, Testing, and Evaluating Plans

A plan is useful only when evaluated against contracts and real data. A simple-looking plan can run slowly due to data skew, I/O, network, or memory overhead.

### 10.1. Testing Logical Correctness

First, verify that the plan preserves semantics:

- Does the result contain the exact required set of elements and values?
- Are filter conditions applied at the proper row or group level?
- Do joins follow the right rules for unmatched rows and `NULL` values?
- Is required ordering preserved when the contract demands it?
- Are aggregations, distinct, limit, and transformations accurate on boundary data?

Small datasets with clear expected outputs can be used to test rewrites and edge cases.

### 10.2. Measuring Execution Performance

When measuring performance, record:

- Total time and per-operator time if provided by the engine.
- Estimated rows versus actual rows.
- Peak memory and data spilled to disk.
- Read/write counts and volume of data transferred over the network.
- CPU utilization, worker count, and load skew.
- Impact of caching, concurrent load, and data size.

Compare on the same data, conditions, and a sufficiently stable environment. A single run is not enough to conclude one plan is always faster.

### 10.3. Testing Side Effects and Repeatability

Engines may defer, skip, repeat, or parallelize work according to their own contracts. Therefore:

- Avoid placing unnecessary side effects in declarative pipeline callbacks.
- Do not assume a callback is invoked exactly once unless the API promises it.
- Test reduction functions over partitioned data if parallel execution is used.
- Test controllers when reconciliation runs repeatedly, when actions fail, and when state is already right.
- Distinguish plan creation from plan execution to avoid accidentally triggering side effects during preview.

### 10.4. Testing Limits and Abnormal Cases

A plan may work well on small data yet fail at scale. Test:

- Empty data and very large datasets.
- Uniform distributions and skewed distributions.
- Highly duplicated join keys and nearly unique keys.
- `NULL` values, unexpected values, and boundary data types.
- Out-of-memory, I/O errors, timeouts, and network interruptions.
- Data sources changing while the system is processing, if the model allows it.

For solvers, test satisfiable, unsatisfiable, multiple-solution, and timeout cases. For desired-state systems, test drift, resource shortages, and retried actions.

## 11. Common Misconceptions

**"The logical plan is the actual execution order."** Incorrect. The logical plan describes operations and semantic relationships. The engine still must choose algorithms, access paths, data transfer methods, and resource strategies.

**"The same query always has one physical plan."** Incorrect. Statistics, parameters, indexes, configuration, system load, and engine version can cause the plan to change.

**"The plan with the lowest cost definitely runs fastest."** Incorrect. Cost is a model-based estimate. Stale statistics, skewed distributions, or changing environments can make actual runtime differ from predictions.

**"Push every filter down as deep as possible."** Incorrect. Rewrites must preserve semantics, especially around outer joins, `NULL`, impure functions, windows, limits, and ordering.

**"Java Stream automatically optimizes every operation like SQL."** Incorrect. Stream has pipelines and certain execution optimizations, but operation order and API contracts still matter. You cannot assume the engine freely reorders transformations.

**"Having a desired plan means the state is already complete."** Incorrect. In desired-state systems, controllers may need multiple reconciliation rounds and actual state may temporarily differ from desired state.

**"Inspecting a plan is always a read-only operation."** Not always. An analysis command may actually execute the query; functions or statements with side effects must be handled carefully.

## 12. Practical Workflow for Analyzing a Declarative System

When encountering a query, pipeline, constraint model, or manifest, follow these steps:

1. **Identify the input description**: result, rules, constraints, or desired state?
2. **Find the logical representation**: what tree, graph, rule set, pipeline, or configuration does the system turn the description into?
3. **Determine valid transformations**: what can the engine rewrite while preserving semantics?
4. **Find the execution strategy**: join algorithms, search order, pipeline splitting, reconciliation actions, or source access methods?
5. **Read actual metrics**: estimated vs. actual counts, time, memory, I/O, network, and execution counts.
6. **Check side-effect contracts**: when and how many times can callbacks, functions, triggers, or controllers be invoked?
7. **Test correctness before optimizing**: ensure results and invariants remain unchanged after plan adjustments.
8. **Re-measure on representative data**: keep changes only when measurements confirm benefit under expected usage conditions.

## Conclusion

A logical plan represents **the computation to perform semantically**; a physical plan represents **how the engine implements that computation with concrete algorithms and resources**. The gap between the two plans is where the optimizer can rewrite expressions, pick access paths, swap algorithms, distribute work, and manage intermediate results.

In SQL, these two levels are commonly made explicit via the query planner and execution plan. In Java Stream, pipeline logic and actual traversal are more closely tied, yet one must still distinguish declarative operations from how the library executes them. In logic/constraint and desired-state systems, declarative models are likewise translated into their own inference, search, or reconciliation strategies.

When reading a plan, examine semantics, execution choices, and runtime metrics together. Doing so lets you explain why a declarative description permits multiple execution strategies, how the engine chooses among them, and what conditions must be tested to guarantee correct results.
