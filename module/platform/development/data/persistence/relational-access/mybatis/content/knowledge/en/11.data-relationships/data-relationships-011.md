# Paginating on JOIN Rows vs. Paginating by Parent Entity

In MYBATIS, the application takes active control of writing SQL and mapping results to Java objects. When a query joins a parent entity with multiple child records, a single parent can appear across multiple SQL rows. Therefore, limiting a ResultSet to 20 rows does not mean getting 20 parent objects, and a child collection can be truncated even when `resultMap` is declared properly.

This lesson belongs to the **Data Relationships** chapter and focuses on picking the right pagination unit, designing SQL, and keeping the result contract consistent. The material connects Mappers, `SqlSession`, `resultMap`, transactions, testing, and query optimization; when integrating Spring Boot or an additional pagination mechanism, you still must verify which SQL layer the limit is applied to.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish a page of JOIN rows from a page of parent entities.
- Explain causes of missing parents, parents repeating across pages, and incomplete child collections.
- Select the parent set first, then fetch relationship data for that exact set.
- Write queries using a CTE or a two-step ID-fetch then graph-fetch approach.
- Count total parents matching the exact filter conditions.
- Preserve stable ordering, evaluate consistency across multiple queries, and use keyset pagination when appropriate.

## 2. First Define "One Item on a Page"

Multiple pagination contracts can be valid:

| Screen | One item on a page | Unit to limit |
| --- | --- | --- |
| Order list | One order | Parent entity |
| Line-item list | One order line | Detail row |
| Flat order–line result table | One order and line pair | Projection row |
| Order list with full details | One order with full child graph | Parent first, relationships second |

Bugs happen when SQL limits one unit while the API advertises another.

This lesson's example uses the contract:

```text
One page contains at most pageSize orders.
Each order contains all of its line items.
Orders with no line items still appear.
Parent order: created_at descending, then id descending.
Line order within a parent: id ascending.
```

If business logic actually needs only a subset of children, such as the three most recent lines per order, that is a different contract that must be stated explicitly. Do not let slicing JOIN rows accidentally become the child-limiting rule.

## 3. Why LIMIT on a JOIN Breaks Parent Pages

Suppose data is already sorted in the desired order of orders:

```text
Order 103: lines 501, 502, 503
Order 102: lines 601, 602
Order 101: no lines yet
Order 100: line 701
```

`LEFT JOIN` returns rows:

| Position | order_id | line_id |
| --- | --- | --- |
| 1 | 103 | 501 |
| 2 | 103 | 502 |
| 3 | 103 | 503 |
| 4 | 102 | 601 |
| 5 | 102 | 602 |
| 6 | 101 | NULL |
| 7 | 100 | 701 |

If you apply:

```sql
LIMIT 2 OFFSET 0
```

at the end of the JOIN query, the database returns only the first two rows. ResultMap can assemble:

```text
One order 103
    lines: [501, 502]
```

There are two bugs at once:

1. The page requested two orders yet returned only one parent.
2. Order 103 needs three lines yet is missing line 503.

The next page with `LIMIT 2 OFFSET 2` contains rows for order 103 and 102. A single parent can appear across multiple pages, each holding only a partial collection.

### 3.1. resultMap Cannot Recover Rows SQL Never Returned

Declaring `<id>` properly helps recognize occurrences of the same object among received rows. It does not run an extra query to fetch line 503 that `LIMIT` already dropped.

Result-merging options and `resultOrdered` also do not change SQL's limiting unit.

### 3.2. DISTINCT Does Not Solve This Automatically

If selecting both parent and child columns, rows `(103, 501)` and `(103, 502)` differ. `DISTINCT` across the whole projection keeps both.

If selecting only parent columns with `DISTINCT`, you can obtain the parent page, but you do not yet have child collection data. You then need a relationship-fetching step or an appropriate SQL structure; that is precisely separating the parent unit from child rows.

## 4. Schema and Practice Data

