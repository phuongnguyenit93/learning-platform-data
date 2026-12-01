# Parsing, Query Transformation, and Plan Selection Phases

When an application sends a SQL statement, the database management system (DBMS) does not immediately read tables in the exact order the statement is written. Before accessing data, the DBMS must parse the syntax, resolve the meaning of table and column names, transform the query into equivalent forms, and choose a suitable execution plan. These decisions directly affect the number of rows read, join order, index usage, memory consumption, and required I/O.

In the **Query Optimizer** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains the phases from input SQL to the execution plan. The module trains a performance tuning approach grounded in workload measurement, execution plans, statistics, and data access mechanisms; therefore, understanding the optimizer pipeline helps you know which part of the plan to read, why the DBMS chose an access path, and what evidence can point to a suboptimal choice.

## 1. From SQL Statement to Data Operations

SQL describes the desired result declaratively. The author typically specifies tables, filter predicates, joins, grouping, and result ordering. The DBMS is responsible for deciding how to retrieve data to produce that result.

A generalized processing pipeline may include the following phases:

~~~text
SQL statement
    |
    v
Parsing
    |
    v
Name resolution and semantic checking
    |
    v
Internal query representation
    |
    v
Query Rewrite
    |
    v
Logical plan and equivalent alternatives
    |
    v
Physical plan generation, estimation, and selection
    |
    v
Execution plan
    |
    v
Operator execution and data access
~~~

This is a conceptual model. Exact naming, detailed ordering, and the degree of separation between phases vary across DBMSs. Some systems combine name resolution with semantic analysis; some perform multiple transformation passes during optimization; some may recompile or adapt the plan during execution.

The key is to distinguish between two groups of tasks:

- **Determining meaning:** Is the SQL statement valid, what objects do the names refer to, are the data types compatible, and what semantics must the result follow?
- **Finding how to execute:** Among alternatives that preserve meaning, which one has lower estimated cost given the current data and resources?

The optimizer must never arbitrarily change the result requested by the SQL statement. A plan that is fast but returns different rows, alters row multiplicity, or violates NULL semantics is invalid.

## 2. Parsing: Checking Statement Structure

Parsing turns a SQL string into a structure that the DBMS can process. The parser recognizes keywords, identifiers, operators, expressions, parentheses, and clause structure.

For example:

~~~sql
SELECT order_id, total
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID';
~~~

The DBMS recognizes this as a SELECT statement, the list of columns to return, the source table, and the condition expression. From there, the parser builds a syntax tree (or parse tree) reflecting the structure of the statement.

If the syntax is invalid, the statement usually stops at this phase and returns an error. For example, a missing comma, a misplaced keyword, or a missing parenthesis will prevent the parser from constructing a valid structure.

Parsing does not decide which table should be scanned or which index should be used. A statement can be completely valid syntactically while still referencing a nonexistent column, using incompatible data types, or lacking access permissions. Those issues are handled in semantic checking and authorization steps.

Some DBMSs support prepared statements, in which a statement can be parsed and prepared ahead of time and then reused with different parameters. However, how the parse tree, logical plan, and physical plan are reused varies across DBMSs and prepared statement modes.

## 3. Name Resolution and Semantic Checking

Once the syntactic structure is built, the DBMS must identify the exact objects referenced:

- Which table or view is referenced?
- Which column belongs to which table?
- In which schema or search path are schema-unqualified names looked up?
- Which functions and operators match the data types?
- Are the data types of expressions and comparisons compatible?
- Does the current user have permission to perform the operation?
- Which constraints, data types, and collation rules apply?

For example:

~~~sql
SELECT id, status
FROM orders
JOIN customers ON customer_id = id;
~~~

If both `orders` and `customers` have an `id` column, the name `id` in the expression may be ambiguous. The DBMS may require qualifying the table or alias:

~~~sql
SELECT o.id, o.status
FROM orders AS o
JOIN customers AS c ON o.customer_id = c.id;
~~~

