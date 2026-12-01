# Index-Capable Predicates (SARGable) and How to Identify Them

A SQL query can return very few rows yet still scan millions of records if the filter predicate does not align with the database's access structures. Conversely, a predicate written in a form that can serve as a search point or scan range on an index often allows the database management system (DBMS) to narrow the amount of data it needs to read. This capability is commonly called **SARGability** — short for *Search ARGument able*.

In database performance tuning, identifying SARGable predicates helps developers write SQL that aligns with indexes, reduces the number of pages read, and gives the optimizer an opportunity to choose an Index Seek or Index Range Scan. However, a SARGable predicate does not guarantee that the optimizer will use an index: the decision also depends on selectivity, statistics, table size, I/O cost, the columns to be returned, and concurrent load. This lesson covers how to identify SARGable predicates, how to rewrite predicates, exceptions to watch for, and a workflow for verifying with execution plans.

## 1. What is SARGable?

A SARGable predicate is a condition that the DBMS can use to directly locate the key position or key range to search within an appropriate index. For a B-tree, forms that can commonly leverage an index include:

- Equality comparisons: an indexed column compared to a constant or parameter, e.g., **customer_id = 42**.
- Range comparisons: **created_at >= ...** or **price BETWEEN ... AND ...**.
- Value lists: **status IN ('NEW', 'PAID')**.
- String prefix matches: **code LIKE 'AB%'**, if the collation and index type support it.
- NULL checks: **deleted_at IS NULL**, if the DBMS and index type support indexing and accessing NULLs.
- Multi-column combined conditions, when the column order in the index matches the filtering pattern.

For example, if there is a B-tree index on **orders(customer_id)**, the condition **customer_id = 42** can help the DBMS locate the corresponding key region instead of reading the entire table. If there is an index on **(customer_id, created_at)**, an equality condition on the leading column and a range condition on the next column can typically bound a contiguous range of keys.

SARGability is a property of the relationship among the predicate expression, data types, comparison operator, and index structure. You cannot look at a SQL statement alone and assert with certainty that it will use an index across all DBMSs.

## 2. Distinguishing Search Predicates from Post-Read Filter Predicates

In execution plans, some DBMSs distinguish between predicates used to locate index keys and additional predicates checked after rows have been read. The exact field names vary:

- SQL Server typically displays **Seek Predicates** for conditions used to locate the range in an Index Seek and **Predicate** for residual filtering conditions.
- PostgreSQL may display **Index Cond** for conditions used during index access and **Filter** for additional filtering at that node.
- MySQL may indicate the access path via access type, key, used key parts, range, or iterator filters in its corresponding plan format.

Illustrative example:

~~~text
Index Scan using orders_customer_idx on orders
  Index Cond: (customer_id = 42)
  Filter: (status = 'OPEN')
  Rows Removed by Filter: 8500
~~~

In this example, the index is used to find rows by `customer_id`. After reading those rows, the DBMS checks `status` and discards 8,500 rows. This does not mean the `status` predicate is completely useless; it simply shows that it was not used to narrow the index access range in this plan.

When reading a plan, ask:

1. Which predicates are used to locate index keys or ranges?
2. Which predicates are only evaluated after data has been read?
3. How many rows or pages are read to produce the final row count?
4. Is the number of rows removed at the Filter step large relative to the number of rows returned?

If most rows are discarded after being read, investigate whether that predicate can be incorporated into an appropriate index. However, consider column order, index update overhead, and whether other queries can use the index.

## 3. Functions or Transformations Applied to Columns

A common reason a predicate cannot easily leverage a standard B-tree index is applying a function or transformation to the indexed column.

### 3.1. Case-Conversion Functions

Suppose there is an index on the `email` column:

~~~sql
CREATE INDEX users_email_idx ON users(email);
~~~

The following predicate applies a function to the column:

~~~sql
SELECT user_id
FROM users
WHERE LOWER(email) = 'alex@example.com';
~~~

A standard index on `email` is ordered by the original `email` values. It is not necessarily ordered by the result of `LOWER(email)`, so the DBMS may have to evaluate the function over many rows and then filter.

Options depend on the DBMS:

- Normalize data on write and store a canonical value so queries can use direct comparisons.
- Create an expression index on `LOWER(email)` if the DBMS supports it.
- Use a normalized computed/generated column and create an index on that column.
- Choose a case-insensitive data type or collation if appropriate for business rules and the DBMS.

PostgreSQL example:

~~~sql
CREATE INDEX users_email_lower_idx
ON users (LOWER(email));

