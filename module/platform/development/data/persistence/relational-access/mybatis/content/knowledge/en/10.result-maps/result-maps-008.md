# Mapping Collections of Elements with `collection`

A one-to-many query often returns multiple SQL rows for the same parent object. For instance, a customer with two orders appears twice in a join result. The `<collection>` element inside a `resultMap` tells MyBatis that the child object values belong inside a collection on the parent object.

This lesson belongs to the **resultMap** chapter of the **MYBATIS** module. We will write SQL explicitly, declare parent and child identifiers, handle customers with no orders, reuse a child resultMap, and compare two ways of populating collections: from join results or from a nested query. The content also connects to `SqlSession`, transactions, testing, and query optimization so the object graph is accurate in both data and read cost.

## 1. Inner collection vs. outer list

Suppose a Mapper returns:

```java
List<CustomerWithOrders> findAllWithOrders();
```

And each `CustomerWithOrders` has:

```java
private List<OrderSummary> orders;
```

The two lists have different roles:

```text
List<CustomerWithOrders>        Mapper result list
├── Customer A
│   └── orders                  collection belonging to Customer A
│       ├── Order 1
│       └── Order 2
└── Customer B
    └── orders                  collection belonging to Customer B
        └── empty
```

- The Mapper return type describes the outer list of customers.
- `<collection property="orders">` describes the set of orders inside each customer.
- The element type of the collection is `OrderSummary`, not `List`.

`resultType="java.util.List"` cannot replace this mapping structure. For a parent-child graph, use an appropriate `resultMap`.

## 2. Practice schema and data

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

INSERT INTO customer (id, name)
VALUES (101, 'Nguyễn Linh');

INSERT INTO customer (id, name)
VALUES (102, 'Trần An');

INSERT INTO customer (id, name)
VALUES (103, 'Lê Bình');

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1001, 101, 100.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1002, 101, 100.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1003, 103, 250.00);
```

The data intentionally includes:

- Customer `101` with two orders having different IDs but the same amount.
- Customer `102` with no orders yet.
- Customer `103` with one order.

Two orders with the same amount help verify that element identity is the order ID rather than a display value that can repeat.

## 3. Java models for parent and child

### 3.1. Single order element

```java
package com.example.customer;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private BigDecimal totalAmount;

    public OrderSummary() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 3.2. Customer containing the collection

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerWithOrders {
    private Long id;
    private String name;
    private List<OrderSummary> orders = new ArrayList<>();

    public CustomerWithOrders() {
    }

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

    public List<OrderSummary> getOrders() {
        return orders;
    }

    public void setOrders(List<OrderSummary> orders) {
        this.orders = orders;
    }
}
```

The collection is initialized with a mutable list. MyBatis needs a suitable object to add elements to or assign the collection during mapping.

Do not initialize an empty immutable list and assume the mapper can always call `add`. For an immutable model, choose an appropriate mapping and instantiation design rather than copying this JavaBean example verbatim.

## 4. Writing SQL with distinct column labels

```sql
SELECT c.id AS customer_id,
       c.name AS customer_name,
       o.id AS order_id,
       o.total_amount AS order_total_amount
FROM customer c
LEFT JOIN purchase_order o ON o.customer_id = c.id
ORDER BY c.id, o.id;
```

Conceptual SQL result:

| `customer_id` | `customer_name` | `order_id` | `order_total_amount` |
| --- | --- | --- | --- |
| 101 | Nguyễn Linh | 1001 | 100.00 |
| 101 | Nguyễn Linh | 1002 | 100.00 |
| 102 | Trần An | `NULL` | `NULL` |
| 103 | Lê Bình | 1003 | 250.00 |

There are four SQL rows but only three customers. MyBatis must recognize that the first two rows belong to the same parent object and contain two distinct child objects.

Aliases prevent confusing two columns both named `id`. Do not use `SELECT c.*, o.*` and let relationship mapping depend on colliding column labels.

`LEFT JOIN` preserves customers without orders. If you use `INNER JOIN`, customer `102` will not appear; `<collection>` does not recreate parent objects excluded by SQL.

## 5. Mapping a collection directly from join results

### 5.1. Mapper interface

```java
package com.example.customer;

