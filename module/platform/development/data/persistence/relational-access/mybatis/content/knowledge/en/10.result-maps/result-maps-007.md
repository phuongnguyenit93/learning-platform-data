# Mapping Nested Structures with association

In MYBATIS, the application writes SQL explicitly and declares how to map results back to Java objects. Many read models are not strictly flat properties: an order has a customer, an employee has a department, or a profile has an address. The `<association>` element inside a `resultMap` describes a property that receives **a single related object**.

This lesson belongs to the **resultMap** chapter and focuses on mapping nested structures with `association`, the two ways to fetch related data, and representing optional relationships. These principles relate directly to Mapper, SqlSession, transactions, testing, and optimizing query counts when using MyBatis in Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish an object property using `association` from a list property using `collection`.
- Map join data into a child object.
- Reuse a child resultMap with `columnPrefix`.
- Preserve `NULL` semantics when using `LEFT JOIN`.
- Distinguish nested results from nested selects.
- Recognize N+1 risks and choose a fetching strategy based on read needs.

## 2. association describes an object property

Suppose the Java target has this shape:

```text
OrderView
    id
    orderNumber
    status
    customer: CustomerView
        id
        fullName
        email
```

`customer` is a property of type `CustomerView`, not a scalar id and not a list of customers.

The corresponding declaration takes the form:

```xml
<association property="customer" ... />
```

Common relationship types:

| Java property shape | Common representation |
| --- | --- |
| `Long customerId` | `<result>` for a foreign key value |
| `CustomerView customer` | `<association>` for one related object |
| `List<OrderLineView> lines` | `<collection>` for multiple objects |

`association` fits one-to-one or many-to-one relationships from the perspective of the object being mapped. A customer can have many orders, yet each `OrderView.customer` in this model receives at most one customer.

An outer collection on the Mapper method is a separate matter. `List<OrderView>` can contain many orders, and each element still has one `customer` association.

## 3. Two ways to supply data for association

MyBatis supports two main approaches:

```text
Nested results
    SQL join returns parent and child data in the same ResultSet
        → resultMap splits columns and builds nested objects

Nested select
    Outer SQL returns parent data and reference key
        → association invokes another statement to fetch the child object
```

| Criterion | Nested results | Nested select |
| --- | --- | --- |
| Child data source | Columns in the same ResultSet | Result of another query |
| Notable configuration | `resultMap` or inline child mapping | `select` and `column` |
| Query count | Can fetch in a single join statement | Can grow with the number of objects needing the relation |
| What to control | Aliases, identifiers, join row count | Passed parameters, fetch timing, query count |

No single approach is optimal for every scenario. First determine whether the reader always needs the child object, how large the data is, and how many parent objects one call returns.

## 4. Complete example with join data

### 4.1. Schema and data

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    customer_id BIGINT,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

```sql
INSERT INTO customer (id, full_name, email, status)
VALUES (20, 'Nguyễn An', 'an.nguyen@example.test', 'ACTIVE');

INSERT INTO purchase_order (id, order_number, status, customer_id)
VALUES (100, 'ORD-100', 'PAID', 20);

INSERT INTO purchase_order (id, order_number, status, customer_id)
VALUES (101, 'ORD-101', 'DRAFT', NULL);
```

The customer relationship in the example is optional to illustrate `NULL` handling. Real applications may require every order to have a customer and enforce tighter constraints.

### 4.2. JavaBean for customer

```java
package com.example.order;

public class CustomerView {
    private Long id;
    private String fullName;
    private String email;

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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 4.3. JavaBean for order

```java
package com.example.order;

public class OrderView {
    private Long id;
    private String orderNumber;
    private String status;
    private CustomerView customer;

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

    public CustomerView getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerView customer) {
        this.customer = customer;
    }
}
```

Both classes have writable properties so MyBatis can instantiate and populate them. Callers do not need to call `new CustomerView()` before executing this join query; nested mapping is responsible for building the child object when matching data exists.

### 4.4. Mapper interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);
}
```

### 4.5. Mapper XML with a child resultMap

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="customerViewMap"
               type="com.example.order.CustomerView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="fullName" column="full_name" />
        <result property="email" column="email" />
    </resultMap>

    <resultMap id="orderViewMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="status" column="order_status" />

        <association property="customer"
                     resultMap="customerViewMap"
                     columnPrefix="cust_"
                     notNullColumn="id" />
    </resultMap>

    <select id="findById" resultMap="orderViewMap">
        SELECT
            po.id AS order_id,
            po.order_number AS order_number,
            po.status AS order_status,
            c.id AS cust_id,
            c.full_name AS cust_full_name,
            c.email AS cust_email
        FROM purchase_order po
        LEFT JOIN customer c
            ON c.id = po.customer_id
        WHERE po.id = #{id}
    </select>

