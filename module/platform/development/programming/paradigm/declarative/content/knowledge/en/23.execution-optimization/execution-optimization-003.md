# Eliminating Unnecessary Data or Computations

A declarative specification describes the desired result, while the executor decides how to produce it. Because the engine understands the structure of operations and their dependency relationships, it can identify parts of the data or computations that do not affect the final result. Eliminating unnecessary work reduces rows read, columns transferred, operations executed, memory retained, and work distributed across workers.

Common techniques include early data filtering (*predicate pushdown*), reading only used columns (*projection pruning*), dropping branches that cannot affect results (*dead branch elimination*), precomputing constant expressions (*constant folding*), avoiding redundant calculations (*common subexpression elimination*), stopping early once results are determined (*short-circuit evaluation*), and skipping irrelevant partitions (*partition pruning*).

Optimization is valid only when it preserves semantics. A computation that seems irrelevant to the final value might still trigger exceptions, I/O, audit events, or state mutations. A filter pushed across an outer join can alter `NULL` results; dropping an impure expression can lose side effects. Therefore, the engine must know types, data relationships, guaranteed ordering, and expression effects before removing or relocating work.

## 1. Why eliminate unnecessary work?

Suppose a report needs only the order ID and total amount for paid orders. The `orders` source has tens of millions of records and many columns, yet the result uses only two columns and a small fraction of rows.

If the engine reads the entire table, transfers every column, and only afterward filters and drops extra fields, it performs far more work than necessary. If the engine can apply conditions near the data source and fetch only needed columns, cost can drop substantially.

Benefits can appear across multiple layers:

- **Storage:** fewer pages, row groups, or partitions read.
- **Network:** fewer bytes transferred across databases, workers, or services.
- **CPU:** fewer expressions, comparisons, deserializations, and conversions.
- **Memory:** fewer intermediate rows/columns retained.
- **Concurrency:** shorter occupancy of workers, connections, and locks.
- **Energy/cost:** reduced resource consumption and processing cost.

Not every optimization reduces all costs. For instance, an index scan may read fewer pages yet incur random I/O; materializing intermediate results consumes memory yet avoids recomputation. Evaluate decisions using real data and execution plans.

## 2. Viewing the specification as a dependency graph

The executor can represent a program as a DAG or expression tree. Nodes are data sources, filters, projections, joins, computations, or outputs; edges indicate which node requires the output of which node.

Pipeline example:

```mermaid
flowchart TD
    A[Scan orders] --> B[Filter status = PAID]
    B --> C[Compute total with tax]
    C --> D[Sort by createdAt]
    D --> E[Take first 20]
    E --> F[Project orderId and total]
```

If the output only uses `orderId` and `total`, the engine may omit other columns. If the filter condition can be applied at storage, it can cut row counts before data moves upstream. If `total` only needs to be computed for the top 20 rows after sorting, the engine may defer that computation in some cases—only if it does not affect sorting or row selection.

### 2.1. Logical plan and physical plan

The logical plan describes operations and data relationships, such as `Filter(Project(Scan))`. The physical plan picks concrete implementations such as index scan, sequential scan, hash join, sort, or vectorized operators.

Elimination passes usually begin on the logical plan because the engine can prove a node unnecessary before choosing hardware or specific algorithms. The physical planner then decides how to execute what remains.

### 2.2. Distinguishing logical and physical optimization

Dropping an unused column is a logical optimization. Choosing an index over a full table scan is a physical choice. The two complement each other: projection pruning shrinks rows, making physical operators cheaper.

## 3. Prerequisite: knowing precisely what is observable

To eliminate a computation, the engine must know it does not affect observable results. This depends on the language contract and expression effects.

An expression is usually easier to optimize when it is:

- *Pure*: neither reads/writes external state nor creates side effects.
- *Deterministic*: produces the same result for the same inputs under semantics.
- Well-typed with a clear value domain.
- Free of observable exceptions, or governed by explicit exception-handling rules.
- Independent of evaluation order unless that order is preserved.

