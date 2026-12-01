# Partition Pruning and Suitable Query Predicates

Data partitioning divides a logical table into multiple physical parts according to one or more partition keys. When a query has predicates matching the partition key and boundaries, the DBMS can eliminate partitions that are guaranteed not to contain the requested rows. This mechanism is called partition pruning or partition elimination. If a query cannot determine the partition scope from its predicates, the DBMS may have to open and scan many partitions, even if every partition has indexes.

In the **DATABASE_PERFORMANCE** module, performance optimization must be grounded in load measurements, execution plans, statistics, and data access mechanisms. The **Data Partitioning** chapter helps learners understand how partition pruning works and how to write query predicates aligned with the partition key. This lesson explains how partition pruning relies on RANGE, LIST, and HASH boundaries; how data types, conversions, functions, `OR` expressions, parameters, and joins affect pruning capability; and how to read execution plans and measure the number of partitions actually accessed.

After this lesson, learners will be able to:

- Explain partition pruning and distinguish it from index seek/scan.
- Write predicates directly on the partition key to constrain data scope.
- Choose half-open intervals for time-range queries.
- Identify functions, casts, arithmetic, or mismatched data types that can impede pruning.
- Understand differences among RANGE, LIST, and HASH partitioning when determining which partitions to read.
- Distinguish plan-time pruning from execution-time (runtime) pruning.
- Read partition elimination indicators in PostgreSQL, SQL Server, MySQL, and Oracle.
- Evaluate pruning across `JOIN`s, bind parameters, prepared statements, and multi-table queries.
- Determine when local or global indexes are still necessary after pruning.
- Verify benefits using accessed partition count, pages read, latency, and write load.

## 1. What Is Partition Pruning?

### 1.1. A Partitioned Table Is Still a Logical Table

Applications can query a logical table such as **events**, while the DBMS stores data across multiple child partitions. Each partition manages a portion of the partition key's value domain or a portion of data mapped by a hash rule.

For example, an events table partitioned monthly by **occurred_at**:

~~~sql
CREATE TABLE events (
    event_id BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    payload TEXT
) PARTITION BY RANGE (occurred_at);

CREATE TABLE events_2026_01
PARTITION OF events
FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');

CREATE TABLE events_2026_02
PARTITION OF events
FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');

CREATE TABLE events_2026_03
PARTITION OF events
FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
~~~

Queries against the parent table still use the name **events**. The DBMS determines which partitions can hold the sought values based on the predicates and declared boundaries.

~~~sql
SELECT event_id, occurred_at, event_type
FROM events
WHERE occurred_at >= TIMESTAMP '2026-02-10 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-02-11 00:00:00';
~~~

With monthly partitioning, only the February 2026 partition needs to be accessed. The January and March partitions can be eliminated because their bounds do not overlap the query interval.

### 1.2. Eliminating Partitions Before Reading Rows

Partition pruning uses metadata about partition bounds or mappings to identify data segments that cannot contain results. When a partition is eliminated, the DBMS does not need to scan that partition's child table or indexes.

Distinguish three decision layers:

1. **Pruning:** selecting partitions that could contain matching rows.
2. **Access path inside the partition:** using sequential/table scan, B-tree index, bitmap, or another access method.
3. **Filter:** evaluating remaining predicates on the fetched rows.

For instance, a date predicate might keep a single monthly partition. Inside that monthly partition, **tenant_id = 42** may still require a B-tree index or scan depending on selectivity and statistics.

Pruning reduces the scope of data to inspect, but does not guarantee queries inside the remaining partition will be fast. If one partition contains hundreds of millions of rows and the predicate lacks a suitable index, the DBMS may still have to scan large amounts of data inside that partition.

### 1.3. Pruning Differs from Index Lookup

| Mechanism | Operating Scope | Effect |
|---|---|---|
| Partition pruning | Across partitions | Eliminates entire partitions that cannot contain results |
| Index seek/scan | Inside a table or partition | Locates matching keys or rows |
| Filter | On accessed rows | Discards rows failing remaining predicates |
| Partition-wise join | Between matching partition sets | Can join partition pairs individually instead of processing two full tables at once |

A query can prune down to one partition and then perform an index scan inside that partition. Another query might fail to eliminate any partition, or still scan all partitions because it lacks a predicate on the partition key.

### 1.4. Why Does Pruning Matter for Large Tables?

Partitioned tables are commonly used for data organized by time, tenant, region, or business group. If a query needs only a small slice yet the DBMS must open every partition, costs can scale with the number of partitions:

- More child tables or segments must be examined.
- More local indexes must be checked.
- More data pages may be read.
- More relation opens, metadata lookups, and plan iterators.
- Higher CPU to merge results.
- Increased cache and I/O pressure.
- Longer planning time in designs with excessive partitions.

