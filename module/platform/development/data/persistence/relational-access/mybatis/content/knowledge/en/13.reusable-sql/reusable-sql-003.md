# Passing Static Properties into Shared SQL Segments

In MYBATIS, the application takes full control of writing SQL and declaring how parameters and results map to Java. Queries that share the same column list or structural segment can reuse a `<sql>` fragment. When usage sites have different table aliases, static properties inside `<include>` help adjust the fragment while keeping the shared part easy to read.

This lesson belongs to the **Reusable SQL** chapter and focuses on `<include>`, `<property>`, and configuration substitution inside fragments. This mechanism must be distinguished from Mapper data parameters: aliases and label prefixes are chosen in configuration, whereas id, status, or search strings are still bound using `#{...}` at execution time.

Maintaining that distinction keeps the Mapper, resultMap, and query contracts consistent when using SqlSession, dynamic SQL, or integrating MyBatis into a Spring Boot application.

## 1. Objectives

After this lesson, you will be able to:

- Declare a fragment with placeholders that require static substitution.
- Pass values using `<property>` inside each `<include>`.
- Distinguish configuration properties from runtime JDBC parameters.
- Use source aliases and result label prefixes independently.
- Forward properties through a nested include when there is a clear need.
- Verify the expanded SQL and ensure data maps properly across shared usage sites.

## 2. An SQL fragment is a structural part assembled into a statement

A simple fragment:

```xml
<sql id="productColumns">
    p.id,
    p.sku,
    p.product_name,
    p.price
</sql>
```

Usage site:

```xml
SELECT
    <include refid="productColumns" />
FROM product p
```

This works if every usage site uses the alias `p`. If a query uses the alias `item`, the fragment still contains `p.id` and may no longer be valid.

One option is to standardize on a single shared alias by convention. When multiple aliases are genuinely needed, a static substitution placeholder can be declared:

```xml
<sql id="productColumns">
    ${sourceAlias}.id,
    ${sourceAlias}.sku,
    ${sourceAlias}.product_name,
    ${sourceAlias}.price
</sql>
```

And at the include site:

```xml
<include refid="productColumns">
    <property name="sourceAlias" value="p" />
</include>
```

The value `p` is written in the Mapper. The goal is to expand the fragment into `p.id`, `p.sku`, ... when processing the Mapper configuration, not to wait for the caller to pass an alias on every invocation.

## 3. Two different moments and two different kinds of values

You can picture it as:

```text
When building the Mapper configuration
    fragment + include property
        → SQL with concrete aliases and labels

When calling the Mapper
    Java parameters + dynamic SQL if present
        → BoundSql and JDBC bound values
        → execution on the database
```

For example:

```xml
<sql id="idCondition">
    ${sourceAlias}.id = #{id}
</sql>
```

with static `sourceAlias = p` becomes:

```sql
p.id = ?
```

when using the id parameter at runtime.

| Configuration/expression | Where does the input come from? | Role |
| --- | --- | --- |
| `<property name="sourceAlias" value="p" />` | Include configuration content | Selects a fixed alias for the fragment usage site |
| `${sourceAlias}` in a fragment with a matching property | Configuration substitution mechanism | Inserts the selected structural part into the fragment |
| `#{id}` | Java parameter of the invocation | Binds a JDBC value |
| `#{status}` | Java parameter of the invocation | Binds a search status |

Do not choose syntax simply based on the feeling that "both are variables." They have different timings and purposes.

## 4. Complete example: sharing a column list with different aliases

### 4.1. Illustrative schema

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    UNIQUE (tenant_id, sku)
);
```

We want two methods:

```text
findById: uses alias p, finds by id.
findBySku: uses alias item, finds by SKU within the tenant.

