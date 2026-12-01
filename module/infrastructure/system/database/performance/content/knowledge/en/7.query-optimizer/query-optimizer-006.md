# Prepared Statements, Parameterization, and Plan Selection

## Learning Objectives

After this lesson, you will be able to:

- Explain how a prepared statement separates SQL structure from parameter values and supports statement reuse.
- Distinguish the security benefit of parameterization from the performance benefit of plan reuse.
- Describe how the optimizer chooses a plan based on statistics, data types, and parameter selectivity.
- Recognize parameter sensitivity, parameter sniffing, and cases where a shared plan does not fit all values.
- Measure, compare, and choose a plan strategy suited to the real workload.

## 1. Why Are Prepared Statements and Parameterization Needed?

In the DATABASE_PERFORMANCE module, query optimization must rest on workload measurement, statistics, and execution plans. An application often sends the same SQL pattern repeatedly, changing only values such as customer ID, order status, or date range. If each call sends a different SQL string, the DBMS may have to parse and plan repeatedly, while making it harder to group executions belonging to the same query pattern.

A prepared statement lets an application prepare the SQL structure once and execute it multiple times with different parameter values. Parameterization keeps the SQL structure fixed and passes data separately through typed parameters.

For example, instead of embedding literal values directly in the string:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID';
```

the application sends a parameterized statement template:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = $1
  AND status = $2;
```

At execution time, the application passes `42` and `'PAID'` as values. The statement structure does not change with input data.

Parameterization provides two distinct benefits to keep separate:

- **Security and correctness:** data is passed as values rather than interpreted as SQL syntax. This helps prevent SQL injection when using the bind parameter API properly.
- **Performance:** a stable SQL template can allow the driver or DBMS to reuse prepared state, plans, or related metadata, reducing parse and planning overhead in certain situations.

Parameterization does not guarantee every execution will use the same good plan. The optimizer still considers statistics and input value characteristics; sometimes separate plans per parameter group outperform a single shared plan.

## 2. Execution Lifecycle of a Statement

Depending on the DBMS and protocol, steps may be split or merged differently, but a SQL statement generally goes through these conceptual stages:

1. **Parse:** check syntax and build a structural representation of the SQL statement.
2. **Resolve and semantic check:** identify tables, columns, functions, permissions, and data types.
3. **Rewrite:** apply DBMS rewrite rules, such as view expansion or rule transformations.
4. **Plan/optimize:** estimate row counts, CPU/I/O costs, and choose access paths, join orders, join algorithms, sorts, or aggregates.
5. **Bind:** attach actual values to parameter slots according to the DBMS protocol and mechanism.
6. **Execute:** run the plan, read/write data, and return results.

In some DBMSs, binding occurs before or during plan selection; some systems generate plans tailored to parameter values. Therefore, do not treat the order above as a rigid, identical pipeline across every product.

A prepared statement usually holds an identifier or prepared object scoped to a connection, session, or driver cache mechanism. On re-execution, the application sends a new set of values rather than resending and re-building the entire SQL structure.

This can reduce parse and plan cost when the same statement is called frequently. However, the benefit depends on reuse frequency, driver implementation, cache scope, DBMS caching behavior, and whether the plan has to be rebuilt.

## 3. Parameterizing Properly

### Passing Values via Bind Parameters

Use the parameterization API of your driver or ORM. For example, Java JDBC:

```java
String sql = "SELECT order_id, total_amount "
        + "FROM orders "
        + "WHERE customer_id = ? AND status = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);
    statement.setString(2, status);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long orderId = result.getLong("order_id");
            BigDecimal total = result.getBigDecimal("total_amount");
            // Process result
        }
    }
}
```

The JDBC example illustrates passing data separately from SQL structure. In practice, choose setters matching column types and manage connections according to the application lifecycle.

Never concatenate user input into SQL:

```java
// Unsafe: input data becomes part of the SQL syntax
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
```