For example, `price * quantity` on two valid numbers can usually be evaluated lazily when needed. A call to `sendAuditEvent()` cannot be dropped merely because its return value is unused. Calls like `currentTime()` or `random()` can differ across evaluations; merging or precomputing them can change semantics.

### 3.1. Pure expressions vs. effectful expressions

A DSL can attach effect metadata to nodes:

```text
Expression: order.total * taxRate
Effects: pure
Deterministic: true

Expression: paymentGateway.charge(order.id)
Effects: network.write, external-state-change
Deterministic: false
```

The optimizer can move, merge, or remove pure expressions under valid rewrite rules. For effectful expressions, it must preserve invocation counts and order per contract, or reject the transformation.

### 3.2. Exceptions are also part of semantics

If `1 / denominator` can throw when denominator is 0, dropping that expression can turn a previously failing program into a succeeding one. Conversely, moving the expression ahead of a filter can trigger an error on rows that were never evaluated before.

An optimizer may treat exceptions as unobservable only if the language contract permits it or proves the expression cannot fail within the validated input domain.

## 4. Predicate pushdown: filtering as close to the data source as possible

Predicate pushdown moves filter conditions closer to where data is read. If the database or storage engine can execute the filter, fewer rows flow through upper operators.

Original query:

```sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01';
```

A logical plan may be:

```text
Project(order_id, total)
  Filter(status = 'PAID' AND created_at >= ...)
    Scan(orders)
```

The database can fold predicates into the scan, leveraging indexes or partition metadata to skip irrelevant data. In the physical plan, `Filter` may be absorbed into `Index Scan` or `Table Scan`.

### 4.1. Filtering before joining

Suppose only paid orders of active customers are needed. Each source can be filtered before joining if the transformation preserves semantics:

```sql
SELECT o.order_id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND c.active = TRUE;
```

An equivalent logical plan could be:

```text
Join(o.customer_id = c.id)
  Filter(o.status = 'PAID')
    Scan(orders)
  Filter(c.active = TRUE)
    Scan(customers)
```

If filters reduce row counts before the join, hash tables or nested-loop work shrink. The optimizer can estimate selectivity to decide filter order and placement.

### 4.2. Predicate pushdown across projections

If a projection only renames or selects columns and the predicate can still reference source columns, the engine can push the filter below the projection by mapping expressions back to the inputs. If the projection computes expressions with differing semantics, equivalence must be checked before pushing down.

### 4.3. Not every filter can be pushed down

A filter may not be pushable if:

- It depends on results from an aggregate or window above.
- It uses functions that exist only at the application layer.
- It has side effects or is nondeterministic.
- Its semantics change when reordered.
- The storage connector does not support the required operators or data types.

When a connector supports only part of a predicate, the engine can push the supported portion to the source and keep a residual filter above. The final result must still satisfy the complete condition.

## 5. Caution with outer joins and NULL when pushing predicates

Predicate pushdown across inner joins is generally easier to prove than across outer joins. With `LEFT JOIN`, a condition in `WHERE` can eliminate unmatched rows after they have been `NULL`-extended.

Example:

```sql
SELECT c.id, o.order_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID';
```

The condition `o.status = 'PAID'` in `WHERE` rejects rows where `o.status` is `NULL`. Consequently, the result does not keep customers without matching orders; effectively, the query behaves like an inner join with respect to this condition.

Moving the predicate into `ON`:

```sql
SELECT c.id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.id
 AND o.status = 'PAID';
```

retains customers without paid orders with `NULL` in `o` columns. The two queries are not equivalent.

The optimizer must check null-rejecting predicates, join type, and condition placement. Never move predicates across outer joins based solely on column names or surface syntax.

## 6. Projection pruning: keeping only truly needed columns

Projection pruning discards columns unused by downstream operators. If a query returns only `order_id` and `total`, the engine can skip reading `customer_note`, `internal_blob`, `shipping_address`, or other wide columns.

Example:

```sql
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
```

Columns needed for execution:

- `order_id` and `total` to produce output.
- `status` to evaluate the predicate.

