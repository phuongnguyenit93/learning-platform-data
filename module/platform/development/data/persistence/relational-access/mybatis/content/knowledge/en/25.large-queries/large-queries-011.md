# Paginating Parent Objects When Mapping Collections via JOIN

When MyBatis uses a `resultMap` with a `collection`, multiple SQL rows can be merged into a single parent object containing a list of child objects. Consequently, SQL row count and parent object count are two different quantities.

If `LIMIT` is placed directly on the join result, a page can have fewer parents than expected or contain truncated collections. The proper design typically selects the page of parents first, and then loads the child rows for those parents via a join or a batched query.

## 1. Why is LIMIT on a JOIN not a parent limit?

Suppose we have data:

| Order | Line item count |
|---|---:|
| 101 | 5 |
| 102 | 2 |
| 103 | 0 |

Query:

```sql
SELECT o.id AS order_id,
       l.id AS line_id,
       l.product_name
FROM order_header o
LEFT JOIN order_line l ON l.order_id = o.id
ORDER BY o.id, l.id
LIMIT 3;
```

The first three SQL rows can all belong to order 101. After MyBatis merges the results, the application receives:

```text
One Order 101 object
  lines = first three out of five line items
```

Two bugs happen simultaneously:

- The page holds only one parent, even though three orders may have been expected.
- Order 101's collection is missing two line items.

The next page using `OFFSET 3` can start with the remaining two lines of order 101, causing the same parent to appear across multiple pages with incomplete collections.

`resultMap` only merges rows actually returned by SQL. It does not know about child rows discarded by `LIMIT` to re-query them automatically.

## 2. Proper identifiers in resultMap are necessary but insufficient

A parent-child result map typically defines `<id>` for both parent and child. That helps MyBatis recognize rows belonging to the same object and avoid duplicate object creation when processing join results.

However, proper identifiers cannot fix a SQL limit placed at the wrong level. If a row is absent from the result set, result mapping cannot recover it.

Nor can it be fixed mechanically with `DISTINCT`:

- `DISTINCT` across both parent and child columns still keeps multiple rows because each child differs.
- `DISTINCT` on parent columns alone discards the data needed to build the collection.

Separate the parent page selection from the joined rows used to construct the object graph.

## 3. Two main implementation approaches

| Approach | How it works | Considerations |
|---|---|---|
| One SQL, two logical stages | CTE/subquery paginates parents, then joins children | Single statement, though joined row count can still be large |
| Two batched queries | Fetch parent page, then fetch all children for parents in that page | Avoids repeating parent columns; requires merging results and checking snapshot behavior between queries |

Another option is paginating parents and using a nested select per collection. While accurate on parent counts, that easily causes N+1 queries. For pages with many parents, a single batched child query makes SQL round trips far easier to control.

The main examples use PostgreSQL and `LIMIT/OFFSET`. For other database systems, adjust row-limiting syntax while keeping the select-parents-first principle intact.

## 4. Illustrative model and schema

```sql
CREATE TABLE order_header (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES order_header(id)
);

CREATE INDEX idx_order_header_page
ON order_header (tenant_id, status, created_at DESC, id DESC);

CREATE INDEX idx_order_line_order_id
ON order_line (order_id, id);
```

Parent bean:

```java
package example.orders;

import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private long id;
    private OffsetDateTime createdAt;
    private String status;
    private List<OrderLineView> lines = new ArrayList<>();

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public OffsetDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(OffsetDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }
}
```

Child bean:

```java
package example.orders;

public class OrderLineView {
    private long id;
    private long orderId;
    private String productName;
    private int quantity;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public long getOrderId() {
        return orderId;
    }

    public void setOrderId(long orderId) {
        this.orderId = orderId;
    }

    public String getProductName() {
        return productName;
    }

    public void setProductName(String productName) {
        this.productName = productName;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}
```

The example uses table-wide unique parent and child IDs. If real identifiers are composite keys, include all key components in both SQL and result mappings.

## 5. Single SQL: paginate parents in a CTE then JOIN

