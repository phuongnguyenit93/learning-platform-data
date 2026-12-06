# Role of id and result in Property Mapping

In MYBATIS, the application writes SQL explicitly and declares how to map query results back to Java objects. Inside a `resultMap`, the two most common elements are `<id>` and `<result>`. Both bind a result column to a property, but `<id>` also declares that the value participates in object identification during mapping.

This lesson belongs to the **resultMap** chapter and focuses on the similarities and differences between the two elements, how to choose identifier properties, and the impact when mapping relationships from join results. This is the foundation for using Mapper, SqlSession, dynamic SQL, and complex read models in Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Use `<id>` and `<result>` to map columns to Java properties.
- Distinguish the identifier of a resultMap from the identifier of the mapped object.
- Explain why `<id>` matters most when combining multiple rows into an object graph.
- Declare multiple `<id>` elements for composite keys.
- Recognize errors caused by choosing a non-unique property or omitting identifier columns from SQL.
- Distinguish `<id>` from key generation, primary key constraints, and Java `equals`/`hashCode`.

## 2. Both id and result map properties

A simple example:

```xml
<resultMap id="accountMap"
           type="com.example.account.AccountView"
           autoMapping="false">
    <id property="id" column="account_id" />
    <result property="email" column="account_email" />
    <result property="displayName" column="account_display_name" />
</resultMap>
```

Meaning of each pair:

```text
account_id           → AccountView.id
account_email        → AccountView.email
account_display_name → AccountView.displayName
```

In terms of assigning values, `<id>` is still a column–property mapping declaration. It does not stand outside object creation and population.

The difference lies in its additional role:

| Element | Basic role | Additional role |
| --- | --- | --- |
| `<result>` | Assigns column data to a property | Describes a regular property |
| `<id>` | Assigns column data to a property | Marks an object-identifying component for the mapping process |

There is no rule that `<id>` only maps numbers and `<result>` only maps strings. An identifier property may be numeric, string, or another suitable type; the data still requires a compatible TypeHandler and Java type.

## 3. Four different meanings of the word id

In a Mapper, the word `id` can appear in several places:

```xml
<resultMap id="accountMap" type="com.example.account.AccountView">
    <id property="id" column="account_id" />
</resultMap>

<select id="findById" resultMap="accountMap">
    SELECT id AS account_id
    FROM user_account
    WHERE id = #{id}
</select>
```

Distinguish them:

| Location | Meaning |
| --- | --- |
| `resultMap id="accountMap"` | Name of the mapping configuration for statements to reference |
| `select id="findById"` | Statement name within the Mapper namespace |
| `<id ... />` element | Declares a property participating in object identification |
| `property="id"` | Java property name receiving the data |
| `column="account_id"` | Column name/label read from the SQL result |
| `#{id}` | Input parameter used in the query condition |

The names can differ and still be valid. For example:

```xml
<id property="accountId" column="account_key" />
```

can map an identifier property cleanly as long as the Java class has the target property and SQL returns the `account_key` label.

A column named `id` does not replace designing object identity in an explicit resultMap. Always read the actual declaration rather than relying solely on common column names.

## 4. Where does object identity matter most?

### 4.1. A simple flat query

Suppose each row is an independent account. If you use:

```xml
<result property="id" column="account_id" />
```

instead of:

```xml
<id property="id" column="account_id" />
```

the `id` property can still receive the right value in a flat query. Do not explain it as MyBatis being completely unable to read primary keys without `<id>`.

However, `<id>` clearly communicates the property's role and becomes crucial when MyBatis needs to recognize multiple occurrences of the same object in a complex result.

### 4.2. One object appearing across multiple join rows

One order has two detail lines. A SQL join returns:

```text
order_id  order_number  line_id  line_product_name
100       ORD-100       501      Keyboard
100       ORD-100       502      Mouse
```

Desired Java target:

```text
One OrderDetails id=100
    lines:
        OrderLineView id=501
        OrderLineView id=502
```

MyBatis needs to know that both SQL rows describe order `100`, while `501` and `502` are two distinct detail lines.

`<id>` elements announce the values used to identify objects during result assembly. When mapping nested relationships, MyBatis uses identity information to build internal keys for recognizing and combining objects within the mapping context.

This is a matter of building an object graph from a ResultSet. Do not confuse this internal key with the query cache key at the SqlSession level or second-level cache.

### 4.3. Having a fallback does not mean omitting identity