Other columns can be pruned from the scan provided there are no side effects or special constraints.

### 6.1. Intermediate columns may still be required

Not every column absent from `SELECT` can be dropped. A column may be used in:

- `WHERE`, `JOIN`, `GROUP BY`, `HAVING`.
- `ORDER BY`, window partitions, or frames.
- Expressions computing output columns.
- Access-control constraints or policies.
- Downstream operators that have not been eliminated from the plan.

The optimizer must compute required columns across the entire DAG, not just inspect the final projection.

### 6.2. Nested field pruning

With JSON, structs, or nested records, the engine can read only `customer.address.city` instead of the entire `customer` object. This helps when fields are large or stored in columnar formats that allow selective reading.

### 6.3. Projection pruning across joins

If the output uses no fields from one side of a join, that side still might not be removable: the join may change row counts or filter rows. It can be eliminated only when proven not to affect cardinality/semantics, or when enforced constraints guarantee the relationship.

## 7. Dead branch elimination: dropping branches that cannot affect results

Dead branch elimination removes nodes or branches that cannot contribute to the output under program semantics.

DSL example:

```text
if false {
  expensiveQuery()
} else {
  return 42
}
```

If the condition is the literal `false`, the first branch can be dropped without running `expensiveQuery()`, provided the DSL defines unexecuted branches as unevaluated and without mandatory compile-time effects.

Another example is a query with contradictory predicates:

```text
where age > 100 and age < 0
```

If the type domain and comparison semantics prove the condition is always false, the optimizer can replace the query with an empty relation without scanning the source.

### 7.1. Unreachable rules or branches

In a rule engine, a rule whose condition cannot be satisfied under known constraints can be removed from the execution plan. However, if the engine has audit semantics tracking "which rules were evaluated," dropping the rule can alter audit output; that effect must be modeled.

### 7.2. Do not drop branches just because statistics say they are unlikely

Statistics estimate likelihood; they do not prove impossibility. One can choose a cheaper plan based on statistics, but must not discard a potentially valid branch merely due to low probability.

## 8. Constant folding: precomputing constant expressions

Constant folding evaluates expressions that depend solely on literals or constant values known in the compilation context.

Example:

```text
where total > (100 * 2)
```

can be normalized to:

```text
where total > 200
```

This reduces runtime work and can help the optimizer recognize range predicates or partition pruning opportunities.

### 8.1. Must use exact arithmetic semantics

Never precompute using a numeric type different from the executor's type. For example, integer overflow may wrap, throw an exception, or be checked depending on the language; decimals have precision/scale and rounding; floating-point has NaN, signed zero, and precision loss.

If a compile-time evaluator uses arbitrary-precision arithmetic while runtime uses signed 32-bit integers, constant folding results can differ. Use identical semantics or decline to fold when equivalence cannot be proven.

### 8.2. Constant does not mean immutable runtime value

`CURRENT_TIMESTAMP`, `random()`, or `environment.lookup("region")` may appear to take no arguments yet are not necessarily compile-time constants. They depend on time, random state, or environment. Fold them only when the language contract defines them as constant within the exact execution scope.

### 8.3. Constant propagation

If a variable is assigned a constant value and never modified, the optimizer can substitute references with the literal:

```text
let region = "APAC"
filter(order.region == region)
```

becomes:

```text
filter(order.region == "APAC")
```

With mutable variables, capture-by-reference, or runtime parameters, substitution requires careful analysis.

## 9. Common subexpression elimination: avoiding redundant evaluation

If the same pure expression appears multiple times, the engine can evaluate it once and reuse the value:

```text
discounted = total * discountRate
taxable = total * discountRate + shipping
display = total * discountRate
```

The `total * discountRate` subexpression can be computed once and shared across nodes.

### 9.1. Conditions for merging expressions

Expressions can be merged only if:

- They share the same structure and the same symbol bindings.
- They have the same types, precision, and semantics.
- They have no side effects.
- They are deterministic within the reuse scope.
- They do not depend on state that can mutate between evaluations.
- Merging does not alter observable exception or timing semantics.

