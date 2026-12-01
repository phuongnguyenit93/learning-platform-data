# Nested loop, hash join, and merge join: conditions and trade-offs

A JOIN combines rows from two data sources based on a condition. In real-world queries, JOINs are often where data volume grows rapidly: one row in the left table can match many rows in the right table, multiple tables can be joined consecutively, and an unsuitable algorithm choice can trigger millions of lookups or produce a massive amount of intermediate data.

The query optimizer typically chooses among algorithms such as **nested loop join**, **hash join**, and **merge join** based on statistics, row estimates, indexes, data order, memory, and estimated cost. Each algorithm has its own effective operating regime. No JOIN algorithm is always the fastest.

In the **DATABASE_PERFORMANCE** module, performance tuning must be based on load measurements, execution plans, statistics, and data access mechanisms. Therefore, learning to distinguish the conditions and trade-offs of the three JOIN algorithms helps us read execution plans systematically, pinpoint the right bottlenecks, and verify changes on a representative workload.

## Learning objectives

After this lesson, you will be able to:

- Explain how nested loop join, hash join, and merge join process two datasets.
- Identify the data conditions and access paths suited to each algorithm.
- Evaluate the roles of cardinality, selectivity, index, sort order, memory, and data skew.
- Read basic JOIN signals in execution plans such as actual rows, loops, hash batches, sort, and spill.
- Distinguish the cost of each JOIN when data is small, data is large, inputs are pre-sorted, or a suitable index exists.
- Understand the impact of join order, outer join, duplicate rows, and NULLs on results.
- Propose how to measure and verify JOIN changes on realistic workloads.

## 1. What does a JOIN do in a query?

A JOIN takes rows from two inputs and combines those that satisfy the join condition. For example, the orders table stores orders, while order_items stores the line items within each order.

~~~sql
SELECT o.order_id,
       o.created_at,
       i.product_id,
       i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42;
~~~

In this query:

- orders is one input to the JOIN.
- order_items is the other input.
- The join condition is o.order_id = i.order_id.
- The tenant_id predicate filters the orders table.
- One order can have multiple line items, so one row in orders can match multiple rows in order_items.

If 1,000 orders are selected and each order has an average of 4 line items, the result may contain around 4,000 rows. The output row count depends on the data and join condition, not just the row counts of the two tables.

### 1.1. Distinguishing input, output, and cardinality

When reading a plan, distinguish between:

- **Input rows:** the number of rows each side feeds into the JOIN algorithm.
- **Output rows:** the number of rows the JOIN produces.
- **Cardinality estimate:** the number of rows the optimizer predicts at each step.
- **Actual cardinality:** the actual number of rows during execution.

The optimizer can pick the wrong algorithm if it misestimates row counts. For example, it predicts the outer side has only 20 rows, but in reality it has 200,000 rows. A nested loop with an inner lookup per row can become very expensive.

Cardinality also depends on uniqueness, foreign keys, NULLs, duplicates, and the distribution of the join key. Two tables having similar row counts does not mean the JOIN will produce a similar row count.

### 1.2. Logical JOIN and physical JOIN

SQL describes the required logical result, such as INNER JOIN or LEFT JOIN. The optimizer chooses the physical way to produce that result, such as nested loop, hash, or merge join.

The same SQL statement can have different plans when:

- Table row counts change.
- Statistics are updated.
- Filter parameters change.
- Indexes are created or dropped.
- Available memory changes.
- The DBMS chooses parallel execution.
- Optimizer version or configuration changes.

Therefore, you should not infer the JOIN algorithm solely from how the SQL is written. You need to inspect the actual execution plan of the DBMS in use.

## 2. Nested loop join

### 2.1. How it works

Nested loop join takes each row from the outer input and searches for matching rows in the inner input. You can picture it as two nested loops:

~~~text
for each row in outer_input:
    find matching rows in inner_input
    emit each matching pair
~~~

