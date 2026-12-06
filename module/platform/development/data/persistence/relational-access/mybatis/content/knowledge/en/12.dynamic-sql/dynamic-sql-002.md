# Adding Query Conditions with if

In MYBATIS, the application deliberately writes SQL and maps parameters and results back to Java. A search feature often has multiple optional filters: status, name, price range, or stock quantity. Rather than creating a separate statement for every combination, the `<if>` element lets you include an SQL fragment when its conditional expression evaluates to true.

This lesson belongs to the **Dynamic SQL** chapter, focusing on adding conditions intentionally, handling `null`, empty strings, `false`, and `0`, while keeping the `WHERE` structure valid. The examples connect Mappers, result mapping, and testing with realistic requirements of a Java or Spring Boot application.

## 1. Objectives

After this lesson, you will be able to:

- Explain when MyBatis evaluates `<if test="...">`.
- Write optional filters using multiple independent `<if>` elements.
- Keep `WHERE`, `AND`, parentheses, and parameters consistent.
- Distinguish omitting a filter from filtering by `false`, `0`, or SQL `NULL`.
- Use correct paths with JavaBeans and `@Param`.
- Test condition combinations that could break query syntax or semantics.

## 2. if Selects SQL Fragments, Not Table Rows

Basic structure:

```xml
<if test="status != null">
    AND p.status = #{status}
</if>
```

MyBatis evaluates the `test` expression against the parameter object to decide whether to include the body content in the generated SQL.

Overview flow:

```text
Java parameters
    → evaluate test expressions
    → build SQL and bound parameter list
    → JDBC sends statement to database
    → database filters rows according to SQL
    → MyBatis maps results back to Java
```

If `status = null`, the `AND p.status = ...` fragment does not appear. If `status = "ACTIVE"`, that fragment is included and the value is bound via JDBC.

`test` is not an SQL condition sent verbatim to the database. Neither is `<if>` an `IF` function or `CASE` expression of a SQL dialect. The database is not yet involved in evaluating rows when MyBatis decides whether to include an SQL fragment.

### 2.1. test and Placeholders Solve Two Separate Problems

| Component | Role |
| --- | --- |
| `test="status != null"` | Decides whether the SQL structure contains that condition |
| `#{status}` | Supplies the parameter value for the selected SQL fragment |

Do not write `test="#{status} != null"`. Inside `test`, use property names and OGNL expressions; inside the SQL body, use MyBatis placeholders for values.

## 3. Independent if Elements Can All Be Included

```xml
<if test="status != null">
    AND p.status = #{status}
</if>

<if test="minPrice != null">
    AND p.price &gt;= #{minPrice}
</if>
```

If both tests are true, the SQL contains both conditions, joined by `AND` in this example. There is no "run only the first branch" behavior like an `if`–`else if` chain.

| status | minPrice | Included Fragment |
| --- | --- | --- |
| `null` | `null` | Neither filter |
| `ACTIVE` | `null` | Status filter |
| `null` | `100000` | Minimum price filter |
| `ACTIVE` | `100000` | Both status and price filters |

If business logic requires choosing only one branch, you may need `choose` with `when`/`otherwise`, or a different parameter design. Do not use multiple independent `<if>` elements and assume they are mutually exclusive.

## 4. Example: Searching Products with Multiple Optional Filters

