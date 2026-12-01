# Existence Checks and Counting Queries Aligned with Business Needs

In applications, many data questions sound similar yet require the database to do very different work. "Does this customer have any orders?" only needs to know whether at least one matching row exists. "How many orders does this customer have?" requires computing an exact count. "How many customers have ever placed an order?" requires counting distinct customers, not orders. Using the same query pattern for all these questions can generate unnecessary work or return wrong results.

Within the **Query Patterns** chapter, this lesson focuses on writing existence checks and counting queries that match business needs. This is part of the performance optimization methodology in the **DATABASE_PERFORMANCE** module: choosing appropriate SQL patterns, leveraging indexes, reading execution plans, understanding statistics, and verifying results under real load. The goal is for the DBMS to process only the data required for the question the application actually asks.

The key principle is distinguishing three needs: confirming whether matching records exist or not, counting rows, and counting distinct entities. EXISTS, NOT EXISTS, COUNT(*), and COUNT(DISTINCT ...) have different semantics and costs. Choose the right operation first, then optimize the access path and measure effectiveness.

## Learning Objectives

After this lesson, you can:

- Distinguish existence-check queries from exact counting queries.
- Use EXISTS and NOT EXISTS to express questions about the presence or absence of related records.
- Choose COUNT(*), COUNT(column), and COUNT(DISTINCT column) according to exact semantics.
- Avoid row multiplication when joining solely to check existence.
- Understand the impact of NULLs, duplicate rows, correlation predicates, and outer joins.
- Design indexes supporting existence checks and counts under real predicates.
- Read execution plans to identify semi-joins, anti-joins, aggregates, scans, and index accesses.
- Evaluate trade-offs between exact counts, estimated figures, and maintained summary data.
- Verify correctness and performance across representative data, parameters, and concurrency levels.

## 1. Defining the Business Question Precisely

Before writing SQL, state the need as a clear question. The following questions are not equivalent:

| Business need | Required result | Typically suitable operation |
|---|---|---|
| Does the customer have any orders? | Boolean or yes/no | EXISTS |
| Has the customer never placed an order? | Boolean or customer list | NOT EXISTS |
| How many orders does the customer have? | Exact integer | COUNT(*) |
| How many distinct emails exist? | Number of distinct values | COUNT(DISTINCT email) |
| How many orders does each customer have? | One count per customer | GROUP BY and COUNT |
| Are there at least 3 PAID orders? | Threshold boolean | Conditional COUNT, or EXISTS/appropriate limit logic |
| Does the list page have a next record? | Boolean | EXISTS or query fetching at most one row |
| How many orders were placed in the month? | Exact count for range | COUNT(*) with time predicate |

If only a yes or no answer is needed, counting all matching rows is redundant work. If the business requires an exact count for billing, quotas, or reporting, EXISTS does not provide enough information. If distinct entities must be counted, COUNT(*) over a one-to-many join can count the wrong entity.

Clarify further:

- Are we counting rows of a table or business entities?
- Should cancelled, soft-deleted, or expired records be included?
- Is NULL treated as a value or ignored?
- Should duplicates be counted?
- Must the result be exact at query time, or are approximate figures acceptable?
- How are the time range and timezone defined?
- Is a consistent snapshot required, or can data change during processing?

These questions directly affect the SQL query, indexes, and testing strategy.

## 2. Checking Existence with EXISTS

### 2.1. Basic Syntax

EXISTS checks whether a subquery returns at least one row. The column values selected inside the subquery do not matter; what matters is whether any row satisfies the condition.

For example, checking whether a customer has orders:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

For each customer, the DBMS checks whether at least one order matches customer_id. Once one matching row is found, logically there is no need to continue counting the remaining rows for the EXISTS predicate.

SELECT 1 is a common convention because it signals that only existence is checked. SELECT * or SELECT o.order_id does not cause EXISTS to return extra columns; EXISTS semantics do not depend on the subquery's select list.

### 2.2. Why Is EXISTS Often Better Suited Than COUNT When Only Yes/No Is Needed?