</mapper>
```

## 5. Reading the configuration along the data flow

### 5.1. The property attribute on association

```xml
property="customer"
```

is the property name on `OrderView`. It is not a table name, SQL alias, or statement name.

When building the result, MyBatis assigns a `CustomerView` to `OrderView.customer`.

### 5.2. resultMap specifies how to create the child object

```xml
resultMap="customerViewMap"
```

references the configuration describing `CustomerView`. The child map declares `type` and the corresponding `column`–`property` pairs.

By separating the child map, other queries needing the same customer shape can reuse it, provided the label contract and data semantics fit.

### 5.3. columnPrefix namespaces result labels

The child map uses relative names:

```text
id
full_name
email
```

When the association specifies `columnPrefix="cust_"`, the actual labels read are:

```text
cust_id        → customer.id
cust_full_name → customer.fullName
cust_email     → customer.email
```

`columnPrefix` does not rewrite SQL or automatically add aliases. The `SELECT` statement must expose those exact labels.

Do not write `column="cust_id"` inside the child map and also pass `columnPrefix="cust_"` as if duplicate prefixes will cancel out. Consistently use relative names in reusable child maps.

### 5.4. Parent and child ids have separate scopes

`order_id` identifies the order, while `cust_id` identifies the customer in the nested structure. Declaring `<id>` helps MyBatis recognize objects when processing complex results.

Do not use the same `id` label for both and expect association to figure out which table each column came from. `resultMap.column` reads column names/labels in the result; it does not interpret expressions like `po.id` or `c.id`.

## 6. Optional relationships and notNullColumn

### 6.1. LEFT JOIN preserves the parent when the child is absent

For order `101`, columns `cust_id`, `cust_full_name`, and `cust_email` are `NULL`. Desired contract:

```text
OrderView
    id = 101
    orderNumber = ORD-101
    status = DRAFT
    customer = null
```

A `CustomerView` with id `0` or all blank fields does not represent a real customer.

### 6.2. Presence condition for the child object

```xml
notNullColumn="id"
```

inside an association with prefix `cust_` checks the corresponding identifier column `cust_id`. This explicitly declares that customer-identifying data must exist for the child object to be created by this mapping.

When multiple columns are listed in `notNullColumn`, the presence condition checks whether at least one column in the list is non-null. For models with a clear identifier key, checking the key column is usually clearer than checking name or email.

### 6.3. Do not erase the NULL signal

Writing:

```sql
COALESCE(c.id, 0) AS cust_id
```

turns an absent relationship into a fake id value. If the configuration checks `cust_id` to decide whether to instantiate the child object, that transformation breaks the contract.

Normalize `NULL` only when business semantics permit. For the identifier of an optional relationship, preserving `NULL` expresses absence much more clearly.

### 6.4. WHERE conditions can alter LEFT JOIN semantics

For example:

```sql
FROM purchase_order po
LEFT JOIN customer c
    ON c.id = po.customer_id
WHERE c.status = 'ACTIVE'
```

the `WHERE` condition filters out rows with no customer because `c.status` is `NULL`. If the goal is to keep all orders and only attach active customers, the condition likely belongs in the `ON` clause:

```sql
FROM purchase_order po
LEFT JOIN customer c
    ON c.id = po.customer_id
   AND c.status = 'ACTIVE'
```

The two approaches have different meanings. Association will not restore parent objects already filtered out by SQL.

## 7. Declaring association inline inside resultMap

When a child mapping is short and used in only one place, it can be declared inline instead of referencing a separate map:

```xml
<association property="customer"
             javaType="com.example.order.CustomerView"
             notNullColumn="cust_id">
    <id property="id" column="cust_id" />
    <result property="fullName" column="cust_full_name" />
    <result property="email" column="cust_email" />
