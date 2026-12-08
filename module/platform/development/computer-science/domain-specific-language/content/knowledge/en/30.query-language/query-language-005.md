# Grouping and Aggregation

In a Domain-Specific Language for Queries, users often need to view data at a summary level rather than reading individual records one by one. For instance, instead of listing every order, they want to know monthly revenue, order counts by status, customer counts by region, or average prices by product category. **Grouping and aggregation** are two core operations for transforming detailed records into meaningful groups and computing a summary value for each group.

Grouping partitions records into subsets sharing the same values across one or more keys. Aggregation applies a function to the records or values within each group, such as counting, summing, averaging, or finding the minimum or maximum. In a query DSL, these two operations are typically expressed using clauses similar to `GROUP BY` and aggregate functions such as `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`.

A well-designed DSL must precisely define grouping keys, result types, null handling, empty groups, result ordering, pre- and post-aggregation filter conditions, and resource limits. These rules must stay consistent across the parser, type checker, query planner, and execution engine so that any given query always has unambiguous meaning.

## 1. What Are Grouping and Aggregation?

Suppose we have a set of orders:

| order_id | region | status | amount |
|---|---|---|---:|
| O-101 | North | paid | 120 |
| O-102 | South | paid | 80 |
| O-103 | North | pending | 50 |
| O-104 | North | paid | 30 |
| O-105 | South | paid | 40 |

If a query merely selects individual records, the result still has five rows. Grouping by `region` yields two groups: `North` and `South`. Summing `amount` within each group yields:

| region | total_amount |
|---|---:|
| North | 200 |
| South | 120 |

Grouping decides which records belong to the same subset. Aggregation decides which calculation runs on each subset.

~~~mermaid
flowchart TD
    A[Input records] --> B[Choose grouping keys]
    B --> C[Partition records into groups]
    C --> D[Apply aggregate functions]
    D --> E[Project group keys and aggregate values]
    E --> F[Grouped result]
~~~

In this example, the grouping key is `region` and the aggregate function is `SUM(amount)`. An illustrative DSL query:

~~~text
from orders
group by region
select {
    region: key.region,
    total_amount: sum(amount)
}
~~~

Exact syntax depends on the DSL. What matters is that readers can clearly distinguish the data source, grouping keys, aggregate operations, and output shape.

## 2. Distinguishing Grouping from Aggregation

The two concepts frequently appear together, yet they are not synonymous:

- **Grouping:** partitions records into groups by key.
- **Aggregation:** computes a value from a set of records or values.

It is possible to group without summing—for example, returning each key alongside a list of belonging records. It is also possible to aggregate an entire dataset without grouping; in that case, the whole input acts as a single group.

Global aggregation example:

~~~text
from orders
select {
    order_count: count(),
    revenue: sum(amount),
    average_order: avg(amount)
}
~~~

Result has one row:

| order_count | revenue | average_order |
|---:|---:|---:|
| 5 | 320 | 64 |

Example grouping while preserving elements:

~~~text
from orders
group by region
select {
    region: key.region,
    orders: collect(current)
}
~~~

The result has one group per `region`, where `orders` holds the list of records. Keeping all records can consume substantial memory, so the query engine needs limits or streaming support for large datasets.

## 3. Grouping Keys

A grouping key determines the criteria by which records are placed into the same group. A key can be:

- A single attribute, such as `region`.
- Multiple attributes, such as `region` and `status`.
- An expression, such as `year(orderDate)`.
- A normalization, such as `lower(category)`.
- A bucket or interval, such as grouping revenue into tiers.
- A domain key derived from a relationship or classification.

Example grouping by two attributes:

~~~text
from orders
group by region, status
select {
    region: key.region,
    status: key.status,
    order_count: count(),
    revenue: sum(amount)
}
~~~

Each `(region, status)` pair forms a distinct group. `North/paid` and `North/pending` are two separate groups despite sharing the same `region`.

### 3.1. Grouping Key Expressions

You can group by expressions:

~~~text
from events
group by year(timestamp), month(timestamp)
select {
    year: key.year,
    month: key.month,
    event_count: count()
}
~~~

In an actual DSL, define whether the expression is evaluated once per record or multiple times if aggregates reuse it. The query planner can compute the key projection once and reuse it.

### 3.2. Key Stability

Grouping keys require clear equality and hash semantics if the engine uses hash aggregation. For floating-point keys, specify comparison rules for `NaN`, `-0`, and `+0`. For strings, specify case sensitivity, Unicode normalization, or locale-based collation.

