# Queries for Fetching the Latest Record or Top-N per Group

Many applications need to retrieve the latest record or a limited number of top records within each data group. Examples include fetching the most recent order for each customer, the three latest transactions for each account, the top five best-selling products in each store, or the latest version of each document. This is the top-N-per-group query pattern.

This pattern looks similar to using ORDER BY with LIMIT, yet a regular LIMIT applies to the entire result set. To limit independently per group, you must define the group, the ranking order, and how ties are handled. How the SQL is written also directly affects the number of rows read, index utilization, sorting overhead, and response time.

This lesson belongs to the **Query Patterns** chapter of the DATABASE_PERFORMANCE module. The DATABASE_PERFORMANCE module teaches database performance optimization based on load measurements, execution plans, statistics, and data access mechanisms; topics include index design, SQL improvements, identifying transaction contention, I/O bottlenecks, memory, and verifying post-tuning results. Accordingly, each top-N approach must be evaluated against real workloads and execution plans while preserving exact business semantics.

## 1. Defining Top-N-per-Group Requirements

Before writing the query, define four factors:

1. **Group:** which column or combination of columns partitions the records?
2. **Eligibility criteria:** which records qualify to participate in ranking?
3. **Ranking order:** most recent by timestamp, highest score, largest revenue, or another rule?
4. **Tie-handling rule:** do you need strictly N records, or all tied records at the boundary position?

For example, the requirement "fetch the three latest orders for each customer" can be specified as:

- Group by customer_id.
- Consider only orders belonging to the current tenant and matching the selected business criteria.
- Sort by created_at descending.
- Use order_id as a secondary tie-breaker so the result is deterministic when multiple orders share the same timestamp.
- Return at most three orders per customer.

Defining requirements clearly prevents fast queries that return the wrong set of records.

## 2. Why Does Regular LIMIT Not Solve Top-N-per-Group?

LIMIT restricts the row count of the entire result set after the query is sorted. Example:

~~~sql
SELECT customer_id, order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 3;
~~~

This query returns only the three newest orders across the entire table. It does not return the three newest orders for each customer. If there are 10,000 customers, the result still has at most three rows.

To limit separately per customer, orders must be ranked within each group:

~~~sql
ROW_NUMBER() OVER
(
    PARTITION BY customer_id
    ORDER BY created_at DESC, order_id DESC
)
~~~

PARTITION BY divides rows into independent groups. ORDER BY defines ordering within each group. A window function computes a sequence number or rank for each row without collapsing rows into a single aggregate row like GROUP BY.

## 3. Using ROW_NUMBER to Fetch Strictly N Rows per Group

ROW_NUMBER sequentially numbers rows within each partition starting from 1. To get up to the top N rows per group, filter results where the row number is less than or equal to N.

Example fetching the three latest orders for each customer:

~~~sql
WITH ranked_orders AS
(
    SELECT
        o.customer_id,
        o.order_id,
        o.created_at,
        o.total_amount,
        ROW_NUMBER() OVER
        (
            PARTITION BY o.customer_id
            ORDER BY o.created_at DESC, o.order_id DESC
        ) AS rn
    FROM orders AS o
    WHERE o.status = 'PAID'
)
SELECT customer_id, order_id, created_at, total_amount
FROM ranked_orders
WHERE rn <= 3
ORDER BY customer_id, created_at DESC, order_id DESC;
~~~

In this example, only paid orders participate in ranking. Each customer gets at most three rows in the result. If a customer has fewer than three matching orders, the query returns the available rows; customers with no matching orders do not appear.

### Why Does ORDER BY Need a Tie-Breaker?

If you only write:

~~~sql
ROW_NUMBER() OVER
(
    PARTITION BY customer_id
    ORDER BY created_at DESC
)
~~~

two orders with the same created_at can receive different positions across runs or execution plans. The database does not guarantee ordering among tied rows without an additional distinguishing criterion.

Adding order_id (assuming it is a unique key) produces a deterministic order:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

The secondary criterion must align with business rules. If you want to prefer the order created later when primary timestamps match, ascending or descending order_id is only a technical rule when the key reflects that order. Never assume IDs always represent chronological time.

## 4. Distinguishing ROW_NUMBER, RANK, and DENSE_RANK

Three ranking functions are commonly used for top-N, yet they handle tied values differently.

