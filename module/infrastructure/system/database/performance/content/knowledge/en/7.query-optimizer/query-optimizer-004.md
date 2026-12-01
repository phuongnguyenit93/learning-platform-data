# Join Order Search Space and the Impact of Multiple Tables

When a SQL statement combines multiple tables, the DBMS must decide not only how to read each table, but also the order in which to combine row sets. The same logical result can be produced by many different join orders and join tree structures. Alternatives that yield identical results can differ dramatically in intermediate row counts, data read volume, required memory, and completion time.

Within **DATABASE_PERFORMANCE**, database performance tuning relies on workload measurement, statistics, execution plans, and data access mechanisms. When a query involves multiple tables, understanding the query optimizer's search space explains why one join order is faster than another, why cardinality estimation errors can produce inefficient plans, and when to revisit SQL, indexes, or statistics.

This lesson covers how the join search space is formed, how the optimizer evaluates join orders, the impact of table count and relationship types, and how to read execution plans and verify optimizer choices.

## 1. What Is Join Order?

A join combines rows from two relations based on a join condition. With two tables, for example:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

The DBMS can read `customers` first and look up matching `orders` rows, or read `orders` first and look up `customers`. Depending on data, indexes, row counts, and join method, one direction can be cheaper than the other.

With three or more tables, the number of options grows rapidly. For example:

~~~sql
SELECT c.customer_name, o.order_id, p.product_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE c.region = 'NORTH'
  AND o.created_at >= DATE '2026-01-01';
~~~

Tables can be combined in many valid orders, such as:

- Filter `customers` first, join `orders`, then `order_items` and `products`.
- Filter `orders` by date first, join `customers`, then `order_items` and `products`.
- Join `orders` with `order_items` first, then combine `customers` and `products`.
- Join `order_items` with `products` first, then match with `orders` and `customers`.

These options can produce the same logical result for inner joins, yet intermediate dataset sizes can differ enormously. If an early branch reduces the dataset from millions of rows to a few hundred, subsequent joins process far less data.

## 2. Join Order Search Space

The search space is the set of join orders and tree shapes that the optimizer considers when constructing an execution plan.

### Join Commutativity and Associativity

For inner joins, under valid conditions, joins are commutative:

\[
A \Join B \equiv B \Join A
\]

and associative:

\[
(A \Join B) \Join C \equiv A \Join (B \Join C)
\]

This allows the optimizer to alter join order while preserving results. For example, with corresponding join predicates:

~~~sql
(A JOIN B ON A.id = B.a_id)
JOIN C ON B.c_id = C.id
~~~

can be re-expressed as:

~~~sql
A JOIN (B JOIN C ON B.c_id = C.id)
  ON A.id = B.a_id
~~~

This equivalence applies to inner joins under appropriate semantic conditions. Not every join type can be freely reordered in every query.

### Join Trees

A join plan is often represented as a binary tree. Each internal node joins two inputs; an input can be a base table or the output of an earlier join.

For three relations A, B, and C (or four for bushy), some structures include:

~~~text
Left-deep:
        JOIN
       /    \
     JOIN    C
    /   \
   A     B

Right-deep:
        JOIN
       /    \
      A     JOIN
           /    \
          B      C

Bushy:
        JOIN
       /    \
     JOIN  JOIN
    /  \   /  \
   A    B C    D
~~~

- **Left-deep tree:** the right input is usually a base table or single relation, while the left input is the result of a previous join. This shape pairs cleanly with many access strategies and is often favored by optimizers during search.
- **Right-deep tree:** the right branch continues into another join. Depending on the engine and execution model, this shape can support pipelining or hash joins differently.
- **Bushy tree:** both branches of a join can be results of sub-joins. This shape expands choices by allowing two independent subtrees to be built before combining.

Not every DBMS explores all tree shapes thoroughly. Limiting the search space keeps optimizer planning time and memory under control.

### Combinatorial Explosion of Plans

Even considering only linear orderings of n tables, permutations reach n! before removing equivalent or invalid forms. With 5 tables there are 120 orders; with 10 tables there are 3,628,800 orders. Including bushy trees grows the count even faster.

In practice, optimizers do not necessarily inspect every permutation. They use join predicate topology, statistics, tree-shape limits, pruning rules, and search algorithms to focus on promising candidates. Still, queries joining very many tables can increase planning time or force the optimizer onto approximate search methods.

