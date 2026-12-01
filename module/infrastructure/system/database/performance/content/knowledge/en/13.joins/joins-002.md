# Join input sizes, loop counts, and intermediate data volume

Join performance depends heavily on the row counts of both sides, the number of rows that actually match, how many times a branch is executed, and the volume of intermediate data that must be produced. A query can join two tables on valid keys and still be slow if an input is larger than expected, one side is repeated thousands of times, or each row on one side matches too many rows on the other. When intermediate results swell, the DBMS must spend more CPU, memory, buffer pool space, and I/O; sort or hash operations can also spill to temporary files.

In the **DATABASE_PERFORMANCE** module, performance tuning must rely on load measurements, execution plans, statistics, and data access mechanisms. The **Joins** chapter helps learners analyze the size of both join inputs, loop counts, and intermediate data volume. This lesson focuses on estimating cardinality, reading actual rows and loops in execution plans, understanding fanout and many-to-many joins, comparing nested loop, hash join, and merge join, and finding ways to reduce data processed while preserving query semantics.

After this lesson, learners will be able to:

- Explain the cardinality of both inputs and the output row count of a join.
- Identify fanout, one-to-many, and many-to-many relationships that cause intermediate results to grow rapidly.
- Read actual rows, estimated rows, and loops to pinpoint branches executed repeatedly.
- Distinguish the costs of nested loop, hash join, and merge join based on input sizes.
- Identify sort/hash spills, skew, and cardinality estimation errors.
- Reduce intermediate data volume using filtering, column projection, pre-aggregation, or join reordering when semantics allow.
- Verify changes using execution plans and measurements under representative load.

## 1. The size of both join sides determines the workload

### 1.1. Input and output cardinality

Cardinality is the number of rows in a result set or an intermediate relation. For a join between two inputs A and B, distinguish three quantities:

- Input cardinality A: the number of rows branch A supplies to the join.
- Input cardinality B: the number of rows branch B supplies to the join.
- Output cardinality: the number of row pairs satisfying the join condition.

If A has 10,000 rows and B has 50,000 rows, that does not mean the join produces 60,000 rows. Output row count depends on join keys, value distribution, duplicate key counts, filter predicates, and join type.

For an equi-join on a single key, you can picture matching pairs as follows: for each key value v, multiply the number of occurrences of v in A by the number of occurrences of v in B, then sum those products across matching values. Conceptual formula:

\[
|A \bowtie B| = \sum_{v} f_A(v) \times f_B(v)
\]

Where f_A(v) and f_B(v) are the row counts carrying value v on each side. This formula shows why skewed data or frequent duplicate keys can make the output much larger than intuition based on table row counts suggests.

If each row in A matches an average of 5 rows in B, then 100,000 rows in A can produce roughly 500,000 output rows. If each row in A matches 100 rows in B, the output can reach 10 million rows. Large intermediate results increase the cost of subsequent steps, even when the application ultimately needs only a small fraction of the result.

### 1.2. One-to-one, one-to-many, and many-to-many relationships

The relationship type between the two sides directly affects fanout:

| Relationship | Characteristics | Typical impact |
|---|---|---|
| One-to-one | Each row in A matches at most one row in B | Output cardinality usually does not exceed the row count of the side with at least one match |
| One-to-many | One row in A matches many rows in B | Output row count can grow according to the average number of child rows |
| Many-to-many | Multiple rows in A and multiple rows in B share the join key | Each key group can produce the product of row counts |
| Unmatched | Some rows have no partner | INNER JOIN drops them; OUTER JOIN can preserve rows on the preserved side |

For example, a customer has 12 orders and each order has 4 line items. Joining customers with orders produces 12 rows for that customer; joining next with order items produces 48 rows. This is the correct result of chained one-to-many relationships.

However, if you also join a payment events table with 3 events per order, each line item may be repeated 3 times. One customer then produces 144 rows. If a report sums order totals after this join, the total can be multiplied erroneously because each order appears multiple times.

### 1.3. Fanout and data amplification