| Function | Numbering behavior | When filtering rank <= N |
| --- | --- | --- |
| ROW_NUMBER | Each row gets a distinct number 1, 2, 3, ... | Returns at most N rows per group |
| RANK | Tied rows share the same rank; next rank has a gap | Returns rows whose competitive rank falls within the top N positions, including ties |
| DENSE_RANK | Tied rows share the same rank; next rank has no gap | Returns the first N distinct rank value tiers |

Example of sales scores in a group:

| Employee | Score | ROW_NUMBER | RANK | DENSE_RANK |
| --- | ---: | ---: | ---: | ---: |
| An | 98 | 1 | 1 | 1 |
| Bình | 95 | 2 | 2 | 2 |
| Chi | 95 | 3 | 2 | 2 |
| Dũng | 90 | 4 | 4 | 3 |
| Hà | 85 | 5 | 5 | 4 |

If taking top 3:

- ROW_NUMBER <= 3 returns An, Bình, and Chi: strictly three rows.
- RANK <= 3 returns An, Bình, and Chi: everyone whose competitive position is within the top three positions.
- DENSE_RANK <= 3 returns An, Bình, Chi, and Dũng: the first three distinct score tiers.

### Do Not Break Ties with a Secondary Key Inside RANK

If the business requires people with the same score to tie, the ORDER BY inside RANK or DENSE_RANK should contain only the criteria determining ties, such as score DESC. A secondary order can be used in the outer query for stable display:

~~~sql
WITH ranked_sales AS
(
    SELECT
        store_id,
        employee_id,
        sales_score,
        RANK() OVER
        (
            PARTITION BY store_id
            ORDER BY sales_score DESC
        ) AS position_rank
    FROM employee_sales
)
SELECT store_id, employee_id, sales_score, position_rank
FROM ranked_sales
WHERE position_rank <= 3
ORDER BY store_id, sales_score DESC, employee_id;
~~~

If you put employee_id into ORDER BY inside RANK and employee_id is unique, rows with the same sales_score will no longer tie. Therefore, distinguish the ordering used to determine rank from the ordering used to present results.

## 5. Filtering Before or After Ranking?

Filter placement changes top-N semantics. This is a common bug when queries involve status, record type, time, or active flags.

### Case A: Fetch the Three Latest Paid Orders

The status condition is applied before ranking:

~~~sql
WITH ranked AS
(
    SELECT o.*,
           ROW_NUMBER() OVER
           (
               PARTITION BY customer_id
               ORDER BY created_at DESC, order_id DESC
           ) AS rn
    FROM orders AS o
    WHERE status = 'PAID'
)
SELECT *
FROM ranked
WHERE rn <= 3;
~~~

Unpaid orders do not participate in ranking. If a customer's newest order is PENDING, it is excluded first; earlier PAID orders can still appear in the top three.

### Case B: Fetch the Latest Order Only If It Is Paid

Rank all orders first, then filter by status afterward:

~~~sql
WITH ranked AS
(
    SELECT o.*,
           ROW_NUMBER() OVER
           (
               PARTITION BY customer_id
               ORDER BY created_at DESC, order_id DESC
           ) AS rn
    FROM orders AS o
)
SELECT *
FROM ranked
WHERE rn = 1
  AND status = 'PAID';
~~~

If the newest order is PENDING, that customer has no row in the result, even if older PAID orders exist. This is a different requirement from Case A.

### Tenant and Access Control Conditions

Tenant isolation, data scope, and access-control predicates must usually be applied properly before ranking so a group never includes out-of-scope data. Define partition keys and filters per the data model rather than relying on final output filtering to hide records that already participated in ranking.

## 6. Fetching the Latest Record for Each Group

When N = 1, there are multiple ways to write it. ROW_NUMBER is general, extensible, and clearly expresses the rule for picking one row.

~~~sql
WITH latest_event AS
(
    SELECT
        e.account_id,
        e.event_id,
        e.event_type,
        e.created_at,
        ROW_NUMBER() OVER
        (
            PARTITION BY e.account_id
            ORDER BY e.created_at DESC, e.event_id DESC
        ) AS rn
    FROM account_events AS e
)
SELECT account_id, event_id, event_type, created_at
FROM latest_event
WHERE rn = 1;
~~~

If two events share the same timestamp, event_id acts as a tie-breaker to choose a single row. If the business requires returning all simultaneously latest events, do not use ROW_NUMBER with a tie-breaker to drop one; use RANK by created_at or a JOIN against the appropriate MAX value.

