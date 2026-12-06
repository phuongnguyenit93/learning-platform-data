# Detecting N+1 Queries Caused by Nested Select

A mapper method that reads a list of orders is called only once, yet the database receives dozens of queries. The cause may lie inside `resultMap`: each order triggers a nested select to fetch its own line items.

In the **Data Relationships** chapter of MYBATIS, detecting N+1 requires looking past the mapper call down to the SQL statements actually executed. MyBatis lets Java applications stay in control of writing SQL and mapping results to objects, but a `collection select="..."` declaration is also a decision about data-access round trips.

This lesson builds an order–line-item example, observes eager and lazy traces, and identifies factors that can mask or amplify query counts. SQL examples use PostgreSQL; XML snippets assume the standard `SIMPLE` executor for straightforward log inspection.

## 1. What Does N+1 Mean?

The basic pattern is:

```text
1 query reading N parent records
    + 1 query fetching children for the 1st parent
    + 1 query fetching children for the 2nd parent
    ...
    + 1 query fetching children for the Nth parent
```

For a relationship that must be loaded for every parent and is not served from cache:

```text
Q = 1 + N
```

Where:

- `N` is the number of parents actually returned whose relationship needs loading, not the number of child rows.
- `Q` is the query count for the read flow under examination.
- Other queries such as a total count for pagination are not included in this formula.

If a page has 50 orders and each order requires a separate query for line items, the flow can execute 51 SQL statements. An order with zero line items may still require a query to determine the empty collection.

N+1 does not require the query count to match an exact formula on every run. Caching, number of relationships, repeated keys, and partial data access can change the total. The core symptom is relationship-query work repeating proportionally to the number of records or keys processed.

## 2. The Symptom Is Not in the Number of Mapper Calls in Caller Code

This snippet:

```java
List<OrderView> orders = mapper.findPageEager(20, 0);
```

has only one direct call. Yet the `resultMap` of `findPageEager` may contain:

```xml
<collection property="items"
            column="{orderId=order_id}"
            select="findItemsByOrderId"
            fetchType="eager"/>
```

Here MyBatis executes the secondary statement on its own for parent rows. No explicit Java loop in the service layer is required for N+1 to happen.

Conversely, a SQL statement containing a correlated subquery does not automatically mean the application sent N+1 queries over JDBC. The database may execute multiple steps inside a single query's plan. That belongs to the execution plan, distinct from how many separate relationship queries the application sends.

Distinguish between:

| Metric | Directly proves physical SQL count? |
|---|---|
| Mapper calls from service layer | No, a single call can trigger nested selects |
| Methods containing SELECT in the interface | No, what matters is execution count |
| Returned row count | No, one query can return many rows |
| Entries into a MyBatis API | Not always, caching may bypass JDBC |
| JDBC executions correlated to the request | Essential data for determining actual query count |

## 3. Schema Including Parents With and Without Children

```sql
CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);

CREATE TABLE order_item (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id)
);

CREATE INDEX idx_order_item_order_id ON order_item(order_id);

INSERT INTO purchase_order (order_id, order_code)
VALUES
    (1001, 'ORD-1001'),
    (1002, 'ORD-1002'),
    (1003, 'ORD-1003');

INSERT INTO order_item (item_id, order_id, sku, quantity)
VALUES
    (5001, 1001, 'SKU-A', 1),
    (5002, 1001, 'SKU-B', 2),
    (5003, 1002, 'SKU-C', 1);
```

The page has three orders:

```text
1001 → lines 5001, 5002
1002 → line 5003
1003 → no line items
```

Although total child rows are three, N in this example's formula is the number of loaded orders, which also happens to be three on a full page. Two numbers coinciding does not make them the same quantity.

## 4. Java Model

### OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private Long orderId;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

### OrderView

```java
package example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String code;
    private List<OrderItemView> items = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public List<OrderItemView> getItems() {
        return items;
    }

    public void setItems(List<OrderItemView> items) {
        this.items = items;
    }
}
```

The parent bean has a collection suited for both eager data and the lazy example below. With lazy loading, do not treat the field's initialized value directly as proof the relationship query finished; proxy-intercepted getters are the access path to observe.

## 5. Mapper Producing N+1 in Eager Mode

### 5.1. Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderView> findPageEager(
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    List<OrderView> findPageLazy(
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    List<OrderItemView> findItemsByOrderId(
        @Param("orderId") Long orderId
    );
}
```

### 5.2. resultMaps and Secondary Query

```xml
<resultMap id="orderBaseMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>
</resultMap>

<resultMap id="itemMap"
           type="example.orders.OrderItemView"
           autoMapping="false">
    <id property="id" column="item_id"/>
    <result property="orderId" column="order_id"/>
    <result property="sku" column="sku"/>
    <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="orderEagerMap"
           type="example.orders.OrderView"
           extends="orderBaseMap"
           autoMapping="false">
    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="eager"/>
</resultMap>

<select id="findItemsByOrderId" resultMap="itemMap" useCache="false">
    SELECT item_id, order_id, sku, quantity
    FROM order_item
    WHERE order_id = #{orderId}
    ORDER BY item_id
</select>
```

`useCache="false"` here disables second-level caching for the statement. It does not disable the `SqlSession`'s local cache. To observe the initial read, the example also needs a session without matching prior results or earlier state-altering reads.

### 5.3. Parent Page Query

```xml
<sql id="orderPageSql">
    SELECT order_id, order_code
    FROM purchase_order
    ORDER BY order_id
    LIMIT #{limit} OFFSET #{offset}
</sql>

<select id="findPageEager" resultMap="orderEagerMap" useCache="false">
    <include refid="orderPageSql"/>
</select>
```

All XML elements of the lesson are placed inside:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- resultMaps, SQL fragments, and statements go here. -->
</mapper>
```

When calling `findPageEager(3, 0)`, the main SQL returns three orders. MyBatis uses each `order_id` as a parameter to call `findItemsByOrderId`.

The child SQL has an index supporting lookups by `order_id`, yet there are still three separate executions. An index can make each read faster; it does not turn the call pattern into a batch query.

## 6. Recognizing the Pattern in SQL Traces

With the `SIMPLE` executor, a cold-cache read, and no unintended accesses, the log can have this condensed shape:

```text
Preparing: SELECT order_id, order_code
           FROM purchase_order
           ORDER BY order_id LIMIT ? OFFSET ?
Parameters: 3(Integer), 0(Integer)

Preparing: SELECT item_id, order_id, sku, quantity
           FROM order_item WHERE order_id = ? ORDER BY item_id
Parameters: 1001(Long)
Total: 2

Preparing: SELECT item_id, order_id, sku, quantity
           FROM order_item WHERE order_id = ? ORDER BY item_id
Parameters: 1002(Long)
Total: 1

Preparing: SELECT item_id, order_id, sku, quantity
           FROM order_item WHERE order_id = ? ORDER BY item_id
Parameters: 1003(Long)
Total: 0
```

Four signs appear together:

1. An initial query fetches the parent set.
2. The same child-fetching SQL template executes repeatedly.
3. Parameters vary across the keys in the parent set just read.
4. Call count of the child SQL template grows as the number of parents needing the relationship grows.

`Total: 0` on the last statement does not mean no query occurred. The database still received and processed the SQL to determine there are no line items.

Exact log labels and output order depend on the logger, executor, and how the framework prints information. Count executions, not just occurrences of an arbitrary text string.

With an executor that reuses statements, the number of statement preparations does not necessarily equal the number of executions. When accurate counts are needed, data from JDBC or a data-source instrumentation layer must distinguish prepare from execute.

## 7. Varying Page Size to Confirm Growth

Measuring multiple page sizes helps distinguish a fixed auxiliary query from a per-parent auxiliary query.

With the sample data, eager loading, and each run starting in a clean session with no cached results:

| Actually returned orders N | Parent queries | Line-item queries | Total Q |
|---|---|---|---|
| 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 2 |
| 2 | 1 | 2 | 3 |
| 3 | 1 | 3 | 4 |

The N=0 row can be observed on a page past the end of data. It does not require the system to allow a page size of 0.

If the application also runs a `COUNT` query for total orders, the API's total can be:

```text
Q = 1 COUNT query + 1 page query + N child queries
```

Define the scope explicitly before comparing. A couple of fixed queries for authorization or metadata must also not be mistaken for line-item N+1 relationships.

Do not test only with a single order. Two queries for a one-order page can look completely reasonable and hide the impact when page size grows to 20 or 50 orders.

## 8. Lazy Loading Can Shift N+1 to Another Time

Add the following mapping and statement to the same mapper:

```xml
<resultMap id="orderLazyMap"
           type="example.orders.OrderView"
           extends="orderBaseMap"
           autoMapping="false">
    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="lazy"/>
</resultMap>

<select id="findPageLazy" resultMap="orderLazyMap" useCache="false">
    <include refid="orderPageSql"/>
</select>
```

You can use this configuration:

```xml
<settings>
    <setting name="lazyLoadingEnabled" value="true"/>
    <setting name="aggressiveLazyLoading" value="false"/>
</settings>
```

`fetchType="lazy"` expresses the relationship's specific preference and can override the global default. Bean proxy compatibility must also match the lazy-loading mechanism.

If you only read the list and access `id` and `code`, the child SQL count may remain 0. However, this snippet:

```java
for (OrderView order : orders) {
    int itemCount = order.getItems().size();
    System.out.println(itemCount);
}
```

can trigger one child query per order. On this example's initial read, after iterating through all items, the total is still `1 + N`.

### Measure Through the Entire Data-Usage Lifecycle

A measurement wrapping only the mapper call can stop before lazy queries execute. Observe all of:

- DTO construction in the service.
- Loops computing over collections.
- Converting objects to JSON or another response format.
- Getters called by other object mappers.

Loggers or debuggers can also call getters or trigger methods like `toString()`. While pinpointing SQL timing, the observation tool itself can change behavior.

Lazy loading avoids fetching relationships that are genuinely unused. It does not turn individual relationship loads into a set-based load.

## 9. Caching and Distinct Key Counts Change the Formula

### 9.1. One-to-Many by Individual Parent Key

Each order has a different `order_id`, so the line-item query for order `1001` cannot substitute for order `1002`. An initial read can still need a separate result per key.

Within the same session, calling the same statement with the same parameters can be served from the local cache. When measuring N+1, reusing a session that already read data earlier can yield fewer SQL executions than the initial read.

### 9.2. Many-to-One with Repeated Keys

Suppose 50 orders reference 5 customers. A nested select fetching customers may be served from cache for already-seen keys, so it does not necessarily emit 50 customer SQL statements.

In a simple scope, you can think of:

```text
Q ≈ 1 order query + D customer fetches without matching cached results
```

`D` depends on distinct keys and actual cache misses, not simply the number of orders. Avoid turning this formula into a universal guarantee: session scope, cache keys, statements, parameters, cache invalidation, and configuration also affect outcomes.

Production data can shift from few shared customers to many distinct customers. A benchmark where every order belongs to the same customer can hide costs when distinct keys grow.

### 9.3. useCache=false Does Not Mean Zero Caching Everywhere

This attribute on `select` controls second-level caching for the statement. The local cache has its own scope and settings.

Do not overhaul the entire caching strategy as a knee-jerk reaction just to observe N+1. Design an observation run using a fresh session, unread data, and explicit configuration, then separately compare cached flows per operational needs.

## 10. Multiple Relationships and Multiple Levels Can Amplify Query Counts

If each order needs both an `items` query and a processing-history query, an uncached run can follow:

```text
1 + N + N = 1 + 2N
```

If each line item also has a nested select fetching product data, query count can grow with total line items and uncached product keys.

General view:

```text
Q = parent query
    + level-1 relationship loads
    + level-2 relationship loads
    + other queries belonging to the measured journey
```

Do not stop checking once you find a single collection select. An association at a child level can also be a source of repeated queries.

