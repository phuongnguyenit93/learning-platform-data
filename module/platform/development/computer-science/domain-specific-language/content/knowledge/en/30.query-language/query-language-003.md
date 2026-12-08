# Filtering Data in a Query DSL

## Learning Objectives

After this lesson, learners can:

- Explain the role of data filtering in a query DSL.
- Distinguish row filtering, column filtering (projection), group filtering, and collection element filtering.
- Write predicates using comparison, logical, null-checking, string, numeric, date/time, and collection operators.
- Understand operator precedence, short-circuiting, and three-valued logic when data contains null.
- Combine conditions using AND, OR, NOT, EXISTS, and membership checks.
- Use parameters to build safe and reusable queries.
- Understand the roles of WHERE, ON, HAVING, FILTER, and conditions in nested queries.
- Recognize the impact of data types, type casting, collation, timezones, and precision.
- Read basic execution plans and understand how indexes support filtering.
- Design filters for pagination, streaming queries, and large datasets.
- Test filtering behavior against boundary data, nulls, invalid inputs, and combined conditions.

## 1. What Is Data Filtering?

Data filtering is the operation of determining which records or elements satisfy one or more conditions. In a query DSL, filter conditions are typically expressed using a logical expression called a predicate.

For example, an order management system might need to find paid orders with a total exceeding 500,000:

~~~text
from orders
where status == "PAID" and total > 500000
select id, customerId, total
~~~

The condition after the `where` keyword determines which rows are retained. Rows failing the condition are excluded from the query result.

A query may scan millions of records yet return only a few dozen after filtering. Thus, data filtering both expresses business intent and significantly affects system performance and resource usage.

In a query DSL, users should express conditions at the domain-data level, while the engine translates those conditions into an execution strategy appropriate for the data source.

## 2. Position of Filtering in the Query Pipeline

A query typically consists of multiple steps. The syntactic order written by the user is not necessarily the order in which the engine executes them.

A conceptual pipeline:

~~~text
Data source
    |
    v
Read / Scan
    |
    v
Row filtering (WHERE)
    |
    v
Data combination (JOIN)
    |
    v
Grouping (GROUP BY)
    |
    v
Group filtering (HAVING)
    |
    v
Column projection (SELECT)
    |
    v
Ordering (ORDER BY)
    |
    v
Pagination (LIMIT / OFFSET)
    |
    v
Result
~~~

The actual pipeline may change due to optimization. For example, the engine can push filter conditions closer to the data source to reduce the number of rows read. Some systems may also execute joins before or after filters depending on semantics and optimization capabilities.

### 2.1. WHERE: Row Filtering

`WHERE` filters individual rows based on columns or expressions belonging to each row:

~~~text
from customers
where active == true
select id, name
~~~

Each customer is checked independently. Rows satisfying the predicate are retained.

### 2.2. HAVING: Group Filtering

`HAVING` applies after data has been grouped or aggregated:

~~~text
from orders
group by customerId
having sum(total) > 1000000
select customerId, sum(total) as revenue
~~~

Here, the condition checks the total revenue of each customer group, not the total amount of an individual order.

### 2.3. ON: Join Matching Condition

`ON` specifies which row pairs match in a `JOIN`:

~~~text
from orders
join customers
    on orders.customerId == customers.id
where customers.active == true
select orders.id, customers.name
~~~

`ON` and `WHERE` serve different roles, especially in outer joins. Moving a condition from `ON` to `WHERE` can change the result.

### 2.4. FILTER in Aggregates

Some DSLs allow filtering data specifically per aggregate calculation:

~~~text
from orders
group by customerId
select
    customerId,
    count(*) as allOrders,
    count(*) filter (where status == "PAID") as paidOrders
~~~

Exact syntax depends on the DSL, but the meaning is that each aggregate considers only the rows satisfying its own condition.

### 2.5. Filtering vs. Projection

Row filtering decides which records remain. Projection (`select`) decides which fields appear in the result. The two operations are independent:

~~~text
from products
where category == "BOOK"
select id, title, price
~~~

The query retains only products in category `BOOK`, then returns the three fields `id`, `title`, and `price`.

## 3. Predicates and Conditional Expressions

A predicate is an expression evaluated to decide whether an item satisfies a condition. In two-valued logic, a predicate returns `true` or `false`. In systems with null, a predicate may also return `unknown`.

Simple predicate examples:

~~~text
price > 100
status == "ACTIVE"
quantity >= minimumQuantity
~~~

Predicates can be combined:

~~~text
status == "PAID" and total > 500000
~~~

### 3.1. Row-Level Predicates

A predicate in `WHERE` is typically evaluated within a row context. Column names resolve to values in the current row.

For example:

~~~text
where customer.age >= 18
~~~

For each row, the engine reads `customer.age` and evaluates the comparison.

### 3.2. Predicates Containing Functions

~~~text
where lower(email) endsWith "@example.com"
~~~

Functions in predicates must have clear semantics. Pure functions are easier to optimize than functions with side effects or dependencies on system time.

### 3.3. Predicates Containing Subqueries

~~~text
where customerId in (
    from vipCustomers
    select id
)
~~~

The subquery returns a set of values for the membership predicate to test. The optimizer may rewrite this into a semi-join or another strategy.

### 3.4. Parameterized Predicates