Fanout describes how many rows on the inner or downstream side a single input row can generate or match. High fanout increases processing iterations and result set size.

Fanout can come from:

- Non-unique join keys on both sides.
- A join condition missing part of a composite key.
- Data with many duplicate values.
- A child table storing many historical or event records for the same entity.
- Filter predicates applied too late.
- Range joins or non-equi conditions that can match many rows.

If a table has a composite primary key (tenant_id, order_id) but a query joins only on order_id, data across tenants can be mismatched and row counts can grow unexpectedly. Joining on the full business key both ensures correct results and limits unnecessary fanout.

### 1.4. Output cardinality matters more than individual table row counts

A table with millions of rows can still be joined efficiently if filter predicates narrow each input down to a few hundred rows and the join key has good selectivity. Conversely, two relatively small tables can produce a massive result if the key has few distinct values and many duplicates.

Therefore, do not choose a JOIN algorithm based only on full table size. Look at post-filter size, actual rows entering the join, matching rows, and the size of the result that downstream steps must process.

## 2. How does intermediate data swell?

### 2.1. Each join can produce an intermediate relation

The optimizer usually builds plans as trees. The output of one JOIN node can become the input to the next JOIN, GROUP BY, DISTINCT, ORDER BY, or window function.

For example:

~~~sql
SELECT
    c.customer_id,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN payment_events AS pe
    ON pe.order_id = o.order_id
GROUP BY c.customer_id;
~~~

Suppose each order has 4 order_items rows and 3 payment_events rows. When joining both child tables solely on order_id, each order can generate 4 × 3 = 12 intermediate rows. Each line item's value is repeated 3 times; the subsequent SUM can calculate revenue at 3 times the true value.

The issue here is not only performance. Business results are also wrong because the join duplicates rows before aggregation. Re-examine the intent: if you only need to confirm an order has payments, you can use EXISTS; if you need to aggregate both sides, aggregate each side independently by order_id before joining.

### 2.2. Example of avoiding duplication via pre-aggregation

If the goal is to get line-item revenue by customer and payment event count, each child table can be aggregated separately:

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_total
    FROM order_items
    GROUP BY order_id
),
payment_counts AS (
    SELECT
        order_id,
        COUNT(*) AS payment_event_count
    FROM payment_events
    GROUP BY order_id
)
SELECT
    o.customer_id,
    SUM(it.order_total) AS revenue,
    SUM(COALESCE(pc.payment_event_count, 0)) AS payment_events
FROM orders AS o
JOIN item_totals AS it
    ON it.order_id = o.order_id
LEFT JOIN payment_counts AS pc
    ON pc.order_id = o.order_id
GROUP BY o.customer_id;
~~~

Each CTE produces at most one row per order_id. When joined with orders, cardinality is not multiplied by both line item count and payment event count simultaneously.

This is one way to write the query that can reduce intermediate data volume and ensure accurate aggregation. However, not every case needs CTEs or pre-aggregation. The optimizer may inline CTEs, push operations down, or choose another plan depending on the DBMS and version. Inspect the actual execution plan and ensure pre-aggregation does not alter semantics.

### 2.3. Cost of intermediate data

A large intermediate set can cause:

- More key comparisons and join predicate evaluations.
- Larger memory allocations for hash tables or sorts.
- More pages read or written.
- Temporary I/O when sorts/hashes do not fit in memory.
- More rows passed between plan nodes.
- Higher CPU usage for downstream GROUP BY, DISTINCT, or window functions.
- More data transferred to the application if results are not narrowed.

If a JOIN's output is much larger than the final result, investigate whether rows can be eliminated earlier. Still, preserve semantics: filtering in the wrong place can drop required rows in an OUTER JOIN or alter aggregation results.

### 2.4. Projection: keep only needed columns

Every intermediate row has a width (row width). If a query carries unnecessary columns across multiple JOINs, the DBMS must store and move more bytes.

For example, if downstream steps only need order_id and customer_id, carrying long product descriptions, JSON, or binary columns through a hash join can make the hash table significantly larger.