Mapper interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderQueryMapper {
    List<OrderView> findPageWithLines(
            @Param("tenantId") long tenantId,
            @Param("status") String status,
            @Param("pageSize") int pageSize,
            @Param("offset") long offset);

    long countOrders(@Param("tenantId") long tenantId,
                     @Param("status") String status);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderQueryMapper">
    <resultMap id="lineResult" type="example.orders.OrderLineView">
        <id property="id" column="line_id"/>
        <result property="orderId" column="line_order_id"/>
        <result property="productName" column="line_product_name"/>
        <result property="quantity" column="line_quantity"/>
    </resultMap>

    <resultMap id="orderWithLines" type="example.orders.OrderView">
        <id property="id" column="order_id"/>
        <result property="createdAt" column="order_created_at"/>
        <result property="status" column="order_status"/>
        <collection property="lines"
                    resultMap="lineResult"
                    notNullColumn="line_id"/>
    </resultMap>

    <select id="findPageWithLines"
            resultMap="orderWithLines"
            resultOrdered="true"
            useCache="false">
        WITH page_orders AS (
            SELECT id, created_at, status
            FROM order_header
            WHERE tenant_id = #{tenantId}
              AND status = #{status}
            ORDER BY created_at DESC, id DESC
            LIMIT #{pageSize}
            OFFSET #{offset}
        )
        SELECT p.id AS order_id,
               p.created_at AS order_created_at,
               p.status AS order_status,
               l.id AS line_id,
               l.order_id AS line_order_id,
               l.product_name AS line_product_name,
               l.quantity AS line_quantity
        FROM page_orders p
        LEFT JOIN order_line l ON l.order_id = p.id
        ORDER BY p.created_at DESC, p.id DESC, l.id ASC
    </select>

    <select id="countOrders" resultType="long" useCache="false">
        SELECT COUNT(*)
        FROM order_header
        WHERE tenant_id = #{tenantId}
          AND status = #{status}
    </select>
</mapper>
```

### 5.1. LIMIT is placed on the parent set

`page_orders` selects up to `pageSize` orders first. The outer query fetches all line items for those selected orders without another `LIMIT` truncating the joined results.

If the page contains three orders with 5, 2, and 0 lines, the outer SQL returns 5 + 2 + 1 rows due to `LEFT JOIN`. MyBatis merges them into three parents, where the order without lines gets an empty collection per the mapping and bean in the example.

### 5.2. ORDER BY is needed at both levels

`ORDER BY` inside the CTE determines which parents belong to the page. The outer `ORDER BY` determines the final result order and guarantees rows of the same parent remain contiguous.

Do not assume subquery order is automatically preserved after joining. ID serves as a secondary key so identical timestamps do not produce ambiguous pagination order.

### 5.3. resultOrdered is an assertion about the data

`resultOrdered=true` tells MyBatis the results are already grouped in the order expected for nested result mapping. It does not inject `ORDER BY` and does not fix SQL where rows of the same parent are interleaved.

In the example, ordering by `created_at`, parent ID, then child ID keeps every parent group contiguous. Preserve this invariant whenever modifying sorts or adding joins.

### 5.4. notNullColumn prevents creating spurious child objects

With `LEFT JOIN`, a parent without children still produces a row whose child columns are null. `notNullColumn="line_id"` specifies creating a child object only when the child key has a non-null value.

Without this distinction in an unsuitable mapping, the application could receive a blank child element instead of an empty list. Distinct aliases for parent and child columns also prevent collisions between columns sharing the name `id`.

## 6. Same principle with a subquery

A CTE is not mandatory. You can write:

```sql
SELECT p.id AS order_id,
       p.created_at AS order_created_at,
       p.status AS order_status,
       l.id AS line_id,
       l.order_id AS line_order_id,
       l.product_name AS line_product_name,
       l.quantity AS line_quantity
FROM (
    SELECT id, created_at, status
    FROM order_header
    WHERE tenant_id = #{tenantId}
      AND status = #{status}
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize}
    OFFSET #{offset}
) p
LEFT JOIN order_line l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id ASC;
```

Pick syntax matching your database system and project standards. The critical check is that the limit applies to parents before row multiplication from the one-to-many relationship.

## 7. When filter predicates live on the child table

Suppose you need orders that have at least one line item containing a keyword, while still returning all line items of those orders.

Do not filter the child rows used to assemble the collection directly and expect all children to remain present. Instead, apply an existence predicate at the parent selection level:

```sql
WITH page_orders AS (
    SELECT o.id, o.created_at, o.status
    FROM order_header o
    WHERE o.tenant_id = #{tenantId}
      AND o.status = #{status}
      AND EXISTS (
          SELECT 1
          FROM order_line matching_line
          WHERE matching_line.order_id = o.id
            AND matching_line.product_name LIKE #{namePattern}
      )
    ORDER BY o.created_at DESC, o.id DESC
    LIMIT #{pageSize}
    OFFSET #{offset}
)
SELECT ...
FROM page_orders p
LEFT JOIN order_line l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id;
```

`SELECT ...` is abbreviated for the columns shown in the full query. `EXISTS` selects qualifying parents; the outer join fetches all children of those parents.

If the business requirement asks to return only the line items matching the keyword, you can intentionally filter the outer join. In that case, the collection represents "matching lines", not "all order lines". Name and document the DTO/contract clearly so consumers are not misled.

### 7.1. Parent-filtering predicates must run before pagination

If you fetch parents first and then use an outer `INNER JOIN` to drop parents lacking matching children, the resulting page can end up short even when many qualifying parents exist further ahead.

To exclude parents without matching children, place the corresponding `EXISTS` inside the parent set before `LIMIT`. The paginated set must be the exact set of business-qualifying parents.

## 8. COUNT must count the same parent set

The following counts join rows:

```sql
SELECT COUNT(*)
FROM order_header o
JOIN order_line l ON l.order_id = o.id;
```

An order with five lines contributes five to the count. If the UI displays total orders, that is not the desired number.

When filtering only on parent columns, count the parent table directly with the same filters. When filtering by child existence, the count must also include the corresponding `EXISTS`:

```sql
SELECT COUNT(*)
FROM order_header o
WHERE o.tenant_id = #{tenantId}
  AND o.status = #{status}
  AND EXISTS (
      SELECT 1
      FROM order_line l
      WHERE l.order_id = o.id
        AND l.product_name LIKE #{namePattern}
  );
```

`COUNT(DISTINCT o.id)` can count parents in some join queries, though its plan and cost should be evaluated. Nor does it fix a page query that truncates collections.

If count and page data run as two separate statements during concurrent updates, the two results can reflect different points in time. A transaction does not automatically guarantee the same snapshot across all isolation levels.

## 9. Two batched queries: parent page then load children

This approach suits cases where you want to avoid repeating parent columns on every child row or when a page loads multiple collections.

Sequence:

1. Query the parent page with `ORDER BY` and limit.
2. If no parents are returned, return an empty page immediately.
3. Extract the list of parent IDs on the page.
4. Query all children for those IDs.
5. Attach children by `order_id`, preserving parent order from the first query.

Child query SQL can use `foreach`:

```xml
<select id="findLinesForOrders" resultMap="lineResult">
    SELECT id AS line_id,
           order_id AS line_order_id,
           product_name AS line_product_name,
           quantity AS line_quantity
    FROM order_line
    WHERE order_id IN
    <foreach collection="orderIds"
             item="orderId"
             open="("
             separator=","
             close=")">
        #{orderId}
    </foreach>
    ORDER BY order_id, id
</select>
```

The matching interface needs the parameter name:

```java
List<OrderLineView> findLinesForOrders(
        @Param("orderIds") List<Long> orderIds);
```

Do not call the query with an empty list if it produces `IN ()`. Nor should you handle an empty list by omitting the `WHERE` clause altogether, as that could load every line item in the table.

### 9.1. Merging in Java and preserving order

Assuming `parents` is the `List<OrderView>` from the parent query with empty collections, and `lines` is the result of loading children:

```java
Map<Long, OrderView> parentsById = new HashMap<>();
for (OrderView parent : parents) {
    parentsById.put(parent.getId(), parent);
}

for (OrderLineView line : lines) {
    OrderView parent = parentsById.get(line.getOrderId());
    if (parent == null) {
        throw new IllegalStateException("Line item does not belong to selected page");
    }
    parent.getLines().add(line);
}

return parents;
```

Return the original `parents` list to keep the initial page order. Do not assume key order inside `IN (...)`, the child query's return order, or a `HashMap` preserves parent sort order.

With a bounded parent page, the `IN` list is bounded accordingly. If page sizes can be very large, still account for database parameter-count limits and query cost.

### 9.2. Snapshot between two queries

Between fetching parents and fetching children, data may change. A transaction under a default isolation level like PostgreSQL `READ COMMITTED` can still use different snapshots for the two statements.

If a consistent snapshot is needed, choose an appropriate isolation level or snapshot mechanism and test against the real database. A single SQL statement using CTE/join avoids the gap between two statements in the PostgreSQL example, though overall concurrency requirements still need business evaluation.

## 10. Using keyset on the parent set for deep pages

Paginating parents first fixes collection correctness, while deep `OFFSET` still carries cost. You can apply keyset pagination directly inside the parent set:

```sql
WITH page_orders AS (
    SELECT id, created_at, status
    FROM order_header
    WHERE tenant_id = #{tenantId}
      AND status = #{status}
      AND (
          created_at < #{lastCreatedAt}
          OR (created_at = #{lastCreatedAt} AND id < #{lastId})
      )
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize}
)
SELECT ...
FROM page_orders p
LEFT JOIN order_line l ON l.order_id = p.id
ORDER BY p.created_at DESC, p.id DESC, l.id;
```

In MyBatis XML, `<` must be escaped as `&lt;`. The first page uses a branch without the anchor condition.

The pagination cursor holds the key of the last returned parent, not the key of the last child row in the result set. Even when a parent has many lines, those lines belong to the same pagination unit.

If fetching one extra parent to determine `hasMore`, distinguish parent limits from joined row limits. You can fetch `pageSize + 1` parents and drop the extra parent after mapping; note this still loads children for that extra parent, so weigh its cost when collections are large.

## 11. Multiple collections can cause a Cartesian product

If one order has five line items and three tags, joining both collections simultaneously can produce 5 × 3 = 15 rows for the same parent.

Result mapping with proper identifiers avoids creating duplicate child objects, yet does not eliminate the cost of transferring and processing 15 SQL rows. With several one-to-many relationships, row counts can grow rapidly.

In that situation, loading parents and then loading each child group in batches is easier to control:

```text
1 query for parent page
1 query for all line items of the page
1 query for all tags of the page
```

That scales with the number of relationship groups, not once per parent. You still need to match keys properly, preserve ordering, and evaluate snapshot requirements.

## 12. Settings that do not solve the problem on their own

| Option | Why it does not solve the core problem |
|---|---|
| Adding `<id>` to resultMap | Helps identify objects, does not restore child rows truncated by SQL |
| `resultOrdered=true` | Asserts group ordering, does not move where LIMIT applies |
| Larger `fetchSize` | Tunes JDBC fetch hints, does not limit by parent |
| Cursor<T> | Changes how results are consumed, does not fix broken pagination SQL |
| RowBounds | Does not replace pre-selecting parents; nested mapping also has safety rules and costs |
| Plugin appending LIMIT to end of SQL | May still limit joined rows instead of parents |
| COUNT(DISTINCT parent_id) | Fixes count, does not fix missing collection items |

If using a pagination plugin, inspect the final generated SQL. Appending `LIMIT` to the outermost statement works for many flat queries, yet is not automatically right for collections assembled via joins.

## 13. Limiting parent count does not limit child count

A page of 20 orders does not mean the result set has only 20 or a few dozen rows. A single order with 100,000 line items can still make the page huge.

Evaluate:

- Average child counts and extreme outliers.
- Total returned payload size and large columns.
- Time spent mapping, serializing, and transmitting responses.
- Memory footprint of the parent-child object graph.

If the business does not need every child in the list view, return parent DTOs with counts/summaries and load details on a separate endpoint. If children must be paginated separately, explicitly present the collection as bounded rather than pretending it is the entire relationship.

## 14. Testing to catch collection truncation bugs

A test dataset should include at least:

- A parent with more children than the page size.
- A parent with one child.
- A parent with zero children.
- Multiple parents with identical sort timestamps.
- First, middle, and final pages.

Key checks:

| Scenario | Expectation |
|---|---|
| One parent with five children, pageSize=2 parents | Selected parent includes all five children |
| Parent with no children | Appears if allowed by parent set, with an empty collection |
| Two parents with identical created_at | Secondary ID key keeps ordering stable |
| Traversing all pages on static data | No duplicate or missing parents caused by child rows |
| Child existence filter | Selects qualifying parents and returns the contracted collection scope |
| Count | Counts qualifying parents, not join rows |
| Two batched queries | Preserves parent order and skips child query when page is empty |
| Multiple collections | No duplicate elements and SQL row count evaluated |
| Concurrent updates | Behavior aligns with chosen consistency level |

Compare each parent's child ID set against a direct verification query rather than checking only `parents.size()`. A page with the right parent count can still contain incomplete collections.

On a static dataset, iterate through all pages and verify every parent appears once with every collection matching source data.

## 15. Evaluating execution plans

Monitor both the parent selection stage and the child retrieval stage:

- Does the parent stage use an index matching tenant, status, and ordering?
- Does deep OFFSET scan too many rows?
- Does `EXISTS` have supporting index coverage?
- Does the child join use the `order_id` key?
- How much does physical row count expand compared to parent count?
- Are there large sorts or excessive repeated data transfers?

Do not benchmark only the first page with parents having few children. Use data matching production distributions, including parents with large collections.

## 16. Application principles

Define clearly that a page is counted in parent objects, and apply the limit directly to qualifying parents before joining. Declare proper identifiers, aliases, and group ordering so MyBatis builds complete collections.

When child datasets are large or involve multiple one-to-many relationships, consider batched loading after the parent query and verify snapshot requirements. Whether choosing CTEs, subqueries, or two queries, verify the parent set, complete collections, and total count—that is the proof of correct pagination for object graphs.