Partition pruning helps shrink access scope, but its effectiveness depends on whether predicates match the partitioning scheme.

## 2. Understanding Partition Keys and Boundaries

### 2.1. RANGE Partitioning

RANGE splits data into non-overlapping intervals. Commonly used for dates, timestamps, sequence numbers, or monotonically increasing values.

Example:

- January partition holds [2026-01-01, 2026-02-01).
- February partition holds [2026-02-01, 2026-03-01).
- March partition holds [2026-03-01, 2026-04-01).

A direct range predicate on the key can eliminate partitions outside that interval:

~~~sql
WHERE occurred_at >= TIMESTAMP '2026-02-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-03-01 00:00:00'
~~~

Using a half-open interval `[start, end)` prevents overlap at boundaries between adjacent partitions and avoids guessing fractional-second precision at the end of a day.

### 2.2. LIST Partitioning

LIST divides data by a discrete set of values, such as region codes, event types, or status groups.

~~~sql
CREATE TABLE customers (
    customer_id BIGINT NOT NULL,
    region_code VARCHAR(10) NOT NULL,
    customer_name VARCHAR(200)
) PARTITION BY LIST (region_code);

CREATE TABLE customers_north
PARTITION OF customers
FOR VALUES IN ('NORTH');

CREATE TABLE customers_south
PARTITION OF customers
FOR VALUES IN ('SOUTH');

CREATE TABLE customers_other
PARTITION OF customers
DEFAULT;
~~~

An equality or `IN` predicate on **region_code** lets the DBMS identify the relevant partition subset:

~~~sql
SELECT customer_id, customer_name
FROM customers
WHERE region_code IN ('NORTH', 'SOUTH');
~~~

If a query omits any region predicate, the DBMS may have to access all partitions. The `DEFAULT` partition must also be accounted for when evaluating value domains and incoming data.

### 2.3. HASH Partitioning

HASH distributes rows across partitions based on a hash of the partition key. The goal is usually spreading data or write load rather than forming human-readable business intervals.

Conceptual example: **tenant_id** is hashed into one of 16 partitions. When a query has an equality predicate on **tenant_id**, the engine can compute the hash to pinpoint the matching partition if the DBMS supports pruning for that expression.

~~~sql
SELECT *
FROM tenant_events
WHERE tenant_id = 420;
~~~

A range predicate such as **tenant_id BETWEEN 100 AND 200** usually cannot narrow down to a small subset of hash partitions; many or all partitions may need inspection. HASH pruning capability depends on the DBMS and supported predicate shapes.

### 2.4. Composite Keys and Column Order

A table can be partitioned on multiple columns or use an expression as the partition key. In that case, query predicates must supply sufficient information for the DBMS to determine bounds.

For example, if data is partitioned by **(tenant_id, occurred_at)**, predicates on both tenant and a time range can narrow better than filtering on time alone. However, how composite value domains are resolved depends on the engine's partitioning semantics.

Never assume filtering on any single column in a composite key yields optimal pruning. Check the DBMS documentation and `EXPLAIN` output for the exact declared structure.

### 2.5. Expression-Based Partitioning

Some DBMSs permit partitioning on an expression, such as the month of a timestamp or a normalization function. When doing so, query predicates must match the partitioning expression or the optimizer must prove equivalence.

If a table is partitioned by **DATE(occurred_at)**, a query using that exact expression may be recognized in some engines. However, a query using a different expression, cast, or timezone may not achieve the same pruning.

Designs are usually easier to operate when the partition key is a cleanly typed column queried directly. If an expression partition key is needed, standardize predicate conventions and verify plans for every critical query pattern.

## 3. Writing Query Predicates Compatible with the Partition Key

### 3.1. Direct Comparisons on the Partition Column

The safest and most recognizable approach is placing predicates directly on the partition key using operators supported by the DBMS.

With RANGE on **occurred_at**:

~~~sql
SELECT event_id, event_type
FROM events
WHERE occurred_at >= TIMESTAMP '2026-02-10 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-02-11 00:00:00';
~~~

The predicate specifies an exact time interval. The optimizer can compare this interval against partition boundaries.

Commonly effective forms include:

- Equality: `partition_key = value`.
- Range: `partition_key >= lower AND partition_key < upper`.
- `IN`: `partition_key IN (...)` when the engine supports list pruning.
- `AND`-combined predicates that narrow the value domain.
- Certain `OR` expressions if the optimizer can analyze each branch.

Exact support varies by DBMS, partitioning type, data type, and version.

### 3.2. Using Half-Open Intervals for Time Data

For monthly or daily partitions, prefer:

~~~sql
WHERE occurred_at >= TIMESTAMP '2026-02-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-03-01 00:00:00'
~~~

Avoid writing:

~~~sql
WHERE occurred_at BETWEEN
      TIMESTAMP '2026-02-01 00:00:00'
  AND TIMESTAMP '2026-02-28 23:59:59';
~~~

`BETWEEN` includes both endpoints. If the column stores sub-second fractions or higher precision, ending at `23:59:59` can miss rows in the remainder of the final second. Half-open intervals avoid this issue and compose contiguous intervals without overlap.

### 3.3. Avoid Wrapping the Partition Key in Unnecessary Functions

A common query pattern:

~~~sql
SELECT *
FROM events
WHERE DATE(occurred_at) = DATE '2026-02-10';
~~~

Here, the `DATE` function is applied to the partition column. The DBMS might fail to rewrite the expression into a range on **occurred_at**, or pruning capability may depend on the engine and partition expression.

Rewrite as:

~~~sql
SELECT *
FROM events
WHERE occurred_at >= TIMESTAMP '2026-02-10 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-02-11 00:00:00';
~~~

This form states the range directly on the partition key and is generally easier to prune. If business logic uses dates in a local timezone, convert the business date into two exact timestamps in the proper timezone before binding parameters.

### 3.4. Avoid Arithmetic on the Partition Column

Forms such as:

~~~sql
WHERE EXTRACT(YEAR FROM occurred_at) = 2026
~~~

or:

~~~sql
WHERE occurred_at + INTERVAL '1 day' >= :cutoff
~~~

can make it harder for predicates to match partition bounds. Move arithmetic to the parameter side so the column stands alone:

~~~sql
WHERE occurred_at >= :start_time
  AND occurred_at < :end_time
~~~

If the partition key itself is defined via a specific expression, queries using that same expression may prune depending on the engine. Still, do not rely on the optimizer to deduce every algebraic rewrite; verify the plan.

### 3.5. Data Types and Implicit Casts

Parameter data types should match the partition key. If the column is `TIMESTAMP` but a parameter is bound as a different type, the DBMS may insert an implicit cast. Depending on cast direction and DBMS, this can alter the expression, block pruning, or change comparison semantics.

For instance, bind timestamps with the matching type instead of sending arbitrary strings and letting the DBMS coerce them. When casting is needed, cast the parameter value to the column's type rather than applying a function to the partition column.

Watch out for:

- `DATE` differs from `TIMESTAMP`.
- `TIMESTAMP` without timezone differs from `TIMESTAMP WITH TIME ZONE`.
- Integers and numeric strings can have different comparison rules.
- Collation and string types can affect `LIST` partitions.
- Session timezone can affect timestamp value conversion.

### 3.6. Timezones and Day Boundaries

If data is stored in UTC while reports use local dates, query intervals must be converted properly. A local calendar day is not always exactly 24 hours in regions observing daylight saving time.

Approach:

1. Identify the business timezone.
2. Compute the start of the day in that timezone.
3. Compute the start of the next day in that same timezone.
4. Convert both timestamps to the stored type and timezone.
5. Use `>= start` and `< end` on the partition key.

Do not arbitrarily call `DATE(timestamp_column)` just to match a display date. Predicates must preserve exact time semantics while enabling the DBMS to determine partition ranges.

### 3.7. OR Conditions

`OR` predicates can make pruning harder when branches reference different columns or complex expressions:

~~~sql
WHERE occurred_at >= :start_time
   OR tenant_id = :tenant_id
~~~

Either branch can match data across many partitions, so the DBMS may need wide partition access. If every branch constrains the partition key, the optimizer may determine the union of required partitions, though not all `OR` shapes are handled identically.

When possible, express partition ranges clearly. For two independent conditions, `UNION ALL` can sometimes let each branch optimize separately, provided duplicate results are prevented and merge cost is checked. Never split `OR` into `UNION ALL` if both branches can return the same row without proper deduplication.

### 3.8. NOT, Inequality, and Broad Predicates

Negated predicates like **partition_key <> value** or **NOT IN (...)** usually exclude only a tiny fraction of the value domain and may still require most partitions. With RANGE, `<` or `>=` can prune one side of the domain; negated or complex expressions are typically far less selective.

Evaluate how many partitions remain after pruning. A syntactically valid predicate does not mean it meaningfully narrows the dataset.

## 4. Predicates on Multiple Conditions and Composite Partition Keys

### 4.1. Combining the Partition Key with Business Filters

An events table may be partitioned by **occurred_at** while queries also filter on **tenant_id** and **event_type**:

~~~sql
SELECT event_id, payload
FROM events
WHERE occurred_at >= :start_time
  AND occurred_at < :end_time
  AND tenant_id = :tenant_id
  AND event_type = :event_type;
~~~

The time predicate eliminates out-of-range partitions. The tenant and `event_type` predicates further narrow rows within the remaining partitions.