SELECT user_id
FROM users
WHERE LOWER(email) = 'alex@example.com';
~~~

An expression index causes the index to store keys using the `LOWER(email)` expression. The query must use an expression compatible with the index expression for the optimizer to consider using it. The syntax and limitations of expression/function-based indexes vary by DBMS.

Do not remove `LOWER` or change comparison rules solely to achieve an Index Seek if doing so changes query results. For instance, comparisons may be affected by collation, Unicode normalization, locale, or special-character handling rules.

### 3.2. Functions on Date/Time Columns

A common query retrieves records for a single calendar day:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE DATE(created_at) = DATE '2026-11-19';
~~~

The `DATE` function is applied to `created_at`. If the index is on `created_at`, the expression may prevent the DBMS from effectively using a standard B-tree range scan.

You can rewrite it as a half-open interval:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-20 00:00:00';
~~~

An interval from the start of the day up to (but excluding) the start of the next day preserves the goal of capturing every instant within that day and typically allows a range scan on the `created_at` index. Using `<` at the upper bound avoids guessing timestamp precision such as `23:59:59.999999`.

When the column is a timezone-aware timestamp, determine the day according to the business timezone. Convert both boundary timestamps to the same data type and timezone used by the column. Days with Daylight Saving Time transitions can be 23 or 25 hours long; do not blindly add a fixed 24 hours if the requirement is a calendar day in a local timezone. The boundary calculation must preserve the original semantics.

### 3.3. Arithmetic Operations on Columns

Example:

~~~sql
SELECT *
FROM products
WHERE price * 1.1 > 100;
~~~

This condition multiplies `price` by 1.1 for each row. For positive values without rounding or data type issues, you can move the transformation to the constant side:

~~~sql
SELECT *
FROM products
WHERE price > 100 / 1.1;
~~~

However, do not apply algebraic transformations mechanically. Integer types, decimals, floating-point values, overflow, division by zero, rounding, and type conversion rules can make the two expressions not strictly equivalent. Identify the data types and business semantics before rewriting, then compare result sets through testing.

Another example:

~~~sql
-- Hard to leverage an index on quantity in some DBMSs
WHERE quantity + 5 >= 20

-- Can be written as
WHERE quantity >= 15
~~~

For integers and addition that does not overflow the value domain, both conditions have the same meaning. If the column and constant have different types, check for implicit type conversion.

## 4. Implicit Type Conversion and Incompatible Data Types

Comparing two sides with different data types can force the DBMS to cast one side. If the cast is applied to an indexed column, index usability may be reduced or lost, depending on type-precedence rules and the optimizer.

For example, the `customer_code` column is `VARCHAR`, but the application sends a numeric parameter:

~~~sql
SELECT *
FROM customers
WHERE customer_code = 12345;
~~~

The DBMS may cast either the column or the parameter according to data type precedence rules. If it must convert every value of the column to a number, the string index may no longer be useful for direct seeking.

Pass a parameter matching the column's type:

~~~sql
SELECT *
FROM customers
WHERE customer_code = '12345';
~~~

In application code, the bind parameter's data type must match the column type. Do not merely fix literals in raw SQL while ignoring the type sent by the driver to the server.

When investigating:

- Check the column's data type and the actual parameter type.
- Inspect the plan for `CONVERT_IMPLICIT`, `CAST`, implicit cast, or type-conversion expressions on the column.
- Check collation, `VARCHAR`/`NVARCHAR` length, `DECIMAL` precision/scale, and date/time types.
- Fix the bind parameter type or convert the constant value prior to comparison if semantics allow.
- Re-measure the plan to confirm the condition becomes a Seek Predicate or appropriate Index Cond.

Not every cast destroys SARGability. A safe cast on a constant or parameter can be evaluated before accessing data. The impact depends on the DBMS, source/target types, and where the conversion is placed.

## 5. LIKE, String Search, and Wildcards

With a B-tree, prefix matching can typically use a key range:

~~~sql
SELECT product_id, sku
FROM products
WHERE sku LIKE 'AB12%';
~~~

Because the string starts with `AB12`, some DBMSs can locate the corresponding key range on the `sku` index. This capability depends on collation, data type, operator class configuration, and version.

Conversely, the condition:

~~~sql
WHERE sku LIKE '%AB12%'
~~~

does not specify a fixed prefix for a standard B-tree. It typically has to inspect many more values. If the requirement is substring search, consider full-text search, trigram indexes, inverted indexes, or a dedicated search engine. For example, PostgreSQL offers the `pg_trgm` extension supporting certain `LIKE`/`ILIKE` patterns with a trigram index; this is a different mechanism from a B-tree.