If the inner input has an index on the join column, the DBMS can perform an index lookup for each outer row. Without an index, some forms of nested loop may have to scan the inner input repeatedly, causing cost to grow very quickly.

For example, fetching orders for a tenant and then finding the corresponding line items:

~~~sql
SELECT o.order_id, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42;
~~~

If the tenant_id predicate selects only 20 orders and order_items has an index on order_id, nested loop can be very efficient: read 20 orders and then look up line items for each order.

### 2.2. When is nested loop suitable?

Nested loop is typically suitable when:

- The outer input is small after filtering.
- The inner input has an index supporting the join condition.
- Each lookup returns few rows.
- The query needs to stop early after a limited number of rows, such as combining ORDER BY and LIMIT in a suitable plan.
- Inner data is frequently in cache or the number of accesses is low.
- The JOIN is part of an OLTP transaction requiring low latency and accessing few rows.

A very small outer input can make nested loop cheaper than building a hash table or sorting both inputs.

### 2.3. Cost and weaknesses

The conceptual cost of nested loop depends on the outer row count and the cost of searching the inner side:

~~~text
Approximate cost
  ≈ cost of reading outer
  + outer rows × cost of finding matching rows in inner
~~~

This is an intuitive model, not an exact DBMS cost formula. If the inner lookup uses a B-tree index, each lookup may traverse multiple index pages and access additional table pages. If the outer side has hundreds of thousands of rows, the number of lookups can be huge.

Common risks:

- The outer input is much larger than estimated.
- The inner side lacks a suitable index.
- Each lookup accesses multiple scattered pages.
- Inner lookups repeat many times for duplicate keys.
- Cache misses and random I/O increase.
- A nested loop node has very high actual loops.
- The query can become parameter-sensitive because the outer row count varies widely.

If a plan shows a nested loop with 500,000 loops, check what each loop does, how many rows are returned per iteration, and the number of buffer reads. Many loops is not automatically bad: 500,000 lookups can be reasonable if the inner lookup is very cheap and the data is cached, but evidence is required.

### 2.4. Indexes for nested loop

An index on the join column of the inner input is often critical. For example:

~~~sql
CREATE INDEX idx_order_items_order_id
ON order_items (order_id);
~~~

This index helps locate line items by order_id. If the query also filters by product_id or needs to return quantity, a composite index or covering columns can be considered depending on the DBMS and workload.

However, do not add an index just because you see a nested loop. Check:

- Is the index lookup actually the time-consuming part?
- Is the inner input accessed too many times?
- What are the selectivity and distribution of the join column?
- Does an existing index already support the lookup?
- Is the index maintenance cost for INSERT/UPDATE/DELETE acceptable?

### 2.5. Nested loop and duplicate data

If the outer input has many rows with the same join key, the inner lookup may be repeated. Some DBMSs have mechanisms to cache lookup results or transform the plan, but do not assume this always exists. If the outer data has many duplicate keys and inner lookups are expensive, hash join may be more efficient because it processes datasets in batches.

## 3. Hash join

### 3.1. How it works

Hash join typically has two phases:

1. **Build:** The DBMS reads one input, usually choosing the smaller one based on estimates, and builds a hash table on the join key.
2. **Probe:** The DBMS reads the other input, hashes the join key, and finds matching rows in the hash table.

Conceptual model:

~~~text
hash_table = build_hash_table(build_input)

for each row in probe_input:
    key = hash(row.join_key)
    find matching rows in hash_table
    emit matching pairs
~~~

Hash join is typically used for equi-joins, meaning equality join conditions like a.customer_id = b.customer_id. Some DBMSs support variants or additional conditions, but you should not assume hash join fits every range comparison.

### 3.2. When is hash join suitable?

Hash join is typically suitable when:

- Both inputs are relatively large.
- The join condition is an equality comparison on hashable data types.
- There is no index efficient enough for nested loop.
- Data is not already available in key order for merge join.
- There is enough memory to hold the hash table or at least minimize partitions/spills.
- The query handles batch processing, reporting, or analytical workloads.

For example, aggregating revenue by customer requires joining orders with customers on a large dataset:

~~~sql
SELECT c.region, SUM(o.total) AS revenue
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-12-01 00:00:00'
GROUP BY c.region;
~~~

If the time range selects many orders and there is no access path that makes nested loop cheap, hash join can build a hash table from customers and probe each order.

### 3.3. Cost and memory

Hash join needs memory for the hash table and auxiliary structures. Size depends on the build row count, key size, payload, and hash table overhead. If the data does not fit in the allocated memory area, the DBMS may split it into multiple batches or partitions and write temporary data to storage.

When hash join spills:

- Temporary I/O increases.
- Data may need to be read and written in multiple passes.
- Execution time rises sharply.
- Other queries may compete for memory and storage.
- p95/p99 latency can degrade under high concurrency.

Do not simply raise the memory limit for every query. A setting that works for an isolated hash join can cause multiple concurrent queries to consume too much RAM. Inspect memory grants, batch counts, temp reads/writes, and total concurrently running queries.

### 3.4. Hash join and data skew

If many rows share the same join key, the hash table can have large buckets or a partition can become imbalanced. Skew makes one portion of the work take longer than the rest, especially in parallel plans.

For example, one tenant accounts for 60% of orders. If joining on tenant_id, one large key can dominate data volume. Check key distribution, actual rows per group, and balance across workers or partitions.

### 3.5. Hash join does not always require full table scans

The optimizer can filter data before building or probing. Predicate pushdown, partition pruning, and projection help shrink input sizes. If the build side is small after filtering, hash join can be very efficient. Therefore, when reading a plan, inspect input row counts after filters, not just the base table size.

## 4. Merge join

### 4.1. How it works

Merge join reads both inputs in join-key order and merges rows with matching keys. If both inputs are already sorted by the key, the DBMS can perform a sequential merge, advancing through each input without building a large hash table.

Conceptual model:

~~~text
read next key from left_input
read next key from right_input

compare keys:
  if left_key < right_key: advance left
  if left_key > right_key: advance right
  if equal: emit matching row pairs and advance through matching groups
~~~

When a key appears multiple times on both sides, merge join must produce all matching pairs according to JOIN semantics. For example, 3 rows with the same key on the left and 4 rows with the same key on the right can produce 12 result pairs.

### 4.2. When is merge join suitable?

Merge join is typically suitable when:

- The join condition is based on a compatible key order.
- Both inputs already have the required order from an index or an earlier processing step.
- Data is large and needs sequential processing.
- The sort order can be reused for ORDER BY or a subsequent step.
- A large hash table risks spilling or memory is constrained.
- Both inputs are read in order from indexes or suitable storage structures.

For example, if both orders and order_items have an index on order_id and the DBMS can read them in that order, merge join can avoid a separate sort step. However, check the actual plan: the existence of an index does not mean the optimizer will definitely choose an ordered index scan.

### 4.3. Sort cost

If the inputs are not sorted yet, the DBMS may have to sort one or both sides before merging. Sorting consumes CPU and memory; if data exceeds memory, it can spill to storage.

Consequently, merge join is not automatically cheaper than hash join. Compare:

- Input read cost.
- Required sort cost.
- Whether indexes can provide order.
- Row count and row width.
- Memory and temp I/O.
- Whether the sort order can be reused for a downstream ORDER BY or GROUP BY.

A merge join with two large sorts can perform worse than a hash join. Conversely, if the inputs are already ordered, merge join can run with small memory and sequential I/O.

### 4.4. Merge join and duplicate keys

When the join key is not unique, merge join must handle groups of rows sharing the same key on both sides. Output row count can be the product of the row counts in the two duplicate-key groups. This affects temporary memory, runtime, and result volume.

