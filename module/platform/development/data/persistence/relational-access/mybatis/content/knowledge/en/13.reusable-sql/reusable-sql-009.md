# Avoiding Abstracting SQL into Hard-to-Follow Include Chains

In MYBATIS, the application actively writes SQL and declares how parameters and results map to Java objects. `<sql>` and `<include>` help share column lists or conditions with the same meaning. Yet if a statement becomes just a single include that internally calls multiple layers of other fragments, maintainers may have to jump across many places just to tell which table the query reads, what scope it applies, and whether pagination is present.

This lesson belongs to the **Reusable SQL** chapter and focuses on the boundary between helpful reuse and a hard-to-evaluate chain of structural composition. The goal is to keep key decisions visible, share the genuinely stable parts, and verify behavior when simplifying a Mapper.

These principles support Mappers, resultMaps, dynamic SQL, testing, and query optimization in Java or Spring Boot applications. They do not require eliminating includes; they help use includes where duplication is reduced while SQL remains readable.

## 1. Objectives

After this lesson, you can:

- Spot hidden dependencies inside an include chain.
- Decide which parts belong directly on the statement.
- Choose fragments with sufficiently clear contracts and real reuse sites.
- Distinguish XML source structure from the actual SQL executed by the database.
- Simplify a Mapper while preserving parameters, column labels, and query intent.
- Check dependent sites when modifying a shared fragment.

## 2. Reuse must reduce the cost of understanding and changing

A column-list fragment used across three queries can keep result contracts updated consistently. A filter group used in a list and a count query can prevent condition drift.

Conversely, extracting FROM, WHERE, table names, aliases, and individual delimiters into tiny fragments does not necessarily produce independently meaningful units. It may merely move a few lines of SQL out of plain sight into scattered places.

Two questions to consider together:

```text
Does it avoid maintaining the same rule in multiple places?
Can readers still understand the statement and scope of changes directly?
```

Duplicated XML line count is not the only metric. A Mapper that looks short on the surface yet requires opening many layers to understand can be harder to maintain than a slightly longer Mapper with explicit structure.

There is no fixed maximum include depth that fits every project. Depth is a signal to examine, while the real issue is which decisions and dependencies are being hidden.

## 3. Example of an include chain that grew too far

Suppose a configuration has fragments like these:

```xml
<sql id="productProjection">
    p.id,
    p.sku,
    p.product_name,
    p.price
</sql>

<sql id="productSelectAndFrom">
    SELECT <include refid="productProjection" />
    FROM product p
</sql>

<sql id="productReadScope">
    AND p.tenant_id = #{tenantId}
    AND p.deleted_at IS NULL
</sql>

<sql id="productOptionalFilters">
    <if test="filter != null and filter.status != null">
        AND p.status = #{filter.status}
    </if>
    <if test="filter != null and filter.minPrice != null">
        AND p.price &gt;= #{filter.minPrice}
    </if>
</sql>

<sql id="productAllConditions">
    <include refid="productReadScope" />
    <include refid="productOptionalFilters" />
</sql>

<sql id="productWhere">
    <where>
        <include refid="productAllConditions" />
    </where>
</sql>

<sql id="productSearchCore">
    <include refid="productSelectAndFrom" />
    <include refid="productWhere" />
</sql>

<sql id="productSearchTail">
    ORDER BY p.id
    LIMIT #{limit}
    OFFSET #{offset}
</sql>

<sql id="productSearchStatement">
    <include refid="productSearchCore" />
    <include refid="productSearchTail" />
</sql>

<select id="searchPage" resultMap="productSummaryMap">
    <include refid="productSearchStatement" />
</select>
```

This is an illustrative organizational excerpt assuming a suitable namespace and resultMap. Many fragments can accumulate gradually for initially reasonable needs, yet the result is a statement that no longer declares its main decisions at the call site.