## 3. Join Graphs Describe Relationships Between Tables

A multi-table query can be represented as a join graph:

- Each vertex is a table or input relation.
- Each edge represents a join condition between two relations.
- Filter predicates on a single table narrow that vertex.
- Multi-table join conditions or complex expressions can create broader dependencies.

For example, querying `customers`, `orders`, `order_items`, and `products` forms a chain:

~~~text
customers -- orders -- order_items -- products
                 |
              payments
~~~

The graph reveals directly connected tables and where filter predicates apply. If a query omits a join condition between two tables, it can create a Cartesian product, causing intermediate row counts to explode.

### Join Predicates and Filter Predicates

Distinguish two predicate types:

- **Join predicate:** defines how rows from two relations match, e.g. `orders.customer_id = customers.customer_id`.
- **Filter predicate:** eliminates unneeded rows, e.g. `customers.region = 'NORTH'`.

Filter predicates can be pushed down closer to source tables (predicate pushdown) when semantics allow. Narrowing datasets before joining usually lowers intermediate row counts. However, pushing predicates across outer joins, subqueries, aggregations, or side-effecting expressions must obey SQL semantic rules.

## 4. Why Does Join Order Strongly Affect Cost?

The cost of a join depends on:

- Input row counts of both branches.
- Width of each row and how much data must be held in memory.
- Estimated output row count.
- Join conditions and selectivity of each branch.
- Available indexes and data access capabilities.
- Chosen join algorithm.
- Memory allocation, disk spill risk, and concurrency.
- Startup cost versus cost of processing the full result.

A poor join order can produce a massive intermediate set. If the optimizer combines two large tables before applying a selective filter, it may process millions of rows when the final output needs only a few hundred.

### Intermediate Row Count Example

Suppose we have:

| Relation | Initial rows | Filter condition | Estimated remaining rows |
|---|---:|---|---:|
| customers | 2,000,000 | `region = 'NORTH'` | 20,000 |
| orders | 30,000,000 | `created_at` in current year | 600,000 |
| order_items | 90,000,000 | Unfiltered | 90,000,000 |
| products | 500,000 | `category = 'ELECTRONICS'` | 15,000 |

If `customers` and `products` are filtered early, then joined along foreign keys while continuing to filter `orders`, the optimizer can shrink the rows carried through subsequent steps. If `orders` is joined with `order_items` first without leveraging the date predicate, it can generate a huge intermediate dataset.

This is purely a scale illustration. Actual join row counts also depend on key uniqueness, matching ratios, NULLs, data distribution, and column correlations. You cannot mechanically multiply table row counts while ignoring join conditions.

## 5. Cardinality Estimation Determines Search Quality

Cardinality is the number of rows a relation or plan node is estimated to produce. Optimizers use this estimate to evaluate candidate plan costs.

For an inner join of A and B, a simple estimation model can be based on:

\[
|A \Join B| \approx |A| \times |B| \times s
\]

where s is the selectivity factor of the join predicate. This formula only illustrates how input sizes and selectivity affect output size; DBMSs may use richer statistics such as distinct value counts, histograms, unique constraints, and foreign keys.

### Estimation Errors Propagate Through the Join Tree

If the optimizer estimates branch A has only 100 rows when it actually has 500,000 rows, a nested loop may appear far cheaper than reality. When that branch joins further with C and D, the error propagates, leading the optimizer to choose an unsuitable subsequent join order.

Conversely, if the optimizer estimates millions of rows for a branch that actually has only a few hundred, it may pick a hash join or broad scan even when a simple index lookup would suffice.

Common causes include:

- Stale statistics after heavy data growth or churn.
- Skewed data distributions where some values are far more common.
- Filter predicates across multiple correlated columns.
- Expressions, functions, or type casts degrading estimation accuracy.
- Missing primary key, unique, or foreign key constraints that the optimizer could leverage.
- Single-column statistics failing to capture multi-column relationships.
- Runtime parameters differing greatly from values used during planning.

### Reading Estimated Rows and Actual Rows

When inspecting an execution plan with runtime metrics, find the first node with a large discrepancy between estimated rows and actual rows. Then check:

1. Statistics on the relevant tables and columns.
2. Most-common value frequencies and data skew.
3. Correlation between filter predicates.
4. Row counts after each join.
5. Node execution `loops`.
6. Buffer reads and intermediate data.

