# Organizing Complex SQL While Keeping Execution Plans Inspectable

Complex SQL does not have to be unmaintainable SQL. A query with multiple conditions, CTEs, and aggregations can still be easy to inspect if it is organized into clear data steps, has explicit input/output contracts, and provides a way to obtain the exact SQL and parameter types the application actually executes.

In MyBatis, the challenge is that the SQL visible in XML is not necessarily the final SQL: dynamic tags choose different branches, `foreach` produces varying numbers of placeholders, and plugins may further rewrite the SQL. To inspect an execution plan, you must connect mapper source code to the statement at the JDBC/database boundary.

This guide shows how to organize complex queries, prepare plan-analysis scenarios, and read results while preserving accurate data semantics. The `EXPLAIN`, CTE, and pagination examples use PostgreSQL; other databases have their own tools, syntax, and interpretation rules.

## 1. Keep three distinct contracts linked together

| Contract | Contents |
|---|---|
| Business contract | Which rows are returned, what each row represents, and what tenant/permission scope applies? |
| MyBatis contract | What parameter names and types exist, which dynamic SQL branches exist, and how results map? |
| Execution contract | Which SQL and bind types does the database receive, how much data does it process, and what resources does it use? |

For example, a report of "total paid order value by customer within a time range" must clarify:

- Does the time range apply to order creation time or payment time?
- Which stored total on the order is summed, and does it reflect refunds?
- One report row represents one customer.
- Only orders belonging to the permitted tenant are included.
- Does a product filter mean orders containing at least one matching product, or summing only the value of matching order lines?

Without answering these questions first, tuning a plan may simply make a semantically wrong query run faster.

## 2. Place SQL where it can be read and reasoned about independently

For long queries, XML mappers typically let you view the entire SELECT, JOIN, predicates, grouping, and ordering together. There is no need to split a query into strings concatenated across multiple Java classes just to avoid a long XML file.

One organizational unit might include:

```text
report/
  CustomerOrderReportCriteria
  CustomerOrderSummary
  CustomerOrderReportService
  CustomerOrderReportMapper
  CustomerOrderReportMapper.xml
```

You should be able to navigate from mapper method to statement ID, from statement ID to result map, and from result map to output DTO without chasing a long chain of helpers.

CTE and fragment names should describe datasets or processing stages, such as `filtered_orders` and `customer_totals`. Names like `temp1`, `data2`, or `commonSql` do not help explain meaning or where cost arises.

Not every SELECT needs its own file. A reasonable boundary is a group of related use cases or reports sharing contracts and data.

## 3. Example: customer total summary report

Suppose we need:

```text
One row = one customer.
Include only PAID orders belonging to the current tenant.
Filter order creation time in the range [fromTime, toTime).
If productIds is provided, include only orders with at least one item in that set.
Sum total_amount across the selected orders.
Return customers whose total reaches minTotalAmount.
Sort by total descending, using customerId as a tie-breaker.
```

Here `total_amount` is the order value in the example data model. It does not automatically equate to net collected revenue or post-adjustment value. If the business needs a different metric, change the source and formula accordingly.

A projection in Java 17 or newer can be:

```java
public record CustomerOrderSummary(
    Long customerId,
    String customerName,
    Long paidOrderCount,
    java.math.BigDecimal totalOrderAmount,
    java.time.LocalDateTime lastOrderCreatedAt
) {
}
```

The example assumes SQL timestamp types and application conventions align with `LocalDateTime`. Time-zone rules must be established separately rather than inferred from the Java type name.

## 4. Structure the query into meaningful datasets

The following XML example splits the work into two steps: selecting matching orders, then aggregating by customer:

```xml
<sql id="customerOrderSummarySql">
  WITH filtered_orders AS (
    SELECT
      o.tenant_id,
      o.id,
      o.customer_id,
      o.total_amount,
      o.created_at
    FROM purchase_order o
    WHERE o.tenant_id = #{tenantId}
      AND o.status = 'PAID'
      AND o.created_at &gt;= #{fromTime}
      AND o.created_at &lt; #{toTime}
      <if test="productIds != null and productIds.size() > 0">
        AND EXISTS (
          SELECT 1
          FROM order_item i
          WHERE i.tenant_id = o.tenant_id
            AND i.order_id = o.id
            AND i.product_id IN
            <foreach collection="productIds"
                     item="productId"
                     open="(" separator="," close=")">
              #{productId}
            </foreach>
        )
      </if>
  ),
  customer_totals AS (
    SELECT
      tenant_id,
      customer_id,
      COUNT(*) AS paid_order_count,
      SUM(total_amount) AS total_order_amount,
      MAX(created_at) AS last_order_created_at
    FROM filtered_orders
    GROUP BY tenant_id, customer_id
  )
  SELECT
    c.id AS customer_id,
    c.display_name AS customer_name,
    t.paid_order_count,
    t.total_order_amount,
    t.last_order_created_at
  FROM customer_totals t
  JOIN customer c
    ON c.tenant_id = t.tenant_id
   AND c.id = t.customer_id
  WHERE t.total_order_amount &gt;= #{minTotalAmount}
  ORDER BY t.total_order_amount DESC, c.id ASC
  LIMIT #{limit}
</sql>

<select id="findCustomerOrderSummary"
        resultMap="customerOrderSummaryMap">
  <include refid="customerOrderSummarySql"/>
</select>
```