</association>
```

This is an alternative to the association using `resultMap` and `columnPrefix` in the previous example. Here, each `column` already includes the prefix, so do not add `columnPrefix="cust_"`.

`javaType` specifies the child object's class. MyBatis can infer the type in clear JavaBean structures, but declaring it explicitly keeps the example readable.

Choose the declaration style based on reuse:

- Declare inline when the mapping is short and has a single owner.
- Extract a resultMap when it needs reuse, multiple roles, or complex child structures.
- Avoid extracting too many tiny maps that force readers to jump between places to understand a simple structure.

## 8. Nested select: fetching the child object with another statement

Another approach is having the outer query read only order data plus the foreign key. Association passes that key as a parameter to a customer query.

Keep `customerViewMap` from the previous section, and use this alternative configuration:

```xml
<resultMap id="orderWithCustomerSelectMap"
           type="com.example.order.OrderView"
           autoMapping="false">
    <id property="id" column="order_id" />
    <result property="orderNumber" column="order_number" />
    <result property="status" column="order_status" />

    <association property="customer"
                 column="customer_id"
                 select="selectCustomerById"
                 fetchType="eager" />
</resultMap>

<select id="findById" resultMap="orderWithCustomerSelectMap">
    SELECT
        po.id AS order_id,
        po.order_number AS order_number,
        po.status AS order_status,
        po.customer_id AS customer_id
    FROM purchase_order po
    WHERE po.id = #{id}
</select>

<select id="selectCustomerById"
        parameterType="java.lang.Long"
        resultMap="customerViewMap">
    SELECT
        id,
        full_name,
        email
    FROM customer
    WHERE id = #{id}
</select>
```

This is an alternative to the join-based `findById` statement; do not declare two statements with the same id simultaneously.

Differences to read carefully:

| Attribute | In the nested select example |
| --- | --- |
| `property="customer"` | Target property receiving the customer object |
| `column="customer_id"` | Column from the outer result used as input to the child query |
| `select="selectCustomerById"` | Statement fetching customer data |
| `fetchType="eager"` | Requests eager loading for this association |

Here `column` is not a property name inside `CustomerView`. It is a column from the outer result used to prepare the parameter for the child statement.

The child statement may be used purely internally by the association; there is no requirement to expose a separate public method on the interface for every referenced statement.

When the foreign key is `NULL`, there is no customer to look up for that key under this contract. Verify that the `customer` property retains its absent state instead of being replaced by a default object.

### 8.1. Passing multiple key components

If the child query needs a composite key, `column` can specify multiple input values:

```xml
<association property="customer"
             column="{tenantId=tenant_id, customerId=customer_id}"
             select="selectCustomerByTenantAndId" />
```

The child statement then uses parameters named `#{tenantId}` and `#{customerId}`. This example assumes the outer result has those columns and the schema uses tenant-scoped identifiers.

Do not pass only part of the key when the model requires multiple components to identify a customer uniquely.

## 9. N+1, lazy loading, and session lifecycle

### 9.1. Why can nested select increase query count?

If an outer query returns 100 orders and each order needs a different customer, eagerly loading each association can lead to one outer query plus many child queries—commonly called the N+1 problem.

Actual query counts also depend on data, caching, and loading mode. Multiple orders referencing the same customer can benefit from appropriate caching; do not claim every case always executes exactly N+1 SQL statements.

### 9.2. Lazy loading changes timing, not total work

MyBatis supports lazy loading for appropriate mappings. If `fetchType="lazy"` is selected, fetching the related data can be deferred until the object is accessed via proxies and related settings.

This helps when many relationships go unused. However, if the caller ends up accessing every customer, the total query cost must still be evaluated.

Make sure the `SqlSession`/transaction lifecycle and actions that trigger loading—including serializing objects into responses—are well understood. Do not let a change at the serialization step unintentionally trigger a cascade of queries never anticipated by the read contract.

### 9.3. Choosing a strategy by need

| Need | Approach to consider |
| --- | --- |
| Always display customer for every order in a list | Join with nested results or an appropriate batch-fetch approach |
| Relationship needed only occasionally, large child data | Nested select/lazy loading if lifecycle and cost fit |
| Many parents share a subset of children | Batch-fetching by key set and explicit assembly may fit |
| Need consistent snapshot across multiple queries | Appropriate transaction design and isolation level |

Do not use association as an excuse to ignore SQL. The same object structure can be produced by query strategies with vastly different costs.

## 10. Extending to multiple associations or multiple levels

### 10.1. Same child type in multiple roles

An order can have a buyer and a recipient, both using the same `CustomerView` shape:

```xml
<association property="buyer"
             resultMap="customerViewMap"
             columnPrefix="buyer_"
             notNullColumn="id" />

<association property="recipient"
             resultMap="customerViewMap"
             columnPrefix="recipient_"
             notNullColumn="id" />
```

