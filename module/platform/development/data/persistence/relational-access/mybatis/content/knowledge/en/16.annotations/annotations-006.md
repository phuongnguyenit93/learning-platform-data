# Mapping Relationships with @One and @Many

A SQL result row typically holds scalar values, whereas Java objects can contain another object or a list. For instance, an order detail has one customer and many order lines. In annotation-based Mappers, MyBatis lets you describe these properties via `@Result(one = @One(...))` and `@Result(many = @Many(...))`.

The foundational approach in this lesson is **nested select**: read the parent record, take one or more column values from that record as parameters, and execute another statement to load the related property. The Mapper author retains full control over the SQL, loading timing, and query cost.

## 1. Distinguishing Database Relationships from Java Property Shapes

Suppose there are three tables:

```text
customer
  id          primary key
  name

purchase_order
  id          primary key
  customer_id foreign key to customer.id
  status

order_line
  id          primary key
  order_id    foreign key to purchase_order.id
  sku
  quantity
```

Desired return shape:

```text
OrderDetail
  id
  status
  customer: Customer
  lines: List<OrderLine>
```

| Property | Java Shape | Relationship Annotation |
|---|---|---|
| `customer` | A single `Customer` object | `@One` |
| `lines` | A collection of `OrderLine` | `@Many` |

An order has one customer from the viewpoint of `OrderDetail`, even though many orders can reference the same customer. Therefore, `@One` does not imply the schema must be a one-to-one relationship. It expresses that **the mapped property receives a single object**. Likewise, `@Many` expresses a collection property and does not automatically create foreign-key constraints or join tables.

Both annotations serve result reading. They do not cascade `INSERT`, `UPDATE`, or `DELETE`, do not automatically save order lines when the application modifies the list, and do not replace write statements that the Mapper must declare.

## 2. Preparing the Result-Receiving Classes

The classes below live in the `com.example.orders` package. The example uses JavaBeans with no-arg constructors and getters/setters to keep focus on relationships. `OrderDetail` is not declared `final`, which is convenient if later switching to proxy-based lazy loading.

```java
package com.example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderDetail {
    private Long id;
    private String status;
    private Customer customer;
    private List<OrderLine> lines = new ArrayList<>();

    public OrderDetail() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }
    public List<OrderLine> getLines() { return lines; }
    public void setLines(List<OrderLine> lines) { this.lines = lines; }
}
```

```java
package com.example.orders;

public class Customer {
    private Long id;
    private String name;

    public Customer() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

```java
package com.example.orders;

public class OrderLine {
    private Long id;
    private Long orderId;
    private String sku;
    private Integer quantity;

    public OrderLine() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getOrderId() { return orderId; }
    public void setOrderId(Long orderId) { this.orderId = orderId; }
    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

The name `lines`, type `List<OrderLine>`, and its getter/setter must agree with the property in `@Result`. Annotations do not generate missing properties in the Java model.

## 3. Declaring Statements to Load Related Data

Customer mapper:

```java
package com.example.orders;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select("SELECT id, name FROM customer WHERE id = #{customerId}")
    Customer findById(@Param("customerId") Long customerId);
}
```

Order-line mapper:

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface OrderLineMapper {
    @Select({
        "SELECT id, order_id, sku, quantity",
        "FROM order_line",
        "WHERE order_id = #{orderId}",
        "ORDER BY id"
    })
    @Results(id = "orderLineMap", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(column = "order_id", property = "orderId"),
        @Result(column = "sku", property = "sku"),
        @Result(column = "quantity", property = "quantity")
    })
    List<OrderLine> findByOrderId(@Param("orderId") Long orderId);
}
```

`ORDER BY id` determines the order of returned elements. A collection does not automatically have a stable order if SQL does not specify ordering.

All three Mappers in this lesson must be registered with MyBatis. With plain MyBatis, register each interface into `Configuration`; with Spring Boot, use an appropriate mapper-scanning mechanism such as `@MapperScan` on their package. Merely writing a statement name string in `@One` does not mean the Mapper containing that statement has been registered.

## 4. Attaching @One and @Many to Order Results

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Many;
import org.apache.ibatis.annotations.One;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.FetchType;

public interface OrderMapper {
    @Select({
        "SELECT id, customer_id, status",
        "FROM purchase_order",
        "WHERE id = #{orderId}"
    })
    @Results(id = "orderDetailMap", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(column = "status", property = "status"),
        @Result(
            column = "customer_id",
            property = "customer",
            one = @One(
                select = "com.example.orders.CustomerMapper.findById",
                fetchType = FetchType.EAGER
            )
        ),
        @Result(
            column = "id",
            property = "lines",
            many = @Many(
                select = "com.example.orders.OrderLineMapper.findByOrderId",
                fetchType = FetchType.EAGER
            )
        )
    })
    OrderDetail findById(@Param("orderId") Long orderId);

    @Select({
        "SELECT id, customer_id, status",
        "FROM purchase_order",
        "WHERE status = #{status}",
        "ORDER BY id"
    })
    @ResultMap("orderDetailMap")
    List<OrderDetail> findByStatus(@Param("status") String status);
}
```

