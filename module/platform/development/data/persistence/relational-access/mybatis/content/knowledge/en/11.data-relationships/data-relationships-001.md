# Mapping One-to-One and One-to-Many Relationships

Relational data is stored as rows across multiple tables, whereas a Java application often wants to read a structure with nested objects and child lists. MyBatis bridges these two shapes using SQL that you write and a `resultMap` that describes how to build the objects.

For a relationship with a single related object, use `association`. For a relationship with multiple related elements, use `collection`. These two elements do not create database constraints and do not decide which query to run on their own; they describe how results are mapped back to Java.

This lesson opens the **Data Relationships** chapter of the **MYBATIS** module. We will go from one-to-one and one-to-many schemas to Mappers, SQL JOINs, `resultMap`, nested queries, transactions, and testing. The goal is to keep SQL authoring under your control while keeping parameter and result mapping consistent, and controlling query count and read payload size.

## 1. Distinguishing Schema Relationships from Java Shapes

For example:

```text
Customer
├── One extended profile, which may not have been created yet
└── Many orders, which may have no orders yet
```

On the Java side:

```java
private ProfileView profile;
private List<OrderSummary> orders;
```

On the MyBatis side:

```xml
<association property="profile" .../>
<collection property="orders" .../>
```

On the database side, constraints are what enforce valid relationship cardinality:

- A foreign key ensures the referenced value points to a matching parent row.
- A unique key or primary key on the foreign key can limit each parent to at most one profile row.
- A non-unique foreign key on the order table allows one customer to have multiple orders.

`association` does not automatically turn a table with multiple rows for the same customer into a one-to-one relationship. If the data or SQL violates that assumption, the result can be ambiguous or break the contract.

## 2. One-to-One Is Not Just a Foreign Key

Suppose the profile table only has:

```sql
customer_id BIGINT REFERENCES customer(id)
```

Without an appropriate unique constraint, multiple profile rows can still reference the same customer. This alone is not enough to guarantee each customer has at most one profile.

In this lesson's example, the profile table uses a shared primary key with the customer:

```sql
CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY,
    phone VARCHAR(30) NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
```

Because `customer_id` is the primary key, a customer cannot have two profile rows with that same key.

However, this constraint does not require every customer to have a profile. The relationship from customer to profile is **zero or one**, usually represented by `profile == null` when no profile exists yet.

Distinguish between:

```text
At most one profile: enforced by an appropriate unique key/primary key
Required profile: also requires a corresponding data and business policy
```

## 3. Complete Schema and Data

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY,
    phone VARCHAR(30) NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE INDEX idx_purchase_order_customer
    ON purchase_order(customer_id);
```

Relationship diagram:

```mermaid
erDiagram
    CUSTOMER ||--o| CUSTOMER_PROFILE : has
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    CUSTOMER {
        bigint id PK
        varchar name
    }
    CUSTOMER_PROFILE {
        bigint customer_id PK,FK
        varchar phone
    }
    PURCHASE_ORDER {
        bigint id PK
        bigint customer_id FK
        decimal total_amount
    }
```

Practice data:

```sql
INSERT INTO customer (id, name)
VALUES (101, 'Nguyễn Linh');

INSERT INTO customer (id, name)
VALUES (102, 'Trần An');

INSERT INTO customer (id, name)
VALUES (103, 'Lê Bình');

INSERT INTO customer_profile (customer_id, phone)
VALUES (101, '0901000001');

INSERT INTO customer_profile (customer_id, phone)
VALUES (103, NULL);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1001, 101, 100.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1002, 101, 150.00);

INSERT INTO purchase_order (id, customer_id, total_amount)
VALUES (1003, 103, 250.00);
```

Cases created:

| Customer | Profile | Orders |
| --- | --- | --- |
| `101` | Has profile and phone number | Two orders |
| `102` | No profile yet | No orders yet |
| `103` | Has profile but phone number is null | One order |

Customer `103` helps distinguish "has no profile" from "has a profile, but one attribute has no value yet".

## 4. Java Models for Read Results

### 4.1. Profile

```java
package com.example.customer;