Another way to write this is:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE (
    SELECT COUNT(*)
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
) > 0;
~~~

This asks to compute the matching row count before comparing against 0. EXISTS directly expresses that only knowing whether at least one row exists is required. The optimizer can transform EXISTS into a semi-join or use an access path that stops after finding one matching result.

However, do not claim EXISTS is always faster than COUNT in every situation. The optimizer may transform both forms; tables may be small; indexes, caching, statistics, and execution strategies can make the difference negligible. The clearest benefit of EXISTS is expressing exact intent and letting the DBMS leverage existence-checking strategies.

### 2.3. EXISTS and Semi-Join

A semi-join returns a row from the checked side if at least one matching row exists on the other side. It does not multiply outer rows by the number of matching inner rows.

Example:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

If a customer has 50 PAID orders, the customer still appears only once. This is an important difference compared to a regular JOIN.

The DBMS may show a semi-join as a dedicated operator, nested loop semi join, hash semi join, or an equivalent plan form. Names depend on the product. When reading the plan, inspect output row counts and whether the DBMS must process all matching rows or can stop after the first match.

### 2.4. EXISTS Can Be Correlated with the Outer Query

A subquery referencing columns of the outer query is called a correlated subquery:

~~~sql
SELECT p.product_id, p.product_name
FROM products AS p
WHERE EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.product_id = p.product_id
);
~~~

Expressively, the subquery predicate depends on each product. Yet that does not mean the DBMS must execute the subquery as an independent query for each row. The optimizer can decorrelate and transform it into a semi-join or equivalent plan.

If the actual plan shows a repeated inner lookup, inspect outer row count, the index on order_items(product_id), actual loops, and buffer reads. With a small product set and a good index, a nested loop semi-join can be very efficient. With large datasets, a hash semi-join or another strategy may be better suited.

## 3. Checking Non-Existence with NOT EXISTS

### 3.1. Basic Syntax

NOT EXISTS checks that the subquery returns zero rows satisfying the condition. For example, finding customers who have never placed an order:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

The DBMS must verify that no matching rows exist. As soon as one row is found, the NOT EXISTS condition is already false for that customer. For customers with no matching rows, the DBMS must verify the entire relevant range per the chosen access path.

### 3.2. Anti-Join

NOT EXISTS is typically optimized into an anti-join: retaining rows from the outer side when no matching row exists on the inner side.

An anti-join can be executed via nested loop, hash, or merge depending on the DBMS and data. An index on the inner lookup key typically helps a nested loop anti-join verify absence quickly. With two large datasets, hash anti-join or merge anti-join may be more suitable.

### 3.3. NOT EXISTS and NOT IN Are Not Always Equivalent

Be especially careful with NULLs. Example:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
~~~

If the subquery returns at least one NULL, NOT IN can evaluate to UNKNOWN for non-matching values. WHERE retains only TRUE results, so customers without orders can unexpectedly be filtered out.

NOT EXISTS with a correlation condition:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

is not affected in the same way by an unrelated NULL on the orders side. Comparing o.customer_id = c.customer_id against NULL does not return TRUE, so that row does not produce a match.

If both columns are guaranteed NOT NULL, NOT IN and NOT EXISTS can yield the same results in some simple structures. Still, do not rewrite mechanically. Verify nullable constraints, semantics, and real data.

### 3.4. LEFT JOIN ... IS NULL

Another way to write an anti-join is:

~~~sql
SELECT c.customer_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
~~~

This can be equivalent to NOT EXISTS if order_id is a non-NULL column of an actually existing orders row, such as a primary key. If checking a nullable column like o.note IS NULL, the query can mistake an orders row with NULL note for the absence of a matching row.

Therefore, when using LEFT JOIN ... IS NULL, verify that the column used as the match indicator cannot be NULL when a row exists. NOT EXISTS usually expresses intent more clearly.

## 4. Counting Rows with COUNT

### 4.1. COUNT(*)

COUNT(*) counts the number of rows in the result set after applying FROM, JOIN, and WHERE. It does not exclude a row just because a column has a NULL value.

~~~sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