~~~text
from orders
where status == :status
  and createdAt >= :fromDate
select id, total
~~~

Parameters allow the same query structure to be reused with different input values.

## 4. Comparison Operators

Comparison operators are the foundation of data filtering.

| Operator | Meaning | Example |
|---|---|---|
| == | Equal | status == "PAID" |
| != | Not equal | status != "CANCELLED" |
| < | Less than | age < 18 |
| <= | Less than or equal | score <= 10 |
| > | Greater than | total > 500000 |
| >= | Greater than or equal | quantity >= 3 |

A DSL may use `=` instead of `==`, or keywords such as `equals`. What matters is consistent semantics.

### 4.1. Numeric Comparisons

~~~text
where price >= 100 and price < 500
~~~

This price range includes `100` but excludes `500`.

For decimal numbers, specify whether a fixed precision/scale decimal type or floating-point type is used. Never assume floating-point comparisons are universally exact.

### 4.2. String Comparisons

~~~text
where country == "VN"
~~~

String comparison may be case-sensitive or case-insensitive depending on collation. For example, `"Lan"` and `"lan"` may be considered equal under one configuration and distinct under another.

### 4.3. Date and Time Comparisons

~~~text
where createdAt >= :startTime
  and createdAt < :endTime
~~~

Timezones and temporal types of parameters should be clearly defined. Comparing a timezone-aware timestamp with a local datetime lacking a timezone can cause unexpected results if the engine assumes a default timezone.

### 4.4. Comparing Values of Different Types

~~~text
where order.total > "1000"
~~~

This expression may be a type error if `total` is numeric and the literal is a string. A strict DSL should report an error instead of silently coercing types under unclear rules.

### 4.5. Null Comparisons

Avoid ordinary equality to test for null if the language applies SQL-style three-valued logic. Dedicated syntax is usually required:

~~~text
where shippedAt is null
where cancelledAt is not null
~~~

## 5. Combining Conditions with AND, OR, and NOT

Real-world queries typically combine multiple conditions.

### 5.1. AND

`AND` is true only when all conditions are true:

~~~text
where status == "PAID"
  and total >= 500000
~~~

### 5.2. OR

`OR` is true when at least one condition is true:

~~~text
where status == "NEW"
   or status == "PROCESSING"
~~~

### 5.3. NOT

`NOT` negates a logical value according to the DSL's semantics:

~~~text
where not isArchived
~~~

In three-valued logic, `NOT UNKNOWN` remains `UNKNOWN`; it does not become `TRUE`.

### 5.4. Parentheses and Precedence

Typically `NOT` has higher precedence than `AND`, and `AND` has higher precedence than `OR`:

~~~text
where active == true
  and (role == "ADMIN" or role == "OWNER")
~~~

Do not rely on memory for precedence in complex expressions. Parentheses make intent explicit and prevent misinterpretation.

### 5.5. De Morgan's Laws

We can transform:

~~~text
not (A and B)
~~~

into:

~~~text
(not A) or (not B)
~~~

and:

~~~text
not (A or B)
~~~

into:

~~~text
(not A) and (not B)
~~~

These laws hold in two-valued Boolean logic and have corresponding forms in three-valued logic, though optimizations must preserve the DSL's declared null semantics and evaluation order.

### 5.6. Short-Circuiting

A DSL may evaluate `AND` with short-circuiting: if the left operand is false, the right operand need not be evaluated. For `OR`, if the left operand is true, the right operand may be skipped.

In query engines, predicates are often optimized and executed in vectorized or data-driven plans, so filters should not rely on side effects. Ideally, functions used in predicates are pure and do not depend on whether they are evaluated.

## 6. Three-Valued Logic and NULL

Real data often has missing values. SQL-style query languages use three truth values:

- `TRUE`
- `FALSE`
- `UNKNOWN`

`UNKNOWN` typically arises when comparing against `NULL`.

For example:

~~~text
NULL == 5
NULL != 5
NULL > 5
~~~

These expressions usually return `UNKNOWN` rather than `TRUE` or `FALSE`.

### 6.1. Basic Truth Table

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Rules for `NOT`:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

### 6.2. How Does WHERE Handle UNKNOWN?

In SQL-style semantics, `WHERE` retains a row only when the predicate evaluates to `TRUE`. Rows yielding `FALSE` or `UNKNOWN` are excluded.

For example:

~~~text
from customers
where age >= 18
~~~

If `age` is `NULL`, the comparison `age >= 18` returns `UNKNOWN`, so the row is excluded.

### 6.3. IS NULL

To find missing values:

~~~text
where phone is null
~~~

To find present values:

~~~text
where phone is not null
~~~

These checks return `TRUE` or `FALSE`, not `UNKNOWN` merely because the tested value is `NULL`.

### 6.4. COALESCE

`COALESCE` picks the first non-null value:

~~~text
where coalesce(country, "UNKNOWN") == "VN"
~~~

Data types of arguments must be considered. Values in the same call must have compatible types or clear type inference rules.

### 6.5. NOT IN and NULL

A common source of confusion:

~~~text
where customerId not in (10, 20, null)
~~~

In SQL-style logic, the presence of `NULL` in the list can cause `NOT IN` to evaluate to `UNKNOWN` for many values, resulting in empty results or missing rows.

