# Role of `id` in Eliminating Duplicate Objects When Merging Results

When a JOIN query returns multiple rows for the same parent or child object, MyBatis needs to know which rows represent the same object. In nested result mapping, `<id>` elements provide the identifying values so MyBatis can recognize an existing object and build the graph rather than adding the same element again for every SQL row.

This lesson belongs to the **Data Relationships** chapter of the **MYBATIS** module. The focus is on distinguishing SQL rows from Java objects, choosing accurate identifiers at each `resultMap` level, handling composite keys, and understanding the limits of merging. This is part of taking active control over writing SQL while consistently mapping results back to objects.

## 1. One Object Can Appear Across Multiple JOIN Rows

Suppose an order has:

- Two order lines.
- Two tags.

JOINing both relationships at once can return four combinations:

```text
Order 101, line 1001, tag 201
Order 101, line 1001, tag 202
Order 101, line 1002, tag 201
Order 101, line 1002, tag 202
```

The application usually wants:

```text
OrderDetail 101
├── lines
│   ├── Line 1001
│   └── Line 1002
└── tags
    ├── Tag 201
    └── Tag 202
```

You do not want four orders, four order lines, or four tags just because there are four SQL rows.

The core question is: **which values determine that this is still the same order, the same line, or the same tag?**

## 2. What Is `<id>` in a resultMap?

For example:

```xml
<id column="order_id" property="id"/>
```

This element both maps the column value into the Java property and marks that value as an identifying component of the result.

In nested result mapping, MyBatis uses identifying values to build an internal recognition key. When processing another row with the same identifier in the matching context, it can reuse the already-constructed object and continue populating child relationships.

Distinguish concepts that include the word "key":

| Concept | Where does it live? | Purpose |
| --- | --- | --- |
| Primary key/unique key | Database schema | Enforces row uniqueness |
| `<id>` in resultMap | Result mapping configuration | Marks identifying components of a result object |
| `keyProperty` of `INSERT` | Generated-key retrieval configuration | Assigns newly generated keys to Java parameters |
| Query cache key | Caching mechanism | Identifies a query request/result per configuration |

Declaring `<id>` does not create a primary key in the database. Nor does it enable second-level cache or configure generated-key retrieval for `INSERT` statements.

## 3. Schema and Data for Observing Merging

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(30) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);

CREATE TABLE order_tag (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    label VARCHAR(50) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);

INSERT INTO purchase_order (id, order_number)
VALUES (101, 'ORD-101');

INSERT INTO purchase_order (id, order_number)
VALUES (102, 'ORD-102');

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (1001, 101, 'BOOK-JAVA', 1);

INSERT INTO order_line (id, order_id, sku, quantity)
VALUES (1002, 101, 'BOOK-JAVA', 1);

INSERT INTO order_tag (id, order_id, label)
VALUES (201, 101, 'PRIORITY');

INSERT INTO order_tag (id, order_id, label)
VALUES (202, 101, 'GIFT');
```

Two order lines have the same SKU and quantity yet different IDs. These can be two independent lines in business terms, and the mapping must preserve both.

Order `102` has no order lines or tags yet. It helps test having a parent object with no child elements.

## 4. JavaBeans Used in the Example

### 4.1. Order Line

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String sku;
    private Integer quantity;

    public OrderLineView() {
    }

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

### 4.2. Tag

```java
package com.example.order;

public class OrderTagView {
    private Long id;
    private String label;

    public OrderTagView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getLabel() {
        return label;
    }

    public void setLabel(String label) {
        this.label = label;
    }
}
```

### 4.3. Root Order

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderDetail {
    private Long id;
    private String orderNumber;
    private List<OrderLineView> lines = new ArrayList<>();
    private List<OrderTagView> tags = new ArrayList<>();

    public OrderDetail() {
    }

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

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }

    public List<OrderTagView> getTags() {
        return tags;
    }

    public void setTags(List<OrderTagView> tags) {
        this.tags = tags;
    }
}
```

Collections can have elements appended during mapping. The example does not use custom `equals` or `hashCode` to decide how JOIN rows are merged.

## 5. SQL and resultMap with Identifiers at Each Level