public class ProfileView {
    private Long customerId;
    private String phone;

    public ProfileView() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }
}
```

### 4.2. Single Order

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

### 4.3. Customer Containing One Object and One Collection of Elements

```java
package com.example.customer;

import java.util.ArrayList;
import java.util.List;

public class CustomerDetail {
    private Long id;
    private String name;
    private ProfileView profile;
    private List<OrderSummary> orders = new ArrayList<>();

    public CustomerDetail() {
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

    public ProfileView getProfile() {
        return profile;
    }

    public void setProfile(ProfileView profile) {
        this.profile = profile;
    }

    public List<OrderSummary> getOrders() {
        return orders;
    }

    public void setOrders(List<OrderSummary> orders) {
        this.orders = orders;
    }
}
```

This is a read model tailored to query needs, not a requirement to mirror the entire schema into a single Java graph. A screen that only needs the name and total order count can use a smaller projection.

## 5. Writing JOINs with Clear Column Labels

```sql
SELECT c.id AS customer_id,
       c.name AS customer_name,
       p.customer_id AS profile_customer_id,
       p.phone AS profile_phone,
       o.id AS order_id,
       o.total_amount AS order_total_amount
FROM customer c
LEFT JOIN customer_profile p ON p.customer_id = c.id
LEFT JOIN purchase_order o ON o.customer_id = c.id
ORDER BY c.id, o.id;
```

Conceptual result:

| Customer | Profile ID | Phone | Order ID |
| --- | --- | --- | --- |
| 101 | 101 | 0901000001 | 1001 |
| 101 | 101 | 0901000001 | 1002 |
| 102 | `NULL` | `NULL` | `NULL` |
| 103 | 103 | `NULL` | 1003 |

There are four SQL rows but only three customers. Customer `101`'s profile information repeats because that customer has two orders.

Aliases distinguish the role of each ID. Do not use columns with the same `id` label and expect SQL table names alone to tell MyBatis which object each piece of data belongs to.

`LEFT JOIN` preserves customers without child relationships. Switching to `INNER JOIN` changes the meaning of the result set, not just the syntax.

## 6. Mapping One-to-One with `association` and One-to-Many with `collection`

Mapper:

```java
package com.example.customer;

import java.util.List;

public interface CustomerMapper {
    List<CustomerDetail> findAllDetails();
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerDetailResult"
               type="com.example.customer.CustomerDetail"
               autoMapping="false">
        <id column="customer_id" property="id"/>
        <result column="customer_name" property="name"/>

        <association property="profile"
                     javaType="com.example.customer.ProfileView"
                     notNullColumn="profile_customer_id"
                     autoMapping="false">
            <id column="profile_customer_id" property="customerId"/>
            <result column="profile_phone" property="phone"/>
        </association>

        <collection property="orders"
                    ofType="com.example.customer.OrderSummary"
                    notNullColumn="order_id"
                    autoMapping="false">
            <id column="order_id" property="id"/>
            <result column="order_total_amount" property="totalAmount"/>
        </collection>
    </resultMap>

