# From Specification to Intermediate Representation and Execution Plan

## 1. Why Is an Intermediate Step Needed?

In declarative programming, the author describes results, relations, or conditions to satisfy. The engine must turn that description into concrete operations on data and resources. Between the statement written by a human and the operations executed by the machine, there is usually one or more layers of intermediate representation (IR).

For example, the following SQL statement describes paid orders whose total amount exceeds a threshold:

```sql
SELECT customer_id, SUM(total_amount) AS spent
FROM orders
WHERE payment_status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000;
```

The author does not specify which file to read, which index to use, how to group in memory, or how to parallelize the data processing. The database management system must understand the meaning of the statement, find a valid execution strategy, and select one suited to the current data and environment.

This process typically goes through these layers:

```text
Source specification
    |
    v
Parsing and semantic checking
    |
    v
Intermediate representation / logical model
    |
    v
Optimization and plan transformation
    |
    v
Physical execution plan
    |
    v
Runtime executes and returns results
```

This is a general model. Some engines merge stages, re-optimize during execution, or use multiple IR forms for different targets. The core point is that the specification is progressively transformed from a problem-domain description into a representation suited to the execution mechanism.

## 2. Analyzing the Specification Before Planning

Before optimizing, the engine must determine whether the specification is valid and meaningful in the current environment. A typical pipeline includes the following tasks.

### Parsing

The parser reads the source string according to a grammar and produces an abstract syntax tree (AST). The AST preserves the structure of the statement, such as column selection, filter predicates, joins, and grouping. The AST strips away formatting details like whitespace or line breaks while keeping the structural relationships needed by subsequent steps.

For example, two queries differing in whitespace but sharing the same syntactic structure can produce equivalent ASTs. If syntax is invalid, the engine stops at the parsing stage and reports an error rather than generating an execution plan.

### Name Resolution and Type Checking

The engine needs to determine which table or data source `orders` refers to, which schema `total_amount` belongs to, what type the `SUM` function accepts, and whether the comparison expression is valid. This process is commonly called name resolution and type checking.

Other semantic checks may include access permissions, function validity, type conversion rules, schema constraints, and language-specific rules. A syntactically valid statement can still be semantically invalid—for example, referencing a nonexistent column or adding two incompatible types.

### Normalization and Semantic Clarification

The engine may normalize expressions, expand aliases, insert explicit type casts, apply default values, or turn shorthand syntax into a canonical form. Normalization allows later steps to operate over a consistent set of representations.

Normalization must preserve meaning. For instance, reordering two expressions is only safe if the operation and expressions have no side effects or order dependencies that would be altered. Null handling, floating-point arithmetic, cast errors, and impure functions must be handled according to the specific semantics of the language.

## 3. What Is an Intermediate Representation?

An IR is a structured model representing a program or computation after analysis. It sits between the source language and the final execution mechanism. An IR can be an expression tree, dataflow graph, relational algebra, operator graph, bytecode, logic model, or a normalized set of constraints.

A useful IR typically has these characteristics:

- **Clear semantics:** each node or operator has a well-defined meaning, such as filter, column projection, join, group, or function call.
- **Easily analyzable structure:** the engine can programmatically traverse, compare, transform, and validate the IR.
- **Low dependence on source syntax:** multiple ways of writing the same logic can lower to the same logical form.
- **Optimization-friendly:** transformations can be applied directly to the IR without re-parsing source text.
- **Lowerable:** the IR can be translated into physical operators, machine code, bytecode, or solver instructions.

There is no single IR shared across all platforms. Databases may use relational algebra; compilers may use SSA (static single assignment); rule systems may use pattern-matching networks; solvers may use variable-and-constraint models. The term "IR" denotes the intermediate representation layer, while its exact structure depends on the problem and engine.

### How Do AST, Logical Plan, and Physical Plan Differ?

These three representations are often loosely grouped together as an "execution tree," yet they serve different purposes:

| Form | Focus | Examples |
| --- | --- | --- |
| AST | Syntactic structure of the source statement | `SELECT`, `WHERE`, `SUM(...)` expression |
| Logical plan | Operations to execute by semantics | Scan, Filter, Project, Aggregate |
| Physical plan | How operations are implemented on concrete resources | Index Scan, Hash Aggregate, Hash Join, Sort |

The AST is close to how the author expresses the statement. The logical plan states how data must be transformed. The physical plan chooses concrete algorithms and operators to perform that work. In practice, an engine may have multiple IRs between these layers.

## 4. From SQL to Logical Plan