A few notes:

- `LIKE 'ABC%'` generally has a much better chance of using an index than `LIKE '%ABC'`.
- `LIKE '%ABC'` also has no fixed prefix for a standard B-tree.
- `ILIKE` or case-insensitive matching depends on collation and index type.
- Escape wildcard characters if user input needs to be matched literally.
- Never concatenate untrusted user input directly into SQL; use bind parameters and handle escaping properly.

The SARGability of `LIKE` is not an absolute rule. Check the execution plan and the documentation for the specific DBMS you are running.

## 6. NOT, Inequality, OR, and Multi-Branch Conditions

Do not conclude that `NOT` or `OR` always prevents a query from using an index. The impact depends on expression structure, selectivity, and the optimizer.

### 6.1. Inequality Conditions

The condition:

~~~sql
WHERE status <> 'CLOSED'
~~~

may return most of the table. Even if the DBMS can use an index, a sequential scan may be cheaper. In addition, rows where `status` is `NULL` do not satisfy `<>` under SQL three-valued logic.

If business logic allows, you can split status groups or use a clearer predicate. However, do not replace `<>` with a guessed `IN` list if the list of statuses can change over time.

### 6.2. OR

The condition:

~~~sql
WHERE customer_id = 42
   OR sales_rep_id = 42
~~~

can use multiple indexes via bitmap OR, index merge, or row-identifier combination mechanisms depending on the DBMS. If the optimizer fails to find an efficient plan, you can evaluate rewriting it using `UNION` or `UNION ALL`.

Example using `UNION`:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = 42
UNION
SELECT order_id
FROM orders
WHERE sales_rep_id = 42;
~~~

`UNION` removes duplicate rows and may require a sort or hash distinct. `UNION ALL` does not deduplicate and is equivalent to `OR` only under specific conditions—for example, when the two branches are guaranteed not to return the same row or duplicates are acceptable. Preserve semantics, `NULL` behavior, and duplicate handling before rewriting.

### 6.3. IN and Value Lists

An `IN` condition can often leverage an index:

~~~sql
WHERE status IN ('NEW', 'PAID', 'SHIPPED')
~~~

However, very long lists can increase planning overhead or trigger many individual probes. If the list comes from a temporary table or a large dataset, joining with that table may be clearer and more efficient. Measure with representative data to decide.

## 7. Multi-Column Predicates and Composite Index Column Order

An individual predicate may be SARGable yet still fail to use the desired columns in a composite index if the column order does not match.

Suppose you have the index:

~~~sql
CREATE INDEX orders_customer_created_idx
ON orders (customer_id, created_at);
~~~

Query:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
~~~

An equality predicate on the first column and a range predicate on the next column match the index key order. The DBMS can locate the region for `customer_id` 42 and then scan the `created_at` keys within the requested range.

If you filter only on `created_at` without `customer_id`, this index may be inefficient for a global range search on `created_at` because `created_at` is not the leading column. Some DBMSs have skip scan or other mechanisms, but you should not assume those features exist or are always efficient.

Column order should be decided based on the workload:

- Frequently used equality predicates.
- Range predicates and sort orders.
- Join keys.
- Expected row counts after each predicate.
- Ability to cover the columns to be returned.
- Index write overhead and storage size.

With a composite B-tree, equality predicates on the leading prefix are usually crucial. Once a range condition is encountered on a column, the ability to use subsequent columns to further narrow the scan range may be limited depending on the DBMS and index organization. Inspect key columns, seek/range predicates, and residual predicates in the plan.

## 8. NULL, IS NULL, and Partial Indexes

`IS NULL` predicates can leverage an index in many DBMSs, but how `NULL`s are stored and searched depends on the index type and product. Do not assume `NULL` is always excluded from a B-tree or handled identically across all DBMSs.

For example, an `orders` table has many open orders:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE closed_at IS NULL
ORDER BY created_at DESC;
~~~

If only a small percentage of rows have `closed_at IS NULL`, a partial index can be helpful in PostgreSQL:

~~~sql
CREATE INDEX orders_open_created_idx
ON orders (created_at DESC)
WHERE closed_at IS NULL;
~~~

The index only stores rows that satisfy the predicate. The query must include a predicate that the optimizer can prove matches the index condition. A smaller index can reduce storage size and read cost, though any operation modifying `closed_at` may still need to update index membership.

In SQL Server, a filtered index plays a similar role; in other DBMSs, check the corresponding feature. Verify the plan, number of filtered rows, and write overhead.

## 9. OR Across Different Columns and Dynamic Search Conditions

Search applications often have multiple optional filters. A common SQL pattern is:

~~~sql
SELECT order_id, customer_id, status
FROM orders
WHERE (@customer_id IS NULL OR customer_id = @customer_id)
  AND (@status IS NULL OR status = @status);
~~~

This pattern is easy to write and semantically sound, but parameter-dependent `OR` predicates can make it difficult for the optimizer to pick a single good plan for every filter combination. When a parameter is `NULL`, one branch becomes `TRUE` and the query may have to read a large amount of data. When a parameter is highly selective, a seek plan may be far better.

Options:

- Use separate SQL statements for common filter combinations.
- Use parameterized dynamic SQL to include only the predicates actually needed in the statement.
- For SQL Server, evaluate `OPTION (RECOMPILE)` or parameter-sensitive plan strategies depending on version and workload.
- For PostgreSQL, evaluate custom vs. generic plans for prepared statements when parameter distributions vary significantly.
- For MySQL, check prepared statements and how the optimizer handles the specific conditions.

Dynamic SQL must use bind parameters for data values. Never concatenate user input directly into SQL strings. Restrict and validate column names, operators, or sort orders if they are chosen dynamically, because identifiers cannot be bound like normal data values.

## 10. SARGable Does Not Guarantee an Index Seek

Even when a predicate is SARGable, the optimizer may choose a Table Scan or Sequential Scan. This can be the right decision when:

- The condition returns a large portion of the table's rows.
- The table is small or fits completely in cache.
- Index access would cause too many random row lookups.
- The query needs many columns not present in the index.
- Statistics indicate a scan is cheaper.
- Current load makes a scan plan lower in total cost.

For example, the `status` column is indexed, yet a query fetches 90% of rows with `status <> 'ARCHIVED'`. A sequential scan can read pages contiguously and be cheaper than traversing the index and performing table lookups for nearly every row.

Therefore, the goal is to give the optimizer viable access choices and verify with the execution plan, rather than forcing every query to use an index. Index hints can become counterproductive when data or parameter distributions change.

## 11. Comprehensive Example: Rewriting a Date Predicate

Suppose an application has an `events` table with hundreds of millions of rows and an index:

~~~sql
CREATE INDEX events_created_at_idx
ON events (created_at);
~~~

Reporting query:

~~~sql
SELECT COUNT(*)
FROM events
WHERE CAST(created_at AS DATE) = DATE '2026-11-19';
~~~

The plan may show a wide scan and a filter removing many rows because `CAST` is applied to the column.

Rewrite:

~~~sql
SELECT COUNT(*)
FROM events
WHERE created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-20 00:00:00';
~~~

Verification workflow:

1. Run both queries on the same data and under the same timezone context.
2. Compare result counts to ensure equivalence.
3. Inspect the execution plans of both queries.
4. Verify whether the index predicate contains both time bounds.
5. Compare rows and buffers/pages read, execution time, CPU, and I/O.
6. Measure under representative load, not just a single warm-cache run.

If both queries return the same result while the new plan reads fewer pages and latency consistently improves, the rewrite is proven effective. If the optimizer still chooses a scan, the time range may contain most of the table or the scan cost may genuinely be lower; in that case, revisit the reporting requirement, time-based partitioning, or storage layout.

## 12. Workflow for Identifying Non-SARGable Predicates

Follow these steps:

1. **Select the query to optimize.** Use workload statistics or traces to identify queries with significant total time, p95/p99 latency, frequency, or I/O.
2. **Collect the execution plan.** Inspect the estimated plan and actual plan when safe to measure. Record the DBMS version, parameters, statistics, and load level.
3. **Find expensive scans or filters.** Identify operators that read many rows/pages while returning few rows.
4. **Inspect the predicates.** Distinguish Seek Predicate/Index Cond from residual Predicate/Filter; look for functions on columns, arithmetic operations, casts, leading wildcards, or optional `OR`s.
5. **Check data types.** Compare column types with bind parameter types; look for implicit conversions and mismatched collations.
6. **Cross-check against indexes.** Check the leading column, column order, sort direction, partial/filtered conditions, and returned columns.
7. **Form a concrete hypothesis.** For example: "Applying `CAST` on `created_at` prevents the condition from using a B-tree range seek."
8. **Rewrite or design an appropriate expression.** Preserve semantics, `NULL` behavior, timezone, collation, precision, and duplicates.
9. **Re-measure.** Compare the plan, rows read, rows filtered out, logical/physical reads, CPU, duration, and p95/p99 latency.
10. **Assess the broader workload.** Check write overhead, index storage size, other queries, and behavior when parameters change.

