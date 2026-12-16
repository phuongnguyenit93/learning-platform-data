# Reordering Joins or Processing by Dependency Relationships

In declarative programming, the author describes the data to retrieve, the conditions to satisfy, or the target state to achieve. The engine is free to choose how to execute it to reduce time, memory, and I/O cost, provided the result preserves the specification's semantics. A key optimization decision is reordering joins or reordering the evaluation of conditions and computation steps.

Reordering can drastically reduce intermediate data volume. For instance, if a query joins four tables, the engine rarely needs to join them in the exact order written in the FROM clause. It can filter small tables first, join highly selective tables early, or select an appropriate join algorithm.

However, not every operation can be commuted. One step may depend on the output of another; a join can alter NULL handling; a function may carry side effects or depend on call order. Therefore, optimization must simultaneously respect **semantic equivalence**, **data dependencies**, and **execution cost**.

## 1. Two reasons for reordering

Two distinct problems must be separated.

**Optimizing the order of equivalent operations:** The engine chooses a different order while preserving the result under language semantics. This is common in relational query optimization, especially with inner joins and pure predicates.

**Scheduling by dependency relationships:** An operation can run only after the data it requires is ready. The engine must obey these precedence constraints. In a dependency graph, if B requires the output of A, then A must happen before B.

Both concerns can apply together. The engine finds valid orderings permitted by semantics and dependencies, then chooses one with low estimated cost.

### 1.1. Join ordering example

Suppose a report needs recent orders from active customers, restricted to book products:

~~~sql
SELECT c.customer_id, SUM(oi.quantity * oi.unit_price) AS book_total
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
JOIN order_items oi
  ON oi.order_id = o.order_id
JOIN products p
  ON p.product_id = oi.product_id
WHERE c.status = 'ACTIVE'
  AND o.created_at >= DATE '2026-01-01'
  AND p.category = 'BOOKS'
GROUP BY c.customer_id;
~~~

The query specifies the result set and conditions. It does not dictate reading customers first, followed by orders, order_items, and products in textual order. The optimizer can pick another physical plan if it is equivalent and cheaper.

### 1.2. Step dependency example

An order-processing pipeline has these steps:

~~~text
Read order
    |
    v
Calculate total
    |
    v
Check credit limit
    |
    v
Build discount decision
    |
    v
Persist result
~~~

Checking credit limit requires the total, so it cannot run before the total is calculated. However, reading customer info can run in parallel with reading line items if both are independent. Dependencies define mandatory precedence; they impose no ordering on unrelated steps.

## 2. Representing dependency relationships

Each operation can be modeled as a node in a directed graph. An edge A → B means B requires an output or precondition supplied by A.

~~~text
ReadOrder ---------> CalculateTotal ---------> CheckCredit
                         |                         |
                         v                         v
ReadCustomer -------------------------------> BuildDecision
                                                   |
ReadPolicy ---------------------------------------+
                                                   |
                                                   v
                                               Persist
~~~

In this example:

- CalculateTotal requires data from ReadOrder.
- CheckCredit requires the total and credit-limit info.
- BuildDecision requires the credit check result, customer info, and policy.
- Persist requires the constructed decision.

ReadCustomer and ReadPolicy can run in parallel with ReadOrder if data sources, resource limits, and their contracts allow.

### 2.1. Topological order

If the dependency graph is acyclic, topological sort yields a valid execution order. Multiple valid orders may exist because independent nodes can be swapped.

For example, with edges:

~~~text
A -> C
B -> C
C -> D
~~~

Both A, B, C, D and B, A, C, D are valid. Both keep A and B before C, and C before D.

Topological sort guarantees only dependency compliance. It does not automatically find the fastest order. To optimize, a scheduler also needs cost, resources, latency, and parallelism information.

### 2.2. Dependency cycles

If we have:

~~~text
A -> B
B -> C
C -> A
~~~

no topological order exists. This may be a design bug, or an iterative problem requiring dedicated fixed-point semantics. The engine should not arbitrarily drop an edge to continue running. It must report the cycle and involved operations unless the DSL explicitly defines cycle resolution.