A local index on **(tenant_id, event_type, occurred_at)** or another query-aligned order may be required depending on the DBMS and index layout. Pruning does not replace indexes for other filter columns.

### 4.2. Missing Predicate on the Partition Key

Example:

~~~sql
SELECT event_id, occurred_at
FROM events
WHERE tenant_id = 42;
~~~

If partitioned only by **occurred_at**, the DBMS does not know which month contains tenant 42. It may have to access every partition and search for `tenant_id` inside each one.

If the workload frequently queries by tenant without a time bound, revisit the design:

- Should you use subpartitioning by tenant or hash tenant within each range?
- Should you add a local index on `tenant_id`?
- Should you maintain a summary table or separate lookup structure?
- Should the API enforce a time-range bound on queries?
- Is the partition count too large relative to pruning gains?

Do not change the partition key because of a single isolated query. Measure the share of workload with and without partition key predicates.

### 4.3. Composite Partition Keys

If partitioned on multiple columns, queries must provide predicates matching the partitioning rules. For instance, partitioning by `tenant_id` and `occurred_at` can allow narrowing by tenant first and then by time interval.

However, column ordering and range/list/hash semantics vary across DBMSs. With multi-column RANGE, bounds may be evaluated lexicographically or via engine-specific rules. Never infer behavior purely from DDL column order; check documentation and `EXPLAIN`.

### 4.4. Composite Partition Keys Do Not Replace Composite Indexes

The partition key governs row placement across partitions. The index key governs how rows are located inside an index. Both structures may reference the same columns yet serve different purposes.

For example, partitioning by **occurred_at** with a local index on **(tenant_id, occurred_at)**:

- Time predicates eliminate partitions.
- Tenant predicates enable fast lookups inside each remaining partition.
- If a query supplies only `tenant_id`, pruning cannot occur, yet the local index can still be used across partitions.

When evaluating, count both the remaining partitions accessed and the pages read in each partition.

## 5. Plan-Time Pruning vs. Execution-Time Pruning

### 5.1. Static or Plan-Time Pruning

Plan-time pruning occurs when the DBMS knows predicate values early enough to identify required partitions during planning. For example, a SQL statement with fixed date literals or parameters known when generating a specific plan.

When partitions are eliminated during planning, the execution plan may contain only the retained partition scans. This reduces execution work and sometimes shrinks the plan tree size.

### 5.2. Runtime or Execution-Time Pruning

Runtime pruning occurs when the values determining partitions only become available while the query runs, such as bind parameters, values from the outer side of a nested loop, or output from another plan node.

Example:

~~~sql
SELECT e.event_id, e.occurred_at
FROM selected_tenants AS t
JOIN events AS e
    ON e.tenant_id = t.tenant_id
WHERE t.region_id = :region_id
  AND e.occurred_at >= :start_time
  AND e.occurred_at < :end_time;
~~~

If partitioning allows pruning on the time condition, the engine can resolve partitions at runtime. For certain join shapes, values from the outer input can dynamically prune partitions. This capability depends on the DBMS and plan shape.

Runtime pruning does not mean every partition is opened and scanned before discarding; the engine can skip executing unnecessary partition subplans. Inspect the actual plan and the count of executed partitions.

### 5.3. Prepared Statements and Bind Parameters

Prepared statements may use a generic plan or a parameter-specific plan depending on the DBMS. If partition key values are only known at execute time, runtime pruning may be needed.

A generic plan does not necessarily scan every partition. Some engines support runtime pruning for bind parameters. However, if the DBMS or query shape lacks support, the plan may keep many branches and filter only inside them.

Test with:

- Parameter values falling inside a single partition.
- Values sitting right on a boundary.
- Time spans crossing multiple partitions.
- Values matching no partition or hitting `DEFAULT`.
- Multiple parameter sets with vastly different selectivity.

Do not draw conclusions from a single literal run. Verify the application's actual prepared statements.

### 5.4. Pruning Through JOINs

A query may obtain the partition key from another table. For instance, a `tenants` table stores dates or ranges used to query `events`. Some DBMSs can use nested loop parameterized scans, dynamic pruning, or partition-wise joins.

However, if the join predicate lacks the partition key, or the optimizer chooses a plan that does not pass matching values into the partitioned table, all partitions may still be examined.

Check:

- Does the join key relate to the partition key?
- How many rows and distinct values does the outer input have?
- Does partition pruning run once or repeat per outer row?
- Is a partition-wise join used?
- How many times is each partition accessed?
- Does repetition overhead exceed pruning gains?

### 5.5. Pruning and Constraint Exclusion

Some DBMSs have mechanisms using constraints or metadata to exclude child tables/partitions. In PostgreSQL, declarative partition pruning is the primary mechanism for partitioned tables; constraint exclusion is a related mechanism, mainly used with legacy inheritance partitioning and relying on `CHECK` constraints at planning time.

