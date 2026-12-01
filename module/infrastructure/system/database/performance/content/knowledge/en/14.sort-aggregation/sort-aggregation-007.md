# Window Functions: Partitioning, Ordering, and Frame Size

## What Problem Do Window Functions Solve?

A window function performs calculations across a set of rows related to the current row while still retaining each input row in the output. Unlike GROUP BY, which collapses multiple rows into one row per group, a window function attaches computed values to every row without discarding row-level detail.

For example, an order report might need to show each transaction, the customer's total revenue, the order's rank within that customer, and a running total over time. Using GROUP BY alone collapses orders and loses individual transactions. Window functions preserve order-level detail while computing totals or ranks across related rows.

In database performance optimization, window functions must be examined alongside the three components of the OVER clause:

- **PARTITION BY:** divides rows into independent partitions for computation.
- **ORDER BY:** defines row order within each partition for order-dependent functions.
- **Frame clause:** defines the subset of rows the function may inspect for each current row.

How you choose partitioning, ordering, and frame size directly impacts correctness, the number of sort operations, working memory, sequential read capability, and risk of spilling to temporary storage. A window query may look concise yet require sorting millions of records or buffering a huge partition in memory.

This lesson explains PARTITION BY, ORDER BY, and ROWS, RANGE, and GROUPS frames; how to avoid bugs caused by tied peers and default frames; and how to read execution plans and optimize sort, aggregation, and memory costs.

## Basic Structure of OVER

A window function takes the general form:

~~~sql
function_name(expression) OVER (
    PARTITION BY partition_expression
    ORDER BY sort_expression
    frame_clause
)
~~~

Not every component is mandatory. Example:

~~~sql
SELECT
    order_id,
    customer_id,
    order_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM orders;
~~~

This query sums amount for each customer_id and displays that total on every row belonging to that customer. With no ORDER BY, the default frame in many DBMSs is the entire partition; for this aggregate, every row for the same customer receives the same total.

When ORDER BY is added:

~~~sql
SELECT
    order_id,
    customer_id,
    order_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY order_date
    ) AS running_total
FROM orders;
~~~

The intent is usually a cumulative total over time. However, if multiple orders share the same order_date, the output also depends on the default frame and how the DBMS handles tied rows (peers). When a row-by-row running total is required, explicitly declare both the frame and a deterministic ordering.

### PARTITION BY: Defining Computation Groups

PARTITION BY splits rows into partitions. Each partition is processed independently; a window function never looks across partition boundaries.

Example:

~~~sql
SELECT
    department_id,
    employee_id,
    salary,
    AVG(salary) OVER (
        PARTITION BY department_id
    ) AS department_avg_salary
FROM employees;
~~~

Each employee receives the average salary of their respective department. Omitting PARTITION BY causes the function to compute across the entire input row set.

Multiple columns can appear in PARTITION BY, such as tenant_id and customer_id, creating one partition per unique pair. Pick the true business key; omitting tenant_id in a multi-tenant system can mix rows across tenants.

PARTITION BY is not the same as physical table partitioning. It is a logical grouping for the window function. An unpartitioned table can use PARTITION BY, and conversely a physically partitioned table can use a different PARTITION BY in queries.

### ORDER BY: Defining Order Within a Partition

ORDER BY inside OVER dictates the ordering used by the window function. It does not dictate the final order returned by the query to the caller. To order the displayed output, an outer query ORDER BY is still required.

Example:

~~~sql
SELECT
    order_id,
    customer_id,
    order_date,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY order_date, order_id
    ) AS order_sequence
FROM orders
ORDER BY customer_id, order_date, order_id;
~~~

The inner ORDER BY numbers orders per customer. The outer ORDER BY sorts the returned result set. The two clauses serve separate purposes and need not be identical.

If the sort column is non-unique, relative ordering among tied rows is undefined. With ROW_NUMBER, add a unique tie-breaker key when repeatable results are needed. With RANK or DENSE_RANK, do not add a tie-breaker if business logic requires rows with equal scores or timestamps to share the same rank.

## Common Categories of Window Functions

### Ranking Functions