### 2.3. Data dependencies vs. ordering dependencies

Two common dependency kinds:

- **Data dependency:** B requires a value produced by A, such as a sum requiring the list of line items.
- **Ordering or side-effect dependency:** two operations write the same resource, emit messages, or mutate state and require a specified order.

Data dependencies can be expressed via inputs and outputs. Side-effect dependencies require modeling read/write resources, transactions, or business ordering. Looking only at return types is insufficient to catch all conflicts.

## 3. Relational algebra and join reordering freedom

Relational databases provide operators transformable under algebraic laws. The optimizer uses these laws to discover equivalent plans.

### 3.1. Commutativity of inner joins

For an inner join with appropriately rewritten conditions, the order of the two inputs can be swapped:

\[
A \bowtie B \equiv B \bowtie A
\]

Example:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id;
~~~

is relationally equivalent to:

~~~sql
SELECT c.customer_id, o.order_id
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id;
~~~

The optimizer may choose to read orders first or customers first. The logical result still contains the row pairs satisfying the join condition.

### 3.2. Associativity of inner joins

Inner joins are also associative under appropriate conditions:

\[
(A \bowtie B) \bowtie C \equiv A \bowtie (B \bowtie C)
\]

Both expressions yield the same result relation when preserving corresponding join conditions. However, intermediate data sizes can differ dramatically.

For instance, if C has a highly selective predicate, joining C with B first can shrink row counts before joining with A. Another plan might win if A and B have matching indexes or one table is tiny.

### 3.3. Bag semantics and row order

SQL normally uses bag semantics: results may contain duplicate rows. Reordering inner joins must preserve the exact multiplicity of each row combination, never arbitrarily adding DISTINCT or dropping duplicates.

SQL also does not guarantee row order unless the query includes ORDER BY. Thus two physical plans may return rows in different orders while both satisfying query semantics. If the application needs deterministic order, specify ORDER BY with keys sufficient to distinguish the rows that must be ordered.

## 4. Why does join order affect performance?

Costs generally rise when the engine builds and processes large intermediate sets. Joining two huge tables before applying selective filters can force the engine to process millions of rows even when the final output has only a few thousand.

Illustrative numbers:

| Data source | Initial rows | Rows after filtering |
|---|---:|---:|
| customers | 1,000,000 | 400,000 ACTIVE customers |
| orders | 10,000,000 | 300,000 orders from report date onward |
| products | 100,000 | 5,000 BOOKS products |
| order_items | 30,000,000 | Depends on selected orders and products |

These numbers are illustrative. Joined row counts also depend on key distribution, average items per order, duplicate frequency, and column correlations.

One plan might:

1. Filter products by category to obtain a smaller book set.
2. Join those products with order_items.
3. Filter orders by date and join with matching line items.
4. Join customers and filter by ACTIVE status.
5. Group and aggregate totals.

Another plan might start from orders if the date filter is very selective or has a strong index. No single fixed order is optimal for all datasets and engines.

### 4.1. Cardinality

Cardinality is the number of rows estimated or produced by a table, expression, or operator node in an execution plan.

The optimizer estimates cardinality using:

- Row counts and table sizes.
- Number of distinct values (NDV) statistics.
- Histograms and value distributions.
- NULL fractions.
- Predicate selectivity.
- Index and key statistics.
- Estimated join match counts.

Wrong cardinality estimates can make the optimizer pick a poor join order or join algorithm. For example, thinking a filter keeps 80% of rows when it actually keeps 1% leads to an ill-suited plan.

### 4.2. Selectivity

Selectivity is the fraction of rows remaining after a filter condition. If a table has 1,000,000 rows and a predicate retains 10,000 rows, selectivity is roughly 1%.

Low-selectivity predicates can prune data aggressively. Still, a selective filter need not always execute first: source read cost, indexes, pushdown support, and data transfer costs also matter.

### 4.3. Intermediate results

Intermediate results are data passed between operators. The engine must weigh:

- Intermediate row counts.
- Width of each row.
- Memory needed to buffer or hash data.
- Disk spill cost when memory runs short.
- Network transfer in distributed systems.

Reducing row counts and column widths early is usually beneficial, provided the rewrite preserves semantics and retains columns needed downstream.

## 5. Predicate pushdown and projection pushdown

One way to shrink data before joining is pushing filters closer to the data source.

### 5.1. Predicate pushdown

Query:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE c.status = 'ACTIVE'
  AND o.created_at >= DATE '2026-01-01';
~~~

The optimizer can filter customers and orders before joining:

~~~text
Filter customers.status = ACTIVE
              |
              v
         customers'

Filter orders.created_at >= date
              |
              v
           orders'

customers' JOIN orders'
~~~

Predicate pushdown shrinks rows entering the join if conditions evaluate at the source. In federated databases or distributed systems, it can also cut network traffic.

### 5.2. Projection pushdown

If the query needs only customer_id, order_id, and created_at, the engine can avoid reading or shipping unneeded columns.

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.created_at >= DATE '2026-01-01';
~~~

Projection pushdown reduces intermediate row width. It is especially helpful when tables contain wide columns like JSON, long text, or binary payloads.

### 5.3. Not every predicate can be pushed down

A predicate may not be pushable if:

- It depends on the output of an aggregate.
- It references multiple unjoined tables.
- It contains functions that cannot run at the source.
- The data source lacks support for the operation.
- Pushing the predicate alters outer-join or other operator semantics.

The optimizer may push a condition only when equivalence is proven.

## 6. Outer joins and boundaries that cannot be freely reordered

Inner joins enjoy many commutative and associative laws. Outer joins are trickier because they keep unmatched rows and supply NULL for the missing side.

### 6.1. LEFT JOIN is not equivalent to INNER JOIN

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id;
~~~

This query retains customers even if they have no orders, setting orders columns to NULL.

Adding:

~~~sql
WHERE o.status = 'PAID'
~~~

drops rows without orders because the condition evaluates to UNKNOWN. With respect to that predicate, the query behaves like an inner join.

### 6.2. Conditions in ON vs. WHERE differ

The following two queries are not equivalent:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

~~~sql
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

The first keeps every customer and matches only PAID orders. The second eliminates customers without PAID orders. Moving a predicate from ON to WHERE changes the result.

### 6.3. Other constructs that restrict reordering

The optimizer must be careful with:

- LEFT, RIGHT, and FULL OUTER JOIN.
- LATERAL or correlated subqueries depending on rows from an earlier input.
- Window functions with specific partitions or orderings.
- LIMIT/OFFSET when input order is meaningful.
- Aggregates and HAVING.
- Set operations like UNION, INTERSECT, or EXCEPT with distinct duplicate rules.
- Volatile functions or functions with side effects.

Some transformations remain valid in special cases, but inner-join rules cannot be applied mechanically.

## 7. Choosing a join algorithm after choosing the order

Join order and join algorithm are related yet separate decisions.

### 7.1. Nested loop join

Nested loop iterates over one input and searches for matching rows in the other. It can be efficient when:

- One side is very small.
- The other side has a matching index.
- Lookup counts are small.

If both sides are large without useful indexes, nested loop can be very expensive.

### 7.2. Hash join

Hash join builds a hash table from one side and probes it with each row from the other. It suits many equi-joins when sufficient memory is available.

The build-side size matters. If the optimizer picks a huge input to build the hash table, memory usage spikes and spilling to disk may occur.

### 7.3. Merge join

Merge join exploits two inputs already sorted by the join key. It shines when data is already ordered or indexed suitably, though sorting both inputs from scratch can be costly.

### 7.4. Join order and algorithm are chosen together

A join order suited for hash join might perform poorly with nested loop. The optimizer evaluates combinations of:

- Table order.
- Join algorithm.
- Indexes or access paths.
- Filters and projections.
- Sort or aggregate ordering.

The best plan has the lowest estimated total cost within resource limits and semantic constraints.

