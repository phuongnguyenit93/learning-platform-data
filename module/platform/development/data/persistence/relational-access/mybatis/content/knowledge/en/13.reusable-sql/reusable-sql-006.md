# Reusing Conditions Without Hiding Query Rules

In MYBATIS, the application actively writes SQL and declares how parameters and results map to Java. When a screen has a list query and a count query, or multiple read operations apply the same data scope, duplicating conditions easily leads to updating one place and missing another. `<sql>` fragments and `<include>` help share those parts.

However, reuse is not merely moving a `WHERE` string somewhere else. If a fragment hides mandatory conditions, depends on aliases, adds JOINs on its own, or carries special branches for multiple use cases, readers may no longer understand which data a statement actually selects.

This lesson belongs to the **Reusable SQL** chapter and focuses on sharing conditions while keeping query rules visible. The content connects dynamic SQL, Mappers, resultMaps, testing, and query optimization, applying whether using `SqlSession` directly or integrating MyBatis into Spring Boot.

## 1. Objectives

After this lesson, you can:

- Distinguish mandatory scope, optional filters, and operation-specific conditions.
- Define the contract of a condition fragment.
- Share conditions between a list query and a count query without mixing in sorting/pagination.
- Keep aliases, parameters, and AND/OR grouping clear.
- Recognize when the same expression has different meanings in WHERE versus ON.
- Verify dependent statements when modifying a shared fragment.

## 2. A few identical lines of SQL do not necessarily mean the same rule

Two queries both contain:

```sql
status = ?
```

but one filters product status while the other filters order status. They look syntactically alike without necessarily sharing the same parameter contract, value set, or business meaning.

A useful reuse boundary typically corresponds to a nameable rule:

```text
Product scope within a tenant.
Only non-soft-deleted products.
Catalog product search filters.
Orders that have at least one matching line item.
```

Names such as `commonWhere`, `condition1`, or `allFilters` do not tell which rules are applied. When you have to open a fragment just to know whether a query excludes soft-deleted products, a good name tells readers where to check; a vague name makes that dependency easy to overlook.

Reuse should be based on stable meaning and scope, not merely on matching lines of text.

## 3. Classifying conditions before splitting fragments

| Condition group | Example | Required handling |
| --- | --- | --- |
| Mandatory scope | `tenant_id = #{tenantId}` | Do not turn into optional when input is missing |
| Visibility policy of a query group | `deleted_at IS NULL` | Name clearly and use in the right operations |
| Optional filters | status, price, keyword | Have a clear null/empty contract and dedicated parameters |
| Specific conditions | ID to read, version on update | Usually belong directly on the statement owning the operation |
| Result shaping | sorting, limits, aggregation | Do not stuff into shared filter fragments merely for convenience |

A condition like soft delete may be mandatory for public queries yet not apply to a recovery screen. Do not label it a universal rule for all queries if different contract groups exist in practice.

## 4. Complete example: searching and counting products

### 4.1. Schema and contract

The example uses PostgreSQL pagination syntax to keep the SQL concrete. For other database engines, adjust the limit clause to the corresponding dialect.

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    deleted_at TIMESTAMP,
    UNIQUE (tenant_id, sku)
);
```

Rules for this list query group:

```text
Always stay within an authorized tenant.
Do not fetch soft-deleted products.
Can filter by status, minimum price, and a text string.
Text matches exact SKU or product name.
A null filter means no optional filters.
The list is ordered by ascending id with limit/offset.
The count query counts all matching products without applying page limits.
```

Blank strings are normalized or rejected before the Mapper. `text` in the example uses equality comparison to keep focus on the reuse contract; if replaced with LIKE, pattern and wildcard rules must also be defined.

### 4.2. Filter object

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSearchFilter {
    private String status;
    private String text;
    private BigDecimal minPrice;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getText() { return text; }
    public void setText(String text) { this.text = text; }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }
}
```

### 4.3. List item object

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String sku;
    private String name;
    private String status;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

### 4.4. Mapper interface

```java
package com.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    List<ProductSummary> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductSearchFilter filter,
        @Param("limit") int limit,
        @Param("offset") long offset
    );

    long countMatching(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductSearchFilter filter
    );
}
```

The list and count methods take the same parameter name for the filter. Limit and offset belong only to the list method and are not data that filter fragments may demand.