Select only the required columns at each stage. That does not mean wrapping every table in a subquery; the optimizer can prune unused columns automatically when it has sufficient information. Still, writing clear queries, avoiding SELECT *, and keeping large payloads out of intermediate sets reduces memory bloat risk and makes query intent easier to inspect.

## 3. Loop counts in execution plans

### 3.1. Why do loops matter?

A node in an execution plan can be executed multiple times. This commonly appears in nested loop joins, correlated subqueries, or branches invoked once per outer row.

If an inner index scan reads an average of 3 rows per invocation but runs 100,000 times, total rows passing through that node can be around 300,000. An operation that looks cheap per call can become expensive when loops are high.

Read these together:

- Actual rows: the actual number of rows the node produces per execution as reported by the DBMS.
- Loops or Actual Number of Executions: the number of times the node is executed.
- Actual time: the node's actual runtime, understanding how the DBMS aggregates it across multiple loops.
- Buffers or logical reads: the number of pages accessed.
- Rows Removed by Filter: rows discarded at the node if displayed by the DBMS.

Never look at actual rows while ignoring loops.

### 3.2. Reading loops in PostgreSQL

PostgreSQL EXPLAIN ANALYZE shows actual rows and loops. When loops > 1, row counts and timings on many plan lines are reported as averages per execution. You can estimate total rows produced by multiplying actual rows by loops, keeping in mind this is an approximation from rounded averages.

For example:

~~~text
Nested Loop
  (actual time=0.080..420.000 rows=250000 loops=1)
  -> Seq Scan on selected_customers
       (actual time=0.020..8.000 rows=50000 loops=1)
  -> Index Scan using idx_orders_customer on orders
       (actual time=0.003..0.006 rows=5 loops=50000)
       Index Cond: (customer_id = selected_customers.customer_id)
~~~

The inner branch is called 50,000 times. Each call returns 5 rows on average, totaling about 250,000 rows. If each index scan requires one or more heap lookups, total accesses can be substantial even though a single call is very fast.

In PostgreSQL, actual time on nodes with high loops must also be read according to EXPLAIN ANALYZE display rules; do not sum timings across all nodes because parent node times include child node times. Similarly, BUFFERS on a parent node can include child node activity, so summing every line double-counts.

### 3.3. How SQL Server and MySQL report execution counts

In SQL Server actual execution plans, properties such as Actual Number of Executions, Actual Number of Rows, and per-thread metrics show how many times a branch was invoked. Distinguish per-execution averages from total rows depending on how the tool displays them.

MySQL EXPLAIN ANALYZE can display actual rows and loops for each iterator. Formatting and exact meanings depend on the version. Read the specific engine's output rather than blindly applying PostgreSQL's interpretation.

Even though field names differ, the core questions remain: which branch is invoked repeatedly, how many rows does each call process, and what is the total amount of work?

### 3.4. Correlated subqueries can create loops

A correlated subquery referencing columns from an outer query may execute once per outer row unless the optimizer transforms it into a semi-join or another plan shape.

For example:

~~~sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count
FROM customers AS c
WHERE c.region_id = 10;
~~~

If the region has 200,000 customers and each subquery call must scan significant data, total work can be large. A suitable index on orders(customer_id) can make each lookup cheaper; in some cases, rewriting as a JOIN and GROUP BY helps the optimizer process it as a set.

Do not assume correlated subqueries are always slow. If the outer query returns only a few rows and the inner lookup has a good index, nested execution can be very efficient. Inspect actual loops and runtime.

## 4. Nested loop join and the size of both sides

### 4.1. How it works

Nested loop selects one side as the outer input. For each outer row, the DBMS finds matching rows in the inner input. The inner input can be an index scan, a materialized table, or another plan subtree.

General work model:

\[
\text{Work} \approx |Outer| \times \text{Cost of one inner execution}
\]

If the outer side is small and the inner side has a matching index, nested loop is typically efficient because only a few keys need to be looked up. If the outer side is large and the inner side must be scanned repeatedly, cost can climb very fast.