### Using MAX Then Joining Back

Another approach is finding the maximum timestamp per group and joining back to the table:

~~~sql
WITH latest_time AS
(
    SELECT account_id, MAX(created_at) AS max_created_at
    FROM account_events
    GROUP BY account_id
)
SELECT e.account_id, e.event_id, e.event_type, e.created_at
FROM account_events AS e
JOIN latest_time AS m
  ON m.account_id = e.account_id
 AND m.max_created_at = e.created_at;
~~~

This returns all rows whose created_at equals the latest timestamp. If an account has two events at the same timestamp, the result has two rows. That is the right behavior if ties should be kept; if only one row is wanted, add an explicit tie-breaking rule.

You cannot arbitrarily just add MAX(event_id) if event_id is not chosen from within the subset of rows having max_created_at. To pick one row by two criteria, express lexicographical ordering or use ROW_NUMBER to avoid picking two independent maxima belonging to two different records.

## 7. Using LATERAL or APPLY to Find Top-N per Group

Once you have a list of groups to process, you can run a correlated subquery for each group, sort it, and limit to N rows. This can leverage an index to stop early after finding N rows in each group.

### PostgreSQL with LATERAL

~~~sql
SELECT
    c.customer_id,
    recent.order_id,
    recent.created_at,
    recent.total_amount
FROM customers AS c
LEFT JOIN LATERAL
(
    SELECT o.order_id, o.created_at, o.total_amount
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
    ORDER BY o.created_at DESC, o.order_id DESC
    LIMIT 3
) AS recent ON TRUE;
~~~

For each customer, the subquery finds up to three latest PAID orders. LEFT JOIN LATERAL retains customers without matching orders and returns NULL in the recent columns. If you only want customers who have orders, you can use JOIN LATERAL.

### SQL Server with OUTER APPLY

~~~sql
SELECT
    c.customer_id,
    recent.order_id,
    recent.created_at,
    recent.total_amount
FROM dbo.Customers AS c
OUTER APPLY
(
    SELECT TOP (3)
           o.order_id,
           o.created_at,
           o.total_amount
    FROM dbo.Orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
    ORDER BY o.created_at DESC, o.order_id DESC
) AS recent;
~~~

OUTER APPLY keeps left-side rows even when the subquery returns no rows. CROSS APPLY keeps only left-side rows that produce at least one result from the subquery. Syntax and optimization capabilities vary across DBMSs; do not copy LATERAL or APPLY syntax to platforms that do not support it.

### When Are LATERAL/APPLY Beneficial?

- The input group list is already bounded, such as a page of a few dozen customers.
- Only a small N is needed per group.
- There is an index starting with the group key, followed by filter conditions and ranking order.
- The DBMS can perform an index seek/range scan and stop after N rows.

If there are millions of groups and each group must trigger a separate lookup, repeated execution overhead can be high. In that case, a single scan and ranking via window functions can be more efficient. Compare group count, rows per group, selectivity, and execution plans.

## 8. DISTINCT ON and Other Engine-Specific Syntax

Some DBMSs provide shorthand syntax for fetching the first row in each group.

### PostgreSQL DISTINCT ON

~~~sql
SELECT DISTINCT ON (customer_id)
       customer_id,
       order_id,
       created_at,
       total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY customer_id, created_at DESC, order_id DESC;
~~~

DISTINCT ON keeps the first row in ORDER BY order for each customer_id. Columns in DISTINCT ON must match the leftmost part of ORDER BY per PostgreSQL rules. Without a sufficiently deterministic order, the chosen row may be unstable.

This is PostgreSQL-specific syntax, not standard SQL portable across all DBMSs. For top-N greater than 1 or when tie ranking is needed, window functions are usually more flexible.

### TOP WITH TIES

SQL Server supports TOP (N) WITH TIES to retain rows tied with the last row according to ORDER BY. When used inside a subquery with APPLY, it can express top-N with ties for each group. The ORDER BY in the subquery must contain only the criteria defining ties; adding a unique key there generally prevents rows from tying.

## 9. Index Design for Top-N-per-Group

Indexes often have a major impact on this query pattern. A well-suited index can help the database locate the group, read in ranking order, and stop early once N rows are retrieved.

Suppose the query fetches the three latest PAID orders per customer:

~~~sql
WHERE customer_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 3
~~~

A B-tree index worth testing:

~~~sql
CREATE INDEX idx_orders_customer_status_recent
ON orders
(
    customer_id,
    status,
    created_at DESC,
    order_id DESC
);
~~~

Column order matters:

1. customer_id identifies the group to look up.
2. status is fixed by equality.
3. created_at and order_id provide latest-first order with a tie-breaker.

With one lookup by customer_id and status, rows can be read in the desired order. Depending on the DBMS, the optimizer may perform an index seek/range scan and stop after three rows.

### When There Is a Global Equality Condition

If queries always filter on tenant_id by equality, tenant_id may need to come first:

~~~sql
CREATE INDEX idx_orders_tenant_customer_recent
ON orders
(
    tenant_id,
    customer_id,
    status,
    created_at DESC,
    order_id DESC
);
~~~

With tenant_id and status fixed, customer_id is the group key, while timestamp and ID columns define intra-group ordering. Actual column order must be evaluated alongside other queries, especially queries filtering only on customer_id or status.

### Conditional or Filtered Indexes

If queries always select only status = 'PAID' and the DBMS supports partial/filtered indexes, you can test an index containing only rows matching that condition:

~~~sql
CREATE INDEX idx_orders_paid_customer_recent
ON orders (customer_id, created_at DESC, order_id DESC)
WHERE status = 'PAID';
~~~

This syntax illustrates DBMSs supporting conditional indexes; exact syntax and usability depend on the platform. A smaller index can reduce storage and read overhead, yet it is only useful if the query predicate is compatible with the index predicate.

### Covering the Query

If the query also needs total_amount, some DBMSs allow placing it in the payload or INCLUDE list to reduce table accesses. Weigh index size against write overhead. Do not put every SELECT column into sort key columns; add covering columns only when measurements show substantial benefit.

### Why Not Index Only the Timestamp Column?

An index on created_at alone can locate the newest records across the entire table, yet it does not necessarily find the newest records separately for each customer_id. If a query partitions by customer_id, the key order must reflect both the group key and the intra-group order. A global timestamp index does not replace a customer-then-timestamp index in all cases.

## 10. How Do Window Function and LATERAL Strategies Differ?

The two approaches often exhibit different plans and strengths.

| Characteristic | Window function | LATERAL/APPLY with LIMIT/TOP |
| --- | --- | --- |
| Processing style | Ranks qualifying row set by partition | Looks up separately per input group |
| Group scope | Can process all groups in the dataset | Suitable when an explicit input group list exists |
| Early termination opportunity | Usually processes/ranks many qualifying rows; optimizer-dependent | Can stop after N rows per group if an index is usable |
| Iteration cost | May scan and sort a large set | May perform many seeks, once per group |
| When usually suitable | Many groups, ranking a large dataset | Few groups or bounded group list, small N |
| Portability | Window functions are widespread in modern DBMSs | LATERAL/APPLY syntax is platform-dependent |

Neither strategy is universally faster. A window function may require a large sort and spill to disk, yet a single dataset pass can be cheaper than hundreds of thousands of seeks. LATERAL can be very fast with only a few dozen groups and index support, yet expensive when group count is huge or each seek causes random I/O.

## 11. Handling NULLs, Empty Groups, and Tied Values

### NULL Group Keys

In window functions, rows with NULL in a PARTITION BY column typically fall into a single NULL partition. If NULL means "unknown group", lumping them all into one group may be wrong for the business. Decide whether NULL is treated as its own group, excluded, or mapped according to a specific rule.

When using GROUP BY MAX and joining back, standard SQL equality does not match two NULL values. If the group key can be NULL, the join back must use a NULL-safe comparison supported by the DBMS, or normalize/filter NULLs per business rules.

### NULL Sort Values

If created_at can be NULL, specify whether NULLs appear first or last. Default ordering can differ across DBMSs. Ideally enforce NOT NULL on mandatory timestamp columns if business rules allow, or specify NULL placement in ORDER BY when supported by the platform.

### Groups Without Matching Records

A window function on the orders table does not return customer groups that have no matching orders. If you need every customer and up to N orders per customer, use customers as the input group set and LEFT JOIN LATERAL/APPLY, or LEFT JOIN the group list with the ranked result.

### Ties at the Boundary Position

If the requirement is "top 3 products by revenue, including all products tied for third place", use RANK by revenue. If the requirement is "top three highest revenue tiers", use DENSE_RANK. If the requirement is "strictly three products", use ROW_NUMBER with a deterministic tie-breaker.