If an early node already has a bad estimate, downstream nodes may simply reflect the ripple effect of that initial error. Fixing statistics or rewriting predicates at that spot can improve the entire plan.

## 6. Three Common Join Algorithms and Their Relationship to Join Order

Join order and join algorithm are tightly coupled. An order suited to a nested loop may not suit a hash join or merge join.

### Nested Loop Join

A nested loop iterates over rows of the outer input and looks up matching rows in the inner input.

Roughly, cost depends on outer input rows multiplied by inner lookup cost. When the outer input is small and the inner input has an index on the join column, nested loop can be highly efficient.

For example, filtering for a specific customer and then looking up orders by `customer_id` produces a small outer set before performing index lookups.

If the outer input has millions of rows and the inner input must be scanned repeatedly, nested loop can be extremely expensive. When reading plans, inspect actual rows, loops, and inner node timing.

### Hash Join

A hash join typically builds a hash table from one input (the build side) and scans the other input (the probe side) to find matching rows.

Hash join fits many equijoins between large datasets when no pre-existing sort order exists and memory suffices for the hash table. The optimizer must pick an appropriate build side; if size is underestimated, the hash table can exceed expectations and spill to temporary storage.

When reading plans, pay attention to:

- Row count and row width of the build side.
- Allocated memory.
- Number of hash join batches.
- Temp reads/writes or spills.
- Time spent building the hash table and probing.

If the branch chosen as the build side turns out much larger than estimated, performance can degrade sharply.

### Merge Join

A merge join combines two inputs already sorted on the join key. If data is already suitably ordered from an index or an earlier step, merge join can avoid sort cost. If not sorted, the DBMS may need to sort one or both inputs.

Merge join can suit large datasets, especially when both inputs already have compatible ordering. Sort cost and memory must be factored into the total plan cost.

### High-Level Comparison

| Algorithm | Typically suitable when | Risks to watch |
|---|---|---|
| Nested loop | One input is small and the other has efficient index lookups | High loop counts and random I/O when the outer input is large |
| Hash join | Equijoins on large datasets with sufficient memory | Large hash tables, disk spills, wrong build side |
| Merge join | Both inputs are already sorted or sort cost is reasonable | Sort cost, memory usage, and large input sizes |

Do not declare one algorithm universally better than another. Evaluate alongside cardinality, join predicates, data ordering, and resources.

## 7. Strategies Optimizers Use to Search Join Orders

No single algorithm is used by every DBMS. Common strategies include:

### Dynamic Programming

Dynamic programming builds good plans for subsets of relations and combines them to find plans for larger sets. The idea is to memoize the best cost found for each subset rather than re-evaluating every structure from scratch.

For example, with A, B, C, and D, the optimizer evaluates subsets `{A,B}`, `{A,C}`, `{B,C}` first, then uses optimal subset plans to construct three- and four-table plans.

Its advantage is finding a strong plan within the explored space while reusing subset results. Its downside is that subset and combination counts grow fast as table counts rise. Optimizers apply limits or pruning to bound planning overhead.

### Greedy Search

A greedy strategy picks the join step that looks cheapest at the moment and continues with the remaining tables. This cuts search time, though locally cheap choices do not guarantee a globally optimal plan.

A join that looks cheap early on may produce a huge intermediate set, making later steps more expensive. Thus, greedy search generally depends on good heuristics and accurate estimates.

### Heuristics and Pruning

Optimizers can prune obviously expensive candidates early, restrict tree shapes, or prioritize relations connected by join edges. Pruning reduces candidates to evaluate, though it can miss a good plan if early estimates are inaccurate.

Heuristics commonly consider:

- Available join predicates.
- Early filtering potential.
- Estimated row counts.
- Index usability.
- Cost of creating and storing intermediate sets.
- Memory and planning resource limits.

### Approximate or Randomized Search

For queries with many relations, some DBMSs use approximate algorithms, advanced heuristics, or randomized search to prevent planning time explosions. One example is PostgreSQL's Genetic Query Optimizer (GEQO), which can be used when the number of joined relations exceeds a configured threshold.

Approximate methods find a plan within bounded time, though they do not guarantee the lowest-cost plan across the entire space. Thresholds, algorithms, and configuration depend on the DBMS and version.

## 8. Why Are Multi-Table Queries Harder to Optimize?

Increasing table counts does more than multiply permutations. It also complicates intermediate relationships and data correlations.

### Growing Intermediate Sizes