import java.util.List;

public interface CustomerMapper {
    List<CustomerWithOrders> findAllWithOrders();
}
```

### 5.2. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerWithOrdersResult"
               type="com.example.customer.CustomerWithOrders"
               autoMapping="false">
        <id column="customer_id" property="id"/>
        <result column="customer_name" property="name"/>

        <collection property="orders"
                    ofType="com.example.customer.OrderSummary"
                    notNullColumn="order_id"
                    autoMapping="false">
            <id column="order_id" property="id"/>
            <result column="order_total_amount" property="totalAmount"/>
        </collection>
    </resultMap>

    <select id="findAllWithOrders"
            resultMap="customerWithOrdersResult">
        SELECT c.id AS customer_id,
               c.name AS customer_name,
               o.id AS order_id,
               o.total_amount AS order_total_amount
        FROM customer c
        LEFT JOIN purchase_order o ON o.customer_id = c.id
        ORDER BY c.id, o.id
    </select>
</mapper>
```

### 5.3. Role of each attribute

| Element / attribute | Role |
| --- | --- |
| `resultMap.type` | Type of the parent object being constructed |
| `collection.property` | Collection property inside the parent object |
| `collection.ofType` | Type of a single child element when mapping inline |
| Parent `<id>` | Values identifying the parent object in the result |
| Child `<id>` | Values identifying the child object within the mapping context |
| `notNullColumn` | Presence condition for considering creating a child object from a join row |

When a specific collection implementation type must be specified, `javaType` on `<collection>` describes the collection itself, such as `java.util.ArrayList`. That differs from `ofType`, which describes the `OrderSummary` elements inside.

For a JavaBean with a `List<OrderSummary>` property under standard configuration, MyBatis usually has enough metadata to create an appropriate collection. There is no need to repeat `javaType` everywhere when the type is already clear.

## 6. Why are parent and child identifiers important?

The two declarations:

```xml
<id column="customer_id" property="id"/>
```

and:

```xml
<id column="order_id" property="id"/>
```

help MyBatis build identification keys during nested result processing.

Conceptual processing of the first two rows:

```text
Row 1: customer_id = 101, order_id = 1001
    -> create customer 101
    -> add order 1001

Row 2: customer_id = 101, order_id = 1002
    -> recognize existing customer 101
    -> add order 1002 to that customer's collection
```

Do not use customer name or order amount as identifiers if those values are not unique. Two distinct orders both for `100.00` must still remain two elements.

MyBatis has mechanisms to construct result keys when `<id>` is omitted, but in relationship mapping, explicit identifiers make intent clear and avoid relying on unsuitable columns.

For composite keys, declare all components needed to distinguish objects:

```xml
<id column="tenant_id" property="tenantId"/>
<id column="customer_id" property="id"/>
```

This snippet illustrates a multi-tenant model with two corresponding properties. Never omit part of the key if the same ID can appear across multiple tenants.

Object merging in nested result mapping is not simply inserting POJOs into a Java Set and relying on `equals`/`hashCode`. Identifier columns in a resultMap play a distinct role at the mapping layer.

## 7. Customers without orders: avoiding bogus child elements

The row for customer `102` has:

```text
customer_id = 102
order_id = NULL
order_total_amount = NULL
```

Declaring:

```xml
notNullColumn="order_id"
```

gives MyBatis a representative column to determine whether a child row exists. In this example, without `order_id`, there is no order to add to the collection.

Expected result:

```text
Customer 102
└── orders = []
```

not:

```text
Customer 102
└── orders
    └── OrderSummary(id = null, totalAmount = null)
```

Pick a reliably present column such as the child's primary key. A nullable business column is unsuitable for deciding whether a child object exists.