For instance, two calls to `random()` cannot automatically collapse into one value. Two calls to `readCurrentBalance()` may return different values if state changes between calls.

### 9.2. Scope of memoized results

Intermediate values can be cached per row, per query, per batch, per request, or process-wide. The wider the scope, the stricter the proof needed that inputs and context remain unchanged. Never cache results depending on tenant or authorization and share them across different callers.

## 10. Short-circuit evaluation and early termination

For logical expressions, the engine may skip evaluating the second operand if the first already determines the result.

Example:

```text
isAuthenticated(user) and hasPermission(user, resource)
```

If the first operand is false and the DSL uses short-circuit `and`, the second operand does not need evaluation. This saves work and avoids unnecessary resource access.

With `or`, if the first operand is true, the second may be skipped.

### 10.1. Short-circuiting is semantics, not just optimization

If the second operand can throw an exception or cause side effects, short-circuiting determines whether they happen. The DSL must declare evaluation order and short-circuit behavior. The optimizer must not reorder effectful expressions merely to cut evaluation counts.

### 10.2. SQL three-valued logic

SQL has `TRUE`, `FALSE`, and `UNKNOWN` due to `NULL`. Boolean simplification rules must obey three-valued logic rather than blindly applying two-valued Boolean laws.

For example, `NULL = 5` yields `UNKNOWN`; `NOT UNKNOWN` remains `UNKNOWN`. The optimizer must preserve these semantics when simplifying predicates.

## 11. Limit pushdown and top-N optimization

If only the first 20 results in a defined order are needed, the engine can use a top-N operator instead of sorting everything and taking 20 afterward.

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

A top-N operator can maintain a small heap of the best 20 rows during the scan rather than materializing and sorting every matching row.

### 11.1. Limit cannot be pushed past every operator

Pushing `LIMIT` below joins, aggregates, distinct, or sorts can alter the result set. For instance, limiting to 20 orders before joining with customers is not equivalent to limiting to 20 after the join if the join drops or duplicates rows.

### 11.2. Ordering must be deterministic when stable results are required

`ORDER BY created_at DESC` may have multiple rows sharing timestamps. If a stable top 20 is needed, add a unique tie-breaker like `order_id`. Without a sufficiently deterministic ordering, "the first 20 rows" can vary across runs and executors.

### 11.3. Limit pushdown in distributed execution

Each partition can retain its local top 20, and the coordinator then merges and picks the global top 20. This is a valid top-N optimization provided comparators and tie-breaking are consistent. Simply taking 20 rows from one partition and discarding other partitions is wrong.

## 12. Partition pruning and constraint propagation

Partition pruning skips partitions guaranteed to contain no rows matching the predicate.

Example of a date-partitioned table:

```sql
SELECT order_id, total
FROM orders
WHERE order_date >= DATE '2026-03-01'
  AND order_date < DATE '2026-04-01';
```

If partition metadata indicates each partition holds a date range, the engine only needs to open partitions intersecting March. It avoids reading partitions for other months.

### 12.1. Static vs. dynamic pruning

- **Static pruning:** predicates have constant values at planning time, allowing the engine to determine partitions to read before execution.
- **Dynamic pruning:** filter values are known only at runtime, such as keys from the build side of a hash join; the engine skips partitions once runtime values arrive.

### 12.2. Constraint propagation

If conditions state `order_date` is in March and schema/constraints state `year = 2026`, the optimizer can infer bounds for related partitions or filters. Inferences must rely on trusted constraints, not sample data that could be wrong.

### 12.3. Partition pruning does not replace row-level predicates

Pruning only discards partitions guaranteed to yield no results. Remaining partitions still need row-level filtering unless the condition is proven true across the entire partition.

## 13. Join elimination: when can a join be removed?

A join may be unnecessary if it contributes no columns, does not alter cardinality, and produces no observable effects. However, simply not selecting columns from the right table is not enough to drop the join.