### 4.2. When nested loop fits well

Nested loop is typically suitable when:

- One side has few rows after filtering.
- The other side has an index supporting the join condition.
- Each inner lookup returns few rows.
- The query has a LIMIT and can stop early once enough results are found.
- The join is highly selective and does not need to read most of both tables.

For instance, fetching customer details for 20 selected orders by order_id can use nested loop and index lookups very quickly.

### 4.3. When nested loop becomes expensive

Nested loop can become a problem when:

- The outer input is much larger than estimated.
- The inner scan lacks a suitable index.
- The inner node executes hundreds of thousands or millions of times.
- Each lookup triggers random I/O.
- Each outer row matches many inner rows.
- The inner input has to be sorted or recomputed on every call.

If the inner branch is a Seq Scan with very high loops, investigate why the optimizer did not use an index or choose another algorithm. Possible reasons include a missing index, wrong estimate, non-sargable join condition, or statistics not reflecting the data.

### 4.4. Diagnosing with metrics

When you see a nested loop, record:

1. Actual rows of the outer side.
2. Loops of the inner side.
3. Average actual rows per inner execution.
4. Buffers/logical reads of the inner side.
5. Output row count of the join.
6. Node runtime and total query runtime.
7. Estimated vs. actual row counts.

For example, 100 outer rows, 1 inner row per call, and 100 loops can be a great plan. 500,000 outer rows, 8 inner rows per call, and 500,000 loops produce about 4 million output rows; with additional heap lookups, the cost will be substantially higher.

## 5. Hash join and build/probe sizes

### 5.1. The two sides of a hash join

Hash join typically has two roles:

- **Build side:** the DBMS reads one input and constructs a hash table keyed by the join key.
- **Probe side:** the DBMS reads the other input, hashes each row's key, and looks up matching rows in the hash table.

The build side needs enough memory for the hash table and required metadata. The probe side determines the number of hash probes. A smaller input is usually a better candidate for building, though the optimizer also considers cardinality, row width, predicates, distribution, and read cost.

Build-side size is not just row count. One million rows with a narrow key and compact payload may require less memory than one hundred thousand rows carrying multiple long string columns or JSON.

### 5.2. When hash join fits well

Hash join is typically suitable when:

- Both inputs are medium or large in size.
- The join condition is a hashable equality predicate.
- No cheap per-outer-row index lookup exists.
- One side can fit in an in-memory hash table.
- The query needs to process a large portion of both inputs.

Hash join typically avoids repeating a full inner scan for each outer row. Instead, it builds the hash table once and probes it with rows from the other side.

### 5.3. Hash spills and multiple batches

If the hash table does not fit in allocated memory, the DBMS may partition the data into multiple batches or partitions and write intermediate data to disk. This increases temporary I/O and execution time.

In PostgreSQL, EXPLAIN ANALYZE can show Batches, Memory Usage, and temporary blocks. If Batches is greater than 1, the hash join or hash operation had to process multiple batches. In SQL Server, actual plans can display memory grants and hash spill warnings. MySQL has its own mechanisms and reporting depending on the version.

When you observe a spill, inspect:

- Estimated rows vs. actual rows of the build side.
- Input row width.
- Post-filter row counts.
- Memory grant or work memory settings.
- Batch count and temporary read/write volume.
- Concurrency of queries competing for memory.

Do not immediately just increase memory. If estimates are wrong or inputs are huge due to join fanout, fixing statistics or shrinking inputs can work better. Raising memory for one query can starve concurrent queries of RAM.

### 5.4. Skew in hash join

Data skew occurs when a few key values appear far more often than the rest. Certain partitions or buckets can receive most of the data, causing uneven processing times.

For example, 90% of records have tenant_id belonging to one large tenant, while other tenants have only a few hundred rows. One hash partition can grow unusually large. In parallel execution, one worker may have to process far more data than others, making total query runtime dominated by the slowest worker.