This extended example assumes the DTO has the corresponding properties and SQL returns all labels per role. Each association uses its own label namespace; sharing a resultMap does not mean sharing labels in the same ResultSet.

### 10.2. A child object that itself has a child object

If `CustomerView` has an `address`, you can configure another association inside the customer map. When stacking multiple prefix levels, full column names must match how prefixes concatenate across levels.

For example, an outer prefix `cust_` and an address prefix `address_` can produce labels such as `cust_address_id`. Write out a full table of labels before writing SQL to avoid having each map look right in isolation yet fail to match columns when combined.

Only expand the object graph as deep as the use case requires. A list screen does not need to load customer, address, region, and deeper relationships simply because the Java model allows representing them.

## 11. What does association NOT do?

### 11.1. Does not generate joins

Declaring `association` with nested results does not make MyBatis add tables to SQL. The query must return all columns needed for the child object.

### 11.2. Does not pick one row when data has multiple candidates

If a relationship is modeled as a single object yet the SQL join produces multiple distinct child rows for one parent, association is not an instruction to "pick the latest record."

Constrain the data or SQL to uniquely identify the single related row per business rules. If the relationship genuinely has multiple elements, `collection` may be needed.

### 11.3. Does not cascade writes

`association` in a resultMap describes how to read and construct objects. It does not insert or update customers when calling an order write Mapper, and provides no write-cascading behavior from this configuration alone.

### 11.4. Does not replace schema constraints

Foreign keys and many-to-one contracts must be designed at the data layer if required by the application. A resultMap does not create foreign keys or enforce uniqueness on joined tables.

## 12. Verifying nested structures

The following snippets are practice guidelines, assuming data and a test framework are set up.

### 12.1. With a customer

```java
OrderView order = mapper.findById(100L);

assertNotNull(order);
assertEquals(Long.valueOf(100L), order.getId());
assertEquals("ORD-100", order.getOrderNumber());
assertEquals("PAID", order.getStatus());

assertNotNull(order.getCustomer());
assertEquals(Long.valueOf(20L), order.getCustomer().getId());
assertEquals("Nguyễn An", order.getCustomer().getFullName());
assertEquals("an.nguyen@example.test", order.getCustomer().getEmail());
```

Using distinct parent and child ids helps detect swapped labels. Do not check only `order.getCustomer() != null`, as a child object might be created with wrong properties populated.

### 12.2. Without a customer

```java
OrderView order = mapper.findById(101L);

assertNotNull(order);
assertEquals(Long.valueOf(101L), order.getId());
assertNull(order.getCustomer());
```

### 12.3. Without an order

```java
assertNull(mapper.findById(999L));
```

For a single-object query method like this example, a missing parent row is a different case from an existing parent row whose optional association is absent.

### 12.4. Checking query count when choosing nested select

If list performance depends on query count, observe executed SQL in an integration test with representative data. Verify the state of caching/sessions and which relationships are actually accessed.

A test with only one order will not expose the cost of fetching relationships for hundreds of orders. Conversely, counting SQL statements without verifying data does not confirm the association mapped properly.

## 13. Practice exercises

### Exercise 1: building an employee–department relationship

Given `EmployeeView` with `id`, `fullName`, and `DepartmentView department`. Write:

1. The JavaBean for the department object.
2. The child resultMap and association in the employee map.
3. The SQL join query with non-conflicting aliases.
4. Expected behavior when an employee does not belong to a department yet.

### Exercise 2: switching from join to nested select

Using the order example in this lesson, replace the join approach with a separate statement fetching the customer. Point out the roles of `column` and `select` in the association, and explain when this approach can sharply increase query counts.

### Exercise 3: fixing a prefix mistake

A child map uses column `cust_id`, while the association also declares `columnPrefix="cust_"`. Fix it so the child map uses relative names and list the SQL aliases that must be returned.

### Exercise 4: evaluating the real relationship

An employee has multiple shipping addresses, yet the DTO only has `AddressView address`. Determine whether to select one address according to a business rule or switch to a collection. Why doesn't `association` automatically decide which address is primary?

## 14. Takeaways

`association` maps a single related object property. With nested results, a SQL join returns child data in the same ResultSet; with nested select, another statement fetches child data using keys from the outer result.

Keep column labels unique, identifiers accurate, and `NULL` semantics clear. Choose the relationship-fetching strategy based on read needs, then verify both the data structure and query counts whenever performance matters to the application.
