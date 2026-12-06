# Comparing Nested Select and Nested Result

An order has multiple line items. The application needs to receive an `OrderView` containing a `List<OrderItemView>`, while the database stores them across two tables. With MyBatis, you can read the order first and call a secondary query to fetch its line items, or join the data and use a resultMap to reconstruct the object structure.

In the **Data Relationships** chapter of MYBATIS, these two approaches are called **nested select** and **nested result**. Both support relationship mapping, but they differ in query cost, transferred data volume, and pagination behavior. The application stays in control of writing SQL and choosing Mapper configurations and `SqlSession` boundaries suited to the data-reading requirements.

This lesson implements the same order–line-item relationship using both approaches. The SQL examples use PostgreSQL; pagination uses this environment's `LIMIT` and `OFFSET` syntax.

## 1. Two Ways to Build the Same Java Structure

### Nested select

```text
SELECT orders
    → for each order, get order_id
    → run SELECT line items for that order
    → assign list to order.items
```

`association` or `collection` references another statement using the `select` attribute.

### Nested result

```text
SELECT orders LEFT JOIN line items
    → receive flat rows with repeated parent data
    → identify parent and child via identifier mapping
    → group line items into order.items
```

`association` or `collection` describes how to read columns from the same result set, typically through a child `resultMap`.

"Nested" here describes the mapping structure. Nested select does not mean you must write a nested subquery in SQL text; nested result also does not mean the database already returns a Java object or nested JSON.

## 2. Schema and Practice Data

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
    (5002, 1001, 'SKU-A', 2),
    (5003, 1002, 'SKU-B', 1);
```

There are two distinct line items sharing SKU `SKU-A`. Therefore `sku` is not the identifier of a line item; `item_id` distinguishes the two elements.

Expected Java result:

```text
Order 1001 → items [5001, 5002]
Order 1002 → items [5003]
Order 1003 → items []
```

## 3. Shared Java Classes for Both Approaches

### OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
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

### Mapper Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderView> findAllWithNestedSelect();

    List<OrderView> findAllWithNestedResult();

    List<OrderItemView> findItemsByOrderId(
        @Param("orderId") Long orderId
    );
}
```

Both order-reading methods return `List<OrderView>`. The difference lies in the SQL and resultMap, without forcing the caller layer to accept two different data models.

## 4. Approach A: Nested Select with Collection Select

The following XML elements are placed inside the namespace:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- The resultMaps and statements for both approaches are placed here. -->
</mapper>
```

Line item mapping:

```xml
<resultMap id="orderItemMap"
           type="example.orders.OrderItemView"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="sku" column="sku"/>
    <result property="quantity" column="quantity"/>
</resultMap>
```

Statement to fetch line items for one order:

```xml
<select id="findItemsByOrderId" resultMap="orderItemMap">
    SELECT item_id AS id, sku, quantity
    FROM order_item
    WHERE order_id = #{orderId}
    ORDER BY item_id
</select>
```

Order mapping:

```xml
<resultMap id="orderSelectMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="eager"/>
</resultMap>

<select id="findAllWithNestedSelect" resultMap="orderSelectMap">
    SELECT order_id, order_code
    FROM purchase_order
    ORDER BY order_id
</select>
```

Meaning of the collection declaration:

| Attribute | Role |
|---|---|
| `property="items"` | Target list on the order object |
| `select="findItemsByOrderId"` | Secondary statement to fetch child data |
| `column="{orderId=order_id}"` | Reads the parent row's `order_id` column and passes it as a parameter named `orderId` to the secondary statement |
| `fetchType="eager"` | Loads the relationship immediately during the read flow rather than waiting for a subsequent getter call |

The named assignment syntax in `column` makes the parameter relationship clear. For a single scalar, you can also use `column="order_id"` with a target statement designed to accept that single value; do not switch between forms while ignoring the parameter contract.

Nested select executes the secondary mapped statement within the MyBatis context. The application does not need to manually loop and call `findItemsByOrderId` for this collection to work.

### Query Count in the Example

With uncached data, three distinct order IDs, and eager loading:

```text
1. SELECT orders
2. SELECT line items for order 1001
3. SELECT line items for order 1002
4. SELECT line items for order 1003
```

Order `1003` has no line items, yet the secondary query may still need to run to discover the empty list. With `N` orders under this assumption, the total is `1 + N`.

## 5. Approach B: Nested Result from a LEFT JOIN

Reuse `orderItemMap`, but provide a prefix for the line-item columns:

```xml
<resultMap id="orderJoinMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <collection property="items"
                resultMap="orderItemMap"
                columnPrefix="item_"
                notNullColumn="id"/>