When there is no explicit `<id>` declaration, MyBatis may have to use information from other mappings to construct internal identification. That does not mean every result will immediately break, but the identity contract is less explicit and processing may have to rely on more values than necessary.

Declaring stable, appropriate identifier fields helps both human readers and MyBatis understand the object structure. It is not a performance switch that replaces proper SQL design, but it can make complex result mapping more efficient and predictable.

## 5. Complete example with a detail-line collection

### 5.1. Schema and data

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);
```

```sql
INSERT INTO purchase_order (id, order_number, status)
VALUES (100, 'ORD-100', 'PAID');

INSERT INTO purchase_order (id, order_number, status)
VALUES (101, 'ORD-101', 'DRAFT');

INSERT INTO order_line (id, order_id, product_name, quantity)
VALUES (501, 100, 'Bàn phím', 2);

INSERT INTO order_line (id, order_id, product_name, quantity)
VALUES (502, 100, 'Chuột', 1);
```

### 5.2. Java objects

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private String productName;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getProductName() {
        return productName;
    }

    public void setProductName(String productName) {
        this.productName = productName;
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

import java.util.ArrayList;
import java.util.List;

public class OrderDetails {
    private Long id;
    private String orderNumber;
    private String status;
    private List<OrderLineView> lines = new ArrayList<>();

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
}
```

### 5.3. Mapper interface

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderDetails> findAll();
}
```

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderDetailsMap"
               type="com.example.order.OrderDetails"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />

        <collection property="lines"
                    ofType="com.example.order.OrderLineView"
                    notNullColumn="line_id">
            <id property="id" column="line_id" />
            <result property="productName" column="line_product_name" />
            <result property="quantity" column="line_quantity" />
        </collection>
    </resultMap>

    <select id="findAll" resultMap="orderDetailsMap">
        SELECT
            po.id AS order_id,
            po.order_number AS order_number,
            po.status AS order_status,
            ol.id AS line_id,
            ol.product_name AS line_product_name,
            ol.quantity AS line_quantity
        FROM purchase_order po
        LEFT JOIN order_line ol
            ON ol.order_id = po.id
        ORDER BY
            po.id,
            ol.id
    </select>

</mapper>
```

There are two identity scopes:

```text
OrderDetails:
    <id column="order_id"> → identifies the order

OrderLineView in lines:
    <id column="line_id">  → identifies each detail line
```

The properties `orderNumber`, `status`, `productName`, and `quantity` are descriptive data in this model, so they use `<result>`.

### 5.5. Expected result

SQL returns three rows: two rows for order `100`, and one row with `NULL` detail columns for order `101`.

The returned objects consist of:

```text
List<OrderDetails>
    OrderDetails(id=100, orderNumber=ORD-100, status=PAID)
        lines:
            OrderLineView(id=501, productName=Bàn phím, quantity=2)
            OrderLineView(id=502, productName=Chuột, quantity=1)

    OrderDetails(id=101, orderNumber=ORD-101, status=DRAFT)
        lines: []
```

`notNullColumn="line_id"` expresses that a detail line is only present when there is a detail identifier value. This prevents creating a bogus element from a `LEFT JOIN` row with no details.

The aliases `order_id` and `line_id` must be unique. Declaring `<id>` does not automatically disambiguate a ResultSet that has two labels both named `id`.

## 6. Choosing the wrong id can lose distinctiveness

### 6.1. Using status as the order identifier

```xml
<id property="status" column="order_status" />
<result property="id" column="order_id" />
```

If multiple orders share status `PAID`, the property marked as identifier is insufficient to distinguish them in a nested result mapping. Rows may be recognized as the same object under the generated mapping key, leading to incorrect data merging.

`status` does not become a good identifier simply because it is never `null`.

### 6.2. Using product name as the detail-line identifier

```xml
<id property="productName" column="line_product_name" />
```

One order can have two different lines for the same product, such as different batches or sale conditions. If the name is not unique in the model, marking it as an identifier can erase the distinction between the two lines.

Use the line's stable key, or all components of its composite key according to the data design.

### 6.3. Marking every field as id

```xml
<id property="id" column="order_id" />
<id property="status" column="order_status" />
<id property="orderNumber" column="order_number" />
```

This may still distinguish data in some queries, but it declares the wrong semantics if `order_id` alone is the identifier. It makes internal identification depend unnecessarily on descriptive values.