If you need the count of PAID orders for a customer, COUNT(*) is usually the right operation. The DBMS must determine how many rows satisfy the predicate. With an appropriate index, it may read index entries rather than full row payloads; capability and execution depend on the engine, visibility, predicates, and plan.

### 4.2. COUNT(column)

COUNT(column) counts only rows where the column expression is non-NULL:

~~~sql
SELECT COUNT(delivered_at) AS delivered_count,
       COUNT(*) AS all_order_count
FROM orders
WHERE customer_id = 42;
~~~

If delivered_at is NULL for undelivered orders, COUNT(delivered_at) counts orders with a delivery timestamp; COUNT(*) counts all orders for the customer. The two results have different meanings.

Do not replace COUNT(column) with COUNT(*) if the column can be NULL and the business wants to ignore NULLs. Conversely, if you want to count rows, COUNT(*) expresses intent clearly and avoids depending on a column's nullability.

### 4.3. COUNT(1) and COUNT(*)

COUNT(1) is commonly seen in older codebases. With the constant expression 1, it generally returns the same result as COUNT(*) because the expression is non-NULL on every row. Modern DBMS optimizers typically treat both equivalently or at similar cost.

COUNT(*) is usually clearer when the goal is counting rows. Do not expect COUNT(1) to be noticeably faster unless proven by benchmarks on your specific DBMS.

### 4.4. Counting by Group

To count orders per customer:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id;
~~~

If only customers with at least 3 orders are needed:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 3;
~~~

HAVING filters groups after aggregation. If a filter condition can apply to individual rows before grouping, place it in WHERE to reduce input. Do not move HAVING COUNT(*) >= 3 into WHERE; the two predicates do not mean the same thing.

### 4.5. COUNT in a Correlated Subquery

Example:

~~~sql
SELECT c.customer_id,
       (
           SELECT COUNT(*)
           FROM orders AS o
           WHERE o.customer_id = c.customer_id
       ) AS order_count
FROM customers AS c;
~~~

This query requests the order count for each customer. If customers has millions of rows and each subquery executes a separate lookup, cost can be high. The optimizer may decorrelate, so inspect the plan.

A pre-aggregate then join form:

~~~sql
SELECT c.customer_id,
       COALESCE(x.order_count, 0) AS order_count
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    GROUP BY customer_id
) AS x
  ON x.customer_id = c.customer_id;
~~~

This form can fit well when counts are needed for most customers and orders can be aggregated once. If fetching only 10 customers, a correlated count with a good index can be much cheaper than grouping all orders. The decision depends on query scope, indexes, row counts, and the actual plan.

## 5. Counting Distinct Entities with COUNT(DISTINCT)

### 5.1. When Is DISTINCT Needed?

Suppose each order has multiple line items. You want to count how many distinct products were ordered in a time range:

~~~sql
SELECT COUNT(DISTINCT product_id) AS unique_products
FROM order_items
WHERE created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at < TIMESTAMP '2026-12-01 00:00:00';
~~~

COUNT(*) would count line items; COUNT(DISTINCT product_id) counts distinct product_id values, where NULL semantics of COUNT(DISTINCT expression) typically ignore NULLs. Verify this rule per your DBMS and expression used.

### 5.2. COUNT(DISTINCT) Can Be Expensive

To eliminate duplicates, the DBMS may use sorting, hash aggregation, or another algorithm. If input rows are numerous or distinct values are high, intermediate structures can consume significant memory and spill to storage.

When a COUNT(DISTINCT) query is slow, inspect:

- Post-filter input row count.
- Estimated and actual distinct values.
- Hash aggregate or sort operations.
- Memory grant and temp I/O.
- Whether filtering can happen earlier.
- Whether an index supports filter conditions and key order.
- Whether a summary table or maintained deduplicated dataset can be used.

Do not remove DISTINCT just for speed if the business genuinely needs to count unique entities.

### 5.3. DISTINCT After JOIN Can Mask Fan-Out

Example:

~~~sql
SELECT COUNT(DISTINCT c.customer_id)
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

This query counts customers who have orders. It can be written directly with EXISTS:

~~~sql
SELECT COUNT(*)
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

The EXISTS form avoids creating repeated customer rows per order only to deduplicate them afterward. The optimizer may already transform JOIN DISTINCT into a semi-join, yet writing EXISTS expresses the exact need. Measure both actual plans and results.

## 6. Avoiding Row Multiplication When Joining Only to Check Existence

A common mistake is using JOIN when you only need to know whether related records exist:

~~~sql
SELECT c.customer_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

If a customer has 10 PAID orders, customer_id can appear 10 times. If the UI only wants a customer list, this result is both wrong in row count and adds extra data transfer or deduplication work.

You can use:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

Or JOIN DISTINCT:

~~~sql
SELECT DISTINCT c.customer_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

EXISTS usually expresses the goal more accurately. DISTINCT may require sorting or hashing to remove duplicates. However, if the query needs columns from orders or wants to return every customer-order relationship, JOIN remains the right operation. Do not convert JOIN to EXISTS if all row pairs are needed.

### 6.1. Counting Relationships or Counting Entities?

Suppose a customer has 3 orders, each with 4 line items. When joining customers, orders, and order_items:

- COUNT(*) may count 12 line items.
- COUNT(o.order_id) may count 12 occurrences of orders after the join.
- COUNT(DISTINCT o.order_id) counts 3 orders.
- COUNT(DISTINCT c.customer_id) counts 1 customer.

Identify the business unit being counted before choosing the expression.

## 7. Combining Conditions and Threshold Counting

Some business requirements only need to know whether a count meets a threshold—for example, customers with at least 3 PAID orders.

Exact count then comparison form:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE (
    SELECT COUNT(*)
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
) >= 3;
~~~

If only checking whether a threshold is reached, a row-limited subquery can be used in some DBMSs:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
    OFFSET 2 ROWS
);
~~~

OFFSET syntax inside a subquery is not supported uniformly across all DBMSs, and the optimizer does not necessarily execute it with the desired early termination. Another common form counts inside a derived table with LIMIT or TOP to cap the maximum rows needed for confirmation:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE (
    SELECT COUNT(*)
    FROM (
        SELECT 1
        FROM orders AS o
        WHERE o.customer_id = c.customer_id
          AND o.status = 'PAID'
        LIMIT 3
    ) AS first_matches
) = 3;
~~~

This syntax illustrates DBMSs supporting LIMIT inside derived tables; SQL Server uses TOP or equivalent syntax. This form counts at most 3 rows and only needs to confirm 3 rows exist. However, correlated derived tables and decorrelation capabilities vary by optimizer. Check syntax and the plan on your DBMS.

If the business needs the exact number for display, use full COUNT. If only a threshold condition is needed, design a bounded check and measure whether the DBMS stops early. Do not complicate SQL if the optimizer already optimizes the COUNT form well.

## 8. Designing Indexes for EXISTS and NOT EXISTS

### 8.1. Indexes on Correlation Keys

For:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

An index on orders(customer_id) can help quickly find at least one order per customer. For NOT EXISTS, the index also helps verify quickly that no matching rows exist.

If the orders table is large and the query also filters on status:

~~~sql
WHERE o.customer_id = c.customer_id
  AND o.status = 'PAID'
~~~

consider a composite index:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

Column order should reflect real queries. If many queries filter customer_id and status by equality, both columns participate in the equality prefix. If some queries filter only on status, an index starting with customer_id does not necessarily help those queries well.

### 8.2. Indexes for Range Counts

Example:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at < TIMESTAMP '2026-12-01 00:00:00';
~~~

A composite index on (customer_id, created_at) can use equality on customer_id and then range-scan created_at. If queries also filter status by equality, you can test (customer_id, status, created_at) depending on the workload and other query orderings.

Range columns typically follow equality columns in a composite B-tree to create a contiguous key range. This is a starting point, not a rigid rule for every optimizer or query.

### 8.3. Indexes Can Help Counting Without Guaranteeing Minimal Reads