Pagination examples use PostgreSQL syntax with `LIMIT`, `OFFSET`, and CTEs. When moving to another DBMS, adjust pagination syntax to the matching dialect.

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);
```

```sql
INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (103, 'ORD-103', 'PAID', TIMESTAMP '2026-01-04 09:00:00');

INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (102, 'ORD-102', 'PAID', TIMESTAMP '2026-01-03 09:00:00');

INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (101, 'ORD-101', 'DRAFT', TIMESTAMP '2026-01-02 09:00:00');

INSERT INTO purchase_order (id, order_number, status, created_at)
VALUES (100, 'ORD-100', 'PAID', TIMESTAMP '2026-01-01 09:00:00');

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (501, 103, 'KB-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (502, 103, 'MS-001', 2);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (503, 103, 'CB-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (601, 102, 'KB-001', 3);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (602, 102, 'MS-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (701, 100, 'MS-001', 1);
```

With parent page size 2, unfiltered:

```text
First page: order 103 has 3 lines, order 102 has 2 lines.
Second page: order 101 has 0 lines, order 100 has 1 line.
Total parents: 4.
```

## 5. Target Java Graph

Order line:

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String sku;
    private Integer quantity;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

Order:

```java
package com.example.order;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String orderNumber;
    private String status;
    private LocalDateTime createdAt;
    private List<OrderLineView> lines = new ArrayList<>();

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }

    public List<OrderLineView> getLines() { return lines; }
    public void setLines(List<OrderLineView> lines) { this.lines = lines; }
}
```

Date/time types must be mapped appropriately for MyBatis/JDBC and the environment's column types. The example schema uses timestamps without time zone; a system storing global instants must decide its own types and time conventions.

## 6. Approach One: Select the Parent Page in a CTE, Then JOIN Children

Idea:

```text
Matching parent set
    → sort parents
    → limit parent count
    → JOIN complete children for the selected parents
    → resultMap builds the graph
```

### 6.1. Mapper Interface

```java
package com.example.order;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderView> findPageWithLines(
        @Param("status") String status,
        @Param("sku") String sku,
        @Param("limit") int limit,
        @Param("offset") long offset
    );

    long countMatchingOrders(
        @Param("status") String status,
        @Param("sku") String sku
    );
}
```

`status = null` means no status filter; `sku = null` means no product filter in the example contract. When `sku` has a value, select orders having at least one line with that SKU while still returning **all lines** of every matching order.

### 6.2. Complete Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderWithLinesMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />
        <result property="createdAt" column="order_created_at" />

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id"
                    autoMapping="false">
            <id property="id" column="line_id" />
            <result property="sku" column="line_sku" />
            <result property="quantity" column="line_quantity" />
        </collection>
    </resultMap>

    <sql id="matchingOrderConditions">
        <where>
            <if test="status != null">
                o.status = #{status}
            </if>
            <if test="sku != null">
                AND EXISTS (
                    SELECT 1
                    FROM order_line filter_line
                    WHERE filter_line.order_id = o.id
                      AND filter_line.sku = #{sku}
                )
            </if>
        </where>
    </sql>

    <select id="findPageWithLines" resultMap="orderWithLinesMap">
        WITH parent_page AS (
            SELECT
                o.id,
                o.order_number,
                o.status,
                o.created_at
            FROM purchase_order o
            <include refid="matchingOrderConditions" />
            ORDER BY o.created_at DESC, o.id DESC
            LIMIT #{limit}
            OFFSET #{offset}
        )
        SELECT
            page.id AS order_id,
            page.order_number AS order_number,
            page.status AS order_status,
            page.created_at AS order_created_at,
            ol.id AS line_id,
            ol.sku AS line_sku,
            ol.quantity AS line_quantity
        FROM parent_page page
        LEFT JOIN order_line ol
            ON ol.order_id = page.id
        ORDER BY
            page.created_at DESC,
            page.id DESC,
            ol.id ASC
    </select>

    <select id="countMatchingOrders" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM purchase_order o
        <include refid="matchingOrderConditions" />
    </select>

</mapper>
```

### 6.3. Limit Applied Before Row Count Expands