In PostgreSQL, you can use `EXPLAIN (ANALYZE, BUFFERS)` for read queries in an appropriate environment. In SQL Server, inspect the Actual Execution Plan, Seek Predicates, Predicate, and implicit conversion warnings. In MySQL, inspect access type, key, used key parts, range, and iterator details. Names and formatting vary by version.

## 13. Cases Requiring Caution When Rewriting

### Preserving NULL Logic

SQL uses three-valued logic. For example, negating a condition does not automatically include `NULL` in the results. Rewriting predicates using De Morgan's laws or altering `NOT` can change the returned rows if `NULL` is not handled properly.

### Preserving Numeric Types and Precision

Moving an operation from the column to the constant can alter calculation types, rounding, overflow, or floating-point results. Check precision/scale, data types, and value domains.

### Preserving Date/Time and Timezones

When converting a date-extraction function into a time range, determine the exact timezone, timestamp precision, and calendar-day rules. Using a half-open interval usually avoids upper-bound bugs, but both bounds must be calculated accurately according to business logic.

### Preserving Collation and String Comparison

String comparisons are affected by collation, case sensitivity, accents/diacritics, Unicode, and trailing/whitespace rules. Do not remove normalization functions or change collations if comparison results change.

### Avoiding Over-Optimization via Excessive Indexing

Every new index consumes storage and must be updated on `INSERT`, `UPDATE`, and `DELETE`. Expression indexes and partial indexes also carry maintenance costs. Before creating one, verify that queries actually use it and that the benefit outweighs the cost.

## 14. Quick Reference Table

| Predicate Pattern | Potential Issue | Approaches to Evaluate |
|---|---|---|
| `LOWER(email) = ...` | Function applied to column | Expression index, generated column, or data normalization |
| `DATE(created_at) = ...` | Function/cast on datetime column | Half-open range on original column |
| `price * 1.1 > ...` | Arithmetic on column | Move to constant side if type and semantics are preserved |
| `VARCHAR` column vs. numeric parameter | Implicit conversion | Bind parameter with the matching type |
| `name LIKE '%abc%'` | No fixed B-tree prefix | Trigram, full-text, or appropriate search index |
| `customer_id = ? AND created_at >= ?` | Mismatched index column order | Evaluate composite index tailored to workload |
| `(@p IS NULL OR col = @p)` | Optional predicate, parameter-dependent OR | Specialized SQL statements or parameterized dynamic SQL |
| `col IS NULL` | Depends on index type and NULL ratio | Check index or partial/filtered index |
| `status <> 'CLOSED'` | May return most of the table | Compare scan vs. index cost; check NULLs |
| `col1 = ? OR col2 = ?` | Needs to combine multiple branches | Bitmap/index merge or `UNION` when equivalent |

The examples above are signals to investigate, not absolute rules. A DBMS may optimize an expression using an expression index, bitmap, range transformation, or product-specific mechanism. Always verify the execution plan on your exact version and data.

## 15. Checklist Before and After Rewriting Predicates

- [ ] Identified the resource-intensive query and predicate.
- [ ] Distinguished index access predicates from post-read filter predicates.
- [ ] Checked functions, arithmetic, casts, bind parameter types, and collations.
- [ ] Evaluated `LIKE`, `OR`, `NOT`, `IN`, and optional conditions for the target DBMS.
- [ ] Checked column order in composite indexes.
- [ ] Considered row selectivity and whether a scan is cheaper than a seek.
- [ ] Preserved `NULL` handling, numeric precision, timezones, and comparison rules.
- [ ] Compared result sets before and after the rewrite.
- [ ] Confirmed the plan uses the appropriate predicate in Seek Predicate / Index Cond or equivalent.
- [ ] Measured rows/pages read, CPU, I/O, latency, and p95/p99 under representative load.
- [ ] Checked write overhead, index storage size, and impact on other queries.

SARGable predicates give the database the opportunity to locate data via an index using appropriate keys or ranges. To identify them, read the predicates in the execution plan, look for transformations on columns, incompatible type conversions, and conditions that do not match the index order. When rewriting, preserve SQL semantics and verify with rows read, execution plans, latency, and overall workload impact. That is how you turn a syntax change into evidence-backed performance improvement.