| Function | Behavior | Example Use Case |
|---|---|---|
| ROW_NUMBER() | Assigns consecutive integers to each row, no ties | Pick the latest record per group |
| RANK() | Tied rows receive the same rank; next rank has gaps | Competition ranking with ties |
| DENSE_RANK() | Tied rows receive the same rank; next rank has no gaps | Ranking distinct salary tiers |
| NTILE(n) | Divides rows into n roughly equal buckets | Splitting customers into quantiles |

Example:

~~~sql
SELECT
    department_id,
    employee_id,
    salary,
    ROW_NUMBER() OVER (
        PARTITION BY department_id
        ORDER BY salary DESC, employee_id
    ) AS row_no,
    RANK() OVER (
        PARTITION BY department_id
        ORDER BY salary DESC
    ) AS salary_rank,
    DENSE_RANK() OVER (
        PARTITION BY department_id
        ORDER BY salary DESC
    ) AS dense_salary_rank
FROM employees;
~~~

Suppose a department has salaries 100, 90, 90, and 80:

- ROW_NUMBER returns 1, 2, 3, 4; ordering between the two employees earning 90 requires a deterministic tie-breaker.
- RANK returns 1, 2, 2, 4.
- DENSE_RANK returns 1, 2, 2, 3.

### Windowed Aggregate Functions

SUM, AVG, COUNT, MIN, and MAX can be used with OVER to compute across a partition or frame.