For example, if `orders.customer_id` has an enforced non-null foreign key referencing `customers.id`, and `customers.id` is unique, an inner join used solely to verify existence can sometimes be eliminated if constraints are guaranteed and no extra row filtering exists.

Conversely:

- If the foreign key is unenforced, the join may filter out orphan orders.
- If the joined side has multiple matches, the join can multiply rows.
- If predicates or policies use fields from that side, the join is still needed.
- If the join invokes effectful functions or participates in security policies, it cannot be arbitrarily dropped.

Join elimination requires proof from uniqueness, referential integrity, nullability, and join semantics.

## 14. Eliminating unnecessary data in pipelines beyond SQL

The principle of eliminating unneeded work applies across many declarative models.

### 14.1. Java Stream

```java
long count = orders.stream()
    .filter(Order::isPaid)
    .map(Order::total)
    .filter(total -> total.signum() > 0)
    .count();
```

Stream intermediate operations are generally lazy. The pipeline traverses only as needed for the terminal operation. However, swapping `filter` and `map` is safe only if mapping is pure, throws no observable errors, and yields equivalent filter behavior.

If the terminal operation is only `count`, some pipelines can be optimized based on source/operation characteristics. Do not rely on `peek` or side effects inside intermediate operations running for every element; the Stream API permits implementations to elide behavioral parameters when the terminal operation result remains spec-compliant.

### 14.2. Logic/rule engines

A rule engine can eliminate rules that cannot fire based on fact schemas, contradictory conditions, or dependency analysis. If the engine must audit every rule evaluation, eliminating a rule must preserve audit semantics or record it via another mechanism.

### 14.3. Constraint solvers

Solvers can simplify constant constraints, eliminate variables that do not affect the objective, and detect unsatisfiable constraint systems early. However, distinguish proving `UNSAT` from hitting a timeout or `UNKNOWN` status; do not prune a branch merely because the solver has not yet found a solution.

### 14.4. Desired-state configuration

A reconciler can skip unchanged resources by comparing desired state against observed state. It can skip apply actions if digests/versions match. However, account for fields managed by other controllers, API server defaulting, and drift detection; a field omitted from a manifest does not necessarily mean it needs no management.

## 15. Dead code and dead data in DSLs

Dead code is an expression or rule that cannot be invoked or observed according to control flow and the dependency graph. Dead data consists of fields or intermediate values that do not affect outputs, predicates, effects, or audit contracts.

Example:

```text
let subtotal = order.total
let unusedLabel = "internal"
let tax = subtotal * taxRate
return tax
```

If `unusedLabel` is unreferenced and its declaration has no effects, the compiler can remove that declaration. If initializing `unusedLabel` calls an effectful function or can throw an exception, it cannot be removed merely because the value is unused.

### 15.1. Liveness analysis

The compiler can analyze which variables remain "live" because their values will be used along a path to output. Assignments that are never read can be removed if computing the RHS has no effects that must be preserved.

### 15.2. Dead store elimination

If a variable is assigned twice without the first value being read before the second assignment, the first assignment can be eliminated if the RHS is pure and has no observable exceptions or effects.

### 15.3. Unreachable code

Branches after `return` cannot execute in normal sequential control flow. However, in workflow DSLs or rule engines, nodes may have independent triggers; remove them only when the graph and semantics prove they truly cannot be activated.

## 16. Operator fusion and avoiding intermediate materialization

A pipeline may create multiple intermediate collections:

```text
source
  -> filter
  -> map
  -> filter
  -> project
```

If each step allocates a new list, the engine must allocate and read/write repeatedly. Operator fusion combines steps into a single loop or operator pipeline so each element is processed in one pass.

Equivalent logic example:

```java
for (Order order : orders) {
    if (!order.isPaid()) continue;

    Money total = order.total();
    if (total.signum() <= 0) continue;

    output.add(new OrderSummary(order.id(), total));
}
```

This illustrates the execution shape of a declarative pipeline. Fusion reduces allocations and memory traffic, yet must preserve exception, ordering, cancellation, and side-effect semantics.