To adjust the count query, readers may have to hunt for a low-enough layer to reuse the filters without dragging along SELECT, ORDER BY, or LIMIT. To verify tenant scope, one must trace from the statement through multiple layers down to `productReadScope`.

Dependency path:

```text
searchPage
    → productSearchStatement
        → productSearchCore
            → productSelectAndFrom
                → productProjection
            → productWhere
                → productAllConditions
                    → productReadScope
                    → productOptionalFilters
        → productSearchTail
```

The issue is not that the SQL is necessarily wrong. It may run cleanly, yet routine changes and reviews require tracing too many text-composition details.

## 4. Hidden dependencies in the example

| Dependency | Where is it kept? | Risk when changing |
| --- | --- | --- |
| Alias `p` | FROM in one fragment, conditions in another | Changing alias in one place breaks others |
| Tenant scope | Fragment buried deep inside | A new statement may pick the wrong include level and drop scope |
| Soft delete | Same read scope | Recovery queries may need awkward exceptions |
| Specifically named `filter` | `if` tags inside fragment | Another Mapper using `criteria` is incompatible |
| Limit/offset | Tail | Count or export may accidentally receive pagination |
| Result labels | Projection and resultMap | Editing column list affects receivers elsewhere |
| WHERE/AND | Multiple composition layers | Moving fragments can produce double WHERE or missing keywords |

A generic name like `productSearchStatement` does not tell readers which dependencies are pulled in. To reuse just one piece, one must understand more internal structure than a reuse contract should require.

## 5. Starting simplification from the query contract

Before merging or deleting fragments, describe what each statement must do:

```text
searchPage:
    Read products of the specified tenant.
    Exclude soft-deleted products.
    Filter by status and minPrice if provided.
    Return ProductSummary.
    Sort by ascending id, apply limit/offset.

countMatching:
    Count the same matching product set before pagination.
    No DTO column list or sorting needed.
```

From these two contracts, what is practically shared is the semantically identical search conditions. Each statement's SELECT structure and ending clauses can stay right on the statement.

If a tenant/soft-delete scope is actively shared across many query groups, a clearly named fragment can be kept for that scope. In the following example, the two short conditions are written inline so readers immediately see the mandatory constraints.

This is an organizational choice, not a rule that tenant conditions must never be shared.

## 6. A reorganization that can be read directly

### 6.1. Illustrative schema

The paginated SQL queries below use PostgreSQL syntax. Adjust the dialect if the project uses another database engine.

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

### 6.2. Filter and result types

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductFilter {
    private String status;
    private BigDecimal minPrice;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }
}
```

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSummary {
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

### 6.3. Mapper interface

```java
package com.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    List<ProductSummary> searchPage(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter,
        @Param("limit") int limit,
        @Param("offset") long offset
    );

    long countMatching(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );
}
```

### 6.4. Complete Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductQueryMapper">

    <sql id="optionalProductSearchConditions">
        <if test="filter != null and filter.status != null">
            AND p.status = #{filter.status}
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
        <result property="price" column="price" />
    </resultMap>

    <select id="searchPage" resultMap="productSummaryMap">
        SELECT
            p.id,
            p.sku,
            p.product_name,
            p.price
        FROM product p
        WHERE p.tenant_id = #{tenantId}
          AND p.deleted_at IS NULL
        <include refid="optionalProductSearchConditions" />
        ORDER BY p.id
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="countMatching" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM product p
        WHERE p.tenant_id = #{tenantId}
          AND p.deleted_at IS NULL
        <include refid="optionalProductSearchConditions" />
    </select>

</mapper>
```

Opening `searchPage` reveals the data source, mandatory scope, result type, sorting, and pagination. Opening `countMatching` shows the count query is not dragging along a list projection or tail.

The remaining fragment has a small contract:

```text
Alias p is already declared.
Parameter filter has the same name across usages and may be null.
Only adds optional AND conditions.
Does not own WHERE, JOIN, ORDER BY, or limits.
```

