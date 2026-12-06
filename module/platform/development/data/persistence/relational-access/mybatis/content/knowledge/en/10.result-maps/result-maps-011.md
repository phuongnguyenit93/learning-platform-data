# Using `columnPrefix` to Reuse Mappings in JOIN Queries

A JOIN query can contain multiple groups of columns sharing the same structure. For example, an order has a billing address and a shipping address; both have `id`, `city`, and `postal_code`. Rewriting the full mapping for each role duplicates XML and risks drift whenever the address model changes.

`columnPrefix` allows reusing one child resultMap across distinct groups of column labels. The child resultMap describes `id`, `city`, and `postal_code`; each usage specifies a prefix such as `bill_` or `ship_` so MyBatis reads the right group of columns from the ResultSet.

This lesson belongs to the **resultMap** chapter of the **MYBATIS** module. The focus is coordinating hand-written SQL, aliases, `association`, `collection`, and reusable resultMaps to map consistently to Java objects while handling optional relationships and verifying results through a real Mapper.

## 1. The problem: the same object type appears multiple times

An order can have this structure:

```text
PurchaseOrderView
├── id
├── billingAddress
│   ├── id
│   ├── city
│   └── postalCode
└── shippingAddress
    ├── id
    ├── city
    └── postalCode
```

Both address properties use `AddressView`, yet serve different roles.

SQL should not return multiple columns with identical labels without distinguishing them:

```sql
SELECT o.id, b.id, b.city, s.id, s.city
FROM purchase_order o
JOIN address b ON b.id = o.billing_address_id
LEFT JOIN address s ON s.id = o.shipping_address_id;
```

This result contains multiple columns named `id` and `city`. MyBatis cannot infer business roles solely from table aliases `b` or `s` if the ResultSet fails to supply distinct labels.

Assign clear aliases:

```text
order_id
bill_id
bill_city
bill_postal_code
ship_id
ship_city
ship_postal_code
```

Then reuse one shared address resultMap for both groups.

## 2. How `columnPrefix` works

Child resultMap:

```xml
<resultMap id="addressResult"
           type="com.example.order.AddressView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="city" property="city"/>
    <result column="postal_code" property="postalCode"/>
</resultMap>
```

Usage site:

```xml
<association property="billingAddress"
             resultMap="addressResult"
             columnPrefix="bill_"/>
```

Effective column names:

| Name in child resultMap | Prefix | Column label required in ResultSet |
| --- | --- | --- |
| `id` | `bill_` | `bill_id` |
| `city` | `bill_` | `bill_city` |
| `postal_code` | `bill_` | `bill_postal_code` |

This prepends the prefix to the child mapping's column names. The prefix does not insert an underscore automatically. If you write `columnPrefix="bill"`, `id` becomes `billid`, not `bill_id`.

This mechanism applies to result-column names when reading results. It does not rename Java property `id` to `billId`, does not alter SQL, and does not generate missing aliases.

## 3. Sample schema and data

```sql
CREATE TABLE address (
    id BIGINT PRIMARY KEY,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20) NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    billing_address_id BIGINT NOT NULL,
    shipping_address_id BIGINT NULL,
    FOREIGN KEY (billing_address_id) REFERENCES address(id),
    FOREIGN KEY (shipping_address_id) REFERENCES address(id)
);

INSERT INTO address (id, city, postal_code)
VALUES (201, 'Hồ Chí Minh', '700000');

INSERT INTO address (id, city, postal_code)
VALUES (202, 'Hà Nội', '100000');

INSERT INTO address (id, city, postal_code)
VALUES (203, 'Đà Nẵng', '550000');

INSERT INTO purchase_order (
    id, billing_address_id, shipping_address_id
)
VALUES (101, 201, 202);

INSERT INTO purchase_order (
    id, billing_address_id, shipping_address_id
)
VALUES (102, 203, NULL);

INSERT INTO purchase_order (
    id, billing_address_id, shipping_address_id
)
VALUES (103, 201, 201);
```