Never assume a join key is unique unless the schema guarantees it via a PRIMARY KEY or UNIQUE constraint. The optimizer can use statistics to estimate row counts, but complex duplicate distributions can skew predictions.

## 5. Comparing the three algorithms

| Criterion | Nested loop join | Hash join | Merge join |
|---|---|---|---|
| Core mechanism | Iterate outer, find matches in inner | Build hash then probe | Merge two ordered inputs |
| Typical suitable conditions | Small outer, cheap inner lookup | Equi-join on large datasets | Inputs already ordered or cheap to order |
| Role of indexes | Very helpful on inner input | Not required to join | Can provide input order |
| Memory demand | Usually low to moderate | Needs memory for hash table | Low if already ordered; sorting needs extra memory |
| Main risks | Many loops and random lookups | Hash spill, skew, memory pressure | Large sorts, duplicate groups |
| Typical I/O | Repeated lookups, potentially random | Scan/build/probe, temp I/O on spill | Sequential reads; sort I/O if needed |
| Workload pattern | OLTP, point lookups, small outer | Large data joins, reporting | Large data joins with matching order |
| Can stop early? | Possible in some plans | Usually must build before probing | Can stream in order depending on plan |

The table above describes common tendencies, not rigid rules. Each DBMS has its own variants, hybrid algorithms, parallelism capabilities, and cost rules.

## 6. Join conditions and algorithm applicability

### 6.1. Equi-join

An equi-join uses an equality comparison:

~~~sql
ON a.customer_id = b.customer_id
~~~

This is a common condition suitable for nested loop, hash join, and merge join alike. Which algorithm is better depends on input sizes, indexes, ordering, memory, and cardinality.

### 6.2. Non-equi join

A non-equi join uses conditions such as greater-than, less-than, ranges, or inequality predicates:

~~~sql
SELECT e.employee_id, r.rate_plan
FROM employees AS e
JOIN rate_ranges AS r
  ON e.salary >= r.min_salary
 AND e.salary < r.max_salary;
~~~

Traditional hash join is not directly suited for such range conditions because there is no single equality key to hash. Nested loop can evaluate candidate rows, especially when one side is small or has a supporting access path. Some DBMSs may use merge join or specialized algorithms for certain non-equi conditions. Always rely on the actual plan and DBMS documentation.

### 6.3. Multiple conditions in ON

For example:

~~~sql
ON a.customer_id = b.customer_id
AND b.is_active = TRUE
~~~

The b.is_active predicate may filter input b before joining, or be evaluated during the join. If a suitable index or partial index exists for active rows, the access path may change. However, where the predicate sits in the plan depends on the optimizer and JOIN semantics.

### 6.4. Data types and conversions

The two join columns should have compatible data types. If the DBMS has to cast one side, comparisons can burn CPU and may restrict index usage or hash/sort strategies. For instance, joining a varchar with an integer may require an implicit cast.

Check column types, collations, precision, and conversion expressions in the plan. Do not arbitrarily alter data types or add CASTs if doing so changes semantics or prevents index usage.

## 7. INNER JOIN, OUTER JOIN, and semantics

All three physical algorithms must preserve logical JOIN semantics. An optimizer can execute a LEFT JOIN using nested loop, hash, or merge join variants depending on the DBMS. Algorithm selection must not drop unmatched rows on the preserved side.

### 7.1. INNER JOIN

INNER JOIN returns only pairs with matching rows:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
INNER JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

If a customer has no orders, that customer does not appear. If there are multiple orders, the customer appears multiple times.

### 7.2. LEFT JOIN

LEFT JOIN keeps all rows from the left side; if there is no matching row on the right, the right columns receive NULL:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

Nested loop, hash, and merge join can all have outer join variants, though specific implementations depend on the DBMS. When reading a plan, verify whether the node preserves unmatched rows.

### 7.3. Predicates in ON vs. WHERE