If two tables have many matching rows, the join result can be larger than either input table. Joining additional tables can further grow row counts and row widths. Carrying unnecessary columns increases memory, I/O, and data transfer cost.

Cost can be reduced by:

- Selecting only columns actually needed.
- Pushing filter predicates down near source tables when valid.
- Leveraging join conditions and key constraints.
- Avoiding accidental Cartesian products.
- Narrowing datasets before joining when semantics stay unchanged.

### Many-to-One and One-to-Many Relationships

Joining from `orders` to `customers` on foreign key `customer_id` is typically many-to-one: many orders belong to one customer. Joining `orders` to `order_items` is typically one-to-many: one order has many line items.

These relationships affect cardinality. If the optimizer knows `customers.customer_id` is unique, it can estimate that each `orders` row matches at most one `customer` row. Without constraints or statistics, estimates can be off.

For one-to-many relationships, row counts can expand after a join. If you only need to check whether child rows exist, `EXISTS` can express intent better than joining and deduplicating.

### Star Schemas and Analytical Queries

In data warehouses, a large fact table may join with multiple dimension tables. This is a star schema. The optimizer must evaluate filtering on dimensions, joining into the fact table, and leveraging partition pruning, bitmaps, or suitable join strategies.

If a dimension filter is highly selective, it can reduce the fact keys that need processing. If dimension filters are unselective, reading most of the fact table may be necessary. Some DBMSs have specialized star-join optimizations, though capabilities and applicability rules vary.

### Subqueries, Aggregations, and Outer Joins

Subqueries, aggregations, window functions, `DISTINCT`, and outer joins can constrain join reordering. The optimizer must preserve semantics for `NULL`s, unmatched rows, and expression evaluation counts.

Do not assume every SQL query can be freely converted into a flat chain of inner joins. In particular, moving predicates between `ON` and `WHERE` in outer joins can change results.

## 9. Semantic Constraints That Limit Join Reordering

The optimizer must guarantee that SQL results remain unchanged. Several constructs constrain the search space:

### Outer Joins

`LEFT JOIN` preserves rows from the left side even when no matching row exists on the right side. Changing join order or pushing conditions between `WHERE` and `ON` can alter which rows are preserved.

Example:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

The `WHERE` predicate on `o.status` filters out rows with `NULL` values on the `orders` side, making the result effectively match an inner join in this case. Moving the condition into `ON`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

retains customers without `PAID` orders with `NULL`s in the `orders` columns. The two queries have different semantics. Join transformations must therefore consider predicate placement and required output.

### Semi Joins and Anti Joins

`EXISTS` and `NOT EXISTS` are often transformed by the optimizer into semi joins or anti joins. A semi join only checks whether a matching row exists; an anti join checks that no matching row exists. They are not equivalent to standard inner joins in general because output row multiplicity differs.

### LATERAL and Correlated Dependencies

A `LATERAL` subquery can reference values from a preceding relation. This introduces an ordering dependency: the subquery needs input from earlier tables and cannot be arbitrarily moved like an independent relation.

### Side-Effecting or Non-Deterministic Functions

Volatile expressions, side-effecting functions, or queries sensitive to evaluation order can limit the transformations the optimizer is allowed to apply. Avoid relying on incidental SQL execution order when semantics do not guarantee it.

## 10. Reading Execution Plans to Evaluate Join Order

The execution plan reveals the join order chosen by the optimizer. Display formats vary by DBMS, but the following questions are helpful:

1. Which table or branch is accessed first?
2. Where are filter predicates applied?
3. What are the estimated and actual row counts for each branch?
4. Is the join algorithm nested loop, hash join, or merge join?
5. Which branch is chosen as outer, inner, build, or probe?
6. Are there sort, materialize, or temporary storage write steps?
7. Are loop counts and buffer reads unusually high?
8. Does any join produce dramatically more intermediate rows than the final result?

### Example with PostgreSQL

Use `EXPLAIN` to view the estimated plan:

~~~sql
EXPLAIN
SELECT
    c.customer_name,
    o.order_id,
    p.product_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE c.region = 'NORTH'
  AND o.created_at >= DATE '2026-01-01';
~~~

To capture actual metrics and buffers:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.customer_name,
    o.order_id,
    p.product_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
JOIN products AS p
  ON p.product_id = oi.product_id
WHERE c.region = 'NORTH'
  AND o.created_at >= DATE '2026-01-01';
~~~

