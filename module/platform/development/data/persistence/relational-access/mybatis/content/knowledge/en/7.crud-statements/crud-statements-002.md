# Choosing resultType or resultMap Based on Result Shape

## 1. Starting from the Result the Caller Needs

In the **MYBATIS** module, developers explicitly write SQL and use MyBatis to map parameters and results back to Java. After writing a SELECT query, you must determine what shape the returned data takes: a count, a flat DTO, a per-row Map, or an object containing multiple child elements.

This lesson belongs to the **CRUD Statements** chapter and focuses on choosing between:

- `resultType`: declares the Java type of a single result element so MyBatis performs appropriate mapping, typically based on column/property names or type conversion mechanisms.
- `resultMap`: references an explicitly declared mapping configuration that can describe column names, properties, constructors, associated objects, and collections.

Do not choose solely by column count. A query with many columns that is flat and has clear aliases can use `resultType`. A query with only a few columns that needs a specific constructor or custom type conversion may need `resultMap`.

After this lesson, you should look at three factors together: **the rows/columns SQL returns, the desired Java structure, and the conversion rules between them**.

## 2. resultType and resultMap Operate at Two Levels

```mermaid
flowchart TD
    A[SQL returns rows and column labels] --> B{Result contract}
    B --> C[Single value or suitable flat model]
    B --> D[Mapping requires explicit rules]
    C --> E[resultType]
    D --> F[resultMap]
    E --> G[Java value or object]
    F --> G
```

### resultType

```xml
<select id="countOrders" resultType="long">
    SELECT COUNT(*) FROM orders
</select>
```

The value `long` here is a MyBatis type alias for the corresponding type. MyBatis still performs JDBC-to-Java data conversion; using `resultType` does not mean skipping the mapping stage.

### resultMap

```xml
<resultMap id="orderSummaryMap" type="example.mybatis.OrderSummary">
    <id property="id" column="order_id"/>
    <result property="customerName" column="customer_name"/>
    <result property="totalAmount" column="total_amount"/>
</resultMap>
```

A statement references it by name:

```xml
<select id="findSummaryById" resultMap="orderSummaryMap">
    SELECT ...
</select>
```

`resultType` takes a type name or alias. `resultMap` takes the ID of a result map, which can be a fully qualified name including the namespace when referencing across namespaces as appropriate. Do not enter a class name in `resultMap` just because that class is the return type.

On a standard SELECT statement, choose one of the two declaration mechanisms; do not configure both `resultType` and `resultMap` simultaneously as fallback mappings for each other.

## 3. Decision Table by Data Shape

| Result Shape | Usually Suitable Choice | What to Check |
| --- | --- | --- |
| A number, string, or temporal value | scalar `resultType` | JDBC/Java types and nullability |
| A flat DTO whose property names match column labels | DTO `resultType` | Aliases and auto-mapping |
| Flat DTO where column names differ from property semantics | `resultMap` or explicit aliases | Naming contract and desired explicitness |
| Map representing a single row | `resultType` `map` | Key names from column labels, actual value types |
| Immutable object needing a specific constructor | `resultMap` with constructor mapping | Argument types, order/info per configuration |
| Object with association/collection | `resultMap` | Identity keys, aliases, and relationships |
| Result with custom per-property conversion | `resultMap` with `TypeHandler` as needed | Type conversion and null contract |
| List of DTOs | DTO `resultType` or DTO `resultMap` | Declare the element type, not `List` |

This table is a guide for selection, not a rule forcing every DTO to use the same approach. When requirements change, re-evaluate the result shape rather than keeping an old configuration just because a previous query used it.

## 4. Key Rule: Element Type Differs from Collection Type

Mapper:

```java
List<OrderSummary> findSummaries();
```

Configure by element type:

```xml
<select id="findSummaries" resultType="example.mybatis.OrderSummary">
    SELECT ...
</select>
```

Or:

```xml
<select id="findSummaries" resultMap="orderSummaryMap">
    SELECT ...
</select>
```

Do not use `resultType="java.util.List"` to ask MyBatis to build a list of `OrderSummary`. MyBatis needs to know how to convert data into each individual element, while returning a list is handled by the API and Mapper signature.

Similarly:

```java
List<Long> findOrderIds();
```