With an outer join, moving a predicate between ON and WHERE can change the result:

~~~sql
-- Keep customers even if they have no PAID orders.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

If o.status = 'PAID' is moved to WHERE, rows without orders will have o.status = NULL and get filtered out. This can make the result behave like an INNER JOIN. Therefore, do not rewrite a JOIN just to nudge the optimizer into choosing another algorithm without verifying semantics.

### 7.4. NULLs in join conditions

Equality comparisons with NULL do not return TRUE. Two rows with a NULL join key do not automatically match each other under standard equality. Some DBMSs provide null-safe equality operators, but semantics differ.

When benchmarking or comparing two ways of writing a JOIN, include NULL data in the test suite if the join column is nullable.

## 8. Join order and input size

A query with multiple JOINed tables can have many combination orders. The optimizer usually searches for an order with low estimated cost. The JOIN algorithm chosen at each edge of the plan depends on intermediate row counts and access paths.

For example:

~~~sql
SELECT o.order_id, c.region, p.category
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN products AS p
  ON p.product_id = o.product_id
WHERE o.created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND c.region = 'NORTH';
~~~

If the time and region predicates filter data strongly, the optimizer may want to reduce the orders or customers set before joining. A cardinality misestimate in an early step can cause downstream steps to pick an oversized nested loop or an oversized hash table.

When analyzing join order:

- Compare estimated rows and actual rows after each filter/join.
- Identify which step introduces a large discrepancy.
- Check per-column statistics and cross-column correlations.
- Check whether the join key is unique.
- Check indexes and partition pruning.
- Evaluate the size of intermediate results.

Do not force JOIN order with hints before understanding the root cause. A hint can help in a specific case but easily becomes an outdated constraint as data and workloads evolve.

## 9. Reading JOIN execution plans

### 9.1. Signals to inspect

| Plan signal | What to check |
|---|---|
| Nested Loop / Nested Loops | Outer rows, inner lookup, actual loops |
| Hash Join / Hash Match | Build/probe side, memory, batches, spill |
| Merge Join | Input order, sort nodes, duplicate keys |
| Index Seek/Scan | Seek predicates, row count, additional lookups |
| Sort | Rows and bytes to sort, temp I/O |
| Filter | Rows discarded and filter placement |
| Estimated vs actual rows | Statistics accuracy |
| Parallel workers | Balance and amount of work per worker |

### 9.2. PostgreSQL example

You can run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT o.order_id, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42;
~~~

In PostgreSQL, the plan can show Nested Loop, Hash Join, or Merge Join along with the underlying scan nodes. Pay attention to:

- actual time, rows, and loops.
- Estimated rows versus actual rows.
- Buffers: shared hit/read and temp blocks if present.
- Hash batches and memory usage if provided by the plan.
- Sort method and disk usage.
- Filter and Rows Removed by Filter.

Node timings can be pipelined and nested; do not mechanically sum the times of every node. EXPLAIN ANALYZE actually executes the query and generates real load. For write queries, it can modify data. Use it only in an appropriate environment and under safe conditions.

### 9.3. MySQL example

MySQL 8.0.18 and later support EXPLAIN ANALYZE for SELECT queries:

~~~sql
EXPLAIN ANALYZE
SELECT o.order_id, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42;
~~~

The iterator tree output can report time, row counts, and loop counts. Combine with traditional or JSON EXPLAIN to inspect access type and chosen keys. Exact syntax and displayed fields depend on the version.

### 9.4. SQL Server example

SQL Server Actual Execution Plan can display Nested Loops, Hash Match, or Merge Join, along with actual rows, estimated rows, executions, memory grant, and spill warnings. You can combine STATISTICS IO/TIME to measure I/O and CPU/elapsed time:

~~~sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT o.order_id, i.product_id, i.quantity
FROM dbo.orders AS o
JOIN dbo.order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
~~~