The service layer must still verify that `tenantId` is valid and authorized, `limit` is positive within supported bounds, `offset` is non-negative, and filter values are valid. Include does not perform validation or authorization on behalf of the application.

## 7. Which parts are worth keeping as fragments?

A purpose-based decision table:

| SQL part | When sharing is helpful | When keeping inline is better |
| --- | --- | --- |
| Column list | Multiple queries share the same result contract | Used once or projections differ substantially |
| Search condition group | List and count genuinely filter the same set | Each use case has many specific exceptions |
| A scope rule | Multiple statements actively apply the same policy | Extracting makes a short specific condition harder to spot |
| Relationship JOIN | Same meaning, cardinality, and stable alias | Call sites differ in ON/WHERE or parent-retention goals |
| ORDER BY | A shared order has an explicit contract | Extracted merely to save a few keywords or risks leaking into count |
| Entire SELECT | Very clear organizational need and still easy to trace | Wrapping a single statement through layers adding no meaning |

There is no requirement for a fixed minimum number of usages before extracting. However, a fragment created for "might be needed later" should be judged on current benefit, not solely on hypothetical extensibility.

## 8. A fragment should have a clear grammatical role

A fragment should be recognizable as one of these forms:

```text
Column list with no trailing comma.
Conditions starting with AND, placed inside an existing WHERE.
An OR group preserving its own parentheses.
A complete JOIN with a documented alias.
```

If the same fragment sometimes includes WHERE, sometimes only AND, and sometimes appends ORDER BY depending on flags, outer statements must know too many details to compose it properly.

Useful rules:

- Whichever element opens a parenthesis is responsible for keeping that group valid.
- The statement or an explicit wrapper owns WHERE/SET keywords by contract.
- Commas between projection fragments have a clear owner.
- Used alias scope must be declared.
- Mandatory parameters must not become optional just to make a fragment "usable in more places."

These rules make a fragment behave like a contracted component rather than a string snippet that only parses right in one accidental position.

## 9. Too many structural properties are also a sign

A generic fragment may start with two properties—alias and prefix—and gradually accrue table name, column list, operators, join type, and statement tail.

Conceptual illustration:

```xml
<include refid="genericQuery">
    <property name="source" value="..." />
    <property name="projection" value="..." />
    <property name="joinPart" value="..." />
    <property name="conditionPart" value="..." />
    <property name="tail" value="..." />
</include>
```

This is not a complete runnable configuration. It shows the call site having to supply almost the entire SQL structure as text properties.

If readers must open the fragment to see where strings get concatenated, then jump back to the call site to read each string, the generic mechanism may be making SQL harder to read.

Static properties for aliases or label prefixes can be very useful when needs are clear. Keep the property set small, meaningful, and sourced from controlled configuration. Data for each Mapper call continues to use `#{...}`.

Do not convert these structural properties into arbitrary strings from requests just to avoid writing separate queries. Doing so alters both the contract and SQL construction.

## 10. Naming by meaning and context

Clear names:

```text
optionalProductSearchConditions
visibleProductColumns
orderLineColumns
customerJoinForOrderSummary
```

Names must reflect actual content. `visibleProductColumns` should describe only the projection, not secretly bundle a soft-delete condition just because the word "visible" sounds broad enough to cover both.

Vague names:

```text
aPart
commonSql
baseQuery2
queryBody
allConditions
```

make it hard for readers to know which decisions a fragment owns.

Use short comments to declare dependencies that names cannot express, such as "requires alias p and parameter filter." Do not compensate for an obscure structure with a page of comments that easily falls out of sync with the SQL on edits.

If a fragment serves multiple Mappers, clear ownership and usage scope are needed. A system-wide fragment dump makes small edits for one use case affect unrelated query groups with different contracts.

## 11. Include does not create an extra database query

