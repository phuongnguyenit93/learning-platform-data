# Avoiding Duplicate Column Labels in Multi-Table Queries

In MYBATIS, the application takes ownership of writing SQL and declaring how results map to Java objects. When querying multiple tables, common columns like `id`, `status`, `name`, and `created_at` easily appear multiple times. The SQL query may be valid, yet the result set carries duplicate labels so mapping no longer clearly expresses which object each piece of data belongs to.

This lesson belongs to the **Result Mapping** chapter and focuses on designing unique column labels and using `resultMap` and `columnPrefix` for roles in a join. Mastering this helps write consistent Mappers, test results intentionally, and continue using dynamic SQL, `SqlSession`, or Spring Boot integration without depending on how a driver resolves duplicate labels.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish unambiguous column references in SQL from non-duplicate column labels in results.
- Explain why table aliases alone are not enough to solve duplicate labels.
- Name aliases according to object or domain role.
- Map flat results and `association` results without contention on `id` and `status` columns.
- Use `columnPrefix` to reuse a single `resultMap` across multiple roles.
- Verify both mapped values and absent related rows under `LEFT JOIN`.

## 2. Unambiguous SQL Can Still Return Duplicate Labels

Consider the query:

```sql
SELECT
    po.id,
    po.status,
    buyer.id,
    buyer.status
FROM purchase_order po
JOIN trading_party buyer
    ON buyer.id = po.buyer_id;
```

In SQL, `po.id` and `buyer.id` are two unambiguous source expressions. The database knows where to fetch each column.

However, in the result set's metadata, the column labels can be:

```text
Position  Label
1         id
2         status
3         id
4         status
```

A mapping configuration reading `column="id"` fails to state whether it wants `po.id` or `buyer.id`. Do not rely on which column a driver prioritizes when accessing duplicate labels, nor reorder `SELECT` columns trying to pick the desired one.

### 2.1. Two kinds of aliases serve different roles

| Syntax | What does it solve? |
| --- | --- |
| `FROM purchase_order po` | Gives a short name to a table inside the SQL statement |
| `po.id` | Specifies which table the source column belongs to |
| `po.id AS order_id` | Sets the label for the column in the result |

More stable version:

```sql
SELECT
    po.id AS order_id,
    po.status AS order_status,
    buyer.id AS buyer_id,
    buyer.status AS buyer_status
FROM purchase_order po
JOIN trading_party buyer
    ON buyer.id = po.buyer_id;
```

The result publishes four distinct labels:

```text
order_id
order_status
buyer_id
buyer_status
```

Meaning is expressed by name, not position.

## 3. Common Sources of Duplicate Labels

### 3.1. `SELECT *` in a join

```sql
SELECT *
FROM purchase_order po
JOIN trading_party buyer
    ON buyer.id = po.buyer_id;
```

If both tables have `id` and `status`, the result set contains repeated labels. Adding a new column to one table can also alter the Mapper's result set even though the SQL in source code did not change.

Writing `SELECT po.*, buyer.*` carries the exact same label issue. Table qualifiers select the source; they do not automatically prefix result labels.

### 3.2. Two expressions given the same alias

```sql
SELECT
    po.id AS entity_id,
    buyer.id AS entity_id
```

Having `AS` is not enough. Aliases must reflect different roles and be unique within the active result contract.

### 3.3. The same table joined multiple times

An order has a buyer and a seller, both stored in `trading_party`:

```sql
FROM purchase_order po
LEFT JOIN trading_party buyer
    ON buyer.id = po.buyer_id
LEFT JOIN trading_party seller
    ON seller.id = po.seller_id
```

If you use `party_id` for both roles, the result remains ambiguous. Names like `buyer_id` and `seller_id` preserve meaning all the way to the Java DTO.

### 3.4. SQL fragments composed without convention

Two fragments that both expose `id`, `name`, and `status` may work individually yet collide when included into a single query. SQL reuse must consider the output label contract, not only whether source expressions are valid.

## 4. Example: An Order with Buyer and Seller

### 4.1. Illustrative schema

```sql
CREATE TABLE trading_party (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    buyer_id BIGINT,
    seller_id BIGINT,
    FOREIGN KEY (buyer_id) REFERENCES trading_party(id),
    FOREIGN KEY (seller_id) REFERENCES trading_party(id)
);
```

The model allows a role to be absent to illustrate `LEFT JOIN`. Whether constraints are required or optional in a production application must follow business rules.

Data for comparison:

```sql
INSERT INTO trading_party (id, display_name, status)
VALUES (20, 'Người mua An', 'ACTIVE');

INSERT INTO trading_party (id, display_name, status)
VALUES (30, 'Người bán Bình', 'SUSPENDED');

INSERT INTO purchase_order (id, status, buyer_id, seller_id)
VALUES (100, 'PAID', 20, 30);

INSERT INTO purchase_order (id, status, buyer_id, seller_id)
VALUES (101, 'DRAFT', 20, NULL);
```

IDs and statuses of each object are chosen to be distinct. If everything were `1` and `ACTIVE`, a swapped-column bug could go unnoticed in tests.

### 4.2. Java object shape

```text
OrderView
    orderId
    orderStatus
    buyer: PartyView
        id
        displayName
        status
    seller: PartyView
        id
        displayName
        status
```

`PartyView` class:

```java
package com.example.order;

public class PartyView {
    private Long id;
    private String displayName;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

`OrderView` class:

```java
package com.example.order;

public class OrderView {
    private Long orderId;
    private String orderStatus;
    private PartyView buyer;
    private PartyView seller;

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public String getOrderStatus() {
        return orderStatus;
    }

    public void setOrderStatus(String orderStatus) {
        this.orderStatus = orderStatus;
    }

    public PartyView getBuyer() {
        return buyer;
    }

    public void setBuyer(PartyView buyer) {
        this.buyer = buyer;
    }

    public PartyView getSeller() {
        return seller;
    }

    public void setSeller(PartyView seller) {
        this.seller = seller;
    }
}
```

## 5. Design the Label List Before Writing `resultMap`

Result contract for the example:

| Source expression | Result label | Java target |
| --- | --- | --- |
| `po.id` | `order_id` | `orderId` |
| `po.status` | `order_status` | `orderStatus` |
| `buyer.id` | `buyer_id` | `buyer.id` |
| `buyer.display_name` | `buyer_display_name` | `buyer.displayName` |
| `buyer.status` | `buyer_status` | `buyer.status` |
| `seller.id` | `seller_id` | `seller.id` |
| `seller.display_name` | `seller_display_name` | `seller.displayName` |
| `seller.status` | `seller_status` | `seller.status` |

SQL:

```sql
SELECT
    po.id AS order_id,
    po.status AS order_status,
    buyer.id AS buyer_id,
    buyer.display_name AS buyer_display_name,
    buyer.status AS buyer_status,
    seller.id AS seller_id,
    seller.display_name AS seller_display_name,
    seller.status AS seller_status
FROM purchase_order po
LEFT JOIN trading_party buyer
    ON buyer.id = po.buyer_id
LEFT JOIN trading_party seller
    ON seller.id = po.seller_id
WHERE po.id = ?;
```

The name `buyer_id` is taken from `buyer.id`, i.e., the joined table side. When no matching buyer row exists, this value can be `NULL` and accurately reflects that the child object is absent in the result.

Do not select both `po.buyer_id AS buyer_id` and `buyer.id AS buyer_id` simultaneously. Even though they normally share the same value when the join matches, two duplicate labels still exist. If you truly need both the foreign-key reference and the joined row's key, use two distinct labels such as `buyer_reference_id` and `buyer_id`.

## 6. Using `columnPrefix` to Reuse Child Object Mappings

Mapper interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="partyViewMap"
               type="com.example.order.PartyView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="status" column="status" />
    </resultMap>

    <resultMap id="orderViewMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="orderId" column="order_id" />
        <result property="orderStatus" column="order_status" />

        <association property="buyer"
                     resultMap="partyViewMap"
                     columnPrefix="buyer_"
                     notNullColumn="id" />

        <association property="seller"
                     resultMap="partyViewMap"
                     columnPrefix="seller_"
                     notNullColumn="id" />
    </resultMap>

    <select id="findById" resultMap="orderViewMap">
        SELECT
            po.id AS order_id,
            po.status AS order_status,
            buyer.id AS buyer_id,
            buyer.display_name AS buyer_display_name,
            buyer.status AS buyer_status,
            seller.id AS seller_id,
            seller.display_name AS seller_display_name,
            seller.status AS seller_status
        FROM purchase_order po
        LEFT JOIN trading_party buyer
            ON buyer.id = po.buyer_id
        LEFT JOIN trading_party seller
            ON seller.id = po.seller_id
        WHERE po.id = #{id}
    </select>

</mapper>
```

### 6.1. How prefixes combine with column names

`partyViewMap` declares relative names `id`, `display_name`, and `status`. When used for `buyer`:

```text
columnPrefix = buyer_

id           → buyer_id
display_name → buyer_display_name
status       → buyer_status
```

When used for `seller`:

```text
columnPrefix = seller_

id           → seller_id
display_name → seller_display_name
status       → seller_status
```

One `resultMap` is reused while each role keeps its own label namespace in the same `ResultSet`.

### 6.2. Prefixes do not automatically rename labels in SQL

`columnPrefix="buyer_"` tells MyBatis how to look up existing labels. It does not edit the `SELECT` clause to add aliases and does not turn a column named `id` into `buyer_id` on the database side.

If SQL still returns `buyer.id` labeled `id`, the prefix will not resolve the issue by itself. Both sides must be declared consistently.

### 6.3. Do not apply the prefix twice

With `columnPrefix="buyer_"`, the child `resultMap` uses:

```xml
<id property="id" column="id" />
```

If you change the column in the child `resultMap` to `buyer_id` while keeping the prefix, the configuration looks up a doubly prefixed name, breaking the intended relative contract.

Pick one clear approach: separate `resultMap`s with full names, or a reusable `resultMap` with relative names passed with `columnPrefix`.

### 6.4. `notNullColumn` for optional objects

In the example, `notNullColumn="id"` is used alongside each association's prefix. MyBatis checks the corresponding identifier column (`buyer_id`, `seller_id`) to decide whether the child object has present data.

Order `101` has no seller, so `seller` is expected to be `null`, not a fake `PartyView` with id `0` or empty fields.

Do not write `COALESCE(seller.id, 0) AS seller_id` just to avoid `NULL` if `NULL` accurately represents the absence of the relationship. Turning it into `0` removes the signal used to tell that the object does not exist.

## 7. Flat Results Also Need Role-Based Labels

Not every query needs nested objects. A flat DTO might contain:

```text
orderId
orderStatus
buyerId
buyerDisplayName
sellerId
sellerDisplayName
```

The `resultMap` then maps the full labels directly:

```xml
<resultMap id="orderSummaryMap"
           type="com.example.order.OrderSummary"
           autoMapping="false">
    <id property="orderId" column="order_id" />
    <result property="orderStatus" column="order_status" />
    <result property="buyerId" column="buyer_id" />
    <result property="buyerDisplayName" column="buyer_display_name" />
    <result property="sellerId" column="seller_id" />
    <result property="sellerDisplayName" column="seller_display_name" />
</resultMap>
```

The example assumes an `OrderSummary` class with matching writable properties. `columnPrefix` is unnecessary for individual flat `<result>` elements like above; it is especially useful when reusing nested mappings across roles.

Choosing a flat DTO or nested objects depends on the use case's data needs. Both require the same principle: every returned label must be clearly understood and free of contention with other labels.

## 8. Configurations That Do Not Automatically Fix Duplicate Labels

### 8.1. Putting table names in `resultMap.column`

```xml
<result property="orderId" column="po.id" />
```

is not a general way to pick a column from table alias `po`. `column` references a name/label in the result, not a new SQL expression evaluation.

Write `po.id AS order_id` and map `column="order_id"`.

### 8.2. Declaring multiple `id` tags both reading `id`

```xml
<id property="orderId" column="id" />
```

and inside the child object:

```xml
<id property="id" column="id" />
```

cannot specify two different sources if the result set has two duplicate `id` labels. The `<id>` tag identifies objects in the mapping; it does not disambiguate an ambiguous column label.

### 8.3. Enabling `mapUnderscoreToCamelCase`

The rule turning `buyer_id` into `buyerId` helps when labels are already properly designed. It does not turn two columns both named `id` into `buyerId` and `sellerId`.

### 8.4. Enabling broader auto-mapping

More auto-mapping does not tell MyBatis which of two identical labels belongs to which object. With complex join results, an overly broad configuration can even match data into unintended properties.

Clarify labels and `resultMap` scope before adjusting auto-mapping policies.

### 8.5. Adding `DISTINCT`

`DISTINCT` deduplicates rows across the selected expressions. It does not rename columns and does not turn `id`, `id` into two unique labels.

### 8.6. Reordering `SELECT`

Do not solve mapping by placing the column you "want to read" first. This creates reliance on how the driver handles duplicate labels and can cause another object to receive the wrong data.

## 9. Interaction with JDBC and `useColumnLabel`

Column aliases are published as column labels in JDBC metadata. When a Mapper contract relies on aliases, ensure configuration and the driver use labels as expected.

A configuration fragment can express that intent:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
</settings>
```

Do not toggle this setting project-wide as a quick workaround for a single join query. Confirm other Mappers also match the chosen label contract.

When encountering puzzling behavior, inspect metadata in a diagnostic JDBC test:

```java
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    System.out.println(
        index + ": "
            + metadata.getColumnName(index)
            + " -> "
            + metadata.getColumnLabel(index)
    );
}
```

This snippet assumes `resultSet` is opened from the exact query under inspection. It identifies which labels the driver provides; it does not replace checking data inside Java objects.

Prefer clear, consistent aliases such as lowercase and underscores when suitable for the project. If using quoted identifiers or requiring case preservation, follow the database's rules and how consumers read the labels.

## 10. Verifying Each Object Receives the Right Columns

### 10.1. Case with both roles present

With prepared data for order `100`, verify through the real Mapper:

```java
OrderView order = mapper.findById(100L);

assertNotNull(order);
assertEquals(Long.valueOf(100L), order.getOrderId());
assertEquals("PAID", order.getOrderStatus());

assertNotNull(order.getBuyer());
assertEquals(Long.valueOf(20L), order.getBuyer().getId());
assertEquals("Người mua An", order.getBuyer().getDisplayName());
assertEquals("ACTIVE", order.getBuyer().getStatus());

assertNotNull(order.getSeller());
assertEquals(Long.valueOf(30L), order.getSeller().getId());
assertEquals("Người bán Bình", order.getSeller().getDisplayName());
assertEquals("SUSPENDED", order.getSeller().getStatus());
```

Assertions belong to the application's test framework. Checking only `order != null` will not detect the buyer receiving the order ID or the seller receiving the buyer's status.

### 10.2. Case with an optional relationship missing

```java
OrderView order = mapper.findById(101L);

assertNotNull(order);
assertEquals(Long.valueOf(101L), order.getOrderId());
assertEquals("DRAFT", order.getOrderStatus());
assertNotNull(order.getBuyer());
assertEquals(Long.valueOf(20L), order.getBuyer().getId());
assertNull(order.getSeller());
```

This case confirms labels/prefixes not only map properly when all data is present, but also preserve outer-join semantics.

### 10.3. Verifying the label set if required by the contract

In an appropriate metadata test, duplicate labels can be detected using a set:

```java
java.util.Set<String> labels = new java.util.HashSet<>();
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    String label = metadata.getColumnLabel(index)
        .toLowerCase(java.util.Locale.ROOT);

    assertTrue(labels.add(label), "Duplicate column label: " + label);
}
```

Lowercase normalization is a test policy following the example's convention. If the contract depends on exact label casing, adjust the comparison accordingly.

Label checking detects duplicate names. DTO checking detects fetching the wrong source expression under a valid alias. Both test different aspects.

## 11. Maintaining Conventions as Queries Grow

When adding a table or role to a query, clarify:

1. What is the role of the new data source?
2. Which columns actually need to be returned?
3. What prefix expresses the role without colliding with existing labels?
4. Which DTO or association receives the data?
5. Can the relationship be absent and how is it represented?

For example, when adding a reviewer, use `reviewer_id`, `reviewer_display_name`, and `reviewer_status` if that is the real role. Avoid names like `id3` or `name2` just because they are quick to add.

With multi-level associations, prefixes can compose across levels. Design a label table and verify full composed names rather than viewing each `resultMap` in isolation. A child configuration that works standalone can still fail when used under another prefix.

If reusing SQL fragments, keep both the table aliases the fragment references and the labels it publishes clear. Do not take prefixes or column names directly from user input to interpolate into SQL. Structural reuse should rely on controlled choices in source code.

## 12. Duplicate Labels Differ from Duplicate Rows

An order joined with multiple line items can appear multiple times in a `ResultSet`. That is a row-count and relationship-representation problem, distinct from duplicate column labels.

| Issue | Which scope handles it? |
| --- | --- |
| `order_id` and `buyer_id` both named `id` | Alias and mapping design |
| An order appears once per line item | Query design and one-to-many relationship mapping |
| Multiple line items need merging into a collection | `collection`, object identity keys, and query contract |
| Only one summary row per order is needed | Data aggregation or appropriate query |

Assigning unique labels is a prerequisite for clear mapping, yet it does not determine how rows merge. Conversely, a proper relationship `resultMap` should not have to rely on ambiguous labels.

## 13. Practice Exercises

### Exercise 1: Fix `SELECT *`

Given the query:

```sql
SELECT po.*, buyer.*, seller.*
FROM purchase_order po
LEFT JOIN trading_party buyer ON buyer.id = po.buyer_id
LEFT JOIN trading_party seller ON seller.id = po.seller_id;
```

Select only the order ID, order status, and the name and ID of both roles. Rewrite the column list with unique labels, then choose an appropriate flat DTO or nested objects.

### Exercise 2: Reuse a `resultMap`

A `partyViewMap` uses columns `id`, `display_name`, and `status`. Declare two associations `buyer` and `seller`, and list all SQL labels the query must return to reuse that `resultMap`.

### Exercise 3: Find the prefix bug

Configuration:

```xml
<association property="buyer"
             resultMap="partyViewMap"
             columnPrefix="buyer_" />
```

Meanwhile `partyViewMap` contains:

```xml
<id property="id" column="buyer_id" />
```

Explain the inconsistency and fix it using relative names inside the child `resultMap`.

### Exercise 4: Design test data

Create a dataset with distinct IDs and statuses for the order, buyer, and seller. Write assertions that detect:

1. Buyer receiving the order ID.
2. Seller receiving the buyer's status.
3. An order without a seller receiving a fake seller object instead.
4. Two duplicate labels even though the query still runs without error.

## 14. Key Takeaways

Table prefixes clarify the source in SQL; column aliases clarify data names in the result. When querying multiple tables, design labels by role and keep them unique within the mapping contract.

With nested objects, `columnPrefix` allows reusing a `resultMap` while separating each role's data. Verify concrete values and optional relationships in tests to confirm every object receives its exact share of the data.