The examples above only illustrate how to read the tools; operator names and metric calculations are not identical across DBMSs.

## 10. Statistics and estimation errors

The optimizer uses statistics to estimate row counts after filters and JOINs. If estimates are off, both the algorithm and join order can be suboptimal.

Important statistics include:

- Total row count and table size.
- Number of distinct values of the join key.
- Histograms or value distributions.
- NULL fraction.
- Unique constraints, primary keys, and foreign keys.
- Multi-column correlation statistics if supported by the DBMS.
- Data distribution across partitions.

For example, the optimizer estimates a tenant has 100 orders, whereas in reality it has 2 million. Nested loop may be chosen because the outer side is assumed small. When the actual input is large, inner lookups can explode.

When actual rows differ greatly from estimated rows:

1. Identify the first node with a large discrepancy.
2. Check statistics and when they were last updated.
3. Look for skew or correlation between columns.
4. Check parameter values and the plan cache.
5. Update statistics using the DBMS mechanism if needed.
6. Re-measure plans across multiple representative parameters.

Do not create indexes or force join algorithms to mask every cardinality issue. Improving statistics quality can help the optimizer choose better plans for many queries at once.

## 11. Memory, I/O, and parallel execution

### 11.1. Hash join memory

Hash join needs memory to store the hash table and metadata. If the memory grant is low or the build side is large, data may be split into batches and spilled to storage. Check temp I/O, batch count, memory grant, and concurrency.

Increasing memory can help a single query, but total RAM consumption scales with the number of concurrent queries. Evaluate at the system level, not just for a single session.

### 11.2. Merge join memory

If inputs are already sorted, merge join can use relatively little memory. If sorting is required beforehand, sort memory requirements can be high. Sort spills increase I/O and execution time.

An index with the right order can eliminate sorting, yet that index introduces write overhead. Measure the overall workload.

### 11.3. Nested loop I/O

Nested loop with many random lookups can generate high physical I/O if inner pages are not cached. If inner lookups hit the same data regions repeatedly, caching can keep cost low. Observe buffer hits, reads, and storage latency.

### 11.4. Parallel JOIN

Some DBMSs can execute hash join or merge join in parallel; nested loop can also be parallelized in some plans. Parallelism can boost throughput but consumes more CPU, memory, and I/O, while adding worker coordination overhead.

When reading a parallel plan, check actual worker count, missing workers, data imbalance, and work per worker. A parallel hash join where one partition is skewed can still let a single worker drag out the entire query.

## 12. Common scenarios that slow down JOINs

### 12.1. Joining before filtering

If large tables are JOINed before selective predicates are applied, intermediate row counts can balloon. The optimizer can often push predicates down, but subqueries, outer joins, aggregates, or expressions can restrict transformations.

Check whether filters are applied close to scans and whether actual rows entering the JOIN are abnormally high.

### 12.2. Joining on expressions or type casts

A condition like:

~~~sql
ON CAST(a.customer_code AS INTEGER) = b.customer_id
~~~

can hinder index usage on customer_code or increase CPU cost. Ideally, join columns should have compatible types by schema design. If conversion is necessary, check whether the DBMS can use an expression index or a computed/generated column, and verify the plan.

### 12.3. Unexpected many-to-many joins

If the join key is not unique on both sides, a key group can produce a Cartesian product within that key. For example, 100 rows on the left and 200 rows on the right with the same key can generate 20,000 result rows for that key.

Verify uniqueness, constraints, and duplicate distribution. If the business logic only needs an existence check, EXISTS or a semi-join may fit better than a standard JOIN.

### 12.4. Missing index on the inner side

Nested loop can become expensive if the inner side lacks a suitable access path. However, adding an index must be weighed against write overhead and other queries. For two large inputs, hash or merge join may be a better fit.

### 12.5. Sort or hash spill

Large sorts before merge join or large hash tables can spill. Inspect memory grants, temp I/O, input row counts, and early filtering opportunities. Do not assume increasing memory is the only solution.

