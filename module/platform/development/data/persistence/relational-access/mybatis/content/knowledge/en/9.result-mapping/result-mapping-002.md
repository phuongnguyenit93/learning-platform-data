# Using Column Aliases to Express the Result Contract

In MYBATIS, the application takes ownership of writing SQL and declaring how query results map to Java objects. Between those two sides lies a contract: which data the SQL query returns, under what names, and which properties those names map to. Column aliases, usually written with `AS`, help express this contract right inside the `SELECT` list.

This lesson belongs to the **Result Mapping** chapter and focuses on writing meaningful aliases, avoiding duplicate names in joins, and keeping the relationship between SQL and DTOs/`resultMap` clear. This is the foundation for using Mappers, `SqlSession`, dynamic queries, and Spring Boot integration while keeping full control over the shape of returned data.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish physical column names, table aliases, result column labels, and Java properties.
- Use aliases to describe the domain role of data.
- Map results using `resultMap` or auto-mapping with clear conventions.
- Avoid duplicate column labels in joins.
- Recognize which changes preserve the result contract and which ones break it.
- Verify the label, type, value, and `NULL` possibility of returned data.

## 2. A Column Alias Is the Name of Data in the Result

Consider the query:

```sql
SELECT
    c.full_name AS buyer_display_name
FROM customer c;
```

There are four distinct concepts:

| Component | Role |
| --- | --- |
| `customer` | Source table in the database |
| `c` | Table alias for writing shorter, clearer SQL expressions |
| `full_name` | Physical column being read |
| `buyer_display_name` | Label of the column in the result set |

If the DTO has a `buyerDisplayName` property, MyBatis needs a rule connecting the `buyer_display_name` label to that property. You can declare it directly with `resultMap` or use an appropriate auto-mapping convention.

Aliases do not rename columns in the schema. The query above does not create a new physical column named `buyer_display_name`, nor does it make `UPDATE` statements automatically know to write to `full_name`.

### 2.1. A result contract is more than just names

A result column needs to be understood across multiple dimensions:

```text
buyer_display_name
    name/label: display name of the buyer
    type: string
    nullability: nullable if the query finds no buyer
    meaning: buyer's name, not seller's name
```

Two queries that both specify `AS buyer_display_name`, where one reads the buyer's name and the other reads the seller's name, still have different semantic contracts. An alias announces intent; the correctness of the source expression remains the responsibility of the SQL author.

## 3. Why Not Just Use Original Column Names?

### 3.1. One name having multiple roles

The order table and the customer table may both have `id`, `status`, and `created_at`. The query:

```sql
SELECT
    po.id,
    po.status,
    c.id,
    c.status
FROM purchase_order po
JOIN customer c
    ON c.id = po.buyer_id;
```

has no ambiguous source column names because table prefixes are specified. However, the result labels can still be `id`, `status`, `id`, `status`.

Table aliases answer **which table to read from**; column aliases answer **what role the returned data plays**:

```sql
SELECT
    po.id AS order_id,
    po.status AS order_status,
    c.id AS buyer_id,
    c.status AS buyer_status
FROM purchase_order po
JOIN customer c
    ON c.id = po.buyer_id;
```

Do not expect MyBatis to infer the roles of two columns named `id` from the order in which they appear. Accessing results by duplicate labels does not establish a mapping contract you should rely on.

### 3.2. Expressions lack Java-friendly names

Expressions like:

```sql
COALESCE(po.total_amount, 0)
```

need a stable label if included in a DTO:

```sql
COALESCE(po.total_amount, 0) AS normalized_total
```

Without an alias, the name JDBC metadata provides for an expression can be hard to read or database-dependent. You should not use the raw expression string as the contract name on the Java side.

### 3.3. Physical names and use-case names differ

The `customer.full_name` column may act as `buyer_display_name` on an order screen, while acting as `recipient_name` on another delivery screen if the business model genuinely uses it in that role.

An alias meaningful to the use case helps the DTO reflect the data that the screen or service needs. It avoids forcing the whole project to share an overly generic name like `name`.

## 4. Complete Example: Order Result Contract

### 4.1. Illustrative schema

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    buyer_id BIGINT,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2),
    FOREIGN KEY (buyer_id) REFERENCES customer(id)
);
```

The example allows `buyer_id` and `total_amount` to be `NULL` to illustrate how the result contract represents absent values. Production schemas may apply different constraints based on business rules.

### 4.2. Java DTO

```java
package com.example.order;

import java.math.BigDecimal;

public class OrderSummary {
    private Long orderId;
    private String orderStatus;
    private Long buyerId;
    private String buyerDisplayName;
    private BigDecimal totalAmount;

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

    public Long getBuyerId() {
        return buyerId;
    }

    public void setBuyerId(Long buyerId) {
        this.buyerId = buyerId;
    }

    public String getBuyerDisplayName() {
        return buyerDisplayName;
    }

    public void setBuyerDisplayName(String buyerDisplayName) {
        this.buyerDisplayName = buyerDisplayName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

`Long` is used for `buyerId` to represent the case where there is no buyer in an outer join. `BigDecimal` fits the decimal monetary value in the example. Aliases only assign names; they do not automatically choose Java types in place of the model and mapping mechanism.

### 4.3. Mapper interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSummary findSummaryById(@Param("id") Long id);
}
```

### 4.4. Mapper XML with aliases and `resultMap`

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderSummaryMap"
               type="com.example.order.OrderSummary"
               autoMapping="false">
        <id property="orderId" column="order_id" />
        <result property="orderStatus" column="order_status" />
        <result property="buyerId" column="buyer_id" />
        <result property="buyerDisplayName" column="buyer_display_name" />
        <result property="totalAmount" column="total_amount" />
    </resultMap>

    <select id="findSummaryById" resultMap="orderSummaryMap">
        SELECT
            po.id AS order_id,
            po.status AS order_status,
            c.id AS buyer_id,
            c.full_name AS buyer_display_name,
            po.total_amount AS total_amount
        FROM purchase_order po
        LEFT JOIN customer c
            ON c.id = po.buyer_id
        WHERE po.id = #{id}
    </select>

</mapper>
```

Trace the mapping chain:

```text
purchase_order.id
    → label order_id
    → resultMap column="order_id"
    → OrderSummary.orderId

customer.full_name
    → label buyer_display_name
    → resultMap column="buyer_display_name"
    → OrderSummary.buyerDisplayName
```

`column` in `resultMap` references the result column label when MyBatis uses column labels, not the SQL expression `c.full_name`. Therefore, do not declare `column="c.full_name"` just because the source expression has a table prefix.

`autoMapping="false"` ensures the example maps only the declared properties. It is not an automatic validator that all required columns are present or that all fields received correct values; contract verification still needs to be performed.

## 5. `useColumnLabel` and Names Provided by JDBC

JDBC distinguishes the source column name from the result column label. MyBatis has the `useColumnLabel` setting to determine how to retrieve column name metadata.

A configuration fragment expressing the intent to use labels:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
</settings>
```

When designing a contract based on `AS buyer_display_name`, ensure the actual configuration and driver use labels as expected. Do not change `useColumnLabel` project-wide just to fix one Mapper without evaluating other mappings.

For issues involving names returned by the driver, you can inspect metadata in a diagnostic JDBC test:

```java
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    System.out.println(
        metadata.getColumnName(index)
            + " -> "
            + metadata.getColumnLabel(index)
    );
}
```

This snippet assumes `resultSet` is open. It helps distinguish the source column from the label provided by the driver; it does not replace testing through the Mapper.

## 6. Aliases When Using Auto-Mapping

For a flat DTO, you can choose `resultType` instead of `resultMap`, provided the name-matching rules are clear.

### 6.1. Aliases matching Java property names

```xml
<select id="findSummaryById"
        resultType="com.example.order.OrderSummary">
    SELECT
        po.id AS orderId,
        po.status AS orderStatus,
        c.id AS buyerId,
        c.full_name AS buyerDisplayName,
        po.total_amount AS totalAmount
    FROM purchase_order po
    LEFT JOIN customer c
        ON c.id = po.buyer_id
    WHERE po.id = #{id}
</select>
```

This is an alternative to the statement with the same `id` in the previous example; do not declare two duplicate statements in one namespace.

Databases may normalize the casing of unquoted identifiers; MyBatis has its own automatic name-matching rules. Test against the actual database and driver, especially when results are also used where exact key casing matters.

### 6.2. `snake_case` aliases combined with `camelCase` convention

You can keep aliases like `order_id`, `buyer_display_name` and enable:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
    <setting name="mapUnderscoreToCamelCase" value="true" />
</settings>
```

When auto-mapping runs under this configuration, underscore-separated names can be matched to the corresponding camelCase properties.

Distinguish clearly:

- `mapUnderscoreToCamelCase` is a name-matching rule in the mapping layer.
- An alias is the name the SQL query publishes in its result.
- Actual column names in `WHERE`, `JOIN`, `INSERT`, and `UPDATE` must still match the schema.

If a `resultMap` already declares `column="buyer_display_name"` and `property="buyerDisplayName"`, that relationship is already explicit; there is no need to rely on underscore conversion for that property.

### 6.3. Choose an easily traceable contract

`resultType` with clear aliases works well for many simple DTOs. `resultMap` is useful when names differ significantly, when there are nested relationships or custom types, or when you want to explicitly publish every column–property pair.

Avoid inconsistently mixing aliases, global auto-mapping settings, and custom mappings in a way that leaves readers unsure which mechanism determines the result.

## 7. Name Aliases by Role, Keep Labels Unique

A practical set of conventions:

| Need | Meaningful alias | Alias to reconsider |
| --- | --- | --- |
| Order ID | `order_id` | `id1` |
| Buyer ID | `buyer_id` | `id2` |
| Buyer name | `buyer_display_name` | `name` when there is also a seller |
| Total amount | `total_amount` | `value` |
| Number of line items | `line_count` | `count` without stating what is counted |

### 7.1. Same table, two roles

An order can reference the same `customer` table in both buyer and recipient roles:

```sql
SELECT
    po.id AS order_id,
    buyer.id AS buyer_id,
    buyer.full_name AS buyer_display_name,
    recipient.id AS recipient_id,
    recipient.full_name AS recipient_display_name
FROM purchase_order po
LEFT JOIN customer buyer
    ON buyer.id = po.buyer_id
LEFT JOIN customer recipient
    ON recipient.id = po.recipient_id;
```

This extended example assumes the schema has a `recipient_id` column. Table aliases express the source by role; column aliases preserve that role in the result so the DTO does not mix up the people.

### 7.2. Avoid keywords and non-portable quoting

Prefer clear names that depend less on a particular database's identifier quoting rules, such as `order_id` instead of a conflict-prone name like `order`.

If you must quote an alias, use the syntax supported by the database in use. Do not treat single quotes meant for string literals as an identifier quoting convention usable across all database engines.

### 7.3. Do not duplicate aliases within the same projection

```sql
SELECT
    buyer.id AS person_id,
    recipient.id AS person_id
```

Two identical labels still cause ambiguity even with `AS`. Aliases need to be unique within the scope of the result contract being mapped, unless a specialized design explicitly handles it by another mechanism.

## 8. Aliases for Expressions and Aggregations

### 8.1. Name to reflect meaning after transformation

```sql
SELECT
    po.id AS order_id,
    COALESCE(po.total_amount, 0) AS normalized_total
FROM purchase_order po;
```

`normalized_total` indicates this is a value with the rule replacing `NULL` with `0` applied. If you continue naming it `total_amount`, ensure consumers understand the contract changed from "total amount may be absent" to "always numeric, using 0 when missing".

`COALESCE` is not decoration for a column name: it alters the value and nullability of the result. Use it only when that rule matches business logic.

### 8.2. Distinguish count semantics

With an `order_line` table having key `id` and foreign key `order_id`, a summary query might be:

```sql
SELECT
    po.id AS order_id,
    COUNT(ol.id) AS line_count
FROM purchase_order po
LEFT JOIN order_line ol
    ON ol.order_id = po.id
GROUP BY po.id;
```

`line_count` counts line items with non-null `ol.id`. In this outer join, using `COUNT(*)` would count the order-side result row when there are no matching lines, so it does not have the same meaning.

A summary DTO should have an appropriate property and type for the count, such as `Long lineCount`, with mapping verified in the target environment. An alias does not make two aggregate expressions equivalent.

### 8.3. Aliases do not fix query row count

Directly joining one order with multiple order lines can return multiple rows for one order. Writing `AS order_id` does not make the result automatically have one row per order.

The result contract must account for both the number and meaning of rows. If the DTO is a summary per order, an aggregate query or an appropriate relationship mapping design is required, not just renaming columns.

## 9. Aliases Have Scope Rules in SQL

Do not assume an alias in the `SELECT` list can be used in every clause of the same query.

The following example is not reliable across all databases:

```sql
SELECT
    COALESCE(total_amount, 0) AS normalized_total
FROM purchase_order
WHERE normalized_total > 0;
```

In many database engines, `WHERE` at the same query level cannot reference an alias just declared in `SELECT`. You can rewrite the expression:

```sql
SELECT
    COALESCE(total_amount, 0) AS normalized_total
FROM purchase_order
WHERE COALESCE(total_amount, 0) > 0;
```

Or wrap the projection as a subquery:

```sql
SELECT
    summary.order_id,
    summary.normalized_total
FROM (
    SELECT
        id AS order_id,
        COALESCE(total_amount, 0) AS normalized_total
    FROM purchase_order
) summary
WHERE summary.normalized_total > 0;
```

Many databases allow aliases in `ORDER BY`, while rules for `GROUP BY`, `HAVING`, or duplicate name handling may vary. When writing Mappers, follow the exact SQL dialect used by the application.

## 10. Preserving the Contract When Schema or DTO Changes

### 10.1. Rename source column, keep result label

Suppose `customer.full_name` is renamed to `customer.display_name`, while Java still needs `buyerDisplayName`.

You can update the source expression and keep the alias:

```sql
c.display_name AS buyer_display_name
```

A `resultMap` reading `buyer_display_name` still expresses the same name contract. This helps limit the impact of physical renaming to where changes are needed.

An alias does not automatically update migrations, write statements, or other Mappers. It only maintains a naming boundary for this query.

### 10.2. Change alias without updating mapping

If SQL changes to:

```sql
c.full_name AS buyer_name
```

but `resultMap` still expects:

```xml
<result property="buyerDisplayName" column="buyer_display_name" />
```

then the two sides no longer agree. SQL can still run and return a row, but the Java property will no longer be populated as expected, depending on the mapping mechanism and configuration.

Do not judge a Mapper change solely by the criterion "the query does not throw an error." The name contract must be verified against the receiving object.

### 10.3. Keep alias while changing meaning or type

Changing from `po.total_amount AS total_amount` to a post-promotion calculation expression can be a business change even if the alias stays the same. Changing the expression type can also affect the `TypeHandler` and Java type.

During review, read the source expression as well, not just the names after `AS`.

### 10.4. Adding columns when using `SELECT *`

`SELECT *` ties the result shape directly to all columns of the source tables, increasing the risk of duplicate names or inadvertently bringing extra data into the processing flow. An explicit list with meaningful aliases keeps the contract stable and makes changes easier to inspect.

This does not by itself guarantee fast queries: execution plans still depend on predicates, indexes, joins, and statistics. The direct benefit of aliases is clear communication and data mapping.

## 11. Aliases Do Not Replace SQL Parameters

An alias is part of the SQL structure. A parameter value is bound data. The two are not interchangeable:

```sql
SELECT total_amount AS total_amount
FROM purchase_order
WHERE id = ?;
```

In a Mapper, `#{id}` binds the value of a condition. `#{columnName}` does not turn a string into a column name or alias.

If a screen lets the user choose a sort option, do not pass raw user input into `${sortColumn}`. Map valid choices to pre-defined expressions or aliases in SQL. `AS` does not make dynamic SQL string interpolation safe.

Nor should a result contract arbitrarily change labels per request if the receiver is always the same fixed DTO. When the data shape genuinely changes, use a model and mapping mechanism appropriate for that change.

## 12. Verifying the Alias Contract in the Application

An integration test should observe results through the real Mapper. Test data needs to distinguish roles, especially when two tables or two joins have columns with the same name.

Example dataset:

```text
customer.id = 20
customer.full_name = Nguyễn An

purchase_order.id = 100
purchase_order.buyer_id = 20
purchase_order.status = PAID
purchase_order.total_amount = 125000.00
```

Assertions through the Mapper:

```java
OrderSummary summary = mapper.findSummaryById(100L);

assertNotNull(summary);
assertEquals(Long.valueOf(100L), summary.getOrderId());
assertEquals("PAID", summary.getOrderStatus());
assertEquals(Long.valueOf(20L), summary.getBuyerId());
assertEquals("Nguyễn An", summary.getBuyerDisplayName());
assertNotNull(summary.getTotalAmount());
assertEquals(
    0,
    new java.math.BigDecimal("125000.00")
        .compareTo(summary.getTotalAmount())
);
```

The example uses test framework assertions and assumes the schema, data, and Mapper are prepared. Comparing `BigDecimal` by numeric value avoids coupling expectations to scale beyond the test case requirement.

Additional cases should match the query's scope:

- An order with a buyer to confirm fields are populated properly.
- An order without `buyer_id` to confirm `buyerId` and `buyerDisplayName` can be `null` as required by the `LEFT JOIN` contract.
- A `NULL` `total_amount` value if the schema allows it, to test whether `NULL` is preserved or normalized per design decision.
- When both buyer and recipient exist, use distinct names and IDs to detect role-swapping mapping bugs.
- When changing a column source while keeping the alias, verify the Java property still carries the same meaning.

Checking only `summary != null` will not detect an alias change that leaves properties `null` or populated with the wrong data.

## 13. Practice Exercises

### Exercise 1: Label by role

Given the query:

```sql
SELECT
    po.id,
    po.status,
    c.id,
    c.full_name
FROM purchase_order po
LEFT JOIN customer c
    ON c.id = po.buyer_id;
```

Tasks:

1. Assign a unique alias to each column.
2. Choose corresponding Java property names.
3. Write a `resultMap` expressing all mapping pairs completely.
4. Explain why adding `po.` and `c.` is not enough to resolve duplicate names in the result.

### Exercise 2: Find the contract mismatch

SQL returns:

```sql
SELECT c.full_name AS customer_label
FROM customer c;
```

Mapping declares:

```xml
<result property="buyerDisplayName" column="buyer_display_name" />
```

Fix one of the two sides to align the contract, then identify what kind of test can catch the bug before fixing it.

### Exercise 3: Preserve `NULL` semantics

Compare:

```sql
po.total_amount AS total_amount
```

and:

```sql
COALESCE(po.total_amount, 0) AS total_amount
```

In what situation does this change merely simplify display data, and in what situation does it lose "unknown/not yet determined" information? Choose an alias name and DTO type matching your decision.

### Exercise 4: Schema change

The `full_name` column is renamed to `display_name`. Update the query so the `OrderSummary` DTO does not need to rename its property, and list other statements besides `SELECT` that may need updates following the migration.

## 14. Key Takeaways

Column aliases are part of the result contract between SQL and Java. Name labels by domain role, keep each label unambiguous, and map consistently using `resultMap` or the chosen auto-mapping convention.

A solid contract also reflects the right type, nullability, value semantics, and returned row count. Aliases make those aspects visible; testing through the Mapper verifies that actual results fulfill the contract.