When `email` comes from a user, special strings can alter the statement's meaning. Using bind parameters ensures values are handled strictly as data.

### Parameters Cannot Replace Table Names, Column Names, or Keywords

Bind parameters generally represent expression values only. A normal parameter cannot replace a column name, table name, `ASC`/`DESC` direction, or an arbitrary SQL syntax fragment.

If sorting must follow user selection, map the selection against an allowlist of column names and sort directions:

```java
String sortColumn = switch (requestedSort) {
    case "date" -> "created_at";
    case "amount" -> "total_amount";
    default -> "order_id";
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT order_id, created_at, total_amount "
        + "FROM orders ORDER BY " + sortColumn + " " + direction;
```

In this example, the interpolated fragments come strictly from an application-controlled allowlist. All other data values should still be bound via parameters.

### Use Matching Data Types

Parameter types should match column types. If a column is `BIGINT` yet the application binds a character string, the DBMS may perform an implicit type conversion. Depending on the DBMS, that conversion can distort cardinality estimates or prevent the predicate from using the desired index access path.

For instance, if `customer_id` is a big integer, bind an integer with the corresponding setter. Avoid casting the column in the predicate unnecessarily:

```sql
-- Can prevent using a standard index on customer_id
WHERE CAST(customer_id AS VARCHAR(30)) = ?

-- Usually more favorable when the parameter matches the column type
WHERE customer_id = ?
```

Index usability also depends on the DBMS, collation, operators, and expressions. Verify via the execution plan rather than inferring solely from SQL appearance.

## 4. Statement Reuse vs. Execution Plan Reuse

Two concepts are frequently confused:

- **Prepared statement reuse:** the application or driver retains the prepared statement object to invoke it again without rebuilding and resending full SQL text.
- **Execution plan reuse:** the DBMS retains the optimized plan and reuses it across compatible executions.

The two are related but not synonymous. A prepared statement can still be re-prepared or re-planned when necessary. Conversely, a DBMS can cache plans for repeatedly submitted SQL even if the application never calls an explicit prepared statement API.

The plan cache typically relies on statement identity, parameter types, and certain execution context attributes. Exact cache keys vary across DBMSs. Factors such as SQL text, data types, schema, permissions, session settings, object versions, or statistics changes determine whether a plan is reused or recompiled.

Reuse helps when:

- The same SQL pattern is called frequently.
- Parse/plan cost is significant relative to execution time.
- Parameter distribution is fairly uniform or one generic plan fits well.
- The plan is not frequently invalidated by schema changes or other triggers.

Reuse may offer little benefit when a statement runs once, queries are heavily dominated by execution cost, cache churn occurs, or parameter selectivities vary so much that separate plans are required.

## 5. Why Can One SQL Statement Need Multiple Plans?

The optimizer typically uses statistics to estimate how many rows satisfy a predicate. Statistics can include distinct value counts, value frequencies, histograms, NULL fraction, and multi-column correlation data. These estimates influence choices among index scan, table scan, nested loop, hash join, merge join, and other alternatives.