Both return ProductView with the same result contract.
```

Using two aliases here illustrates the configuration mechanism; for a small Mapper, a single unified alias is also a simple option.

### 4.2. Result JavaBean

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

### 4.3. Mapper interface

```java
package com.example.product;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    ProductView findBySku(
        @Param("tenantId") Long tenantId,
        @Param("sku") String sku
    );
}
```

The interface does not have `sourceAlias` or `outputPrefix` parameters. Those names belong to the include configuration, not to the data contract of a Mapper invocation.

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <sql id="productColumns">
        ${sourceAlias}.id AS ${outputPrefix}id,
        ${sourceAlias}.sku AS ${outputPrefix}sku,
        ${sourceAlias}.product_name AS ${outputPrefix}name,
        ${sourceAlias}.price AS ${outputPrefix}price
    </sql>

    <resultMap id="productViewMap"
               type="com.example.product.ProductView"
               autoMapping="false">
        <id property="id" column="product_id" />
        <result property="sku" column="product_sku" />
        <result property="name" column="product_name" />
        <result property="price" column="product_price" />
    </resultMap>

    <select id="findById" resultMap="productViewMap">
        SELECT
            <include refid="productColumns">
                <property name="sourceAlias" value="p" />
                <property name="outputPrefix" value="product_" />
            </include>
        FROM product p
        WHERE p.tenant_id = #{tenantId}
          AND p.id = #{id}
    </select>

    <select id="findBySku" resultMap="productViewMap">
        SELECT
            <include refid="productColumns">
                <property name="sourceAlias" value="item" />
                <property name="outputPrefix" value="product_" />
            </include>
        FROM product item
        WHERE item.tenant_id = #{tenantId}
          AND item.sku = #{sku}
    </select>

</mapper>
```

This configuration assumes MyBatis/JDBC uses column labels according to the query's alias contract. If the project changes the `useColumnLabel` policy, verify that the mapping can still read the expected labels.

### 4.5. SQL after fragment expansion

For `findById`:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.product_name AS product_name,
    p.price AS product_price
FROM product p
WHERE p.tenant_id = ?
  AND p.id = ?;
```

For `findBySku`:

```sql
SELECT
    item.id AS product_id,
    item.sku AS product_sku,
    item.product_name AS product_name,
    item.price AS product_price
FROM product item
WHERE item.tenant_id = ?
  AND item.sku = ?;
```

The source alias changes, yet the result labels stay the same so both statements can use the same `productViewMap`.

`tenantId`, `id`, and `sku` remain bound values. Loading the configuration does not know and does not need to know the specific id the user will look up later.

## 5. Source alias and result prefix do not share the same job

The two properties in the example solve two different sides of the query:

```text
sourceAlias
    → which source in SQL do we read columns from?

outputPrefix
    → under what label is the data exposed in the ResultSet?
```

For example:

```xml
<property name="sourceAlias" value="item" />
<property name="outputPrefix" value="product_" />
```

produces:

```sql
item.id AS product_id
```

The table alias and label prefix do not have to be identical. Keeping them independent allows one fragment to serve multiple roles without forcing the DTO to rename fields after short SQL aliases.

However, adding multiple properties is only useful when each property has a stable meaning. If every place uses the fixed label `product_id`, you can write the fixed label directly in the fragment and parameterize only the source alias.

## 6. Using the same fragment for two roles in a JOIN

Suppose a query compares two products, using aliases `left_product` and `right_product`. The two includes can be:

```xml
SELECT
    <include refid="productColumns">
        <property name="sourceAlias" value="left_product" />
        <property name="outputPrefix" value="left_" />
    </include>,
    <include refid="productColumns">
        <property name="sourceAlias" value="right_product" />
        <property name="outputPrefix" value="right_" />
    </include>
FROM product left_product
JOIN product right_product
    ON right_product.tenant_id = left_product.tenant_id
WHERE left_product.tenant_id = #{tenantId}
  AND left_product.id = #{leftId}
  AND right_product.id = #{rightId}
```

This is an illustrative extension; it requires a corresponding statement/interface and result type if added to an application.

The two label namespaces do not collide:

```text
left_id, left_sku, left_name, left_price
right_id, right_sku, right_name, right_price
```

You can use a flat DTO, or two associations referencing a child map:

```xml
<resultMap id="productPartMap"
           type="com.example.product.ProductView"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="sku" column="sku" />
    <result property="name" column="name" />
    <result property="price" column="price" />
</resultMap>
```

Inside an outer map that has properties `leftProduct` and `rightProduct`:

```xml
<association property="leftProduct"
             resultMap="productPartMap"
             columnPrefix="left_"
             notNullColumn="id" />

<association property="rightProduct"
             resultMap="productPartMap"
             columnPrefix="right_"
             notNullColumn="id" />