Only choose the properties genuinely needed for object identity. Just because a property carries useful data does not mean it belongs in the key.

## 7. Composite keys use multiple id elements

Suppose an account table in a multi-tenant environment has primary key:

```text
(tenant_id, account_id)
```

`account_id = 10` can exist across multiple tenants. The resultMap should reflect this completely:

```xml
<resultMap id="tenantAccountMap"
           type="com.example.account.TenantAccountView"
           autoMapping="false">
    <id property="tenantId" column="tenant_id" />
    <id property="accountId" column="account_id" />
    <result property="email" column="email" />
    <result property="displayName" column="display_name" />
</resultMap>
```

This example assumes the Java class has the corresponding properties and the SQL selects all required columns.

The identifier needs to distinguish:

```text
(tenant=1, account=10)
(tenant=2, account=10)
```

If only `accountId` is marked, the two objects lack the full identifying components required by the data model. Do not pick only part of the key just because current test data happens to have a single tenant.

With nested collections, MyBatis also factors in the parent object context when combining results. Even so, a resultMap should declare the appropriate identifier for the object it describes, especially when reused across different queries or locations.

## 8. Mapping attributes on id and result

Both can declare mapping metadata, such as:

```xml
<id property="id"
    column="order_id"
    javaType="java.lang.Long" />

<result property="status"
        column="order_status"
        javaType="java.lang.String" />
```

Common attributes:

| Attribute | Role |
| --- | --- |
| `property` | Target Java property receiving the value |
| `column` | Column name/label in the result |
| `javaType` | Target Java type when explicit specification is needed |
| `jdbcType` | JDBC type metadata when needed by the mapping |
| `typeHandler` | Specific converter if required by the data type |

There is no need to add every attribute to every declaration. For well-typed JavaBeans and standard JDBC types, MyBatis usually has enough information to choose how to read the column. Only add extra attributes when they clarify the contract or satisfy a specific type requirement.

For instance, a large numeric identifier column should map to a Java type with an adequate value range. The `<id>` tag does not protect an `Integer` property from receiving values beyond its range.

## 9. What does id NOT do?

### 9.1. Does not create a primary key constraint in the database

```xml
<id property="id" column="order_id" />
```

does not execute DDL, does not add `PRIMARY KEY`, does not create indexes, and does not enforce uniqueness at the schema level. Those belong to database design and migrations.

A resultMap can declare an identifier that contradicts the actual data; MyBatis will not alter the schema to make it true.

### 9.2. Does not generate keys on INSERT

The `<id>` element belongs to read-result mapping. If you need generated keys after a write operation, settings such as `useGeneratedKeys`, `keyProperty`, `keyColumn`, or `<selectKey>` address that problem.

Do not add `<id>` to a resultMap and expect an object passed to `INSERT` to automatically receive a generated key if the write statement is not configured appropriately.

### 9.3. Does not automatically add a WHERE clause

Marking an id property does not make MyBatis automatically generate:

```sql
WHERE id = ?
```

SQL is still provided by the Mapper author. `resultMap` describes how to read results, not how to filter the query.

### 9.4. Does not override equals and hashCode

MyBatis uses mapping metadata to process results via internal mechanisms. That does not add `equals`/`hashCode` to the Java class.

A `Set<OrderDetails>` uses Java object equality rules and does not automatically know that `<id property="id">` in XML represents an `equals` contract. If the application needs to compare objects by identity, that design must be expressed appropriately in the Java model.

### 9.5. Is not DISTINCT for every query

Do not assume that having `<id>` causes duplicate rows with the same id to be dropped automatically in every result shape. Combining objects by identifier is specifically evident in nested relationship mapping; a flat query and an object graph have different handling mechanisms.

If SQL needs to eliminate duplicate rows or aggregate data, design the query and result shape for that purpose. `<id>` does not replace `DISTINCT`, `GROUP BY`, or join conditions.

## 10. The identifier column must actually be present in the result

If a resultMap declares:

```xml
<id property="id" column="order_id" />
```

but the SQL only selects:

```sql
SELECT
    po.order_number AS order_number,
    po.status AS order_status
FROM purchase_order po;
```

then the identity mapping contract is missing input data. A properly named declaration in XML does not make the column appear in the ResultSet.

For a flat DTO, the error may surface as `id = null`. For nested mapping, missing identity information can also affect how the object graph is assembled. Check the id values, parent object count, and expected child element count.

Practical rules:

- SQL returns all declared identifier components.
- SQL aliases match the resultMap `column` attributes.
- Identifier columns for different roles have distinct labels.
- Do not turn `NULL` on the absent side of a relationship into a fake value like `0` if that distorts the meaning of an absent object.
- Use stable identifiers matching the object's uniqueness in the model.

## 11. Verifying with data that exposes identity bugs

The following checks are intended for a practice application, assuming the schema, data, and Mapper are configured, along with assert functions from a test framework.

```java
List<OrderDetails> orders = mapper.findAll();

assertEquals(2, orders.size());

OrderDetails first = orders.get(0);
assertEquals(Long.valueOf(100L), first.getId());
assertEquals("ORD-100", first.getOrderNumber());
assertEquals("PAID", first.getStatus());
assertEquals(2, first.getLines().size());

assertEquals(Long.valueOf(501L), first.getLines().get(0).getId());
assertEquals("Bàn phím", first.getLines().get(0).getProductName());
assertEquals(Integer.valueOf(2), first.getLines().get(0).getQuantity());

assertEquals(Long.valueOf(502L), first.getLines().get(1).getId());
assertEquals("Chuột", first.getLines().get(1).getProductName());
assertEquals(Integer.valueOf(1), first.getLines().get(1).getQuantity());

OrderDetails second = orders.get(1);
assertEquals(Long.valueOf(101L), second.getId());
assertNotNull(second.getLines());
assertTrue(second.getLines().isEmpty());
```

The order in the example is guaranteed by SQL `ORDER BY`. If a query does not guarantee ordering, tests should look up objects by id or check sets of data rather than relying on index position.

To catch subtler bugs, include data cases matching real contracts:

| Data case | Bug it can expose |
| --- | --- |
| Two orders with the same status | Using status as parent identifier |
| Two detail lines with the same product name but different ids | Using name instead of line identifier |
| Two tenants sharing the same account_id | Omitting part of a composite key |
| Order without detail lines | Creating a bogus child element from LEFT JOIN |
| Different id values between parent and child columns | Reading the wrong column label |

A test case with only one order and one detail line is unlikely to expose object-identification issues.

## 12. An effective way to read a resultMap

When reading a resultMap, follow this order:

1. `type` tells you which object is created.
2. `<id>` elements tell you which values identify that object.
3. `<result>` elements tell you where descriptive data is populated.
4. `association` and `collection` tell you how related objects are constructed.
5. SQL tells you where those labels and values actually come from.

If you cannot explain why a property is placed in `<id>`, review the object's uniqueness, stability, and usage scope. Do not choose based merely on field names or column order.

For statistical types without a direct physical key, determine which tuple of values represents one business result. Do not invent a meaningless identifier just to make every resultMap look like a table with an `id` column.

## 13. Practice exercises

### Exercise 1: classifying properties

Given `ProductView` with `id`, `sku`, `name`, `price`, `status`, where `id` is the primary key and `sku` has a unique constraint. Choose a declaration for `<id>` and the remaining `<result>` elements, and explain why it is unnecessary to mark every property as an identifier.

### Exercise 2: fixing a wrong identifier

A detail-line collection currently uses:

```xml
<collection property="lines" ofType="com.example.order.OrderLineView">
    <id property="productName" column="line_product_name" />
    <result property="id" column="line_id" />
    <result property="quantity" column="line_quantity" />
</collection>
```

The model allows two lines with the same product name but different ids. Fix the configuration and choose test data capable of exposing the bug before the fix.

### Exercise 3: composite key

Given an object identified by `(tenantId, accountId)`. Write the resultMap and `SELECT` list with corresponding aliases. Point out a data case demonstrating why `accountId` alone is insufficient.

### Exercise 4: explaining limitations

Given the declaration:

```xml
<id property="id" column="order_id" />
```

explain why it does not automatically:

1. Generate an id on insert.
2. Create a primary key in the schema.
3. Add a `WHERE` clause.
4. Override `equals`/`hashCode` of the Java class.
5. Deduplicate all rows in an arbitrary SQL query.

## 14. Takeaways

`<result>` maps data to a property; `<id>` does that and also marks an object-identifying component during mapping. This distinction becomes especially important when multiple join rows must be combined into parent objects and child collections.

Choose the right set of identifier properties, return all corresponding columns, and keep aliases consistent. Verify object counts, child element counts, and individual object data to confirm the configuration accurately represents the model.