Name resolution binds the names written in SQL to actual objects in the DBMS catalog or metadata. This is important when multiple schemas have tables with the same name, views hide underlying tables, or the search path changes.

Semantic checking must also preserve SQL rules, especially NULLs, data types, type casts, collations, functions, and operators. For instance, comparing with NULL does not behave like comparing equal to an ordinary value. An expression transformation is only valid when it preserves results under SQL's three-valued logic.

Access permissions and security mechanisms such as row-level security can also affect the dataset visible to a query. When reading a plan, remember that the query is optimized within the context of the user, privileges, and policies in effect at execution time.

## 4. Internal Query Representation

After parsing and semantic resolution, the DBMS usually creates an internal representation convenient for transformation and optimization. This representation may be a query tree, relational graph, or another internal structure.

For example, the statement:

~~~sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND c.region = 'NORTH';
~~~

Can be understood relationally as follows:

1. Retrieve data from `orders` and `customers`.
2. Match rows by `customer_id`.
3. Keep only rows where `status` is `PAID` and `region` is `NORTH`.
4. Project `order_id` and `customer_name`.

The internal representation separates the query's meaning from specific execution mechanics. It can describe selection, projection, join, aggregation, sorting, and row limits.

From this representation, the optimizer can consider multiple equivalent ways to execute the query. For example, a filter predicate on `orders` can be pushed down before the join to reduce the number of input rows. Choosing an index scan or sequential scan is decided only when evaluating physical access paths and their costs.

## 5. Query Rewrite

Query Rewrite transforms the query representation into another form while preserving semantics. The goal is to give the optimizer opportunities to find a more efficient plan or to simplify its work.

Common transformations include:

### 5.1. Pushing Filter Predicates Closer to the Data Source

Predicate pushdown moves filter conditions earlier in the query tree to reduce the number of rows passed through subsequent operators.

Before transformation, it can be visualized as:

~~~text
Project
  |
Filter orders.status = 'PAID'
  |
Join orders with customers
  |
Scan orders and customers
~~~

After pushing the predicate down:

~~~text
Project
  |
Join
  |----------------|
Filter             Scan customers
  |
Scan orders
~~~

If the filter predicate only references `orders` and the transformation preserves semantics, the DBMS can filter `orders` before joining with `customers`. When the number of `PAID` orders is small compared to all `orders`, the number of rows entering the join can drop significantly.

However, not every predicate can be pushed through every join. With an outer join, conditions placed in `WHERE` versus conditions placed in `ON` can produce different results. Non-deterministic functions, expressions with side effects, or conditions depending on evaluation order can also restrict transformations. The optimizer must respect SQL semantics.

### 5.2. Removing Unnecessary Columns

Projection pruning eliminates intermediate columns that are not needed to produce the final result. If the query only returns `order_id` and `customer_name`, the DBMS may not need to carry large columns such as notes or JSON payloads through join and sort steps.

Reducing intermediate columns can reduce data transferred between operators, memory used by sorts/hashes, and I/O. However, columns used for filtering, joining, grouping, sorting, or result expressions still must be retained where needed.

### 5.3. Expression Simplification and Constant Folding

Constant folding precomputes expressions that can be determined from constants:

~~~sql
WHERE quantity > 2 * 5
~~~

Can be simplified to:

~~~sql
WHERE quantity > 10
~~~

Similarly, simple logical expressions can be simplified or normalized so the optimizer can recognize predicates more easily. However, expressions containing functions that depend on time, session state, data, or non-determinism cannot be arbitrarily precomputed.

### 5.4. Subquery and Join Transformations

Some subqueries can be transformed into a semi join, anti join, or equivalent join. For example, `EXISTS` often expresses an existence check:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

The DBMS may transform the query into a semi join so it can stop searching once one matching row is found, depending on the plan and the DBMS.

`NOT EXISTS` can be transformed into an anti join under certain conditions. However, you should not blindly replace `NOT IN` with `NOT EXISTS` or vice versa without checking for `NULL`. If the subquery set contains `NULL`, `NOT IN` semantics can differ from a standard non-existence check.

### 5.5. Eliminating Unnecessary Joins

