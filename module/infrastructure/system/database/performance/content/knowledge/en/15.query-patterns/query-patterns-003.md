# UNION and UNION ALL: Deduplication, Ordering, and Cost

## 1. When Do You Need to Combine Multiple Result Sets?

In a database application, a request may need data from multiple source groups: active orders and archived orders, events from multiple table types, records across multiple tenants, or results from queries with different conditions. SQL provides set operations to combine results of multiple `SELECT` statements. The two most commonly used operations are `UNION` and `UNION ALL`.

The most important difference lies in how duplicate rows are handled. `UNION` removes duplicate rows from the combined result; `UNION ALL` retains every occurrence of every row. Because deduplication may require sorting or hashing over the entire dataset, the two forms have different CPU, memory, temp I/O, and execution time costs.

In database performance optimization, choosing the right operation requires understanding what a row represents, whether branches can return identical data, comparison rules for data types and NULLs, result ordering, and how the optimizer executes each branch. Choosing `UNION ALL` merely because it is usually faster can introduce duplicate records into the result; using `UNION` when deduplication is unnecessary creates needless work.

This lesson covers the semantics of both operations, common execution structures, effects of data types and row width, placing filters and limits inside individual branches, cases for replacing `OR` with multiple branches, result ordering, recursive CTEs, and the measurement verification workflow. Operator names in execution plans and physical strategies vary by DBMS; read the actual plan of the platform you are running.

## 2. Semantics: UNION Deduplicates, UNION ALL Retains All Rows

### 2.1. SQL Typically Processes Data Under Bag Semantics

In set theory, an element appears only once. However, ordinary SQL query results can contain multiple identical rows. This model is commonly called bag or multiset semantics: each row can appear with a certain count (multiplicity).

For example, the `online_orders` table has two rows with the same projected values and the `store_orders` table has one identical row:

```sql
SELECT customer_id, status
FROM online_orders

UNION ALL

SELECT customer_id, status
FROM store_orders;
```

If all three rows are `(42, 'PAID')`, the `UNION ALL` result has three occurrences of that row. If replaced with `UNION`, the result has only one row `(42, 'PAID')`.

| Operation | Handling | Multiplicity of a row in the result |
|---|---|---|
| `UNION ALL` | Concatenates all rows from branches | Sum of occurrences across all branches |
| `UNION` | Concatenates and removes duplicate rows | Once if the row appears in at least one branch |

This can be expressed concisely with formulas. If a row `r` appears `m` times in branch A and `n` times in branch B, then:

\[
\operatorname{count}_{A\ UNION\ ALL\ B}(r)=m+n
\]

\[
\operatorname{count}_{A\ UNION\ B}(r)=
\begin{cases}
1 & \text{if } m+n > 0\\
0 & \text{if } m+n = 0
\end{cases}
\]

`UNION` does not only deduplicate between two branches; it also removes rows repeated multiple times within each branch itself.

### 2.2. Concrete Result Example

Suppose two branches return:

| Branch A | Branch B |
|---|---|
| (10, 'PAID') | (10, 'PAID') |
| (11, 'OPEN') | (12, 'PAID') |
| (11, 'OPEN') | (12, 'PAID') |

The `UNION ALL` result has six rows: two occurrences of `(10, 'PAID')`, two occurrences of `(11, 'OPEN')`, and two occurrences of `(12, 'PAID')`. The `UNION` result has three distinct rows: `(10, 'PAID')`, `(11, 'OPEN')`, and `(12, 'PAID')`.

Important point: `UNION` compares all selected columns according to set-operation equivalence rules. It does not automatically understand business keys. If two records have the same `customer_id` but different `status`, they are not duplicate rows when the query selects both columns.

### 2.3. Deduplicating by Row or by Business Key?

Suppose the requirement is to get each customer once, regardless of order status. The following query does not guarantee each customer appears only once:

```sql
SELECT customer_id, status
FROM online_orders
UNION
SELECT customer_id, status
FROM store_orders;
```

If customer 42 has both `PAID` and `OPEN` statuses, the two rows still differ. `UNION` only removes rows that are identical across both `customer_id` and `status`.