### 16.1. Fusion is not always better

Materialization can be beneficial when intermediate results are reused multiple times, need disk spilling, establish checkpoints, or split distributed stages. Fusion can make code harder to optimize or hold resources longer. The optimizer must weigh costs rather than applying fusion unconditionally.

## 17. Reducing data transferred across distributed boundaries

In distributed execution, sending data over the network is typically far costlier than in-worker operations. You can:

- Push filters down to workers near the data.
- Transmit only columns needed by later stages.
- Compute partial aggregates on workers and then merge results.
- Use runtime filters to discard rows not matching join keys.
- Bound local top-N before global merging with a valid algorithm.

For instance, total revenue by region can compute partial sums per partition and send `(region, partialSum)` pairs to the coordinator instead of shipping every order. When addition is associative and well-defined, partial aggregation preserves semantics.

With floating-point numbers, addition order can change rounding error. If bitwise determinism is required, define reduction order or use appropriate numeric arithmetic.

## 18. Optimizers need statistics, but must not confuse estimates with proofs

Statistics such as row counts, distinct value counts, null fractions, histograms, and partition metadata help the optimizer choose cheaper plans. They are estimates and can be stale.

Distinguish:

- **Proof/constraint:** proves a value or branch cannot occur based on enforced schemas/constraints.
- **Estimate/statistics:** estimates row counts or selectivity to compare costs.

Estimates may lead the optimizer to pick hash join over nested loop, but must never be used to drop potentially valid data. If statistics are wrong, the query must still return correct results; only performance may suffer.

### 18.1. Stale statistics

After major data changes, old histograms or row counts can lead to inaccurate cardinality estimates. Maintain mechanisms to analyze/refresh statistics and monitor divergence between estimated rows and actual rows.

### 18.2. Adaptive optimization

Some engines adjust plans at runtime based on observed cardinalities. Adaptive plans can switch join strategies or enable dynamic pruning. Every adjustment must still preserve semantics and respect effect/transaction contracts.

## 19. Explain plans: verifying that data and computations were eliminated

Do not judge optimizations solely by SQL or DSL source text. Inspect the logical/physical plan to see what the engine actually applied.

Useful questions:

- Were predicates pushed down to the scan?
- Which columns are actually read?
- Were any partitions pruned?
- Were joins eliminated or reordered?
- Is there a full sort or a top-N?
- Is intermediate data materialized or spilled?
- How much do estimated rows differ from actual rows?
- Which operator takes the most time or reads the most bytes?

In SQL, `EXPLAIN` typically displays the plan without executing the query; `EXPLAIN ANALYZE` may actually execute the query and gather real metrics, so exercise caution with side-effecting or expensive queries. Exact syntax and semantics vary by DBMS.

## 20. Measuring benefits and regressions

Compare before/after optimization on identical data and environments:

| Metric | Meaning |
|---|---|
| Rows scanned | Source rows read |
| Rows emitted | Rows passing through operators |
| Bytes read/transferred | I/O or network data volume |
| CPU time | CPU processing time |
| Wall-clock latency | End-to-end duration observed by caller |
| Peak memory | Maximum memory footprint |
| Spill bytes | Intermediate data written to storage |
| Allocations | Count/volume of object or buffer allocations |
| Cache hits / remote calls | Impact on external dependencies |

### 20.1. Use representative workloads

A query on tiny data may hide the benefit of predicate pushdown. Use data with realistic distributions, selectivity, skew, nulls, and scale.

### 20.2. Verify correctness before performance

Compare output of the optimized plan against a reference plan on the same snapshot. Check row counts, contents, promised ordering, exceptions, and side effects. A fast plan that drops valid rows is not a valid optimization.

### 20.3. Regression guards

Record plan shapes or metric thresholds for critical workloads. Avoid over-constraining every physical plan node if the optimizer can pick a different yet valid and equally performant plan. Prefer checking key properties such as partition pruning, scan bytes, or latency budgets.

## 21. Cases where the optimizer must not eliminate or relocate work

Be cautious with:

- Functions with side effects such as audit logging, messaging, or state updates.
- Nondeterministic functions such as random or current time.
- Expressions with observable exceptions.
- Data access governed by authorization or row-level security.
- Expressions sensitive to evaluation order.
- Outer joins and `NULL`-sensitive predicates.
- Aggregates/windows where equivalence has not been proven.
- UDFs with undeclared semantics or effects.
- Approximate computations when callers require exact results.
- Unenforced or potentially stale constraints/statistics.

If safety cannot be proven, preserve the expression or require explicit user opt-in via a clear semantics mode. Never assume all functions in a DSL are pure.

## 22. Testing eliminations and pushdowns

A test suite should verify both correctness and that the executor genuinely avoids work.

| Technique | Correctness test | Efficiency test |
|---|---|---|
| Predicate pushdown | Result equals non-pushed plan | Fewer rows/bytes cross boundary |
| Projection pruning | Output and predicates preserved | Fewer columns/bytes read |
| Dead branch elimination | Result and effect contract unchanged | Branch is not executed |
| Constant folding | Value matches runtime evaluation | Fewer runtime operators |
| Common subexpression elimination | Equivalent results/exceptions | Pure expressions evaluated fewer times |
| Short-circuit | Correct truth value and evaluation order | Unnecessary operand not invoked |
| Limit/top-N pushdown | Correct top-N set and tie-breaking | Fewer rows sorted/materialized |
| Partition pruning | No partitions with valid rows skipped | Only required partitions scanned |
| Join elimination | Cardinality and output unchanged | Join operator actually removed |
| Operator fusion | Equivalent results, ordering, and effects | Fewer intermediate allocations |

### 22.1. Semantic boundary tests

Include `NULL`, empty inputs, duplicate keys, overflow, division by zero, timezones, sort ties, unmatched outer joins, impure functions, and mid-pipeline errors.

### 22.2. Plan tests vs. result tests

Result tests verify semantics. Plan tests verify that the optimizer applied an expected strategy. The two complement each other: plan shapes may evolve across versions, while output correctness is mandatory.

### 22.3. Differential testing

Run the same specification through a reference interpreter or unoptimized plan and the optimized plan, then compare results. In distributed or multi-executor systems, differential testing reveals discrepancies in null handling, ordering, precision, and function semantics.

## 23. Checklist for eliminating unnecessary data and computations

1. Which fields does the output actually need?
2. Which predicates can be applied closer to the data source?
3. Can partitions, row groups, or index ranges be pruned?
4. Which intermediate columns are needed for filters, joins, grouping, ordering, and security policies?
5. Are any branches proven unable to contribute to results?
6. Are any constant expressions foldable under exact arithmetic semantics?
7. Are pure subexpressions repeated and computable once?
8. Are short-circuiting and evaluation order guaranteed by the language?
9. Can limit/top-N be pushed down without altering joins, aggregates, distinct, or ordering?
10. Can joins be eliminated based on enforced uniqueness and referential integrity?
11. Are any functions impure, nondeterministic, or able to throw exceptions?
12. Can predicates move across outer joins while preserving `NULL` semantics?
13. Are constraints used to eliminate data guaranteed at runtime?
14. Are statistics used only to select plans, or misused as proofs?
15. Does the optimizer preserve source mappings and diagnostics after transformations?
16. Do explain/actual metrics confirm reductions in rows, columns, and bytes?
17. Are outputs, exceptions, and side effects equivalent before and after optimization?
18. Have empty inputs, nulls, duplicates, skew, boundaries, and concurrency been tested?

Eliminating unnecessary data or computations is how an executor reduces work while preserving the specified result. Predicate pushdown, projection pruning, dead branch elimination, constant folding, common subexpression elimination, short-circuiting, partition pruning, and operator fusion operate at different levels of the execution graph. Every transformation must rest on semantics, types, effects, and trustworthy constraints; statistics guide plan selection, never prove data can be dropped. By combining validation, explain plans, measurement, and differential testing, systems can process less data while preserving all promised behavior.
