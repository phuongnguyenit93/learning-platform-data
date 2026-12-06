# Multi-Table JOINs and Mapping Results to Object Graphs

In MYBATIS, the application takes full control of writing SQL and configuring how parameters and results are mapped to Java. A multi-table join query returns a flat table of data, whereas the Java side may need a graph consisting of a parent object, related objects, and child collections. The role of `resultMap` is to clearly describe how to transform SQL rows into that structure.

This lesson belongs to the **Data Relationships** chapter and focuses on designing joins, column labels, and consistent nested mappings. This knowledge connects directly to Mappers, `SqlSession`, testing, transactions, and query optimization in Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Sketch the object graph to be returned before writing SQL.
- Use appropriate `JOIN`s to fetch data for each relationship branch.
- Distinguish SQL row counts from parent object and child element counts.
- Combine `association`, `collection`, `<id>`, and `columnPrefix`.
- Preserve parent objects when an optional relationship has no data.
- Recognize bugs from filtering child rows, paginating joined rows, and row multiplication caused by multiple collections.

## 2. Starting from the Graph Needed by the Reader

Suppose an order details screen requires:

```text
OrderDetails
    id
    orderNumber
    customer: CustomerView
        id
        fullName
    lines: List<OrderLineView>
        id
        quantity
        product: ProductView
            id
            sku
            name
```

There are three relationships:

| From object | Property | Objects in property | Configuration |
| --- | --- | --- | --- |
| Order | `customer` | At most one | `association` |
| Order | `lines` | Many | `collection` |
| Order line | `product` | One in valid example data | `association` |

This is a read model for one use case. There is no need to turn it into an entire data model with bidirectional relationships everywhere, such as the customer also holding a list of all orders pointing back to the customer.

Fetch only the branches the reader uses. Just because a graph can be expressed in Java does not mean every query should load that entire graph.

## 3. Schema and Illustrative Data

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    customer_id BIGINT,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(id),
    FOREIGN KEY (product_id) REFERENCES product(id)
);
```

Data:

```sql
INSERT INTO customer (id, full_name)
VALUES (20, 'Nguyễn An');

INSERT INTO product (id, sku, product_name)
VALUES (31, 'KB-001', 'Bàn phím');

INSERT INTO product (id, sku, product_name)
VALUES (32, 'MS-001', 'Chuột');

INSERT INTO purchase_order (id, order_number, customer_id)
VALUES (100, 'ORD-100', 20);

INSERT INTO purchase_order (id, order_number, customer_id)
VALUES (101, 'ORD-101', NULL);

INSERT INTO order_line (id, order_id, product_id, quantity)
VALUES (501, 100, 31, 2);

INSERT INTO order_line (id, order_id, product_id, quantity)
VALUES (502, 100, 32, 1);
```

The example allows an order to have no customer yet or no order lines yet. This is a modeling assumption to illustrate optional relationships; a real application must choose constraints according to business rules.

Parent, customer, line, and product IDs are chosen to be distinct so tests can detect reading the wrong column.

## 4. Designing SQL Before Configuring Mappings

### 4.1. Choosing Join Types Based on Data to Preserve

Start from `purchase_order` because it is the parent object set to return. Use `LEFT JOIN` for branches that must not drop an order when a relationship is absent:

```sql
SELECT
    o.id AS order_id,
    o.order_number AS order_number,
    c.id AS customer_id,
    c.full_name AS customer_full_name,
    ol.id AS line_id,
    ol.quantity AS line_quantity,
    p.id AS line_product_id,
    p.sku AS line_product_sku,
    p.product_name AS line_product_name
FROM purchase_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
LEFT JOIN order_line ol
    ON ol.order_id = o.id
LEFT JOIN product p
    ON p.id = ol.product_id
ORDER BY
    o.id,
    ol.id;
```

Even though `order_line.product_id` is required in the schema, the `order_line` branch may still be absent when an order has no lines yet. If you change the final join to `INNER JOIN product` without considering the whole join chain, orders with no lines can be eliminated from the result.

Read joins according to the graph being fetched, not merely by whether a foreign key in a child table is `NOT NULL`.

### 4.2. Each Role Has Its Own Label Namespace

The alias list reflects the target structure:

```text
order_...        → order
customer_...     → customer of the order
line_...         → order line
line_product_... → product of the order line
```

Do not use `SELECT *` or select multiple columns all named `id` and expect MyBatis to infer their sources automatically. Table aliases like `o`, `ol`, and `p` help SQL disambiguate source columns; column aliases publish names in the ResultSet.

### 4.3. Observing the Actual Rows Returned

The sample data produces:

```text
order_id  customer_id  line_id  line_product_id
100       20           501      31
100       20           502      32
101       NULL         NULL     NULL
```

Three SQL rows must be assembled into two orders. Customer `20` appears twice because order `100` has two lines, not because the application wants two customer records in the order.

## 5. Java Objects

### 5.1. CustomerView

```java
package com.example.order;

public class CustomerView {
    private Long id;
    private String fullName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
```

### 5.2. ProductView

```java
package com.example.order;

public class ProductView {
    private Long id;
    private String sku;
    private String name;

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

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### 5.3. OrderLineView

```java
package com.example.order;

public class OrderLineView {
    private Long id;
    private Integer quantity;
    private ProductView product;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public ProductView getProduct() {
        return product;
    }

    public void setProduct(ProductView product) {
        this.product = product;
    }
}
```

### 5.4. OrderDetails

```java
package com.example.order;

import java.util.ArrayList;
import java.util.List;

public class OrderDetails {
    private Long id;
    private String orderNumber;
    private CustomerView customer;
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

    public CustomerView getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerView customer) {
        this.customer = customer;
    }

    public List<OrderLineView> getLines() {
        return lines;
    }

    public void setLines(List<OrderLineView> lines) {
        this.lines = lines;
    }
}
```

The classes have writable properties. `Long` and `Integer` can represent missing values when needed; the collection is initialized as empty so the caller contract is clear.

## 6. Mapper and Multi-Level resultMaps

### 6.1. Interface

```java
package com.example.order;

import java.util.List;

public interface OrderMapper {
    List<OrderDetails> findAllDetails();
}
```

### 6.2. Complete XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="customerMap"
               type="com.example.order.CustomerView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="fullName" column="full_name" />
    </resultMap>

    <resultMap id="productMap"
               type="com.example.order.ProductView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="sku" column="sku" />
        <result property="name" column="name" />
    </resultMap>

    <resultMap id="orderLineMap"
               type="com.example.order.OrderLineView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="quantity" column="quantity" />

        <association property="product"
                     resultMap="productMap"
                     columnPrefix="product_"
                     notNullColumn="id" />
    </resultMap>

    <resultMap id="orderDetailsMap"
               type="com.example.order.OrderDetails"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />

        <association property="customer"
                     resultMap="customerMap"
                     columnPrefix="customer_"
                     notNullColumn="id" />

        <collection property="lines"
                    resultMap="orderLineMap"
                    columnPrefix="line_"
                    notNullColumn="id" />
    </resultMap>

    <select id="findAllDetails" resultMap="orderDetailsMap">
        SELECT
            o.id AS order_id,
            o.order_number AS order_number,
            c.id AS customer_id,
            c.full_name AS customer_full_name,
            ol.id AS line_id,
            ol.quantity AS line_quantity,
            p.id AS line_product_id,
            p.sku AS line_product_sku,
            p.product_name AS line_product_name
        FROM purchase_order o
        LEFT JOIN customer c
            ON c.id = o.customer_id
        LEFT JOIN order_line ol
            ON ol.order_id = o.id
        LEFT JOIN product p
            ON p.id = ol.product_id
        ORDER BY
            o.id,
            ol.id
    </select>

</mapper>
```

## 7. Tracing Assembly from ResultSet to Graph

### 7.1. Identifying the Order

The outer map reads `order_id` and uses it as the order identifier. Two rows with `order_id = 100` both contribute to the same `OrderDetails` in this nested mapping.

`orderNumber` is a descriptive property read from `order_number`.

### 7.2. Attaching the Customer

The `customer` association uses a child map with prefix `customer_`:

```text
customerMap.id        → customer_id
customerMap.full_name → customer_full_name
```

In this example, `full_name` is the relative column name in the child map, while the Java property is `fullName`.

`notNullColumn="id"` is applied in the prefix context to check for the presence of `customer_id`. An order without a customer keeps `customer = null`.

### 7.3. Grouping the Order Line Collection

The `lines` collection uses prefix `line_`, so the line map reads:

```text
id       → line_id
quantity → line_quantity
```

The two IDs `501` and `502` produce two distinct elements in order `100`'s collection. If the same line appears again due to another join, the identifier information lets MyBatis recognize it in the parent context.

Do not use SKU or quantity as the line identifier if the model allows multiple lines with those same values.

### 7.4. Attaching the Product to Each Line

The line map has a `product` association with prefix `product_`. Because the line map itself is under the `line_` prefix, the full column names for the product are:

```text
line_ + product_ + id   → line_product_id
line_ + product_ + sku  → line_product_sku
line_ + product_ + name → line_product_name
```

This is why designing aliases along the graph path is so helpful. Prefixes do not rewrite SQL automatically; the `SELECT` statement must return the exact full labels.

### 7.5. The Final Graph

```text
List<OrderDetails>
    OrderDetails(id=100, orderNumber=ORD-100)
        customer = CustomerView(id=20, fullName=Nguyễn An)
        lines:
            OrderLineView(id=501, quantity=2)
                product = ProductView(id=31, sku=KB-001, name=Bàn phím)
            OrderLineView(id=502, quantity=1)
                product = ProductView(id=32, sku=MS-001, name=Chuột)

    OrderDetails(id=101, orderNumber=ORD-101)
        customer = null
        lines = []
```

It is not required that occurrences of the same identifier across different positions or different queries always be the exact same Java reference. The primary contract to verify is accurate identifiers, data, and structure; `resultMap` does not promise a global application-wide identity map.

## 8. Filter Conditions Can Alter the Returned Graph

### 8.1. Filtering a Child in WHERE Can Eliminate Parents

The query:

```sql
LEFT JOIN customer c
    ON c.id = o.customer_id
WHERE c.full_name = ?
```

no longer keeps all orders: rows without a customer or not matching the name are filtered out by the `WHERE` clause.

If the business requirement genuinely only wants orders for that customer, this may be the intended behavior. If you want to keep all orders while only attaching customers who meet a condition, the condition may need to belong in the `ON` clause. Choose based on intended semantics, not merely whether the query runs.

### 8.2. Filtering Child Lines Can Make Collections Incomplete

Suppose you need "orders containing product KB-001, along with all lines of those orders". If you place the condition:

```sql
WHERE p.sku = #{sku}
```

on the join branch used to build `lines`, only lines with a matching SKU are returned. After mapping, the collection will lose other products belonging to the same order.

One approach is to separate the parent-selection condition from the child data being loaded, for example using `EXISTS`:

```sql
WHERE EXISTS (
    SELECT 1
    FROM order_line filter_line
    JOIN product filter_product
        ON filter_product.id = filter_line.product_id
    WHERE filter_line.order_id = o.id
      AND filter_product.sku = #{sku}
)
```

This snippet is an additional condition for a method taking the corresponding `sku` parameter. The main joins continue to serve loading all order lines.

Distinguish between two contracts:

```text
"Matching orders, containing all lines"
"Matching orders, containing only matching lines"
```

Both can be valid, but method names, DTOs, and tests must publish the exact contract.

## 9. Row Multiplication When Joining Multiple Collections

An order has 10 lines and 4 payments. Joining both independent collections into the same ResultSet can produce 40 rows for a single order.

Correct `<id>` declarations ensure the final graph only contains 10 lines and 4 payments, but they do not eliminate the cost of generating, transferring, and reading 40 SQL rows.

Things to evaluate:

- Average and maximum number of children per parent.
- Row width after repeating parent columns and branches.
- Whether a single use case truly needs every collection at once.
- Whether child data should be fetched by parent key sets in separate queries and merged.

Do not replace measurement with a blanket rule that "one SQL statement is always better than multiple statements". Both a huge join and an N+1 design can be unsuitable.

If choosing multiple statements, manage transactions and isolation levels according to data consistency requirements. `SqlSession` does not automatically turn every sequence of queries into the same data snapshot regardless of database and transaction configuration.

## 10. Paginating by Parent Object

A page of 20 orders is different from 20 rows of an order–order-line join.

If you slice join rows directly:

- You may receive fewer orders than requested.
- An order at a page boundary may return only a subset of its lines.
- ResultMap cannot recover lines that were already cut off by SQL.

A common design approach:

1. Select the parent IDs for the page using stable conditions and ordering.
2. Fetch the complete graph for that ID set, using an appropriate query structure or additional queries.
3. Preserve parent ordering matching the page contract.
4. Compute total parent count under the same conditions, avoiding accidentally counting join rows.

An `IN` query over an ID list does not automatically guarantee the same order as the input list. You need a sorting strategy or reassembly in the declared order.

Specific SQL techniques depend on the dialect. The principle is to paginate parent objects at the right layer, rather than inferring it from the `List<OrderDetails>` return type.

## 11. Common Pitfalls in Multi-Table Joins

| Pitfall | Visible consequence |
| --- | --- |
| Selecting multiple columns with the same `id` label | Parent and child may receive each other's identifiers |
| Missing an appropriate identifier in a collection | Elements may be wrongly merged or duplicated against contract |
| Using non-unique descriptive names/codes as IDs | Distinct objects lose their distinction |
| SQL and resultMap prefixes do not match | Child objects miss fields or fail to construct properly |
| Using INNER JOIN on a branch where parents without children must be kept | Parent objects disappear from the result |
| Filtering child rows in WHERE while expecting the full collection | Collection contains only the filtered rows |
| Replacing NULL child ID with a fake value | Phantom child objects that do not actually exist are created |
| Applying LIMIT to join rows and treating it as a full parent page | Missing parents or incomplete child elements |

Do not start fixing issues by adding `DISTINCT` everywhere. `DISTINCT` removes duplicate rows according to the projection; it does not declare how to build the graph and does not fix colliding column labels.

Similarly, changing `List` to `Set` does not replace nested result mapping identifiers and does not automatically verify business counts.

## 12. Verifying the Graph Through the Mapper

The snippets below serve as practical guidance, assuming schema, data, and test framework are prepared.

```java
List<OrderDetails> orders = mapper.findAllDetails();

assertEquals(2, orders.size());

OrderDetails first = orders.get(0);
assertEquals(Long.valueOf(100L), first.getId());
assertEquals("ORD-100", first.getOrderNumber());

assertNotNull(first.getCustomer());
assertEquals(Long.valueOf(20L), first.getCustomer().getId());
assertEquals("Nguyễn An", first.getCustomer().getFullName());

assertEquals(2, first.getLines().size());

OrderLineView firstLine = first.getLines().get(0);
assertEquals(Long.valueOf(501L), firstLine.getId());
assertEquals(Integer.valueOf(2), firstLine.getQuantity());
assertNotNull(firstLine.getProduct());
assertEquals(Long.valueOf(31L), firstLine.getProduct().getId());
assertEquals("KB-001", firstLine.getProduct().getSku());
assertEquals("Bàn phím", firstLine.getProduct().getName());

OrderLineView secondLine = first.getLines().get(1);
assertEquals(Long.valueOf(502L), secondLine.getId());
assertEquals(Long.valueOf(32L), secondLine.getProduct().getId());
assertEquals("Chuột", secondLine.getProduct().getName());

OrderDetails second = orders.get(1);
assertEquals(Long.valueOf(101L), second.getId());
assertNull(second.getCustomer());
assertNotNull(second.getLines());
assertTrue(second.getLines().isEmpty());
```

The example relies on the declared `ORDER BY`. If ordering is not required, tests should look up by ID or compare sets appropriately.

A solid test suite should include:

- A parent with multiple children to verify row grouping.
- A parent with no children to verify empty collections and `null` associations.
- Distinct IDs across every level to detect reading the wrong column.
- Two lines with identical descriptive attributes but different IDs to verify identification.
- Child filter conditions with explicit expectations for full vs. filtered collections.
- If paginated, a parent sitting on a page boundary with multiple child lines.

Do not merely assert that the result is non-`null`. A graph with all nodes present but mismatched data still violates the contract.

## 13. Reading and Diagnosing Across Three Layers

When results are wrong, separate three questions:

### SQL Layer

What rows does the database actually return? Are joins using the right keys, types, and conditions? Are rows being dropped or multiplied unexpectedly?

### Labels and Identity Layer

Does every column have a unique alias? Do full prefixes match? Are `<id>` elements at each level sufficient to distinguish objects and stable across rows?

### Java Shape Layer

Is the property a single object or a collection? Is the element type right? Are optional relationships represented as `null` or empty per contract? Does every descriptive field hold the expected value?

This separation prevents fixing a SQL bug by changing resultMap or masking an identity bug with deduplication in the caller layer.

You may choose to return flat DTOs and assemble the graph manually in Java if that is an intentional design. When doing so, the assembly step must still solve the same problems of identity, parent–child scope, and missing data. Avoid letting MyBatis assemble part of the graph and the service layer reassemble it by a different rule without clear responsibility boundaries.

## 14. Practice Exercises

### Exercise 1: Systematic Alias Naming

Sketch the graph `DepartmentView → employees → EmployeeProfile`. Build a table for each source column, result label, and Java property before writing the resultMap. Choose prefixes that clearly reflect the path across levels.

### Exercise 2: Checking Join Types

With the order example, analyze what happens to order `101` if you:

1. Change the order line join to `INNER JOIN`.
2. Keep the line join as `LEFT JOIN` but change the product join to `INNER JOIN`.
3. Keep all optional branches as `LEFT JOIN`.

Choose the option matching the contract that must preserve orders without lines.

### Exercise 3: Filtering Parents While Keeping All Children

Write a query fetching orders containing product `KB-001` while still returning all lines of those orders. Use data that includes an additional `MS-001` line to confirm the collection is not unintentionally truncated.

### Exercise 4: Multiple Collections and Pagination

An order has 5 lines, 3 tags, and 2 payments. Estimate the number of rows when joining three independent collections, then propose an appropriate data-fetching approach if a screen only needs one page of 20 orders.

## 15. Key Takeaways

JOINs return flat rows; `resultMap` describes how to assemble them into an object graph. Design the graph for the reading purpose, write role-based aliases, declare identifiers at each level, and preserve the semantics of optional relationships.

A correct mapping configuration still needs SQL that is right on filtering, row counts, and pagination. Check both the source data and the counts, identifiers, and attributes of nodes in the graph to verify the final result.