```

The fragment's `outputPrefix` creates the labels in SQL. The association's `columnPrefix` tells MyBatis how to find those labels. Both configurations must match; they do not synchronize automatically just because both use the word prefix.

The comma between the two `<include>` elements is owned by the outer statement. The example fragment has no trailing comma, helping each usage site take clear responsibility for its own separator.

## 7. Scope of include properties

Properties passed in an include serve to expand the fragment in that context. Two includes are not two runtime function calls mutating the state of a shared variable.

```xml
<include refid="productColumns">
    <property name="sourceAlias" value="p" />
    <property name="outputPrefix" value="main_" />
</include>
```

and:

```xml
<include refid="productColumns">
    <property name="sourceAlias" value="r" />
    <property name="outputPrefix" value="replacement_" />
</include>
```

have separate sets of configuration values for each usage site.

Configuration variables from an outer context can be inherited when processing an include, while local properties let you specify values right at the usage site. To keep a fragment readable, declare the properties it requires next to its definition or follow consistent naming conventions, rather than forcing maintainers to guess an implicitly supplied global value.

Do not declare duplicate property names within the same include as a way to create an arbitrary override order. Use a single clear value for each name in that context.

Also do not rely on the ordering of properties within the same include to design a sequential evaluation chain. If forwarding across layers is needed, establish clear include boundaries and verify the expanded output.

## 8. Forwarding properties through a nested include

When an outer wrapper fragment is genuinely useful, it can accept properties and forward them to a child fragment:

```xml
<sql id="productProjection">
    <include refid="productColumns">
        <property name="sourceAlias" value="${tableAlias}" />
        <property name="outputPrefix" value="${resultPrefix}" />
    </include>
</sql>
```

Usage site:

```xml
<include refid="productProjection">
    <property name="tableAlias" value="p" />
    <property name="resultPrefix" value="product_" />
</include>
```

Configuration flow:

```text
Usage site:
    tableAlias = p
    resultPrefix = product_
          |
          v
Wrapper fragment:
    sourceAlias = p
    outputPrefix = product_
          |
          v
Column fragment:
    p.id AS product_id, ...
```

The values still come from the include configuration, not from Java parameters of the Mapper call.

This example illustrates the forwarding mechanism; it does not mean you need to add a layer just to rename two properties. Every layer must have a clear organizational reason. A long include chain makes it harder for readers to locate the real SQL and increases the number of naming contracts to maintain.

If using a fragment in another namespace, you can reference it by its fully qualified name such as `com.example.shared.CatalogSql.productColumns`, provided the configuration containing the fragment is loaded and the required properties are supplied properly. Placing a fragment in a shared location does not automatically remove those dependencies.

## 9. A fragment can contain dynamic SQL, yet the two mechanisms remain distinct

A fragment with both a static structural part and a runtime branch:

```xml
<sql id="optionalStatusCondition">
    <if test="status != null">
        AND ${sourceAlias}.status = #{status}
    </if>
</sql>
```

Include site:

```xml
<include refid="optionalStatusCondition">
    <property name="sourceAlias" value="p" />
</include>
```

Assume the statement and Mapper method have a corresponding `status` parameter, and the source table has this column.

There are two phases:

1. Configuration expansion: `${sourceAlias}` is replaced with `p` in the fragment.
2. When calling the Mapper: `test="status != null"` decides whether to append `AND p.status = #{status}`; the status value is bound at runtime.

`<property name="status" value="ACTIVE" />` does not automatically create a Java parameter `status` for `#{status}` or for the OGNL `test="status != null"`.

If you want a status to be a fixed condition of the statement, write that contract explicitly in SQL/configuration. If you want the status to vary per request, use a Mapper parameter. Do not mix the two mechanisms merely because they share the same name.

## 10. Common mistakes

### 10.1. Using a value placeholder for an SQL alias

```xml
<sql id="wrongColumns">
    #{sourceAlias}.id
</sql>
```

A JDBC placeholder does not represent a table name or alias. It can produce a `?` where SQL expects an identifier, not the `p.id` the author intended.

Structural names chosen in the Mapper must be expanded using the appropriate configuration mechanism. Data values in conditions continue to use `#{...}`.