The CTE reads only parents, so each row of `parent_page` corresponds to one order. `LIMIT 2` limits to two parents, and the outer join can then return five rows for those two orders.

That is the right result: page size limits order count, not the total number of detail lines read.

Do not add another `LIMIT #{limit}` at the end of the outer join, because that would slice the graph after parents were properly selected.

### 6.4. Outer ORDER BY Remains Necessary

Ordering inside the CTE decides which parents belong to the page. It does not automatically act as an ordering guarantee for the entire outer result.

`ORDER BY` on the outer query preserves parent order and keeps child lines contiguous by ID. If `resultOrdered="true"` is chosen, ensure the parent-grouping guarantee is always met by SQL; that attribute does not sort data itself.

### 6.5. EXISTS Separates Parent Filtering from Child Fetching

The SKU condition is used inside the CTE to pick parents. The outer join does not filter `ol.sku`, so order 103 matching `KB-001` still includes `KB-001`, `MS-001`, and `CB-001` in its collection.

Moving the SKU condition down to an outer `WHERE ol.sku = #{sku}` changes the contract to returning only lines matching the SKU. A query can paginate parents properly yet still leave collections incomplete relative to the original requirement.

## 7. Counting Total Parent Entities

Under this lesson's contract, `totalElements` should be the count of matching orders, not joined row count or order-line count.

Different count expressions:

| Expression/query | What is being counted? |
| --- | --- |
| `COUNT(*)` on parent table filtered with EXISTS | Matching parents |
| `COUNT(*)` on parent–child LEFT JOIN | Result rows, including parent rows with no children |
| `COUNT(ol.id)` on join | Occurrences of non-null child ID |
| `COUNT(DISTINCT o.id)` on appropriate join | Distinct parent IDs in the joined set |

`COUNT(DISTINCT o.id)` can be used when schema and query match, but it does not solve everything automatically: composite parent keys need full-tuple counting, join predicates still need the right semantics, and cost must be evaluated.

A count query on the parent set with `EXISTS` usually expresses "parents having at least one matching child" clearly. Do not multiply rows and then use a count expression to hide an unclear filter design.

Access control, tenant, status, and soft-delete predicates, if any, must be applied consistently to both the parent set and the count query. The shared fragment in this example only shares predicates when every call site uses a compatible table alias `o`.

## 8. Approach Two: Fetch Parent IDs, Then Fetch the Graph by ID Set

Another option is two queries:

```text
Query 1: fetch ordered parent IDs for the page
Query 2: fetch complete graph for that ID set
Merge step: return parents in Query 1's exact order
```

This is useful when you want to manage page selection separately or fetch multiple data branches for a parent set. It is not N+1 as long as a graph-fetching query handles the whole ID set rather than running once per parent.

### 8.1. Additional Mapper Methods

```java
List<Long> findPageIds(
    @Param("status") String status,
    @Param("sku") String sku,
    @Param("limit") int limit,
    @Param("offset") long offset
);

List<OrderView> findWithLinesByIds(@Param("ids") List<Long> ids);
```

These are additional methods added to the already-declared interface, requiring the corresponding imports from the earlier example.

### 8.2. Additional Statements

```xml
<select id="findPageIds" resultType="java.lang.Long">
    SELECT o.id
    FROM purchase_order o
    <include refid="matchingOrderConditions" />
    ORDER BY o.created_at DESC, o.id DESC
    LIMIT #{limit}
    OFFSET #{offset}
</select>

<select id="findWithLinesByIds" resultMap="orderWithLinesMap">
    SELECT
        o.id AS order_id,
        o.order_number AS order_number,
        o.status AS order_status,
        o.created_at AS order_created_at,
        ol.id AS line_id,
        ol.sku AS line_sku,
        ol.quantity AS line_quantity
    FROM purchase_order o
    LEFT JOIN order_line ol
        ON ol.order_id = o.id
    WHERE o.id IN
    <foreach collection="ids"
             item="id"
             open="("
             separator=","
             close=")">
        #{id}
    </foreach>
    ORDER BY o.id, ol.id
</select>
```

These statements reuse the `resultMap` and fragment in the same Mapper. Never invoke the `IN` statement with an empty ID list; handle empty pages on the caller side.

If the model includes tenants or access rules, the graph-fetching query must enforce the same appropriate scope. An ID list does not replace maintaining application data boundaries.

### 8.3. Restoring Page Order by the ID List

`IN (103, 102)` expresses set membership; it does not require the database to return rows in the exact order `103, 102`. In this example, the graph query sorts by ascending ID for grouping, so the caller must restore the page list's order.

```java
List<Long> ids = mapper.findPageIds(status, sku, limit, offset);

if (ids.isEmpty()) {
    return java.util.List.of();
}

List<OrderView> loaded = mapper.findWithLinesByIds(ids);

java.util.Map<Long, OrderView> byId = loaded.stream()
    .collect(java.util.stream.Collectors.toMap(
        OrderView::getId,
        java.util.function.Function.identity()
    ));

List<OrderView> ordered = new java.util.ArrayList<>();

for (Long id : ids) {
    OrderView order = byId.get(id);
    if (order == null) {
        throw new IllegalStateException(
            "Order in page set no longer exists when loading graph: " + id
        );
    }
    ordered.add(order);
}

return ordered;
```

This snippet is the illustrative body of a service method, assuming `mapper`, filters, and page parameters are prepared. Failing when a parent vanishes reflects this example's contract; an application may choose retry or another policy if concurrent changes between queries are acceptable.

Do not silently drop missing IDs and treat a shortened page as normal if the API promises a consistent parent set. Determine the cause and policy when data changes.

## 9. Multiple Queries and Consistency Requirements

### 9.1. Same Transaction Does Not Automatically Mean Same Data Snapshot

Between counting, fetching IDs, and fetching the graph, another transaction can insert, delete, or update data. Using the same `SqlSession` or transaction is part of the design, but database isolation levels determine what statements observe.

Do not claim that disabling auto-commit or using any read transaction automatically guarantees all three queries see the same snapshot.

In Spring Boot, `@Transactional(readOnly = true)` expresses read-transaction intent; the `readOnly` attribute alone does not imply choosing an isolation level that creates a repeatable snapshot across all databases.

### 9.2. Choosing the Needed Consistency Contract

Different requirements exist:

- Operational lists tolerate totals shifting slightly under concurrent writes.
- Reports need consistent datasets between counts and details.
- Forward-only pagination APIs prioritize moving forward without requiring exact total counts.

Choose transaction boundaries and isolation levels accordingly, then test in your target environment. A single CTE statement narrows the gap between selecting parents and fetching children since both live in one statement; a separate count query still must be considered in the response's overall consistency contract.

Do not add write locks to every list query just for a sense of consistency. Real requirements and database mechanics should guide the choice.

## 10. Stable Ordering and Page Parameters

### 10.1. Include a Tie-Breaker

If sorting only by `created_at`, multiple orders with the same timestamp can swap relative positions across runs. Add a unique key as a tie-breaker:

```sql
ORDER BY created_at DESC, id DESC
```

Both parent selection and the returned contract must use the same ordering logic. If `id` is unique only within a tenant, design full keys and filter scopes accordingly.

### 10.2. Input Validation

A convention using 0-based page numbers:

```java
if (pageIndex < 0 || pageSize <= 0 || pageSize > maximumPageSize) {
    throw new IllegalArgumentException("Invalid pagination parameters");
}

long offset = Math.multiplyExact((long) pageIndex, pageSize);
```

`maximumPageSize` is an application-defined limit. Use appropriate types and multiplication to avoid integer overflow when computing `offset`.

In XML, use `#{limit}` and `#{offset}` to bind values per dialect syntax capabilities, never raw string interpolation with `${...}`. Dynamic sort choices must also map to controlled expressions rather than accepting raw column names from requests.

### 10.3. Large Offsets Still Carry Cost

Selecting parents first ensures pagination unit correctness, yet large offsets can still require skipping many records. Filter and sort indexes, execution plans, and dataset size must be evaluated separately.

No single index is optimal for every filter. For the sample query, you can investigate indexes supporting parent ordering and `EXISTS` on order lines, then verify via database execution plans.

## 11. Keyset Pagination on the Parent Set

When fetching the next page in descending order, you can use the key pair from the last parent on the current page instead of `offset`.

With non-null timestamps in the sample schema, the continuation condition takes the form:

```sql
WHERE
    o.created_at < :lastCreatedAt
    OR (
        o.created_at = :lastCreatedAt
        AND o.id < :lastId
    )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :limit
```

`:...` here represents conceptual parameters. In MyBatis XML, use `#{...}` and escape less-than signs:

```xml
AND (
    o.created_at &lt; #{lastCreatedAt}
    OR (
        o.created_at = #{lastCreatedAt}
        AND o.id &lt; #{lastId}
    )
)
```

The cursor predicate must live inside the parent-selection step alongside the query's filters. Only afterward are complete children fetched for those selected parents.

Points to maintain:

- The cursor contains the exact sort components taken from the last parent on the page.
- Comparison direction matches `ORDER BY`.
- Filters do not change across pages in a way that invalidates the cursor.
- If a sort column can be `NULL`, define explicit rules for ordering and continuation.
- If sort values are updated between pages, behavior still must be defined.

Keyset pagination usually fits forward-scrolling flows well, though it does not inherently support jumping directly to arbitrary high page numbers or creating an immutable snapshot against all data changes.

## 12. RowBounds or Pagination Libraries Do Not Automatically Pick the Right Layer

`RowBounds` is MyBatis's result-limiting mechanism; by itself it does not guarantee SQL was rewritten into proper parent-entity physical pagination. Nested results also have constraints and settings regarding `RowBounds` usage that must be understood in the runtime environment.

A pagination plugin can rewrite SQL by adding limits. If a limit is appended to the outside of a one-to-many join, the graph-truncation issue still happens.

When using any extra mechanism, inspect the generated SQL and check:

1. Is the limit placed on the parent query or on the joined row set?
2. Is the count query counting parents or rows?
3. Is a second limit being added onto a query already paginated inside a CTE?
4. Do returned ordering and child collections still match the contract?

Do not merely check that `List.size()` equals page size on a case with one child per parent and conclude the mechanism works. Cases with many children and parents without children expose the actual pagination unit.

## 13. Page Size Limits Parents, Not Graph Size

Two parents can have thousands of child lines. A page with only two outer elements can still generate a huge payload and an expensive query.

Picking the right unit does not replace designing what data to return. Consider:

- List pages returning summary DTOs without loading full collections.
- Loading one parent's details via a separate operation.
- Paginating children under a separate contract when collections grow large.
- Fetching multiple collections by parent key set instead of joining every branch into one ResultSet.

Do not silently slice children and still call the result "full details". When children are limited, publish the count, condition, or continuation path so callers understand what data they hold.

## 14. Verifying Page Boundaries and Child Completeness

The snippets below are testing guidance for applications, assuming schema, fixture, and test framework assertions are prepared.

### 14.1. First Page Has Two Parents and All Five Lines

```java
List<OrderView> firstPage = mapper.findPageWithLines(null, null, 2, 0L);

assertEquals(2, firstPage.size());
assertEquals(Long.valueOf(103L), firstPage.get(0).getId());
assertEquals(Long.valueOf(102L), firstPage.get(1).getId());
assertEquals(3, firstPage.get(0).getLines().size());
assertEquals(2, firstPage.get(1).getLines().size());
assertEquals(Long.valueOf(503L), firstPage.get(0).getLines().get(2).getId());
assertEquals(4L, mapper.countMatchingOrders(null, null));
```

Checking the last line of the first parent catches collection truncation even when that parent itself is returned.

### 14.2. Next Page Preserves Parents Without Children

```java
List<OrderView> secondPage = mapper.findPageWithLines(null, null, 2, 2L);

assertEquals(2, secondPage.size());
assertEquals(Long.valueOf(101L), secondPage.get(0).getId());
assertTrue(secondPage.get(0).getLines().isEmpty());
assertEquals(Long.valueOf(100L), secondPage.get(1).getId());
assertEquals(1, secondPage.get(1).getLines().size());
```

With an unchanged fixture, ID sets from the two pages must be disjoint and their union must contain all four parents.

### 14.3. Filtering by Child While Returning Complete Collections

```java
List<OrderView> orders = mapper.findPageWithLines(null, "KB-001", 2, 0L);

assertEquals(2, orders.size());
assertEquals(2L, mapper.countMatchingOrders(null, "KB-001"));
assertEquals(3, orders.get(0).getLines().size());
assertEquals(2, orders.get(1).getLines().size());
assertEquals("MS-001", orders.get(0).getLines().get(1).getSku());
```

The `MS-001` line remains present in the order selected because of `KB-001`. This is a contract detail easily broken when moving predicates down onto the join branch used to load children.

### 14.4. Additional Valuable Cases

| Case | What to verify |
| --- | --- |
| No matching parents | Empty items, total equals 0 |
| Offset past the end | Empty items while total may still be greater than 0 |
| Multiple parents with identical `created_at` | `id` tie-breaker keeps order deterministic |
| One parent with child count larger than page size | Collection remains complete per contract |
| Two-step ID fetch and graph fetch | Order matches ID list; never calls empty `IN` |
| Data changes between queries | Consistency/retry policy matches design |
| Cursor | Last parent on page and continuation predicate match |

Mocking a Mapper does not verify actual `LIMIT` placement, `COUNT` accuracy, or how MyBatis merges the ResultSet. These contracts must pass through real SQL and drivers in integration tests.

## 15. Diagnostic Workflow for a Broken Page

When seeing too few parents, repeated parents, or missing collection elements:

1. State explicitly whether one page item is a parent, a child, or a flat row.
2. Inspect actual SQL, including SQL rewritten by pagination plugins.
3. Determine whether the limit is applied before or after joins multiply rows.
4. Check whether SQL returns all rows for every selected parent.
5. Check `resultMap` identifiers, aliases, and `notNullColumn`.
6. Compare predicates across count query, parent selection, and relationship loading.
7. Check ordering, tie-breakers, and order restoration in the two-step approach.
8. Check for data changing between statements if results are not reproducible.

If SQL only returns partial children, fix the query layer. If SQL already has all rows yet the graph is still missing or duplicating nodes, inspect the identification and mapping layer. Separating these two layers avoids adding Java deduplication to mask a broken parent page.

## 16. Practice Exercises

### Exercise 1: Observing Row Pages

Using the sample data, run the JOIN query and apply a two-row limit at the outer end. Write out the results of the first two pages and compare parent and child counts against the two-order page contract.

### Exercise 2: Selecting Parents First

Write a query fetching a page of two departments and all of their employees. Include one department with five employees and one department with no employees. Indicate where the limit must be placed.

### Exercise 3: Filtering by Child

Requirement: fetch orders containing SKU `KB-001` while returning all lines. Compare a `WHERE` predicate on the loaded line branch against `EXISTS` used for selecting parents. Write a case with another SKU to detect filtered-out collections.

### Exercise 4: Counting and Ordering

In the two-step approach, the ID list is `[103, 102]` while the graph query returns ascending IDs. Restore the order, handle an empty ID list, and determine the appropriate parent total count query.

### Exercise 5: Cursors and Concurrent Data

Design a cursor for `created_at DESC, id DESC`. Explain what changes if a new order arrives or an older order's `created_at` is updated between two page fetches. Choose a consistency contract suited for an operational screen.

## 17. Key Takeaways

A page of JOIN rows and a page of parent entities are two different contracts. When you need a parent page with complete collections, select and limit the parent set first, then fetch relationship rows belonging to that set.

Keep count queries, stable ordering, and child-filter semantics accurate. `resultMap` helps assemble received rows into a graph; page completeness still starts from SQL design and consistency requirements across the entire read operation.