COUNT(*) still must determine the exact number of rows matching the predicate. An index can reduce the amount of data read, yet if the predicate selects 80% of the table, a scan can be cheaper. Index-only access can reduce table accesses, yet visibility checks, MVCC, cache state, and the DBMS may still require reading additional data.

Do not expect COUNT(*) to always be O(1). In many transactional DBMSs, exact row counts change continuously and must be computed against the current snapshot; the system cannot always rely on a stored total count while guaranteeing accuracy.

### 8.4. Partial or Filtered Indexes

If queries always check a small subset, a partial/filtered index can be helpful in DBMSs that support it:

~~~sql
-- PostgreSQL example.
CREATE INDEX idx_orders_paid_customer
ON orders (customer_id)
WHERE status = 'PAID';
~~~

This index contains only PAID orders. It can reduce index size and support EXISTS or COUNT for matching predicates. However, rows transitioning into or out of PAID require updating the index. You must also ensure the optimizer can prove the query predicate matches the index predicate.

## 9. Reading Execution Plans for Existence Checks and Counts

### 9.1. Common Operators

Node names vary by DBMS, but you may encounter forms such as:

| Plan shape | Meaning to inspect |
|---|---|
| Semi Join | Retains outer row if at least one matching row exists |
| Anti Join | Retains outer row if no matching row exists |
| Nested Loop | Repeats lookup for each outer row |
| Hash Join / Hash Semi Join | Builds a hash table then probes for matches |
| Index Seek/Scan | Seeks or scans a key range in an index |
| Aggregate / Hash Aggregate | Computes COUNT or groups data |
| Sort / Unique | Sorts or eliminates duplicate rows |
| Filter | Filters after data has been read or joined |

### 9.2. For EXISTS

Check:

- Did the DBMS pick a semi-join or equivalent access path?
- Is there an index on the correlation column?
- What are the outer row count and loops count?
- Does the inner lookup stop after a match or process many rows?
- Do buffer reads and actual rows match expectations?
- Are status or time predicates applied close to the scan?

If the outer input is very large, a nested loop semi-join can generate many lookups. A hash semi-join may be better if both sets are large. Results depend on cardinality and cache.

### 9.3. For NOT EXISTS

Check the anti-join, inner-side index, and distribution of non-matching rows. Cases with no match may have to scan the entire relevant key range. An appropriate index helps confirm absence without a full table scan.

### 9.4. For COUNT

Check:

- How many input rows does the aggregate process?
- Is it scanning a table or an index?
- Is there index-only access or covering access?
- Is there sorting/hashing for DISTINCT?
- Are there spills or temp I/O?
- Is there a large discrepancy between estimated and actual rows?
- Are predicates pushed down and is partition pruning occurring?

A COUNT returning one row can still read millions of rows. Output size does not represent work performed.

### 9.5. PostgreSQL Example

You can use:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

For COUNT:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
~~~

Observe actual rows, loops, buffers, scan type, aggregate nodes, and time. EXPLAIN ANALYZE executes the query and generates real load; run it only in an appropriate environment. For write statements, it can modify data.

### 9.6. MySQL Example

MySQL 8.0.18 and later supports EXPLAIN ANALYZE for SELECT queries:

~~~sql
EXPLAIN ANALYZE
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
~~~

The iterator tree shows row counts, timings, and loops. Also use JSON or traditional EXPLAIN to check keys and access types. Syntax and metrics depend on version.

## 10. Exact Counts, Estimates, and Maintained Figures

### 10.1. When Is Exact COUNT Needed?

Exact COUNT is appropriate when the result directly impacts business logic, for example:

- Inventory quantities or orders requiring reconciliation.
- Remaining quota usages.
- Number of records to process in a transaction or batch.
- Financial reports or audits requiring precision.
- Business rules where an off-by-one discrepancy matters.

If tables are large and COUNT queries run frequently, the cost of computing exact counts can be substantial. Determine whether recounting everything on every request is truly necessary.

### 10.2. Row Estimates

Some DBMSs store row count statistics or estimated cardinalities. This can be a fast option for dashboards or admin tools when margin of error is acceptable. However, estimates may be stale, sampled, or not reflect the current snapshot.

Never use row estimates for business decisions requiring accuracy. Clearly label them as estimates and note the statistics timestamp.

### 10.3. Counters or Summary Tables

If the application needs counts frequently, you can maintain counters or summary tables instead of running COUNT over detailed data every time.

For example, a customer_order_summary table storing customer_id and order_count. When orders are added or deleted, the application or a synchronization mechanism updates the corresponding counter.

Benefits:

- Fast count reads, typically point lookups.
- Reduces repeated scans and aggregations.
- Can support high-read-frequency dashboards.

Costs and risks:

- Every change to source data must update the summary accurately.
- Counter updates can create hot rows and lock contention.
- Retries, rollbacks, duplicate events, or asynchronous processing can drift counts.
- Requires periodic reconciliation comparing summaries against source data.
- Transaction boundaries and update ordering must be designed carefully.

Do not maintain counters if read savings do not outweigh write and synchronization complexity.

### 10.4. Materialized Views and Scheduled Aggregations

Some DBMSs support materialized views or aggregate tables refreshed on a schedule. This is a good option for reports that tolerate a certain data freshness lag.

Define:

- Acceptable refresh lag.
- Full vs. incremental refresh.
- Refresh cost and workload impact.
- Handling of inserts, updates, and deletes.
- Consistency rules when users read during refresh.

If counts must reflect the latest committed transaction, scheduled aggregate refreshes may not suffice.

## 11. Existence Checks Do Not Replace Data Constraints

A common design mistake is checking first and then writing:

~~~sql
SELECT 1
FROM users
WHERE email = 'user@example.test';

-- If not present, the application executes INSERT.
~~~

Two concurrent transactions can both check, both see no row, and then both INSERT. This is a race condition. An EXISTS or COUNT query does not guarantee uniqueness between check time and write time.

If the business requires unique emails, use a UNIQUE constraint or unique index as the final safeguard:

~~~sql
ALTER TABLE users
ADD CONSTRAINT uq_users_email UNIQUE (email);
~~~

The application can perform INSERT and handle unique constraint violation errors, or use DBMS-appropriate upsert syntax. A pre-write EXISTS check can help display early feedback, yet it never replaces the constraint.

Similarly, if business rules require staying within a quota or not overselling stock, merely reading COUNT before deciding to write can race under concurrent transactions. Use locks, conditional updates, appropriate isolation, or concurrency control mechanisms supported by the DBMS.

## 12. Consistency of COUNT Under Concurrent Load

COUNT runs against a snapshot determined by the DBMS's isolation level and MVCC/locking mechanism. While the query runs, other transactions may insert or delete rows. The result reflects the dataset visible to the current transaction, not necessarily the row total at the moment the client receives the response.

Understand that:

- READ COMMITTED may provide a fresh snapshot per statement in some DBMSs.
- REPEATABLE READ or SNAPSHOT may hold a consistent snapshot longer.
- SERIALIZABLE may increase waiting or retries to enforce stronger guarantees.
- Different DBMSs have different isolation semantics and phantom handling.

If the application runs COUNT and then SELECTs a data page in two separate statements, the count and the page rows may reflect two different snapshots depending on isolation. If consistency is required, use an appropriate transaction/isolation level and accept the associated cost.

Never use COUNT as a logical lock to prevent two transactions from operating on the same resource without proper concurrency control.

## 13. Optimizing Query Patterns for UI Needs

### 13.1. Only Needing to Know Whether a Next Page Exists

A paginated UI may only need to know whether more data exists beyond the current page. There is no need to COUNT the entire table. You can query for at most one row past the last key:

~~~sql
SELECT 1
FROM orders
WHERE customer_id = 42
  AND order_id > 830154
LIMIT 1;
~~~

LIMIT syntax is common in PostgreSQL and MySQL; SQL Server uses TOP or FETCH correspondingly. With an appropriate index on customer_id and order_id, the DBMS can stop after finding one row.

Another approach is fetching page_size + 1 rows. If more than page_size rows arrive, the application knows a next page exists without needing a total COUNT. This fits keyset pagination well.