has element result type `long` or the corresponding `Long` type name, not `List<Long>` written directly into the `resultType` attribute.

A query returning one `OrderSummary` and a query returning `List<OrderSummary>` can reuse the same `resultMap`. The difference in result count must still match the method contract.

## 5. Single Values: Counts, Totals, and Nulls

Examples of scalar statements:

```xml
<select id="countOrders" resultType="long">
    SELECT COUNT(*) FROM orders
</select>

<select id="sumOrderTotals" resultType="java.math.BigDecimal">
    SELECT SUM(total_amount) FROM orders
</select>
```

The Mapper can declare:

```java
long countOrders();
BigDecimal sumOrderTotals();
```

`COUNT(*)` on an empty set still returns one row with count 0. An aggregate like `SUM` can return null when there are no input values according to SQL semantics. If the business contract requires 0, decide explicitly whether to normalize in SQL or in the application layer.

For queries looking up a single scalar that might have no row, choose a reference type if null must be represented. A method returning a primitive cannot represent a null result and may fail when the Mapper receives one.

Monetary types should be compatible with numeric columns and precision contracts, such as `BigDecimal`. Do not choose `String` just because logs display total amounts as strings.

## 6. Flat DTO: Using resultType When Names Are Clear

### 6.1. Java Object

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String customerName;
    private BigDecimal totalAmount;

    public OrderSummary() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 6.2. SQL Using Appropriate Aliases

Example using PostgreSQL to preserve camelCase column labels cleanly with double-quoted aliases:

```xml
<select id="findSummaryWithAliases"
        resultType="example.mybatis.OrderSummary">
    SELECT o.id,
           c.full_name AS "customerName",
           o.total_amount AS "totalAmount"
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    WHERE o.id = #{id}
</select>
```

The corresponding Mapper declares the `findSummaryWithAliases` method and `@Param("id")` parameter. It assumes the tables/columns are prepared and the Mapper is registered.

The result remains flat: each row represents an order ID, customer name, and total amount. Even with a JOIN, creating an association is not strictly necessary; the Java model in the example only needs `String customerName`.

Alias syntax can vary by convention and database engine. Verify the column labels that JDBC actually returns, not just the column names in the underlying tables.

### 6.3. Using mapUnderscoreToCamelCase

If you configure:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

labels like `customer_name` and `total_amount` can map to the corresponding camelCase properties via auto-mapping. However, this setting does not infer business meaning: a column named `full_name` does not automatically become `customerName` simply because it comes from the customer table.

If you want to reduce reliance on global settings or need to describe specific mappings, use `resultMap`.

## 7. Flat DTO: Using resultMap to Make the Contract Explicit

### 7.1. Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderSummaryMapper {
    OrderSummary findSummaryById(@Param("id") long id);
    List<OrderSummary> findSummaries(
            @Param("minTotal") BigDecimal minTotal);
}
```

### 7.2. Complete Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderSummaryMapper">
    <resultMap id="orderSummaryMap"
               type="example.mybatis.OrderSummary"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="customerName" column="customer_name"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="findSummaryById" resultMap="orderSummaryMap">
        SELECT o.id AS order_id,
               c.full_name AS customer_name,
               o.total_amount
        FROM orders o
        LEFT JOIN customers c ON c.id = o.customer_id
        WHERE o.id = #{id}
    </select>

    <select id="findSummaries" resultMap="orderSummaryMap">
        SELECT o.id AS order_id,
               c.full_name AS customer_name,
               o.total_amount
        FROM orders o
        LEFT JOIN customers c ON c.id = o.customer_id
        <where>
            <if test="minTotal != null">
                o.total_amount &gt;= #{minTotal}
            </if>
        </where>
        ORDER BY o.id
    </select>
</mapper>
```

The XML resource must be loaded through configuration and the namespace must match the interface. Both statements share the same `resultMap` because they return the same column shape and DTO contract.

`autoMapping="false"` in the example keeps the contract explicit: the properties to be populated are listed. It is not mandatory for every `resultMap`, but it helps prevent a newly added column from accidentally auto-mapping to a similarly named property.

### 7.3. Calling from Standalone Java

```java
try (SqlSession session = factory.openSession()) {
    OrderSummaryMapper mapper =
            session.getMapper(OrderSummaryMapper.class);
    OrderSummary summary = mapper.findSummaryById(1001L);
    if (summary != null) {
        System.out.println(summary.getCustomerName());
        System.out.println(summary.getTotalAmount());
    }
}
```