    <select id="findAllDetails"
            resultMap="customerDetailResult">
        SELECT c.id AS customer_id,
               c.name AS customer_name,
               p.customer_id AS profile_customer_id,
               p.phone AS profile_phone,
               o.id AS order_id,
               o.total_amount AS order_total_amount
        FROM customer c
        LEFT JOIN customer_profile p ON p.customer_id = c.id
        LEFT JOIN purchase_order o ON o.customer_id = c.id
        ORDER BY c.id, o.id
    </select>
</mapper>
```

Main roles:

| Declaration | Meaning |
| --- | --- |
| `resultMap.type` | Root customer type |
| `association.property` | Property holding a single related object |
| `association.javaType` | Type of the related object when it needs to be specified explicitly |
| `collection.property` | Property holding a collection of elements |
| `collection.ofType` | Type of a single element in the collection |
| `<id>` at each level | Object identifier at that mapping level |

The outermost `List<CustomerDetail>` is declared as the Mapper return type. It is distinct from `orders` inside each customer.

## 7. How Does MyBatis Build the Graph?

For the first two rows:

```text
Row 1
customer_id = 101
profile_customer_id = 101
order_id = 1001

Row 2
customer_id = 101
profile_customer_id = 101
order_id = 1002
```

Identifiers give MyBatis the information to recognize the same customer and the same profile again while adding two distinct orders.

Expected result:

```text
CustomerDetail 101
├── name = Nguyễn Linh
├── profile
│   ├── customerId = 101
│   └── phone = 0901000001
└── orders
    ├── OrderSummary 1001
    └── OrderSummary 1002
```

Do not use customer name or total amount as an identifier instead of a key if those values can collide.

MyBatis has a mechanism to infer result keys when `<id>` is not declared, but with nested result mapping, explicit identifiers make the contract clear and avoid relying on unsuitable columns.

For composite keys, declare all components needed to distinguish objects. A `customer_id` that is only unique within one tenant is not a complete identifier for queries spanning multiple tenants.

## 8. Distinguishing a Missing Object from a Null Attribute

For customer `102`:

```text
profile_customer_id = NULL
profile_phone = NULL
```

so:

```text
profile = null
orders = []
```

For customer `103`:

```text
profile_customer_id = 103
profile_phone = NULL
```

so:

```text
profile != null
profile.customerId = 103
profile.phone = null
```

That is why `notNullColumn` for the profile uses the key `profile_customer_id`, rather than `profile_phone`, which can be null even when the profile exists.

For the collection, `notNullColumn="order_id"` avoids adding an all-null child element for customers who have no orders yet.

Do not use `COALESCE` to replace a null child ID with `0` just to make other fields less null. A surrogate value in an identifier column can cause the mapping or business code to mistakenly assume the relationship exists.

## 9. Extracting Child resultMaps for Reuse

When profiles or orders are read across multiple queries, you can extract child mappings and use `columnPrefix`.

Example for the profile part:

```xml
<resultMap id="profileResult"
           type="com.example.customer.ProfileView"
           autoMapping="false">
    <id column="customer_id" property="customerId"/>
    <result column="phone" property="phone"/>
</resultMap>
```

In the parent resultMap:

```xml
<association property="profile"
             resultMap="profileResult"
             columnPrefix="profile_"
             notNullColumn="customer_id"/>
```

The effective labels are:

```text
customer_id + profile_ -> profile_customer_id
phone + profile_       -> profile_phone
```

The prefix is prepended to the relative column names of the child mapping. It does not write aliases into SQL automatically; the projection must still provide those labels.

The same mechanism works for `<collection>` referencing an element resultMap. Do not write the prefix in both the child column names and the reference site if doing so causes the prefix to be duplicated.

## 10. Nested Queries as an Alternative

Instead of JOINing all data in a single ResultSet, you can fetch customers first and then use other statements to load each relationship.

Example of another resultMap in the same namespace:

```xml
<resultMap id="customerDetailBySelect"
           type="com.example.customer.CustomerDetail"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="customer_name" property="name"/>

    <association property="profile"
                 column="{customerId=customer_id}"
                 select="selectProfile"
                 fetchType="eager"/>

    <collection property="orders"
                column="{customerId=customer_id}"
                select="selectOrders"
                fetchType="eager"/>
</resultMap>

<select id="findAllDetailsBySelect"
        resultMap="customerDetailBySelect">
    SELECT id AS customer_id, name AS customer_name
    FROM customer
    ORDER BY id
</select>

<select id="selectProfile"
        parameterType="map"
        resultType="com.example.customer.ProfileView">
    SELECT customer_id AS customerId, phone
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>

<select id="selectOrders"
        parameterType="map"
        resultType="com.example.customer.OrderSummary">
    SELECT id, total_amount AS totalAmount
    FROM purchase_order
    WHERE customer_id = #{customerId}
    ORDER BY id
</select>
```

The Mapper can add:

```java
List<CustomerDetail> findAllDetailsBySelect();
```

`column="{customerId=customer_id}"` passes the parent row's column value as a parameter named `customerId` to the child statement.

Do not confuse `column` in a nested select with an `<id>` of the child object. Here it describes the input to another query.

The child statement of a collection still uses `OrderSummary` as the result type of each element. It does not declare `resultType="List"`.

## 11. Choosing Between JOIN, Nested Select, and Batch Loading

| Read approach | Best fit | Cost to manage |
| --- | --- | --- |
| JOIN and nested resultMap | Full graph needed, moderate relationship sizes | Repeated parent columns, row count grows with children |
| Eager nested select | Clearly separated child queries, relationships needed immediately | Can cause N+1 |
| Lazy nested select | Only some paths access the relationship | Queries triggered on access, session lifecycle |
| Load parents then batch-load children | Parent page has many objects, want to avoid N separate queries | Requires explicit grouping and assignment of results |

With N customers and two eager relationships via nested select, a common cost pattern is one parent query plus two queries per customer. Caching and parameter data can affect actual execution counts, but you should not assume caching will hide design costs.

Lazy loading only defers; it does not automatically batch individual queries into a batch query. Accessing a collection, serializing objects, or logging can trigger data loading depending on the actual proxy configuration and triggers.

When batch loading, a design can:

1. Fetch the page of customers.
2. Fetch profiles for the set of customer IDs.
3. Fetch orders for the set of customer IDs.
4. Group and assign them to the right parent objects.

You need to handle empty ID lists and DBMS parameter limits. This is an intentionally implemented strategy, not automatic behavior of `<collection select="...">`.

## 12. Pagination and Multiple One-to-Many Relationships

### 12.1. Paginating by the Right Unit

If you limit the row count of a JOIN query directly, one customer with many orders can occupy multiple rows. A page may end up with fewer customers or only a partial child collection.

If the goal is a page of customers, design the query to select the parent page first and then fetch the required relationships, using a derived query/CTE suited to the DBMS or controlled separate queries.

The total count used for pagination must also count customers, rather than accidentally counting joined rows.

### 12.2. Joining Multiple Child Sets Can Multiply Rows

A customer with two orders and three tags can produce six row combinations if both one-to-many relationships are joined in a single statement.

Appropriate `<id>` declarations help identify elements when building the graph, but they do not eliminate the cost of rows processed and transferred by the database.

If you only need order counts or total amounts, an aggregate projection may be more suitable than loading the entire graph and computing in Java.

## 13. Filter Conditions Must Match Returned Relationship Semantics

With `LEFT JOIN`, a child condition placed in `WHERE` can filter out parents without children:

```sql
WHERE o.total_amount > 100
```

If the requirement is to keep all customers but only include matching orders in the collection, the condition needs to be designed for that goal in the JOIN or child query.

Another requirement is "only fetch customers who have at least one order over 100, but return all of their orders". That is not the same as "the collection only contains orders over 100". You may need `EXISTS` to filter parents and a separate path to fetch all children.

Determine whether `orders` represents all orders or only a filtered subset. Property names and caller contracts should reflect that, avoiding an incomplete collection being treated as the complete history.

## 14. Transactions and Write Operations Do Not Follow the Graph Automatically

`association` and `collection` declarations primarily describe how results are read. They do not automatically generate cascade inserts/updates/deletes or persist changes made on child objects.

For example, modifying:

```java
customer.getOrders().add(newOrder);
```

does not automatically emit an `INSERT` just because `orders` is declared with `<collection>`. The application must call the correspondingly designed write statements.

If adding a customer, profile, and orders in the same business operation, manage transactions so that operations requiring atomicity commit or roll back together. When parent keys are generated by the database, you must obtain the key before using it as a foreign key in child statements.

With multi-query reads, the consistency level across reads depends on the transaction and isolation level. A read annotation alone does not guarantee that every DBMS will always provide the same snapshot under every configuration.

In Spring Boot, Mappers must use the right DataSource and transaction manager. With lazy loading, you should finish loading or convert to DTOs within a properly managed session/transaction scope rather than relying on an already closed session.

## 15. Testing Both Structure and Data

With the baseline fixture, the JUnit assertions can be:

```java
List<CustomerDetail> customers = mapper.findAllDetails();

assertEquals(3, customers.size());

CustomerDetail linh = customers.get(0);
assertEquals(Long.valueOf(101L), linh.getId());
assertNotNull(linh.getProfile());
assertEquals(Long.valueOf(101L), linh.getProfile().getCustomerId());
assertEquals("0901000001", linh.getProfile().getPhone());
assertEquals(2, linh.getOrders().size());
assertEquals(Long.valueOf(1001L), linh.getOrders().get(0).getId());
assertEquals(Long.valueOf(1002L), linh.getOrders().get(1).getId());

CustomerDetail an = customers.get(1);
assertEquals(Long.valueOf(102L), an.getId());
assertNull(an.getProfile());
assertNotNull(an.getOrders());
assertTrue(an.getOrders().isEmpty());

CustomerDetail binh = customers.get(2);
assertEquals(Long.valueOf(103L), binh.getId());
assertNotNull(binh.getProfile());
assertEquals(Long.valueOf(103L), binh.getProfile().getCustomerId());
assertNull(binh.getProfile().getPhone());
assertEquals(1, binh.getOrders().size());
```

This check requires the fixture, a real Mapper, JUnit, and a configured `SqlSession` lifecycle or Spring context. Positional checks rely on the `ORDER BY` in the sample SQL.

Other valuable cases:

- No customers: root list is empty.
- Multiple customers with the same name but different IDs.
- Two children with different IDs but identical display values.
- Nullable data in a child object that is still present.
- Composite keys in a multi-tenant model.
- Pagination without splitting a child collection mid-way.
- Nested select staying within its read query budget.

Mocking the Mapper does not test SQL, identifiers, or `notNullColumn`. Only integration tests prove the graph is built properly through MyBatis and JDBC.

## 16. Common Pitfalls

| Symptom | What to check |
| --- | --- |
| A customer is duplicated in the root list | Parent identifier, aliases, and nested resultMap structure |
| Profile is non-null when it does not actually exist | Presence column, replacement values in SQL, and `notNullColumn` |
| Profile disappears when only the phone number is null | Using a nullable business column as the presence check |
| Collection has an all-null element | `LEFT JOIN` and child presence condition |
| Children are missing or wrongly merged | Child ID, composite key, and projection |
| SQL returns multiple profiles for the same customer | Schema constraints or JOIN condition not enforcing one-to-one |
| Loading a list triggers many queries | Eager nested select or accessing multiple lazy relationships |
| Page has fewer parents than expected | Paginating on joined rows instead of parent objects |
| Modifying the Java graph leaves the database unchanged | Corresponding write statements were not called |

Caching does not fix a broken mapping or a schema missing constraints. A `TypeHandler` can handle type conversion for a column, but it does not replace relationship descriptions and object identifiers.

## 17. Practice Exercises

1. Create a schema with a profile using a shared primary key and an order table with a non-unique foreign key.
2. Write a SQL JOIN with distinct aliases for each level.
3. Create a resultMap using `association` for the profile and `collection` for orders.
4. Verify that the three customers have the exact structure matching the fixture.
5. Extract a child resultMap for reuse with `columnPrefix`.
6. Write a nested select version and observe the actual number of queries.
7. Try an order filter condition, noting explicitly whether you are filtering parents or elements inside the collection.
8. Describe how to insert a customer along with a profile and orders in a single transaction, specifying which write statements need to be called.

You have completed this lesson when you can distinguish relationship constraints in the schema, Java object shapes, and the SQL strategies used to load the data.

## 18. Key Takeaways

- One-to-one requires an appropriate unique constraint, not just a foreign key.
- `association` maps a single object; `collection` maps a set of elements inside a parent.
- Aliases and `<id>` elements at each level allow the graph to be built accurately from JOIN rows.
- Use a reliable presence column to distinguish a missing child from a child with null attributes.
- JOIN, nested select, and batch loading have different costs; lazy loading only defers reads.
- Pagination and filtering must match the right unit and the intended completeness of the returned relationship.
- Read mappings do not automatically perform write cascades; the application remains in control of SQL and transactions.
- Tests should verify parent count, child count, identifiers, and data for each critical relationship.