If two values are equal under the DSL's rules, they must land in the same group. If hash and equality semantics disagree, the engine can create duplicate groups or misplace records.

### 3.3. Null Keys

If a grouping attribute is null, the DSL must define its behavior. A common choice treats null as its own group key, collecting all records missing `region` into a null group. Another option excludes null records or requires users to handle them explicitly via `coalesce` or filtering.

Behavior must never depend accidentally on the underlying map implementation or database backend.

## 4. Basic Aggregate Functions

A query DSL typically supplies a standard set of aggregate functions.

| Function | Meaning | Typical result |
|---|---|---|
| COUNT | Count records or values | Integer |
| SUM | Sum numeric values | Appropriate numeric type |
| AVG | Compute arithmetic mean | Numeric or decimal type |
| MIN | Minimum value | Input type |
| MAX | Maximum value | Input type |
| COLLECT | Gather values into a collection | List or collection |
| COUNT_DISTINCT | Count distinct values | Integer |
| BOOL_AND | All values are true | Boolean |
| BOOL_OR | At least one value is true | Boolean |

Example:

~~~text
from order_items
group by product_id
select {
    product_id: key.product_id,
    units_sold: sum(quantity),
    average_price: avg(unit_price),
    lowest_price: min(unit_price),
    highest_price: max(unit_price),
    line_count: count()
}
~~~

An aggregate can have multiple call forms. `COUNT(*)` usually counts all records, whereas `COUNT(field)` may count only non-null field values. The DSL must document this distinction clearly.

## 5. COUNT and Counting Semantics

`COUNT` has at least two common meanings:

- Counting the number of records in a group.
- Counting the number of non-null values of an expression.

Example:

~~~text
from customers
group by region
select {
    region: key.region,
    customer_rows: count(),
    customers_with_email: count(email)
}
~~~

If a group has 10 customers and 3 lack an email, `count()` returns `10` while `count(email)` returns `7` under null-ignoring semantics.

`COUNT_DISTINCT(email)` counts unique email addresses, but the DSL must specify whether null counts as a distinct value. Many systems ignore nulls in distinct counts; the DSL should state this explicitly.

Exact distinct counting requires memory proportional to the number of unique values. On very large datasets, the engine may provide approximate distinct counting via probabilistic sketches. The function name or options must clearly indicate that the result is an estimate with an expected error margin.

## 6. SUM and Numeric Types

`SUM` adds numeric values in a group. Result types must be defined to prevent overflow or precision loss.

Example:

~~~text
from invoice_lines
group by invoice_id
select {
    invoice_id: key.invoice_id,
    total: sum(line_total)
}
~~~

Type questions to resolve:

- Does `SUM(Integer)` return `Integer`, `Long`, or `Decimal`?
- Does `SUM(Decimal)` preserve scale?
- Are null values ignored, or do they turn the result into null?
- Does a group with no numeric values return `0` or `null`?
- Does integer overflow raise an error, wrap around, or widen the type?
- Does summing monetary values require matching currencies?

For monetary amounts, do not use binary floating point when business rules demand exact precision. Use `BigDecimal` or the query engine's decimal type. When summing amounts across different currencies, convert using explicit exchange rates and timestamps or reject direct aggregation.

## 7. AVG, MIN, and MAX

`AVG` calculates the arithmetic mean, commonly defined as `SUM(values) / COUNT(non-null values)`. Therefore, understanding how `SUM` and `COUNT` treat nulls is essential.

Example:

~~~text
from measurements
group by sensor_id
select {
    sensor: key.sensor_id,
    average: avg(reading),
    min_reading: min(reading),
    max_reading: max(reading)
}
~~~

If there are no valid values, `AVG` may return null. Do not default to `0` if `0` is a meaningful measurement distinct from absent data.

`MIN` and `MAX` apply to numbers, dates/times, or strings when the type system defines an ordering. For strings, order may depend on collation. For custom domain types, a comparator or ordering contract is required.

## 8. Aggregating Over Empty Sets

Empty datasets are an important edge case:

~~~text
from orders
where status = "cancelled"
select {
    order_count: count(),
    total: sum(amount),
    average: avg(amount)
}
~~~

If there are no cancelled orders, a global aggregate query usually still returns one row: `count` is `0`, while `sum` and `average` may be `null` depending on chosen semantics. `COUNT` has an identity of `0`; `SUM` can be defined to return `0`, though many SQL systems return `null` for `SUM` over an empty set. The DSL must pick and document its behavior.