If you need one row per customer, you must define a rule for choosing the status or aggregating—for example, prioritizing the latest status using `ROW_NUMBER`, `MAX` per business rules, or another aggregate. Do not use `UNION` as a general substitute for `GROUP BY` or `DISTINCT ON`.

### 2.4. NULL in Deduplication

In ordinary comparison predicates, `NULL = NULL` does not return TRUE; it evaluates to UNKNOWN. However, in the deduplication step of `UNION` (as well as `DISTINCT`), rows with NULL in the same positions and equivalent remaining values are treated as duplicates under SQL's duplicate elimination rules.

Example:

```sql
SELECT CAST(NULL AS INTEGER) AS region_id, 'UNKNOWN' AS label
UNION
SELECT CAST(NULL AS INTEGER), 'UNKNOWN';
```

The result has only one row. With `UNION ALL`, both occurrences are retained. Therefore, do not infer deduplication semantics from `NULL = NULL` comparisons in `WHERE`.

## 3. Compatibility Conditions Between Branches

### 3.1. Column Count and Column Position

Every branch of `UNION` or `UNION ALL` must return the same number of columns. Columns are matched by position, not by alias name. Therefore, column order must be consistent.

```sql
-- Semantically wrong if the two branches order columns differently
SELECT order_id, customer_id
FROM online_orders
UNION ALL
SELECT customer_id, order_id
FROM store_orders;
```

The query may still be valid if types are compatible, yet the meaning of the two columns is swapped. List columns explicitly and keep the exact same order across all branches. Avoid `SELECT *` because schema or column-order changes can silently alter results.

### 3.2. Common Data Types and Implicit Conversion

Corresponding columns must have compatible types. The DBMS may determine a common result type via type precedence rules and insert implicit conversions. If one branch returns `INTEGER` and another returns `BIGINT`, the result type may be promoted to the wider type. With strings, decimals, datetimes, or specialized types, rules can be more complex.

For example, express types explicitly when needed:

```sql
SELECT order_id, CAST(created_at AS TIMESTAMP) AS event_time
FROM online_orders

UNION ALL

SELECT order_id, archived_at AS event_time
FROM archived_orders;
```

Type casting must preserve domain and precision. Do not cast `DECIMAL` to `FLOAT` if the business requires decimal precision; do not convert a timezone-aware timestamp to a timezone-naive type if doing so shifts the instant in time; do not arbitrarily cast numeric keys to strings.

Conversions on a branch's output expressions do not necessarily disable indexes in table access predicates, though they can increase CPU, affect row width, and influence comparison types during deduplication. Inspect each branch's plan and output data types.

### 3.3. Collation and String Comparison

For string columns, branches must have compatible collations per DBMS rules. Collation affects character comparison, case sensitivity, accents, and sort order. Two strings with different bytes can still be treated as equivalent under a case-insensitive or accent-insensitive collation.

For example, if one branch returns `ABC` and another returns `abc`, `UNION` may treat them as duplicates under a case-insensitive collation, whereas they may not be duplicates under a case-sensitive or binary collation. When normalization is needed, choose an explicit collation or conversion expression and ensure it matches business requirements.

### 3.4. Result Column Names

In many DBMSs, column names of the combined result set are taken from the select list of the first branch. Aliases in later branches do not change the overall result column names. When using a final `ORDER BY` by column name, place clear aliases in the first branch and check the engine's syntax.

## 4. Common Execution Strategies

### 4.1. UNION ALL: Concatenating Branches

Logically, `UNION ALL` only needs to feed rows from each branch into a single result stream. The plan may use an operator named `Append`, `Concatenate`, `Union All`, `Concatenation`, or an equivalent operator. Branches may execute sequentially, in parallel, or however the optimizer chooses.

Because no deduplication is required, `UNION ALL` typically avoids a sort/hash step over the entire result. If the branches filter well and return only needed columns, the system can stream rows with low additional overhead.

That does not mean `UNION ALL` is always free or always fast. Each branch may still need large scans, joins, sorts, aggregates, type conversions, or storage access. If one branch is very slow, overall completion time can be dominated by that branch. Under parallel execution, CPU, I/O, and memory contention can diminish gains.

### 4.2. UNION: Concatenating and Deduplicating

To execute `UNION`, the engine must determine which rows are equivalent across all result columns. Common physical strategies include:

- **Sort and unique:** sort rows by all result columns, then eliminate adjacent identical rows.
- **Hash-based duplicate elimination:** compute a hash over result columns, keep one representative per hash key, and resolve collisions via full comparison.
- **Other strategies or equivalent transformations:** depending on the engine, pre-sorted data, partitioning, and parallelism capabilities.

Illustration of a plan shape:

```text
             Sort / Hash Aggregate / Unique
                         ^
                         |
                   UNION DISTINCT
                    /          \
             Scan branch A   Scan branch B
```

Actual operator names may differ. In some execution plans, `UNION` appears as `Concatenation` below and `Sort (Distinct Sort)` above; in other systems it may be `HashAggregate`, `Unique`, or a specialized operator.

### 4.3. Cost of Sort or Hash

Deduplication must process the combined row set. Cost increases with row count and row width because the engine must compare or hash participating columns. If data does not fit in memory, a sort may spill into temporary runs; a hash may partition into batches or use temporary storage. That introduces additional I/O, CPU, and latency.

If two branches return millions of wide rows in total, yet only a small fraction remains after deduplication, the distinct step still has to process the large input. Dropping unnecessary columns, filtering safely inside each branch, and reducing data before combining can make the deduplication step lighter.

You cannot conclude that sort is always slower than hash or vice versa. The chosen strategy depends on cardinality, row width, existing order, memory, statistics, and the engine. Read the actual plan and spill metrics.

## 5. How Row Width Affects UNION

Suppose you need to combine order IDs and statuses, yet the query also fetches a long description column, JSON, or a large payload. `UNION` must compare the entire column list, so wide rows increase memory, bandwidth, and sort/hash cost.

```sql
-- Carrying large payload even though it is not needed in the result
SELECT order_id, status, raw_payload
FROM live_events
UNION
SELECT order_id, status, raw_payload
FROM archived_events;
```

If the business only needs ID and status:

```sql
SELECT order_id, status
FROM live_events
UNION
SELECT order_id, status
FROM archived_events;
```

The two queries have different semantics because the criteria for defining duplicate rows differ. Only drop `raw_payload` if the desired result truly distinguishes rows solely by `order_id` and `status`. If payload is part of the record definition, removing it causes rows with different payloads to collapse into one.

Projection pushdown is only valid when omitted columns are not needed for filters, joins, duplicate definitions, or output results. When `UNION` deduplicates, the column list itself is part of the comparison rule.

## 6. Result Ordering: UNION Does Not Guarantee ORDER BY

### 6.1. No Default Ordering

Do not rely on branch order or physical scan order to interpret the output of `UNION` or `UNION ALL`. Even if one run returns all rows from branch A followed by branch B, a different plan, parallel execution, index change, or engine version can return a different order.

If the application requires deterministic ordering, place `ORDER BY` at the end of the entire combined expression:

```sql
SELECT order_id, created_at
FROM live_orders

UNION ALL

SELECT order_id, created_at
FROM archived_orders
ORDER BY created_at DESC, order_id DESC;
```

The final `ORDER BY` sorts the combined result set. The secondary key `order_id` makes ordering more deterministic when multiple rows share the same `created_at`, assuming that key distinguishes rows in the result.

### 6.2. ORDER BY Within Individual Branches

Ordinarily, `ORDER BY` placed inside a single branch of a set operation does not determine the final order of the overall result. If you need to limit or sort internally per branch, wrap the branch in a subquery/CTE per your DBMS syntax, then place a final `ORDER BY` if global ordering is required.

Example fetching the 100 latest events from each source and combining them:

```sql
WITH recent_live AS (
    SELECT event_id, event_time, event_type
    FROM live_events
    ORDER BY event_time DESC, event_id DESC
    FETCH FIRST 100 ROWS ONLY
),
recent_archive AS (
    SELECT event_id, event_time, event_type
    FROM archived_events
    ORDER BY event_time DESC, event_id DESC
    FETCH FIRST 100 ROWS ONLY
)
SELECT event_id, event_time, event_type
FROM recent_live
UNION ALL
SELECT event_id, event_time, event_type
FROM recent_archive
ORDER BY event_time DESC, event_id DESC
FETCH FIRST 100 ROWS ONLY;
```

The two limits inside the CTEs select at most 100 rows per source; the final limit selects the 100 latest rows across both sources. If you omit the final `ORDER BY`, global ordering is not guaranteed. `FETCH FIRST` syntax and using `ORDER BY` inside CTEs may vary by engine.

### 6.3. Ordering and Sort Cost

A final `ORDER BY` may require sorting the entire combined result, even when using `UNION ALL`. If the application does not need ordering, do not add a sort just to make results "look consistent". If ordering is needed and only top-N is taken, some engines can use a top-N sort or leverage index order; check the plan.

If input branches already have compatible ordering, the engine may use a merge strategy or reduce sort work in certain cases. Still, never rely on implicit branch order; only an `ORDER BY` at the scope requiring guaranteed order creates an ordering contract for the application.

## 7. When to Choose UNION ALL?

### 7.1. Branches Are Guaranteed Disjoint

If business conditions prove that two branches cannot return the same row under the result definition, `UNION ALL` is usually appropriate. For example, data split into two non-overlapping time ranges:

```sql
SELECT event_id, event_time, event_type
FROM events_2025
WHERE event_time >= TIMESTAMP '2025-01-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-01-01 00:00:00'

UNION ALL

SELECT event_id, event_time, event_type
FROM events_2026
WHERE event_time >= TIMESTAMP '2026-01-01 00:00:00'
  AND event_time <  TIMESTAMP '2027-01-01 00:00:00';
```

If the two tables genuinely hold non-overlapping data ranges and the projected keys/values do not introduce unintended duplicates, there is no need to pay the deduplication cost. Disjointness must be guaranteed by storage design or data constraints, not merely assumed by the query author.

### 7.2. Sources Represent Independent Occurrences

Some cases require preserving every event, even when selected column values happen to match. For example, two transaction occurrences with the same `account_id`, `event_type`, and rounded timestamp are still two distinct events. `UNION ALL` preserves true multiplicity; `UNION` would collapse them if output columns match.

If events must be distinguished, include an event key or source identifier in the result. Even with `UNION ALL`, selecting explicit identifying columns helps downstream processing behave correctly.

### 7.3. Data Is Already Unique by Constraint

If each branch has a unique key and key domains across branches do not overlap, `UNION ALL` can avoid unnecessary distinct work when the output column list includes that key or has an equivalent guarantee that no two output rows are identical. If you omit the key from the projection, two different records can still become two identical rows across the remaining columns. Verify unique constraints, partition boundaries, tenant IDs, or time conditions truly guarantee no duplicates for the exact result column list. Simply looking at table names like `current` and `archive` is not sufficient proof.

## 8. When Is UNION Needed?

Use `UNION` when the business requirement is a set of distinct rows across the exact selected column list, or when branches can overlap and duplicates must be removed.

For example, a list of active region codes drawn from multiple sources, where each `(region_code, region_name)` pair must be returned only once:

```sql
SELECT region_code, region_name
FROM active_customers

UNION

SELECT region_code, region_name
FROM active_suppliers;
```

If a region appears in both sources, the result keeps only one identical row. Confirm that deduplicating on both code and name matches business rules. If names can differ in formatting or under a case-insensitive collation, define normalization rules beforehand.

`UNION` is also useful when multiple branches can produce the same row due to internal duplicate data. However, if the actual goal is selecting one representative record per key and preferring the newest record, `UNION` is insufficient because it does not pick rows by timestamp or priority. Use window functions or aggregates with deterministic rules.

## 9. Replacing OR with Multiple UNION Branches: Benefits and Risks

### 9.1. When Independent Conditions Have Different Access Paths

An `OR` condition across two columns can cause the optimizer to choose a scan or a bitmap/index-combination strategy. In some situations, splitting into two branches helps each branch use its own index:

```sql
SELECT customer_id, email, phone
FROM customers
WHERE email = :email

UNION

SELECT customer_id, email, phone
FROM customers
WHERE phone = :phone;
```

Each branch can use the index on `email` or `phone`. `UNION` ensures a customer matching both conditions appears only once if all result columns match.

However, this is not automatically better than `OR`. The optimizer may already handle `OR` efficiently via bitmap OR, index merge, or another access path. Splitting branches can cause the table to be read twice, increasing I/O or creating an expensive distinct step.

### 9.2. UNION ALL Can Duplicate Results

If you replace `UNION` with `UNION ALL`, a customer matching both email and phone will appear twice. That is only right if the application wants to keep two occurrences corresponding to the two conditions. If the requirement is one row per customer, `UNION ALL` alters the result.

You can write mutually exclusive branches to use `UNION ALL`:

```sql
SELECT customer_id, email, phone
FROM customers
WHERE email = :email

UNION ALL

SELECT customer_id, email, phone
FROM customers
WHERE phone = :phone
  AND (email <> :email OR email IS NULL);
```

This example assumes `:email` is non-NULL. The exclusion predicate in the second branch must be carefully designed for NULL semantics and comparison types. With a nullable column, `email <> :email` alone fails to keep NULL rows because the result is UNKNOWN; adding `OR email IS NULL` keeps rows with NULL email when the email parameter is non-NULL. If the parameter can be NULL, write the condition per business NULL rules or keep the original `OR` query. If collations, parameter types, or normalization rules differ, verify that the two branches are genuinely disjoint.

In many cases, keeping `OR` is easier to read and lower risk. Only split branches after execution plans demonstrate a benefit and the rewrite is proven equivalent.

### 9.3. Comparing Before and After Results

When replacing `OR` with `UNION` or `UNION ALL`, check:

1. Can a single row satisfy multiple conditions simultaneously?
2. Is duplicate definition based on all output columns or a business key?
3. Are there NULLs in columns participating in exclusion predicates?
4. Do the branches share the same types and collation?
5. Does each branch use indexes effectively or re-read the same data?
6. Does the distinct step increase CPU, memory grant, or temp I/O?

## 10. Pushing Conditions into Each Branch

### 10.1. Filtering Before Combining

If each source has its own conditions, place filters inside the respective branches to reduce input row counts:

```sql
SELECT event_id, event_time, event_type
FROM live_events
WHERE event_time >= :from_time
  AND event_time <  :to_time
  AND severity >= :minimum_severity

UNION ALL

SELECT event_id, event_time, event_type
FROM archived_events
WHERE event_time >= :from_time
  AND event_time <  :to_time
  AND severity >= :minimum_severity;
```

Each branch can use its own index or partition pruning. If the optimizer can push a shared outer filter down into both branches, it may do so automatically; writing filters explicitly inside each branch also makes the filter scope clear to readers.

### 10.2. Shared Conditions and Branch-Specific Conditions

A query can combine shared outer conditions with branch-specific conditions. However, if an outer predicate only references output columns and can be pushed down safely, the engine may perform pushdown. Inspect the execution plan rather than duplicating predicates mechanically.

If conditions are written differently across two branches, ensure they are equivalent in type, timezone, collation, and NULL behavior. For example, filtering dates in application timezone in one branch and session timezone in another can yield inconsistent results.

### 10.3. Per-Branch Limits and Global Limits

There are two distinct requirements:

- Take at most N rows from each source and then combine.
- Combine all sources and then take the top N rows across the entire result.

The first requirement needs limits per branch; the second needs a limit at the outer layer after global ordering. You can use top-N per branch as a data-reduction step when proven to supply enough candidate rows, but it must have deterministic `ORDER BY` and still needs the global top-N step.

## 11. UNION ALL with Partitions, Archives, and Multiple Sources

### 11.1. Partitioned Tables

Some systems represent partitioned data via scan branches and append/concatenate operators. When a query spans multiple partitions, the engine can read the matching partitions and combine rows. Partition pruning skips irrelevant partitions based on partitioning predicates.

If partitions are designed to be disjoint by partition key, `UNION ALL` naturally reflects concatenating data. If a query manually writes multiple branches instead of a partitioned table, ensure branch conditions do not overlap or intentionally preserve duplicates per business requirements.

### 11.2. Current Tables and Archive Tables

A common pattern stores recent data in a `events_current` table and older data in `events_archive`. A unified query can use `UNION ALL`:

```sql
SELECT event_id, event_time, payload_type
FROM events_current
WHERE event_time >= :from_time
  AND event_time <  :to_time

UNION ALL

SELECT event_id, event_time, payload_type
FROM events_archive
WHERE event_time >= :from_time
  AND event_time <  :to_time;
```

The critical requirement is that the archiving process must prevent the same event from existing simultaneously in both tables if the application does not want duplicate occurrences. If data movement is non-atomic or has an overlap window, you need a unique identifier key and explicit deduplication rules.

### 11.3. Multiple Databases or Federated Sources

In systems spanning multiple databases, `UNION ALL` can combine results from multiple sources. Costs can include network transfer, remote execution, serialization, and latency skew across sources. Pushing filters down and projecting only required columns at remote sources reduces data transferred back to the coordinator.

If `UNION` is required, deduplication may have to occur after data from sources is transferred to one location, creating substantial network and memory overhead. Check whether distinct can be pushed down to each source, keeping in mind that local deduplication alone is insufficient to deduplicate across sources.

## 12. UNION in Recursive CTEs

A recursive CTE typically uses one anchor branch and one recursive branch. Depending on DBMS and syntax, the combining operator can be `UNION` or `UNION ALL`.

- `UNION ALL` keeps every row generated across iterations. If relations contain cycles and lack a termination condition or cycle detection mechanism, recursion can run too long or hit recursion limits.
- `UNION` eliminates duplicate rows across the entire CTE column list, which can help avoid revisiting an already-seen state if the repeated row is completely identical.

Conceptual example finding reachable nodes in a graph:

```sql
WITH RECURSIVE reachable(node_id) AS (
    SELECT :start_node
    UNION
    SELECT e.to_node
    FROM edges AS e
    JOIN reachable AS r
      ON e.from_node = r.node_id
)
SELECT node_id
FROM reachable;
```

Because the CTE contains only `node_id`, `UNION` can eliminate an already-discovered node, allowing the process to terminate when the node set reaches a fixed point in DBMSs supporting these semantics. If you add `depth` or `path` to the column list, the same `node_id` at different depths is no longer a duplicate row. In that case `UNION` does not automatically prevent cycles.

For recursive queries, explicitly design termination conditions, depth limits, a visited set, or `CYCLE` syntax if supported by the DBMS. Do not rely on `UNION` as a general anti-cycle mechanism for every recursive CTE.

## 13. Related Set Operations

SQL also provides `INTERSECT` to retrieve rows appearing in both results and `EXCEPT`/`MINUS` to retrieve rows present in the left branch but absent from the right branch. These operations typically have deduplicating semantics by default; some DBMSs support an `ALL` variant to preserve multiplicity per specific rules.

| Operation | Conceptual meaning | Business question |
|---|---|---|
| `UNION` | Union of two results, removing duplicate rows | Is a set of unique rows needed? |
| `UNION ALL` | Concatenation of all occurrences | Should multiplicity from each source be preserved? |
| `INTERSECT` | Common rows across results | Is the intersection of two datasets needed? |
| `EXCEPT`/`MINUS` | Rows present on the left but missing on the right | Are differences or missing records needed? |

Syntax names and `ALL` support vary by DBMS. These operations can also require sort/hash or equivalent strategies to compare rows. Choose based on data meaning first, then measure cost.

## 14. Workflow for Choosing UNION or UNION ALL