Do not conflate the two mechanisms or assume constraint exclusion settings offer identical runtime pruning capabilities. Identify the exact partitioning style and version running.

## 6. Reading Partition Pruning in Execution Plans

### 6.1. PostgreSQL

Use `EXPLAIN ANALYZE` with `BUFFERS`:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT event_id, event_type
FROM events
WHERE occurred_at >= TIMESTAMP '2026-02-10 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-02-11 00:00:00';
~~~

The plan may show **Append** or **Merge Append** with scans of child partitions. Depending on when pruning happens, eliminated partitions may be absent from the executed node list or reported via details like **Subplans Removed**. With runtime pruning, certain subplans may report **never executed** or `loops=0` in the relevant output.

Inspect:

- How many partition scans were executed?
- Is `Subplans Removed` reported?
- Which partitions show actual rows and loops?
- On which partitions do shared hit/read and temp I/O occur?
- Are remaining partitions scanned sequentially or via index?
- Do estimated rows diverge widely from actual rows?

Not every version or plan shape prints identical diagnostic lines. The number of partitions actually executed and blocks read are the decisive evidence to compare.

### 6.2. SQL Server

SQL Server calls the equivalent mechanism partition elimination. When predicates match the partitioning column, the optimizer can access only relevant partitions.

In the execution plan, inspect operator properties and runtime details on the partitioned table/index. The actual execution plan can reveal accessed partition ranges or actual partition counts depending on the operator and version. Combine with **SET STATISTICS IO, TIME ON** to observe logical reads and timing.

If predicates wrap the partition column in a function or trigger implicit conversion on the column, partition elimination may fail to happen as intended. Inspect the actual plan, conversion warnings, and parameter binding types.

### 6.3. MySQL

MySQL `EXPLAIN` can display the **partitions** column listing partitions considered for the query. If the list includes all partitions, predicates may not be pruning effectively or the query genuinely needs all data.

Use `EXPLAIN FORMAT=JSON` or `EXPLAIN ANALYZE` in supported versions for further details on iterators, actual rows, and timing. Partitioning expression syntax and supported pruning predicates have limits depending on partitioning type and MySQL version.

Do not inspect only **type** or **key** while ignoring the `partitions` column. A query may use an index inside every partition yet still open far too many partitions.

### 6.4. Oracle

Oracle execution plans can show **PARTITION RANGE**, **PARTITION LIST**, or **PARTITION HASH**, along with **Pstart** and **Pstop** columns in the plan table or plan display tools. Specific numbers or **KEY** markers indicate static or dynamic pruning depending on the plan.

Verify actual execution statistics, accessed partition counts, buffer gets, physical reads, and SQL elapsed time. When using bind variables, confirm whether dynamic pruning occurs with actual runtime values.

### 6.5. Do Not Conclude from a Single Node Name

An **Append**, **Partition Iterator**, or **Partition Range** node only indicates plan structure. Always examine executed partition counts, actual rows, loops, buffers/reads, and elapsed time. A query can prune well yet remain slow because the remaining partition is huge or the inner access path is suboptimal.

## 7. Example: Time-Range Queries

### 7.1. Unsuitable Query

Suppose **events** is RANGE-partitioned monthly by **occurred_at**. A report needs data for 2026-02-10:

~~~sql
SELECT COUNT(*)
FROM events
WHERE DATE(occurred_at) = DATE '2026-02-10';
~~~

The predicate applies `DATE` to the column. Pruning capability depends on the engine and partition key expression; in many designs, this phrasing struggles to exploit boundaries directly.

### 7.2. Rewriting as a Half-Open Interval

~~~sql
SELECT COUNT(*)
FROM events
WHERE occurred_at >= TIMESTAMP '2026-02-10 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-02-11 00:00:00';
~~~

The DBMS can determine that only the February partition needs reading. If that monthly partition has a suitable local index, the internal access path can further reduce pages accessed.

### 7.3. Checking Partition Boundaries

Suppose the February partition covers `[2026-02-01, 2026-03-01)`. The following queries span different scopes:

| Predicate | Partitions Likely Needed |
|---|---|
| `occurred_at >= '2026-02-10' AND occurred_at < '2026-02-11'` | February |
| `occurred_at >= '2026-01-31' AND occurred_at < '2026-02-02'` | January and February |
| `occurred_at >= '2026-02-01' AND occurred_at < '2026-04-01'` | February and March |
| No `occurred_at` predicate | Potentially all partitions |

Predicates must be interpreted according to actual data types and timezones. Literals in the table only illustrate boundary behavior.

### 7.4. Checking Tenant Queries as Well

If `tenant_id` is a frequent filter but not the partition key:

~~~sql
SELECT event_id, payload
FROM events
WHERE occurred_at >= :start_time
  AND occurred_at < :end_time
  AND tenant_id = :tenant_id;