`SqlSession` belongs to `org.apache.ibatis.session`. This assumes the factory already has an appropriate DataSource and Mapper. A fully populated object such as this DTO can be used as designed after the query completes; Cursors or lazy loading require separate resource considerations.

## 8. Per-Row Map: Flexible but Less Explicit Contract

Example:

```xml
<select id="findSummaryRows" resultType="map">
    SELECT o.id AS order_id,
           o.total_amount,
           c.full_name AS customer_name
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    ORDER BY o.id
</select>
```

Mapper:

```java
List<Map<String, Object>> findSummaryRows();
```

Each list element is a `Map` representing one row. Keys bind to column labels according to the mapping/driver mechanism; use stable aliases and verify the actual key names.

Do not assume `mapUnderscoreToCamelCase` will convert every result Map key into your desired camelCase name. If the key contract must be `customerName`, use controlled aliases or an appropriate `resultMap` for Map.

Maps also have limitations:

- The caller must know the string key names.
- Numeric and temporal value types need to be checked against the driver/mapping.
- Whether a null entry is retained can depend on null/setter settings; do not assume every NULL column creates a present key.
- Refactoring column names easily breaks callers without compiler detection.

Maps can suit genuinely dynamic reporting data. For screens or APIs with stable contracts, DTOs usually express intent much more clearly.

### resultType map Is Not a Map Keyed by ID

A method wanting to return `Map<Long, OrderSummary>` keyed by ID needs an appropriate mechanism such as `@MapKey("id")` and mapping each value to `OrderSummary`. That differs from `resultType="map"`, which creates a column/value Map for each row.

If multiple elements share the same key when building a result Map, there is a risk of overwriting depending on the collection mechanism. Pick unique keys and test duplicate cases, and do not use a Map to hide duplicate rows caused by a wrong JOIN.

## 9. Immutable Objects and Constructor Mapping

A class that only has a constructor accepting all data may require an explicit constructor mapping contract.

```java
package example.mybatis;

import java.math.BigDecimal;

public final class OrderTotal {
    private final Long id;
    private final BigDecimal totalAmount;

    public OrderTotal(Long id, BigDecimal totalAmount) {
        this.id = id;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Result map following constructor order:

```xml
<resultMap id="orderTotalMap" type="example.mybatis.OrderTotal">
    <constructor>
        <idArg column="id" javaType="java.lang.Long"/>
        <arg column="total_amount" javaType="java.math.BigDecimal"/>
    </constructor>
</resultMap>

<select id="findOrderTotal" resultMap="orderTotalMap">
    SELECT id, total_amount
    FROM orders
    WHERE id = #{id}
</select>
```

The example declares types and order explicitly rather than relying on constructor argument name inference. Some configurations/models can auto-map constructors, but when a constructor is critical to the result contract, `resultMap` clarifies how objects are constructed.

Check whether nulls are accepted by the constructor, especially if switching to primitives or if validation exists inside the constructor. MyBatis does not automatically turn nullable data into valid business values.

## 10. One-to-Many: Java Shape Differs from SQL Row Shape

Suppose we want to read an order containing a list of line items:

```text
OrderDetails
  ├─ id
  ├─ customerName
  └─ items
      ├─ LineView
      └─ LineView
```

A SQL JOIN can return multiple rows for the same order. The Java target is a single parent object with multiple child elements, so `resultMap` must describe how rows are grouped.

### 10.1. Java Models

```java
package example.mybatis;

import java.util.ArrayList;
import java.util.List;

public class OrderDetails {
    private Long id;
    private String customerName;
    private List<LineView> items = new ArrayList<>();

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }
    public List<LineView> getItems() { return items; }
    public void setItems(List<LineView> items) { this.items = items; }
}
```

```java
package example.mybatis;