Do not replace a `NULL` child key with `0` in SQL just to avoid nulls. Doing so can trick the application or mapping into assuming a child object exists with a fake ID.

If listing multiple columns in `notNullColumn`, understand that MyBatis checks whether at least one configured column is non-null—it does not mean all listed columns must be non-null. For simple cases, using a single child key that is non-null whenever a row exists is much clearer.

## 8. Reusing a child resultMap with `columnPrefix`

When multiple queries return `OrderSummary`, you can extract the child mapping:

```xml
<resultMap id="orderSummaryResult"
           type="com.example.customer.OrderSummary"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="total_amount" property="totalAmount"/>
</resultMap>

<resultMap id="customerWithOrdersReusableResult"
           type="com.example.customer.CustomerWithOrders"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="customer_name" property="name"/>

    <collection property="orders"
                resultMap="orderSummaryResult"
                columnPrefix="order_"
                notNullColumn="id"/>
</resultMap>
```

With `columnPrefix="order_"`, relative names in the child resultMap look up:

```text
id            -> order_id
total_amount  -> order_total_amount
```

`notNullColumn="id"` in this configuration is also evaluated with the prefix, so the effective presence column is `order_id`.

Do not write `column="order_id"` inside the child resultMap and also add `columnPrefix="order_"` unless you intend for it to look up a double-prefixed label like `order_order_id`.

The SQL join query must still provide the matching aliases. The prefix does not rename SQL columns or create missing columns automatically.

With a referenced nested resultMap as above, the element type is already described in `orderSummaryResult`; there is no need to repeat all child properties inside `<collection>`.

## 9. Alternative: populating a collection with nested select

`<collection>` can also invoke another statement to load elements for each parent object.

Example additional declarations in the same namespace, reusing the child resultMap from the previous section:

```xml
<resultMap id="customerWithOrdersBySelect"
           type="com.example.customer.CustomerWithOrders"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="customer_name" property="name"/>

    <collection property="orders"
                column="{customerId=customer_id}"
                select="selectOrdersForCustomer"
                fetchType="eager"/>
</resultMap>

<select id="findAllByNestedSelect"
        resultMap="customerWithOrdersBySelect">
    SELECT id AS customer_id, name AS customer_name
    FROM customer
    ORDER BY id
</select>

<select id="selectOrdersForCustomer"
        parameterType="map"
        resultMap="orderSummaryResult">
    SELECT id, total_amount
    FROM purchase_order
    WHERE customer_id = #{customerId}
    ORDER BY id
</select>
```

The Mapper can add:

```java
List<CustomerWithOrders> findAllByNestedSelect();
```

The `selectOrdersForCustomer` statement is referenced by ID to load child items. In this example, it receives a parameter context with key `customerId` taken from the `customer_id` label of the parent row.

The meaning of:

```xml
column="{customerId=customer_id}"
```

is mapping the parent column value to a parameter name for the child query. It does not declare the ID column of `OrderSummary`.

Distinguish the two models:

| Attribute / structure | Effect |
| --- | --- |
| `<collection>` with inline mappings or child `resultMap` | Builds elements from rows already present in the join result |
| `<collection select="..." column="...">` | Uses parent row data to execute another query |

With nested select, the child object type is governed by the child statement's mapping. The child statement still uses `OrderSummary` as the type of each element, not `List` as `resultType`.

## 10. Understanding N+1 cost and lazy loading

With an eager nested select and N distinct customers, a common cost pattern is:

```text
1 query to fetch customers
N queries to fetch orders per customer
```

Caching and parameter reuse can affect the actual query count, but never treat that as an excuse to skip evaluating the design's cost.

Joins typically use one query for parent-child data while repeating parent columns across rows. Nested selects keep SQL separated at the risk of N+1 queries.

If `fetchType="lazy"` is set in an environment supporting appropriate lazy loading, child queries can be deferred. However:

- Accessing the collection can trigger the query.
- Serialization, logging, or calling other methods may trigger access depending on proxy configuration and active triggers.
- `SqlSession` and transaction lifecycles must match when data is actually loaded.
- Lazy loading does not automatically turn N separate queries into a single batch query.