## 8. The optimizer's cost model

Optimizers compare candidate execution plans using a cost model. Costs may include:

- CPU for comparisons, hashing, sorting, and expression evaluation.
- I/O for reading indexes, pages, and data.
- Memory for hash tables, sorts, and intermediate results.
- Disk spill cost.
- Network and shuffle cost in distributed engines.
- Function invocation or external source access counts.

Cost is a relative estimate based on models and statistics, not a guarantee of actual wall-clock duration.

### 8.1. Statistics must stay fresh

Stale statistics cause the optimizer to misestimate cardinality. After large data changes, shifted value distributions, or rapid table growth, older plans can degrade.

Depending on the DBMS, gather or update statistics via appropriate administrative tools. Avoid running statistics collection indiscriminately in production without understanding operational impact.

### 8.2. Data skew and correlations

Uniform distribution assumptions often fail. One category may cover 70% of products while others are tiny. One customer may have millions of orders while most have just a few.

If the optimizer ignores skew or inter-column correlation, it can misestimate filtered and joined row counts. Histograms, extended statistics, or specialized summaries can help depending on the DBMS.

### 8.3. Estimated cost vs. actual cost

EXPLAIN shows the plan and estimates. EXPLAIN ANALYZE (or an engine-specific equivalent) executes the query and reports actual row counts, timings, or loop counts.

When reading a plan, compare estimated rows against actual rows at each node. Large discrepancies are often more revealing than total runtime alone.

## 9. Reordering in Java Stream

Java Stream lets you express data-processing pipelines. Some operations can be reordered if they are pure, order-independent, and preserve encounter order or observable results.

Example:

~~~java
List<Order> result = orders.stream()
    .filter(Order::isActive)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .toList();
~~~

Two independent filters can be swapped if both predicates are pure and inspect only the same order's data:

~~~java
List<Order> result = orders.stream()
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .filter(Order::isActive)
    .toList();
~~~

Both pipelines keep the same elements and encounter order. However, runtime can differ if one predicate is cheaper or drops more elements.

### 9.1. Filter cost and selectivity

Suppose:

- Predicate A checks status, costs 1 unit, and drops 20% of elements.
- Predicate B evaluates a complex expression, costs 10 units, and drops 90% of elements.

Running A first invokes B on 80% of elements. Running B first invokes A on 10% of elements. Total expected cost can differ substantially.

With known costs and selectivities, you can estimate:

\[
Cost(A \rightarrow B) = C_A + s_A C_B
\]

where \(C_A\), \(C_B\) are per-evaluation costs and \(s_A\) is A's selectivity, meaning the fraction of elements remaining after A runs. If A drops 20% of elements then \(s_A = 0.8\), so B runs on roughly 80% of the input. This simple formula assumes independent per-element processing, no extra overhead, and pure predicates.

Java Stream does not promise to automatically reorder user filters using this cost model. Pipeline authors must consider ordering, measure, and preserve semantics.

### 9.2. Order-dependent operations

Do not arbitrarily reorder:

- limit or skip.
- findFirst and short-circuit operations.
- sorted.
- takeWhile or dropWhile.
- distinct when equality or observed elements matter.
- peek with side effects.
- forEach and forEachOrdered.

For instance, filter-then-limit differs from limit-then-filter:

~~~java
List<Integer> a = values.stream()
    .filter(x -> x % 2 == 0)
    .limit(5)
    .toList();

List<Integer> b = values.stream()
    .limit(5)
    .filter(x -> x % 2 == 0)
    .toList();
~~~

The first pipeline takes up to five even numbers. The second inspects only the first five elements and keeps evens among them. Results can differ.

### 9.3. Predicates with side effects

If a predicate increments counters, logs, updates a database, or depends on call timing, reordering or parallelizing can change observable behavior.

Stream pipelines should use functions that do not mutate external state. When side effects are needed, isolate them in a dedicated step with explicit contracts and synchronization.

## 10. Reordering and parallel processing

When operations are independent, the engine can execute them in parallel rather than merely reordering sequentially.