Consider the query:

```sql
SELECT customer_id, SUM(total_amount) AS spent
FROM orders
WHERE payment_status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000;
```

A logical plan can be depicted as an operator tree:

```text
Filter: sum(total_amount) > 1000000
  |
Aggregate: group by customer_id, sum(total_amount)
  |
Filter: payment_status = 'PAID'
  |
Scan: orders
```

Reading bottom-up: read data from `orders`, keep paid rows, group by `customer_id` and compute the sum, then retain only groups whose sum exceeds the threshold. Result projection may be represented as a separate operator or merged with Aggregate depending on the engine.

The logical plan describes operations semantically without deciding how to read the table or how to group the data. For example, `Scan` might be executed via a full table scan or an index read; `Aggregate` might use hash aggregation or sort-based aggregation.

## 5. Optimizing the Logical Plan

Once a logical model exists, the optimizer searches for alternative ways of rewriting or ordering operators while preserving results under the guaranteed semantics. This step is critical because many equivalent plans can differ dramatically in execution time, memory, and I/O.

### Predicate Pushdown

Predicate pushdown moves filter conditions closer to the data source when the transformation is valid. In the example above, `payment_status = 'PAID'` can be evaluated right at the scan source. As a result, fewer rows pass through the grouping step.

If the data source supports direct filtering, the engine can ask the source to return only matching rows. This reduces network transfer and downstream work. However, not every predicate can be pushed down: functions unsupported by the source, type casts that could raise errors, or expressions depending on results from prior steps can block the transformation.

### Projection Pruning

Projection pruning retains only columns actually needed for the result or intermediate computations. If a query only needs `customer_id`, `total_amount`, and `payment_status`, the engine does not need to read other large columns such as notes or JSON payloads if the source supports selective reading.

Reducing column count lowers I/O, memory usage, data transfer size, and decoding cost. The optimizer must retain columns required for filters, join keys, grouping, sorting, and output expressions.

### Constant Folding and Expression Simplification

Constant folding precomputes expressions that depend solely on constants. For example, `amount > (100 * 10)` can be normalized to `amount > 1000`. Simple boolean expressions can also be simplified, such as `TRUE AND predicate` into `predicate`.

These transformations must account for numeric types, overflow, division by zero, and when errors occur. An expression capable of throwing an error is not always allowed to be evaluated earlier if doing so changes whether the error occurs in practice.

### Join Reordering

With multiple tables, join order can dramatically change intermediate data sizes. The optimizer may choose to join two smaller sources first before joining with a larger source, provided the joins and conditions permit.

```text
Plan A:                     Plan B:
  Join                       Join
  /   \                      /   \
Join   C                    A    Join
/  \                            /   \
A   B                          B     C
```

The two trees above illustrate two ways of grouping joins. They are equivalent under suitable relational join conditions, yet not all joins can be reordered arbitrarily. Outer joins, predicates involving null, functions with side effects, and ordering constraints can restrict the transformation.

### Deduplication and Computation Sharing

When the same expression appears multiple times, the engine can share it or compute it once if semantics and cost allow. Common subexpression elimination avoids repeating identical calculations. However, if an expression reads the clock, generates random numbers, or has side effects, two calls may be expected to produce different results; merging them would change behavior.

## 6. Choosing a Physical Plan

After choosing a logical plan, the engine must map each operation to a concrete execution method. A physical plan typically specifies operators, data sources, execution order, data transfer mechanisms, and exchange points between processing streams.

Some common choices:

| Logical Operation | Some Physical Execution Methods | When Usually Suitable |
| --- | --- | --- |
| Read data | Table scan, index scan, partition scan | Depends on selectivity, indexes, partitioning, and I/O cost |
| Join | Nested-loop, hash join, sort-merge join | Depends on sizes of both sides, join predicates, and data ordering |
| Aggregate | Hash aggregate, sort aggregate | Depends on group count, memory, and whether data is already sorted |
| Sort | In-memory sort, external sort | Depends on data volume and memory limits |
| Filter | Source-side filter, engine-side filter | Depends on pushdown capability and data location |

For instance, if a table is very large but a filter matches only a small number of rows and a suitable index exists, an index scan can be cheaper than a table scan. If the predicate matches most of the table, a sequential scan can be more efficient because reading an index and then fetching individual rows incurs heavy random I/O.

No single physical operator is always fastest. The choice depends on actual data, statistics, caching, hardware, data distribution, and transfer costs.

## 7. Cost-Based and Statistics-Driven Optimization