In Spring Boot, if you need to build a complete DTO from lazy data, do so within the scope of an appropriately managed transaction/session. Do not return an unloaded graph and assume every external access will always succeed.

Another option is fetching parents, fetching children with one or a few batched `IN` queries, and then grouping and assigning them explicitly. That must be implemented intentionally; `<collection select="...">` does not automatically batch parent IDs into a batch query.

## 11. Parent-child pagination must preserve the right unit

If you apply a limit directly to join rows, one customer with many orders can consume multiple rows of the page.

For example, limiting to the first two rows of the base join result might contain only customer `101` with two orders, even though the caller wanted two customers.

A common approach is paginating parent objects first, then joining to fetch all children. For example, on a DBMS supporting `LIMIT`/`OFFSET` and CTEs:

```sql
WITH customer_page AS (
    SELECT id, name
    FROM customer
    ORDER BY id
    LIMIT #{limit} OFFSET #{offset}
)
SELECT p.id AS customer_id,
       p.name AS customer_name,
       o.id AS order_id,
       o.total_amount AS order_total_amount
FROM customer_page p
LEFT JOIN purchase_order o ON o.customer_id = p.id
ORDER BY p.id, o.id;
```

Pagination syntax must be adapted to the database dialect and the Mapper must accept the corresponding parameters.

Test specifically for:

- The number of customers on the page.
- Whether orders for a customer at a page boundary are truncated.
- Whether total count for pagination counts customers or join rows.

A syntactically valid collection does not solve choosing the wrong pagination unit.

## 12. Multiple collections and row multiplication

Suppose a customer has two orders and three tags. Joining both relationships simultaneously can produce six row combinations for that customer.

Proper `<id>` declarations help MyBatis recognize elements when building the graph, but they do not eliminate the cost of six rows processed and transferred by the database and network.

Do not assume a single large join query is always faster than multiple controlled smaller queries. Consider:

- Average and maximum element counts per collection.
- Number of columns repeated per row.
- Payload size transferred.
- Execution plans and indexes.
- Actual screen or API requirements.

If you only need order counts or total amounts, an aggregate projection may fit better than loading an entire collection and computing in Java.

## 13. Filtering child data while keeping the contract intact

With `LEFT JOIN`, placing a child-side filter in `WHERE` can eliminate parents without matching children:

```sql
WHERE o.total_amount > 100
```

If the goal is to retain every customer and include only matching orders in the collection, the filter generally belongs in the join condition or a corresponding subquery.

Another requirement is "fetch only customers who have at least one matching order, yet return all orders for those customers." That differs from "the collection contains only matching orders." You may need an `EXISTS` condition to select parents and a separate path to fetch children, rather than filtering the same join in a way that drops elements you still need to return.

Document clearly whether a collection is complete or filtered. Do not leave a property named `orders` looking like all orders when it actually holds a subset unknown to callers.

## 14. Ordering and `resultOrdered`

In the base example:

```sql
ORDER BY c.id, o.id
```

keeps rows for the same customer contiguous and establishes order sequence in the read data.

MyBatis provides the statement attribute `resultOrdered` to declare an assumption that nested result groups are already ordered appropriately. Only use it when SQL truly guarantees that rows for a parent object never reappear after moving to another parent group.

An unsafe example for assuming parent contiguity is sorting globally only by a child column, where children of multiple parents can interleave.

Do not enable an optimization flag before verifying the ordering contract. Whether or not `resultOrdered` is used, `ORDER BY` must still be designed whenever ordering is a caller requirement.

If changing the collection to a `Set`, ordering and duplicate detection also depend on the Set implementation and `equals`/`hashCode`. Do not swap List for Set as a workaround for a broken identity mapping.

## 15. Testing collection shapes

With this lesson's fixture, JUnit assertions can look like:

```java
List<CustomerWithOrders> customers = mapper.findAllWithOrders();

assertEquals(3, customers.size());

CustomerWithOrders linh = customers.get(0);
assertEquals(Long.valueOf(101L), linh.getId());
assertNotNull(linh.getOrders());
assertEquals(2, linh.getOrders().size());
assertEquals(Long.valueOf(1001L), linh.getOrders().get(0).getId());
assertEquals(Long.valueOf(1002L), linh.getOrders().get(1).getId());

CustomerWithOrders an = customers.get(1);
assertEquals(Long.valueOf(102L), an.getId());
assertNotNull(an.getOrders());
assertTrue(an.getOrders().isEmpty());

CustomerWithOrders binh = customers.get(2);
assertEquals(Long.valueOf(103L), binh.getId());
assertEquals(1, binh.getOrders().size());
assertEquals(Long.valueOf(1003L), binh.getOrders().get(0).getId());
```

This requires a real Mapper, fixture, JUnit, and configured `SqlSession` lifecycle or Spring context. Index-based assertions rely on SQL having `ORDER BY` as in the example.

Other important cases:

- No customers: outer list is empty under standard multi-result query contracts.
- One customer with multiple children sharing display values but having different IDs.
- Customer with no children: empty collection, no bogus element.
- Joining an additional relationship: no unintended lost or duplicated elements.
- Composite keys: distinct objects are not merged.
- Pagination: no parent's child set is truncated.
- Nested select: actual query count fits the performance budget.

Mocking a Mapper does not prove `<collection>` is configured properly. Integration tests actually execute SQL, read JDBC results, and assemble the graph through MyBatis.

## 16. Common errors

| Symptom | What to check |
| --- | --- |
| One customer appears multiple times unexpectedly | Parent identity mapping, aliases, and resultMap structure |
| Two different orders are merged or missing | Child identity, composite keys, and columns actually present in projection |
| Customer without orders contains an all-null element | `LEFT JOIN`, `notNullColumn`, and child presence condition |
| `orders` property has no data | Property name, collection mutability/addability, child mapping |
| Child resultMap fails to find columns | `columnPrefix` and aliases; avoid double prefixing |
| Nested select receives wrong parameters | Meaning of `column` and child statement placeholders |
| Reading a list triggers excessive queries | Eager nested select or accessing many lazy collections |
| A page contains fewer parents than expected | Paginating join rows instead of parent objects |
| Collection misses items after filtering | SQL filter is altering the child set or excluding parents |

Auto-mapping, caching, or TypeHandlers do not replace identity declarations and relationship structures. A TypeHandler converts a single column value; `<collection>` handles how elements assemble into the result graph.

## 17. Practice exercises

1. Create the schema, data, and both JavaBeans from this lesson.
2. Write the join with aliases distinguishing parent and child.
3. Map the collection inline and verify three customers with order counts `2`, `0`, and `1`.
4. Extract a child resultMap and use `columnPrefix`, keeping the result unchanged.
5. Write the nested select version and measure query counts on the same data.
6. Try applying a limit directly to join rows and explain why it differs from parent pagination.
7. Write a case filtering orders and document clearly whether the returned collection is complete or a subset.

You have completed the lesson when you can explain the role of `<id>` at both levels, why `notNullColumn` needs a reliable presence signal, and when join vs. nested select suits a read requirement.

## 18. Key takeaways

- `<collection>` describes a set of elements inside a parent object, distinct from the Mapper's outer result list.
- `ofType` is the element type; `javaType` is the collection type when explicitly needed.
- Parent and child identifiers help MyBatis build the right graph from join rows.
- Use clear aliases and an appropriate `notNullColumn` to handle `LEFT JOIN`.
- Child resultMaps with `columnPrefix` enable reuse while keeping column labels distinct.
- Nested select can cause N+1 queries; lazy loading does not automatically turn it into a batch query.
- Pagination, multiple collections, and filter conditions must be designed to match the data contract.
- Tests should verify parent count, child counts, and IDs of key elements.