### 4.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductQueryMapper">

    <sql id="productTenantScope">
        AND p.tenant_id = #{tenantId}
    </sql>

    <sql id="productNotDeletedCondition">
        AND p.deleted_at IS NULL
    </sql>

    <sql id="productSearchConditions">
        <if test="filter != null and filter.status != null">
            AND p.status = #{filter.status}
        </if>

        <if test="filter != null and filter.text != null">
            AND (
                p.sku = #{filter.text}
                OR p.product_name = #{filter.text}
            )
        </if>

        <if test="filter != null and filter.minPrice != null">
            AND p.price &gt;= #{filter.minPrice}
        </if>
    </sql>

    <resultMap id="productSummaryMap"
               type="com.example.catalog.ProductSummary"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="sku" column="sku" />
        <result property="name" column="product_name" />
        <result property="status" column="status" />
        <result property="price" column="price" />
    </resultMap>

    <select id="search" resultMap="productSummaryMap">
        SELECT
            p.id,
            p.sku,
            p.product_name,
            p.status,
            p.price
        FROM product p
        <where>
            <include refid="productTenantScope" />
            <include refid="productNotDeletedCondition" />
            <include refid="productSearchConditions" />
        </where>
        ORDER BY p.id
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="countMatching" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM product p
        <where>
            <include refid="productTenantScope" />
            <include refid="productNotDeletedCondition" />
            <include refid="productSearchConditions" />
        </where>
    </select>

</mapper>
```

Right at each statement, readers see the three decisions applied: tenant scope, soft-delete exclusion, and search filters. Sorting/limiting appears only in the list query, while the counting method remains visible in the count query.

The short fragments in the example serve places where sharing is already needed. If a rule is used only once and extracting it does not aid clarity, keep it directly in the statement.

## 5. A fragment's contract must state what it owns

For example, `productSearchConditions` has the contract:

```text
Context:
    Alias p is already present in FROM or JOIN.
    Parameter filter has the exact name and may be null.

Contents:
    Only generates optional conditions joined with AND.
    A text group preserves its own OR parentheses.

Does not own:
    Outer WHERE.
    Tenant scope.
    Soft-delete exclusion rule.
    ORDER BY, LIMIT, OFFSET.
    Returned column list or resultMap.
```

The scope fragments in the example also start with AND. `<where>` on the outer statement owns the WHERE keyword and trims the leading prefix appropriately.

Do not place a fragment containing `WHERE` inside another `<where>`. Do not use an AND-prefixed fragment in a context lacking a preceding clause or corresponding trimming mechanism.

These conventions must be preserved when editing fragments. Adding `ORDER BY` into a condition fragment can cause the list query to generate two sort clauses and the count query to carry an unsuitable structure.

## 6. Keeping mandatory conditions truly mandatory

An easy mistake to make:

```xml
<sql id="optionalTenant">
    <if test="tenantId != null">
        AND p.tenant_id = #{tenantId}
    </if>
</sql>
```

If tenant is missing, the fragment produces no condition. It turns required data into optional data instead of failing or handling per contract.

For the main example, the service layer must validate before the Mapper:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Thiếu tenantId");
}
if (limit <= 0 || limit > maximumPageSize || offset < 0) {
    throw new IllegalArgumentException("Thông số trang không hợp lệ");
}
```

`maximumPageSize` is an application-defined limit. The tenant must come from or be verified by the appropriate access-control context, not merely be a number present in the request.

Naming a fragment clearly does not automatically enforce that every Mapper in the system uses it. A statement forgetting an include is still a bug that must be caught through code organization, reviews, and data-scope testing.

If a group of queries needs different mandatory rules, name and organize that group explicitly. Do not add an arbitrary flag allowing callers to turn off shared query scope without that decision being visible at the call site.

## 7. An OR group should guard its own logic boundaries

The text fragment in the example contains:

```sql
AND (
    p.sku = ?
    OR p.product_name = ?
)
```

Parentheses are part of the group's contract. Do not force outer statements to know there is an OR inside the fragment and remember to add parentheses themselves.

If parentheses are omitted:

```sql
WHERE p.tenant_id = ?
  AND p.deleted_at IS NULL
  AND p.sku = ?
   OR p.product_name = ?
```

the name branch can cause the other conditions to no longer apply to the whole group as expected. The SQL may still be valid, so simply checking Mapper loading will not catch the semantic bug.

When a fragment is composed into a larger expression, identify whether it is:

- A complete AND condition.
- A parenthesized OR group.
- Or just an expression for the outer statement to combine.

Do not use the same fragment as all three without an explicit structural contract.

## 8. Aliases and parameters are dependencies that must be visible

### 8.1. Table aliases

The main fragments use `p`. Calling statements must declare `FROM product p` or a compatible source.

If a query uses `FROM product item`, the fragment does not automatically rewrite `p.status` into `item.status`.

There are two options:

1. Standardize aliases across statements sharing conditions.
2. Use a static `<include>` property when the alias genuinely needs to vary.

Example of the second option:

```xml
<sql id="productTenantScopeByAlias">
    AND ${sourceAlias}.tenant_id = #{tenantId}
</sql>
```

Usage site:

```xml
<include refid="productTenantScopeByAlias">
    <property name="sourceAlias" value="p" />
</include>
```