### 13.2. Displaying Total Result Count

If the UI genuinely requires total result counts, exact COUNT may need to read all matching rows. Decide whether to display:

- Exact total.
- Approximate count.
- A label such as "over 1,000 results".
- Only next-page availability.

Choosing the right product experience can substantially reduce database load without losing essential user information.

### 13.3. Avoiding N+1 Existence/Count Queries

If a list has 100 customers and the application runs an extra EXISTS or COUNT query for each customer, it creates 100 round-trips. You can use a single aggregate query for the whole batch:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id IN (101, 102, 103, 104)
GROUP BY customer_id;
~~~

The application maps results back onto the customer list; customers absent from the result can be assigned 0. For large key sets, use temporary tables, table-valued parameters, array binding, or DBMS-appropriate mechanisms instead of building a huge IN list.

If only a "has orders" flag is needed, use SELECT DISTINCT customer_id from the qualifying orders set or a semi-join. Inspect input set size and plans to pick the best form.

## 14. Measurement and Verification Workflow

### Step 1: State Business Requirements Clearly

Specify whether you need yes/no, row count, distinct value count, per-group counts, or threshold counts. Document NULL, duplicate, time range, and consistency requirements.

### Step 2: Record Baseline

Collect SQL, query fingerprint, execution frequency, latency, p95/p99, rows read, buffer reads, CPU, I/O, and execution plan. For correlated queries, record outer row count and loops.

### Step 3: Choose the Right SQL Pattern

- EXISTS to check whether at least one row exists.
- NOT EXISTS to check that no matching row exists.
- COUNT(*) for row count.
- COUNT(column) for count of rows where the expression is non-NULL.
- COUNT(DISTINCT ...) for distinct value count.
- GROUP BY for per-group counts.
- Semi-join to avoid multiplying rows when only checking matches.

### Step 4: Verify Semantics

Create test data covering:

- Zero matching rows.
- One matching row.
- Multiple matching rows.
- NULL join keys if permitted.
- NULL and non-NULL counted columns.
- Duplicate keys.
- Soft-deleted or inactive records.
- Time boundary values.

Compare both results and row multiplicities, not merely deduplicated value sets.

### Step 5: Inspect Indexes and Execution Plans

Check indexes on correlation columns, filter predicates, and time ranges. Read semi-joins/anti-joins, aggregates, scans, actual rows, loops, sorts/hashes, and buffer reads. Compare estimated rows with actual rows.

### Step 6: Benchmark on Representative Parameters

Use small/large customers, common/rare statuses, short/long time ranges, and near-production concurrency. Measure p50/p95/p99, throughput, and resources.

### Step 7: Evaluate Whole-Workload Impact

An index added to speed up EXISTS or COUNT also increases write costs. Check INSERT/UPDATE/DELETE latency, log bytes, cache pressure, lock waits, and other queries on the same table.

### Step 8: Monitor and Adjust

After deployment, monitor query digests and counters over a sufficient window. If counts are cached or maintained in summary tables, verify consistency and reconciliation mechanisms.

## 15. End-to-End Example: Order Management

Suppose a system needs to support four features:

1. Show whether a customer has ever made a purchase.
2. Show the exact count of PAID orders for a customer.
3. Find customers with no orders in 90 days.
4. Show the count of unique customers who purchased during the month.

Queries could be:

~~~sql
-- 1. Is there at least one order?
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE customer_id = 42
);

-- 2. Exact count of PAID orders.
SELECT COUNT(*)
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';

-- 3. Customers with no orders in 90 days.
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.created_at >= CURRENT_TIMESTAMP - INTERVAL '90 days'
      AND o.created_at < CURRENT_TIMESTAMP
);

-- 4. Count distinct customers who purchased in the month.
SELECT COUNT(DISTINCT customer_id)
FROM orders
WHERE created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at < TIMESTAMP '2026-12-01 00:00:00'
  AND status = 'PAID';
~~~

INTERVAL syntax and time expressions may differ across DBMSs; the examples above use PostgreSQL-style syntax. For MySQL or SQL Server, use appropriate interval functions and syntax. When using CURRENT_TIMESTAMP, verify timezone and evaluation timing so runs have consistent semantics.