Suppose `orders` has 50 million rows. A few large customers generate 20% of all orders, while most customers have only dozens of orders. The statement:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = ?;
```

can behave in two ways:

- For a small customer, an index on `customer_id` can locate a few dozen rows very quickly.
- For a large customer, the query can return millions of rows; a sequential scan or another plan may cost less than performing millions of index lookups.

If the DBMS picks a plan based on the first parameter value and reuses it for every customer, the plan may suit one group well and perform poorly for the other. This is parameter sensitivity.

In SQL Server, a plan strongly shaped by the parameter value used during compilation is commonly called parameter sniffing. PostgreSQL has mechanisms for choosing between custom plans and generic plans for prepared statements. Oracle has mechanisms such as bind peeking and adaptive cursor sharing. Exact names and behaviors depend on the DBMS and version.

Not every difference across parameters requires multiple plans. If returned row counts and optimal access paths remain similar, a shared plan is usually efficient and saves compilation overhead.

## 6. Generic Plan vs. Custom Plan

This is a useful distinction when analyzing prepared statements:

- **Generic plan:** a plan built to serve many parameter values. The optimizer does not rely on a specific runtime value, or uses general parameter selectivity estimates.
- **Custom plan:** a plan built using the parameter values of a specific execution, allowing it to exploit that specific value's selectivity.

| Characteristic | Generic plan | Custom plan |
| --- | --- | --- |
| Planning cost | Can be lower when reused many times | Incurred per execution or whenever re-planning is triggered |
| Parameter adaptability | One plan must fit many values | Can optimize for the current value |
| Suitable when | Parameter distribution is relatively uniform | Selectivity varies widely across values |
| Risk | A compromise plan may perform poorly on extreme groups | Planning cost rises and many plans may be generated |

Neither choice is universally better. A custom plan that works great for a heavy query can spend substantial planning time if called tens of thousands of times per second. A generic plan cuts compile overhead yet can choose the wrong access strategy for a rare or ultra-common value.

### Example with PostgreSQL

In PostgreSQL, `PREPARE` creates a prepared statement within the session:

```sql
PREPARE orders_by_customer(bigint) AS
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = $1;

EXPLAIN EXECUTE orders_by_customer(42);
```

`EXPLAIN EXECUTE` reveals the plan used for that invocation. When PostgreSQL uses a custom plan, expressions in the plan typically show the concrete parameter literal; with a generic plan, the parameter may still appear as `$1`.

For controlled testing, PostgreSQL provides `plan_cache_mode` in supported versions:

```sql
-- Force planning with the execution's parameter value for comparison
SET plan_cache_mode = force_custom_plan;
EXPLAIN EXECUTE orders_by_customer(42);

-- Force using a generic plan for comparison
SET plan_cache_mode = force_generic_plan;
EXPLAIN EXECUTE orders_by_customer(42);

DEALLOCATE orders_by_customer;
```

This is a diagnostic and comparison tool, not a recommendation to turn on a forced mode globally. Check documentation for your exact PostgreSQL version, measure multiple representative values, and restore settings appropriately after testing.

### Example with SQL Server

SQL Server can execute parameterized SQL using `sp_executesql`. The statement and parameter type declarations are passed separately:

```sql
EXEC sys.sp_executesql
    N'SELECT OrderId, CreatedAt, TotalAmount
      FROM dbo.Orders
      WHERE CustomerId = @customerId',
    N'@customerId bigint',
    @customerId = 42;