To check exclusion from a set that may contain nulls, filter nulls out of the set or use `NOT EXISTS` with well-defined conditions.

## 7. Filtering by Value Ranges

`BETWEEN` typically expresses an inclusive interval:

~~~text
where price between 100 and 500
~~~

Semantically equivalent to:

~~~text
where price >= 100 and price <= 500
~~~

### 7.1. Closed and Half-Open Intervals

A closed interval `[a, b]` includes both endpoints. A half-open interval `[a, b)` includes `a` and excludes `b`.

For time ranges, half-open intervals are usually convenient:

~~~text
where createdAt >= :start
  and createdAt < :nextDay
~~~

When querying data for the 15th, spanning from the start of the 15th to before the start of the 16th avoids guessing timestamp precision such as milliseconds or microseconds.

### 7.2. Inverted Bounds

If `lowerBound` exceeds `upperBound`, the system should define clear behavior:
- Return empty results.
- Report a parameter error.
- Or accept it if the DSL has specific semantics.

Do not silently swap the two bounds unless the specification explicitly states so.

### 7.3. Ranges on Nullable Data

If the value is null, comparing against both bounds may yield `UNKNOWN`. To retain rows with missing values, write an explicit additional condition.

## 8. Filtering Strings and Text Patterns

Query DSLs often need to filter by strings, prefixes, suffixes, or patterns.

### 8.1. LIKE and Wildcards

SQL-style syntax example:

~~~text
where name like "An%"
~~~

Where:
- `%` matches zero or more characters.
- `_` matches a single character.

A DSL may provide `startsWith`, `contains`, or `matches` instead of `LIKE`.

### 8.2. Prefix and Suffix

~~~text
where email startsWith "support@"
where filename endsWith ".dsl"
~~~

Prefix operations can often be optimized using an index or prefix scan depending on the engine.

### 8.3. Contains

~~~text
where description contains "parser"
~~~

Substring matching generally cannot leverage standard B-tree indexes efficiently. It may require a full-text index or inverted index.

### 8.4. Regex

~~~text
where email matches "^[^@]+@example\\.com$"
~~~

Regular expressions are powerful but can be expensive. The DSL should limit pattern length, execution time, or use an engine immune to catastrophic backtracking.

### 8.5. Case Sensitivity and Collation

Determine:
- Is comparison case-sensitive?
- Is Unicode normalized?
- Are diacritics ignored or preserved?
- Which locale rules apply?
- Does string sort order share the same collation as equality/comparison?

Filter results should not vary unpredictably with the host server's default locale.

### 8.6. Escaping Wildcards

If users need to search for a literal `%`, an escape syntax is needed:

~~~text
where code like "PROMO\\_%"
~~~

Exact escape syntax depends on the DSL. Parameter binding does not automatically escape search wildcards; it only separates data from query syntax.

## 9. Filtering by Sets and Membership

Membership tests whether a value belongs to a set.

### 9.1. IN

~~~text
where status in ["NEW", "PAID", "SHIPPED"]
~~~

May be equivalent to multiple `OR` conditions:

~~~text
where status == "NEW"
   or status == "PAID"
   or status == "SHIPPED"
~~~

### 9.2. NOT IN

~~~text
where status not in ["CANCELLED", "REJECTED"]
~~~

Watch out for null in the compared value or within the membership set.

### 9.3. Parameterized Sets

A query can accept a list parameter:

~~~text
from products
where categoryId in :categoryIds
select id, title
~~~

The engine must handle empty lists per published semantics. A common rule is that `IN` with an empty list is always false, whereas some APIs skip the filter when the list is empty. These two behaviors differ significantly.

### 9.4. EXISTS

`EXISTS` checks whether a subquery returns at least one row:

~~~text
from customers
where exists (
    from orders
    where orders.customerId == customers.id
      and orders.status == "PAID"
)
select customers.id, customers.name
~~~

`EXISTS` suits questions asking "does at least one related record exist?" without returning child record data.

### 9.5. NOT EXISTS

~~~text
from customers
where not exists (
    from orders
    where orders.customerId == customers.id
)
select id, name
~~~

This query finds customers without orders. `NOT EXISTS` generally avoids several null pitfalls encountered with `NOT IN`.

## 10. Filtering Collections and Nested Data

Not all data sources are flat tables. A DSL may filter lists, arrays, nested objects, or documents.

### 10.1. Collection Filtering

~~~text
let activeItems = items.filter(item => item.active)
~~~

Each element is tested against the predicate. The result is a new collection containing matching elements.

### 10.2. Any

`ANY` checks whether at least one element matches:

~~~text
where any(order.items, item => item.quantity > 10)
~~~

### 10.3. All

`ALL` checks whether every element matches:

~~~text
where all(order.items, item => item.isAvailable)
~~~

Empty collection semantics must be specified. Under standard logic, `ALL` on an empty collection is `true`, whereas `ANY` on an empty collection is `false`.

### 10.4. None

`NONE` checks that no element matches:

~~~text
where none(order.items, item => item.isBackordered)
~~~

This may equate to `NOT ANY`, though nulls inside the predicate must follow defined semantics.

### 10.5. Flattening and Nested Filters

A document may contain nested lists:

~~~text
from customers
where any(
    customer.orders,
    order => order.total > 1000000
)
select customer.id
~~~