1. **Define what one row means.** Does one row represent an event, physical record, customer, business key, or value pair?
2. **Determine desired multiplicity.** If the same value appears from multiple sources, keep all occurrences or only one?
3. **Inspect data domains across branches.** Do partitions, time ranges, tenants, or keys guarantee non-overlap?
4. **Check the column list.** Do branches have the same column count, order, and compatible types? Is the column list truly the criterion defining duplicates?
5. **Check NULLs and collations.** What comparison rules apply to NULLs or strings? Does deduplication align with requirements?
6. **Choose the operation by semantics.** Use `UNION ALL` when all occurrences must be kept; use `UNION` when duplicates across the entire projection must be removed.
7. **Place filters in the right branches.** Filter early and project only needed columns when transformations preserve results.
8. **Place ordering at the right scope.** If global order is needed, use `ORDER BY` after the set operation and add a tie-breaker for determinism.
9. **Read the execution plan.** Look for Concatenate/Append, Sort Distinct, HashAggregate, Unique, remote scans, memory grants, and spills.
10. **Measure and reconcile results.** Compare actual rows, CPU, elapsed time, logical/physical reads, temp I/O, and row multiplicity.

## 15. Measuring Performance and Reading Execution Plans

### 15.1. Metrics to Collect

| Metric | What to observe |
|---|---|
| Estimated rows and actual rows per branch | Did the optimizer accurately estimate the scale of each source? |
| Rows before and after distinct | How many rows are eliminated and what is the duplicate ratio? |
| Row width | Are result columns wider than necessary? |
| Sort/hash operator | Does `UNION` use sort, hash, or another strategy? |
| Memory grant/peak memory | How much memory does the deduplication step require? |
| Temp read/write or spill | Does sort/hash exceed memory and use temporary space? |
| Logical/physical reads | How many pages do branches read and are there cache hits? |
| CPU and elapsed time | How do compute cost and completion time change? |
| Network bytes | Is excessive data transferred from remote sources? |

### 15.2. Controlled Comparisons

When evaluating `UNION` and `UNION ALL`, use identical data, parameters, load levels, cache states, and column lists. The two statements can return different results, so never compare speed if semantics are not equivalent.

If data truly has no duplicates and both queries yield identical results, you can measure both to observe distinct overhead. If data has duplicates and the requirement is deduplication, `UNION ALL` is not a valid baseline unless paired with an equivalent deduplication step. Verify multiplicity by grouping over all output columns and counting occurrences, or using an appropriate result-diff check.

### 15.3. Reading Signals in the Plan

- `Append`, `Concatenate`, or `Union All` typically indicate branches are combined without global distinct.
- `Sort` with distinct/unique mode indicates the engine is sorting to eliminate duplicates.
- `HashAggregate`, `Hash Match (Aggregate)`, or `Unique` can represent keeping one representative per distinct row.
- `Sort spill`, increasing hash batches, or temp I/O indicate insufficient memory or inaccurate estimates.
- Unusually large row counts in individual branches may signal unpushed filters or stale statistics.

Operator names are only clues; check properties, actual rows, loops, memory, and I/O per the engine's exact definitions.

## 16. Practical Example: Combining Current and Archived Transactions

Suppose an application displays transaction history from a current table and an archive table. Both tables share the same structure and `transaction_id` is guaranteed globally unique. The archive job deletes records from the current table only after they have been durably written to the archive.

The query can use:

```sql
SELECT transaction_id, account_id, occurred_at, amount
FROM current_transactions
WHERE account_id = :account_id
  AND occurred_at >= :from_time
  AND occurred_at <  :to_time

UNION ALL

SELECT transaction_id, account_id, occurred_at, amount
FROM archived_transactions
WHERE account_id = :account_id
  AND occurred_at >= :from_time
  AND occurred_at <  :to_time

ORDER BY occurred_at DESC, transaction_id DESC;
```

`UNION ALL` is appropriate if the archiving process genuinely guarantees a transaction resides in only one source within the read scope. Both branches filter on account and time to reduce data; only columns needed by the application are selected. The final `ORDER BY` guarantees global order, with `transaction_id` as a tie-breaker.

If during archiving there is a window where a record exists in both tables, `UNION ALL` can return it twice. There are three ways to handle this depending on requirements:

1. Design atomic data movement or an ownership status so queries only read one copy.
2. Use `UNION` if all row columns are identical and the requirement is removing duplicate rows across the entire projection.
3. Use the `transaction_id` key and a source/version priority rule to select one representative record, such as `ROW_NUMBER` by update timestamp.

Do not assume `UNION` is the right fix for archive overlap. If two records share `transaction_id` yet differ in `amount` or `occurred_at`, `UNION` keeps both because they are not identical rows. In that case, conflict resolution by business key is required.

## 17. Common Mistakes

- **Using `UNION` out of habit:** forces sort/hash distinct even when branches are disjoint and all rows should be kept.
- **Using `UNION ALL` just for speed:** can produce duplicate results when branches overlap or contain internal duplicates.
- **Misunderstanding key-based deduplication:** `UNION` compares all output columns, not business keys.
- **Using `SELECT *`:** can misalign column order, alter result types, and force distinct to process wide rows.
- **Ignoring type conversions:** branches with differing types can trigger casts, precision loss, or comparison bugs.
- **Ignoring collation:** strings with different bytes may be treated as equal or distinct depending on comparison rules.
- **Assuming NULL = NULL:** deduplication handles NULLs under its own rules, unlike ordinary equality predicates.
- **Relying on branch order:** without a final `ORDER BY`, result order is not guaranteed.
- **Placing LIMIT at the wrong scope:** per-branch top-N and global top-N are different requirements.
- **Replacing OR with UNION ALL without checking overlap:** a row matching both conditions can appear twice.
- **Using UNION to resolve archive conflicts:** rows differing in any column are still retained.
- **Treating recursive CTEs with UNION as always cycle-safe:** if depth/path columns change, repeated rows will not be eliminated.
- **Measuring duration only:** ignoring eliminated row counts, memory grants, spills, CPU, and I/O of the distinct step.

## 18. Self-Check Exercises

**Exercise 1.** Branch A returns `(1, 'PAID')` twice; branch B returns `(1, 'PAID')` once and `(2, 'OPEN')` once. How many rows do `UNION ALL` and `UNION` return?

*Hint:* `UNION ALL` returns four rows. `UNION` returns two distinct rows because it removes all duplicate occurrences across both columns.

**Exercise 2.** You need to combine events from a current table and an archive table. Why must you verify the archiving process before choosing `UNION ALL`?

*Hint:* During data movement, the same event may exist in both tables. If each event is required only once, you must ensure disjoint data domains or a key-based record selection mechanism.

**Exercise 3.** Two branches return the same `customer_id` but different `status`. Does `UNION` merge them into one row?

*Hint:* No. The full rows differ because `status` differs. If one row per customer is needed, define a key-based selection or aggregation rule.

**Exercise 4.** A query uses `UNION ALL` to replace `WHERE email = :email OR phone = :phone`. When can a user appear twice?

*Hint:* When the same row satisfies both conditions. Use `UNION` or design mutually exclusive branches if semantics require each row once; then measure cost.

**Exercise 5.** The execution plan for `UNION` shows a distinct sort and heavy temporary writes. What will you investigate?

*Hint:* Check input row counts and row width, duplicate ratio, which columns are truly needed to identify duplicates, early filtering/projection opportunities, memory grants, spills, statistics, and whether the business truly requires deduplication.

**Exercise 6.** Why is `ORDER BY` in the first branch insufficient to guarantee the combined result is sorted?

*Hint:* Set operations do not guarantee output order. Place `ORDER BY` at the end of the combined expression and add a tie-breaker for deterministic ordering.

## 19. Takeaways for Optimization

`UNION ALL` concatenates all occurrences and usually avoids deduplication work; `UNION` returns unique rows across the entire column list, which may require sorting or hashing over the combined result set. The right decision starts with semantics: should duplicate rows be kept, can branches overlap, and is a row defined by the full projection or by a business key?

Align column counts, order, and types across branches; watch out for NULLs, collations, and implicit conversions; filter and project early when safe; and place `ORDER BY` at the end if global order is needed. Then read the execution plan and measure row counts, width, CPU, memory, spills, I/O, and duration. Choose the faster operation only when results preserve the exact multiplicity and meaning required by the application.