~~~

Pruning restricts the month or day. A local index on `tenant_id` can reduce work within each remaining partition. If each partition contains only a small dataset, a sequential scan may still be cheaper than an index lookup; the optimizer decides based on statistics and cost.

## 8. Example: Partition Pruning Through JOINs

### 8.1. Query with Partition Key in Join Condition

Suppose **sales** is partitioned by **sale_date** and **report_periods** holds reporting intervals. Query:

~~~sql
SELECT
    p.period_id,
    SUM(s.amount) AS total_amount
FROM report_periods AS p
JOIN sales AS s
    ON s.sale_date >= p.start_date
   AND s.sale_date < p.end_date
WHERE p.period_id = :period_id
GROUP BY p.period_id;
~~~

If the DBMS can pass `start_date` and `end_date` values into the partitioned table scan, runtime pruning or a parameterized plan may occur. However, this depends on the optimizer and join shape.

If the actual plan accesses every partition of `sales`, consider:

- Filtering `report_periods` first so only a single interval remains.
- Rewriting as a query with explicit bound start/end parameters if the application already knows the interval.
- Checking data types and join expressions.
- Evaluating partition-wise or dynamic pruning if the engine supports it.
- Measuring inner partition scan executions and loops.

### 8.2. High Loop Counts Can Cause Repeated Pruning

If the outer side produces 10,000 rows and each supplies a different time interval, the DBMS may have to determine the partition set repeatedly. If intervals overlap or repeat, iteration overhead can grow.

Inspect `loops` on the partitioned scan branch and how many partitions execute per iteration. Consider merging intervals, deduplicating, or aggregating the outer input before joining if semantics allow.

### 8.3. Partition-Wise Join

Some DBMSs support partition-wise joins when two tables are compatibly partitioned on the join key. The DBMS can then join matching partition pairs individually, reducing intermediate data size and leveraging parallelism.

Eligibility depends on partitioning method, join keys, compatibility, and configuration. Partition-wise join is not synonymous with pruning; one divides the join by partition, while the other eliminates unneeded partitions. Both can appear in the same plan.

## 9. Local Indexes, Global Indexes, and Pruning

### 9.1. Local Indexes

A local index is split or aligned per partition. When a partition is pruned, the DBMS can skip accessing that partition's local index as well.

Typical operational advantages include:

- Easier controlled maintenance or rebuilding of a single partition.
- Dropping/truncating a partition has minimal impact on other partitions' indexes.
- Smaller index size per partition.
- Aligns well with data lifecycle and per-partition load/drop operations.

However, if a query does not prune, the DBMS may have to probe local indexes across many partitions and merge results.

### 9.2. Global Indexes

Some DBMSs support global indexes spanning multiple partitions. A global index can serve lookups on non-partition-key columns without probing every local index, but maintenance cost and availability when partitions are dropped or moved can be more complex.

Not every DBMS supports the same kind of global index or semantics. PostgreSQL partitioned indexes differ from global indexes in certain commercial systems. Read documentation for the exact engine and version.

### 9.3. Pruning Does Not Replace Indexes

After pruning down to one partition, if a query searches for one `customer_id` inside a partition with hundreds of millions of rows, an internal index remains vital. Conversely, if the remaining partition has only a few thousand rows, scanning the entire partition may be cheaper.

Design indexes based on internal partition access paths and read/write workload. Never create a wide index merely because a table is partitioned.

## 10. Reasons Pruning Fails or Becomes Ineffective

### 10.1. Missing Predicate on the Partition Key

This is the most common cause. If partitioned by date while queries filter only by `status`, the DBMS cannot tell which partitions contain that status. All partitions may have to be inspected.

Solutions include adding a time range if business logic allows, redesigning the partition key/subpartitioning, or adding suitable per-partition indexes. Never fabricate artificial time predicates that alter query results.

### 10.2. Functions or Arithmetic on the Column

`DATE(partition_key)`, `YEAR(partition_key)`, `CAST(partition_key AS ...)`, or direct addition/subtraction on the column can prevent pruning. Move calculations to the parameter side and compare directly against the column whenever possible.

### 10.3. Parameter Type Mismatch

Implicit conversion, mismatched collation, or timezone conversion can prevent predicates from matching partition metadata. Use explicit bind types and verify plans with the application's actual database driver.

### 10.4. Overly Broad Predicates

A query spanning 5 years on a monthly-partitioned table may require 60 partitions. Pruning still works correctly, yet cannot eliminate many partitions because the business request genuinely covers a broad range.

Consider bounding query windows, pre-aggregating old data, archiving, or rollups if workload permits. Do not confuse "pruning worked" with "the query is guaranteed cheap."

### 10.5. Complex OR Expressions

An `OR` between the partition key and a non-partition-key column can force the DBMS to retain many partitions. Splitting the query into branches only helps if each branch prunes and deduplication is handled accurately.

### 10.6. Parameters and Generic Plans

A generic plan may not know concrete values at planning time. If the engine does not perform runtime pruning for that query shape, the plan may visit more partitions than needed. Inspect execution plans using prepared statements, not only literals.

### 10.7. Inadequate Statistics

Missing or stale statistics can lead the optimizer to pick poor access paths inside remaining partitions, or misestimate row counts and join order. Update statistics using the DBMS's mechanisms and check parent and per-partition statistics where appropriate.

## 11. Partition Pruning Diagnostic Process

When a query on a partitioned table is slow, follow these steps in order:

1. **Identify the partition key:** column/expression name, data type, RANGE/LIST/HASH method, and boundaries.
2. **Determine query domain:** which values or intervals are actually needed, and how many partitions do they cover?
3. **Inspect predicates:** are comparisons directly on the partition key, or are there functions/casts/`OR`/implicit conversions?
4. **Check prepared statements:** are bind types and runtime values compatible?
5. **Read the execution plan:** how many partitions are listed, pruned, and executed; is pruning static or runtime?
6. **Measure internal access path:** scan vs. index, actual rows, loops, buffers, logical/physical reads.
7. **Check statistics:** estimated rows vs. actual rows across relevant partitions.
8. **Check JOINs:** is there pruning via parameters from the outer input, and does it repeat excessively?
9. **Test one change:** rewrite the predicate, bind the right type, add a suitable index, or bound the range per business rules.
10. **Re-measure:** same dataset, parameters, concurrency, cache policy, and measurement window.
11. **Assess operational impact:** partition count, planning time, maintenance, storage, and write cost.
12. **Verify correctness:** compare results at boundaries, `NULL`s, timezones, and the `DEFAULT` partition.

### 11.1. Quick Diagnostic Reference Table

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| All partitions appear | Missing partition key predicate or unrecognized predicate | Inspect `WHERE`, data types, and partition bounds |
| Only one partition scanned yet query still slow | Large partition or poor internal access path | Inspect indexes, actual rows, buffers, and I/O |
| Literal prunes well, prepared query slow | Different runtime pruning or generic plan behavior | Inspect bind types, plan cache, and actual plan |
| Function on partition key | Predicate not sargable against partition bounds | Rewrite as direct range on column |
| JOIN visits many partitions repeatedly | Runtime pruning driven by outer input with high loops | Inspect loops, outer distinct count, and join order |
| Severe row misestimates | Statistics do not reflect data | Run analyze/statistics update and check histograms |
| Wide query needs many partitions | Business scope is genuinely wide | Business window limits, rollups, or archival if appropriate |

## 12. Before-and-After Measurement

### 12.1. Defining a Representative Workload

The test query suite should include:

- Single-day or single-month queries.
- Queries crossing a boundary between two partitions.
- Multi-month queries.
- Queries without a partition key predicate.
- Equality, `IN`, and `OR` queries.
- Queries using prepared statements/bind parameters.
- Join queries capable of triggering runtime pruning.
- Reporting queries reading most of the data.

A partition pruning benchmark using only narrow queries can exaggerate benefits. Include broad queries as well to see real costs.

### 12.2. Metrics to Record

- Partitions considered, pruned, and executed.
- Actual rows read from each partition.
- Estimated rows and actual rows.
- Loops on partition scans and `JOIN` nodes.
- Buffer hits, logical reads, and physical reads.
- CPU time and elapsed time.
- Temporary I/O and sort/hash spills.
- Planning time and execution time.
- Throughput, p95/p99, timeouts, and concurrency.
- Local/global index sizes and write cost.

### 12.3. Fair Comparison

Before and after a change, keep conditions comparable:

- Same dataset and distribution.
- Same parameters and bind types.
- Same client count and concurrency level.
- Same warm/cold cache policy.
- Same DBMS version and relevant configuration.
- Same measurement window and statistics state.

If you change the partition key, indexes, and query simultaneously, it is hard to tell which change drove the improvement. Isolate changes where possible and save execution plans for comparison.

### 12.4. Illustrative Results Example

Suppose **events** has 36 monthly partitions:

| Metric | Before | After |
|---|---:|---:|
| Partitions accessed | 36 | 1 |
| Rows read | 18,000,000 | 520,000 |
| Shared/logical reads | 145,000 | 8,400 |
| p95 | 2,800 ms | 240 ms |
| CPU time | 1,900 ms | 170 ms |

Before the change, the query used `DATE(occurred_at) = ...` and the plan could not eliminate partitions. After the change, the predicate was rewritten as a half-open interval directly on `occurred_at`. These numbers are illustrative; actual results depend on partition sizes, indexes, caching, and concurrent load.

If p95 remains high even after pruning down to a single partition, continue analyzing the access path and pages read inside that partition. Do not stop investigating simply because the partition count dropped.

## 13. Common Mistakes

**Assuming partitioning makes every query fast.**  
If a query does not filter on the partition key, the DBMS may have to access every partition.

**Assuming pruning replaces indexes.**  
Pruning eliminates partitions; indexes locate rows inside the remaining partitions.

**Wrapping the partition key in a function for convenience.**  
Functions can block direct comparison against partition bounds. Use column ranges where appropriate.

**Using BETWEEN for consecutive time ranges without accounting for sub-second tails.**  
Half-open intervals prevent omissions and duplicates at boundaries.

**Binding parameters with the wrong type.**  
Implicit casts or timezone conversions can alter predicates and pruning eligibility.

**Testing only with literals.**  
Applications typically use prepared statements. Measure with the actual driver and bind types.

**Confusing pruning with partition-wise joins.**  
Pruning eliminates partitions; partition-wise join changes how joins execute across compatible partition pairs.

**Creating too many partitions.**  
High partition counts inflate metadata, planning time, and operational overhead even when individual queries prune well.

**Checking partition count without checking page reads.**  
A single remaining partition can still be massive and require scanning lots of data.

**Relying on an estimated execution plan.**  
Inspect the actual plan, runtime pruning, loops, buffers, and actual row counts.

**Adding artificial time filters to force pruning.**  
Predicates must obey business correctness. Incorrect predicates silently drop required rows.

## 14. Partitioned Query Review Template

| Item | Details to Record |
|---|---|
| Table | Parent table name, partition count, and sizes |
| Partition key | Column/expression, data type, RANGE/LIST/HASH |
| Predicate | Direct conditions, bind types, and value intervals |
| Scope | Number of partitions potentially matching bounds |
| Pruning | Plan-time or runtime; partitions pruned vs. executed |
| Access path | Scan/index inside each partition |
| Cardinality | Estimated rows, actual rows, and loops |
| I/O | Buffers/logical reads/physical reads |
| Join | Whether runtime pruning or partition-wise join applies |
| Cost | Planning, execution, CPU, temp I/O, p95/p99 |
| Write impact | Index maintenance, partition maintenance, and storage |
| Conclusion | Which changes show verified gains and remaining limitations |

Example of an evidence-based conclusion:

"The `events` table is partitioned monthly on `occurred_at`. The single-day reporting query used `DATE(occurred_at)`, causing the plan to access multiple partitions. Rewriting it as a `[start, end)` interval with timestamp bind parameters caused the plan to execute only one partition. Logical reads and p95 dropped under the test workload. Queries filtering solely on `tenant_id` still examine multiple partitions; evaluate local indexes or adjusting query requirements per business needs."

## 15. Conclusion

Partition pruning enables the DBMS to eliminate partitions that cannot contain requested rows based on the partition key and declared boundaries. For this mechanism to work effectively, predicates must clearly express the value domain on the partition key, use compatible data types, and avoid unnecessary transformations on the column. For time-series data, half-open intervals are usually the clearest and safest boundary formulation.

Pruning can occur at plan time or execution time, including cases with bind parameters and certain `JOIN`s if supported by the DBMS. PostgreSQL, SQL Server, MySQL, and Oracle display partition elimination differently; always read the actual execution plan and metrics of the specific engine. After eliminating partitions, still evaluate indexes and access paths inside the remaining data.

A change is only confirmed when accessed partition counts, pages read, latency, and CPU/I/O load improve under a representative workload while query results remain complete and accurate across data boundaries.

## Self-Check Questions

1. How does partition pruning differ from an index seek in scope and purpose?
2. Why do predicates directly on the partition key generally make pruning easier?
3. What issue does the half-open interval `[start, end)` solve when querying by date?
4. How can functions like `DATE` or `YEAR` on a partition column affect pruning?
5. How do RANGE, LIST, and HASH partitioning differ in the predicate shapes that can prune partitions?
6. Why might a query filtering only on `tenant_id` access all partitions if the table is partitioned by time?
7. How do static pruning and runtime pruning differ regarding when partitions are determined?
8. How should prepared statements be tested to confirm pruning with bind parameters?
9. Is partition-wise join synonymous with partition pruning?
10. Why can a query reduced to a single partition still be slow?
11. What signs should you inspect in PostgreSQL, SQL Server, MySQL, or Oracle to confirm partition elimination?
12. Draft a benchmark plan for a daily query before and after rewriting its predicate, including a query crossing a month boundary and a query using prepared statements.

When reviewing a query on a partitioned table, ask: what is the partition key, what value domain does the predicate express, how many partitions does the DBMS actually execute, and how much work does the access path inside each partition perform? Those questions determine whether pruning delivers real-world benefit.