Inspect histograms, most common values, actual rows per partition or thread if provided by the DBMS, and data skewness. Do not assume uniform distribution just because a column has many distinct values.

## 6. Merge join and data ordering

### 6.1. How it works

Merge join reads both inputs in join-key order and advances through them to find matching values. If inputs are already sorted appropriately, the DBMS can avoid some sorting cost. If not, the plan may need to sort one or both sides.

Merge join can be efficient for large datasets, especially when both inputs already have compatible ordering from indexes or prior steps. However, sorting can produce large intermediate data and spill if memory is insufficient.

### 6.2. Duplicate keys and value groups

If a key value appears multiple times on both sides, merge join must emit all matching pairs in that group. A group with 100 rows in A and 200 rows in B can generate 20,000 output pairs. The merge algorithm does not eliminate fanout; it only organizes how pairs are matched in order.

Thus, even when a plan uses Merge Join, output cardinality can still be very high if the relationship is many-to-many.

### 6.3. Input sorting and memory cost

If the two inputs do not share a compatible order, the DBMS may insert Sort nodes before Merge Join. Inspect:

- Row counts and row width before sorting.
- Sort Method or memory grant details.
- Temporary I/O and spill warnings.
- Whether an index supports the required order.
- Whether index ordering matches filter predicates and sort direction.

Adding an index to avoid a sort can increase write cost and storage footprint. Compare read, write, and cache costs across the entire workload before adding one.

## 7. Join order and the impact of intermediate size

### 7.1. Join order changes data volume

With three or more tables, the same set of JOIN conditions can be executed in multiple orders. One order may produce small intermediate sets, while another produces huge sets before filtering.

For example, a query joins customers, orders, and order_items. If only 1% of customers belong to a target region for a report, filtering customers before joining can dramatically cut the number of orders and items processed, provided conditions and semantics allow it.

The optimizer usually selects join order automatically based on statistics and cost. Yet if statistics are missing or columns are correlated, the optimizer may misestimate and pick a poor order.

### 7.2. Prefer reducing inputs early when valid

Ways to shrink data volume can include:

- Pushing filter predicates down close to scans when semantics allow.
- Selecting only necessary columns.
- Restricting the key set on an input side before joining.
- Aggregating child tables by join key before combining with other tables.
- Using EXISTS when you only need to know whether matching rows exist.
- Removing unnecessary joins if they do not affect results.

Not every predicate can be pushed through every JOIN. With a LEFT JOIN, a condition in WHERE can discard unmatched rows and turn the result into INNER JOIN-like behavior. If you need to keep left-side rows without a partner, understand the difference between conditions in ON and WHERE.

For example:

~~~sql
-- Keep customers even if they have no PENDING orders
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PENDING';
~~~

Compared to:

~~~sql
-- WHERE condition drops rows without a matching order
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PENDING';
~~~

The two queries have different semantics. Do not move predicates just to reduce cardinality without confirming business results.

### 7.3. EXISTS and semi-joins

If you only need to know whether a row in A has at least one matching row in B, using EXISTS expresses that intent directly and avoids multiplying rows in A by the number of matching rows.

For example:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PENDING'
);
~~~

Semantically, this is a semi-join. The DBMS can transform it into a semi-join plan or an equivalent execution strategy. It only needs to verify at least one match exists, rather than returning all row pairs like INNER JOIN.

When checking for non-existence, NOT EXISTS usually expresses an anti-join clearly. Watch out for NULL differences when comparing NOT IN against NOT EXISTS.

### 7.4. Pre-aggregation and preserving semantics

Pre-aggregating before joining can cut row counts, such as totaling order_items by order_id before joining orders. However, determine whether the aggregation can be performed independently.

If the final result requires weighted averages, distinct counts, or logic depending on rows from multiple tables, improper early aggregation can alter results. Prove that the transformation preserves semantics, then compare outputs on a test dataset.

## 8. Cardinality estimation errors

### 8.1. Optimizers rely on statistics

The optimizer uses table row counts, distinct value counts, histograms, most-common-value frequencies, null fractions, and other statistics to estimate row counts after filters and JOINs.