If the DBMS can prove that a joined table does not affect the result, does not produce duplicate rows, and does not alter semantics, it can eliminate that join. This capability depends on key constraints, uniqueness, foreign key relationships, and how the query uses columns.

Integrity constraints do more than protect data; when declared and trusted by the DBMS, they also help the optimizer reason about uniqueness or relationships between tables. If the actual data satisfies a rule in practice but the constraint is not declared, the optimizer may not be able to exploit that information.

### 5.6. View Expansion and CTE Handling

Views are usually expanded into their underlying query so the DBMS can optimize them together with the outer statement. Some CTEs may be inlined, while others may be materialized into an intermediate result. This behavior depends on the DBMS, version, and keywords.

Do not assume a CTE is always an optimization fence or always inlined. Materialization can avoid recomputing an expression used multiple times, but it can also force the DBMS to build a large intermediate result set. Inlining can open opportunities for predicate pushdown, though sometimes it makes expressions more complex or repeats work. Always inspect the actual plan.

## 6. From Logical Plan to Physical Plan

The logical plan describes the operations to perform in relational terms, such as filtering, joining, grouping, and projecting. The physical plan specifies which concrete operators the DBMS will use to execute them.

For example, a logical join between `orders` and `customers` can be implemented using:

- Nested loop join.
- Hash join.
- Merge join.

A logical filter can be implemented by a sequential table scan, an index scan, or an index seek. A logical sort can be implemented by an in-memory sort, a sort spilling to temporary storage, or leveraging existing order from an index.

Choosing a physical plan is a process of weighing costs and data characteristics. No single operator is always fastest in every situation.

### 6.1. Nested Loop Join

A nested loop join typically iterates over the rows of one side and looks up matching rows on the other side. It can be very efficient when the outer side is small and the inner side has a suitable index.

For example, if a query fetches 10 customers and then looks up orders by `customer_id`, an index lookup per customer can be cheaper than reading all of `orders`.

However, if the outer side has millions of rows and each row triggers scanning a large dataset, a nested loop can generate an enormous amount of work. You need to inspect loop counts, input row counts, and rows accessed on the inner side.

### 6.2. Hash Join

A hash join typically builds a hash structure from one side and probes it with rows from the other side. It fits many equijoins between two sizable datasets, especially when no suitable order or index is available.

Hash joins require memory. If the build dataset exceeds the allocated memory area, the DBMS may partition or spill intermediate data to temporary storage. Consequently, a hash join can be fast under low load but slow when many concurrent queries contend for memory.

### 6.3. Merge Join

A merge join combines two inputs already sorted on the join key. If the data already has the required order from an index or a prior operator, a merge join can avoid part of the sorting cost. If neither side is sorted, sorting both inputs can make the plan expensive.

### 6.4. Sequential Scan and Index Access

A sequential scan reads table pages sequentially. It can be appropriate when a query needs most of the rows, the table is small, or index access would generate many scattered reads.

An index scan or index seek locates rows through an index structure. They can be efficient when the predicate is selective and the query needs only a small fraction of the data. However, if many scattered rows must be fetched, the cost of reading data pages can exceed a sequential scan.

An index-only scan or equivalent mechanism can return data directly from the index without reading additional table pages under certain conditions. This depends on the DBMS, index type, required columns, and visibility state or related metadata.

## 7. How the Cost-Based Optimizer Selects a Plan

A cost-based optimizer (CBO) estimates the cost of candidate plans and picks one with a low estimated cost under the DBMS's cost model.

Cost may reflect multiple factors:

- Estimated number of rows flowing through each operator.
- Number of pages to read from memory or storage.
- CPU needed for filtering, joining, sorting, and expressions.
- Memory needed for hashing, sorting, or intermediate operations.
- Cost of writing/reading temporary data on memory spills.
- Cost of transferring data between workers or nodes in distributed systems.
- Operator startup cost and number of iterations.