Notable decisions:

- `EXISTS` filters orders by item presence, so it does not multiply order rows before summing amounts.
- The half-open time interval uses `>= fromTime` and `< toTime`; no date function needs to be applied to the column in this example.
- Tenant appears in both the filter predicate and relevant join keys.
- Aggregation happens before joining customer names.
- `LIMIT` applies to the aggregated customer output, not to the input orders.

You must assume and verify customer uniqueness on `(tenant_id, id)`. If the final join is no longer one-to-one, results can still be multiplied.

In this example, null or empty `productIds` means no product filtering. That must be an explicit API decision. Do not apply the same "empty means skip predicate" rule to an ID set representing access permissions if empty must mean seeing no data at all.

## 5. Result map is part of the query contract

An explicit constructor mapping can be declared:

```xml
<resultMap id="customerOrderSummaryMap"
           type="example.report.CustomerOrderSummary"
           autoMapping="false">
  <constructor>
    <idArg column="customer_id" javaType="java.lang.Long"/>
    <arg column="customer_name" javaType="java.lang.String"/>
    <arg column="paid_order_count" javaType="java.lang.Long"/>
    <arg column="total_order_amount" javaType="java.math.BigDecimal"/>
    <arg column="last_order_created_at"
         javaType="java.time.LocalDateTime"/>
  </constructor>
</resultMap>
```

Fast SQL that maps the wrong type or loses precision is still a bug. For instance, large counts require a wide-enough type; decimal currency should not be unintentionally converted to floating-point types.

Use stable aliases for expressions and colliding column names. When refactoring SQL, recheck row counts, value semantics, and mapping—not just whether the query runs without error.

## 6. Fragments enable reuse without hiding structure

`<sql>` and `<include>` are useful for sharing a meaningful unit of SQL, such as a stable column list or shared predicate set.

However, too many tiny fragments can make a SQL statement readable only after assembly:

```text
SELECT lives in fragment A
FROM lives in fragment B
aliases are defined in fragment C
predicates using those aliases live in fragment D
```

Readers will struggle to tell which join increases row counts or whether a condition applies before or after aggregation.

A fragment should have a concise contract:

- Which aliases must exist?
- Which parameters does it use?
- Does it include `WHERE`, or only a predicate starting with `AND`?
- Does it introduce new placeholders or aliases?
- Can it be used in a count query or only in a data query?

Shared fragments are not a reason to merge semantically different queries into one statement with dozens of flags. When shapes or semantics clearly diverge, separate queries are easier to inspect.

## 7. CTEs are an expressive tool, not an optimization guarantee

CTEs let you name intermediate datasets. However, you cannot conclude "splitting into CTEs makes it faster" or "every CTE materializes a temporary table."

How a database inlines, materializes, or optimizes CTEs depends on the DBMS, version, query structure, and relevant options. You must read the plan in the target environment.

Similarly, rewriting a subquery as a JOIN or a JOIN as EXISTS does not guarantee improvement. Preserve semantics first, then measure with representative data scenarios.

An aggregation query with `LIMIT 20` at the end may still need to read and aggregate vast numbers of orders to find the top 20 customers. Do not use a small result size as a proxy for input work performed.

## 8. Distinguish three forms of SQL to observe

```text
Source SQL in XML/annotations
  -> SQL after dynamic branch selection and placeholder generation
  -> Final SQL at JDBC after relevant transformations
```

For example, a three-element `foreach` creates three placeholders. A pagination plugin may append `LIMIT`, or a tenant plugin may inject predicates after MyBatis constructs the initial `BoundSql`.

When recording a slow case, capture:

| Information | Reason |
|---|---|
| Statement ID | Connects metrics to mapper and use case |
| Final SQL and dynamic branch | Distinguishes query shapes |
| Parameter count and types | Affects binding, plan choice, and type-conversion errors |
| Representative values or distribution traits | Rare vs. common values can require different plans |
| Relevant vendor/driver/configuration | Identical SQL can be processed differently |
| Returned rows and per-layer timing | Separates database work from data transfer and mapping |

Do not log raw sensitive data merely for diagnostic convenience. You can log statement IDs, branch types, list sizes, time ranges, and controlled parameter samples in analysis environments.

## 9. Use BoundSql to inspect constructed dynamic SQL

In a test or internal diagnostic utility, you can obtain the SQL after `BoundSql` construction:

```java
Configuration configuration = sqlSessionFactory.getConfiguration();
MappedStatement statement = configuration.getMappedStatement(
    "example.report.CustomerOrderReportMapper.findCustomerOrderSummary"
);

// parameters must match the names and types expected by mapper/XML.
BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings = boundSql.getParameterMappings();

System.out.println(sql);
for (ParameterMapping mapping : mappings) {
    System.out.println(
        mapping.getProperty()
        + " | javaType=" + mapping.getJavaType().getName()
        + " | jdbcType=" + mapping.getJdbcType()
        + " | handler=" + mapping.getTypeHandler().getClass().getName()
    );
}
```

This snippet is for inspecting SQL and metadata, not a full implementation that binds every parameter automatically.

Points to remember:

- `parameters` must match `@Param` naming, criteria objects, or the actual mapper structure.
- `foreach` and `bind` can generate additional parameters inside `BoundSql`; these are not necessarily direct fields on the root parameter object.
- A null parameter needs an appropriate type/`TypeHandler`; looking at values alone is insufficient to reproduce binding.
- `MappedStatement.getBoundSql(...)` does not prove it is the final SQL after all modifying plugins run.

If the application uses SQL-rewriting plugins, observe at a stage after those transformations, or at the appropriate JDBC boundary. A hook placed before rewriting plugins will still log SQL that is not what executes.

## 10. Do not reconstruct SQL by blindly replacing question marks

MyBatis logs often separate SQL containing `?` from parameter details. Merging them into a literal string can lose:

- Actual JDBC types and `TypeHandler` behavior.
- Representations of `NULL`, timestamps, Unicode, JSON, or binary data.
- Ordering and values of additional parameters.
- Meanings of `?` inside string literals or vendor-specific SQL operators.

A script replacing every `?` sequentially with quoted strings is not a reliable reproduction method.

For analysis, prefer keeping parameterized SQL with matching bind mechanisms and parameter types, or using database tools to inspect the actual executed statements. When you must generate a literal script for a test environment, perform typed conversion carefully and recognize that a literal query's plan may differ from the application's prepared statement.

## 11. Estimated EXPLAIN and EXPLAIN ANALYZE answer different questions

In PostgreSQL, you can start with:

```sql
EXPLAIN (FORMAT TEXT)
SELECT ...;
```

The output describes the plan and optimizer estimates. It helps inspect expected scans, joins, sorts, and row counts, but does not prove actual execution time.

To obtain actual execution data:

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT ...;
```

`ANALYZE` actually runs the statement to gather metrics. It can read large amounts of data, acquire locks, or invoke functions with side effects. For write statements, it executes the write; never treat this prefix as a harmless read-only preview.

Even a rolled-back transaction does not guarantee every external effect is undone, such as side effects outside database transactions. Choose a test environment and dataset suited to the statement under analysis.

Do not place `EXPLAIN ANALYZE` in production request paths as regular processing. It is a deliberate analysis tool that must stay separated from user-serving flows.

## 12. Create a diagnostic mapper in test environments

For queries not altered by plugins in special ways, you can reuse a fragment to create a diagnostic path in test configuration:

```xml
<select id="explainCustomerOrderSummary"
        resultType="string"
        useCache="false">
  EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
  <include refid="customerOrderSummarySql"/>
</select>
```

The corresponding mapper method returns `List<String>` to read plan lines. It must accept the same parameter structure as the data query.

This approach keeps dynamic SQL and `TypeHandler` processing flowing through MyBatis. However, it has limitations:

- A different statement ID may cause plugin filters to match differently.
- SQL starting with `EXPLAIN` may be parsed/rewritten differently by plugins than the original SQL.
- The prepared-statement path for an EXPLAIN statement may not reproduce all plan-cache decisions of the application statement.
- Local caches and other mechanisms must be controlled so each analysis run actually hits the database as intended.

Thus, this is a scoped tool, not automatic proof that every plugin-enabled application is measured accurately. When suspecting the real application plan differs, use database-side observability or suitable JDBC instrumentation to correlate actual SQL, binds, and execution paths.

Never expose a diagnostic mapper as an API allowing clients to pass arbitrary parameters or SQL.

## 13. Read plans by following row flow

Start with these questions:

1. Which tables and indexes does the database read?
2. Which predicates locate data directly, and which only filter after reading?
3. Where do estimated and actual row counts diverge?
4. Do joins multiply rows unexpectedly?
5. How many rows do sorts or aggregates process, and do they spill to temporary storage?
6. Is a node executed repeatedly a huge number of times?

Illustrative simplified plan snippet, not representing a specific measurement:

```text
Nested Loop
  -> Index Scan on purchase_order
       estimated rows: 100
       actual rows: 40000
  -> Index Scan on order_item
       actual rows: 3
       loops: 40000
```

What matters is not just seeing `Index Scan`. The output of the orders branch is much larger than estimated, causing the inner branch to loop 40,000 times. You should investigate data distribution, filter selectivity, statistics, and join choice.

In PostgreSQL plans, many `actual rows` and timing numbers are reported per iteration when `loops` is greater than 1. The product `rows × loops` helps estimate total work, keeping rounding and parallel-worker details in mind.

Do not sum times across every node to get a total: a parent node's time typically includes the work of its child nodes. Read the tree structure and stage metrics rather than summing every number on screen.

## 14. Index scans are not always good; sequential scans are not always bad

A sequential scan can be appropriate when a table is small or a query needs most of the table. An index scan can be inefficient if it has to fetch large numbers of scattered rows.

Signals to evaluate together:

| Signal | Follow-up question |
|---|---|
| Many rows discarded after scan | Can predicates locate rows earlier? |
| Large gap between estimated and actual rows | Are statistics, data skew, or column correlations adequately represented? |
| Nested loop repeats heavily | Is the outer input larger than expected, or is the inner index poorly suited? |
| Sort/aggregate uses large temporary data | Are input size, grouping keys, or memory budgets appropriate? |
| High buffer/page reads | How many pages is the query reading per result row produced? |
| Small LIMIT yet heavy work | Must aggregation or sorting process a large set before LIMIT applies? |

In `BUFFERS`, a shared hit means the page was present in the relevant buffer, not that accessing it is free. Shared reads also do not prove every byte came from physical disk, since OS cache layers also exist.

Metrics are evidence for asking the next question, not a rule saying "see one node and immediately add an index."

## 15. Analyze indexes from real filter and join patterns

In the report example, candidate areas to evaluate include:

```text
purchase_order:
  tenant_id, status, created_at

order_item:
  tenant_id, order_id, product_id

customer:
  appropriate unique key for tenant_id, id
```

These are column groups to evaluate, not a universally optimal default index set.

If `productId` is highly selective and the database chooses to drive from items, a different index order may fit better. If almost all orders are PAID, the selectivity of `status` differs from a system where few orders are PAID.

Factor in index cost on writes, storage footprint, and statistics updates. Do not add indexes just so every filter combination has one matching the SQL text.

How conditions are written also matters. Applying a function or cast to a column can prevent a standard index from being used as expected. Yet rewriting conditions must preserve exact date/time, null, and data-type semantics—not merely aim to make an index name appear in the plan.

## 16. Different parameters may require different plans

A plan that performs well for a small tenant does not prove it works for a tenant with millions of orders. A narrow date range behaves differently from a full year; a rare product behaves differently from one present in almost every order.

Prepare a representative scenario suite:

| Axis | Scenario examples |
|---|---|
| Tenant | Small, large, skewed distribution |
| Time range | Narrow, wide, no matching data |
| Product | Unfiltered, rare single ID, popular ID, long list within supported limits |
| Total threshold | Many groups qualify, very few qualify, none qualify |
| Page size | Small and large within API contract |
| Cache state | Cold run and warm runs per measurement method |

You do not need every meaningless combination, but you must cover cases capable of shifting selectivity or workload substantially.

With prepared statements, databases and drivers may switch preparation or plan-caching strategies after repeated executions. In PostgreSQL, plan selection for prepared statements can involve custom value-specific plans or generic plans depending on conditions and configuration.

Therefore, pasting literal-substituted SQL into an external client provides only partial evidence. When latency shifts after multiple calls or varies by connection, inspect bind types, preparation paths, and actual driver/database plan behavior.

## 17. Compare before/after refactoring on both results and work

A SQL refactoring workflow can proceed in order:

1. Document the query's semantics and create test data able to catch errors.
2. Save representative parameter scenarios along with environment details.
3. Measure the current query and inspect its plan.
4. Change one intentional factor at a time: query structure, index, or data-access design.
5. Compare results, row counts, and aggregated values.
6. Re-measure with the same methodology and explain the plan differences.

Do not merely check that row counts match. Two queries returning 20 customers may select different customers, miscompute totals, or handle customers without data differently.

Changes prone to altering semantics include:

- Moving a right-table predicate from `ON` to `WHERE` in a `LEFT JOIN`.
- Applying `LIMIT` before aggregation instead of after.
- Joining items and summing parent amounts without handling fan-out.
- Using `DISTINCT` to hide multiplied rows while dropping valid duplicate values.
- Changing a half-open time range into date comparisons with different boundary rules.
- Shifting predicates across aggregation levels without proving equivalence.

Plans do not have to remain identical after refactoring; the goal is identical contract results with better cost or more maintainable code within accepted limits.

## 18. Measure timing at the right boundaries

You can distinguish:

```text
Service time
  -> waiting for connection
  -> MyBatis/plugin processing and binding
  -> database execution
  -> data transfer
  -> result mapping
  -> DTO assembly/conversion