A cost-based optimizer (CBO) estimates the cost of candidate plans and chooses a plan predicted to have low cost. Cost may include I/O, CPU, memory, network, source access count, and parallelizability.

To estimate cost, the engine may use:

- Estimated row counts of tables or partitions.
- Number of distinct values (NDV) of columns.
- Data distribution, histograms, and null ratios.
- Index statistics and predicate selectivity.
- Estimated row counts after each filter or join.
- Operator startup cost and per-row processing cost.

For example, if the optimizer estimates that a filter retains 1% of rows, it may prefer an index read and join with the small set first. If that estimate is wrong and the condition actually retains 80%, that plan may be much slower than a sequential scan.

Stale statistics, skewed data, correlated columns, or shifting distributions can make estimates inaccurate. Thus an execution plan that works well on test data may no longer perform well as production data grows or changes distribution. Updating statistics and inspecting plans on representative data are part of operations.

## 8. Static Plans, Adaptive Execution, and Runtime

Some engines generate plans before running (static planning). Other engines can adjust during execution upon observing actual row counts, data skew, or available resources. Adaptive query execution can switch join strategies, partition counts, or shuffle handling after runtime statistics become available.

The runtime is responsible for coordinating physical operators. It manages iterators or pipelines, buffers, threads, memory, data exchange, and error handling. Depending on the engine, data may be processed row-by-row, in batches (vectorized/batch), or across distributed stages.

Two common execution styles:

- **Materialization:** one step produces its entire intermediate result before the next step begins. This may require significant memory or temporary disk space, but is useful when sorting, sharing data, or establishing stage boundaries.
- **Pipelining:** the output of one operator is passed directly to the next operator row-by-row or batch-by-batch. This reduces intermediate storage and can lower latency, though it cannot be applied to every operation.

For example, Filter can immediately pass matching rows to Project. By contrast, Sort usually needs to collect all—or at least a portion—of the data before emitting sorted output. Hash Aggregate must maintain group state; if memory is exceeded, the engine may spill data to disk.

## 9. From Intermediate Representation to Executable Code in Other Models

The AST → IR → plan pipeline does not appear only in SQL. Different systems use different terminology and strategies while sharing the idea of translating a specification into a representation suited for the engine.

### Java Stream