### 10.1. Conditions for safe parallelization

Branches can run concurrently if:

- No unsatisfied data dependencies exist.
- No shared observable state is overwritten.
- Operations are pure or properly synchronized.
- Merging results obeys required algebraic properties.
- Source resources support that level of concurrency.

For example, reading customer and reading policy can run in parallel; calculating order total and checking credit limit still require ordering if credit checking needs the total.

### 10.2. Reduction requires associativity

A parallel reduction generally needs an associative combining function so chunking does not change results:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Non-overflowing integer addition is associative. Floating-point addition can vary slightly due to rounding when addition order changes. Subtraction or string concatenation may not suit arbitrary regrouping.

If results must be exact under a specific numeric rule, pick appropriate data types and reduction operators rather than assuming every combiner is safe.

### 10.3. Encounter order

Parallel streams may process elements in arbitrary internal order. If results must preserve initial encounter order, use operations or collectors that guarantee it. If order is unneeded, consider relaxing encounter-order constraints to unlock optimization.

Never assume side effects inside a lambda execute in input element order.

## 11. Joins in distributed systems

With distributed data, join order also dictates network data movement.

### 11.1. Broadcast join

If a dimension table is small, the engine can broadcast it to every worker scanning the large table. Each worker joins locally without shuffling the large table.

### 11.2. Shuffle join

If both sides are large, the engine can partition both tables by join key and ship matching partitions to the same worker. Network cost and key distribution become decisive.

### 11.3. Join skew

If a few keys occur heavily, the partition holding those keys grows far larger than others. One worker overloads while others sit idle.

Engines may apply skew handling, salting, or alternate partitioning strategies depending on platform. Good join ordering alone does not fix all skew issues.

## 12. When is an optimizer not free to reorder?

An optimizer must preserve all observable outcomes promised by the language. These factors restrict transformations:

| Factor | Why it limits reordering |
|---|---|
| Outer joins | Preserves unmatched rows and produces NULL |
| Correlated subqueries or LATERAL | Depends on outer input rows |
| LIMIT/OFFSET | Retained elements depend on order |
| Window functions | Depends on partitions and ordering |
| Aggregates | Can alter groups or semantics if conditions move wrongly |
| Volatile functions | Same expression can yield different values per call |
| Side-effecting functions | Call counts and order can be observed |
| Exceptions or conversion errors | Reordering can surface or hide errors on different inputs |
| Resource constraints | Parallel or intermediate plans can exceed memory limits |

Some databases can transform these constructs when specific proofs hold. The safe rule is relying on engine semantics and actual plans rather than guessing from query syntax.

## 13. Process for analyzing a reordering decision

Before reordering operations, walk through these questions:

1. **Are outputs identical?** Identify semantics to preserve, including duplicates, NULL, and observable ordering.
2. **Are there data dependencies?** Identify which steps require which outputs.
3. **Are there side effects?** Check writes, network calls, logs, counters, or volatile functions.
4. **Are there order-sensitive operations?** Check LIMIT, sort, short-circuiting, windows, or reductions.
5. **What is each step's cost?** Estimate cardinality, selectivity, CPU, I/O, memory, and network.
6. **Are statistics sufficient?** Check whether metrics reflect current data and skew.
7. **Can steps run in parallel?** Check dependencies, thread safety, and resource limits.
8. **How will it be measured?** Compare execution plans and actual runtime on representative data.

## 14. Reading and verifying execution plans

In SQL, EXPLAIN reveals how the optimizer intends to execute. Exact names and formatting depend on the DBMS, but typically inspect:

- Scan and join order.
- Selected join algorithms.
- Estimated rows at each node.
- Where filters are applied.
- Indexes or access paths.
- Sorts, aggregates, and materialization.
- Memory or network costs where shown.

When possible, run EXPLAIN ANALYZE or an equivalent in a test environment to view actual rows and timings. This command may actually execute the query, so exercise caution with write queries or heavy workloads.

### 14.1. Comparing estimates to actuals