## 12. Pagination Within Each Group

Some applications need not only the top N, but also the next page of each group. You can add a rank range predicate:

~~~sql
WHERE rn BETWEEN 11 AND 20
~~~

This is simple, yet it still generally computes ranks for rows preceding position 11 in each group. For very large groups, deep pagination can be expensive.

Another approach is keyset pagination by the sort key within each group. The application saves the last marker from the previous page, such as the pair created_at and order_id, and fetches rows following that marker in the exact sort direction. However, if you need the next page for multiple groups at once, each group needs its own cursor and the query becomes more complex.

Never use offsets or cursors lacking a unique tie-breaker. If multiple rows share the same created_at, the next page can skip or duplicate rows as data changes.

## 13. Performance Tuning and Diagnostics

Top-N-per-group can be slow for several reasons:

- The qualifying dataset is too large and requires sorting by group/order.
- Indexes do not start with the appropriate group columns or equality filters.
- Sort columns are incompatible with index key order.
- Each group has too many rows, increasing ranking work.
- A large group count causes LATERAL/APPLY to execute too many seeks.
- Skewed data distribution where a few groups have abnormally huge row counts.
- Stale statistics causing the optimizer to misestimate rows or choose poor join/access paths.
- Sort or window operations require large memory and spill temporary data to disk.

### Reading Execution Plans

When inspecting the plan, pay attention to:

- Is there a sort by partition key and ranking order?
- Does the sort leverage existing index order or must it re-sort?
- Is there an index seek/range scan per group?
- What are the input rows to the window operation and output rows after filtering rn <= N?
- How many subquery executions occur inside LATERAL/APPLY?
- Are there sort/hash spills, large memory grants, or temp I/O?
- Are estimated rows close to actual rows, especially on skewed groups?
- How do logical reads, physical reads, CPU time, and elapsed time change?

If using EXPLAIN ANALYZE or an equivalent mode, remember the tool may actually execute the query and generate load. Test in an appropriate environment or select a safe scope; do not run a heavy top-N query on production just to view a plan without assessing impact.

### Measuring the Right Workload

A meaningful benchmark suite should include:

- Group count and distribution of rows per group.
- N required per group.
- Proportions of empty groups, small groups, and very large groups.
- Query frequency and concurrency level.
- Cache state and dataset size.
- p50, p95, p99, throughput, CPU, I/O, and temp space.
- Write overhead after adding indexes.

Do not test only with uniform data. In real systems, one major customer or store can have thousands of times more records than the average group. Measure both typical cases and heavily skewed groups.

## 14. Error-Prone or Expensive Patterns

### N+1 Queries from the Application

The application fetches a list of customers and then runs one top-N SQL query per customer. With 500 customers, this can generate 501 database calls. This can occasionally be acceptable when the group list is tiny and latency is low, yet it typically incurs many round-trips and stresses the connection pool.

You can switch to a window function or LATERAL/APPLY to handle it in a single query. Still, measure carefully because a single complex SQL query is not automatically faster than every split-query approach.

### GROUP BY MAX Without Handling Ties

MAX(created_at) finds the largest timestamp, not a uniquely identified single row if multiple records share that timestamp. Joining back only on group and timestamp can return multiple rows. This is right if all latest records are desired; if only one row is wanted, add a tie-breaker.

### Using DISTINCT to Mask Multiple Rows

DISTINCT removes rows identical across the SELECT column list, yet it does not identify the latest record by business rules. It can also collapse two distinct records that happen to share identical displayed columns. Use ranking functions or an explicit row-selection strategy.

### Adding a Unique Key Inside RANK Breaks Ties

If you need to preserve revenue ties yet place a unique product_id inside RANK's ORDER BY, every product receives a distinct rank. Keep only tie-defining criteria inside the rank function and apply secondary ordering in the outer query.

### Filtering After Ranking with Wrong Semantics

Taking the top 3 across all orders and then filtering status can return fewer than three paid orders, even when many older PAID orders exist. Determine which predicates define the eligible set before ranking.

## 15. End-to-End Example: Three Latest Transactions per Account

A banking service needs to display the three latest posted transactions for each account. The transactions table has one row per transaction with columns account_id, transaction_id, posted_at, status, and amount.

### ROW_NUMBER Approach

