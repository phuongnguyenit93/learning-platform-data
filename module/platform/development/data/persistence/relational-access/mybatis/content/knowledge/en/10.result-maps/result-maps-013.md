# Controlling Identity Keys to Merge Result Rows Accurately

In MYBATIS, the application writes SQL explicitly and declares how to map results back to Java. A join query can return multiple rows for the same parent object, while also repeating a child object due to joining against yet another dataset. To build the right object graph, MyBatis must recognize which rows represent the same object and which represent distinct objects.

This lesson belongs to the **resultMap** chapter and focuses on controlling identification keys in nested result mappings. The topic connects directly to `<id>`, `collection`, `association`, aliases, result ordering, and testing. Understanding this keeps Mapper and SqlSession usage consistent and avoids query optimizations that drop data when integrating into Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish SQL rows from parent objects and child elements.
- Choose identification keys at every level of a resultMap.
- Explain how a multi-row join result is merged into an object graph.
- Spot overly narrow keys that mis-merge and overly wide keys that mis-split.
- Handle composite keys, absent relationships, and duplicated descriptive names/codes.
- Recognize the limits of result merging with respect to pagination, aggregation, and performance.

## 2. One SQL row is not necessarily one parent object

One order has two detail lines:

```text
Order 100
    Line 501
    Line 502
```

When joined, SQL may return:

```text
order_id    line_id
100         501
100         502
```

If you want `List<OrderView>`, the Java result usually needs one order with two lines, not two orders with the same id.

When adding two tags on the order, data can expand to:

```text
order_id    line_id    tag_id
100         501        7
100         501        9
100         502        7
100         502        9
```

Four SQL rows describe:

```text
One order
    Two detail lines
    Two tags
```

MyBatis needs three identification contracts:

| Object level | Identification key in example |
| --- | --- |
| Order | `order_id` |
| Detail line | `line_id`, within order context |
| Tag | `tag_id`, within order context |

These values are declared via `<id>` elements in each resultMap scope.

## 3. What is a mapping identification key?

Declaring:

```xml
<id property="id" column="order_id" />
```

both maps `order_id` to the `id` property and marks that value as participating in object identification.

During nested result processing, MyBatis uses identity mappings to construct internal keys and recognize occurrences of an object. For child objects, the parent context participates in forming the composite key, separating elements belonging to each parent.

You do not need to know the internal key class details to write a correct Mapper. Clearly determine:

1. What object is being described?
2. Which tuple of values distinguishes it from other objects in this model and context?
3. Does SQL return those values completely and consistently?

The internal key used to merge a ResultSet is not a new database constraint, does not generate keys on `INSERT`, and does not replace Java's `equals`/`hashCode`.

When `<id>` is not declared explicitly, MyBatis can use other mappings to construct identification. That does not mean every query fails immediately, but the contract becomes harder to control. Declare the genuinely needed identifying components.

## 4. Complete example: order, detail lines, and tags

### 4.1. Schema

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);

CREATE TABLE tag (
    id BIGINT PRIMARY KEY,
    tag_name VARCHAR(80) NOT NULL
);

CREATE TABLE order_tag (
    order_id BIGINT NOT NULL,
    tag_id BIGINT NOT NULL,
    PRIMARY KEY (order_id, tag_id),
    FOREIGN KEY (order_id) REFERENCES purchase_order(id),
    FOREIGN KEY (tag_id) REFERENCES tag(id)
);
```

One order can have multiple lines with the same SKU—for example, split batches or shipping conditions. Hence, SKU is not the key of a detail line in this model.

### 4.2. Data designed to expose merging bugs

```sql
INSERT INTO purchase_order (id, order_number, status)
VALUES (100, 'ORD-100', 'PAID');

INSERT INTO purchase_order (id, order_number, status)
VALUES (101, 'ORD-101', 'PAID');

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (501, 100, 'KB-001', 2);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (502, 100, 'KB-001', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (503, 101, 'MS-001', 1);

INSERT INTO tag (id, tag_name) VALUES (7, 'VIP');
INSERT INTO tag (id, tag_name) VALUES (9, 'GIFT');

INSERT INTO order_tag (order_id, tag_id) VALUES (100, 7);
INSERT INTO order_tag (order_id, tag_id) VALUES (100, 9);
```

These characteristics are chosen intentionally:

- Two orders with the same status to expose using status as the parent key.
- Two lines with the same SKU but different ids to expose using SKU as the line key.
- One order with multiple lines and multiple tags to expose duplicated elements caused by joins.
- Another order with no tags to test absent relationships.

### 4.3. Java classes

```java
package com.example.order;

public class OrderLineView {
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

```java
package com.example.order;

public class TagView {
    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String orderNumber;
    private String status;
    private List<OrderLineView> lines = new ArrayList<>();
    private List<TagView> tags = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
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

    public List<TagView> getTags() {
        return tags;
    }

    public void setTags(List<TagView> tags) {
        this.tags = tags;
    }
}
```

### 4.4. Mapper

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderView> findAll();
}
```

### 4.5. ResultMap and SQL

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderViewMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id">
            <id property="id" column="line_id" />
            <result property="sku" column="line_sku" />
            <result property="quantity" column="line_quantity" />
        </collection>

        <collection property="tags"
                    ofType="com.example.order.TagView"
                    notNullColumn="tag_id">
            <id property="id" column="tag_id" />
            <result property="name" column="tag_name" />
        </collection>
    </resultMap>

    <select id="findAll" resultMap="orderViewMap">
        SELECT
            po.id AS order_id,
            po.order_number AS order_number,
            po.status AS order_status,
            ol.id AS line_id,
            ol.sku AS line_sku,
            ol.quantity AS line_quantity,
            t.id AS tag_id,
            t.tag_name AS tag_name
        FROM purchase_order po
        LEFT JOIN order_line ol
            ON ol.order_id = po.id
        LEFT JOIN order_tag ot
            ON ot.order_id = po.id
        LEFT JOIN tag t
            ON t.id = ot.tag_id
        ORDER BY
            po.id,
            ol.id,
            t.id
    </select>

</mapper>
```

Each role's labels are unique. `<id column="order_id">` does not collide with `<id column="line_id">` or `<id column="tag_id">`.

## 5. Tracing row by row to understand merging

For order `100`, trace the four rows in SQL order:

| Row | order_id | line_id | tag_id | Expected graph action |
| --- | --- | --- | --- | --- |
| 1 | 100 | 501 | 7 | Create order, add line 501 and tag 7 |
| 2 | 100 | 501 | 9 | Reuse order, recognize existing line 501, add tag 9 |
| 3 | 100 | 502 | 7 | Reuse order, add line 502, recognize existing tag 7 |
| 4 | 100 | 502 | 9 | Corresponding objects have all been recognized |

Expected result:

```text
OrderView id=100
    lines: [501, 502]
    tags:  [7, 9]
```

Not:

```text
lines: [501, 501, 502, 502]
tags:  [7, 9, 7, 9]
```

For order `101`, SQL still returns one row because of line `503`, while tag columns are `NULL`. `notNullColumn="tag_id"` indicates no child tag should be instantiated.

Overall, the result has five SQL rows yet produces two parent objects, three detail lines, and two tag elements in the graph for the sample data.

## 6. Overly narrow keys cause false merges

### 6.1. Using status instead of order id

If `order_status` is marked as the sole identifier component, orders `100` and `101` sharing `PAID` are no longer distinguished under the desired model.

Rows can merge into the same parent object under the declared mapping key, erasing the boundary between the two orders.

A property that is always populated is not automatically a key. It must distinguish objects accurately within the scope of the contract.

### 6.2. Using SKU instead of detail-line id

If the line collection identifies only by `line_sku`, lines `501` and `502` both having `KB-001` can be treated as the same element even though they are two distinct business lines.

The result drops down to one detail line or loses distinguishing info. The fix is using `line_id`, not switching `List` to `Set` or picking a longer product name as the key.

### 6.3. Omitting a composite-key component

If the real identity is `(tenant_id, order_id)`, using only `order_id` fails to distinguish orders with the same number across two tenants.

Return and declare all necessary components. Test data containing only one tenant may fail to expose the bug.

## 7. Overly wide keys also break merging

An identification key should remain stable for the same object across every row describing it.

If you include a value that varies per child row inside the order's identifier—such as a tag id joined via an auxiliary property—order `100` can split into multiple objects, one per tag.

Examples of values that should not be added arbitrarily to parent identity:

- Row number within the ResultSet.
- ID of a child row not belonging to parent identity.
- An expression depending on individual join elements.
- A random or per-row varying value.

Marking every field with `<id>` is not the safest way to prevent mis-merging. It makes identification depend unnecessarily on descriptive data and varying values.

Choose a set of values that is **sufficiently distinguishing yet consistent** for the object being described.

## 8. Descriptive properties of the same object must also be consistent

Even when the `order_id` key is right, rows describing the same order must still agree on single-valued properties such as `orderNumber` and `status`.

For instance, placing a line-dependent expression into `OrderView.status` can give rows with the same `order_id` different values. When the target holds only a scalar property, the model does not specify which value represents the order.

Do not rely on whichever row happens to be processed first to decide business state. Instead:

- Move per-line varying data into the child object.
- Or compute a meaningful aggregate value for the whole order.
- Or select a specific row via explicit SQL rules if required by business logic.

The right key identifies the same object; it does not resolve semantic contradictions among values describing that object.

## 9. Composite keys and parent–child scope

### 9.1. Multiple id elements for one identifier

Example tenant-scoped object:

```xml
<resultMap id="tenantOrderMap"
           type="com.example.order.TenantOrderView"
           autoMapping="false">
    <id property="tenantId" column="tenant_id" />
    <id property="orderId" column="order_id" />
    <result property="orderNumber" column="order_number" />
</resultMap>
```

This example assumes the Java class and SQL return all those properties and columns.

The identifier distinguishes:

```text
(tenant=1, order=100)
(tenant=2, order=100)
```

### 9.2. Local key of a child element

Another schema might use `(order_id, line_number)` as the detail line's primary key rather than a global `line_id`.

In a nested collection, MyBatis combines child identity with the parent context. Thus, some local identifiers can distinguish elements within their proper parent collection. However, when designing a reusable map, declare the object's full identity and usage scope rather than relying on implicit assumptions.

A complete declaration for a composite-key model can look like:

```xml
<collection property="lines"
            ofType="com.example.order.CompositeLineView"
            notNullColumn="line_number">
    <id property="orderId" column="line_order_id" />
    <id property="lineNumber" column="line_number" />
    <result property="sku" column="line_sku" />
</collection>
```

SQL must return the corresponding labels from the detail-line side. `CompositeLineView` must have the properties declared in the configuration.

Avoid a map that happens to work inside one specific parent yet breaks when reused in another scope lacking full distinguishing information.

## 10. NULL and nonexistent child objects

With `LEFT JOIN`, child-side identifier columns can be `NULL` when no matching relationship exists. Never create a child element merely because the parent still has an id.

Semantically wrong example:

```sql
COALESCE(t.id, 0) AS tag_id
```

If `tag_id` is used to check presence, replacing `NULL` with `0` creates a bogus tag. Similarly, using `po.id` as the identifier for an absent child element blurs the boundary between parent and child data.

Principles:

1. Use identifying columns from the proper child-object side.
2. Preserve `NULL` to express absence if that is the join's contract.
3. Choose `notNullColumn` matching the relationship identifier.
4. Use Java types capable of representing unpopulated data when needed.

No parent row is different from an existing parent row with an empty collection. DTOs and tests should distinguish both cases clearly.

## 11. resultOrdered is an ordering commitment

MyBatis provides the `resultOrdered` attribute on statements using nested results. Setting `true` commits that data is ordered so all rows for a parent object appear contiguously; once moving on to another parent group, MyBatis will never revisit an earlier group.

This lesson's example has:

```sql
ORDER BY po.id, ol.id, t.id
```

and `po.id` is the unique parent key in the illustrative schema. If opting into this ordering optimization, you can declare:

```xml
<select id="findAll"
        resultMap="orderViewMap"
        resultOrdered="true">
    <!-- SQL statement preserving the committed parent group order -->
</select>
```

This illustrates the attribute, not a full statement replacing the earlier SQL.

`resultOrdered` does not:

- Add `ORDER BY` automatically.
- Fix an incorrect identification key.
- Allow rows of the same parent to appear scattered while keeping the grouping guarantee.

For composite parent keys, ordering must guarantee proper grouping across the entire identification contract. Never enable this attribute just because one test run happened to appear grouped.

## 12. Accurate object merging does not fix every SQL issue

### 12.1. Does not shrink join row counts

Two independent collections multiply row counts: detail line count times tag count per parent. MyBatis can instantiate each element once in the graph, yet the database and network still process and transfer all generated rows.

If a parent has multiple large collections, consider appropriate fetching strategies rather than relying solely on identifiers to deduplicate in memory.

### 12.2. Does not fix row-multiplied aggregations

In the sample data, the two lines have quantities `2` and `1`, for a true sum of `3`. Joining both tags and running `SUM(ol.quantity)` directly over the multiplied rows yields `6`.

Having only two lines in the final Java collection does not fix an already wrong `SUM` computed in SQL. Aggregate at the proper scope beforehand or design a semantically accurate query.

### 12.3. Does not restore data truncated by join-row pagination

If you fetch only the first two rows of order `100`'s results, you might receive:

```text
100, 501, 7
100, 501, 9
```

Line `502` was never returned by the query. Even a correct identification key cannot conjure up missing elements.

When paginating by parent object, paginate the parent set first and then fetch complete child data for those parents, or use an equivalent dialect-specific query structure. If fetching via multiple statements, account for result ordering and transaction consistency requirements.

Do not treat `LIMIT` on join rows as a complete parent-pagination contract just because the method returns `List<OrderView>`.

## 13. Verifying keys with counts and data correlation

The snippets below are for a practice application, assuming data and a test framework are prepared. The example SQL has deterministic ordering.

```java
List<OrderView> orders = mapper.findAll();

assertEquals(2, orders.size());

OrderView first = orders.get(0);
assertEquals(Long.valueOf(100L), first.getId());
assertEquals("ORD-100", first.getOrderNumber());
assertEquals(2, first.getLines().size());
assertEquals(2, first.getTags().size());

assertEquals(Long.valueOf(501L), first.getLines().get(0).getId());
assertEquals("KB-001", first.getLines().get(0).getSku());
assertEquals(Integer.valueOf(2), first.getLines().get(0).getQuantity());

assertEquals(Long.valueOf(502L), first.getLines().get(1).getId());
assertEquals("KB-001", first.getLines().get(1).getSku());
assertEquals(Integer.valueOf(1), first.getLines().get(1).getQuantity());

OrderView second = orders.get(1);
assertEquals(Long.valueOf(101L), second.getId());
assertEquals(1, second.getLines().size());
assertEquals(Long.valueOf(503L), second.getLines().get(0).getId());
assertTrue(second.getTags().isEmpty());
```

Tags can also be asserted by ID set rather than tying expectations to collection order:

```java
java.util.Set<Long> tagIds = first.getTags().stream()
    .map(TagView::getId)
    .collect(java.util.stream.Collectors.toSet());

assertEquals(java.util.Set.of(7L, 9L), tagIds);
assertEquals(2, first.getTags().size());
```

Checking both the ID set and collection size prevents duplicated elements from being hidden by a Set. Verify tag names as well when confirming descriptive data mapping.

A test with only one parent, one child, and no duplicate descriptive values is unlikely to uncover identification bugs. Choose data that exposes false assumptions.

## 14. Process for diagnosing mis-merging

When a collection drops elements or parent objects split/merge unexpectedly, trace as follows:

1. Run or inspect the exact SQL to see which rows are actually returned.
2. List column labels and eliminate duplicate labels and wrong aliases.
3. Highlight the `<id>` tuples of the parent and each child object.
4. For every row, write down the identification tuple at each level.
5. Look for two distinct objects sharing the same identification tuple, or one object whose identification tuple changes.
6. Check `NULL` handling, join conditions, pagination, and row-dependent expressions.
7. Verify parent counts, child counts, and concrete data after mapping.

Do not start by adding `DISTINCT`, switching collections to `Set`, or marking every field as an id. Those changes may alter symptoms without expressing the true data model.

## 15. Practice exercises

### Exercise 1: row-by-row merging

Using the four rows of order `100` in this lesson, draw the object graph after each row. Indicate which steps reuse an already identified object instead of adding a new element.

### Exercise 2: line key is not SKU

Replace `<id column="line_id">` with identification by `line_sku` in a test configuration of your own. Use two lines sharing a SKU with different ids and quantities to identify what gets lost relative to the desired contract, then fix it.

### Exercise 3: tenants and composite keys

Create two orders sharing the same `order_id` across two tenants. Write a resultMap with all identifying components and propose test data capable of exposing omitting `tenant_id`.

### Exercise 4: pagination

An order has three lines, each combining with two tags in a join result. If SQL fetches only the first four rows, explain why the collections can be incomplete and propose how to paginate by the parent set.

### Exercise 5: separating SQL bugs from mapping bugs

The total quantity of order `100` is `3`, yet an aggregate query after joining tags returns `6`. Explain why adding the right `<id>` on the collection does not fix this aggregate result.

## 16. Takeaways

Identification keys must be sufficient to distinguish distinct objects and remain stable across all rows describing the same object. Place `<id>` accurately at each level, return all required columns, keep aliases distinct, and represent absent relationships with proper `NULL` semantics.

MyBatis can merge multiple rows into an accurate graph, yet it cannot recover data omitted by SQL, fix broken aggregations, or make multi-collection joins cheap on its own. Verifying both object shapes and source data identifies the exact layer that needs adjustment.