If statistics are stale or fail to reflect actual distribution, estimated rows can diverge widely from actual rows. As a result, the optimizer may:

- Choose nested loop when the outer side is actually huge.
- Choose hash join with a build side larger than available memory.
- Pick a suboptimal join order.
- Underestimate fanout and intermediate size.
- Allocate an inappropriate memory grant.
- Pick suboptimal scans or index lookups.

### 8.2. Correlation between columns

Suppose the orders table has tenant_id and status. One large tenant has a much higher ratio of PENDING orders than other tenants. If the optimizer assumes the two columns are independent, it may misestimate how many rows satisfy both conditions.

Similarly, two tables whose join keys share similar skewed distributions can yield more matching pairs than estimates based on uniform averages.

In PostgreSQL, extended statistics can describe certain multi-column relationships within the same table, such as dependencies, ndistinct, or most-common-value combinations depending on version. These statistics do not automatically solve every correlation across two tables; consult documentation and measure actual rows.

In SQL Server, statistics and histograms inform the optimizer, though the primary histogram is built on the leading column of a statistics object. Multi-column statistics and how the cardinality estimator handles correlation have their own limits. MySQL and Oracle also have version-specific histogram and statistics mechanisms.

### 8.3. Comparing estimated rows with actual rows

When reading a plan, look for nodes with large gaps between estimates and actuals. For example:

~~~text
Hash Join
  (cost=... rows=5000 ...)
  (actual time=... rows=850000 loops=1)
~~~

If actual rows are 170 times the estimate, upstream nodes may have been chosen based on a flawed data model. Trace back downward:

- Did an input scan misestimate?
- Does a predicate have a skewed distribution?
- Is there correlation between columns?
- Does the join key have heavy duplication?
- Is a join condition or part of a composite key missing?
- Are statistics stale or based on an unrepresentative sample?

Do not look only at the root node. The first discrepancy appearing in a child node is usually the most useful place to start diagnosing.

## 9. Example of analyzing a JOIN plan

### 9.1. Query

A report finds customers in a region and joins them with orders and line items:

~~~sql
SELECT
    c.customer_id,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE c.region_id = 7
  AND o.created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY c.customer_id;
~~~

### 9.2. Hypothetical signals

A hypothetical PostgreSQL plan might show:

~~~text
HashAggregate
  (actual rows=12000 loops=1)
  -> Nested Loop
       (actual rows=1800000 loops=1)
       -> Hash Join
            (actual rows=120000 loops=1)
            -> Seq Scan on orders
                 (actual rows=120000 loops=1)
            -> Hash
                 (actual rows=9000 loops=1)
                 -> Seq Scan on customers
                      Filter: (region_id = 7)
                      (actual rows=9000 loops=1)
       -> Index Scan using idx_order_items_order on order_items
            (actual rows=15 loops=120000)
~~~

This is simulated output to illustrate how to read a plan, not output from a real system. The order_items branch is invoked 120,000 times, returning an average of 15 rows per call, generating roughly 1.8 million rows for the final join step. If index lookups and buffer accesses repeat heavily, cost can be high. This structure illustrates a Nested Loop at the order_items join step; the inner Hash Join already produced the set of orders matching customers.

### 9.3. Diagnostic questions

- Are there suitable indexes on orders(customer_id) and order_items(order_id)?
- Can the date filter narrow down orders before joining?
- Can we fetch only order_id and customer_id before joining line items?
- Does the 1.8 million intermediate row count make business sense?
- Are estimates close to actual rows?
- Does the downstream hash table or sort spill?
- Are all columns and row widths carried across joins strictly necessary?
- Does the workload have skewed tenant or customer distributions?

### 9.4. A rewrite direction

If only revenue by customer is needed, line items can be aggregated by order_id first, then joined with filtered orders:

~~~sql
WITH filtered_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
),
item_totals AS (
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price) AS order_total
    FROM order_items AS oi
    JOIN filtered_orders AS fo
        ON fo.order_id = oi.order_id
    GROUP BY oi.order_id
)
SELECT
    fo.customer_id,
    SUM(it.order_total) AS revenue
FROM filtered_orders AS fo
JOIN item_totals AS it
    ON it.order_id = fo.order_id
JOIN customers AS c
    ON c.customer_id = fo.customer_id
WHERE c.region_id = 7
GROUP BY fo.customer_id;
~~~

This is an option to test, not a guarantee of faster execution. The optimizer may transform the CTEs or pick a different join order. If filtering customers first dramatically narrows orders, another option is building the qualifying customer set before joining. Compare actual plans, intermediate rows, loops, buffers, temp I/O, and business results before deciding.

## 10. Process for diagnosing sizes and loops

When a query with multiple JOINs is slow, you can follow this sequence:

1. **Define the expected output:** what is the row count and grain of the final result? Does each row represent a customer, an order, or a line item?
2. **Measure input cardinalities:** row counts after each filter predicate before JOINs.
3. **Verify key uniqueness:** on which side is the join key unique? Are any composite key components missing?
4. **Read estimated and actual rows:** find the first node with a major discrepancy.
5. **Read loops:** check how many times an inner branch or subquery is called.
6. **Measure fanout:** average and maximum rows produced per key.
7. **Read the JOIN algorithm:** nested loop, hash join, or merge join; inspect build/probe, sorts, and lookups.
8. **Evaluate intermediate width:** are large or unneeded columns being carried along?
9. **Check spills and I/O:** memory grants, hash batches, sort methods, temp reads/writes, buffers.
10. **Test changes:** early filtering, suitable indexes, EXISTS, pre-aggregation, or join order when semantics permit.
11. **Re-measure under equivalent load:** keep data, parameters, cache state, and concurrency consistent.
12. **Confirm correctness:** compare results, paying special attention to duplicates, NULLs, and OUTER JOINs.

### 10.1. Measuring fanout distribution with SQL

A statistical query can help detect join keys with many rows on the child side:

~~~sql
SELECT
    order_id,
    COUNT(*) AS child_rows
FROM order_items
GROUP BY order_id
ORDER BY child_rows DESC
LIMIT 20;
~~~

To view the overall distribution:

~~~sql
WITH fanout AS (
    SELECT order_id, COUNT(*) AS child_rows
    FROM order_items
    GROUP BY order_id
)
SELECT
    COUNT(*) AS parent_keys,
    AVG(child_rows) AS avg_children,
    MAX(child_rows) AS max_children
FROM fanout;
~~~

Averages can hide a few hot keys with thousands of child rows. Check percentiles or histograms if needed, and select a data window representative of the workload.

### 10.2. Checking for missing key components

Suppose the orders table has a unique key on (tenant_id, order_id), and order_items also stores both columns. Joining solely on order_id can cross-match rows across tenants if order_id is not globally unique.

A data check:

~~~sql
SELECT order_id, COUNT(DISTINCT tenant_id) AS tenant_count
FROM orders
GROUP BY order_id
HAVING COUNT(DISTINCT tenant_id) > 1;
~~~

If the query returns rows, order_id alone is insufficient as a global identifier. The JOIN must include both tenant_id and order_id to guarantee correctness and prevent unintended fanout.

## 11. Common mistakes

**Looking only at base table row counts.**  
Post-filter sizes and output cardinality are what determine JOIN workload.

**Assuming joining two small tables always produces a small result.**  
Duplicate keys on both sides can create a many-to-many join and multiply pair counts.

**Ignoring inner node loops.**  
A cheap index lookup called hundreds of thousands of times can still become the bottleneck.

**Assuming nested loop is always bad.**  
Nested loop fits well when the outer side is small and inner lookups are efficient. Conclude only after inspecting actual rows, loops, and I/O.

**Assuming hash join always needs more memory.**  
Hash spills can stem from bad estimates, oversized inputs, or wide rows. Reducing input size and fixing statistics can be more effective.