~~~sql
WITH ranked_transactions AS
(
    SELECT
        t.account_id,
        t.transaction_id,
        t.posted_at,
        t.amount,
        ROW_NUMBER() OVER
        (
            PARTITION BY t.account_id
            ORDER BY t.posted_at DESC, t.transaction_id DESC
        ) AS rn
    FROM transactions AS t
    WHERE t.status = 'POSTED'
)
SELECT account_id, transaction_id, posted_at, amount
FROM ranked_transactions
WHERE rn <= 3
ORDER BY account_id, posted_at DESC, transaction_id DESC;
~~~

The POSTED condition sits inside the subquery so only posted transactions participate in ranking. transaction_id serves as a secondary criterion to determine order when posted_at ties, assuming this key is unique.

### Candidate Index to Test

~~~sql
CREATE INDEX idx_transactions_account_status_recent
ON transactions
(
    account_id,
    status,
    posted_at DESC,
    transaction_id DESC
);
~~~

The index places the group key first, status equality next, and ranking columns last. If queries always filter status = 'POSTED' and the DBMS supports partial/filtered indexes, you can test an index containing only posted transactions. Do not create both indexes before measuring benefits and costs.

### Per-Account Lookup Approach

If the screen displays only 20 accounts on a page, LATERAL or APPLY can look up at most three transactions per account and stop early. If all accounts in the system are needed, a window function can avoid executing one seek per account. Compare both approaches across actual account counts, transactions per account, and concurrency.

### Verification

After making changes, compare:

- Returned row count: at most three transactions for each account that has POSTED transactions.
- Accuracy of posted_at and transaction_id ordering.
- p50/p95/p99 and total query execution time.
- Rows and pages read, seek counts, sorts, and spills.
- CPU, memory, I/O, and throughput.
- INSERT/UPDATE latency and index maintenance overhead.

Cross-check results against a set of accounts having few transactions, many transactions, and multiple matching timestamps. This verifies both typical cases and edge cases prone to tie bugs.

## 16. Selection and Verification Workflow

Apply the following workflow to any top-N-per-group query:

1. **Define grain and group:** specify what one row represents, which group key applies, and how N applies separately per group.
2. **Finalize tie semantics:** strictly N rows, all rows tied by position, or N distinct rank value tiers.
3. **Define the eligible set:** place filters before or after ranking strictly per business requirements.
4. **Choose formulation:** ROW_NUMBER/RANK/DENSE_RANK for large datasets; LATERAL/APPLY when the group list is small and early termination works; engine-specific syntax when appropriate.
5. **Design indexes:** prioritize range/equality keys, group keys, and ranking order; consider covering and conditional indexes.
6. **Measure baseline:** record group count, row distribution, N, latency, throughput, reads, CPU, I/O, and cache state.
7. **Read execution plan:** inspect sorts, index access, seek counts, actual rows, estimated rows, and spills.
8. **Test with skewed data:** include huge groups, empty groups, ties, and NULL values if permitted.
9. **Evaluate full workload:** measure read queries, write operations, and other queries sharing indexes.
10. **Monitor post-tuning:** save before/after plans and metrics, verify business results, and roll back if guardrail metrics exceed thresholds.

## 17. Key Principles to Remember

- Regular LIMIT caps the entire result; top-N-per-group requires partitioning and ranking independently per group.
- ROW_NUMBER returns at most N rows per group; RANK and DENSE_RANK retain tied rows using two different numbering rules.
- Add a unique key to ROW_NUMBER ordering for deterministic results; omit it from RANK ordering when business ties must be preserved.
- Filtering before vs. after ranking carries different meanings; define the eligible set before writing SQL.
- Joining back on MAX(timestamp) can return multiple rows when timestamps tie; add a tie-breaker if only one row is desired.
- LATERAL/APPLY can stop early per group when supported by an index, yet many seeks can become expensive as group count grows.
- Indexes should reflect the group key, equality predicates, and ranking order; verify sort avoidance and covering behavior on the specific DBMS.
- Measure with skewed group sizes, varying N, ties, and realistic cache states.
- Inspect execution plans, actual row counts, access counts, sorts/spills, latency, and write overhead.
- Verify business correctness before declaring an optimization successful.

Queries that fetch the latest record or top-N per group are essential patterns in transactional systems, reporting, and event-driven applications. By accurately defining the group, eligible record set, ranking order, and tie rules, development teams can select suitable SQL formulations and indexes. Measuring on representative workloads and inspecting execution plans reveals whether the chosen approach truly reduces database work while preserving exact results.