An include chain is a way of organizing SQL source in configuration. MyBatis expands fragments to build a statement; the database receives the generated SQL rather than executing each include as a separate call.

Therefore:

```text
10 includes in one statement
does not mean
10 JDBC queries.
```

Simplifying includes primarily improves readability, reviewability, and modifiability. If the final SQL, parameter values, and execution settings remain identical, do not promise faster queries solely because XML has fewer fragments.

Performance must be examined in the real SQL: JOINs, projection, conditions, indexes, execution plan, row counts, and actual statement count.

Also distinguish include from nested select in resultMap. An association using another statement can trigger additional queries; that is a relationship-fetching mechanism, distinct from composing configuration fragments.

## 12. Do not force one fragment across different contracts

Several differences should remain visible:

### 12.1. List and count

Filters can be shared, but count does not need the same projection, sorting, or limits. With a one-to-many join, the right counting unit must also be chosen; sharing WHERE does not guarantee `COUNT(*)` equals the parent count.

### 12.2. List and export

Identical filtering conditions do not mean identical page limits or columns. A tail fragment containing LIMIT can unintentionally truncate export data.

### 12.3. Normal read and soft-delete recovery

One query must exclude deleted records while another may need to search those exact records. If a shared fragment keeps accumulating flags to invert policy, separate statements can be clearer.

### 12.4. Reads and writes

A search filter allowing all optional fields to be absent does not automatically become a safe scope for UPDATE/DELETE of selected rows. Key conditions, version, empty lists, and write permissions need their own contract.

### 12.5. JOINs at different positions

A condition in a LEFT JOIN's ON clause can retain parents, whereas the same expression in WHERE can drop them. Do not place them in a shared fragment merely because the condition text looks the same.

These differences are not obstacles to hide behind configuration flags. They are query rules that need to be seen and verified.

## 13. How to simplify an existing Mapper

In a project, you can proceed in small steps:

1. List statements, result types, and the fragments they reference.
2. Sketch dependency paths enough to spot layers that merely wrap content.
3. Write short contracts for each statement: source, scope, filters, ordering, limits.
4. Keep fragments that carry the same meaning across multiple places.
5. Inline forwarding wrappers or unique structures closer to their owning statements.
6. Keep parameter names, result labels, and null/empty policies unchanged during the structural edit.
7. Verify affected statements before making any additional requested behavior changes.

Do not dismantle include chains, change business conditions, change DTOs, and change pagination strategies all in one edit without clear justification. If behavior changes, describe and test that change separately so readers know the intended result.

When deleting a fragment in a project, verify no references remain in other namespaces or nested includes. A fragment name may be referenced via a full refid with namespace; looking inside a single file may miss dependents.

This is a practical workflow for learners, not a mandate to rewrite every existing Mapper merely because it has many includes.

## 14. Verifying behavior after organizational changes

The test examples below assume the application has suitable schema, fixtures, and a testing framework.

### 14.1. Choosing data that exposes lost scope

```sql
INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (10, 7, 'KB-001', 'Bàn phím', 'ACTIVE', 100, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (20, 7, 'MS-001', 'Chuột', 'INACTIVE', 200, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (
    30, 7, 'CB-001', 'Cáp', 'ACTIVE', 300,
    TIMESTAMP '2026-01-01 09:00:00'
);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (40, 8, 'KB-001', 'Bàn phím khác tenant', 'ACTIVE', 100, NULL);
```

Soft-deleted rows and rows from other tenants must exist in the fixture so any dropped scope can be caught.

### 14.2. Without optional filters

```java
List<ProductSummary> items = mapper.searchPage(7L, null, 10, 0L);
long total = mapper.countMatching(7L, null);

assertEquals(2, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
assertEquals(Long.valueOf(20L), items.get(1).getId());
assertEquals(2L, total);
```

### 14.3. With filters and page limit