### 12.6. Stale statistics or skew

Statistics that do not reflect actual distribution cause the optimizer to choose suboptimal join orders and algorithms. Inspect actual vs. estimated rows and parameters with varying selectivity.

## 13. Choosing algorithms in practice

Never pick an algorithm based solely on overall table size. Look at input sizes **after filtering** and access path costs.

| Scenario | Algorithm worth considering first | Reason |
|---|---|---|
| Outer has only a few rows left, inner has index on join key | Nested loop | Few lookups, direct access possible |
| Two large inputs, equi-join, no suitable pre-existing order | Hash join | Builds hash and probes in batches |
| Both inputs already ordered by join key | Merge join | Avoids sort cost and large hash tables |
| One large input filtered very selectively | Nested loop or hash join | Depends on remaining rows and indexes |
| Both inputs require large sorts | Compare hash vs. merge | Sort cost can erode merge benefits |
| Hash join spills frequently | Nested loop or merge if access/order fits | Reduces memory pressure and temp I/O |
| Nested loop performs very many random lookups | Hash or merge if inputs are large enough | Reduces repeated lookup overhead |

This table only helps form hypotheses. The optimizer may pick another option due to storage cost, parallelism, cache, join semantics, or statistics. Do not force an algorithm with hints before collecting plans and metrics.

## 14. Process for investigating and improving JOINs

### Step 1: Identify key query fingerprints

Use slow query logs, query statistics, or traces to find queries with high total runtime, poor p95/p99 latency, or heavy CPU/I/O consumption. Identify representative parameters.

### Step 2: Capture execution plans

Collect estimated and actual plans in an appropriate environment. Record the JOIN algorithm, join order, actual rows, estimated rows, loops, buffer reads, sorts, hash batches, and temp I/O.

### Step 3: Locate the cost driver

Find the first node with a large cardinality discrepancy or high resource consumption. Inspect filters, indexes, join keys, duplicates, NULLs, and data order.

### Step 4: Formulate a hypothesis

For example:

- Nested loop runs too many iterations because the outer input is larger than estimated.
- Hash join spills because the build side exceeds the memory grant.
- Merge join pays heavy sort costs because neither input is pre-ordered.
- The join produces too many rows because keys are not unique as assumed.
- Predicates are applied late, making JOIN inputs too large.

Each hypothesis should tie back to measurable signals.

### Step 5: Test one controlled change

You might try updating statistics, adding an index, fixing predicates, trimming intermediate columns, restructuring the query, or adjusting memory within safe bounds. Change one factor at a time to isolate the cause of any difference.

Do not rewrite SQL just to force nested loop into hash join or vice versa if the optimizer already picked the right algorithm. SQL should express business requirements clearly; plans are judged by actual results.

### Step 6: Verify correctness

Compare before/after results on the same dataset, including:

- Row counts and duplicate rows.
- Unmatched rows in LEFT/RIGHT/FULL JOIN.
- NULL values in join keys.
- One-to-one, one-to-many, and many-to-many relationships.
- Parameters with different selectivities.
- ORDER BY, LIMIT, and edge cases.

### Step 7: Re-benchmark on a representative workload

Measure p50/p95/p99, throughput, CPU, memory, I/O, temp usage, and lock waits across concurrency levels. Check impact on other queries sharing the same tables and indexes.

### Step 8: Monitor after deployment

Watch query digests, plan regressions, resources, and errors during both off-peak and peak hours. If gains are unstable or side effects appear, roll back according to plan.

## 15. Example: analyzing the three algorithms on the same problem

Suppose we need to join a filtered set of orders with order_items:

~~~sql
SELECT o.order_id, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 42
  AND o.created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND o.created_at < TIMESTAMP '2026-11-02 00:00:00';
~~~

### Case A: small tenant, narrow time range

The filter returns only 15 orders. order_items has an index on order_id and each order has few line items.