```

Parameter types should match column types. SQL Server can reuse plans for compatible statements, though the parameter value at compile time and data distribution can affect plan quality. Query Store, execution plans, and version-dependent parameter-sensitive plan features can assist investigation; verify which features exist on your running version.

## 7. Recognizing Plans Unsuited to Parameters

Signs worth investigating include:

- The same query fingerprint shows huge runtime differences across parameter values.
- Some values run fast while others run slowly even though SQL and configuration are unchanged.
- The plan shows estimated rows diverging widely from actual rows.
- The plan uses a nested loop with very high loop counts or scans a table when an index seek would fit.
- A query exhibits high planning or compile time relative to execution time.
- The plan changes after updating statistics, creating an index, or data changes.
- Only one connection or application experiences different latency due to differing session settings, parameter types, or caches.

Do not conclude parameter sniffing merely because one query ran slowly. Rule out causes such as rising I/O, cold caches, lock waits, network issues, connection pooling, data changes, stale statistics, or differing concurrent load.

### Analyzing Estimates vs. Actual Row Counts

When reading an execution plan, focus on nodes with large discrepancies between estimated rows and actual rows. Discrepancies can lead the optimizer to choose an unsuitable join order or algorithm. Check further:

- Whether predicates use the right columns and data types.
- Whether statistics are fresh and detailed enough for the data distribution.
- Whether columns are correlated while the optimizer assumes independence.
- Whether implicit conversions or column expressions inhibit index usage.
- Whether test parameters represent common, rare, and extreme groups.

## 8. Addressing Parameter-Dependent Plans

Choose an intervention based on verified root causes. Do not force recompilation or add indexes merely because a plan looks different from what you expected.

### Update and Improve Statistics

If estimates are wrong because statistics are stale or lack distribution detail, consider updating statistics, increasing histogram resolution, or using multi-column statistics where supported by the DBMS. Weigh statistics collection cost and potential plan shifts across other queries.

### Segment Queries by Business Case

If certain parameter values represent two starkly different access patterns, you can design distinct query branches for each group. For example, a small-customer lookup and a large-customer reporting query may need different pagination or aggregation strategies.

Avoid spawning too many SQL variants merely to evade the cache. Every variant increases maintenance complexity and can inflate cached plan counts.

### Use Custom Plans or Selective Recompilation

Some DBMSs allow requesting re-planning or recompilation for a specific statement. This can fix highly parameter-sensitive queries, though it increases CPU and planning latency. Apply narrowly and measure total cost.

### Use Hints Only with Evidence

Optimizer hints or query hints constrain the optimizer's choices. They are DBMS-specific measures that easily become outdated as data and statistics evolve. Use them only after measuring alternatives, understanding side effects, and establishing a review process.

### Design Appropriate Indexes and SQL

An index may help one parameter group while adding write overhead and storage cost. SQL can be rewritten to separate special cases, reduce intermediate rows, or eliminate non-sargable expressions. Every change must be verified under the same workload and parameter distribution.

## 9. SQL Patterns That Easily Degrade Plan Quality

### Optional Conditions with OR

A common pattern:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = $1
  AND ($2 IS NULL OR status = $2);
```

This pattern is convenient for an API with optional filters, yet the `OR` condition can complicate estimation and access path selection, depending on the DBMS. If the two cases behave differently, creating two explicit statement templates—one filtering only by customer and one also filtering by status—can help. Balance plan quality benefits against statement variant count.

### Functions or Casts on Columns

```sql
-- A function on a column can make standard indexes hard to use
WHERE LOWER(email) = $1;
```

If the query cannot change representation, consider an expression index where supported by the DBMS. Another option is normalizing values on write and querying the normalized column. Never alter comparison semantics or collation just to force index usage.

### LIKE and Leading Wildcards

`LIKE 'abc%'` can leverage certain index types depending on collation and DBMS; `LIKE '%abc'` generally cannot use a standard B-tree for prefix lookup. Parameterization does not change this property. For substring containment search, consider full-text, trigram, or appropriate search mechanisms.

### Variable-Length IN Lists

Generating distinct SQL for every `IN` list length can reduce statement or plan reuse. Some DBMSs support array parameters, table-valued parameters, or temporary tables. Choose an approach suited to your driver and DBMS while measuring data transfer cost and row estimation.

## 10. Prepared Statements and Connection Pools

Prepared statements may be scoped to a session or connection. When an application uses a connection pool, consecutive calls can hit different connections. If a statement exists only within one session, switching connections can force the application to re-prepare.

Check the following:

- Does the driver cache prepared statements on the client side?
- How are prepared statements named and within what session scope are they held?
- Does the pool use sticky connections, transaction pooling, or multiplexing?
- Does the proxy or connection pooler support prepared statements over the active protocol?
- Are statements closed or deallocated promptly to avoid holding resources?
- Do schema migrations or data type changes require statements to be re-prepared?

Do not assume a prepared statement persists across all connections just because the application calls `prepareStatement`. Exact behavior depends on the driver, pool, proxy, and DBMS. Measure prepare counts, prepare time, cache hits/misses if exposed, and recompiled plan counts.

## 11. Measurement and Strategy Selection Workflow