The cost number in `EXPLAIN` is usually an internal relative unit of the DBMS, not milliseconds. Do not compare cost values across two different DBMSs or interpret a cost of 100 as 100 ms. Use cost to understand relative choices within the same environment and the same DBMS calculation model.

The optimizer usually cannot exhaustively try every possible plan. The number of alternatives grows rapidly with the number of joined tables and transformations. The DBMS uses heuristics, search limits, pruning rules, or search algorithms to bound optimization time. Therefore, the chosen plan is the best option according to the model and search space the DBMS evaluated, not a guarantee that it is the fastest plan under all real-world conditions.

## 8. Statistics and Row Count Estimation

One of the most important inputs to a cost-based optimizer is the cardinality estimate: the number of rows the DBMS predicts an operator will produce.

This estimate may be based on:

- Table row counts and page counts.
- Number of distinct values.
- Histograms or frequency distributions.
- NULL fraction.
- Multi-column statistics or column correlation if supported by the DBMS.
- Unique, primary key, and foreign key constraints.
- Information about parameter or literal values in the query.

If the estimate is wrong, the costs of candidate plans are also wrong. For example, the optimizer may think a filter returns 10 rows when it actually returns 500,000 rows. It might choose a nested loop with many index lookups, whereas a hash join or sequential scan would be more appropriate.

An example of a skewed distribution:

| status | Illustrative row share |
|---|---:|
| PAID | 88% |
| PENDING | 8% |
| CANCELLED | 4% |

An index on `status` is not guaranteed to be equally beneficial for every value. Filtering `PAID` may return most of the table; filtering `CANCELLED` can be much more selective. If statistics only record the number of distinct values without describing skew, estimates can be inaccurate.

When reading a plan, compare estimated rows with actual rows if the DBMS provides them. A large discrepancy in an early operator can propagate into downstream joins and sorts. Check whether statistics are stale, whether data has skewed distributions or correlated columns, and whether current parameters represent the workload.

## 9. Choosing Join Order

When a query joins multiple tables, the order in which joins are executed can heavily impact intermediate row counts and cost. The optimizer can consider many different orders based on cardinality estimates and cost.

Suppose there are three tables:

- `customers`: customer information.
- `orders`: orders.
- `order_items`: order line items.

A query can join `customers` with `orders` first and then join `order_items`; or process `order_items` and `orders` first and then join `customers`. Which option is better depends on filter predicates, selectivity, and data distribution.

If the query filters `customers` to a region with only 100 customers, it may be useful to start from that small customer set and look up matching `orders`. If the query filters `orders` to a very narrow time range, starting from `orders` may be more efficient.

Do not assume you control `JOIN` order solely from the order written in SQL. Many DBMSs are allowed to reorder inner joins when the transformation preserves semantics. Outer joins, lateral joins, non-deterministic functions, row limits, or other constraints can restrict reordering.

## 10. Parameter-Dependent Plans and Plan Caching

A query may be called with parameter values that have very different distributions. For example, a large tenant has millions of orders while a small tenant has only a few hundred. A plan that works well for a small tenant may not work well for a large tenant.

DBMSs may:

- Re-optimize for every call or group of calls.
- Generate a shared plan for a prepared statement.
- Reuse a cached plan.
- Use parameter values at compile or optimization time.
- Choose a generic plan to avoid frequent recompilation.
- Support multiple plans or adaptive mechanisms in some cases.

Parameter sniffing or parameter sensitivity is the phenomenon where plan choice is influenced by the parameter value used at optimization time. This is not inherently a bug; it becomes a problem when one plan is reused for values with vastly different distributions.

When investigating, test multiple representative parameter groups rather than just a single value. Compare plans, estimated/actual row counts, and latency across data slices. Before using hints, forcing a plan, or disabling caching, understand the specific DBMS mechanism and evaluate the impact on the entire workload.

## 11. Reading Execution Plans to Understand Optimizer Decisions

`EXPLAIN` or an equivalent tool shows the plan the DBMS expects to use. Some systems support an analytical execution mode such as `EXPLAIN ANALYZE` to include actual runtime metrics.

Illustrative example:

~~~sql
EXPLAIN
SELECT o.order_id, o.created_at, o.total
FROM orders AS o
WHERE o.tenant_id = 42
  AND o.status = 'PAID'
  AND o.created_at >= DATE '2026-01-01'
ORDER BY o.created_at DESC
FETCH FIRST 50 ROWS ONLY;
~~~

When reading a plan, inspect:

1. Access path: sequential scan, index scan, index seek, or another access method.
2. Filter predicates: which conditions are applied at the data read step and which are applied later.
3. Estimated rows versus actual rows.
4. Loop counts for each operator.
5. Join algorithms and table join order.
6. Sort, aggregate, hash, and intermediate operators.
7. Memory, spills, and temporary data if reported.
8. Cost, elapsed time, CPU, or I/O as supported by the DBMS.

`EXPLAIN` usually shows only the estimated plan. `EXPLAIN ANALYZE` or an equivalent mode may execute the statement. Especially for `INSERT`, `UPDATE`, or `DELETE`, analytical commands can modify data. Read the DBMS documentation and use an appropriate environment, dataset, or safe transaction mechanism before running them.

Notes for interpretation:

- A full table scan is not automatically bad; if most of the data is needed, it can be cheaper than an index.
- An index scan is not automatically good; accessing many scattered pages can incur high I/O.
- Low cost does not guarantee low elapsed time if the server is experiencing resource contention.
- Estimated row counts much lower than actual row counts can cause poor join choices.
- An operator with high time is not necessarily the sole root cause; it may be waiting on data from an earlier step.
- Actual metrics for parallel queries must be interpreted according to how the DBMS aggregates workers and time.

## 12. End-to-End Example: From SQL to Plan

Suppose an API needs to display the 50 newest `PAID` orders for a tenant:

~~~sql
SELECT o.order_id, o.created_at, o.total, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.tenant_id = :tenant_id
  AND o.status = 'PAID'
  AND o.created_at >= :from_time
ORDER BY o.created_at DESC
FETCH FIRST 50 ROWS ONLY;
~~~

### Parsing and Resolution Phase

The parser builds the structure for `SELECT`, `FROM`, `JOIN`, `WHERE`, `ORDER BY`, and the row limit. The resolver identifies `orders`, `customers`, the columns, data types, and access permissions. If `customer_id` appears in both tables, explicitly qualifying aliases `o` and `c` avoids ambiguity.

### Rewrite Phase

The optimizer may push the predicates on `tenant_id`, `status`, and `created_at` down near the `orders` source. Unneeded columns can be pruned from intermediate steps. If views or CTEs exist, the DBMS may inline or materialize them according to its rules.

### Estimation Phase

The optimizer estimates the number of orders for the tenant matching the predicates, the related customers, and the rows after the join. Statistics on `tenant_id`, `status`, and `created_at` affect this estimate. If tenant data is heavily skewed, insufficiently detailed statistics can make the estimate inaccurate.

### Physical Plan Selection Phase

One candidate may start from `orders` using a composite index, retrieve a small set of rows matching the predicates and time order, and then look up matching customers with a nested loop. Another candidate may scan a range of `orders`, use a hash join with `customers`, and sort the result before limiting to 50 rows.

You cannot conclude which option is better from SQL alone. You need to inspect estimated/actual rows, the plan, selectivity, and read/write load. A composite index such as `(tenant_id, status, created_at)` may be a candidate to test, but its benefit depends on data distribution, sort order, how the DBMS handles row limits, and index maintenance overhead.

### Verification

1. Record p50, p95, p99, and endpoint frequency.
2. Collect plans and statistics for the query with a small tenant, a large tenant, and representative `status` values.
3. Compare estimates against actual row counts.
4. Identify which operator or step accounts for the most work.
5. Formulate a hypothesis, such as inaccurate cardinality estimates or an access path reading too many rows.
6. Test one change in an appropriate environment.
7. Re-measure with the same parameter groups and load levels, checking reads, writes, CPU, I/O, and correctness.