With `GROUP BY`, if there are zero input records, there are usually zero groups, so the result is an empty collection. This differs from a global aggregate without grouping keys, which can emit one summary row for the empty input.

Do not confuse a group containing null values with an empty group having zero records.

## 9. Nulls in Aggregates

Null can signify missing data, inapplicable data, or unknown values. Aggregates require consistent rules.

Common semantics:

- `COUNT(*)` counts every record.
- `COUNT(expression)` ignores null values.
- `SUM`/`AVG`/`MIN`/`MAX` ignore null values.
- If no valid values remain, the aggregate returns `null` unless the DSL specifies otherwise.
- `COUNT_DISTINCT` typically ignores null or treats null as a single bucket per documented rules.

Example:

| amount |
|---:|
| 10 |
| null |
| 20 |

Results under null-ignoring semantics:

- `COUNT(*)` = 3
- `COUNT(amount)` = 2
- `SUM(amount)` = 30
- `AVG(amount)` = 15

To count records missing `amount`, use:

~~~text
from orders
select {
    missing_amount: count_if(amount is null)
}
~~~

Or a dedicated filter. A DSL should provide conditional aggregation or equivalent conditional expressions so users avoid writing multiple queries.

## 10. WHERE and HAVING

`WHERE` and `HAVING` filter at two distinct stages:

- **WHERE:** filters individual records before grouping and aggregation.
- **HAVING:** filters groups after aggregates have been computed.

Example:

~~~text
from orders
where status = "paid"
group by region
having sum(amount) > 100
select {
    region: key.region,
    revenue: sum(amount)
}
~~~

Here, only paid orders enter groups. Afterward, only regions whose total revenue exceeds `100` are returned.

Comparison table:

| Clause | Input | Can reference |
|---|---|---|
| WHERE | Individual records | Record attributes and row-level expressions |
| GROUP BY | Filtered records | Grouping keys |
| HAVING | Individual groups | Grouping keys and aggregates |
| SELECT | Filtered groups | Grouping keys, aggregates, and permitted expressions |

Aggregates must not be used in `WHERE` if DSL semantics place `WHERE` before grouping. The query planner may push certain `HAVING` predicates into `WHERE` when equivalence is provable, without changing observable semantics.

## 11. Query Processing Order

A common logical pipeline:

~~~mermaid
flowchart TD
    A[FROM source] --> B[WHERE row filter]
    B --> C[GROUP BY keys]
    C --> D[Compute aggregates]
    D --> E[HAVING group filter]
    E --> F[SELECT projection]
    F --> G[ORDER BY]
    G --> H[LIMIT]
~~~

This is the semantic order for understanding the query, not necessarily the physical order the engine executes. The query optimizer may reorder steps whenever transformations preserve results.

For instance, a filter depending solely on a grouping key can be evaluated earlier if the planner confirms it is safe. However, a condition depending on `SUM(amount)` can only be evaluated after the aggregate is computed.

## 12. SELECT in Grouped Queries

After grouping, each output row represents a group. Thus, `SELECT` cannot arbitrarily read an attribute of the original record unless that attribute is part of the grouping key or is aggregated.

The following query is typically undefined:

~~~text
from orders
group by region
select {
    region: key.region,
    customer_name: customer_name,
    total: sum(amount)
}
~~~

A `North` group may contain multiple `customer_name` values. The engine cannot know which name to pick.

Ways to fix this:

- Add `customer_name` to the grouping key if a group per customer is desired.
- Use an aggregate such as `collect(customer_name)`.
- Pick a deterministic aggregate such as `min(customer_name)` if that matches the intended meaning.
- Split the query into two stages.

The type checker or semantic validator should catch ungrouped, unaggregated fields prior to execution.

## 13. Multi-Level and Nested Grouping

Grouping may be needed at multiple levels, such as `region` then `status`, or `region` then `month`.

A nested output form:

~~~text
from orders
group by region
select {
    region: key.region,
    by_status: group current by status {
        status: key.status,
        count: count(),
        revenue: sum(amount)
    }
}
~~~

This illustrative syntax expresses nested grouping. A DSL might instead use nested queries or subqueries.

Multi-level grouping helps hierarchical reporting, though it must define whether child group collections are ordered, can be empty, and whether parent-level aggregates run over raw records or child group summaries.