If a node estimates 100 rows yet returns 1,000,000 rows, downstream choices may rest on bad assumptions. Trace back to the first node with a large discrepancy to pinpoint stale statistics or problematic predicates.

### 14.2. Measuring on representative data

A plan that is fast on a tiny dataset can perform terribly in production. Testing should reflect:

- Table sizes.
- Common vs. rare data ratios.
- Skew.
- Concurrent connections.
- Warm/cold caches.
- Memory and I/O limits.

Never optimize based on a single run or a single parameter set.

## 15. Testing equivalence and performance

Optimization requires two independent test groups.

### 15.1. Correctness testing

- Compare results of original vs. rewritten queries.
- Verify duplicates, NULLs, and unmatched rows.
- Use boundary datasets: empty tables, duplicate keys, nulls, skew.
- Verify ordering when the contract specifies ORDER BY or encounter order.
- Check invocation counts and side effects if APIs permit them.

For optimizer-driven rewrites, differential testing across generated datasets helps uncover cases where results diverge.

### 15.2. Performance testing

- Measure execution time repeatedly and observe variance.
- Measure actual rows, buffer reads, CPU, memory, and network.
- Track spills, sorts, and intermediate data volume.
- Test both highly selective and weakly selective parameters.
- Ensure the plan does not degrade severely as data grows.

Never trade correctness for lower execution time.

## 16. Common mistakes

**Assuming FROM table order dictates execution order.** Optimizers usually have freedom to choose another join order.

**Choosing join order solely by smallest table.** Post-filter cardinality, indexes, selectivity, row width, and algorithm costs all matter.

**Pushing predicates across LEFT JOIN without checking NULL.** Conditions in ON vs. WHERE can yield different results.

**Reordering filters with side effects.** Call counts or observable order can change.

**Swapping limit and filter.** Retained element sets can differ.

**Parallelizing despite shared state writes.** Introduces race conditions or nondeterministic outcomes.

**Trusting estimated rows blindly.** Stale statistics, skew, and correlations distort estimates.

**Measuring only on small data.** Plans that work at small scale can explode intermediate results as data grows.

**Confusing topological order with optimal order.** Topological sort finds only a valid order; a cost model selects a low-cost one.

## 17. Design and optimization workflow

1. Write the result specification and define all observable semantics.
2. Identify joins, filters, projections, and computations.
3. Build the dependency graph for data and side effects.
4. Determine permitted equivalence transformations.
5. Gather statistics and estimate cardinality/selectivity.
6. Generate candidate plans honoring constraints.
7. Estimate CPU, I/O, memory, network, and intermediate results.
8. Pick a plan with cost matching resources and goals.
9. Verify semantics using boundary tests.
10. Measure actual plans on representative data.
11. Monitor divergence between estimates and actuals.
12. Refresh statistics or tune models as needed.

## 18. Declarative programming perspective

Declarative specifications grant the engine freedom to choose execution strategies, bounded by semantics and dependencies. Inner joins and pure predicates permit broad reordering; outer joins, order bounds, volatile functions, and side effects impose firmer boundaries.

The optimizer combines equivalence rules with a cost model to choose an execution plan. The scheduler uses the dependency graph to ensure inputs are ready before running steps while parallelizing independent branches. Together, they enable optimization while upholding the program contract.

Designers should make dependencies explicit, keep optimizable computations pure, maintain fresh statistics, and verify via execution plans and real measurements. Reordering then becomes a grounded decision backed by semantics, data, and cost.

## 19. Conclusion

Reordering joins or processing steps can slash intermediate data and execution cost, yet is valid only when preserving results and honoring dependencies. Inner joins and pure predicates allow wide transformations; outer joins, LIMIT, window functions, volatile functions, and side effects restrict optimization freedom.

Dependency graphs define mandatory precedence; topological order yields valid sequences. Cost models built on cardinality, selectivity, CPU, I/O, memory, and network pick strong plans among valid ones. Verify through equivalence tests, execution plans, and real metrics rather than relying on textual order or optimizer estimates alone.