When reading configuration, sketch a simple dependency tree:

```text
findPage
    → findItemsByOrderId
        → findProductById
    → findHistoryByOrderId
```

Each arrow is a point where you must determine trigger count, key set, eager/lazy policy, and cache-hit potential.

## 11. A Practical Detection Workflow

### 11.1. Identify the User Action Needing Data

State the requirement like "return a page of 20 orders with all line items" rather than just a mapper method name. If the response does not need items, eager loading is wasted work; if all items are needed, lazy loading merely shifts timing.

### 11.2. Correlate SQL to a Single Request or Task

In applications handling concurrent requests, logs from different users interleave. You need a way to correlate statements to the same request, thread, or task being observed.

Counting all SQL across the whole application over a time window lets health checks, background jobs, or retries skew conclusions.

### 11.3. Group by SQL Template and Compare Parameters

A trace containing many statements of:

```sql
SELECT ... FROM order_item WHERE order_id = ?
```

with parameters matching the page's `order_id` set is strong evidence leading back to the corresponding nested select collection.

Do not search only for identical SQL strings after literal substitution. The query template is one, while parameters vary per record.

### 11.4. Read Mappers to Find Trigger Sources

Locate relationships with `select="..."` and identify:

- Which parent column becomes the parameter.
- Which statement is invoked.
- Whether the relationship loads eagerly or lazily.
- Which Java operations access it.
- Whether deeper relationships trigger further queries.

Do not equate XML file counts or mapping line counts with SQL counts. Execution frequency governs cost.

### 11.5. Test Multiple Sizes and Key Patterns

Compare small pages, large pages, parents without children, and shared vs. distinct relationship keys. If executions of the same child query template scale with parents or keys needing loading, the pattern is clearly identified.

## 12. Why N+1 Can Be Slow Even When Every Query Is Very Fast

Cost is not only the time the database spends finding rows. Each round trip can also include JDBC handling, network send/receive, scheduling, and data marshaling.

A simple model:

```text
Read time ≈ sum of execution and round-trip times across queries
          + mapping and data-processing time
```

If each round trip carries a fixed overhead of around 3 ms, 101 round trips can accumulate roughly 303 ms for that hypothetical portion alone. This is an arithmetic example to illustrate accumulation, not a measurement of a specific system.

Indexing the child query can reduce lookup cost. Sizing the pool can change how multiple requests share connections. Neither eliminates per-parent round trips in a nested select sequence.

Nor should you optimize solely by SQL statement count. A single JOIN can return massive repeated data, especially when joining multiple independent collections. Evaluate round trips, total row count, payload size, and business correctness together.

## 13. Remediation Paths After Pinpointing the Source

### 13.1. Select Only Data the Screen Needs

If a page only displays order code and line count, an appropriate aggregate query can be used instead of reading every individual line item. A list DTO does not have to share the same relationship graph as a detail screen.

When aggregating after a LEFT JOIN, distinguish counting joined rows from counting child keys. Do not let a SQL-reduction rewrite produce wrong numbers for parents with no children.

### 13.2. Use Nested Result from a JOIN

If full parent–child graphs are needed over a moderate set, you can join and build collections via `resultMap`. Maintain:

- Unambiguous aliases between parent and child.
- Accurate `<id>` mappings at every level.
- Child presence checks such as `notNullColumn` where needed.
- Parent page selection before child rows expand row count.

Direct `LIMIT` on joined rows can truncate collections or yield a different parent count than expected. Reducing N+1 must not come at the cost of missing data.

### 13.3. Batch-Load Children by the Page's Key Set

Another path is two intentional queries:

```text
1. Fetch the plain order page.
2. Fetch all line items belonging to IDs in that page.
3. Group by orderId and assign to each order.
```

This is an explicit batch-loading design. MyBatis does not automatically convert nested select collections into this pattern just because child queries share the same SQL text.

## 14. Batch-Loading Example to Compare Round-Trip Counts

Keep `orderBaseMap`, `itemMap`, and the page fragment from the example. Add to the interface:

```java
List<OrderView> findPagePlain(
    @Param("limit") int limit,
    @Param("offset") int offset
);

List<OrderItemView> findItemsByOrderIds(
    @Param("orderIds") List<Long> orderIds
);
```

Statements:

```xml
<select id="findPagePlain" resultMap="orderBaseMap" useCache="false">
    <include refid="orderPageSql"/>
</select>

<select id="findItemsByOrderIds" resultMap="itemMap" useCache="false">
    SELECT item_id, order_id, sku, quantity
    FROM order_item
    WHERE order_id IN
    <foreach collection="orderIds"
             item="orderId"
             open="(" separator="," close=")">
        #{orderId}
    </foreach>
    ORDER BY order_id, item_id
</select>
```

`findPagePlain` has no nested select collection, so it does not silently retain per-order queries before running the batch query.

Data-merging code inside a flow with a mapper and proper session/transaction boundaries:

```java
List<OrderView> orders = mapper.findPagePlain(20, 0);

if (!orders.isEmpty()) {
    List<Long> orderIds = orders.stream()
        .map(OrderView::getId)
        .collect(java.util.stream.Collectors.toList());

    List<OrderItemView> items = mapper.findItemsByOrderIds(orderIds);

    java.util.Map<Long, List<OrderItemView>> itemsByOrder =
        items.stream().collect(
            java.util.stream.Collectors.groupingBy(OrderItemView::getOrderId)
        );

    for (OrderView order : orders) {
        List<OrderItemView> found = itemsByOrder.getOrDefault(
            order.getId(), java.util.Collections.emptyList()
        );
        order.setItems(new java.util.ArrayList<>(found));
    }
}
```

This snippet uses classes in the example package and `java.util.List`. Never run an `IN` query with an empty list; a page with zero orders needs only the parent query.

For a non-empty page whose key list fits within environment limits, this flow uses two data queries. For large key lists that need chunking, query count depends on chunk count; do not treat two as a constant across every size.

Orders without lines still receive an empty collection. `orderId` in the child result serves as the grouping key; forgetting to map it can still cause data to be misassigned or dropped despite reducing SQL count.

Business filters, tenant filters, and read permissions on the child query must also stay consistent when switching loading approaches. An `IN` clause does not supply omitted predicates.

## 15. Verify Both Cost and Correctness

After changing strategy, answer two groups of questions:

| Group | What to observe |
|---|---|
| Data shape | All parents, all child IDs, no unintended duplicates, empty collections accurate, ordering per spec |
| Read cost | Execution count, repeated SQL templates, page size, caching, total rows, and end-to-end duration |

A rewrite that cuts query count yet drops order `1003` by changing LEFT JOIN to INNER JOIN violates the original contract. A JOIN with LIMIT that slices off line `5002` is also not a valid optimization.

Conversely, caching lowering query count on the second run does not prove the first run or the many-distinct-keys case improved.

When a flow uses multiple statements, keep transaction boundaries and isolation levels clear. Batch loading reduces round trips, but does not automatically guarantee two statements observe the same snapshot on every DBMS and configuration.

## 16. Practice Exercises

Using the lesson's schema and mapper, perform separate observation runs:

1. Read a three-order page eagerly and match the four expected executions to each parent key.
2. Explain why the query for order `1003` is still counted even though it returns zero line items.
3. Read pages of one, two, and three orders under controlled cache conditions; compare the growth in child queries.
4. Read lazily without accessing items, then read again in a new run and iterate items for every order; identify when N+1 appears.
5. Analyze a mapper with an added nested select fetching products per order line; sketch the dependency path and identify what drives round-trip growth.
6. Use the batch-loading approach to return the same parent–child dataset, verifying all IDs and data-query counts.
7. Design a projection for a screen needing only order code and line count, pointing out which detail data no longer needs to be read.

Detecting N+1 requires linking repeated SQL to parent key sets, observing the full data-usage journey, and controlling cache effects. Once the trigger source is clear, you can choose an appropriate projection, JOIN, or batch load while preserving the exact semantics of the Java output.