`p` is a static configuration value supplied by the Mapper. Do not turn it into an arbitrary identifier string coming from users.

### 8.2. Parameter names and meanings

Both example methods have `@Param("filter")`. The fragment reads `filter.status` based on the same parameter contract.

If a statement uses a parameter named `criteria`, the fragment does not automatically look up data under the new name. Do not fix this by adding an overly complex name-remapping layer when aligning the Mapper contract or keeping the condition local is easier to read.

Even when using the same name `status`, make sure it is product status from the same value domain. A fragment shared across multiple entity types just because both have a `status` field easily hides business differences.

## 9. Sharing conditions does not automatically guarantee a correct count

In the example without row-multiplying joins, each row in `product` corresponds to one product, so `COUNT(*)` on the same conditions has a clear meaning.

If a one-to-many tag relationship is added:

```sql
FROM product p
JOIN product_tag pt ON pt.product_id = p.id
```

one product can appear across multiple rows. Using the same WHERE fragment does not automatically make `COUNT(*)` equal the number of distinct products.

Approaches to consider depending on the contract:

- Use EXISTS if you only need to check whether the product has a matching tag.
- Count distinct parent keys using an appropriate construct.
- Build the parent set before paginating/fetching relationships.

Filter fragments can be shared in a sound design, but JOINs, aggregation, and counting units remain the statement's responsibility.

Additionally, count and list are two separate reads. If data changes between the two statements, sharing conditions does not guarantee they see the same snapshot. Consistency requirements must be addressed with transaction boundaries, isolation levels, and application policy.

## 10. Conditions in ON and WHERE can have different meanings

Consider an order query that must preserve parents even when there is no active customer:

```sql
FROM purchase_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
   AND c.status = 'ACTIVE'
```

Moving the same status expression down to WHERE:

```sql
FROM purchase_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
WHERE c.status = 'ACTIVE'
```

can drop orders without a matching customer. The two queries do not have the same contract regarding parent entities.

Therefore, a fragment containing `AND c.status = ...` should not be used anywhere merely because AND-joined syntax works.

Name and describe according to purpose:

```text
Condition restricting the joined customer side.
Condition selecting only orders that have a matching customer.
```

If there is no clear shared contract between the two places, keeping the short expression inline can make the query's meaning easier to evaluate.

## 11. Do not use optional read filters in place of write scope

A search filter may allow all properties to be null. In that case, a list query is still valid and returns many products within the tenant.

If that same fragment is used for DELETE or UPDATE, missing filters can make the write operation broader than "update/delete selected records."

Design hazard to avoid:

```xml
<delete id="deleteSelected">
    DELETE FROM product p
    <where>
        <include refid="productTenantScope" />
        <include refid="productSearchConditions" />
    </where>
</delete>
```

This illustrates a contract hazard; alias syntax for DELETE also depends on dialect. The core issue is that when filter is null, optional selection conditions vanish and the operation can cover the entire tenant.

A write operation must independently define:

- Required key or set of keys.
- Meaning of null/empty lists.
- Status/version conditions if required by business logic.
- Execution permissions and expected affected row count.
- Transactions when the operation spans multiple statements.

A stable scope piece such as tenant can be shared if it matches the contract, but do not infer that an entire read filter is sufficient to constrain writes.

## 12. When to extract or keep conditions local

### 12.1. Clear business exceptions exist

A recovery screen needs to view soft-deleted products, whereas the normal list excludes them. The recovery statement can be organized to use only tenant scope and its own soft-delete condition.

Do not add many flags such as `ignoreDeleted`, `adminMode`, `showAll` to a giant fragment if those flags make it hard for readers to recognize each query's rules.

### 12.2. Significant differences in aliases or source data

If reuse requires passing table names, multiple column names, operators, and raw SQL strings, the benefit of reduced duplication may not outweigh the cost of understanding the structure.

Sharing a rule with the same meaning differs from building a generic string-based SQL assembler.

### 12.3. Short conditions that clarify a specific operation

`AND p.id = #{id}` or `AND version = #{expectedVersion}` is usually easier to understand right inside the statement owning the operation. Not every repeated line needs to be extracted into a fragment.

### 12.4. Overly deep include chains

A statement calls a master fragment, which calls multiple layers, each with exceptions, forcing readers to trace through many places to know the actual conditions.

Keep nesting shallow enough to read a query as a complete contract. When a query group has many variants, consider splitting Mappers or fragments by actual purpose instead of just adding intermediate layers.

## 13. Verifying shared rules and specific rules

The snippets below are application testing guidelines, assuming schema, fixtures, and a testing framework are prepared.

### 13.1. Data that exposes missing scope and soft-delete policy