An alternative is grouping by `(region, status)` pairs and presenting a flat table. Flat outputs are easy to join, sort, and export; nested forms fit tree-structured APIs or UIs.

## 14. Conditional Aggregation

Conditional aggregation computes multiple statistics over different subsets of the same group. For example, counting paid and pending orders by region:

~~~text
from orders
group by region
select {
    region: key.region,
    paid_count: count_if(status = "paid"),
    pending_count: count_if(status = "pending"),
    paid_revenue: sum_if(amount, status = "paid")
}
~~~

If the DSL lacks `count_if` or `sum_if`, conditional expressions can be used:

~~~text
sum(case when status = "paid" then amount else 0 end)
~~~

Specify how null conditions are treated. In three-valued logic, a null condition is not true; conditional aggregate functions must document their handling.

Conditional aggregation reduces source scans. Instead of running multiple separate queries, the engine updates multiple accumulators in a single pass.

## 15. DISTINCT and Deduplication

`DISTINCT` can apply to inputs prior to aggregation or to values inside an aggregate. The two are not equivalent in all cases.

Example:

~~~text
from orders
group by region
select {
    region: key.region,
    unique_customers: count_distinct(customer_id),
    all_orders: count()
}
~~~

`COUNT_DISTINCT(customer_id)` counts distinct customers in the group. Deduplicating entire records before counting would alter the result because two different orders from the same customer are still two orders.

Define equality semantics for `distinct`, null handling, and collation. For objects or complex domain types, `distinct` may be restricted to types with defined equality and hash semantics.

## 16. ORDER BY After Grouping

Group ordering should not be assumed stable if the query omits `ORDER BY`. Hash aggregation can emit groups in different orders across runs or implementations.

Example:

~~~text
from orders
group by region
select {
    region: key.region,
    revenue: sum(amount)
}
order by revenue desc, region asc
~~~

You can sort by grouping keys or aggregate values. When multiple groups share the same `revenue`, adding a secondary key makes the order deterministic.

If a DSL works on ordered collections, distinguish input order from grouped result order. Do not assume groups emerge in order of first appearance if the engine executes in parallel or across partitions.

## 17. LIMIT and Paginating Grouped Results

`LIMIT` typically applies after `ORDER BY` and projection under query semantics. For instance, finding the top 10 regions by revenue:

~~~text
from orders
group by region
select {
    region: key.region,
    revenue: sum(amount)
}
order by revenue desc
limit 10
~~~

Applying `LIMIT` before grouping would yield a completely different result. The query planner may push `LIMIT` down to the source only when equivalence is provable.

Paginating grouped results requires stable ordering. Sorting solely by `revenue` when groups tie can duplicate or skip groups across pages as data changes. Use grouping keys as tie-breakers or snapshot consistency.

## 18. GROUPING SETS, ROLLUP, and CUBE

Some query DSLs need reports at multiple aggregation levels in a single pass.

- **ROLLUP:** generates subtotal levels across an ordered list of keys.
- **CUBE:** generates group combinations for every subset of keys.
- **GROUPING SETS:** explicitly specifies which key combinations to aggregate.

Conceptual example:

~~~text
from sales
group by rollup(region, product)
select {
    region: key.region,
    product: key.product,
    revenue: sum(amount)
}
~~~

Results can include:
- Revenue for each `(region, product)` pair.
- Subtotals by `region`.
- Grand total overall.

When keys contain nulls in the output, distinguish natural data nulls from synthetic nulls generated to represent higher aggregation levels. A grouping indicator function can identify which keys were omitted from the grouping set.

`CUBE` can produce exponentially many groups in the number of keys; with $n$ keys, there can be up to $2^n$ grouping sets. The DSL should limit key count or warn about cost to avoid runaway queries.

## 19. Time-Based Aggregation

Event data often needs aggregation by minute, hour, day, week, or month. You can group by time-extraction functions:

~~~text
from events
group by date_trunc("day", timestamp)
select {
    day: key.day,
    event_count: count(),
    unique_users: count_distinct(user_id)
}
order by day
~~~

Timezone must be specified. A day in UTC can differ from a day in the business timezone. Daylight saving time can also produce 23- or 25-hour days in some regions.

For streaming data, time windows must define:

- **Tumbling window:** fixed, non-overlapping windows.
- **Sliding window:** overlapping moving windows.
- **Session window:** groups events separated by an inactivity gap.

5-minute tumbling window example:

~~~text
from stream events
window tumbling 5m on timestamp
group by window.start, event_type
select {
    window_start: key.window_start,
    event_type: key.event_type,
    count: count()
}
~~~

The DSL must define event time vs. processing time, watermarks, late events, and policies for updating emitted results when late events arrive.

## 20. Window Aggregation vs. GROUP BY

Window functions compute values over a window of rows while retaining individual rows in the output. `GROUP BY` collapses multiple rows into fewer rows.

Window example:

~~~text
from orders
select {
    order_id: id,
    region: region,
    amount: amount,
    region_total: sum(amount) over partition by region
}
~~~

Each order remains a row, enriched with its region's total revenue. Conversely, `GROUP BY region` emits only one row per region unless projection collects detailed items.

This distinction is vital in a DSL because users frequently confuse group aggregates with window aggregates. The type system and query planner must model them as two separate operators.

## 21. Data Types of Aggregate Results

An aggregate's output type is determined by its input type and function semantics.

Example conventions:

| Expression | Possible result type |
|---|---|
| count() | Long or Integer |
| sum(Integer) | Long or BigInteger |
| sum(Decimal) | Decimal |
| avg(Integer) | Decimal |
| min(Date) | Date or nullable Date |
| max(String) | String per collation |
| collect(T) | List<T> |

Nullable types must be made explicit. `AVG` on a group without valid values can return null, so its result type may be `Decimal?`. `COUNT` is usually non-nullable because it always returns a count.

The type checker should validate:
- Whether the aggregate supports the input type.
- Whether units and currencies are compatible.
- Whether the result type fits the target projection field.
- Whether nested aggregate expressions are valid.
- Whether unaggregated fields belong to the grouping keys.

Type errors should not wait until runtime if detectable during semantic analysis.

## 22. Nested and Multi-Stage Aggregation

A query may need to aggregate over an already aggregated result. For example, computing revenue per region and then averaging across regions:

~~~text
from (
    from orders
    group by region
    select {
        region: key.region,
        revenue: sum(amount)
    }
) as regional
select avg(revenue)
~~~

This differs from a global `AVG(amount)` if regions have different order counts. A region with one order and a region with one thousand orders receive equal weight when averaging regional revenues. To compute the average order amount, divide total amount by global count.

The DSL should require authors to express aggregation levels explicitly. An aggregate should not be nested directly inside another aggregate at the same level without clear semantics; usually a subquery or separate aggregation stage is needed.

## 23. Execution Strategies: Hash Aggregation and Sort Aggregation

Query engines execute grouping using multiple strategies.

### 23.1. Hash Aggregation

The engine computes the key for each record, looks up the matching accumulators in a hash map, and updates the aggregates.

~~~mermaid
flowchart TD
    A[Record] --> B[Compute group key]
    B --> C[Lookup hash bucket]
    C --> D{Group exists?}
    D -->|No| E[Create accumulators]
    D -->|Yes| F[Reuse accumulators]
    E --> G[Update aggregates]
    F --> G
    G --> H[Next record]
~~~

The advantage is not needing sorted input. The drawback is that memory grows with group count and accumulator state size. If cardinality is very high, the hash table can exceed the memory budget.

### 23.2. Sort Aggregation

The engine sorts records by grouping key and processes consecutive records sharing the same key. When the key changes, it finalizes the previous group and emits the result.

The advantage is holding state for only one group or slice at a time after sorting. The drawback is sorting cost and the ordering requirement.

### 23.3. Streaming Aggregation

If the source is already sorted by key, the engine can aggregate sequentially on the fly without buffering all groups. This is highly efficient for large datasets, provided the ordering contract holds.

## 24. Accumulators and Aggregation State

An aggregate is typically implemented with an accumulator providing three operations:

- **Initialize:** create initial state.
- **Add:** update state with one value or record.
- **Finish:** convert state into the final output.

`SUM` example:

~~~java
final class SumLong {
    private long total;

    void add(long value) {
        total = Math.addExact(total, value);
    }

    long finish() {
        return total;
    }
}
~~~

`COUNT` needs only a counter. `AVG` usually tracks sum and valid count. `MIN`/`MAX` keep the best value seen so far.

A conceptual interface:

~~~java
interface Accumulator<Input, State, Output> {
    State create();
    State add(State state, Input value);
    State merge(State left, State right);
    Output finish(State state);
}
~~~

The `merge` method supports parallel and distributed aggregation: each partition computes partial state, and the engine merges them. An aggregate distributes cleanly only if its state has a valid merge producing results equivalent to sequential execution per defined semantics.