The predicate evaluates in the context of each nested `order`. The outer `customer` variable and inner `order` variable must be clearly scoped to avoid shadowing and confusion.

## 11. Filtering During JOINs

`JOIN` combines rows from multiple sources. Filter conditions may appear in `ON` or `WHERE`.

### 11.1. INNER JOIN

~~~text
from orders
join customers
    on orders.customerId == customers.id
where customers.active == true
select orders.id, customers.name
~~~

`INNER JOIN` retains only pairs where the `ON` condition holds. `WHERE` then filters the joined result.

### 11.2. LEFT JOIN and WHERE Conditions

~~~text
from customers
left join orders
    on orders.customerId == customers.id
where orders.status == "PAID"
~~~

When a customer has no orders, columns from `orders` are null. The `WHERE` condition can eliminate those rows, effectively turning the result into an `INNER JOIN`.

### 11.3. Conditions in ON

~~~text
from customers
left join orders
    on orders.customerId == customers.id
   and orders.status == "PAID"
select customers.id, orders.id
~~~

This form retains customers even if they have no `PAID` orders; `orders` fields will be null.

### 11.4. Predicate Pushdown Across Joins

The optimizer can push conditions before a join if the transformation preserves results. For outer joins, moving conditions between `ON` and `WHERE` can alter semantics, so it cannot be applied mechanically.

### 11.5. Semi-Join and Anti-Join

- Semi-join returns left-side rows that have at least one matching right-side row.
- Anti-join returns left-side rows that have no matching right-side row.

Optimizers often rewrite `EXISTS` and `NOT EXISTS` into these forms.

## 12. Filtering Data After GROUP BY

`GROUP BY` forms groups. `HAVING` filters groups based on aggregates.

For example:

~~~text
from orders
group by customerId
having count(*) >= 3
   and sum(total) > 1000000
select customerId, count(*), sum(total)
~~~

### 12.1. WHERE Before GROUP BY

`WHERE` removes rows prior to grouping:

~~~text
from orders
where status == "PAID"
group by customerId
select customerId, sum(total)
~~~

Only paid orders contribute to the aggregate.

### 12.2. HAVING After GROUP BY

~~~text
from orders
group by customerId
having sum(total) > 1000000
select customerId
~~~

All orders are grouped, and only groups whose total meets the threshold are retained.

### 12.3. Filtering by Aggregates

`HAVING` conditions cannot always be replaced by `WHERE`. For instance, `sum(total) > 1000000` is a group-level condition, not a row-level predicate.

### 12.4. Aggregates with Dedicated Filters

A query can compute multiple aggregates over different subsets:

~~~text
from orders
group by customerId
select
    customerId,
    count(*) as totalOrders,
    count(*) filter (where status == "PAID") as paidOrders,
    sum(total) filter (where status == "PAID") as paidRevenue
~~~

This avoids executing multiple separate queries for the same grouping.

## 13. Filtering by Date, Time, and Intervals

Time filtering appears frequently in reports, logs, transactions, and event data.

### 13.1. Date Ranges

~~~text
from events
where occurredAt >= :start
  and occurredAt < :end
select id, occurredAt, type
~~~

Half-open intervals prevent adjacent ranges from overlapping.

### 13.2. Calendar Dates and Timezones

A calendar date such as `2026-11-15` depends on timezone when converted to a timestamp interval. A day in UTC may not align with the same day in `Asia/Ho_Chi_Minh`.

Applications should compute `start` and `end` in the business timezone and pass typed parameters.

### 13.3. Avoiding Column Transformations in Predicates When Indexes Matter

For example:

~~~text
where date(createdAt) == :day
~~~

may prevent an index on `createdAt` from being used unless the engine supports functional indexes or equivalent rewrites.

A more index-friendly form:

~~~text
where createdAt >= :dayStart
  and createdAt < :nextDayStart
~~~

### 13.4. Relative Time Ranges

A DSL can support:

~~~text
where createdAt >= now() - duration("7 days")
~~~

If `now()` is evaluated multiple times or across nodes, specify whether a single clock snapshot is shared across the entire query.

### 13.5. Timestamps and Precision

Data sources may store milliseconds, microseconds, or nanoseconds. When converting parameters, the engine must define rounding and comparison rules to prevent skipping or duplicating boundary records.

## 14. Data Types, Type Casting, and Predicate Semantics

Filter conditions are reliable only when data types are clearly defined.

### 14.1. Type Checking

~~~text
where total > "500"
~~~

If `total` is `Decimal` and `"500"` is `String`, the type checker should raise an error or require explicit conversion.

### 14.2. Implicit Coercion

Some DSLs allow implicit casting, such as widening `Integer` to `Decimal` during comparison. Rules must define:
- Target type.
- Potential precision loss.
- Overflow handling.
- Locale independence.
- Null handling.

### 14.3. Decimal vs. Floating Point

Monetary values should use a fixed-precision decimal type rather than binary floating point when exact comparisons are required. Representation inaccuracy can misclassify boundary values.

### 14.4. Enums

~~~text
where status == OrderStatus.PAID
~~~

Enums should be checked at compile time when possible. Querying with a non-existent enum value should produce a clear error.

### 14.5. Durations and Units