Nested loop can fit well: read 15 orders and look up line items for each. Hash join might scan and build a larger dataset than necessary. Merge join might require sorting with no benefit.

### Case B: large tenant, peak day

The filter returns 500,000 orders. Inner lookups by order_id would repeat massively. If order_items is also large, hash join can be more efficient by building a hash table from one side and probing the other.

Check the build side, memory grant, batch count, and spills. If the hash table does not fit in memory, efficiency can drop sharply.

### Case C: both inputs already have matching order

If the DBMS can read orders and order_items in order_id order without large sorts, merge join can process sequentially. It can suit large datasets, especially if that order is reused in a subsequent step.

However, if both inputs must be sorted, compare total sort cost against hash join. Do not pick merge join solely because it reads data sequentially.

### Takeaway from the example

The same SQL statement can have a different best algorithm depending on tenant, time window, line-item count, and cache state. If the query plan shifts with parameters, inspect plans across a representative parameter set and check whether the optimizer handles skew.

## 16. Common misconceptions

**Nested loop is always slow because it has two loops.** With a small outer input and cheap inner index lookups, nested loop is often a very efficient choice.

**Hash join is always good for large tables.** Hash join can spill when memory is insufficient, suffer from skew, or process unnecessarily large inputs.

**Merge join is always fast because data is read sequentially.** If two large inputs must be sorted, sort cost can outweigh the benefits of merging.

**If an index exists, the optimizer must use it.** The optimizer compares costs. A scan can be cheaper when many rows are needed or when index lookups cause heavy random I/O.

**JOIN order in SQL is the execution order.** The optimizer can reorder joins if the transformation preserves semantics and the DBMS allows it.

**Table row counts determine output row count.** Output cardinality depends on join keys, duplicates, uniqueness, and data distribution.

**One algorithm works best for all parameters.** Skew and parameter sensitivity can make a plan suitable for one set of values but unsuitable for another.

**Estimated cost equals actual runtime.** Cost is an internal optimizer estimate; actual plans and load measurements are needed for evaluation.

## 17. Checklist for analyzing slow JOINs

- [ ] Have you identified the query fingerprint and representative parameters?
- [ ] Have you collected both estimated and actual execution plans?
- [ ] Have you compared estimated rows against actual rows at each JOIN input and output?
- [ ] Have you identified the JOIN algorithm and join order?
- [ ] If nested loop, have you checked outer rows, inner lookups, loops, and buffer reads?
- [ ] If hash join, have you checked build/probe sides, memory, batches, skew, and spills?
- [ ] If merge join, have you checked input ordering, sort costs, and duplicate groups?
- [ ] Have you checked indexes on join keys and filter predicates?
- [ ] Have you checked data types, implicit casts, and collations of join keys?
- [ ] Have you checked NULLs, duplicates, and outer join semantics?
- [ ] Have you checked whether filters are applied early and whether intermediate results are too large?
- [ ] Have you measured CPU, memory, I/O, temp usage, and concurrency?
- [ ] Have you verified that before/after results are unchanged?
- [ ] Have you benchmarked across multiple parameter sets and mixed workloads?

## Conclusion

Nested loop, hash join, and merge join are three common ways to execute a join, each suited to different data conditions and access paths. Nested loop is typically efficient when the outer input is small and inner lookups are cheap; hash join typically fits equi-joins on large datasets when sufficient memory is available; merge join excels when both inputs already share a compatible order or can be ordered at a reasonable cost.

The practical choice depends on post-filter row counts, indexes, cardinality, skew, memory, sorting, I/O, and concurrency. Execution plans reveal what the DBMS chose; actual rows, loops, buffers, batches, spills, and timings explain the outcome. Pinpoint the costly node, examine statistics and join conditions, change one factor at a time, verify semantics, and re-benchmark on a representative workload. That is how to tune JOINs based on evidence rather than algorithm names.