```java
ProductFilter filter = new ProductFilter();
filter.setStatus("ACTIVE");
filter.setMinPrice(new java.math.BigDecimal("100"));

List<ProductSummary> items = mapper.searchPage(7L, filter, 1, 0L);
long total = mapper.countMatching(7L, filter);

assertEquals(1, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
assertEquals("Bàn phím", items.get(0).getName());
assertEquals(1L, total);
```

Also include an unfiltered case with page size 1 to confirm count remains 2 while the list has one element. Positional expectations rely on the example's ORDER BY.

### 14.4. What to compare

| Aspect | Must be preserved if only changing XML organization |
| --- | --- |
| Parameters | Names, types, paths, and meaningful binding order |
| SQL | Data sources, conditions, logic groups, sorting, and limits |
| Results | Column labels, item types, values, and counts |
| Null/empty | Filter-skipping, empty-return, or input-rejection cases |
| Scope | Tenant, soft delete, access control per design |
| Dependent sites | Statements sharing fragments, including count/export if present |

You can inspect `BoundSql` to see the expanded statement. SQL with the same placeholder count does not prove all values land in the right positions; actual data checks remain necessary.

When comparing organization before and after, use controlled fixtures and data state. Two queries on concurrently changing data can yield different results due to read timing, not includes.

Do not reimplement the include algorithm in tests to prove MyBatis expanded correctly. Prefer inspecting the actual loaded configuration and calling the real Mapper through the target environment's driver.

## 15. Signs to pause and review structure

| Sign | Question to ask |
| --- | --- |
| Statement is just a single master include | Which decisions are no longer visible at the owner site? |
| A fragment merely includes one other fragment | Does this layer have a real contract or responsibility? |
| Renaming an alias requires editing many distant places | Should the alias be fixed or exposed as one small static property? |
| Every use case adds a flag to the fragment | Do those use cases still genuinely share the same contract? |
| Count has to find a special layer to avoid the tail | Have filtering and result shaping been mixed together? |
| Only one call site exists yet takes many properties | Would writing it inline be easier to read? |
| A fragment appears in both reads and deletes | Are null/empty policies and write scope sound? |
| Editing one line creates hard-to-enumerate impacts | Are sharing scope and ownership clear? |
| SQL is hard to inspect despite knowing the business rule | Are we reducing duplication or just adding composition steps? |

You do not have to delete a fragment simply because it matches one sign. Weigh the reuse benefit against the comprehension cost and change blast radius of that specific fragment.

## 16. Practice exercises

### Exercise 1: sketching dependencies

Pick a statement with multi-layer includes from the lesson's opening example. Draw the nodes and reference edges, marking where SELECT, FROM, mandatory scope, filters, and limits are owned. Point out which layers merely forward content.

### Exercise 2: redesigning list and count

Write a Mapper for a department list and count query. Keep genuinely shared conditions in a clearly named fragment, and keep projection, ordering, and limits on the respective statements. State the alias/parameter contracts the fragment requires.

### Exercise 3: evaluating a generic fragment

An include takes table, projection, joins, conditions, and tail as properties. Pick a concrete use case and compare reading that configuration with writing direct SQL containing one or two narrow fragments.

### Exercise 4: preserving behavior

Create a fixture with another tenant's records, soft-deleted records, multiple statuses, and boundary prices. List expectations to preserve when simplifying an include chain, including count and empty pages.

### Exercise 5: distinguishing performance and source structure

Two Mappers have different include depths yet produce identical SQL and parameters. Explain why include count does not indicate query count or database speed. Identify which execution data to observe when investigating a real performance issue.

## 17. Takeaways

Include is useful when it shares a SQL segment with stable meaning and an understandable contract. An include chain that merely forwards structure can obscure direct visibility of a statement's data sources, scope, and shape.

Keep query-specific decisions near their owner, extract shared parts small enough to manage, and publish alias/parameter dependencies. When reorganizing, verify both expanded SQL and actual results so maintainability improves while data contracts stay clear.