~~~text
where responseTime < 2 seconds
~~~

If two values have different units, the DSL needs conversion rules. Do not compare `2 seconds` with `500 milliseconds` as raw numbers ignoring units.

### 14.6. Collation and Locale

String comparison may depend on database collation. If the DSL permits selecting collation, it must be explicit in the query model so results do not depend on hidden configuration.

## 15. Parameterization and Query Safety

Filter values often originate from users or applications. Concatenating strings directly into a query can lead to injection.

Unsafe:

~~~text
query = "from users where name == '" + userInput + "'"
~~~

If `userInput` contains closing quotes or DSL syntax, it can alter the query structure.

Safer:

~~~text
from users
where name == :name
~~~

And pass parameters separately:

~~~text
parameters = {
    name: userInput
}
~~~

### 15.1. Parameter Binding

Parameter binding keeps query structure separate from data. The engine checks types and binds values safely for the backend.

### 15.2. Identifiers Are Not Value Parameters

Parameters are for values, not table names, column names, or keywords. When dynamic column selection is needed, resolve symbols via a whitelist rather than arbitrary string concatenation.

### 15.3. Access Control Checks

A syntactically valid query can still access data the user is not permitted to view. Authorization must be enforced at the query engine or data service layer, not solely via client-supplied predicates.

### 15.4. Row-Level Security

A system can automatically inject security predicates such as `tenantId == currentTenant`. Ensure users cannot override or bypass security conditions with a top-level `OR`.

A safe approach is combining user predicates and security predicates in the AST:

~~~text
AND(
    userPredicate,
    tenantPredicate
)
~~~

Do not concatenate condition strings by appending text at the end of a query without controlling precedence.

### 15.5. Query Limits

Restrict:
- Number of parameters.
- `IN` list size.
- Subquery depth.
- Number of joins.
- Execution time.
- Returned row count.
- Regex complexity.

## 16. Optimizing Filter Conditions

A query engine can translate predicates into various execution plans. The DSL author specifies the condition; the optimizer chooses how to run it.

### 16.1. Predicate Pushdown

Pushing conditions closer to the data source reduces rows transferred to later operators.

For example:

~~~text
from orders
join customers on orders.customerId == customers.id
where orders.status == "PAID"
select orders.id, customers.name
~~~

When safe, the engine can filter `orders` before joining.

### 16.2. Index Scans and Table Scans

A table scan reads most or all rows. An index scan uses an index structure to locate matching slices of data.

The condition:

~~~text
where customerId == :id
~~~

can use an index on `customerId` if available and deemed beneficial by the optimizer.

### 16.3. Range Scans

Indexes can support intervals:

~~~text
where createdAt >= :start
  and createdAt < :end
~~~

The engine can read a contiguous segment of the index rather than scanning the whole table.

### 16.4. Composite Indexes

A composite index on `(status, createdAt)` can accelerate queries filtering `status` by equality and `createdAt` by range.

Column order in a composite index affects usability. The written order of predicates in a query does not strictly dictate index choice; the optimizer inspects index structure and selectivity.

### 16.5. Selectivity

Selectivity indicates what fraction of rows pass a condition. A highly selective predicate (such as a unique ID) filters out far more data than a low-selectivity predicate (such as `active = true` when nearly all rows are active).

### 16.6. Reordering Conditions

In pure logic, `A AND B` is equivalent to `B AND A`. However, the engine does not necessarily evaluate them in textual order. If the DSL allows functions with side effects or errors, reordering can alter behavior. Predicates in queries should therefore favor pure, total functions.

### 16.7. SARGable Predicates

Predicates capable of leveraging indexes are often called SARGable. Comparing a column directly to a parameter is generally easier to optimize than wrapping the column in a function.

With an index on `email`:
~~~text
where email == :email
~~~

Harder to optimize with a plain index:
~~~text
where lower(email) == lower(:email)
~~~

This may require a functional index or a separate normalized column.

### 16.8. Explain Plans

Workbenches or query tools can display execution plans:
- Scan type.
- Chosen index.
- Estimated rows.
- Actual rows.
- Filter nodes.
- Join strategies.
- Cost and timing.

Plans explain why a predicate is slow and whether an index is actually used.

## 17. Filtering in Nested Queries and Subqueries

A subquery is a query inside another query. Inner predicates may reference values from the outer query, forming a correlated subquery.

### 17.1. Uncorrelated Subqueries

~~~text
from orders
where customerId in (
    from vipCustomers
    select id
)
select id, total
~~~

The `vipCustomers` subquery can be evaluated independently depending on the optimizer.

### 17.2. Correlated Subqueries

~~~text
from customers
where exists (
    from orders
    where orders.customerId == customers.id
      and orders.total > 1000000
)
select id, name
~~~

The subquery references `customers.id` from the outer row.

### 17.3. Name Scoping

The DSL must define:
- Which names belong to the inner query.
- Which names are captured from the outer query.
- How name collisions are resolved.
- Whether aliases are mandatory.
- Whether deeply nested queries can reference multiple outer levels.

### 17.4. Decorrelation

The optimizer can transform a correlated subquery into a join or semi-join when equivalent. This must preserve null semantics and multiplicity.

## 18. Filtering Paginated Data

Applications rarely load entire result sets. Pagination combines filtering and ordering to return a slice of data.

### 18.1. Limit and Offset

~~~text
from products
where category == :category
order by name
limit 20
offset 40
~~~

Returns 20 rows starting at position 40 in the ordered result.

### 18.2. ORDER BY Is Essential

Without a stable order, page 1 and page 2 can duplicate or skip rows when the underlying data changes. Pagination should include an `ORDER BY` with keys sufficient to establish a deterministic order.

### 18.3. Keyset Pagination

Instead of `offset`, use the key values from the end of the previous page:

~~~text
from products
where category == :category
  and (name, id) > (:lastName, :lastId)
order by name, id
limit 20
~~~

Tuple comparison syntax depends on the DSL. Keyset pagination is typically more stable and efficient than offset on large datasets when supported by suitable indexes.

### 18.4. Filter Before Pagination

Filter predicates must apply before selecting a page according to query semantics. Filtering after pagination on the client leads to incomplete pages and inaccurate counts.

### 18.5. Count Queries

A UI may need the total number of rows matching a predicate. The count query must apply the exact same filter conditions and access permissions to avoid mismatches with the displayed list.

## 19. Filtering Streaming and Event Data

Not every data source is a rescan-capable table. On event streams, data arrives continuously.

### 19.1. Filter Operators

~~~text
events
    .filter(event => event.type == "PAYMENT")
    .filter(event => event.amount > 100000)
~~~

Each event is inspected as it arrives. Non-matching events can be discarded immediately.

### 19.2. Event Time vs. Processing Time

- Event time: when the event actually occurred.
- Processing time: when the system received or processed the event.

Filtering by event time fits scenarios where events arrive late. Filtering by processing time fits certain operational policies, though results depend on system throughput.

### 19.3. Windowed Filtering

Filtering can occur within time windows:

~~~text
from events
window tumbling(5 minutes)
where severity >= 3
group by source
select source, count(*)
~~~

The window groups events processed together. Predicates may apply before or after windowing depending on intent.

### 19.4. Late Events

Late-arriving events may belong to an already closed window. The engine must specify watermarks, allowed lateness, and how emitted results are updated.

### 19.5. Backpressure

If the producer emits faster than filters can evaluate, the system needs backpressure, buffering, or a drop policy. Filtering does not reduce load if every event still undergoes expensive deserialization or computation before being discarded.

## 20. Filtering in Document and JSON DSLs

For JSON or document data, predicates may access nested fields and array elements.

For example:

~~~text
from products
where document.category == "BOOK"
  and document.attributes.language == "vi"
select document.title
~~~

### 20.1. Present Fields vs. Null Fields

Distinguish between:
- Missing field.
- Field present with `null`.
- Field present with an empty value.
- Field present with an unexpected type.

A DSL can provide `exists(field)`, `isMissing(field)`, or `isNull(field)`.

### 20.2. Arrays

~~~text
where any(document.tags, tag => tag == "dsl")
~~~

Define whether `ANY` returns `false`, `unknown`, or an error if `tags` is missing or null.

### 20.3. Path Expressions

A path like `document.customer.address.city` must define behavior when an intermediate segment is missing or null.

### 20.4. Schema Validation

If documents have schemas, the query analyzer can verify field paths and types before execution. For schemaless data, the engine must handle runtime type mismatches and missing values.

## 21. Filtering and Security

Data filtering often implements access control policies. Predicates can restrict which rows a user is permitted to see.

### 21.1. Authorization Predicates

For a multi-tenant system:

~~~text
where tenantId == :currentTenant
~~~

The tenant condition must be controlled by the engine. Clients must not be able to remove it by editing the query.

### 21.2. Row-Level Security

Row-level security applies predicates by user, role, or tenant. It can combine:
- User predicates.
- Access-control predicates.
- Soft-delete predicates.
- Effective-time predicates.

System predicates must be grouped in the AST to ensure proper precedence.

### 21.3. Soft Deletes

~~~text
where deletedAt is null
~~~

If all normal queries must skip soft-deleted records, the engine can apply a default condition. An explicit mechanism is required for audit or restore queries that need to view deleted data.

### 21.4. Preventing Information Leaks in Error Messages

If a predicate references an unauthorized field, diagnostics should not reveal secret field names or data values outside the user's scope.

### 21.5. Cost Control

Users must not be able to exhaust resources via pathological regexes, deeply nested subqueries, or huge parameter lists. The query engine needs cost limits and timeouts.

## 22. Designing an AST for Filter Conditions

A query DSL should represent predicates as a typed AST rather than holding conditions as raw strings.

For example:

~~~text
And(
    Equal(
        Column("status"),
        Parameter("status")
    ),
    GreaterThan(
        Column("total"),
        Parameter("minimumTotal")
    )
)
~~~

### 22.1. Predicate Nodes

A node set may include:
- `Comparison`.
- `LogicalAnd`.
- `LogicalOr`.
- `LogicalNot`.
- `IsNull`.
- `InList`.
- `Between`.
- `Like`/`Regex`.
- `Exists`.
- `FunctionPredicate`.
- `Parameter`.
- `ColumnReference`.

### 22.2. Type Checking

Each node can have output type `Boolean` or `NullableBoolean`. The type checker verifies that operands are compatible and the comparison is supported.

### 22.3. Constant Folding

Constant conditions can be evaluated ahead of time:

~~~text
where 10 > 5 and status == "PAID"
~~~

The optimizer can fold `10 > 5` to `TRUE`. However, null semantics must be preserved and runtime-dependent functions must not be evaluated prematurely.

### 22.4. Predicate Simplification

Some algebraic rules:
- `TRUE AND P -> P`
- `FALSE AND P -> FALSE`
- `TRUE OR P -> TRUE`
- `FALSE OR P -> P`

With `UNKNOWN`, apply the three-valued truth table. For example, `UNKNOWN AND FALSE` is `FALSE`, while `UNKNOWN OR TRUE` is `TRUE`.

### 22.5. Canonical Forms

The engine can normalize predicates for comparison, caching, or execution planning. Do not reorder conditions if DSL semantics permit observable side effects or exceptions.

## 23. Error Handling and Filter Diagnostics

The query analyzer should produce clear errors prior to execution whenever possible.

Error examples:
- Unknown column.
- Unsupported operator for data type.
- Unbound parameter.
- Comparing `Date` with `String`.
- Aggregate appearing in `WHERE` when disallowed by the DSL.
- Subquery returning multiple columns in a scalar context.
- Invalid regex.

Good diagnostics include:
- Source location.
- Offending expression.
- Expected and actual types.
- Suggested fix if available.
- Severity level.

For example:

~~~text
query.dsl:8:15: Cannot compare Decimal with String.
Expected a numeric value for parameter :minimumTotal.
~~~

Do not defer all errors to runtime if schema and types are known at compile time.

## 24. Testing Filter Conditions

Filter tests should validate both results and edge-case semantics.

### 24.1. Single-Operator Tests

Generate values just below, equal to, and just above thresholds to test `<`, `<=`, `>`, and `>=`.

For `total >= 100`:
- `99` must be excluded.
- `100` must be retained.
- `101` must be retained.

### 24.2. Combined Logic Tests

Test `AND`, `OR`, and `NOT` across all true/false combinations and null cases if three-valued logic is supported.

### 24.3. NULL Tests

Include:
- Null columns.
- Missing columns.
- Null parameters.
- `NULL` inside `IN` lists.
- `NOT IN` containing `NULL`.
- `COALESCE`.
- `EXISTS` over missing data.

### 24.4. Type and Precision Tests

Test:
- `Integer` and `Decimal`.
- Overflow.
- Floating point.
- Currencies and units.
- Timezone-aware dates and times.
- String collation.
- Invalid enum values.

### 24.5. JOIN Tests

Compare results of conditions placed in `ON` vs. `WHERE` for both `INNER JOIN` and `LEFT JOIN`. Include unmatched records to catch semantic shifts.

### 24.6. GROUP BY and HAVING Tests

Construct empty groups, single-row groups, multi-row groups, and groups with null aggregates. Verify `WHERE` filters rows before grouping and `HAVING` filters groups after aggregation.

### 24.7. Parameter and Injection Tests

Pass strings containing quotes, wildcards, and DSL syntax fragments. Verify they remain treated as data rather than becoming query syntax.

### 24.8. Pagination Tests

Include multiple rows sharing identical sort keys to confirm deterministic ordering. Insert/delete rows between page fetches to verify offset and keyset pagination behavior.

### 24.9. Performance Tests

Benchmark with:
- Table scans.
- Index scans.
- High- and low-selectivity predicates.
- Large `IN` lists.
- Correlated subqueries.
- Regexes.
- Many combined conditions.
- Skewed datasets.

### 24.10. Property-Based Tests

Generate random datasets and predicates, then compare engine results against a reference evaluator implementing the same semantics. This is effective at catching bugs in null logic and optimizer rewrites.

## 25. Common Mistakes When Writing Query Filters

### 25.1. Using AND and OR Without Parentheses

~~~text
where status == "PAID" or status == "NEW" and total > 100
~~~

If `AND` has higher precedence than `OR`, this does not mean "either status and `total > 100`". Group conditions explicitly:

~~~text
where (status == "PAID" or status == "NEW")
  and total > 100
~~~

### 25.2. Comparing with NULL Using Equality

~~~text
where deletedAt == null
~~~

If the DSL uses SQL semantics, this may return `UNKNOWN`. Use `IS NULL`.

### 25.3. NOT IN Containing NULL

A list containing `NULL` can yield unexpected results. Check and filter out nulls before using `NOT IN`.

### 25.4. Placing Outer Join Conditions in the Wrong Clause

Moving a condition on the right table from `ON` to `WHERE` can discard unmatched rows, turning a `LEFT JOIN` into an `INNER JOIN`.

### 25.5. Transforming Columns in Predicates

Wrapping a column in a function can prevent index usage. Consider range predicates or functional indexes.

### 25.6. Filtering After Pagination on the Client

Filtering after fetching a page yields underfilled pages and incorrect totals. Let the query engine filter before paginating.

### 25.7. Concatenating Input into Query Strings

Interpolating input into query text risks injection. Use parameter binding.

### 25.8. Forgetting Tenant or Permission Conditions

A business filter predicate does not replace authorization. Enforce permissions at a trusted layer.

### 25.9. Using Non-Deterministic Functions in Predicates

Functions depending on current time, randomness, or external state can produce different results across runs. Pin a snapshot or pass explicit parameters.

### 25.10. Ignoring the Execution Plan

A correct predicate lacking a suitable index may scan the entire dataset. Use explain plans and runtime metrics to locate bottlenecks.

## 26. Process for Designing and Optimizing Filters

A practical workflow:

1. Identify datasets and schemas.
2. Define exact criteria for retained rows or groups.
3. Write clear predicates using parentheses when combining conditions.
4. Specify semantics for `NULL`, missing fields, and empty collections.
5. Verify data types, units, precision, timezones, and collation.
6. Use parameter binding for all external values.
7. Distinguish `WHERE`, `ON`, `HAVING`, and aggregate `FILTER`.
8. Evaluate whether `JOIN`, `EXISTS`, or subqueries fit best.
9. Add stable `ORDER BY` before pagination.
10. Inspect explain plans for scans, indexes, and predicate pushdown.
11. Test boundary values, nulls, permissions, and injection vectors.
12. Measure performance on production-like data distributions.

## 27. Comprehensive Example: Filtering Orders for a Report

Requirement: find paid orders within a time range, belonging to selected regions, with total at or above a threshold, for active customers. Return only the newest orders by timestamp.

Illustrative Query DSL:

~~~text
from orders
join customers
    on orders.customerId == customers.id
where orders.status == OrderStatus.PAID
  and orders.createdAt >= :startTime
  and orders.createdAt < :endTime
  and orders.region in :regions
  and orders.total >= :minimumTotal
  and customers.active == true
select
    orders.id,
    orders.customerId,
    customers.name,
    orders.createdAt,
    orders.total
order by orders.createdAt descending, orders.id descending
limit :pageSize
~~~

### 27.1. Parameters

Parameters may include:
- `startTime`: start timestamp with resolved timezone.
- `endTime`: end timestamp.
- `regions`: list of regions.
- `minimumTotal`: `Decimal` with appropriate currency unit.
- `pageSize`: maximum allowed rows to return.

### 27.2. Semantics

`WHERE` filters orders and customers. `INNER JOIN` keeps only orders with a matching customer. `ORDER BY` achieves a stable order by adding `orders.id` as a tie-breaker. `LIMIT` bounds rows after filtering and sorting.

### 27.3. Optimization

The engine may:
- Use indexes on `status` and `createdAt`.
- Use an index for `customerId`.
- Push `orders` predicates below the join.
- Pick a semi-join or appropriate join strategy.
- Read only columns required for output and predicates.

Specific indexes depend on data distribution and workload; no single index is universally optimal.

### 27.4. Testing

Prepare test data including:
- `PAID` and `UNPAID` orders.
- Orders on both boundary timestamps.
- Orders inside and outside selected regions.
- Orders below, equal to, and above `minimumTotal`.
- Active and inactive customers.
- Two orders sharing the same `createdAt` to test tie-breaking.
- Missing customers or regions if the schema allows nulls.

## 28. Self-Check Exercises

### Exercise 1: Basic Predicates

Write a query finding in-stock products priced from `100` to under `500` in category `BOOK`. Explain why a half-open interval is used.

### Exercise 2: Logical Combinations

A user can view an order if they are the owner or a regional manager, but only for non-deleted orders. Write the predicate with explicit parentheses.

### Exercise 3: NULL Semantics

A column `shippedAt` is nullable. Compare the outcomes of `shippedAt == null` and `shippedAt is null` in a DSL using three-valued logic.

### Exercise 4: NOT IN

A query excludes `customerId` values from a list that may contain null. Explain why `NOT IN` can return surprising results and propose a solution.

### Exercise 5: WHERE vs. HAVING

Find customers with at least three `PAID` orders and total `PAID` revenue exceeding one million. Determine which conditions belong in `WHERE` and which belong in `HAVING`.

### Exercise 6: LEFT JOIN

Find all customers along with their `PAID` orders if any, including customers with zero orders. Where should the `status` condition be placed, and what happens if it is placed in `WHERE`?

### Exercise 7: Parameterization

A query searches by user-entered email. Write a parameterized query and explain why concatenating input into the query string is unsafe.

### Exercise 8: Pagination

A product list sorted by `name` contains duplicate product names. Design `ORDER BY` and keyset pagination so rows are neither skipped nor duplicated.

### Exercise 9: Query Optimization

The predicate `lower(email) == lower(:email)` cannot use a standard index. Propose options such as a normalized column or functional index and discuss the trade-offs.

### Exercise 10: Testing

Design test data and cases covering combined `AND`/`OR`/`NOT` predicates, nulls, `IN`, `JOIN`, `HAVING`, timezones, and row-level security. Identify key boundary cases.

## Conclusion

Data filtering is a central component of a query DSL. Predicates describe which rows or groups are retained, while the query engine translates those conditions into an appropriate execution strategy. To ensure queries are correct, designers must understand comparison operators, logical combinations, `NULL` and three-valued logic, data types, collections, `JOIN`, `GROUP BY`, and time handling. To keep queries safe, apply parameter binding, authorization, and row-level security. To keep queries fast, consider indexes, selectivity, predicate pushdown, pagination, and execution plans. Thoroughly testing boundary data, null semantics, joins, parameters, and performance ensures filters work reliably in production and as data scales.