~~~sql
SELECT
    order_id,
    customer_id,
    order_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    AVG(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_average
FROM orders;
~~~

Because there is no GROUP BY, output retains one row per input order. Total and average are repeated across rows sharing the same customer.

### Adjacent-Row Access Functions

LAG and LEAD read values from a preceding or following row in window order. They are useful for period-over-period comparisons, change detection, and computing deltas.

~~~sql
SELECT
    account_id,
    transaction_time,
    balance,
    LAG(balance) OVER (
        PARTITION BY account_id
        ORDER BY transaction_time, transaction_id
    ) AS previous_balance,
    balance - LAG(balance) OVER (
        PARTITION BY account_id
        ORDER BY transaction_time, transaction_id
    ) AS balance_change
FROM account_transactions;
~~~

LAG/LEAD do not use frames in many DBMSs; they rely on partition ordering. If timestamps can tie, include a transaction key to make order deterministic. Offset and default value arguments can be passed, with exact syntax depending on the DBMS.

### First/Last Value Functions

FIRST_VALUE and LAST_VALUE retrieve the value at the start or end of the current frame, not necessarily the start or end of the entire partition.

~~~sql
SELECT
    customer_id,
    order_date,
    order_id,
    amount,
    FIRST_VALUE(amount) OVER (
        PARTITION BY customer_id
        ORDER BY order_date, order_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS first_order_amount,
    LAST_VALUE(amount) OVER (
        PARTITION BY customer_id
        ORDER BY order_date, order_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_order_amount
FROM orders;
~~~

A common bug is calling LAST_VALUE with ORDER BY while omitting the frame clause. The default frame usually ends at the current row or current peer group; thus LAST_VALUE returns the current row's value or the last peer's value rather than the partition's final value. To retrieve the last value across the whole partition, explicitly specify a frame from UNBOUNDED PRECEDING to UNBOUNDED FOLLOWING or the equivalent supported by your DBMS.

## What Is a Frame?

A frame is a sub-window inside a partition defined relative to the current row. It determines which rows participate in the calculation at that row. Frames matter primarily for aggregates, FIRST_VALUE, LAST_VALUE, and certain other functions; ranking functions and LAG/LEAD follow their own rules and do not use frames the same way.

Common frame syntax:

~~~sql
{ ROWS | RANGE | GROUPS }
BETWEEN frame_start AND frame_end
~~~

Common bounds:

- UNBOUNDED PRECEDING: starts at the beginning of the partition.
- n PRECEDING: goes back n rows, value units, or peer groups depending on frame mode.
- CURRENT ROW: the current row; under RANGE/GROUPS this can include tied peer rows.
- n FOLLOWING: advances n rows, value units, or peer groups.
- UNBOUNDED FOLLOWING: ends at the end of the partition.

A frame can specify a single start bound or use BETWEEN to declare both bounds. Not every DBMS supports all RANGE/GROUPS offset forms identically; verify supported syntax and data types.

### ROWS: Counting Physical Rows in Window Order

ROWS defines the frame by the physical number of rows before or after the current row in window order.

Example summing the 3 most recent rows, including the current row:

~~~sql
SELECT
    account_id,
    transaction_time,
    transaction_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY account_id
        ORDER BY transaction_time, transaction_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rolling_3_transactions
FROM account_transactions;
~~~

Each row sums at most three transactions: two preceding rows and the current row. At the start of a partition, the frame naturally shrinks because fewer preceding rows exist.

ROWS fits requirements expressed as record counts, such as the last 7 transactions or last 10 events. If ORDER BY is non-unique, peer row order may be unstable. Under ROWS, that instability changes which rows fall into the frame. Always add a tie-breaker key when business logic demands determinism.

### RANGE: Defining Frames by Sort Value and Peers

RANGE defines the frame using the value of the ORDER BY expression and includes peer groups sharing the same sort value. With RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW, the frame spans from the start of the partition up to the current value, including all rows matching the current row's ORDER BY value.

Example:

~~~sql
SELECT
    customer_id,
    order_date,
    order_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY order_date
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_by_date
FROM orders;
~~~

If a customer places multiple orders on the same date, every order on that date receives the same end-of-day cumulative sum because they are peers on order_date. This is desirable when business logic aggregates by calendar day.

Some DBMSs support RANGE with value offsets, such as time intervals or numeric arithmetic over the ORDER BY value; exact syntax and restrictions vary. For example, PostgreSQL supports interval-based frames with an appropriate ORDER BY column:

~~~sql
-- PostgreSQL example: 7-day rolling sum up to the current timestamp
SELECT
    account_id,
    event_time,
    amount,
    SUM(amount) OVER (
        PARTITION BY account_id
        ORDER BY event_time
        RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW
    ) AS rolling_7_days
FROM account_events;
~~~

Verify the ORDER BY data type, boundary inclusion rules, and version support. With time-zone-aware timestamps, clarify whether "7 days" means calendar days or exact elapsed duration.

### GROUPS: Counting Peer Groups

GROUPS defines the frame by the number of peer groups before or after the current group. Rows sharing identical values across all ORDER BY expressions form one peer group.

Example:

~~~sql
SELECT
    department_id,
    salary,
    employee_id,
    SUM(salary) OVER (
        PARTITION BY department_id
        ORDER BY salary
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS current_and_previous_salary_group
FROM employees;
~~~

The frame includes the current salary tier and the immediately preceding lower salary tier in ascending order. If multiple employees share the same salary, they all belong to the same peer group. GROUPS is useful when business logic operates over distinct value levels rather than individual rows.

GROUPS is supported in several modern DBMSs, though not in every product or version. Where unsupported, you may need to form value groups via DENSE_RANK or pre-aggregation and join back—checking both semantics and cost.

## Default Frames and Common Pitfalls

### Default Frame When ORDER BY Is Present

When ORDER BY is specified without an explicit frame, many DBMSs default to a frame equivalent to:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

This means aggregates normally compute from the start of the partition through the current row and all peer rows sharing its ORDER BY value. Exact defaults depend on the DBMS and function; consult documentation for your version.

Example:

~~~sql
SELECT
    event_time,
    amount,
    SUM(amount) OVER (ORDER BY event_time) AS running_total
FROM events;
~~~

If multiple events share the same event_time, rows at that timestamp receive the same running total. If you want a per-row running total, use deterministic ordering and ROWS:

~~~sql
SELECT
    event_time,
    event_id,
    amount,
    SUM(amount) OVER (
        ORDER BY event_time, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total_by_event
FROM events;
~~~

### Without ORDER BY

When ORDER BY is omitted, the default frame in many DBMSs is the entire partition. For SUM or AVG, every row in the partition receives the same result.

Never rely on physical table order to infer window ordering. If results depend on order, declare ORDER BY explicitly.

### Peers and Tie Handling

Peers are rows sharing identical values across all ORDER BY expressions in the window. For RANK, DENSE_RANK, and RANGE/GROUPS, peers have direct semantic meaning. For ROW_NUMBER, tied rows still receive distinct integers, though their relative order is undefined without a tie-breaker.

For instance, when ranking employees by salary descending, do not include employee_id in RANK()'s ORDER BY if two employees with the same salary must share the rank. Use a separate ORDER BY for ROW_NUMBER() if you also need to pick a single row per group.

### Wrong Frame Breaking LAST_VALUE

The following example usually does not return the highest salary at the end of the partition as expected:

~~~sql
LAST_VALUE(salary) OVER (
    PARTITION BY department_id
    ORDER BY salary
)
~~~

Because the default frame stops at the current row or current peer, the output is typically the last value of the current frame. If the goal is the final salary in ascending order across the entire department:

~~~sql
LAST_VALUE(salary) OVER (
    PARTITION BY department_id
    ORDER BY salary, employee_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
)
~~~

If the actual goal is the maximum salary, MAX(salary) OVER (PARTITION BY department_id) is simpler and clearer. Pick the function matching business intent rather than reaching for LAST_VALUE simply for "the last value."

## Practical Query Patterns

### Cumulative Running Total by Account

~~~sql
SELECT
    account_id,
    transaction_time,
    transaction_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY account_id
        ORDER BY transaction_time, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS balance_change_to_date
FROM account_transactions;
~~~

This computes the cumulative sum of balance changes. To get an actual balance, add the opening balance or query balance data according to your data model. The window must have deterministic ordering; transaction_id serves as the tie-breaker when timestamps collide.

### 7-Row Moving Average

~~~sql
SELECT
    sensor_id,
    measured_at,
    reading,
    AVG(reading) OVER (
        PARTITION BY sensor_id
        ORDER BY measured_at, measurement_id
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) AS moving_average_7_rows
FROM sensor_readings;
~~~

This frame spans at most 7 records, not 7 days. If sensor readings arrive irregularly, seven rows could span a few minutes or several days. To average over 7 calendar days, use a time-based RANGE frame if supported by your DBMS, or filter/join by time interval using another strategy.

### Selecting the Latest Record per Group

~~~sql
WITH ranked AS (
    SELECT
        customer_id,
        address_id,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY updated_at DESC, address_id DESC
        ) AS rn
    FROM customer_addresses
)
SELECT customer_id, address_id, updated_at
FROM ranked
WHERE rn = 1;
~~~

This query uses ROW_NUMBER to select one newest address per customer. The address_id tie-breaker keeps output stable when updated_at matches. If another priority rule exists, such as is_primary or active status, incorporate it into ORDER BY.

### Period-Over-Period Comparison

~~~sql
SELECT
    product_id,
    month_start,
    revenue,
    LAG(revenue) OVER (
        PARTITION BY product_id
        ORDER BY month_start
    ) AS previous_month_revenue,
    revenue - LAG(revenue) OVER (
        PARTITION BY product_id
        ORDER BY month_start
    ) AS revenue_change
FROM monthly_product_revenue;
~~~

LAG fetches the previous row ordered by month. If months are missing from the dataset, the "previous row" will be the most recent recorded month rather than necessarily the immediately preceding calendar month. If business logic requires strict calendar-month comparisons, generate a complete month series or join against a calendar table.

## Performance Cost of Window Functions

### Sorting Is a Common Cost

To execute a window function, the DBMS typically needs rows ordered by PARTITION BY and ORDER BY. If upstream data is not suitably ordered, the plan may include a Sort. Sorting millions of rows consumes CPU and memory; if memory grants are insufficient, it can spill to temporary storage.

Signs to watch for:

- Sort accounts for a large share of runtime or shows high actual rows.
- Sort spills, temp reads/writes, or memory warnings.
- Oversized memory grants relative to actual data.
- Multiple separate sorts for window definitions with differing orderings.
- High input row count entering the window operator due to insufficient early filtering.
- One massive partition concentrating work on a skewed data slice.

A query containing multiple window functions sharing the same PARTITION BY and ORDER BY can often execute over a single ordered stream or share sorting steps, depending on the optimizer. When functions use different orderings, the DBMS may introduce additional Sorts.

### Choosing a Reasonable PARTITION BY

An overly broad PARTITION BY or missing business key can create huge partitions. A large partition may need to buffer substantial state or process many rows before emitting output, depending on the function and frame.

Adding arbitrary columns to PARTITION BY just to shrink partition sizes alters results. For instance, adding order_id to PARTITION BY turns every order into its own partition and breaks customer-level running totals. Partition solely by keys representing genuine business groups.

Data skew also matters. If one tenant owns 50% of all rows while others are tiny, that large tenant's partition can dominate execution time and memory. Inspect row-count distributions per partition key, not just averages.

### Indexes Supporting Window Order

An index ordered by the partition and sort columns can reduce or eliminate sort operations. For example, a query partitioned by customer_id and ordered by order_date may benefit from a composite index starting with customer_id followed by order_date, depending on the DBMS and retrieved columns.

~~~sql
CREATE INDEX ix_orders_customer_date
ON orders (customer_id, order_date, order_id);
~~~

This is a candidate index, not an automatic recommendation. Weigh:

- Does the query filter by customer_id or scan all customers?
- Do ASC/DESC directions align with the query and DBMS capabilities?
- Are covering columns needed?
- Does the index inflate write overhead, storage, and cache pressure?
- Can the optimizer preserve index order past upstream filters/joins?

If a query sorts by multiple distinct window orderings, one index cannot satisfy all of them. Prioritize high-frequency, high-impact workloads.

### Reducing Rows Before Window Evaluation

When business rules allow, filter data in the input query before evaluating window functions to cut the number of rows partitioned and sorted. For example, analyze a specific date window instead of full history.

However, filter placement can alter results. If you must compute a running total from the start of history while displaying only the last 30 days, you cannot simply filter to 30 days before SUM; doing so drops prior history from the cumulative total. You may need to evaluate the window over the required historical slice and filter in an outer query.

~~~sql
WITH calculated AS (
    SELECT
        account_id,
        transaction_time,
        transaction_id,
        amount,
        SUM(amount) OVER (
            PARTITION BY account_id
            ORDER BY transaction_time, transaction_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS running_total
    FROM account_transactions
    WHERE transaction_time < TIMESTAMP '2026-12-01 00:00:00'
)
SELECT *
FROM calculated
WHERE transaction_time >= TIMESTAMP '2026-11-01 00:00:00';
~~~

The query still reads pre-November history to compute accurate running totals, yet returns only November rows onward. If history must be bounded, establish an opening balance or snapshot to preserve semantics.

### Small Frames Do Not Always Mean Low Cost

The frame ROWS BETWEEN 2 PRECEDING AND CURRENT ROW logically inspects at most three rows per current row. Nevertheless, the DBMS may still have to read and sort the entire input set to establish partition ordering. A small frame does not automatically eliminate sort cost.

Conversely, an entire-partition frame for SUM can be executed efficiently by accumulating state after sorting, or even without sorting when ORDER BY is absent. Actual cost depends on the function, frame, data order, and DBMS implementation.

## Reading Execution Plans and Measuring Performance

When tuning window queries, inspect:

1. **Input row count:** how many rows enter the window operator after WHERE, JOIN, and GROUP BY?
2. **Sort:** is there a Sort or Incremental Sort; what are row count and row width?
3. **Window operator:** does the DBMS use Window Aggregate, Window Spool, Window Function, or an equivalent operator?
4. **Memory grant:** do estimated and actual memory match needs?
5. **Spill:** does any sort/hash/window write temporary data to disk?
6. **Partition skew:** is the largest partition vastly bigger than typical partitions?
7. **Estimated Rows vs. Actual Rows:** are cardinality estimates badly skewed?
8. **I/O and CPU:** how do logical reads, temp I/O, CPU time, and elapsed time change?
9. **Parallelism:** can the plan parallelize; do exchange or gather operators become bottlenecks?
10. **Correctness:** does modifying a frame or ordering preserve the exact result set and business ranking?

Operator names and metric reporting differ across PostgreSQL, SQL Server, MySQL, and other DBMSs. Use the actual execution plan, query statistics, and product-specific diagnostics. Never reason solely from cost percentages shown in graphical UIs.

### Measuring a Baseline Before Changing Anything

Record the query, parameters, input row count, partition sizes, sort order, p50/p95/p99 latency, CPU, logical reads, temp I/O, and memory grant. Measure under representative load and repeat enough times to understand cache and background variance.

Then change one primary variable—such as adding an order-supporting index, narrowing input columns, changing aggregation approach, or rewriting the frame. Re-run the exact same workload and compare runtime, resource usage, and data output.

## Common Mistakes

- **Confusing PARTITION BY with physical table partitioning:** window partitioning is logical grouping, not file or table partition layout.
- **Assuming ORDER BY inside OVER sorts final output:** an outer ORDER BY is still required if callers expect ordered results.
- **Using ROWS when business logic expects value-based windows:** ROWS counts physical records; RANGE/GROUPS handle peers and values differently.
- **Omitting deterministic ordering:** ROW_NUMBER and ROWS frames become unstable when sort keys tie.
- **Forgetting the default frame:** SUM or LAST_VALUE may handle peers differently than expected.
- **Using LAST_VALUE to get the partition's last value without expanding the frame:** the output usually reflects only the end of the current frame.
- **Confusing 7 rows with 7 days:** ROWS 6 PRECEDING means seven physical records, not seven calendar days.
- **Adding tie-breakers to RANK and breaking ties:** extra sort keys change peer definitions.
- **Filtering too early:** discarding historical rows required for running totals or lookback windows.
- **Creating an index based on a single query:** ignoring write overhead, storage, and neighboring workloads.
- **Looking only at query duration:** ignoring spills, memory grants, temp I/O, and concurrent system impact.

## Checklist for Designing and Tuning Window Functions

- [ ] Defined input row grain and desired output grain.
- [ ] Selected PARTITION BY matching the exact business key.
- [ ] Selected ORDER BY reflecting computation order; added a unique tie-breaker when deterministic order is needed.
- [ ] Defined peers and tie-handling behavior.
- [ ] Declared frames explicitly whenever results depend on frame bounds.
- [ ] Distinguished ROWS, RANGE, and GROUPS appropriately.
- [ ] Checked default frames and LAST_VALUE/FIRST_VALUE behavior.
- [ ] Distinguished ordering inside OVER from outer query output ordering.
- [ ] Inspected input row counts, sorts, window operators, memory grants, and spills.
- [ ] Evaluated indexes for partition/order alignment against write overhead.
- [ ] Filtered before the window only when doing so does not drop required calculation history.
- [ ] Re-measured p95/p99, CPU, I/O, temp usage, and verified business correctness.

## Practice: Computing Running Total and Moving Average

Given an account_transactions table with account_id, transaction_id, transaction_time, and amount, produce two results:

1. Running total per account across each transaction.
2. Moving average of up to the five most recent transactions.

You can use two windows sharing the same partition and ordering:

~~~sql
SELECT
    account_id,
    transaction_time,
    transaction_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY account_id
        ORDER BY transaction_time, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total,
    AVG(amount) OVER (
        PARTITION BY account_id
        ORDER BY transaction_time, transaction_id
        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
    ) AS moving_average_5
FROM account_transactions
ORDER BY account_id, transaction_time, transaction_id;
~~~

To evaluate performance, measure execution plans and metrics on a representative dataset before and after creating a candidate index `(account_id, transaction_time, transaction_id)`. Check whether sorting disappears or shrinks, whether input rows change, and whether memory grants and temp I/O improve. Weigh index update overhead as new transactions arrive continuously.

When two functions share identical PARTITION BY and ORDER BY clauses, the optimizer may reuse the same ordered stream, though this is not guaranteed in every DBMS. Inspect the actual plan rather than assuming two functions always require only a single sort.

Window functions enable ordered computations while preserving row-level detail. To use them accurately and efficiently, clearly define partitions, ordering, peers, and frames; then evaluate sort, memory, spill, and I/O costs through execution plans. A semantically sound frame and a matching access path yield stable, verifiable results with predictable performance.