Mapper:

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderDetail> findAllDetails();
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">
    <resultMap id="orderDetailResult"
               type="com.example.order.OrderDetail"
               autoMapping="false">
        <id column="order_id" property="id"/>
        <result column="order_number" property="orderNumber"/>

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id"
                    autoMapping="false">
            <id column="line_id" property="id"/>
            <result column="line_sku" property="sku"/>
            <result column="line_quantity" property="quantity"/>
        </collection>

        <collection property="tags"
                    ofType="com.example.order.OrderTagView"
                    notNullColumn="tag_id"
                    autoMapping="false">
            <id column="tag_id" property="id"/>
            <result column="tag_label" property="label"/>
        </collection>
    </resultMap>

    <select id="findAllDetails"
            resultMap="orderDetailResult">
        SELECT o.id AS order_id,
               o.order_number AS order_number,
               l.id AS line_id,
               l.sku AS line_sku,
               l.quantity AS line_quantity,
               t.id AS tag_id,
               t.label AS tag_label
        FROM purchase_order o
        LEFT JOIN order_line l ON l.order_id = o.id
        LEFT JOIN order_tag t ON t.order_id = o.id
        ORDER BY o.id, l.id, t.id
    </select>
</mapper>
```

Set of identifiers to read:

| Level | Identifier column | Object |
| --- | --- | --- |
| Root | `order_id` | `OrderDetail` |
| Order line collection | `line_id` | `OrderLineView` |
| Tag collection | `tag_id` | `OrderTagView` |

Distinct column labels keep MyBatis from confusing the order's ID with child IDs. `SELECT *` from multiple tables sharing an `id` column makes this contract harder to control.

## 6. Interpreting the Four-Row Merge Process

For order `101`:

| SQL Row | Order ID | Line ID | Tag ID | Conceptual effect |
| --- | --- | --- | --- | --- |
| 1 | 101 | 1001 | 201 | Create order, add line 1001, add tag 201 |
| 2 | 101 | 1001 | 202 | Recognize order and line 1001 again, add tag 202 |
| 3 | 101 | 1002 | 201 | Add line 1002, recognize tag 201 again |
| 4 | 101 | 1002 | 202 | Recognize already-present objects again |

This is a conceptual model for understanding the output. Internal implementation also considers the resultMap and parent context when constructing recognition keys.

The final result contains one order `101`, two lines, and two tags. The outer list also contains order `102` with two empty collections.

Key point: different SQL rows can still contribute to the same graph. They do not need to match on every column to be recognized again at each level.

## 7. Wrong Identifiers Can Lose Valid Data

Suppose SKU is marked as the line ID:

```xml
<collection property="lines"
            ofType="com.example.order.OrderLineView"
            notNullColumn="line_id">
    <id column="line_sku" property="sku"/>
    <result column="line_id" property="id"/>
    <result column="line_quantity" property="quantity"/>
</collection>
```

Both lines `1001` and `1002` have `line_sku = BOOK-JAVA`. If SKU is used as the sole identifier in this context, they can be treated as the same element even though business rules require two independent lines.

Having `line_id` present as a `<result>` does not automatically make it part of the identifier once the mapping specifies other `<id>` elements.

The fix is to declare the line's actual ID:

```xml
<id column="line_id" property="id"/>
```

Do not pick an identifier merely because a value happens to differ in the current test data. Evaluate uniqueness and stability according to the data contract.

Nor should you use an expression that varies per JOIN row, such as a row number not representing the object, as an ID for merging. If the ID changes on every combination, MyBatis no longer sees the same child object repeating.

## 8. What If `<id>` Is Not Declared?

Omitting `<id>` does not mean MyBatis certainly disables all recognition. In matching nested result mapping paths, it can use the remaining mappings to build a result key.

This leads to two problems:

1. The recognition key may depend on more columns than needed.
2. Adding, removing, or changing a display field can unintentionally alter how results are distinguished.

If a child is only described by SKU and quantity, two distinct lines with the same two values may not be distinguished properly per business needs. If unstable columns enter the recognition key, the same object can be split into multiple objects.

Conversely, a mapping without `<id>` that already includes enough unique columns may still yield the expected output in a specific case. Do not conclude "missing `<id>` always duplicates" or "adding `<id>` automatically fixes every bug".

Declare the minimal set of identifiers sufficient to distinguish objects within the query context.

## 9. Composite Keys Must Be Described Completely

In a multi-tenant system, order IDs may be unique only within a tenant:

```text
Tenant 1, order 101
Tenant 2, order 101
```

If a query returns both tenants while the root resultMap uses only `order_id`, two different objects can be recognized as the same object.

An appropriate declaration for a model with two corresponding properties:

```xml
<id column="tenant_id" property="tenantId"/>
<id column="order_id" property="id"/>
```

Multiple `<id>` elements together form the identifying information; they are not alternative options for each other.

For child objects, MyBatis also incorporates the parent context when recognizing nested results. For example, a line sequence number unique only within each order can be distinguished by parent order and line number. Even so, the mapping must reflect that uniqueness scope; do not infer that every local ID is sufficient for every query.

If the same child type is read in a flat query spanning multiple parents, the identity scope and result contract can differ from when it sits inside one parent's collection.

## 10. SQL `NULL` and Child Presence Conditions

Order `102` has no lines or tags. `LEFT JOIN` produces a row with:

```text
order_id = 102
line_id = NULL
tag_id = NULL
```

The attributes:

```xml
notNullColumn="line_id"
notNullColumn="tag_id"
```

give the mapping a reliable condition so it does not create non-existent child elements.

`<id>` and `notNullColumn` are related but do not replace each other:

- `<id>` describes how to identify a result object.
- `notNullColumn` helps decide whether child data exists to construct an object in a join row.

A business-nullable column like description or notes is unsuitable as a presence signal if the child object can exist while that column is null.

Do not replace a null ID with `0` just to avoid null. Doing so can create a fake identifier and cause a child object to appear unintentionally.

## 11. `<id>` Is Not `DISTINCT` and Does Not Reduce SQL Row Count

With two lines and two tags, all four SQL combinations differ by the `(line_id, tag_id)` pair. Adding `DISTINCT` over the entire projection will not necessarily shrink it to two rows.

MyBatis still must read the necessary rows and build the graph. `<id>` elements do not rewrite the SQL to fetch each parent only once.

Consequently:

- Parent data may still repeat over the wire.
- JOINing multiple collections can still generate very large row counts.
- Database and bandwidth costs do not vanish just because the Java collection is cleanly merged.

If SQL already computed a sum over a multiplied row set, merging objects afterward will not fix that sum automatically. Aggregation correctness must be handled in SQL design.

When only total line counts are needed, an appropriate aggregate projection can be better than loading the entire graph. When multiple collections are large, consider splitting queries or batch-loading children instead of one huge JOIN.

## 12. Do Not Apply Merging Assumptions to Every Flat Query

A common misconception: adding `<id>` to a flat resultMap automatically turns every `selectList` into row deduplication.

Example of a mapping with no nested relationships:

```xml
<resultMap id="flatLineResult"
           type="com.example.order.OrderLineView"
           autoMapping="false">
    <id column="line_id" property="id"/>
    <result column="line_sku" property="sku"/>
    <result column="line_quantity" property="quantity"/>
</resultMap>

<select id="findFlatLines"
        resultMap="flatLineResult">
    SELECT l.id AS line_id,
           l.sku AS line_sku,
           l.quantity AS line_quantity
    FROM order_line l
    JOIN order_tag t ON t.order_id = l.order_id
    WHERE l.order_id = #{orderId}
    ORDER BY l.id, t.id
</select>
```

If you add the method:

```java
List<OrderLineView> findFlatLines(@Param("orderId") Long orderId);
```

then for order `101`, SQL still has four rows due to the two tags. A normal flat mapping must not be treated as a mode that automatically drops rows with the same ID just because `<id>` is present.

If the query's goal is to fetch each order line once, fix the SQL for that goal—for instance, do not JOIN the tag table if unneeded, or use an appropriate existence condition when only checking whether tags exist.

Identity's role in merging nested results is not a promise that MyBatis will automatically deduplicate every return shape.

## 13. Do Not Confuse with `equals`, Set, or Application-Wide Identity Map

MyBatis does not require the JavaBeans in this example to override `equals`/`hashCode` to recognize repeated line `1001` in nested result mapping.

If you change the collection to a `Set`, `Set` still applies its own rules for deciding when two elements are equal. That is a different layer from MyBatis's internal result key.

Do not use a `Set` to mask a wrong `<id>`. A `Set` may also fail to deduplicate by ID if the POJO still uses `Object`'s default definition, or may merge too aggressively if `equals` is written on a non-unique field.

Nor should you infer that every read of the same ID in any query or session returns the exact same Java reference. Object recognition while building a single result graph is not an application-wide identity map guarantee.

In relationships with multiple roles or multiple parents, verify content and relationships per contract. Assert `assertSame` only when reference identity is truly part of your design and needs to be guaranteed.

## 14. Non-ID Fields Must Be Consistent Across Repeated Rows

Suppose `order_id = 101` is the same, yet JOIN rows return two different `order_number` values due to a faulty projection or join condition.

Identity does not turn MyBatis into a reconciliation engine for conflicting data. You should not rely on assumptions about which row wins for business correctness.

For the same object, its direct descriptive columns must be consistent across repeated rows. If you genuinely want multiple versions of an object, explicitly model version identifiers or separate projections.

Similarly, a `TypeHandler` converting an ID in a lossy way can affect result distinction. ID types and conversion rules must preserve the value domain used by the schema.

## 15. Ordering, Pagination, and `resultOrdered`

The sample query includes:

```sql
ORDER BY o.id, l.id, t.id
```

so rows of the same order sit together and elements are read in an intentional order.

The statement attribute `resultOrdered` relates to the assumption that nested result groups are already suitably ordered. If enabled, SQL must guarantee that after moving to a different parent, rows for an earlier parent never reappear.

Do not enable `resultOrdered="true"` when rows of different parents can interleave. An optimization built on a false assumption can prevent results from merging as expected.

Pagination must also consider the unit:

```text
LIMIT on JOIN rows
is not the same as
LIMIT on OrderDetail count
```

An order with many children can occupy multiple page rows or have its collection cut mid-way. If the requirement is a page of orders, select the order set first and load relationships with an appropriate design.

## 16. Testing Both Identity and Element Counts

With the baseline fixture, JUnit assertions can be:

```java
List<OrderDetail> orders = mapper.findAllDetails();