### 10.2. Passing a runtime expression as though property were a function argument

```xml
<property name="sourceAlias" value="#{aliasFromRequest}" />
```

does not ask MyBatis to take a parameter value and turn it into a valid alias before building SQL. The two phases have been confused.

In this lesson's examples, aliases are fixed strings such as `p`, `item`, `left_product`, ... chosen by the Mapper author.

### 10.3. Letting user data determine SQL text

The same `${...}` syntax can also be used in runtime dynamic SQL for text interpolation. That context differs from an include property whose static value is already supplied in configuration.

Do not conclude that because `${sourceAlias}` works in a static fragment, you can pass any string from a request as a table name, alias, or sort clause.

When multiple structural choices are needed, define the valid options and map them to controlled fragments or branches. JDBC value binding cannot replace identifier validation; conversely, text interpolation is no substitute for value binding.

### 10.4. Forgetting to supply a property

If a fragment requires `sourceAlias` but a usage site omits or misspells the name, do not assume every unreplaced token will always be caught immediately when loading the Mapper.

An unresolved token can remain until a later processing step and lead to errors or unintended runtime interpretation. Therefore, verify the final SQL and do not let a runtime parameter accidentally compensate for a missing static property.

### 10.5. Changing the result prefix while keeping the old resultMap

Changing `outputPrefix` to `item_` creates the label `item_id`, while `productViewMap` still reads `product_id`. The SQL may execute, yet the object is no longer populated according to the contract.

Include does not automatically update `resultMap`, `columnPrefix`, or the DTO when the prefix value changes.

## 11. Designing a small and clear fragment contract

A fragment should advertise the information needed when using it:

```text
Fragment: productColumns
Requires:
    sourceAlias: product table alias already declared in FROM/JOIN.
    outputPrefix: result label prefix, e.g. product_.
Returns:
    a list of id, sku, name, price.
Conventions:
    no trailing comma.
    no SELECT or FROM.
```

These rules can be expressed through naming, short XML comments, or documentation following project conventions.

Do not turn a fragment into an all-purpose query builder with dozens of properties such as table name, column name, operator, join type, and raw condition strings. That approach may reduce text duplication, yet it makes the contract hard to verify and increases the chance of assembling invalid SQL structures.

Questions to ask before parameterizing a part:

1. Does the varying part have the same meaning at every usage site?
2. Is the value statically chosen in configuration?
3. Do the label names and result types remain consistent?
4. Can a reader mentally expand the fragment without tracing through too many layers?
5. When editing the fragment, which statements are affected?

For a list used only once, writing it inline can be clearer than creating a fragment and two properties with no actual reuse.

## 12. Verifying SQL after includes are expanded

In practice, you can inspect the `BoundSql` of the exact loaded statement:

```java
java.util.Map<String, Object> parameters = java.util.Map.of(
    "tenantId", 7L,
    "id", 10L
);

org.apache.ibatis.mapping.BoundSql boundSql = configuration
    .getMappedStatement("com.example.product.ProductMapper.findById")
    .getBoundSql(parameters);

String sql = boundSql.getSql();
int parameterCount = boundSql.getParameterMappings().size();
```

This example assumes `configuration` contains the lesson's Mapper and the test environment has been prepared.

Meaningful structural expectations:

```text
Contains p.id AS product_id.
Contains p.product_name AS product_name.
No unresolved sourceAlias/outputPrefix tokens remain.
Alias p is declared in FROM.
Has two parameter mappings: tenantId and id.
No runtime parameters named sourceAlias or outputPrefix.
```

For `findBySku`, check that the source changes to `item` while the labels remain `product_*`, and the parameters are `tenantId` and `sku`.

Checking that no unresolved tokens remain is only part of verification. An incorrect static alias such as `unknown_alias` can still be completely substituted while the SQL lacks a matching source. You must execute through the real Mapper to test against the database.

Do not compare every whitespace character as a strict contract if the goal is merely to confirm source names, labels, and parameters. Structural inspection should complement concrete data tests.

## 13. Testing mapping and shared usage sites

Illustrative data:

```sql
INSERT INTO product (id, tenant_id, sku, product_name, price)
VALUES (10, 7, 'KB-001', 'Bàn phím', 450000.00);

INSERT INTO product (id, tenant_id, sku, product_name, price)
VALUES (20, 8, 'KB-001', 'Sản phẩm tenant khác', 900000.00);
```

Expectations through the Mapper:

```java
ProductView byId = mapper.findById(7L, 10L);
ProductView bySku = mapper.findBySku(7L, "KB-001");

assertNotNull(byId);
assertNotNull(bySku);
assertEquals(Long.valueOf(10L), byId.getId());
assertEquals(Long.valueOf(10L), bySku.getId());
assertEquals("KB-001", byId.getSku());
assertEquals("Bàn phím", bySku.getName());
assertNotNull(byId.getPrice());
assertEquals(
    0,
    new java.math.BigDecimal("450000.00").compareTo(byId.getPrice())
);
```

The assert methods belong to the application's testing framework. This test assumes the schema/fixture is prepared and required parameters have been validated by the calling layer.

Multiple include sites must be tested because each site can pass a different set of properties. A passing `findById` case does not prove `findBySku` used the `item` alias correctly.

For a dual-role query, use two products with different ids, SKUs, and prices. Confirm each association receives the right data rather than only checking that both objects are non-null.

When modifying a shared fragment:

- Identify dependent statements and the property sets being passed.
- Check commas, source aliases, and output labels in each context with a different shape.
- Check the result map or child map receiving the corresponding prefix.
- If the fragment contains dynamic tags, add test cases for runtime branches present/absent per the contract.

This serves as testing guidance for learners; proper configuration expansion and proper SQL execution are two layers that must be verified in the application.

## 14. Quick diagnostic table

| Symptom | Cause to check |
| --- | --- |
| SQL still contains unresolved alias token | Missing property, wrong name, or wrong include scope |
| SQL reads p.id but FROM only has item | `sourceAlias` value does not match the usage site |
| `?` appears in a column/alias position | Used a value placeholder for an identifier |
| Mapper unexpectedly requires an alias parameter | Static property was not resolved and is being interpreted at runtime |
| DTO has null fields even though SQL returns data | `outputPrefix` label does not match `resultMap` |
| Two roles receive mixed-up data | Colliding result prefixes or incorrect child map/prefix |
| Extra comma between fragments | Separator ownership not agreed upon |
| A fragment change affects multiple queries | Shared contract and dependencies not checked |
| `status` property has a value yet `#{status}` does not receive it | Confused include property with Java parameter |
| Real SQL is hard to understand | Too many include layers or too many structural properties |

Fix at the right phase: include structural errors require checking configuration and expansion; input value errors require checking Mapper parameters and placeholders. Do not swap `${...}` and `#{...}` without first determining whether that part is an identifier or data.

## 15. Practice exercises

### Exercise 1: varying source alias

Create an employee column fragment that takes `sourceAlias`. Use it in two queries with aliases `e` and `employee_row`, keeping output labels stable to share the same `resultMap`.

### Exercise 2: two roles in one result

An order has a buyer and a seller from the same table. Create a fragment accepting an alias and `outputPrefix`, then tabulate the required labels for two associations using different prefixes.

### Exercise 3: distinguishing two kinds of parameters

Given the fragment `${sourceAlias}.status = #{status}`. Identify which value belongs to an include property, which belongs to a Mapper method, and why passing `<property name="status" value="ACTIVE" />` does not create a Java parameter of the same name.

### Exercise 4: forwarding properties

Write an outer wrapper include receiving `tableAlias`, then forwarding it as `sourceAlias` to a child fragment. Draw the value flow and explain when each step is resolved.

### Exercise 5: finding a contract error

An include site changes `outputPrefix` from `product_` to `item_` while keeping the same `resultMap`. Write structural and data expectations that detect the error even though the SQL query still returns one row.

## 16. Takeaways

Properties inside `<include>` adjust a fragment using static configuration values such as source aliases and label prefixes. They are not JDBC arguments and do not automatically appear as properties of the runtime parameter object.

Keep structural parts clearly owned within the Mapper, continue using `#{...}` for per-call data, and verify both the expanded SQL and the results across shared usage sites. Reuse is valuable when it keeps contracts easy to understand, easy to cross-check, and low in implicit dependencies.