1. **Select query fingerprint and workload.** Identify frequently called SQL, common/rare parameter groups, and improvement targets.
2. **Collect baseline.** Record call counts, total time, average time, and latency percentiles if available; separate planning, execution, and resource wait times when supported by tooling.
3. **Choose representative parameter sets.** Include high-selectivity, low-selectivity, common, rare, NULL, and business boundary values.
4. **Read the execution plan.** Compare estimated rows, actual rows, scan types, joins, sorts, blocks read, and memory usage.
5. **Compare plans across parameters.** Check generic/custom behavior or different compilations; identify which parameter groups are affected.
6. **Check data types and statistics.** Look for implicit conversions, stale statistics, wrong cardinality, and unmodeled column correlations.
7. **Test one controlled change.** Adjust statistics, SQL, indexes, or plan strategy; record configuration and rationale.
8. **Re-measure under equivalent conditions.** Use the same data, arrival rate, concurrency, cache state, and parameter distribution.
9. **Evaluate full workload.** Compare throughput, p50/p95/p99, CPU, I/O, planning time, cache footprint, and performance of other queries.
10. **Monitor after deployment.** Watch for plan regressions, cache churn, and shifting data distributions over time.

Example test matrix:

| Parameter group | Characteristics | Question to answer |
| --- | --- | --- |
| Common values | Appear frequently, moderate selectivity | Is the plan efficient for the majority of load? |
| Rare values | Few matching rows | Can index seek or nested loop run efficiently? |
| Very common values | Return many rows | Is a scan or different join plan needed? |
| NULL or omitted filter | Optional filter branch | Does the SQL cause misestimation or block index usage? |
| Boundary values | Date ranges, largest tenant, long lists | Do row counts and resource needs change dramatically? |

## 12. Common Mistakes

- **Assuming prepared statements are always faster.** For one-off queries or cases needing parameter-specific plans, preparation overhead and a generic plan may not pay off.
- **Assuming one SQL statement has only one good plan.** Skewed data can require different access strategies for different parameter groups.
- **Using mismatched parameter types.** Implicit conversions can distort estimates and inhibit index usage.
- **Concatenating strings for column names from input.** Parameters cannot bind identifiers; use an allowlist for dynamic syntax parts.
- **Forcing recompile every time.** Compilation cost can become a CPU bottleneck.
- **Adding hints without measuring.** Hints can lock the system into a bad plan as data changes.
- **Evaluating with a single parameter value.** Test multiple value groups and the workload's actual parameter distribution.
- **Ignoring connection pools.** Statements may live only on a specific connection or session.
- **Looking only at execution time.** Check planning time, lock waits, I/O, actual rows, and total cost.

## 13. Deployment Checklist

- [ ] Input values are bound via the parameterization API.
- [ ] Dynamic table names, column names, and sort directions come strictly from an allowlist.
- [ ] Parameter types are compatible with column types.
- [ ] Lifetime and cache scope of prepared statements have been verified.
- [ ] Driver, connection pool, and proxy support for the chosen prepare mechanism has been verified.
- [ ] Parse/plan cost and reuse rates have been measured.
- [ ] Sensitivity across common, rare, and extreme parameter groups has been tested.
- [ ] Estimated rows have been compared against actual rows and statistics quality checked.
- [ ] Generic/custom plan behavior or the DBMS equivalent has been evaluated.
- [ ] Changes to hints, recompiles, SQL, or indexes are backed by measurement evidence.
- [ ] Throughput, p95/p99, CPU, I/O, and related queries have been checked after the change.
- [ ] A plan exists to monitor for plan regressions and revisit when data distribution shifts.

## Conclusion

Prepared statements and parameterization separate data from SQL structure, improve security, and can reduce preparation overhead when statements repeat. However, statement reuse does not mean a single execution plan always fits every parameter value. The optimizer still depends on statistics, selectivity, and data distribution; heavily skewed values may need custom plans or a different query structure. Check data types, cache scope, connection pooling, and execution plans across multiple parameter groups, then re-measure on a representative workload to pick a strategy that performs well system-wide.