assertEquals(2, orders.size());

OrderDetail first = orders.get(0);
assertEquals(Long.valueOf(101L), first.getId());
assertEquals("ORD-101", first.getOrderNumber());
assertEquals(2, first.getLines().size());
assertEquals(Long.valueOf(1001L), first.getLines().get(0).getId());
assertEquals(Long.valueOf(1002L), first.getLines().get(1).getId());
assertEquals("BOOK-JAVA", first.getLines().get(0).getSku());
assertEquals("BOOK-JAVA", first.getLines().get(1).getSku());

assertEquals(2, first.getTags().size());
assertEquals(Long.valueOf(201L), first.getTags().get(0).getId());
assertEquals(Long.valueOf(202L), first.getTags().get(1).getId());

OrderDetail second = orders.get(1);
assertEquals(Long.valueOf(102L), second.getId());
assertTrue(second.getLines().isEmpty());
assertTrue(second.getTags().isEmpty());
```

This snippet requires a real Mapper, the fixture, JUnit, and a `SqlSession` lifecycle or Spring context. Positional assertions rely on the `ORDER BY` in the sample SQL.

The case with two lines sharing the same SKU is critical. It exposes picking SKU as the identifier, whereas a fixture where all SKUs differ might still pass.

Additional cases worth adding when the model calls for them:

- Colliding IDs across two tenants where key pairs differ.
- Colliding local line numbers across two different parents.
- Two objects with different IDs whose display fields are all identical.
- A parent with no children.
- Multiple child relationships multiplying rows.
- A flat mapping that must preserve or intentionally eliminate duplicate rows per SQL contract.
- Group ordering when using `resultOrdered`.

Mocking a Mapper does not prove MyBatis merged real rows. Only integration tests exercise SQL, JDBC, and the graph-building algorithm from `resultMap`.

## 17. Common Pitfalls

| Symptom | What to check |
| --- | --- |
| Parent appears multiple times in JOIN graph | Parent ID, aliases, nested mapping, and ordering assumptions |
| One of two valid children goes missing | Child ID uses a non-unique field or misses key components |
| Unintended duplicate children | Is the child identifier stable, from the right source, and in the right context? |
| Adding a display field changes object count | Mapping is relying on inferred keys instead of explicit IDs |
| Two tenants merged into one object | Composite key is not completely declared |
| Parent with no children gets a phantom child | `notNullColumn`, null IDs, and replacement values in SQL |
| `<id>` is present yet flat query returns repeated rows | Confusing nested result mapping with SQL DISTINCT |
| Small graph but query is still slow | JOIN row count, projection width, indexes, and execution plan |

When diagnosing, write down the parent ID and each child level's ID across a few representative SQL rows. Compare those values against the elements you want in the graph, rather than changing `equals`, caching, or collection types before understanding the active identifier.

## 18. Practice Exercises

1. Create the schema and fixture with two order lines and two tags as in the example.
2. Observe the four row combinations for order `101` in SQL.
3. Use a resultMap with `<id>` at three levels, verifying one order has two lines and two tags.
4. In a test run, switch the line ID to SKU and explain why valid elements can be lost.
5. Create a composite-key example with colliding IDs between two tenants, declaring all components.
6. Compare against a flat query with `<id>` to see that it does not automatically act as `DISTINCT`.
7. Record SQL row count and final object count, separating graph correctness from read cost.

You have completed this lesson when you can explain which objects MyBatis recognizes at each level, based on which values, and why JOIN row count does not equal the element count of each collection.

## 19. Key Takeaways

- `<id>` supplies crucial identifying information when merging nested results.
- Proper identifiers are needed at the parent and each child level; matching display fields are not data bugs if the objects have different IDs.
- Composite keys must reflect the object's full uniqueness scope.
- Omitting `<id>` does not mean MyBatis always skips merging; it may use other mappings with consequences that must be controlled.
- `<id>` is not SQL `DISTINCT`, does not reduce JOIN row counts, and does not guarantee deduplication in every flat query.
- Result identity differs from `equals`/`hashCode`, Set, generated keys, and query caching.
- Tests should include data with identical display values yet distinct IDs to catch over-merging.