How to read the `customer` configuration:

1. Read the `customer_id` column from the order row.
2. Pass the column value as the parameter to the mapped statement `CustomerMapper.findById`.
3. Convert that statement's result into a `Customer` object.
4. Assign the object to the `customer` property of `OrderDetail`.

The `lines` configuration works similarly, taking the order's `id` column and receiving a list from `OrderLineMapper.findByOrderId`.

| Component | Meaning |
|---|---|
| `column` | Column or alias in the parent query result supplying the input |
| `property` | Property receiving the result in the parent object |
| `select` | ID of the mapped statement performing the nested select |
| `fetchType` | Eager or lazy loading policy for the relationship |
| `@Results(id = ...)` | Names the result mapping set so it can be reused |
| `@ResultMap(...)` | Reuses an already-declared result mapping set |

`column` is not the child query's parameter name. For instance, the parent query's `customer_id` column can still feed the `#{customerId}` placeholder in the child query. When a single scalar value is passed, MyBatis binds it using single-parameter semantics.

`select` points to a mapped statement, not a Java call that the application makes directly on the child Mapper. Writing the full namespace-qualified ID avoids ambiguity when multiple Mappers share method names. See [Java API on @One and @Many](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

`@One` and `@Many` are placed inside `@Result`. They are not standalone annotations placed on the `customer` or `lines` fields. Nor should both `one` and `many` be configured on the same `@Result`.

## 5. Observing the SQL Actually Executed

Suppose order `1000` belongs to customer `100` and has two order lines. With `EAGER` configuration, calling:

```java
OrderDetail detail = orderMapper.findById(1000L);
```

produces a conceptual query flow:

```sql
-- Parent query, parameter 1000
SELECT id, customer_id, status
FROM purchase_order
WHERE id = ?;

-- customer relationship, parameter 100
SELECT id, name
FROM customer
WHERE id = ?;

-- lines relationship, parameter 1000
SELECT id, order_id, sku, quantity
FROM order_line
WHERE order_id = ?
ORDER BY id;
```

When not served from cache, that is three query executions. `@One` and `@Many` do not automatically merge three statements into a single `JOIN`.

Edge cases to align on:

- Order not found: a method returning a single object does not fabricate an empty `OrderDetail` to hold relationships; the typical result is `null`.
- Order exists with no lines: the collection nested select returns an empty list.
- `customer_id` is SQL `NULL`: for that row, MyBatis has no value to load the customer; the property remains `null` in the example class.
- Customer key present but query finds nothing: no matching customer object exists; the application must decide whether that is valid data or an integrity error.
- Statement used for `@One` returns multiple rows for one key value: never silently treat it as picking the first row; fix query conditions or data constraints to guarantee a single result.

Database conditions and constraints remain the foundation for preserving valid relationships. An annotation declaring a single object does not itself make query results unique.

## 6. Choosing EAGER, LAZY, or DEFAULT

| FetchType | Expected Behavior with Nested Select |
|---|---|
| `EAGER` | Loads the relationship while building the parent result |
| `LAZY` | Defers loading until the relationship is accessed or a load trigger fires |
| `DEFAULT` | Relies on MyBatis's global lazy-loading configuration |

The default value of the annotation attribute is `FetchType.DEFAULT`. Each relationship in the example can be changed to:

```java
one = @One(
    select = "com.example.orders.CustomerMapper.findById",
    fetchType = FetchType.LAZY
)
```

```java
many = @Many(
    select = "com.example.orders.OrderLineMapper.findByOrderId",
    fetchType = FetchType.LAZY
)
```

Global settings to understand when evaluating behavior:

```xml
<settings>
    <setting name="lazyLoadingEnabled" value="true"/>
    <setting name="aggressiveLazyLoading" value="false"/>
</settings>
```

`fetchType` on a relationship overrides the global lazy-loading choice for that relationship. `aggressiveLazyLoading` and `lazyLoadTriggerMethods` affect which calls trigger data loading; for example, calling `toString()` can change the observed query count. See [MyBatis lazy-loading settings](https://mybatis.org/mybatis-3/configuration.html#settings).

With on-demand loading and no other triggers firing, the flow can look like:

```java
OrderDetail detail = orderMapper.findById(1000L); // Reads order.
Long id = detail.getId();                        // Only needs existing property.
Customer customer = detail.getCustomer();        // May load customer now.
List<OrderLine> lines = detail.getLines();       // May load order lines now.
```

Do not test lazy loading by printing the entire object and concluding all relationships are eager. Loggers, debuggers, JSON serializers, or `equals`/`hashCode` methods can access the object and trigger loading.

Lazy loading typically requires proxies capable of intercepting method calls. `final` classes or methods, object instantiation strategy, and proxy configuration can restrict this capability. Non-final extensible JavaBeans in the example avoid one common friction point during testing.

Do not let an API contract implicitly depend on proxies still being able to load data after leaving a transaction. Depending on configuration, deferred loading can need extra resources, issue queries outside the initial transaction, or fail. A controllable approach is to load required data within the service scope and convert to response DTOs containing no unloaded relationships.

## 7. Passing Composite Keys to a Nested Select

In a multi-tenant system, `customer_id` may be unique only within a `tenant_id`. If the customer query filters only by `id`, the relationship could point to another tenant's data by mistake.

MyBatis supports multi-column syntax in `column`:

```java
@Result(
    column = "{tenantId=tenant_id,customerId=customer_id}",
    property = "customer",
    one = @One(
        select = "com.example.orders.CustomerMapper.findByTenantAndId",
        fetchType = FetchType.EAGER
    )
)
```

The parent query must return both `tenant_id` and `customer_id`:

```sql
SELECT id, tenant_id, customer_id, status
FROM purchase_order
WHERE tenant_id = ? AND id = ?;
```

Child statement:

```java
@Select({
    "SELECT id, name FROM customer",
    "WHERE tenant_id = #{tenantId}",
    "  AND id = #{customerId}"
})
Customer findByTenantAndId(
        @Param("tenantId") Long tenantId,
        @Param("customerId") Long customerId);
```

In the expression `{tenantId=tenant_id,customerId=customer_id}`:

- Left of `=` is the parameter property name passed to the child statement.
- Right of `=` is the column name or alias in the parent result.

The nested select receives a parameter structure holding those two values. Placeholders in the child statement must match the names on the left. `@Param` declarations remain useful when calling the child Mapper directly, yet cannot compensate for omitting `tenant_id` from the parent query result.

This syntax belongs to result-mapping nested selects; see [association and composite column documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#association).

This is an extended example on a tenant-aware schema. If adopted, tenant scoping must be added consistently across the schema, parent query conditions, and all related relationships—not just by editing the annotation in isolation.

## 8. Recognizing N+1 and the Limits of Lazy Loading

A detail query for a single order usually has predictable cost. The issue becomes noticeable when `findByStatus` returns many orders and each order loads its relationships.

Suppose there are `N` orders, all relationships are accessed, customer keys differ, and no cache hits occur:

```text
1 order list query
N customer queries
N order-line queries
--------------------------------
Total: 1 + 2N queries
```

With 100 orders, this can become 201 queries. That is a form of N+1 across two relationships.

Lazy loading only avoids queries for relationships that go unused. If the final serializer accesses both `customer` and `lines` on every order, switching from `EAGER` to `LAZY` mainly shifts when the SQL runs. It does not batch child queries into a single query by key list.

Caching can reduce queries when many orders share customer keys and the same statement within an appropriate scope. However, never base performance design on assuming every access hits cache.

Options when a screen needs many records:

| Need | Implementation Approach to Consider |
|---|---|
| Single order detail, few relationships | Nested select with `@One`/`@Many` is fairly direct |
| List needing only customer name | Projection query with `JOIN`, without building a full graph |
| List needing all order lines | Read order batch, read children with `IN`, group and attach in application layer |
| Multi-level graph needing joined row folding | Design nested result maps, often easier to maintain in XML |
| Only some operations actually need relationships | Lazy loading can reduce unneeded data |

Batching by key sets might take three queries: orders, related customers, and order lines by order ID list. Round trips drop, while the application manages grouping, empty key lists, bind parameter limits, and pagination strategy.

When joining a one-to-many relationship, a single order can appear across multiple SQL rows. Map parent/child identity keys accurately and check pagination; do not assume `LIMIT` over joined rows equals the number of orders.

Beyond round-trip counts, examine child query execution plans and indexes on filter columns such as `order_line.order_id`. Reducing query count cannot compensate for child queries scanning excessive data.

## 9. Distinguishing select from resultMap in Relationship Annotations

The main examples use `select` to load relationships via separate statements. The MyBatis API also provides `resultMap` and `columnPrefix` on `@One`/`@Many` since version 3.5.5. They reference nested result mappings and disambiguate groups of column aliases. See [@One API](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/One.html) and [@Many API](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/Many.html).

Keep two concepts separate:

```text
select    -> Runs another statement to fetch related data.
resultMap -> Uses a named mapping to build objects from existing result data.
```

Do not conclude that all annotation-based relationships require nested selects; nor assume that switching an attribute to `resultMap` generates a SQL join automatically. The SQL must still supply all columns the mapping requires.

For complex join results, XML often makes `<association>`, `<collection>`, identity keys, and prefixes clearer to read. You can keep annotation SQL for simpler queries and use XML where deep mapping structure is needed. Base the choice on mapping and query maintainability, not merely file count.

## 10. Transactions, Circular References, and Object Boundaries

An object graph loaded across multiple statements is not automatically an atomic snapshot of data. Between reading the order and reading its order lines, another transaction may modify data. If the use case requires cross-part consistency, choose appropriate transaction scope and isolation levels; marking `@One` or `EAGER` does not enforce that requirement.

Also avoid unbounded bidirectional mappings:

```text
OrderDetail -> Customer -> List<OrderDetail> -> Customer -> ...
```

MyBatis has internal loading and caching mechanisms to handle cycles, yet models returned outward can still trigger unpredictable queries or serialization loops. A detail DTO usually needs only the relationship direction serving that screen. If a back-reference to the parent is needed, consider keeping only an ID or defining clear serialization rules.

Modifying `detail.getLines()` in memory generates no write SQL. If business logic adds or removes order lines, the service must invoke corresponding statements, validate conditions, and manage transactions. The read graph and update workflow are separate contracts.

## 11. Scenarios to Verify

Verify with real Mappers against an appropriate database to observe both data and SQL:

| Scenario | What to Confirm |
|---|---|
| Order with customer and two order lines | `customer` matches key, `lines` has two elements in expected order |
| Order with no order lines | Empty collection per contract, no placeholder element |
| Customer key null or missing | Null behavior matches schema and business requirements |
| `@One` statement accidentally returns multiple rows | Cardinality error is not hidden by arbitrarily taking one row |
| Parent query missing `customer_id` or mismatched alias | Mis-mapping caught before release |
| Wrong statement ID in `select` | Unregistered Mapper or wrong namespace detected |
| Two tenants share the same `customer_id` | Composite key loads data only for the right tenant |
| LAZY configuration | SQL logged before and after accessing each relationship |
| Logging or serializing a LAZY object | Awareness of external triggers loading relationships |
| List of multiple orders | Measure query count to detect N+1 |
| Loading data inside a transaction | Meets the consistency level the use case actually requires |

When counting queries, actively control caching and avoid accidentally calling `toString()` before measurement. Compare strategies on the same dataset and the same set of accessed properties.

`@One` and `@Many` clarify how a Java property receives related data. Their value lies in a concrete mapping contract: which column supplies the key, which statement runs, whether the result is singular or a collection, and when data loads. Keeping those four points under control lets you use annotations consistently while keeping the underlying SQL cost visible.