`EXPLAIN ANALYZE` executes the query. Run it only with appropriate queries and in environments that can absorb the generated load. Read queries can consume substantial resources; for data-modifying statements, understand their impact and transaction behavior before running them.

In PostgreSQL, plans usually display a top-down parent-child tree; data is produced in child nodes and passed up to parent nodes. Read from the leaf nodes upward to understand access order and row counts entering each join.

### Signs to Watch For

- **Actual rows many times larger than estimated rows:** possible stale statistics, skewed data, or correlated columns.
- **Nested loop with very large `loops`:** potentially performing excessive lookups.
- **Hash join with multiple batches or temp I/O:** the hash table likely exceeded expected memory.
- **Large sort before merge join:** check input order and index possibilities.
- **Filter discarding most rows after a join:** the condition may not have been applied early or cannot be pushed down semantically.
- **One branch generating many intermediate rows:** examine whether earlier filtering or query restructuring is possible.
- **High buffer reads/hits:** examine total data read and cache reuse.

Do not judge join order solely by tree shape. A plan with more nodes is not necessarily worse. Compare row counts, timing, I/O, CPU, and real load behavior.

## 11. Example Comparing Two Join Directions

Suppose a system has:

- `customers`: 2 million customers, with 1% in region `NORTH`.
- `orders`: 30 million orders, with varying order counts per customer.
- `order_items`: 90 million line items.
- `products`: 500 thousand products.

A query asks for orders in region `NORTH` since the start of the year and the product names in each order.

### Direction A: Filter Customers and Orders Early

One feasible plan might start by filtering `customers` by `region`, then joining with `orders` and `order_items`. If the date predicate is also selective and a matching index exists, orders can be narrowed before joining line items.

Potential benefits:

- Fewer input customers and orders.
- Fewer lookups in subsequent steps.
- Reduced intermediate data and memory usage.

Risks:

- If region `NORTH` actually accounts for a larger share than estimated, the filtered branch is not as small as expected.
- Without suitable indexes, early filtering may still scan large volumes of data.
- If `orders` has correlated distributions across date and region, single-column statistics may misestimate.

### Direction B: Start from Orders by Time

The optimizer might start by filtering `orders` by `created_at`, then joining `order_items`, `customers`, and `products`. This direction can make sense if the date range is very selective or has a matching index/partition.

Risks:

- If the time range is wide, many orders and line items enter the joins.
- If `region` is filtered only after joining, many intermediate rows may be created and then discarded.
- If `order_items` has many items per order, row counts can grow substantially before joins finish.

You cannot declare Direction A universally better than Direction B. The optimizer needs real statistics to know whether `region` or `created_at` is more selective and what each access path costs. Tuning requires verifying estimates and plans rather than picking join order from initial table sizes alone.

## 12. When Should You Rewrite SQL or Provide More Information?

If the optimizer fails to find a good plan, you may need to adjust how the query is expressed or supply better metadata about the data.

### Write Clear Join Conditions

Every relation needs an accurate join condition. Avoid implicit join syntax or missing predicates, as they easily produce Cartesian products and make queries hard to read.

### Use EXISTS When Only Checking Existence

For example, finding customers with at least one order:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

`EXISTS` expresses an existence check. The optimizer can use a semi join or equivalent strategy. Using an inner join followed by `DISTINCT` may create many intermediate rows before deduplicating, depending on the plan.

### Select Only Needed Columns

Avoid `SELECT *` in multi-table joins if the application uses only a few columns. Narrower intermediate rows reduce memory, I/O, bandwidth, and can improve covering index eligibility.

### Update Statistics and Constraints

Fresh statistics, accurate unique constraints, primary keys, and foreign keys help the optimizer estimate accurately and eliminate unnecessary options. Never declare constraints unless the data genuinely upholds them.

### Be Careful with CTEs and Materialization

CTEs can make SQL structure easier to understand, yet not every DBMS treats CTEs the same way. Some CTEs are inlined, while others may be materialized or restricted from transformations depending on version and structure. Do not use a CTE assuming it always forces the optimizer into a specific execution order.

## 13. Bounding Planning Time and Very Large Multi-Table Queries

Multi-table queries can spend significant time in the optimizer search phase. This often matters in workloads with many ad hoc queries, auto-generated SQL, or reports joining many tables.

Control approaches include:

- Eliminating unnecessary joins and removing tables used only for unused columns.
- Using views or appropriate data models to standardize access, while still checking plans after view expansion.
- Splitting a query into stages only when justified by cardinality, reuse, or optimizer limits; weigh materialization and round-trip costs.
- Limiting dynamically joined tables in report builders.
- Measuring planning time separately from execution time when the DBMS reports it.
- Checking configuration and thresholds for switching to approximate search algorithms when queries have very many relations.

Splitting one query into multiple statements can shrink the search space, but it can also add round trips, temporary tables, intermediate reads/writes, and cross-step consistency risks. Compare the total cost of the entire flow.

## 14. Investigation Workflow for Inefficient Join Order

When a multi-table query is slow, follow this sequence:

1. **Identify workload:** record call frequency, representative parameters, p50/p95/p99, and load level.
2. **Capture execution plan:** collect the estimated plan and actual metrics where safe.
3. **Sketch the join graph:** list tables, join predicates, filter predicates, and key relationships.
4. **Find cardinality errors:** locate the first node where estimated rows differ significantly from actual rows.
5. **Inspect statistics:** check histograms, most-common values, distinct counts, and column correlations.
6. **Check order and algorithms:** examine which branch joins first, nested loop/hash/merge, `loops`, and intermediate data size.
7. **Check access paths:** evaluate indexes, scans, partition pruning, and pushdown opportunities.
8. **Formulate a specific hypothesis:** for example, date filter not applied early, wrong tenant statistics, or hash build side larger than estimated.
9. **Test one controlled change:** update statistics, adjust an index, or rewrite SQL according to the hypothesis.
10. **Re-measure:** compare using the same parameters, same data, and same load; check related queries as well.

Where possible, record the plan identifier, DBMS version, statistics snapshot at measurement time, and relevant configuration. This helps explain plan changes after data growth or system upgrades.

## 15. Common Mistakes

- **Assuming table order in FROM dictates execution order:** the optimizer can reorder joins when semantics allow.
- **Always joining the smallest table first:** initial row count is insufficient; filter predicates, match ratios, row width, and access cost matter.
- **Looking only at table count:** complexity also depends on join graph topology, join types, filters, and data correlations.
- **Assuming all inner joins cost roughly the same:** orders that produce different intermediate sets can have vastly different costs.
- **Ignoring cardinality errors:** the optimizer can pick a bad plan even when the join algorithm itself is sound.
- **Forcing join order with hints prematurely:** hints can lock the optimizer into a poor plan as data or workloads shift.
- **Mistaking hash spills for an algorithm bug:** inspect the build side, memory, and estimates before changing join methods.
- **Overlooking outer joins and NULLs:** changing predicates or order can alter SQL results.
- **Splitting queries into multiple steps without counting overhead:** materialization, round trips, and consistency overhead can slow the overall workload.
- **Comparing two plans under different load levels:** insufficient evidence to conclude a new join order is better.

## 16. Join Order Review Checklist

When reviewing a multi-table query, answer:

1. How many relations are involved, and is the join graph fully connected with intended predicates?
2. Is there an accidental Cartesian product or missing join predicate?
3. Which filter predicate is most selective and where can it be applied earliest?
4. Do correlated predicates or skewed data make cardinality hard to estimate?
5. At which node do estimated rows and actual rows diverge?
6. At which step does the current join order create a large intermediate dataset?
7. Does nested loop, hash join, or merge join match the actual sizes of the two inputs?
8. Is a hash table or sort spilling to temporary storage?
9. Do indexes, column ordering, and partition pruning support the desired access path?
10. Do outer joins, semi joins, `LATERAL`, or other constructs restrict reordering?
11. Is the optimizer spending excessive planning time due to too many tables?
12. Does the change improve latency, I/O, CPU, and throughput under identical load conditions?

## Conclusion

The join order search space spans many arrangements and tree shapes for combining relations. For inner joins, the optimizer can exploit commutativity and associativity to reorder joins, whereas outer joins, semi joins, `LATERAL`, and semantic dependencies restrict transformations. As table counts rise, both candidate plans and estimation complexity grow, making good plan selection harder.

Join order quality depends heavily on cardinality estimation, data statistics, filter predicates, indexes, join algorithms, and intermediate set sizes. An effective tuning approach reads the join graph and execution plan, locates the first diverging node, identifies the root cause with metrics, and tests a controlled change. Re-measuring under identical workload conditions confirms that the new plan genuinely cuts cost and keeps performance stable as queries scale across multiple tables.