Java Stream builds a pipeline from a source, intermediate operations such as `filter`/`map`, and a terminal operation such as `toList`/`reduce`. Intermediate operations are typically lazy: they describe the pipeline and are only executed when a terminal operation is invoked.

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
```

Conceptually, the pipeline can be viewed as a sequence of stages describing how elements are transformed. The Stream implementation coordinates the data source, Spliterator, and stages to traverse elements. The JVM's JIT compiler may optimize compiled code at runtime. However, Java Stream does not expose a database-style logical/physical plan; one should not assume it has a global query optimizer or freely reorders every operation.

Operations involving encounter order, short-circuiting, stateful operations such as `sorted`/`distinct`, and parallel execution affect how execution proceeds. Functions with side effects or shared state can make results depend on ordering and parallelism. Therefore, understand each operation's contract rather than inferring behavior solely from pipeline syntax.

### Logic Programming and Rule Systems

A logic engine can transform facts and rules into structures for pattern matching and inference. Some systems use backward chaining to solve queries from goals; some use forward chaining and mechanisms like RETE to update matches as facts change. A Datalog system may translate recursive rules into relational operations and evaluate them to a fixed point.

Here, the IR may be a rule dependency graph, a condition network, or normalized relations. The execution plan determines how evidence is searched, evaluation order, and how derived results are maintained. Rule ordering, search strategy, and negation handling can affect performance and sometimes termination.

### Constraints and Solvers

A constraint model is typically translated into an internal representation the solver can process, such as variables, domains, linear expressions, Boolean clauses, or global constraints. The solver may run presolve to eliminate redundant variables or constraints, propagate constraints to narrow domains, and then branch and search.

For a scheduling problem, the IR may store start times, durations, precedence relations, and non-overlap conditions. The search plan may choose variables by degree of constraint, try values using heuristics, and backtrack on conflicts. The solver returns statuses such as feasible, optimal, infeasible, or unknown depending on proof capability and execution limits.

### DSLs and Desired State

A DSL can be parsed and schema-checked before being turned into internal structures. In a desired-state system, configuration may be normalized into a desired resource model. A controller compares that model against actual state and generates the actions needed to converge.

Not every controller compiles into a fixed physical plan. The plan may be a sequence of actions recomputed after each state observation. Therefore, distinguish the finite execution plan of a query from the continuous reconciliation loop of a state-control system.

## 10. Preserving Semantics Under Transformation

An optimizer is only useful if its transformations preserve the meaning of the specification within the language's guarantees. This requirement can be expressed as:

\[
\llbracket P \rrbracket = \llbracket P' \rrbracket
\]

Where \(P\) is the plan before transformation and \(P'\) is the plan after transformation. Equality here means equivalence in observable results and defined semantics, not necessarily the same internal operation order or cost.

Several factors make proving equivalence harder:

- **Nulls and three-valued logic:** two-valued logical transformation laws may fail when UNKNOWN is involved.
- **Ordering and limits:** reordering operations can alter results in the presence of `LIMIT`, `OFFSET`, sorting, or order-sensitive operations.
- **Side effects:** calling APIs, logging, mutating variables, or generating random numbers can cause merging, dropping, or reordering expressions to alter behavior.
- **Errors and type casts:** evaluating an expression earlier can cause an error to happen in cases where the expression previously would not have been evaluated.
- **Approximate arithmetic:** changing how floating-point additions are grouped can introduce differences due to rounding.
- **Concurrency:** parallel execution can alter completion order and how shared state is observed.

Therefore, the engine needs clear rules regarding pure functions, deterministic functions, evaluation order, data types, and consistency. Developers should also avoid putting undeclared side effects into expressions that the engine is permitted to optimize or parallelize.

## 11. Reading and Evaluating an Execution Plan

In SQL, the `EXPLAIN` command or an equivalent tool typically displays the plan. Some engines also provide an `EXPLAIN ANALYZE` mode to run the query and record actual metrics. Distinguish:

- **Estimated rows/cost:** row counts and cost predicted by the optimizer.
- **Actual rows/time:** row counts and time observed during execution.
- **Operator:** the chosen physical operator, e.g., Seq Scan, Index Scan, Hash Join, or Sort.
- **Filter/Join condition:** which operator applies each condition.
- **Buffers/I/O:** amount of data read from cache or storage devices, if provided by the engine.
- **Loops/parallel workers:** number of operator executions and actual degree of parallelism.

When evaluating a plan, look for places where actual rows diverge sharply from estimates, time-consuming operators, steps reading excessive unnecessary data, joins producing huge intermediates, or operations spilling to disk. Then check causes such as stale statistics, missing indexes, unpushable predicates, skewed distributions, or queries that poorly express intent.

Do not optimize based solely on a single cost number. Cost is an internal engine estimate, not actual execution time or a unit directly comparable across all database systems. Measure on data and workload close to production conditions, and verify result correctness after every change.

## 12. Process for Building and Testing an Execution Pipeline

When developing a custom DSL, query processor, or engine, the following sequence can be used:

1. **Define source semantics:** specify inputs, types, nulls, ordering, errors, and side effects.
2. **Design the AST:** represent syntax clearly enough for validation and helpful error reporting.
3. **Perform semantic checks:** resolve names, types, permissions, schemas, and preconditions.
4. **Design the IR:** choose a representation relatively independent of syntax that can be traversed and transformed.
5. **Build the logical plan:** describe the operations to perform according to the specification's meaning.
6. **Optimize under control:** apply transformations with defined validity conditions; verify equivalence via testing or appropriate proofs.
7. **Lower to a physical plan:** select operators and execution strategies based on data, statistics, and resources.
8. **Execute and observe:** collect runtime metrics, errors, and state; support plan explanation.
9. **Re-evaluate:** compare estimates against actual metrics, update statistics, and refine heuristics when needed.

Testing should cover every layer. The parser needs syntax tests; the semantic analyzer needs type and name tests; the optimizer needs pre/post-transformation equivalence tests; physical operators need result and resource-handling tests; the runtime needs cancellation, partial-failure, and memory-release tests. An end-to-end test alone only checks overall results on a few cases and makes it hard to pinpoint which layer caused a discrepancy.

## Conclusion

A declarative engine typically transforms a specification through multiple representation layers: from an AST and logical model to a logical plan, then a physical plan and runtime. IR separates source syntax from the operations the engine must process; the optimizer searches for equivalent plans with suitable costs; the runtime executes the plan on real data and resources.

For a pipeline to be reliable, each layer must have clear semantics, transformations must preserve promised behavior, and plans must be evaluated with real metrics. Understanding the path from specification to execution plan helps developers explain what the engine is doing, recognize optimization boundaries, and improve performance while keeping results correct.