The SELECT EXISTS expression in the first example fits PostgreSQL and MySQL. In SQL Server, express a boolean value via CASE WHEN EXISTS (...) THEN 1 ELSE 0 END, or use EXISTS directly in a WHERE clause.

Candidate indexes to evaluate:

- orders(customer_id) for per-customer existence checks.
- orders(customer_id, status) or orders(customer_id, status, created_at) for counting PAID orders and checking time ranges.
- An index on created_at/status/customer_id may serve system-wide monthly reports, though column order must follow the actual workload.

Do not create all three indexes immediately. Review existing indexes, query frequencies, selectivity, table size, and write cost. For the monthly unique customer count query, many rows may still need to be read; an index will not necessarily eliminate DISTINCT overhead.

## 16. Common Mistakes

**Using COUNT(*) > 0 to check existence.** This asks for more expression and potentially more work than necessary. EXISTS expresses intent directly.

**Using JOIN to check whether related records exist.** JOIN can multiply rows when multiple matching records exist. Use EXISTS if you only need to confirm at least one row exists.

**Replacing COUNT(*) with COUNT(column).** If the column contains NULLs, the result changes.

**Using COUNT(*) instead of COUNT(DISTINCT entity_id).** A one-to-many JOIN can inflate the count by child row counts.

**Rewriting NOT IN to NOT EXISTS without checking NULLs.** Semantics can differ, especially when the subquery returns NULLs.

**Assuming EXISTS always stops immediately after one row in every plan.** The optimizer may transform the query and access path; inspect the actual plan.

**Computing exact counts for every UI request.** Many screens only need to know whether a next page exists or an approximate count.

**Using COUNT to enforce uniqueness or quotas under concurrency.** Checking then writing can hit race conditions; proper constraints or transactional mechanisms are needed.

**Adding an index for every COUNT.** COUNT may need to read most of the data; an index is not always cheaper than a scan.

**Not measuring index impact on writes.** Indexes supporting existence/counts still must be maintained as data changes.

## 17. Checklist for Choosing and Optimizing Existence/Count Queries

- [ ] Determined whether a boolean, row count, distinct value count, or per-group count is needed?
- [ ] Identified the exact entity to count?
- [ ] Checked NULL and duplicate semantics?
- [ ] Used EXISTS/NOT EXISTS when only checking presence or absence?
- [ ] Avoided row-multiplying JOINs when only existence is needed?
- [ ] Chosen COUNT(*), COUNT(column), or COUNT(DISTINCT ...) for the right purpose?
- [ ] Checked NOT IN and whether the subquery can return NULL?
- [ ] Reviewed indexes on correlation columns and filter predicates?
- [ ] Read actual plans, loops, aggregates, sorts/hashes, and buffer reads?
- [ ] Measured with common, rare, and skewed data parameters?
- [ ] Evaluated whether exact COUNT is truly required for the UI/business?
- [ ] If using counters or summary tables, ensured synchronization and reconciliation mechanisms exist?
- [ ] Considered race conditions and constraints for uniqueness/quota rules?
- [ ] Benchmarked mixed read/write workloads and concurrency?

## Conclusion

Existence-check queries and counting queries serve different needs. EXISTS and NOT EXISTS fit when you only need to know whether related rows exist or not; COUNT(*) counts rows; COUNT(column) ignores NULLs; COUNT(DISTINCT ...) counts distinct values. Regular JOINs can multiply rows, so avoid using them merely to check existence when a semi-join expresses the requirement more accurately.

Performance depends on correlation conditions, indexes, selectivity, cardinality, duplicates, NULLs, caching, and execution plans. Exact COUNT may need to read the entire matching row set; estimates or summary tables are only appropriate when the business tolerates error margins or update lag. Identify the exact unit to check/count, preserve semantics, read actual plans, and measure on representative workloads. For rules that must hold under concurrency, use constraints and proper transactional mechanisms rather than relying on a single COUNT or EXISTS check.