**Joining multiple child tables before aggregating.**  
Chained one-to-many joins can duplicate rows and inflate aggregations. Identify the grain and pre-aggregate when appropriate.

**Using DISTINCT to mask duplicated results.**  
DISTINCT can trigger large sorts/hashes and hide join condition bugs. Fix the join keys or data model first.

**Pushing predicates across an OUTER JOIN without checking semantics.**  
Moving conditions between ON and WHERE can change which rows are preserved.

**Trusting estimated rows without checking actual rows.**  
Cardinality discrepancies can lead the optimizer to pick inappropriate algorithms and join orders.

**Measuring only query duration without checking results and load.**  
A faster plan that returns the wrong row count or worsens writes, I/O, and p99 for other workloads is not a valid optimization.

## 12. Review template for JOIN analysis

| Item | What to record |
|---|---|
| Query objective | Grain of each result row and business requirement |
| Both join sides | Pre/post-filter row counts, size, and row width |
| Join key | Join columns, uniqueness, NULLs, and composite key components |
| Fanout | Average, maximum, and distribution of matching rows |
| Cardinality | Estimated rows vs. actual rows at each node |
| Loops | Execution count of inner nodes/subqueries |
| Algorithm | Nested loop, hash join, or merge join |
| Memory | Hash table, sort, memory grant/work memory |
| Temporary data | Spill, batches, temp reads/writes |
| I/O | Buffer/logical reads, physical I/O, and latency |
| Change | Filter, index, EXISTS, pre-aggregation, or join order |
| Verification | Latency, throughput, errors, row counts, and result correctness |

A well-grounded observation might read:

"After filtering, the orders side has 80,000 rows remaining. The inner lookup into order_items executes 80,000 times, averaging 12 rows per call and producing roughly 960,000 intermediate rows. The child_rows distribution shows a few unusually large orders. We need to verify whether the report requires full line-item detail or can pre-aggregate by order_id before joining; then compare loops, temp I/O, and total results."

This note clearly states numbers, hypotheses, and verification steps. It lets reviewers evaluate the root cause without relying solely on the JOIN algorithm's name.

## 13. Conclusion

JOIN performance depends on post-filter input sizes, actual matching row counts, per-key fanout, how many times inner branches are invoked, and how much intermediate data passes to downstream steps. Nested loop can be very fast with a small outer side and good index lookups, yet expensive when loops grow large. Hash join handles large sets efficiently when the build side fits in memory, but can spill if cardinality or row width exceeds expectations. Merge join leverages data ordering, yet remains affected by sorting and duplicate-key groups.

When tuning, define the result grain, verify full join keys, measure actual rows and loops, locate the first node with a cardinality discrepancy, and shrink intermediate data via filtering, projection, EXISTS, or pre-aggregation when semantics allow. Always check the impact of OUTER JOINs, NULLs, and duplicates to preserve results.

An optimization is only validated when execution plans and load metrics show reduced work, improved latency or throughput, stable memory and I/O, and accurate business results.

## Self-check questions

1. How do input cardinality and output cardinality of a JOIN differ?
2. Why can duplicate keys on both sides create a many-to-many join and grow output by the product of counts?
3. An inner index scan has actual rows = 4 and loops = 50,000. Approximately how many total rows does this node produce?
4. When is nested loop better suited than hash join?
5. What do hash join's build side and probe side do? Why does the build side's row width matter?
6. Does merge join eliminate fanout caused by duplicate keys? Explain.
7. Why can joining both order_items and payment_events on order_id inflate SUM of revenue?
8. How does EXISTS differ from INNER JOIN when you only need to check whether matching rows exist?
9. Why can moving a predicate from ON to WHERE in a LEFT JOIN change the result?
10. Describe how to trace the root cause when a Hash Join's estimated rows are hundreds of times lower than actual rows.

When reading a JOIN plan, always ask: how many rows does each side feed in, how many rows can one row match, which branch executes repeatedly, and how large is the intermediate data? These four questions form the foundation for choosing access paths and improving queries based on evidence.