The three orders serve distinct test purposes:

- Order `101` has two different addresses, helping expose swapped prefixes.
- Order `102` has no shipping address, testing `LEFT JOIN` and null handling.
- Order `103` uses the same address for both roles, verifying accurate values without depending on whether the two Java properties share the same object reference.

Postal code values here are illustrative string-mapping data.

## 4. Java models

### 4.1. Shared address

```java
package com.example.order;

public class AddressView {
    private Long id;
    private String city;
    private String postalCode;

    public AddressView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

### 4.2. Order holding both roles

```java
package com.example.order;

public class PurchaseOrderView {
    private Long id;
    private AddressView billingAddress;
    private AddressView shippingAddress;

    public PurchaseOrderView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public AddressView getBillingAddress() {
        return billingAddress;
    }

    public void setBillingAddress(AddressView billingAddress) {
        this.billingAddress = billingAddress;
    }

    public AddressView getShippingAddress() {
        return shippingAddress;
    }

    public void setShippingAddress(AddressView shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

The example uses JavaBeans to clarify result assignment. If switching to immutable models or records, check the appropriate constructor mapping mechanism; `columnPrefix` alone does not decide how every kind of object is instantiated.

## 5. Complete Mapper and XML

### 5.1. Interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface PurchaseOrderMapper {
    PurchaseOrderView findById(@Param("id") Long id);
}
```

### 5.2. XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.PurchaseOrderMapper">
    <resultMap id="addressResult"
               type="com.example.order.AddressView"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="city" property="city"/>
        <result column="postal_code" property="postalCode"/>
    </resultMap>

    <resultMap id="purchaseOrderResult"
               type="com.example.order.PurchaseOrderView"
               autoMapping="false">
        <id column="order_id" property="id"/>

        <association property="billingAddress"
                     resultMap="addressResult"
                     columnPrefix="bill_"
                     notNullColumn="id"/>

        <association property="shippingAddress"
                     resultMap="addressResult"
                     columnPrefix="ship_"
                     notNullColumn="id"/>
    </resultMap>

    <select id="findById"
            resultMap="purchaseOrderResult">
        SELECT o.id AS order_id,
               b.id AS bill_id,
               b.city AS bill_city,
               b.postal_code AS bill_postal_code,
               s.id AS ship_id,
               s.city AS ship_city,
               s.postal_code AS ship_postal_code
        FROM purchase_order o
        JOIN address b ON b.id = o.billing_address_id
        LEFT JOIN address s ON s.id = o.shipping_address_id
        WHERE o.id = #{id}
    </select>
</mapper>
```

In this example, `addressResult` knows only the address structure. It contains neither `bill_` nor `ship_`, so it can be reused for other roles whenever SQL supplies a matching group of labels.

`purchaseOrderResult` assigns each column group's role via `property` and `columnPrefix`.

Both resultMaps disable auto-mapping so the example's contract is directly visible. There is no need to enable snake-case conversion to map `postal_code` to `postalCode` because the pair is declared explicitly.

## 6. `notNullColumn` is evaluated with the prefix

Shipping address is an optional relationship. For order `102`, the `s` columns are all SQL `NULL`:

```text
ship_id = NULL
ship_city = NULL
ship_postal_code = NULL
```

Configuration:

```xml
<association property="shippingAddress"
             resultMap="addressResult"
             columnPrefix="ship_"
             notNullColumn="id"/>
```

uses the relative name `id` inside the prefixed group. The effective presence column is `ship_id`.

Expected result:

```text
PurchaseOrderView 102
├── billingAddress = address 203
└── shippingAddress = null
```

A common mistake is writing:

```xml
columnPrefix="ship_"
notNullColumn="ship_id"
```

and accidentally double-prefixing the checked name. Maintain the same relative-name convention in both the child mapping and the presence condition when using a prefix.

Choose an identifier column guaranteed non-null when an address exists, such as `id`. Do not use a nullable business column like `postal_code` to decide whether the entire address exists.

If you replace SQL `NULL` with a fake ID using `COALESCE`, you can create a child object that does not exist in business terms. Design the presence condition properly instead of masking missing data.

## 7. Prefix is not a table alias, Java alias, or parameter name

There are four kinds of names in the example:

| Name category | Example | Role |
| --- | --- | --- |
| SQL table alias | `b`, `s` | Referencing tables while writing SQL |
| Result column label | `bill_id`, `ship_id` | Name provided by JDBC for reading results |
| Java property | `billingAddress`, `shippingAddress` | Target holding the child object |
| Mapper parameter name | `id` from `@Param` | Reading input data for SQL conditions |

`columnPrefix="bill_"` does not know that the table alias is `b`. SQL itself must produce the `bill_id` label via `b.id AS bill_id`.

Nor does it turn placeholder `#{id}` into `#{bill_id}`. Input parameter binding and result mapping are two distinct mechanisms.

If a project changes `useColumnLabel` or uses a driver with special label rules, verify the names JDBC actually supplies. Under standard label-based configuration, SQL aliases are the contract to keep aligned with resultMap.

## 8. Rule to avoid double-prefixing

Keep the child resultMap relative:

```xml
<result column="postal_code" property="postalCode"/>
```

and at the usage site:

```xml
columnPrefix="bill_"
```

will look up `bill_postal_code`.

If the child resultMap already wrote:

```xml
<result column="bill_postal_code" property="postalCode"/>
```

while still applying prefix `bill_`, the effective name becomes `bill_bill_postal_code`, failing to match the projection.

A maintainable convention:

```text
Reusable resultMap: relative column names matching the object's structure
Attachment site:    prefix matching the role in the query
SQL:                result aliases combining prefix + relative name
```

Similarly, stay consistent on whether the prefix includes `_`. MyBatis concatenates strings verbatim as configured and does not fix an inconsistent naming convention.

## 9. Nested prefixes stack cumulatively

Suppose the address is extended with a country object:

```text
PurchaseOrderView
└── shippingAddress
    └── country
        ├── id
        └── name
```

An illustrative mapping structure:

```xml
<resultMap id="countryResult"
           type="com.example.order.CountryView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="name" property="name"/>
</resultMap>

<resultMap id="addressWithCountryResult"
           type="com.example.order.AddressWithCountryView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="city" property="city"/>

    <association property="country"
                 resultMap="countryResult"
                 columnPrefix="country_"
                 notNullColumn="id"/>
</resultMap>
```

If `addressWithCountryResult` is used with prefix `ship_`, the required labels are:

```text
ship_id
ship_city
ship_country_id
ship_country_name
```

The outer prefix `ship_` and inner prefix `country_` combine along the mapping path. This example assumes Java types and the projection have been expanded accordingly; it does not apply directly to the base address schema lacking countries.

Do not look only at the prefix closest to the leaf property. When diagnosing a multi-level nested mapping, write out the full effective prefix chain and compare it with SQL aliases.

## 10. Using `columnPrefix` for `collection`

The same reuse mechanism works for collection elements as well.

Suppose the order model is extended with `List<OrderLineView> lines`, each element having `id`, `sku`, and `quantity`:

```xml
<resultMap id="orderLineResult"
           type="com.example.order.OrderLineView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="sku" property="sku"/>
    <result column="quantity" property="quantity"/>
</resultMap>

<resultMap id="orderWithLinesResult"
           type="com.example.order.OrderWithLinesView"
           autoMapping="false">
    <id column="order_id" property="id"/>

    <collection property="lines"
                resultMap="orderLineResult"
                columnPrefix="line_"
                notNullColumn="id"/>
</resultMap>
```

The corresponding SQL must provide:

```text
order_id
line_id
line_sku
line_quantity
```

This is an extended example assuming an order-line table and corresponding JavaBeans.

`columnPrefix` selects the column group for the element. It does not replace `<id>` for identifying parents/children, does not resolve row multiplication when joining multiple collections, and does not paginate by parent object.

When multiple SQL rows belong to the same order, root and child resultMaps must declare proper identifiers so MyBatis builds the graph accurately. Tests should verify both order count and line counts inside each order.

## 11. Reusing resultMap vs. reusing SQL

A child resultMap reuses mapping structure, yet SQL must still list all columns for each role.

If projections repeat often, you can extract a SQL fragment with static include properties defined by the Mapper author:

```xml
<sql id="addressColumns">
    ${tableAlias}.id AS ${prefix}id,
    ${tableAlias}.city AS ${prefix}city,
    ${tableAlias}.postal_code AS ${prefix}postal_code
</sql>
```

Usage inside a SELECT statement:

```xml
SELECT o.id AS order_id,
       <include refid="addressColumns">
           <property name="tableAlias" value="b"/>
           <property name="prefix" value="bill_"/>
       </include>,
       <include refid="addressColumns">
           <property name="tableAlias" value="s"/>
           <property name="prefix" value="ship_"/>
       </include>
FROM purchase_order o
JOIN address b ON b.id = o.billing_address_id
LEFT JOIN address s ON s.id = o.shipping_address_id
```

In this example, `${tableAlias}` and `${prefix}` are static values declared at `<include>`, used to compose SQL identifiers. Never take them directly from arbitrary user input. Data values like order ID still use the `#{id}` placeholder in the statement's condition.

The two mechanisms have distinct roles:

| Mechanism | What part is reused? |
| --- | --- |
| `<sql>` and `<include>` | SQL projection text |
| `resultMap` and `columnPrefix` | How projections are read into Java objects |

You can use one mechanism without the other. Do not extract fragments merely to avoid a few readable lines if composing aliases makes the contract harder to follow.

## 12. What `columnPrefix` does NOT do automatically

### Does not generate SQL JOINs

A prefix does not add tables or join conditions. If SQL does not return shipping address data, the resultMap will not issue extra queries because of the prefix.

### Does not turn nested result into nested select

`association` or `collection` using `select="..."` invokes another statement, with `column` passing data from the parent row. `columnPrefix` in the JOIN-result mapping reuse model does not become a parameter bundle for a child query.

### Does not alter type conversion

The `bill_postal_code` label can be read into `postalCode`, yet JDBC and Java types must still match. For a field with a `TypeHandler`, the handler must use the column name/index passed by MyBatis rather than hard-coding a label valid for only one prefix.

### Does not determine relationship cardinality

Using `association` for a relationship where SQL actually returns multiple rows does not become a valid design just via a prefix. Model the true cardinality and pick `collection` when multiple elements are needed.

### Does not guarantee performance

A JOIN query with multiple roles or multiple collections can still produce many rows, repeat data, and require proper indexes. Prefixes clarify mapping; they do not reduce the rows the database has to process.

## 13. Prefix and resultMap inheritance are two different ideas

`extends` on a resultMap inherits mapping declarations to form a different mapping.

`columnPrefix` lets the exact same mapping be placed over a role-scoped group of column labels.

For example:

- A base address mapping and an extended address mapping adding country details: consider inheritance or appropriate composition.
- The same address appearing in billing and shipping roles: prefixes usually capture the positional difference in the projection cleanly.

There is no need to create two nearly identical resultMaps just to rename every `id` column to `bill_id` and `ship_id` when prefixes express that difference.

Conversely, if two roles have different structures or conversion policies, forcing a shared resultMap can hide important differences. Reuse should rest on shared contracts, not merely on matching Java class names.

## 14. Testing to catch swapped roles and missing columns

With the base fixture, JUnit assertions can look like:

```java
PurchaseOrderView order = mapper.findById(101L);

assertNotNull(order);
assertEquals(Long.valueOf(101L), order.getId());

assertNotNull(order.getBillingAddress());
assertEquals(Long.valueOf(201L), order.getBillingAddress().getId());
assertEquals("Hồ Chí Minh", order.getBillingAddress().getCity());
assertEquals("700000", order.getBillingAddress().getPostalCode());

assertNotNull(order.getShippingAddress());
assertEquals(Long.valueOf(202L), order.getShippingAddress().getId());
assertEquals("Hà Nội", order.getShippingAddress().getCity());
assertEquals("100000", order.getShippingAddress().getPostalCode());

PurchaseOrderView noShipping = mapper.findById(102L);
assertNotNull(noShipping);
assertEquals(Long.valueOf(203L), noShipping.getBillingAddress().getId());
assertNull(noShipping.getShippingAddress());
```

This requires a real Mapper, fixture, JUnit, and the test suite's `SqlSession` lifecycle or Spring context.

Case `101` has different values between the two addresses. If both roles shared the same address across every fixture, swapped `bill_` and `ship_` prefixes could go undetected.

For order `103`, verify both roles contain address `201`'s content. Do not rely on `assertSame` or `assertNotSame` unless the business contract mandates Java reference identity between them.

Cases to add as the model expands:

- A nullable child business column while the child object remains present due to its ID.
- Two-level nested prefixes confirming full labels map properly.
- Collections with multiple elements and a parent with zero elements.
- Another query reusing `addressResult` with a different prefix.
- After renaming a field in a shared resultMap, all projections using it still supply matching aliases.

Mocking a Mapper cannot verify prefix concatenation. Integration tests must pass through real SQL, JDBC, and resultMaps.

## 15. Diagnosing common errors

| Symptom | What to check |
| --- | --- |
| All address properties are null | Does the effective prefix match SQL labels; does association pass the presence condition |
| ID is correct but another field is null | Does SQL have all aliases; check relative names in child mapping and data types |
| Looks up double-prefixed label | Prefix written both in the child resultMap and at the reference site |
| Shipping address receives billing data | Association assigned wrong prefix or SQL aliased the wrong source table |
| Optional relationship turns into a bogus object | Check `notNullColumn`, fallback values in SQL, and JOIN conditions |
| Deeply nested mapping fails | Combine both outer and inner prefixes |
| Changing shared resultMap breaks several queries | Sharing projections were not updated in sync |
| SQL reports unknown table/column error | Prefix does not rewrite SQL; check real SQL aliases and identifiers |

A simple diagnostic method is writing out a mapping table before making edits:

```text
Java property        child resultMap    prefix       expected JDBC label
billingAddress.id    id                 bill_        bill_id
shippingAddress.id   id                 ship_        ship_id
shippingAddress.city city               ship_        ship_city
```

Then compare against the actual projection or ResultSet metadata. Do not randomly tweak `mapUnderscoreToCamelCase`, caching, or `@Param` variable names when the error is a result column alias.

## 16. Practice exercises

1. Create the schema, data, and both JavaBeans from this lesson.
2. Write an address resultMap using relative column names.
3. Use it for `billingAddress` and `shippingAddress` with two prefixes.
4. Verify an order with two different addresses maps each role accurately.
5. Verify an order without a shipping address receives `shippingAddress = null`.
6. Intentionally omit `_` from one prefix, observe the expected column name, and explain the error.
7. Extend another query reusing the address resultMap, keeping its projection aligned with the same contract.
8. If deep nesting or collections are needed, write out the effective prefix table first before writing SQL.

You have completed the lesson when you can determine the exact column label MyBatis will read from a child mapping, even across multiple prefix levels.

## 17. Key takeaways

- `columnPrefix` prepends a prefix to child mapping column names to reuse resultMaps in JOIN results.
- Reusable resultMaps should keep relative column names; SQL supplies role-specific aliases.
- Prefixes do not add `_` automatically, do not rename Java properties, and do not rewrite SQL.
- `notNullColumn` is evaluated with the prefix; choose a reliable presence column.
- Nested prefixes stack cumulatively along the mapping path.
- The same mechanism works with both `association` and `collection`, though identifiers and relationship structure must still be right.
- Tests must use distinct data across roles to catch swapped column groups.