## 25. Parallel and Distributed Aggregation

For large datasets, the engine can split input into partitions. Each worker computes partial aggregates, and a coordinator merges states by grouping key.

~~~mermaid
flowchart TD
    A[Input dataset] --> B[Partition]
    B --> C[Worker 1]
    B --> D[Worker 2]
    B --> E[Worker 3]
    C --> F[Partial groups]
    D --> F
    E --> F
    F --> G[Merge accumulators by key]
    G --> H[Final aggregate rows]
~~~

`SUM` and `COUNT` merge trivially. `AVG` must preserve both sum and count; you cannot simply average partition averages when partition counts differ.

Exact `COUNT_DISTINCT` may require merging sets of distinct values, consuming heavy memory. Approximate distinct counts can use mergeable sketches. A custom aggregate meant for distributed execution must define state serialization and merge semantics.

Merge order can vary across runs. With floating-point `sum`, addition is not strictly associative due to rounding error, so parallel results may vary slightly. When reproducible results are needed, use exact decimals or stable summation algorithms.

## 26. Memory, Cardinality, and Resource Limits

Group cardinality heavily drives memory cost. Grouping by `region` creates a handful of groups; grouping by `transaction ID` can create millions.

The engine needs policies for:

- Memory budgets for hash tables and accumulators.
- Spilling to disk when exceeding thresholds, if supported.
- Limiting group count or rejecting excessive queries.
- Limiting sizes of `COLLECT`/`LISTAGG`.
- Timeouts and cancellation.
- Limiting the number of grouping sets.
- Cardinality estimation in the query planner.

Do not automatically collect full records per group when the user only asks for `SUM` or `COUNT`. Retaining detailed records inflates memory cost and output size.

## 27. Custom Aggregates

An extensible DSL may let users define custom aggregate functions, such as percentile, median, or domain-specific metrics.

A custom aggregate must specify:

- Input type.
- State type.
- Initialize function.
- Add/update function.
- Merge function if run in parallel.
- Finish function.
- Null handling.
- Determinism and associativity.
- Cost and resource limits.

Exact medians may require retaining or sorting many values. Approximate percentiles can use sketches to save memory. Names and semantics must make clear whether results are exact or approximate.

Custom aggregates must not execute arbitrary code with unrestricted privileges. Because they run over many records and potentially in parallel, side effects, thread safety, and resource bounds must be controlled.

## 28. Collection and String Aggregation

Beyond numbers, aggregates can build collections or strings:

- `COLLECT(value)`: gathers values into a list.
- `ARRAY_AGG(value)`: produces an array.
- `STRING_AGG(value, separator)`: concatenates strings.
- `FIRST(value)` or `LAST(value)`: picks the first or last element under a defined ordering.
- `ANY_VALUE(value)`: picks a representative value when semantics allow.

`FIRST` and `LAST` require an explicit `ORDER BY` when input order is not guaranteed. `ANY_VALUE` should not be used when deterministic output is required; the engine may choose any value in the group.

`STRING_AGG` must specify null handling, separator, ordering, and length limits. `COLLECT` must specify whether duplicates are kept and whether ordering is preserved.

## 29. GROUP BY and Data Relationships

Query DSLs often support joining or navigating relationships prior to grouping. For example, calculating revenue by customer region:

~~~text
from orders
join customers on orders.customer_id = customers.id
group by customers.region
select {
    region: key.region,
    revenue: sum(orders.amount)
}
~~~

Joins can duplicate records if the relationship is one-to-many. If a query joins `order` with `order_items`, `COUNT(order)` after the join may count item rows rather than unique orders. Understand cardinality and choose `COUNT_DISTINCT(order.id)` or aggregate at the appropriate level prior to joining.

The query planner may push aggregation below joins in certain cases to shrink data volume, provided semantics remain intact. For outer joins, null-extended rows can affect `count` and `sum`, so any rewrite must be proven valid.

## 30. Aggregation and Access-Control Filtering

When a user is permitted to see only a subset of data, authorization filters must apply before aggregation so results never leak information from restricted records.

For example, if a user can view only orders for tenant A, total revenue must exclude tenant B. Applying permission filters after aggregation could leak data from other tenants.

Principles:

- Apply tenant and row-level security before `GROUP BY`.
- Never allow aggregate functions to bypass authorization predicates.
- Restrict grouping over sensitive fields.
- Limit aggregates that could infer individual records.
- For sensitive statistical data, enforce minimum group thresholds or privacy mechanisms.

A query DSL should integrate policies into the logical plan or data access layer so every query form obeys the same rules.

## 31. AST and Query Plans for Grouping

The parser can represent grouping with dedicated AST nodes:

~~~text
Query
  Source(orders)
  Filter(status = "paid")
  GroupBy(region)
  Having(sum(amount) > 100)
  Project(
    region = GroupKey(region),
    revenue = Aggregate(SUM, amount)
  )
  OrderBy(revenue DESC)
~~~

After semantic analysis, the compiler can lower the AST into a logical plan:

~~~text
Project
  Sort
    FilterGroups(HAVING)
      Aggregate(groupKeys=[region], sums=[amount], counts=[*])
        FilterRows(status = "paid")
          Scan(orders)
~~~

The query planner then selects physical operators such as `HashAggregate`, `SortAggregate`, or `StreamingAggregate`.

The type checker must distinguish row-level expressions, group-key expressions, and aggregate expressions. It must reject ambiguous references to fields that are neither in the group key nor aggregated.

## 32. Optimizing Grouping and Aggregation Queries

Common optimizations include:

- **Predicate pushdown:** push `WHERE` closer to the data source.
- **Projection pruning:** read only fields needed for keys, filters, and aggregates.
- **Partial aggregation:** compute local aggregates before shuffles or joins.
- **Aggregate pushdown:** let the database or backend execute aggregates when semantics match.
- **Combine aggregates:** compute multiple functions in a single pass.
- **Reuse expressions:** compute shared group keys or repeated expressions once.
- **Limit/order optimization:** pick top-k instead of sorting everything when applicable.
- **Cardinality estimation:** estimate group counts to choose an execution strategy.

Optimizations must preserve semantics for nulls, overflow, collation, timezones, and approximate functions. Do not push an aggregate to a database if type or null rules differ between the DSL and database without an adapter adjusting for it.

## 33. Incremental Aggregation and Changing Data

In dashboards or streaming systems, data changes continuously. Recomputing every aggregate from scratch on each change can be expensive.

Incremental aggregation updates state as records are inserted, deleted, or modified. For example, adding an order of `20` to `North` increments `SUM` by `20` and `COUNT` by `1`.

For updates or deletes, accumulators must know how to retract or subtract a contribution. `SUM` and `COUNT` support inverse updates fairly easily. `MIN`/`MAX` are harder: deleting the current minimum forces the engine to find the new minimum, potentially requiring a multiset or auxiliary structure.

Define:
- Whether events can arrive late.
- Whether already aggregated records can be updated or deleted.
- How state is checkpointed.
- How recovery works after a crash.
- Whether results can be replayed.
- Window watermarks and retention.

## 34. Materialized Aggregates and Caches

A grouped/aggregated result can be pre-stored to serve fast queries, known as a materialized view or aggregate cache.

For example, storing daily revenue by region lets dashboard queries read the summary table rather than scanning all orders.

Manage:
- Definition of the source query.
- Processed source revision or watermark.
- Refresh schedule or incremental update mechanism.
- Invalidation when schemas or query definitions change.
- Consistency between base data and aggregates.
- Rebuild procedures if the cache is corrupted.

Never treat materialized aggregates as the source of truth. They can become stale or require recomputation. Metadata should indicate how fresh the aggregate data is.

## 35. Complete Synthesis Example

Suppose orders have order ID, date, region, status, and amount. The goal is to compute paid revenue by region and month, showing only groups with at least `100` in revenue, sorted from highest to lowest.

A DSL query:

~~~text
from orders
where status = "paid"
group by region, month(order_date)
having sum(amount) >= 100
select {
    region: key.region,
    month: key.month,
    order_count: count(),
    revenue: sum(amount),
    average_order: avg(amount)
}
order by revenue desc, region asc
~~~

Semantic steps:

1. Read `orders`.
2. Filter records where `status` is `"paid"`.
3. Compute keys consisting of `region` and the month of `order_date`.
4. Group records sharing the same key.
5. Compute `count`, `sum`, and `average` within each group.
6. Discard groups with `revenue` below `100`.
7. Build the projection in the requested structure.
8. Sort descending by `revenue`, then ascending by `region`.

The result has one row per qualifying `(region, month)` pair. If months must follow a business timezone, specify the timezone in the `month` expression.