### 4.1. Illustrative Schema

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    category_id BIGINT,
    status VARCHAR(20) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    enabled BOOLEAN NOT NULL,
    stock_quantity INTEGER NOT NULL,
    UNIQUE (tenant_id, sku)
);
```

The `BOOLEAN` syntax should be adjusted if your database engine represents flags differently. The principle of distinguishing `null` from `false` in Java input remains the same.

Assumed search contract:

- `tenantId` is mandatory and supplied by a trusted application context.
- `filter` may be `null`, meaning no optional filters are added.
- A filter property being `null` means that filter is not used.
- Minimum/maximum prices are inclusive.
- `enabled = false` is a meaningful filter request, not "do not filter".
- `minimumStock = 0` is also a valid value.
- `namePattern` is a `LIKE` pattern already prepared by the caller according to the search contract.

### 4.2. Filter JavaBean

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductFilter {
    private Long categoryId;
    private String status;
    private String namePattern;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;
    private Boolean enabled;
    private Integer minimumStock;

    public Long getCategoryId() { return categoryId; }
    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getNamePattern() { return namePattern; }
    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public BigDecimal getMaxPrice() { return maxPrice; }
    public void setMaxPrice(BigDecimal maxPrice) {
        this.maxPrice = maxPrice;
    }

    public Boolean getEnabled() { return enabled; }
    public void setEnabled(Boolean enabled) { this.enabled = enabled; }

    public Integer getMinimumStock() { return minimumStock; }
    public void setMinimumStock(Integer minimumStock) {
        this.minimumStock = minimumStock;
    }
}
```

Using wrappers `Boolean`, `Integer`, `Long` lets `null` represent the "not provided" state. With `boolean` or `int`, defaults `false` and `0` cannot be distinguished on their own from an explicit user choice.

### 4.3. Result Element Type

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private Boolean enabled;
    private Integer stockQuantity;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }

    public Boolean getEnabled() { return enabled; }
    public void setEnabled(Boolean enabled) { this.enabled = enabled; }

    public Integer getStockQuantity() { return stockQuantity; }
    public void setStockQuantity(Integer stockQuantity) {
        this.stockQuantity = stockQuantity;
    }
}
```

### 4.4. Mapper Interface

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );
}
```

The names in `@Param` are part of the contract with the XML. Tests and placeholders access `filter.status`, `filter.minPrice`, while the mandatory scope uses `tenantId`.

### 4.5. Complete Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <resultMap id="productViewMap"
               type="com.example.product.ProductView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="sku" column="sku" />
        <result property="name" column="product_name" />
        <result property="price" column="price" />
        <result property="enabled" column="enabled" />
        <result property="stockQuantity" column="stock_quantity" />
    </resultMap>

    <select id="search" resultMap="productViewMap">
        SELECT
            p.id,
            p.sku,
            p.product_name,
            p.price,
            p.enabled,
            p.stock_quantity
        FROM product p
        <where>
            p.tenant_id = #{tenantId}

            <if test="filter != null and filter.categoryId != null">
                AND p.category_id = #{filter.categoryId}
            </if>

            <if test="filter != null and filter.status != null and filter.status != ''">
                AND p.status = #{filter.status}
            </if>

            <if test="filter != null and filter.namePattern != null and filter.namePattern != ''">
                AND p.product_name LIKE #{filter.namePattern}
            </if>

            <if test="filter != null and filter.minPrice != null">
                AND p.price &gt;= #{filter.minPrice}
            </if>

            <if test="filter != null and filter.maxPrice != null">
                AND p.price &lt;= #{filter.maxPrice}
            </if>

            <if test="filter != null and filter.enabled != null">
                AND p.enabled = #{filter.enabled}
            </if>

            <if test="filter != null and filter.minimumStock != null">
                AND p.stock_quantity &gt;= #{filter.minimumStock}
            </if>
        </where>
        ORDER BY p.id
    </select>

</mapper>
```

`tenantId` is not inside an optional `<if>`. The service layer must validate it before the Mapper call; do not turn missing tenant information into a request to read every tenant's data.

The example omits pagination to focus on condition structure. On screens with large data volumes, a result-limit/sorting contract must be designed separately rather than leaving a query unconstrained when optional filters are absent.

## 5. Inspecting Generated SQL for a Specific Combination

Caller side:

```java
ProductFilter filter = new ProductFilter();
filter.setStatus("ACTIVE");
filter.setMinPrice(new java.math.BigDecimal("100000.00"));
filter.setEnabled(Boolean.FALSE);
filter.setMinimumStock(0);

List<ProductView> products = mapper.search(7L, filter);
```

Structurally, the SQL can be represented as:

```sql
SELECT
    p.id,
    p.sku,
    p.product_name,
    p.price,
    p.enabled,
    p.stock_quantity
FROM product p
WHERE p.tenant_id = ?
  AND p.status = ?
  AND p.price >= ?
  AND p.enabled = ?
  AND p.stock_quantity >= ?
ORDER BY p.id;
```

Corresponding bound value list:

```text
7
ACTIVE
100000.00
false
0
```

`categoryId`, `namePattern`, and `maxPrice` were not supplied, so those conditions are absent. Both `false` and `0` are still used because the tests check presence with `!= null`.

If `mapper.search(7L, null)` is called under the example contract, the SQL still contains `WHERE p.tenant_id = ?`. Optional filters do not make the mandatory scope disappear.

## 6. Keeping WHERE Valid When Conditions Are Absent

### 6.1. Error-Prone Ways of Writing

```xml
SELECT id, product_name
FROM product
WHERE
<if test="status != null">
    status = #{status}
</if>
```

If `status = null`, the SQL retains a bare `WHERE` with no condition.

Another mistake:

```xml
WHERE
<if test="status != null">
    AND status = #{status}
</if>
```

When the test is true, this can produce `WHERE AND ...` if there is no prefix-handling mechanism.

### 6.2. where Helps Assemble the Structure

```xml
<where>
    <if test="status != null">
        AND status = #{status}
    </if>
    <if test="minPrice != null">
        AND price &gt;= #{minPrice}
    </if>
</where>
```

This snippet uses a parameter with direct `status` and `minPrice` properties, unlike the `filter.*` paths in the full example.

`<where>` adds the keyword when there is content and strips a leading `AND`/`OR` prefix from the assembled content as needed. If there are no conditions, it does not emit an empty `WHERE` clause.

However, SQL without a `WHERE` clause may be a broader query than intended. `<where>` solves syntax, not which data scope is permitted to be queried.

### 6.3. Fixed Conditions Are Another Way to Organize

If there is always a mandatory tenant, you can write:

```xml
WHERE p.tenant_id = #{tenantId}
<if test="filter != null and filter.status != null">
    AND p.status = #{filter.status}
</if>
```

Or some projects use `WHERE 1 = 1` to chain `AND` clauses. Both approaches still require a clear filter and data-scope contract. `<where>` is usually more useful when all conditions are optional or a uniform assembly convention is desired.

Do not write an outer `WHERE` and wrap an inner `<where>` inside it, as that can produce two `WHERE` keywords.

## 7. Distinguishing Input Value Types

### 7.1. null and Empty Strings

```xml
<if test="filter != null and filter.status != null and filter.status != ''">
    AND p.status = #{filter.status}
</if>
```

This check skips `null` and `""`, but does not treat `"   "` as empty on its own.

Normalize data at the application boundary before calling the Mapper, for example:

```java
String normalized = rawStatus == null ? null : rawStatus.trim();
if (normalized != null && normalized.isEmpty()) {
    normalized = null;
}
filter.setStatus(normalized);
```

This snippet assumes `filter` has already been initialized and `rawStatus` is the input. After normalization, you still need to check whether the status belongs to the set of valid values. `<if>` does not replace business validation.

### 7.2. false Is a Data-Bearing Choice

Do not write:

```xml
<if test="filter.enabled">
    AND p.enabled = #{filter.enabled}
</if>
```

if you need to support both "enabled only" and "disabled only". Testing by boolean truthiness will not add the condition when the value is `false`.

Use:

```xml
<if test="filter != null and filter.enabled != null">
    AND p.enabled = #{filter.enabled}
</if>
```

The filter has three states:

| enabled | Meaning |
| --- | --- |
| `null` | Do not filter by flag |
| `true` | Fetch only enabled products |
| `false` | Fetch only disabled products |

### 7.3. 0 Differs from Not Provided

If `minimumStock = 0` is valid, do not use a test based on numeric truthiness as a presence check. Use `minimumStock != null` and validation for the valid numeric domain.

This also holds for a zero price or numeric codes where 0 has domain meaning. Do not tack `number != ''` onto numeric checks as a habit carried over from strings; the expression can cause unnecessary type conversion and misrepresents the contract.

### 7.4. Omitting a Condition Differs from Searching for SQL NULL

If `categoryId = null` means "do not filter", `<if>` omits the category condition. It does not mean "fetch only products with no category".

To find records with no category, an explicit input option is needed, producing:

```sql
p.category_id IS NULL
```

Do not use `p.category_id = #{categoryId}` with a null value as a substitute for `IS NULL`. Equality comparison with SQL `NULL` does not have the same semantics.

If both "uncategorized" and a specific `categoryId` option exist, validate or use an appropriate branching structure to avoid generating two contradictory conditions.

## 8. OGNL in test: Clear Names, Right Types, and Null Guards

`test` expressions use OGNL to access parameter objects.

### 8.1. Guarding Nested Objects

```xml
<if test="filter != null and filter.categoryId != null">
```

places the outer object check before accessing the property. For deeper structures, apply the same principle:

```xml
<if test="filter != null and filter.owner != null and filter.owner.id != null">
    AND p.owner_id = #{filter.owner.id}
</if>
```

This is an extended example assuming the filter and schema have the corresponding properties and columns. Do not copy it into the main Mapper if the model does not yet have them.

### 8.2. @Param Names Determine the Path

With `@Param("filter") ProductFilter filter`, use `filter.status`. If the Mapper takes a single JavaBean directly without `@Param`, the path can be `status`.

The variable name in the Java signature does not substitute for the name declared via `@Param`. Changing the annotation from `filter` to `criteria` requires updating tests and placeholders consistently.

### 8.3. Single-Character String Literals Need Clear Typing

When comparing a status string, the following avoids misinterpreting a one-character literal as a character instead of a string in an OGNL expression:

```xml
<if test='filter != null and "A".equals(filter.status)'>
    AND p.status = #{filter.status}
</if>
```

This example only illustrates string comparison in `test`. When you only need to check whether a status filter is present, using `!= null` as in the main section remains clearer than embedding business logic in XML.

### 8.4. Do Not Turn test into a Business Logic Layer

Short tests are suited for deciding whether to include an SQL fragment. Normalizing multiple fields, calling services, checking permissions, or calculating prices should not become a long, hard-to-test OGNL expression.

Prepare a valid filter object beforehand, and let XML describe the query structure.

## 9. XML Characters and SQL Comparison Operators

In Mapper XML, the less-than sign must be represented validly:

```xml
AND p.price &lt;= #{filter.maxPrice}
```

The database receives the `<=` operator; `&lt;` satisfies XML syntax.

Another option is to use CDATA only around the expression containing special characters:

```xml
<if test="filter != null and filter.maxPrice != null">
    AND p.price <![CDATA[ <= ]]> #{filter.maxPrice}
</if>
```

Do not wrap an entire block containing `<if>` in one large CDATA section and expect MyBatis to still process that tag as a dynamic element. Content inside CDATA is plain text to the XML parser.

Similarly, if special characters are needed directly inside the `test` attribute, write and escape the expression according to proper XML syntax. Words like `and` and `or` can keep expressions readable instead of creating hard-to-maintain symbol chains.

## 10. LIKE Still Needs Its Own Search Contract

In the example:

```xml
AND p.product_name LIKE #{filter.namePattern}
```

the pattern value is passed via a placeholder. The caller can prepare:

```java
filter.setNamePattern("%bàn phím%");
```

This means searching by a pattern containing that string, subject to the database's case-sensitivity and collation rules.

You must decide whether users enter a pattern or plain text:

- If input is a pattern, `%` and `_` are meaningful characters in `LIKE`.
- If input needs to match those characters literally, an escape rule and `ESCAPE` clause suited to the dialect are required.

Binding parameters with `#{...}` treats the value as statement data; it does not strip wildcard meaning in `LIKE`.

Do not use:

```xml
AND p.product_name LIKE '%${filter.namePattern}%'
```

to concatenate arbitrary request strings into SQL. `${...}` injects text into the statement; `<if>` does not turn that text substitution into parameter binding.

## 11. AND/OR Groups Must Have Proper Parentheses

Suppose an option searches by SKU or name, while still scoping to the tenant:

```sql
WHERE p.tenant_id = ?
  AND p.sku = ?
   OR p.product_name LIKE ?
```

Due to operator precedence, the condition may be evaluated in a way that lets the name branch escape the intended tenant scope.

The correct structure for the contract "within tenant, match SKU or name" is:

```sql
WHERE p.tenant_id = ?
  AND (
      p.sku = ?
      OR p.product_name LIKE ?
  )
```

When building groups with `<if>`, ensure parentheses have valid content for every combination. `<where>` only helps with leading prefixes in its scope; it does not infer parentheses and does not fix arbitrary ungrouped `OR` chains.

If the number of options and branches becomes complex, redesign the condition group using supporting elements like `trim`, `choose`, or separate queries with explicit contracts. Do not just add more `<if>` tags and hope every combination is logically sound.

## 12. Validating Ranges and Mandatory Conditions Before the Mapper

Two independent price tests form a range:

```xml
<if test="filter != null and filter.minPrice != null">
    AND p.price &gt;= #{filter.minPrice}
</if>
<if test="filter != null and filter.maxPrice != null">
    AND p.price &lt;= #{filter.maxPrice}
</if>
```

However, they do not validate `minPrice <= maxPrice` on their own.

A validation snippet in Java:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Missing tenantId");
}

if (filter != null) {
    if (filter.getMinPrice() != null
            && filter.getMaxPrice() != null
            && filter.getMinPrice().compareTo(filter.getMaxPrice()) > 0) {
        throw new IllegalArgumentException("Invalid price range");
    }

    if (filter.getMinimumStock() != null
            && filter.getMinimumStock() < 0) {
        throw new IllegalArgumentException("Invalid minimum stock");
    }
}
```

These checks assume placement in the service layer or query-preparation layer. Rules for negative prices, valid statuses, and tenant access permissions must be added according to the actual business domain.

A filter missing mandatory information should not turn into a broad query just because `<if>` sees a null value and omits a condition. In particular, never reuse an optional search fragment verbatim for `UPDATE` or `DELETE` where all conditions could disappear at once.

## 13. Testing Meaningful Combinations

The tests below are practical guidance for an application, assuming test data and a testing framework are set up. Do not just verify that the XML loads; go through the Mapper to verify dynamic SQL and actual data.

A dataset that distinguishes branches can look like:

| id | tenant | status | price | enabled | stock |
| --- | --- | --- | --- | --- | --- |
| 10 | 7 | ACTIVE | 100000 | true | 5 |
| 11 | 7 | ACTIVE | 200000 | false | 0 |
| 12 | 7 | INACTIVE | 300000 | true | 10 |
| 20 | 8 | ACTIVE | 100000 | true | 5 |

The data must have valid values for the remaining schema columns, such as distinct SKUs and clear names.

### 13.1. null Does Not Drop the Tenant Scope

```java
List<ProductView> products = mapper.search(7L, null);
assertEquals(3, products.size());
assertEquals(Long.valueOf(10L), products.get(0).getId());
assertEquals(Long.valueOf(12L), products.get(2).getId());
```

Product `20` from another tenant must not appear even though it has the same status and price.

### 13.2. false Still Adds the Condition

```java
ProductFilter filter = new ProductFilter();
filter.setEnabled(Boolean.FALSE);

List<ProductView> products = mapper.search(7L, filter);
assertEquals(1, products.size());
assertEquals(Long.valueOf(11L), products.get(0).getId());
assertEquals(Boolean.FALSE, products.get(0).getEnabled());
```

This case catches tests that rely on boolean truthiness instead of presence.

### 13.3. Multiple if Branches Participate Together and Preserve Range Bounds

```java
ProductFilter filter = new ProductFilter();
filter.setStatus("ACTIVE");
filter.setMinPrice(new java.math.BigDecimal("100000"));
filter.setMaxPrice(new java.math.BigDecimal("100000"));