</resultMap>

<select id="findAllWithNestedResult" resultMap="orderJoinMap">
    SELECT
        o.order_id AS order_id,
        o.order_code AS order_code,
        i.item_id AS item_id,
        i.sku AS item_sku,
        i.quantity AS item_quantity
    FROM purchase_order o
    LEFT JOIN order_item i ON i.order_id = o.order_id
    ORDER BY o.order_id, i.item_id
</select>
```

`columnPrefix="item_"` maps the names in the child mapping as follows:

```text
id       → item_id
sku      → item_sku
quantity → item_quantity
```

`notNullColumn="id"` is evaluated with the prefix, so it checks `item_id`. When an order has no line items, no phantom element is created from the join row whose child columns are all NULL.

### Flat Result Set Before MyBatis Grouping

```text
order_id | order_code | item_id | item_sku | item_quantity
---------+------------+---------+----------+--------------
1001     | ORD-1001   | 5001    | SKU-A    | 1
1001     | ORD-1001   | 5002    | SKU-A    | 2
1002     | ORD-1002   | 5003    | SKU-B    | 1
1003     | ORD-1003   | NULL    | NULL     | NULL
```

MyBatis identifies parent objects via the `order_id` mapping and child objects via `item_id`, then constructs three orders with their respective collections.

Two line items with the same SKU remain two separate elements because they have different `item_id` values. Using SKU as `<id>` in this example would misrepresent the element's identity.

### One Query, Many Physical Rows

This approach executes a single join statement, yet returns four physical rows in the sample data. One `OrderView` object does not always correspond to one JDBC row when a collection comes from a join.

`<id>` on parent and child helps MyBatis recognize objects when data repeats. It does not stop the database from transmitting repeated parent columns over the network.

## 6. Direct Comparison of the Two Mechanisms

| Aspect | Nested select | Nested result |
|---|---|---|
| How child data is fetched | Secondary statement via the `select` attribute | Columns in the same result set |
| SQL shape | Parent query and relationship queries | Usually a join query |
| Query count in eager example, cold cache | `1 + N` for `N` distinct orders | One query |
| Repeated parent data transfer | Typically reads parent only in main query | Repeats across join rows with multiple children |
| Relationship lazy loading | Configurable on the secondary query | Data is already in the result set; that SQL cost cannot be deferred |
| Parent pagination | Can be applied directly to the parent query | Must avoid limiting join rows before all children are included |
| Child query reuse | Secondary statement can be used standalone | Child resultMap can be reused in matching projections |
| Identity conditions | Relationship parameters and each query's mapping must be accurate | `<id>` mapping, aliases, prefixes, and relationships must be accurate |

Do not choose solely by the rule "one query is always faster than multiple queries". You must consider data volume, network latency, parent–child cardinality, indexes, and how the screen or job uses the data.

## 7. N+1, Lazy Loading, and Caching

### 7.1. Lazy Loading Defers Relationship Fetching

You can change the nested select collection to:

```xml
<collection property="items"
            ofType="example.orders.OrderItemView"
            column="{orderId=order_id}"
            select="findItemsByOrderId"
            fetchType="lazy"/>
```

If `items` is never accessed, the application may avoid running the secondary query for that relationship. However, when iterating over the entire list and calling `getItems()` for each order, the query cost can still become N+1.

Settings such as `lazyLoadingEnabled`, `aggressiveLazyLoading`, and the methods that trigger lazy loading must be understood in the active configuration. `fetchType` on a relationship lets you express the choice locally.

Logging objects, invoking certain methods, or serializing data can cause relationships to be accessed unexpectedly. Do not treat a getter on a lazy object as an operation guaranteed to perform no I/O.

### 7.2. Transaction Lifecycle Must Be Kept Clear

Do not rely on the assumption that accessing a relationship after leaving the service layer still keeps the same connection or the same data snapshot from the initial transaction.

MyBatis has relationship-loading behavior that depends on the environment and configuration; loading afterward does not guarantee continuation of the previous read context. If an API needs complete items, prepare the required data within a controlled service/transaction boundary.

### 7.3. Caching Does Not Automatically Turn Nested Select into Batch Queries

Caching can avoid some repeated reads for the same statement and parameters. For many-to-one relationships, many records may reference the same customer, so key reuse can be beneficial.

In the order–line-item example, different `orderId` values are different parameters. You should not expect one order's cache entry to avoid line-item queries for all remaining orders.

MyBatis does not automatically combine all nested selects into a single `WHERE order_id IN (...)` query just because they use the same secondary statement. To get that batch-loading behavior, you must design the query and the data-merging step explicitly.

When measuring cost, observe both cold-cache flows and real access patterns. A warm-cache run can mask the number of queries executed on the initial read.

## 8. Nested Result Avoids N+1 but Can Increase Transferred Data

Suppose the `i`-th order has `k_i` line items. With an order–line-item `LEFT JOIN`, the number of returned rows typically corresponds to:

```text
sum of max(1, k_i)
```

An order with no children still produces one row due to the left join. Wide columns of the order are repeated according to the number of corresponding line items.

If you continue joining two independent collections, such as line items and processing history, the row count for a single order can grow as the product of element counts on both sides. MyBatis can merge the objects given proper identity mappings, but the cost of joining, transferring, and processing repeated rows remains.

Therefore, with multiple large collections, an alternative approach can be:

1. Read the required set of parents.
2. Read one child set by the list of parent keys.
3. Group and assign children to parents using explicit rules.

That is an explicit batch-query design, not the same as automatic per-row nested select.

## 9. Pagination: Should the Limit Unit Be the Parent or the Join Row?

### 9.1. Nested Select Easily Preserves the Parent Page

If the main query fetches 20 orders with stable conditions and ordering, nested select can fetch complete line items for each order on that page.

The pagination unit is the parent record. The remaining cost can still be one parent query plus many child queries, so you still need to control page size and how relationships are loaded.

### 9.2. LIMIT on a Join Can Truncate Collections

The following SQL limits join rows:

```sql
SELECT ...
FROM purchase_order o
LEFT JOIN order_item i ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id
LIMIT 1;
```

For order `1001` with two line items, the result can only include one row for that order. After mapping, the object can be missing part of its collection.

Even `LIMIT 2` on the sample data can return only one order instead of two orders, because the first two rows both belong to order `1001`.

### 9.3. Fetch the Parent Page First, Then Join

One PostgreSQL approach is a CTE:

```xml
<select id="findPageWithNestedResult" resultMap="orderJoinMap">
    WITH order_page AS (
        SELECT order_id, order_code
        FROM purchase_order
        ORDER BY order_id
        LIMIT #{limit} OFFSET #{offset}
    )
    SELECT
        p.order_id AS order_id,
        p.order_code AS order_code,
        i.item_id AS item_id,
        i.sku AS item_sku,
        i.quantity AS item_quantity
    FROM order_page p
    LEFT JOIN order_item i ON i.order_id = p.order_id
    ORDER BY p.order_id, i.item_id
</select>
```

If used, add the corresponding method:

```java
List<OrderView> findPageWithNestedResult(
    @Param("limit") int limit,
    @Param("offset") int offset
);
```

The query limits orders first, and only then expands each order into all of its child rows. The service layer must validate pagination parameters.

When using a pagination plugin, you still must verify at which layer the plugin limits SQL and whether the count query counts orders or joined rows. ResultMap cannot fix pagination performed on the wrong unit.

## 10. Data Consistency Across Multiple Read Statements

Nested select executes multiple statements, so there is a time gap between reading the parent and reading child sets. If data changes concurrently, the final result can be affected by the transaction isolation level.

Being in the same transaction does not always mean every statement reads the same snapshot. For example, in environments using per-statement snapshot isolation, later read queries can observe newer data than earlier ones.

Nested result reads relationships through a single SQL statement, avoiding the gap between statements in that flow. Even so, you must understand your DBMS isolation level and read semantics; a single join query does not replace every business consistency requirement.

If you need a structure reflecting a single consistent business state, design both the queries and transaction boundaries rather than merely picking an XML attribute.

## 11. Row Ordering and Handling Large Results

The join example includes:

```sql
ORDER BY o.order_id, i.item_id
```

so parent and child ordering is predictable. Do not rely on physical table order to guarantee collection ordering.

MyBatis offers the `resultOrdered` option for certain nested result flows. Use it only when SQL guarantees that rows for the same parent object appear contiguously per that contract. Enabling it as an optimization without guaranteeing order can cause incorrect result assembly.

With large datasets, returning a `List` still holds the final structure in memory. Reading row by row, via a cursor or result handler, must also account for the fact that a parent object may not have all its children until its entire row group has been read.

Do not infer that a single-SQL nested result automatically solves memory limits or is suitable for reading the entire system at once.

## 12. Calling Both Approaches and Comparing Structures

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured and the example statements are registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    java.util.List<OrderView> selected = mapper.findAllWithNestedSelect();
    java.util.List<OrderView> joined = mapper.findAllWithNestedResult();

    for (OrderView order : selected) {
        System.out.println(
            "select: " + order.getId() + " → " + order.getItems().size()
        );
    }

    for (OrderView order : joined) {
        System.out.println(
            "join: " + order.getId() + " → " + order.getItems().size()
        );
    }
}
```

With eager configuration and the sample data, both should yield the same pairs:

```text
1001 → 2
1002 → 1
1003 → 0
```

When comparing, check line-item IDs, SKUs, quantities, and empty collections. Checking only order count or the absence of exceptions is not enough to catch a mapping that drops elements.

To measure query count, observe actual executed SQL and keep cache state, lazy access patterns, and session scope clear. Do not simply count the number of mapper method calls appearing in caller code.

## 13. Choosing an Approach by Access Pattern

| Scenario | What to prioritize when choosing |
|---|---|
| Reading one parent with a few small relationships | Either can fit; consider SQL clarity and database round trips |
| Parent list needing full children immediately | Avoid N+1 while also evaluating join result size |
| Rarely accessed relationship | Nested select with lazy loading can defer unneeded data |
| Multiple large collections | Watch for row multiplication in joins; consider separate batch loading |
| Parent pagination needed | Keep pages at the parent level; with joins, use appropriate SQL structure |
| Need to reduce network round trips | Measure nested result or batch loading, not just XML line counts |
| Need consistency across the whole structure | Combine query strategy with transaction boundaries and isolation levels |

Nested select and nested result are two tools. You can use them for different relationships within the same application, but each mapper should have an explainable performance and result-shape contract.

## 14. Practice Exercises

Using the lesson's schema and mapper:

1. Read the same data with both approaches and compare all sets of parent and child IDs.
2. Observe the SQL of eager nested select in a session with a cold cache; explain the `1 + N` formula of the example.
3. Switch a nested select relationship to lazy, then compare a flow that does not access items with one that iterates over items for every order.
4. Analyze why the two `SKU-A` rows must be distinguished by `item_id` in nested result.
5. Apply a one-row limit on the join in a separate run; identify which collection gets truncated.
6. Use the fetch-parent-page-first-then-join approach and verify both parent count and child completeness.
7. Design a two-query batch-loading approach for an order page, specifying where line items are grouped by `orderId`.

Your choice should be based on the desired object structure, actual executed SQL statements, transferred row volume, and pagination unit. Mapper, resultMap, `SqlSession`, and transactions must work together to uphold that contract as data volume and access patterns evolve.