```sql
INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (10, 7, 'KB-001', 'Bàn phím', 'ACTIVE', 100, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (20, 7, 'MS-001', 'Chuột', 'ACTIVE', 200, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (
    30, 7, 'CB-001', 'Bàn phím', 'ACTIVE', 300,
    TIMESTAMP '2026-01-01 09:00:00'
);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (40, 8, 'KB-001', 'Bàn phím', 'ACTIVE', 100, NULL);
```

A soft-deleted product and a product from another tenant with the same matching name are included in the fixture to test rules that must never disappear.

### 13.2. List and count share the same matching set

```java
ProductSearchFilter filter = new ProductSearchFilter();
filter.setText("Bàn phím");

List<ProductSummary> items = mapper.search(7L, filter, 10, 0L);
long total = mapper.countMatching(7L, filter);

assertEquals(1L, total);
assertEquals(1, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
```

Row 30 is excluded by soft delete and row 40 by tenant. If the OR group lacks parentheses or a statement forgets scope, the fixture can expose the bug.

### 13.3. Limit applies only to the list

```java
List<ProductSummary> items = mapper.search(7L, null, 1, 0L);
long total = mapper.countMatching(7L, null);

assertEquals(1, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
assertEquals(2L, total);
```

Do not expect `total == items.size()` for every page. The count describes the matching parent set before pagination.

### 13.4. Cases needed for shared scope

| Case | What to confirm |
| --- | --- |
| Null or empty filter | Tenant and soft delete are still applied |
| Each individual filter | Correct parameter path and expression |
| Multiple filters present together | Groups combine with correct logic |
| Text matching name in another tenant | OR parentheses preserve mandatory scope |
| First page, offset past end | List follows page, total still follows matching set |
| Adding a condition to a shared fragment | Both list and count behave as intended |
| An intentional exception query | Does not accidentally inherit another group's policy |
| Query with row-multiplying join | Counting unit and pagination match contract |

Calling only one statement in tests does not verify that other statements include the fragment in the right context. Checking only that SQL throws no error does not verify data rules are preserved.

## 14. Inspecting actual SQL when diagnosing

When a condition appears missing or extra, inspect `BoundSql` for the loaded statement or appropriate SQL logs in the test environment.

Trace:

```text
Outer statement
    → include list
    → fragments and static properties if any
    → if/choose based on runtime parameters
    → SQL with final placeholders
    → data returned by the database
```

Helpful questions:

- Is the alias used by the fragment present in FROM/JOIN?
- Is there exactly one WHERE in that scope?
- Does every OR group have proper parentheses?
- Do tenant scope and soft delete appear in both statements?
- Did the count query accidentally inherit ORDER BY/LIMIT?
- Does the fragment assume a parameter that exists only on one method?
- Do two statements have the same WHERE but different row counts due to joins?

Do not copy SQL elsewhere and test only the copy, as it can drift from the Mapper the application actually runs. Nor is it necessary to log every sensitive value just to verify condition structure.

## 15. Process for changing a shared condition

A change such as adding a status or soft-delete rule should be treated as a contract change for dependents:

1. Identify which rule the fragment owns and which statements use it.
2. Distinguish requirements applying everywhere from requirements specific to one use case.
3. Keep naming, parameters, and prefix/AND/parenthesis conventions consistent.
4. Check list, count, and variants with different joins or aggregations.
5. Verify both data that must be kept and data that must be excluded.
6. If one place needs an exception, state the exception explicitly rather than creating a hidden flag hard to trace.

When a rule is no longer shared, splitting it is a reasonable change. Do not maintain a central fragment solely to keep duplicated line counts at a minimum.

## 16. Practice exercises

### Exercise 1: classifying conditions

An order query has tenant, soft delete, status, specific ID, and ORDER BY. Identify which parts are mandatory scope, optional filters, specific conditions, and result shaping. Choose which parts are worth sharing between list and count queries.

### Exercise 2: guarding an OR group

Create a fragment searching by code or name. Write a fixture with a row in another tenant matching the name and a soft-deleted row matching the code, then verify mandatory rules still apply to the entire group.

### Exercise 3: count with join

A product has three tags. List and count share a WHERE fragment, yet count uses `COUNT(*)` after joining tags. Explain why condition reuse is not enough and propose a suitable product-selection structure.

### Exercise 4: recovery exception

Design a recovery query viewing soft-deleted products within a tenant. Choose which fragments are shared with normal search and which conditions stay separate so query intent remains clear.

### Exercise 5: different contracts for reads and writes

A search fragment allows a null filter. Analyze what happens if it is used as the sole condition of a command deleting selected IDs, then redesign the write command's scope.

## 17. Takeaways

Sharing conditions is valuable when statements genuinely share a named rule with a clear contract. Keep mandatory scope, optional filters, and per-query decisions visible right at the SQL composition site.

A sound fragment still needs the right context for aliases, parameters, JOINs, logic grouping, counting units, and write scope. Verify dependents with sufficiently discriminating data so reducing duplication never obscures query meaning.