List<ProductView> products = mapper.search(7L, filter);
assertEquals(1, products.size());
assertEquals(Long.valueOf(10L), products.get(0).getId());
```

If one price branch is not added properly or a bound uses a different comparison operator, expected results may change.

### 13.4. Cases to Add According to the Contract

| Case | What to Verify |
| --- | --- |
| Null filter and empty filter | No invalid WHERE/AND generated; mandatory conditions preserved |
| Each individual filter | Correct branch and parameter path |
| Multiple filters true simultaneously | Conditions applied together |
| Price 0, minimum stock 0 | Valid values not dropped by truthiness test |
| Empty string, whitespace-only | Normalization and validation policy correct |
| Inverted price range | Rejected per contract before querying |
| LIKE pattern with wildcards | Pattern or escape semantics match decision |
| No matching rows | Empty collection, not a mapping error |
| OR group | Mandatory conditions still apply to the whole group |

It is not necessary to enumerate every combination of dozens of flags if they do not create distinct logic. Cover boundaries, interactions, and combinations that could break syntax, scope, or filter semantics.

You can inspect SQL/`BoundSql` and parameters to diagnose which fragments were added, though comparing formatted SQL strings does not replace verifying correct data. Be mindful of sensitive data when configuring logging in a real application.

## 14. Common Mistakes

| Symptom | Cause to Inspect |
| --- | --- |
| SQL has empty WHERE or WHERE AND | Clause assembly lacks prefix handling |
| Passing false still returns true rows | Test checks flag truthiness instead of `!= null` |
| Price or quantity 0 is skipped | Using a presence condition of the wrong type |
| Missing filter causes property access error | Outer object unguarded or non-null not enforced |
| Test cannot find property | Path does not match `@Param`/JavaBean |
| Multiple filters given but only one branch wanted | Using independent ifs for a mutually exclusive requirement |
| SQL runs without error but returns too broadly | Mandatory condition wrapped in optional if or broken OR group |
| Searching for null gives unexpected results | Using equality comparison instead of IS NULL |
| XML fails to load | Unescaped less-than sign or invalid XML structure |
| if tag appears as literal text | Dynamic tag placed inside CDATA or wrong SQL source configuration |

Fix according to the parameter contract and generated SQL. Do not change `#{...}` to `${...}` just to work around a parameter-name error; that changes the binding mechanism instead of fixing the path.

## 15. Practice Exercises

### Exercise 1: Writing Three Independent Filters

Given a book filter with `authorId`, `titlePattern`, and `minimumPrice`, write a book search statement using `<where>` and `<if>`, identifying which fields are optional and which must be validated before calling the Mapper.

### Exercise 2: Three-State Boolean

Design `Boolean archived` where null means do not filter, true fetches only archived items, and false fetches only unarchived items. Write the corresponding test and SQL, and pick data that catches the case where false is ignored.

### Exercise 3: Strings and Numbers Follow Different Rules

Explain why checking `name != null and name != ''` may suit a string, but should not be copied verbatim to an `Integer quantity` property. Write the rule where `quantity = 0` is valid.

### Exercise 4: NULL Contract

A filter requires "do not filter category", "belongs to category 5", and "has no category". Propose inputs that distinguish the three cases and write appropriate SQL. State how to block conflicting selections.

### Exercise 5: Searching by SKU or Name Group

Within a mandatory tenant scope, search for products matching SKU or name. Write proper parentheses and test data with a same-named product in another tenant to confirm scope is not widened.

## 16. Summary

`<if>` decides whether an SQL fragment is added based on Java parameters. Multiple independent `<if>` elements can participate together; `#{...}` binds values for the selected fragments.

Distinguish null, empty, false, 0, and SQL NULL according to the input contract. Keep `WHERE`/`AND`/`OR` structures valid, do not make mandatory conditions optional, and test branches with sufficiently distinct data to catch incorrect filtering.