public class LineView {
    private Long id;
    private String productName;
    private Integer quantity;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getProductName() { return productName; }
    public void setProductName(String productName) {
        this.productName = productName;
    }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

### 10.2. Collection Mapping

Place the elements below in the namespace of the Mapper that declares `OrderDetails findDetailsById(@Param("id") long id)`:

```xml
<resultMap id="orderDetailsMap"
           type="example.mybatis.OrderDetails"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="customerName" column="customer_name"/>
    <collection property="items"
                ofType="example.mybatis.LineView"
                notNullColumn="item_id">
        <id property="id" column="item_id"/>
        <result property="productName" column="product_name"/>
        <result property="quantity" column="quantity"/>
    </collection>
</resultMap>

<select id="findDetailsById" resultMap="orderDetailsMap">
    SELECT o.id AS order_id,
           c.full_name AS customer_name,
           i.id AS item_id,
           i.product_name,
           i.quantity
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    LEFT JOIN order_items i ON i.order_id = o.id
    WHERE o.id = #{id}
    ORDER BY i.id
</select>
```

Assume `order_items` has the queried columns. The aliases `order_id` and `item_id` separate the two ID roles, preventing columns with the same name from causing objects to receive the wrong data.

The outer result map's `type` is the parent type. The collection's `ofType` is the child element type, not the `List` type.

### 10.3. Why Identity Information Matters

Identity keys let MyBatis recognize which rows belong to the same object in nested mappings. If an order has two line items, the goal is one `OrderDetails` with two `LineView` items, not two `OrderDetails` objects each containing one item.

Choosing the wrong identity column can misgroup or drop child objects. If the real key is composite, reflect all identifying components in the model and the corresponding result map.

Do not use product name as the line item ID if multiple lines can share the same product name. A display label is not inherently a unique key.

### 10.4. LEFT JOIN and Non-Existent Child Elements

When an order has no line items yet, a `LEFT JOIN` produces null for the item columns. `notNullColumn="item_id"` expresses that a child element should only be created when a child identity value is present.

Test orders with no line items to avoid creating a dummy element full of nulls in the collection. Also, `INNER JOIN` and `LEFT JOIN` have different row-returning semantics; `resultMap` cannot recover an order that SQL already filtered out via `INNER JOIN`.

### 10.5. Pagination Over One-to-Many JOINs

Limiting rows after a JOIN can cut across the rows of a single order. `resultMap` can only assemble the data SQL actually returns; it cannot read the truncated portion on its own.

If paginating by order, you can select the page's set of order IDs first and then fetch their details, or design another suitable query. Test both the parent object count and child element counts, not just the SQL row count.

## 11. Association, TypeHandler, and Mapping Boundaries

If Java needs a customer object nested inside the order, use an appropriate `association`. If a list screen only needs the customer's name, a `String` field on a DTO may be a clear enough model.

Do not build an object graph just because SQL joins multiple tables. The Java shape should serve the feature's data reading needs.

When a column stores status codes and the Java property is an enum or domain type, `resultMap` can declare a `TypeHandler` for the property needing conversion. That handler must actually exist, be properly configured, and have a clear contract for null values or unknown codes.

`resultMap` does not perform work on SQL's behalf such as computing business totals accurately, enforcing access permissions, or choosing transaction boundaries. If SQL returns wrong totals because a JOIN multiplies rows, changing the mapping will not fix that calculation.

Nested select strategies can issue additional queries, whereas nested result mappings over JOINs have different characteristics. Do not assume `resultMap` automatically causes or eliminates N+1 queries; observe the executed SQL according to the declared strategy.

## 12. Nulls and Empty Result Sets Need Explicit Contracts

| Situation | Distinction to Make |
| --- | --- |
| SELECT finding one DTO has no rows | Normally returns null per single-result query API |
| SELECT list has no rows | Normally returns an empty list |
| Row exists, `customer_name` is NULL | May still produce an `OrderSummary` with `customerName` null |
| No child rows after LEFT JOIN | Collection has no real elements, per designed mapping |
| An aggregate returns NULL | Scalar row exists, though aggregate value is absent |

Settings related to calling setters on nulls or creating objects for all-null rows can affect edge cases. Do not extrapolate the behavior of every result map from an example where all columns always have values.

For primitives, null cannot be assigned as an ordinary Java value. If a "no value" state is meaningful, use a reference type or design explicit normalization in the appropriate layer.

## 13. How to Verify Result Shapes

Use purposeful test data:

- An order with a customer and no line items.
- An order with multiple line items, including two items with identical display names but different IDs.
- A null customer name under an allowed JOIN scenario.
- A non-existent order ID.
- Total amounts with fractional decimals.
- Multiple orders requiring stable ordering and pagination.

| Check | Expected Evidence |
| --- | --- |
| Scalar | Accurate value and receiver type; clear null handling |
| Flat DTO | Each column lands in the right property, not merely a non-null object |
| List of DTOs | Right element count, content, and ordering |
| Per-row Map | Right key labels, value types, and null rules |
| Constructor | Constructs the right object with the right arguments |
| One-to-many | Right parent count, child count, and individual item IDs |
| LEFT JOIN with no children | No dummy element created |
| Pagination | Does not drop collections of the selected parents |

Tests that only mock the Mapper will not catch wrong aliases or `resultMap` mistakes. Integration tests through MyBatis and an appropriate database are required.

When suspecting a mapping issue, run the SQL and inspect the exact columns/column labels returned. Do not adjust properties based solely on the table schema if the statement changed aliases or produced computed columns.

## 14. Common Mistakes

| Error | Typical Cause | How to Fix |
| --- | --- | --- |
| Object exists but fields are null | Alias/property mismatch | Use matching aliases or explicit `resultMap` |
| Using `resultType` `List` | Confusing collection with element type | Declare the DTO/scalar of each element |
| Putting class name in `resultMap` | Confusing type name with mapping ID | Reference the registered result map ID |
| Duplicate `id` columns in JOIN | Column labels do not distinguish roles | Use distinct aliases and explicit mapping |
| Collection drops elements | Wrong child identity key | Use the real ID; consider composite keys when needed |
| Child element with all nulls | Uncontrolled `LEFT JOIN` | Check `notNullColumn` and identity data |
| Map keys differ from expectations | Assuming labels auto-convert to API names | Lock down aliases and inspect the Map structure |
| Single-object result gets multiple parents | SQL does not guarantee proper cardinality | Fix conditions or return a list per contract |
| Switching to `resultMap` leaves SQL wrong | Bug is in JOIN/aggregate/data scope | Fix the SQL first, then verify mapping |

Do not widen auto-mapping just so a complex JOIN query happens to populate fields. With multiple objects and columns sharing roles, explicit mapping reduces the risk of a column being assigned to the wrong object.

## 15. Selection Workflow for a New SELECT

1. Write down the Java type the caller needs, including cardinality and nullability.
2. Determine whether SQL returns a scalar, a flat row, or a row set that must be assembled into an object graph.
3. Choose clear aliases and explicit columns, avoiding `SELECT *` when contracts must stay stable.
4. For scalars or name-matched flat DTOs, consider `resultType`.
5. For significant name differences, constructors, associations, collections, or custom `TypeHandler`s, use an appropriate `resultMap`.
6. Lock down identity keys for nested mappings.
7. Test missing data, nulls, multiple elements, and method cardinality.
8. Observe SQL count and data volume before optimizing caching, fetch size, or loading strategies.

Reuse a `resultMap` when statements genuinely return the same column contract and Java structure. If one query serves a compact list and another serves multi-level details, two separate DTOs/`resultMap`s usually keep responsibilities clearer.

## 16. Practice Exercises and Self-Check Questions

In a practice project:

1. Write `COUNT` and `SUM`, and test the case where the table has no data.
2. Map `OrderSummary` using `resultType` with aliases, then using an explicit `resultMap`.
3. Keep the same input data and compare the values from both approaches.
4. Try a per-row `Map`, observing the actual key names and null values.
5. Create an order with two line items and map `OrderDetails` using `<collection>`.
6. Test an order with no line items alongside multi-order pagination to inspect the full shape.

Then answer:

- Why does `List<OrderSummary>` not lead to `resultType` equal to `List`?
- Does a JOIN necessarily require using `association`?
- Why does a `full_name` column not automatically become `customerName` simply by enabling snake_case conversion?
- When does constructor mapping make a contract clearer than auto-mapping?
- Why does identity info in `<collection>` affect the Java element count?
- Does `resultMap` automatically restore data truncated by `LIMIT`?
- How does `resultType="map"` differ from a `Map` organized by ID?
- Which tests prove the result has the right shape rather than merely being non-null?

Choosing between `resultType` and `resultMap` is choosing how to express the contract between SQL and Java. When data shapes, column names, types, and object cardinality are clearly described, MyBatis read statements are easy to test and integrate consistently with dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot.