# Reducing Columns and Rows Loaded Instead of Optimizing Only Java Code

An endpoint displays only 50 orders, yet the mapper loads 10,000 orders, each carrying JSON, addresses, and long notes. Java then filters, sorts, and takes 50 elements. In this situation, replacing loops with streams or tweaking DTO instantiation only affects the tail end of work that was already far too large.

The database has already built the result set, the driver has received the data, and MyBatis may have mapped thousands of objects before Java discards most of them. A much higher-impact optimization is making the SQL query return only the **columns** and **rows** that the use case actually needs.

This lesson belongs to the **Performance** chapter of **MYBATIS**, focusing on projections, SQL-level filtering and pagination, aggregate queries, limitations of `RowBounds`, `fetchSize`, and cursors. The examples illustrate how to keep mappers and Java results consistent with the goal of reducing data loaded from the database.

## 1. Unnecessary Data Creates Cost Across Multiple Layers

```mermaid
flowchart LR
    A[Database reads and processes data] --> B[Produces result set columns]
    B --> C[Transfers over JDBC]
    C --> D[Driver reads and converts]
    D --> E[MyBatis maps objects]
    E --> F[Java filters and builds response]
```

A column or row discarded at the end of the pipeline may have already incurred cost at many upstream steps:

- The database reads data and performs joins or sorts.
- The server and driver transmit and receive values.
- The driver converts values to types exposed via JDBC.
- `TypeHandler` reads values and MyBatis instantiates objects.
- The JVM allocates memory, holds references, and runs garbage collection.
- The application layer filters or copies data into DTOs.

Steps may overlap depending on the driver and execution mode, so this should not be treated as a simple additive timing formula. However, reducing the volume of data flowing through the pipeline generally benefits multiple layers at once.

### Estimating to See the Scale

Suppose the initial result set has 10,000 rows, averaging 8 KB of data per row. The data values alone come to about:

```text
10,000 × 8 KB = 80,000 KB, approximately 80 MB
```

If the screen needs only 50 summary rows, averaging 240 bytes per row:

```text
50 × 240 bytes = 12,000 bytes, approximately 12 KB
```

This is an illustrative estimate that excludes protocol overhead, encoding, buffering, or Java object representation. It does not predict exact latency, yet it shows why optimizing a few DTO field assignments can scarcely offset loading tens of unnecessary megabytes.

## 2. Start From the Data Contract of the Use Case

Before editing SQL, define the answer the endpoint must provide.

For example, an order list screen needs:

| Requirement | Data Needed |
|---|---|
| Display order code | `id` or appropriate display code |
| Display creation timestamp | `created_at` |
| Display status | `status` |
| Display amount | `total_amount`, `currency` |
| At most 50 rows per page | Filtered and paginated row set |

This screen does not automatically need full shipping addresses, internal notes, integration payloads, change history, or every line item of an order.

A detail query and a list query can use two different DTOs. Not every mapper is required to return a domain object containing every attribute.

Projection also clarifies the API contract: the result type expresses which fields the query actually provides, rather than a large entity with many null properties simply because they were unselected.

## 3. Reduce Columns Using Explicit Projections

### 3.1 Avoid SELECT * When the Entire Row Is Not Needed

Initial query:

```xml
<select id="findAllByTenant" resultType="example.domain.Order">
    SELECT *
    FROM sales_order
    WHERE tenant_id = #{tenantId}
</select>
```

Even if Java only calls `getId()` and `getTotalAmount()`, the SQL result set still requests every column. If the table has large text, JSON, or binary columns, those columns can add substantial cost.

A query for a list should specify only the required columns:

```xml
SELECT id,
       created_at,
       status,
       total_amount,
       currency
FROM sales_order
WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
```

The database can leverage projections to reduce returned data and, in some plans, reduce table reads or accesses. Actual I/O reduction depends on storage layout, indexes, and execution plan; dropping columns does not mean every engine reads fewer pages proportionally.

### 3.2 resultMap Does Not Replace SQL Projection

If the SQL remains `SELECT *`, declaring only a few properties in `resultMap` does not stop the database from returning the other columns. Mapping and projection are two separate contracts:

```text
SELECT decides which columns the database returns.
resultMap decides how MyBatis maps those columns into Java.
```

A `resultMap` for the summary type:

```xml
<resultMap id="orderSummaryMap"
           type="example.api.OrderSummary"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="createdAt" column="created_at"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="currency" column="currency"/>
</resultMap>
```

The example assumes `OrderSummary` has properties with matching types and an appropriate instantiation mechanism, such as `Long`, a suitable temporal type, `String`, `BigDecimal`, and `String`.

`autoMapping="false"` makes the mapping in the example completely explicit. It is not a switch that reduces the number of columns transferred over JDBC; the column list in SQL does that.

### 3.3 Name Columns Clearly When Joining

When selecting columns from multiple tables, use aliases to avoid duplicate column labels:

```sql
SELECT o.id AS order_id,
       o.created_at AS order_created_at,
       c.display_name AS customer_name
FROM sales_order o
JOIN customer c ON c.id = o.customer_id
WHERE o.tenant_id = ?;
```

Explicit mapping via aliases both narrows columns and preserves correctness, rather than replacing `SELECT *` with a list that still contains two columns named `id` and produces unpredictable mapping results.

## 4. Reduce Rows by Filtering in the Database

The following Java code only reduces returned elements after the mapper has loaded the data:

```java
List<Order> allOrders = mapper.findAllByTenant(tenantId);

List<OrderSummary> summaries = allOrders.stream()
        .filter(order -> "PAID".equals(order.getStatus()))
        .sorted(Comparator.comparing(Order::getCreatedAt)
                .thenComparing(Order::getId)
                .reversed())
        .limit(50)
        .map(OrderSummary::from)
        .collect(Collectors.toList());
```

`stream()` here processes an already materialized Java collection. It does not push `filter`, `sorted`, or `limit` back down into SQL.

Mapper for the specific use case:

```java
List<OrderSummary> findRecentByStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("pageSize") int pageSize);
```

Illustrative SQL for PostgreSQL or MySQL:

```xml
<select id="findRecentByStatus" resultMap="orderSummaryMap">
    SELECT id,
           created_at,
           status,
           total_amount,
           currency
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND status = #{status,jdbcType=VARCHAR}
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize,jdbcType=INTEGER}
</select>
```

At the application layer, validate `status` against the contract and bound `pageSize`, for example from 1 to 100. The tenant condition must come from the context properly resolved by the application and must not be dropped simply because row count is being optimized.

Row-limiting syntax varies across databases. Use the dialect of your actual engine rather than treating `LIMIT` as universal syntax for every JDBC driver.

## 5. Pagination Needs Stable Ordering

`LIMIT 50` without `ORDER BY` does not define which 50 rows are chosen. `ORDER BY created_at DESC` alone also fails to distinguish two orders created at the exact same timestamp.

A common ordering:

```sql
ORDER BY created_at DESC, id DESC
```

The example assumes `created_at` and `id` are non-null and `id` is a unique key. The secondary key `id` makes ordering deterministic when creation timestamps collide.

Keep ordering consistent across SQL, cursors, and tests. If SQL sorts by two columns while the cursor only stores one, pages can duplicate or skip rows across tied timestamp boundaries.

### 5.1 OFFSET Reduces Returned Results Yet Can Still Be Expensive

For example:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 100000;
```

The database returns only 50 rows to the application, yet it may have to locate and walk past a large preceding set. Therefore, distinguish:

- Rows returned over JDBC.
- Rows or pages the database must read and process.

Reducing returned data is an important step, though it does not by itself prove the execution plan is cheap.

### 5.2 Keyset Pagination for Sequential Reads

If the UI steps forward sequentially, you can use the keys of the last row of the previous page as a cursor:

```java
List<OrderSummary> findPage(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("cursorCreatedAt") LocalDateTime cursorCreatedAt,
        @Param("cursorId") Long cursorId,
        @Param("fetchLimit") int fetchLimit);
```

The example assumes the schema and handler use `LocalDateTime` matching the `created_at` column. If your system has a different time policy, choose Java and SQL types accordingly.

```xml
<select id="findPage" resultMap="orderSummaryMap">
    SELECT id,
           created_at,
           status,
           total_amount,
           currency
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND status = #{status,jdbcType=VARCHAR}
    <if test="cursorCreatedAt != null and cursorId != null">
        AND (
            created_at &lt; #{cursorCreatedAt,jdbcType=TIMESTAMP}
            OR (
                created_at = #{cursorCreatedAt,jdbcType=TIMESTAMP}
                AND id &lt; #{cursorId,jdbcType=BIGINT}
            )
        )
    </if>
    ORDER BY created_at DESC, id DESC
    LIMIT #{fetchLimit,jdbcType=INTEGER}
</select>
```

The application layer must validate the cursor pair: either both values are present, or both are absent on the first page. Do not let a half-missing cursor silently turn into a first-page query.

Keyset pagination fits advancing forward from a position. It does not natively support jumping to an arbitrary page number, nor does it provide an immutable snapshot while data is being modified. If stricter multi-page consistency is required, define an appropriate data and transaction policy.

### 5.3 Fetch One Extra Row If You Only Need hasNext

To return 50 rows and know whether a next page exists, you can request up to 51 rows, return the first 50, and use the extra row to determine `hasNext`.

In this approach, `fetchLimit = pageSize + 1` is computed by the application layer after validating `pageSize`. Do not let clients pass an unbounded value directly to the mapper.

If the UI does not need an exact total count, you do not necessarily have to run an additional `COUNT(*)` on every page. Count queries on large datasets carry their own cost.

## 6. Indexes Support Row Reduction; They Do Not Replace Proper Conditions

For a query that always filters by `tenant_id` and `status`, then sorts by timestamp and ID, an index to consider in PostgreSQL is:

```sql
CREATE INDEX ix_order_tenant_status_created_id
    ON sales_order (tenant_id, status, created_at DESC, id DESC);
```

This is a candidate based on the query shape, not a guarantee that the planner will always use it. Effectiveness also depends on selectivity, data distribution, statistics, and how many rows are requested.

If another query does not filter on `status`, the same index may not support ordering in the same way. Design indexes around the actual workload rather than copying one index for every filter variant.

Selecting only a few columns can also open opportunities for a more favorable index-based read plan. However, adding every column to an index to chase a particular plan can bloat the index and increase write costs. Measure both storage impact and update operations.

## 7. Use SQL Aggregation When You Only Need Aggregates

A statistics endpoint does not need to load all orders so Java can count and sum amounts:

```java
List<Order> orders = mapper.findAllByTenant(tenantId);
// Then group, count, and sum in memory.
```

You can ask the database to return aggregated data:

```xml
<select id="summarizeByStatusAndCurrency"
        resultType="example.api.OrderStatusTotal">
    SELECT status,
           currency,
           COUNT(*) AS orderCount,
           SUM(total_amount) AS totalAmount
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND created_at &gt;= #{fromTime,jdbcType=TIMESTAMP}
    GROUP BY status, currency
</select>
```

`currency` is included in the grouping so amounts across different currencies are not summed into a meaningless number. The Java type for the sum should match the schema's numeric contract, typically `BigDecimal` for exact decimal values.

This query may still scan or process many rows in the database, but the amount of data transferred and mapped can drop from tens of thousands of orders down to a handful of groups. Further optimization of the database processing must rely on the execution plan.

If you only need to know whether at least one matching order exists, use an existence query in your dialect. PostgreSQL example:

```sql
SELECT EXISTS (
    SELECT 1
    FROM sales_order
    WHERE tenant_id = ?
      AND status = 'PAID'
) AS has_order;
```

You do not need to load a full list of orders just to call `isEmpty()`. Nor do you have to count every row precisely when the question is simply presence or absence.

## 8. Joins Can Multiply Row Counts Sharply

A page of 50 orders, each with 10 line items, can produce 500 SQL rows when joined. Joining another independent relation can multiply rows further across combinations.

Although `resultMap` collapses those rows into 50 root objects, JDBC still has to receive all rows needed for mapping. The outer Java collection's size does not reflect the full volume of SQL rows returned.

### 8.1 Do Not Load a Collection Simply Because the Entity Has That Property

A list screen might only need the item count, not every individual item. In that case, consider an appropriate aggregate value or summary query instead of loading the entire collection and calling `size()`.

If details for the orders on the page are genuinely needed, options may include:

- One query to fetch the order page, then one query to fetch line items for the page's ID set.
- A join query that limits the parent order set first before joining the collection.
- A separate detail endpoint when the user opens an order.

Choose according to requirements and actual data. Avoid turning join removal into a separate query per order, as that can create an N+1 problem.

### 8.2 LIMIT on a Join Result Can Truncate Collections

If you apply a limit directly to 50 joined rows, the result does not mean 50 orders. An order with many line items can occupy multiple rows, and the last collection can even be cut off mid-way.

Illustrative idea for limiting the parent set first in PostgreSQL:

```sql
WITH order_page AS (
    SELECT id, created_at, total_amount, currency
    FROM sales_order
    WHERE tenant_id = ?
      AND status = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ?
)
SELECT p.id AS order_id,
       p.created_at,
       p.total_amount,
       p.currency,
       i.id AS item_id,
       i.product_name
FROM order_page p
LEFT JOIN order_item i ON i.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, i.id;
```

This limits the number of parent orders, though post-join row count still depends on item count. If an order has a very large collection, reconsider whether the list endpoint truly needs that entire collection.

## 9. RowBounds, fetchSize, and Cursor Solve Different Problems

| Mechanism | Primary Effect | Does Not Automatically Guarantee |
|---|---|---|
| Projection and SQL predicates | Restricts data requested from the query | That the plan always reads few pages or uses an index |
| `LIMIT`, `FETCH`, or equivalent syntax | Limits the result set in SQL per dialect | That skipping deep offsets is cheap |
| Default `RowBounds` | Controls skipping and taking rows in MyBatis's result handling | That SQL is rewritten into physical pagination |
| `fetchSize` | Hints how the driver fetches batches of rows | That total returned rows are capped |
| `Cursor<T>` | Allows consuming results without materializing a full `List<T>` upfront | That the database processes few rows or total transferred data drops automatically |

### 9.1 RowBounds Does Not Mean LIMIT by Default

Without a plugin or corresponding SQL-rewriting mechanism, do not treat:

```java
new RowBounds(offset, limit)
```

as proof that the database received physically paginated SQL. The database may still execute a large query; the driver also has its own buffering behavior.

To confirm physical pagination, inspect the actual SQL sent to JDBC and the execution plan. A pagination plugin can help here, provided you verify the plugin's configuration and behavior.

### 9.2 fetchSize Is Not a Maximum Row Limit

Setting `fetchSize=100` does not mean fetching only 100 rows total. It relates to how the driver transports or buffers chunks of results, with driver-specific requirements and support.

Tuning `fetchSize` can help a large read job, but it does not replace a missing `WHERE` predicate or result limit.

### 9.3 Cursor Fits When Every Row Truly Must Be Processed

An export task may need all rows. In that case, a cursor or sequential processing mechanism can reduce objects held concurrently in the heap, provided session, connection, and transaction lifecycles are managed properly.

Even so, still select only the columns needed for export and apply proper data scoping. Streaming 10 GB of unnecessary data is still loading 10 GB of unnecessary data.

If the code consumes the cursor and inserts every element into a large list, the memory benefit can also be lost.

## 10. Measure Before and After at the Right Layer

Evaluating data reduction requires more than a single service-level timing number.

| Metric | Question Answered |
|---|---|
| Statement and round-trip count | Did this introduce N+1 or extra count queries? |
| SQL rows returned | How much data is the database returning vertically? |
| Column set and value sizes | Are unnecessarily wide columns being carried? |
| Execution plan and rows processed | Is the database scanning, sorting, or discarding too much? |
| Mapper and endpoint latency | What is the impact on the actual call path? |
| Allocation, heap, and GC under suitable load | Did fewer objects reduce JVM pressure? |
| Response size | Is the endpoint returning the intended contract? |

Do not use `resultList.size()` as the sole measure of SQL row count, especially when a `resultMap` has collections and multiple rows collapse into one root object.

### 10.1 Inspecting the Execution Plan

In PostgreSQL, you can analyze a representative read query with:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, status, total_amount, currency
FROM sales_order
WHERE tenant_id = 7
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

`ANALYZE` executes the query to gather actual metrics. Choose appropriate data and a suitable test environment, then inspect nodes beneath `Limit`, rather than looking only at the final 50-row output.

Pay attention to scans, sorts, rows filtered out, loop counts, and buffers accessed. `width` in a plan is a planner estimate, not an exact count of bytes sent over the network.

### 10.2 Compare Under Equivalent Conditions

Keep tenant, filters, ordering, and data volume equivalent when comparing. Separate warm-cache runs, cold-cache runs, and different load levels.

If one approach returns 50 rows while another returns 20 due to a wrong predicate, better latency does not prove a valid optimization.

Do not compare only the average duration of a single call. Under a representative workload, observe latency distributions and behavior under concurrent requests, because excess data can amplify pool, network, and heap pressure at higher load.

## 11. Test Correctness When Narrowing Data

A leaner query must still satisfy the original contract. Meaningful checks include:

1. Only data for the right tenant and right status is returned.
2. All displayed fields map properly, including amounts and currencies.
3. Returned row count does not exceed the designed limit.
4. Rows sharing the same `created_at` have deterministic ordering via `id`.
5. On static data, stepping through pages with a cursor neither duplicates nor skips in-range rows.
6. Collections are not loaded and extra queries are not triggered beyond what the list needs.
7. If joining a collection, parent and child objects are not wrongly truncated by row limits.

Fixtures should have more rows than one page, include tied timestamps, and include out-of-filter rows. A fixture with only three orders when the page size is 50 is unlikely to catch pagination bugs.

To confirm volume reduction, check actual SQL, statement counts, and column sets alongside result assertions. A test that only checks `response` has 50 items can still pass even if the mapper loaded 10,000 items and Java sliced them afterwards.

## 12. Workflow for Improving an Over-Fetching Mapper

### Step 1: Describe the Minimal Data

Write down the exact columns, tenant scope, filter conditions, ordering, row limits, and aggregate info required by the use case.

### Step 2: Measure the Current Query Shape

Identify `SELECT *`, wide columns, row counts, row-multiplying joins, secondary queries, and filtering or pagination currently done in Java.

### Step 3: Build Appropriate Projections and Mapper APIs

Use summary DTOs, explicit column lists, and clear mappings. Keep detail queries separate when data requirements differ.

### Step 4: Move Result-Set Bounds Down to SQL

Apply filters, deterministic ordering, and dialect-appropriate pagination. Use aggregates or existence checks when that is the API's real question.

### Step 5: Inspect Execution Plans and Related Queries

Ensure you did not turn one wide query into many small per-row queries. Check indexes and pre-limit processing costs, especially for deep offsets and joins.

### Step 6: Verify Results and Re-Measure

Compare data, ordering, counts, latency, and resource usage under equivalent conditions. Only after loaded data is right-sized should you continue optimizing any Java parts that measurements show are still significant.

## 13. Misconceptions to Avoid

| Misconception | Reality to Check |
|---|---|
| Switching to Java streams makes the query read fewer rows | Streaming an already-loaded list does not change the SQL |
| A DTO with fewer fields automatically makes `SELECT *` lighter | The SQL column list determines what data is requested |
| A page only has 50 items, so the database only processes 50 rows | Scans, sorts, offsets, or joins may process far more |
| A resultMap collection makes join row counts irrelevant | All rows must still be read to construct the result structure |
| `fetchSize=50` means fetching 50 rows total | Fetch size is not a total result cap |
| Cursors are always faster than lists | Cursors mainly change consumption and retention; the workload decides effectiveness |
| Adding cache will fix an over-fetching query | Cache misses and the cost of storing excess data still matter |
| Adding an index is enough | Projection, row counts, joins, and the API contract must still fit |

The most useful starting question is: **to answer this request, which columns and how many rows does the database actually need to send?** Once SQL returns the right amount of data, the driver, MyBatis, and Java all have less work to do, and any subsequent Java optimization operates on a sensible workload.