```

Execution time reported by `EXPLAIN ANALYZE` does not include the full service path, transferring all result payloads to the application, or Java mapping as in normal queries. If the database is fast while requests are slow, investigate the remaining stages.

Conversely, MyBatis caching can make a call very fast without sending new SQL to the database. To analyze a plan, verify whether the observed run actually executed JDBC.

For cursors, measure through full consumption or the contract's defined milestone, not just until the mapper returns the cursor. For large results, conversion and memory costs can exceed query construction time.

## 19. When SQL remains too heavy despite clean organization

A clean, well-indexed query may still have to aggregate huge volumes of data. When that happens, revisit requirements or delivery strategies:

- Bound supported time ranges and filter combinations sensibly.
- Separate real-time list needs from heavy reporting or exports.
- Use batch queries or background processing when the contract allows.
- Consider pre-aggregated data or dedicated read models if call frequency and latency targets justify maintenance costs.

Each option introduces its own consistency, freshness, and operational trade-offs. Never use caches or summary tables merely to mask a query with broken joins or missing authorization filters.

If results are pre-aggregated, the API must express data freshness accurately. Users should not be led to assume a scheduled summary report always reflects transactions committed moments ago.

## 20. Record enough evidence for reproduction

A concise analysis record should include:

| Item | Content |
|---|---|
| Use case and statement ID | Business question and mapper location |
| Versions/Configuration | Database, driver, MyBatis, and extensions affecting SQL |
| SQL and bindings | Final SQL, parameter types, and controlled representative data |
| Data characteristics | Scale, distribution, and key/join assumptions |
| Plan | Estimated vs. actual, collection options, and cache state |
| Metrics | Time, row counts, buffers, temp data, and end-to-end flow where relevant |
| Changes | Query/index/config modifications and rationale |
| Verification | Correctness checks, tested scenarios, and remaining limits |

Do not store credentials or dump full sensitive parameters into analysis documents. Synthetic data matching real distributions or sanitized datasets can reproduce issues without copying user data into reports.

## 21. Diagnosing common scenarios

| Symptom | Investigation direction |
|---|---|
| XML SQL is fast manually but slow in the app | Final SQL, bind types, plugins, prepared plans, connection wait, and mapping |
| Only one tenant is very slow | Data skew, selectivity, and estimation errors |
| Count is fast but data query is slow | Joins, sorting, large columns, payload transfer, and mapping |
| Query returns few rows yet reads heavily | Aggregating/sorting before LIMIT, late filtering, or poor access path |
| CTE refactor made it slower | Actual plan, materialization/inlining, and predicate pushdown |
| Enabling product filter breaks totals | Row-multiplying join instead of intended EXISTS predicate |
| EXPLAIN in tests differs from app path | Different statement ID, plugins, bindings, or prepare mechanism |
| Slows down only after repeated calls | Plan cache, connection state, accumulated resources, or load shift |

Start from a concrete case with a statement ID and reproducible parameter set. Once you connect the mapper, final SQL, execution plan, and output, reorganizing code or tuning indexes rests on solid evidence.

## 22. Guiding principles

Organize SQL into meaningful datasets and keep fragments large enough for structure to remain visible. Name projections, aliases, and parameters clearly to link Java contracts with SQL outputs.

When checking performance, use the application's actual dynamic branches, bind types, and final transformations. Read plans via row flow, loop counts, and resource usage, and validate semantics before and after every refactor. Complex SQL stays manageable when you can explain what it returns, what the database does, and what evidence supports every change.