## 36. Testing Grouping and Aggregation

Tests should cover semantics, data types, and execution strategies.

### 36.1. Basic Grouping Tests

- Single grouping key.
- Multiple grouping keys.
- Expression keys.
- Null keys.
- String keys with case sensitivity or collation.
- Empty input records.

### 36.2. Aggregate Tests

- `COUNT(*)` and `COUNT(field)`.
- `SUM`, `AVG`, `MIN`, `MAX`.
- `DISTINCT`.
- Conditional aggregation.
- Collection/string aggregates.
- Null values and empty groups.
- Overflow and decimal precision.

### 36.3. WHERE/HAVING Tests

- `WHERE` executes before grouping.
- `HAVING` executes after aggregation.
- Aggregates rejected in `WHERE`.
- Ungrouped fields rejected from arbitrary projection.
- Predicate pushdown optimization preserves results.

### 36.4. Ordering and Pagination Tests

- Group order is unspecified without `ORDER BY`.
- Tie-breakers establish deterministic order.
- `LIMIT` applies after grouping.
- Pagination neither duplicates nor skips groups within a consistent snapshot.

### 36.5. Parallel/Distributed Tests

- Merging partial `SUM`/`COUNT`/`AVG`.
- Exact and approximate `COUNT_DISTINCT`.
- Floating-point results within documented tolerances.
- Empty partitions.
- Worker failures and retries do not double-count aggregates.

### 36.6. Performance and Security Tests

- Low and high cardinality.
- Spilling when exceeding memory budgets.
- Cancellation/timeouts.
- Tenant filters applied before aggregation.
- `COLLECT` or `STRING_AGG` bounded within limits.
- Multi-key `CUBE` queries bounded by cost limits.

## 37. Process for Implementing Grouping and Aggregation in a DSL

Implementation can follow these steps:

1. **Define semantics:** key equality, nulls, empty input, ordering, and aggregate types.
2. **Design grammar:** express `GROUP BY`, `HAVING`, aggregates, and windows if needed.
3. **Create AST nodes:** separate row expressions, group keys, and aggregate expressions.
4. **Type checking:** verify input/output types and permitted field references.
5. **Logical plans:** model `Filter`, `Aggregate`, `Having`, and `Project`.
6. **Choose physical strategies:** hash, sort, streaming, or distributed aggregation.
7. **Implement accumulators:** initialize, add, merge, and finish.
8. **Manage resources:** cardinality, memory budgets, spill, timeouts, and output limits.
9. **Optimize:** predicate pushdown, projection pruning, partial aggregation, and reuse.
10. **Integrate authorization:** enforce row-level policies prior to grouping.
11. **Support incremental updates if needed:** updates/deletes, checkpoints, watermarks, and materialized views.
12. **Test semantics and performance:** use fixtures, property tests, and datasets of varying cardinality.

## 38. Design Principles

- **Separate grouping from aggregation:** grouping creates partitions; aggregation computes a result from each partition.
- **Define key equality:** null, Unicode, collation, and numeric types require stable semantics.
- **Specify result types:** especially for `SUM`, `AVG`, decimals, and nullable results.
- **Distinguish `COUNT(*)` from `COUNT(expression)`:** record counts and valid-value counts differ.
- **Separate `WHERE` from `HAVING`:** filter records before grouping, filter groups after aggregation.
- **Validate projections:** allow only keys or aggregates in grouped queries per clear rules.
- **Never assume group ordering:** require `ORDER BY` when stable output order is needed.
- **Handle empty sets and nulls explicitly:** avoid confusing absent data with zero.
- **Bound cardinality and memory:** avoid collecting large datasets unboundedly.
- **Design mergeable accumulators:** support parallel/distributed aggregation when required.
- **Distinguish `GROUP BY` from window aggregation:** one collapses rows, the other preserves them.
- **Preserve semantics during optimization:** mind nulls, precision, timezones, and authorization.
- **Tag aggregate caches with revisions:** materialized results must reflect data freshness.
- **Test both correctness and cost:** a correct query that blows past memory is still unusable.

Grouping and aggregation turn granular records into information suitable for comparison, reporting, and decision-making. When a DSL clearly defines grouping keys, aggregate semantics, nulls, result types, `WHERE`/`HAVING`, and evaluation order—and the query engine pairs mergeable accumulators, appropriate hash/sort/streaming strategies, resource limits, and semantics-preserving optimizations—users can write clear summary queries that execute accurately at scale.