If you measure only a small tenant, you can miss a poor plan for a large tenant. If you inspect only a single run after caches are warm, you can misjudge I/O impact. Use multiple representative cases.

## 13. When Can the Optimizer Not Transform as Expected?

Not every intuitively equivalent SQL expression can be freely transformed. Several factors constrain the search space:

- **Outer join:** the placement of conditions in `ON` versus `WHERE` can change whether unmatched rows are preserved.
- **NULL:** `NOT IN`, `NOT EXISTS`, and comparisons can behave differently when the dataset contains `NULL`.
- **Non-deterministic functions:** functions depending on time or state may not be safely recomputed or pushed down arbitrarily.
- **Ordering and row limits:** `ORDER BY`, `LIMIT`/`FETCH`, and pagination can restrict join reordering.
- **Aggregation:** pushing grouping past a join is only valid under specific conditions; otherwise it can alter results.
- **Window functions:** window ordering and framing can depend on the entire preceding row set.
- **CTE materialization:** a materialization boundary can restrict predicate pushdown or operator merging.
- **Security policies:** views, row-level security, and permissions can create boundaries the optimizer must preserve.

This is why SQL rewrite tricks should not be applied mechanically. Always verify semantic equivalence and inspect the actual plan. If a transformation makes a query faster but changes the result set or required ordering, it is not a valid optimization.

## 14. Common Misconceptions About the Optimizer

**Assuming SQL executes in the order written.** SQL describes the desired result; the DBMS may reorder filtering, joining, and data access as long as semantics are preserved.

**Assuming the parser chooses indexes.** Parsing and semantic resolution build a valid structure; access path selection belongs to optimization and physical planning.

**Assuming cost equals wall-clock time.** Cost is typically an internal relative unit and should be used to understand choices within the same DBMS and configuration.

**Assuming an index is always better than a table scan.** Selectivity, number of pages to read, data order, and table size determine the benefit.

**Assuming the estimated plan is always accurate.** Stale statistics, skewed distributions, column correlations, and sensitive parameters can cause wrong cardinality estimates.

**Assuming every subquery is slow.** The optimizer can transform subqueries into joins or semi/anti joins. Inspect the plan rather than judging by SQL appearance.

**Assuming hints are the default fix.** Hints can lock the system into a choice suited to current data that becomes poor when workload or data distribution shifts. Use them only with evidence and a monitoring plan.

**Testing only one parameter set.** A plan good for a common value can be very poor for a rare value or a large tenant. Test representative groups.

## 15. Checklist for Reading and Evaluating Optimization

- [ ] The SQL statement is syntactically and semantically valid.
- [ ] Schema, tables, columns, data types, and access permissions are properly resolved.
- [ ] Filter predicates, joins, grouping, sorting, and result limits are understood.
- [ ] Potential rewrites that may appear in the plan are recognized.
- [ ] The logical plan is distinguished from the physical plan.
- [ ] Scan types, join algorithms, sorts, and aggregates have been inspected.
- [ ] Cardinality estimates have been compared against actual row counts.
- [ ] Statistics, skewed distributions, and column correlations have been checked.
- [ ] Multiple representative parameter values have been tested.
- [ ] Cost is not interpreted as milliseconds.
- [ ] Table scans or index usage are not judged as always good or always bad.
- [ ] Transformations are verified to preserve SQL semantics.
- [ ] Changes are tested with a hypothesis and re-measured on a representative workload.
- [ ] Impacts on CPU, I/O, memory, writes, and correctness have been checked.

## 16. Key Principles to Remember

The query optimizer turns declarative SQL into a concrete execution plan through multiple phases: parsing, name and semantic resolution, internal representation, query rewrite, cost estimation, and physical operator selection. Each phase solves a different class of problems and must preserve the result requested by the statement.

To optimize performance, read the plan to understand how the DBMS transformed the query and which execution strategy it chose, then check row estimates, statistics, and actual runtime metrics. When a plan is suboptimal, look for the cause in the data, statistics, parameters, indexes, or query semantics before changing SQL or adding hints. A sound decision must be verified across representative load cases while preserving data correctness.
