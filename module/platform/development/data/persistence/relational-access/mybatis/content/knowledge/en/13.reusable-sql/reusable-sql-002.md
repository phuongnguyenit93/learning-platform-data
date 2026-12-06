# Inserting SQL Segments with include and refid

A product list query and a total count query often have to use the same tenant condition, deletion status, and user filters. If these parts are copied manually, a single change can cause the total count to differ from the dataset displayed on screen.

In the **Reusable SQL** chapter of MYBATIS, `<sql>` defines a named fragment, and `<include refid="..."/>` inserts the fragment at the usage site. The Java application remains in control of writing SQL; MyBatis combines the segments during configuration and then handles parameters and result mapping per mapped statement.

This lesson builds a product mapper with search, count, and find-by-ID queries. Examples use PostgreSQL, with a consistent table alias and explicit column labels so the relationship between shared SQL and resultMap is easy to verify.

## 1. How do sql and include work together?

A definition:

```xml
<sql id="productColumns">
    p.product_id,
    p.product_name,
    p.unit_price,
    p.active
</sql>
```

is used at:

```xml
<select id="findAll" resultMap="productViewMap">
    SELECT <include refid="productColumns"/>
    FROM product p
</select>
```

The mapped statement receives the column list at the include location. The equivalent SQL in content is:

```sql
SELECT p.product_id, p.product_name, p.unit_price, p.active
FROM product p;
```

`refid` is the identifier of the fragment to reference. It is not an XML file path, not a table name, and not a record ID.

A fragment is not called on its own via a mapper method to return data. It becomes part of the SQL of the statement containing the include.

## 2. Identifiers to distinguish

```xml
<mapper namespace="example.products.ProductMapper">
    <sql id="productColumns">
        p.product_id, p.product_name
    </sql>

    <select id="findById" resultMap="productViewMap">
        SELECT <include refid="productColumns"/>
        FROM product p
        WHERE p.product_id = #{id}
    </select>
</mapper>
```

| Name | Role |
|---|---|
| `example.products.ProductMapper` | Namespace containing the definitions |
| `productColumns` on sql | Local ID of the fragment |
| `productColumns` in refid | Reference to the fragment being inserted |
| `findById` | Mapped statement ID that can be bound to an interface method |
| `productViewMap` | Identifier of the result mapping configuration |
| `id` in `#{id}` | Parameter value name when calling the mapper |

The full name of the fragment is:

```text
example.products.ProductMapper.productColumns
```

Do not reference a `<select>` with include as though it were a fragment. Executable statements and `<sql>` definitions have different registration roles.

## 3. When is content inserted and when are parameters read?

Two moments can be separated:

```text
Load and build mapper configuration
    → resolve include/refid
    → insert fragment structures into the statement

Call mapper with Java parameters
    → evaluate dynamic SQL such as if, choose, foreach
    → generate SQL for the call
    → bind #{...} values
    → execute JDBC and map results
```

Therefore, putting an include in a statement does not create an extra database trip. A statement with three fragments can still execute just one final SQL query.

Conversely, a fragment can contain dynamic SQL content. The fact that a fragment is inserted when building the mapper does not mean every condition inside is decided at application startup.

For example, an `<if test="filter.active != null">` inside a fragment still depends on the filter object of the corresponding call.

## 4. Practice schema and data

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO product (
    product_id, tenant_id, product_name, unit_price, active, deleted
)
VALUES
    (101, 1, 'Sổ tay', 45000.00, TRUE, FALSE),
    (102, 1, 'Bút máy', 120000.00, FALSE, FALSE),
    (103, 1, 'Sổ đã ngừng lưu hành', 70000.00, FALSE, TRUE),
    (201, 2, 'Sổ tenant khác', 60000.00, TRUE, FALSE);
```

Read contract for the example:

- Read only within the tenant specified by the service.
- Do not return products marked deleted.
- Name, minimum price, and active filters are optional for search.
- The count query must use the same filters as the search query.
- The find-by-ID query uses the same tenant scope and deleted status, without needing a filter object.

These requirements help choose meaningful fragment boundaries: column list, shared read scope, and search filters.

## 5. Java types for filter and result

### 5.1. ProductFilter

```java
package example.products;

import java.math.BigDecimal;

public class ProductFilter {
    private String namePrefix;
    private BigDecimal minPrice;
    private Boolean active;

    public String getNamePrefix() {
        return namePrefix;
    }

    public void setNamePrefix(String namePrefix) {
        this.namePrefix = namePrefix;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 5.2. ProductView

```java
package example.products;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal price;
    private Boolean active;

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

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

The filter uses wrapper types and `BigDecimal` to preserve NULL, 0, and FALSE states accurately for each field. Fragments will access these properties via the parameter names provided by the interface.

## 6. Complete interface and mapper

### 6.1. ProductMapper

```java
package example.products;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter,
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    Long count(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );

    ProductView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );
}
```

Search and count require a non-NULL filter. If the caller selects no filters, the service can create an empty `ProductFilter`. This keeps the fragment's parameter contract clear.

### 6.2. XML

```xml
<mapper namespace="example.products.ProductMapper">
    <resultMap id="productViewMap"
               type="example.products.ProductView"
               autoMapping="false">
        <id property="id" column="product_id"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
        <result property="active" column="active"/>
    </resultMap>

    <sql id="productColumns">
        p.product_id AS product_id,
        p.product_name AS product_name,
        p.unit_price AS unit_price,
        p.active AS active
    </sql>

    <sql id="productReadScope">
        p.tenant_id = #{tenantId}
        AND p.deleted = FALSE
    </sql>

    <sql id="productSearchFilters">
        <if test="filter.namePrefix != null and filter.namePrefix != ''">
            AND p.product_name LIKE CONCAT(#{filter.namePrefix}, '%')
        </if>
        <if test="filter.minPrice != null">
            AND p.unit_price &gt;= #{filter.minPrice}
        </if>
        <if test="filter.active != null">
            AND p.active = #{filter.active}
        </if>
    </sql>

    <select id="search" resultMap="productViewMap">
        SELECT <include refid="productColumns"/>
        FROM product p
        <where>
            <include refid="productReadScope"/>
            <include refid="productSearchFilters"/>
        </where>
        ORDER BY p.product_id
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="count" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM product p
        <where>
            <include refid="productReadScope"/>
            <include refid="productSearchFilters"/>
        </where>
    </select>

    <select id="findById" resultMap="productViewMap">
        SELECT <include refid="productColumns"/>
        FROM product p
        <where>
            <include refid="productReadScope"/>
            AND p.product_id = #{id}
        </where>
    </select>
</mapper>
```

The three mapped statements use the appropriate fragments; they do not all have to use every fragment.

`findById` does not include `productSearchFilters`, so that method does not need to supply a filter. Search and count share the same `tenantId`/`filter` parameter names, so the shared dynamic content evaluates consistently.

## 7. Fragments have syntax contracts

Each fragment needs a clear role:

| Fragment | What does it contain? | What does the caller provide? |
|---|---|---|
| `productColumns` | Column list with no trailing comma | SELECT and FROM with alias p |
| `productReadScope` | Initial condition expression, adding deleted with AND | WHERE or the where element |
| `productSearchFilters` | Optional conditions starting with AND | Preceding scope condition or clause-start handling |

These segments do not know on their own where they are inserted. For example:

```sql
SELECT ...
FROM product p
p.tenant_id = ?
```

is invalid if the caller forgets WHERE. Include does not infer that the keyword must be added.

Similarly, if a fragment already contains a trailing comma and the caller also adds a comma before the next column, the SQL can end up with a duplicate delimiter.

An easy convention to maintain is for column-list fragments to have no leading/trailing commas; the caller explicitly places commas when combining with another list. For structures with complex optional parts, trim or an explicit grouping structure may be needed.

## 8. SQL and parameters of a search call

Suppose:

```text
 tenantId = 1
 filter.namePrefix = Sổ
 filter.minPrice = 0
 filter.active = true
 limit = 20
 offset = 0
```

The final equivalent SQL is:

```sql
SELECT
    p.product_id AS product_id,
    p.product_name AS product_name,
    p.unit_price AS unit_price,
    p.active AS active
FROM product p
WHERE p.tenant_id = ?
  AND p.deleted = FALSE
  AND p.product_name LIKE CONCAT(?, '%')
  AND p.unit_price >= ?
  AND p.active = ?
ORDER BY p.product_id
LIMIT ? OFFSET ?;
```

Values are still bound from the mapper call: tenant, name prefix, minimum price, active, and pagination. Include does not freeze those values at application startup.

The count query uses the same scope and filter parts, but the projection is `COUNT(*)` and there is no LIMIT/OFFSET. The total reflects the entire matching set, while search returns one page of that set.

Having two statements share SQL fragments does not guarantee they always read the same snapshot if data changes between the two executions. If business logic requires a specific consistency level, design appropriate transaction boundaries and isolation levels.

## 9. Same-namespace and cross-namespace references

Within the same mapper, you can use the local name:

```xml
<include refid="productColumns"/>
```

Or the full name:

```xml
<include refid="example.products.ProductMapper.productColumns"/>
```

When referencing from another mapper, use the full name to identify the exact definition.

### Report mapper example

Interface:

```java
package example.reports;

import example.products.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductReportMapper {
    List<ProductView> listActive(@Param("tenantId") Long tenantId);
}
```

XML:

```xml
<mapper namespace="example.reports.ProductReportMapper">
    <select id="listActive"
            resultMap="example.products.ProductMapper.productViewMap">
        SELECT
        <include refid="example.products.ProductMapper.productColumns"/>
        FROM product p
        WHERE
        <include refid="example.products.ProductMapper.productReadScope"/>
        AND p.active = TRUE
        ORDER BY p.product_id
    </select>
</mapper>
```

The report mapper uses alias p and provides `tenantId` as required by the fragments. It does not include the search fragment, so it does not need a filter parameter.

Both the resource containing the fragment and the consuming mapper must be loaded into the same MyBatis configuration. With multiple `SqlSessionFactory` instances, a fragment in one configuration is not automatically present in another.

`refid` does not cause MyBatis to arbitrarily open an unregistered file path. If the original XML has not been loaded or the identifier is wrong, fix the configuration or the reference accordingly.

## 10. Nested includes and name scope

A group of conditions can be wrapped:

```xml
<sql id="productSearchConditions">
    <include refid="example.products.ProductMapper.productReadScope"/>
    <include refid="example.products.ProductMapper.productSearchFilters"/>
</sql>
```

Then in an appropriate statement:

```xml
<where>
    <include refid="productSearchConditions"/>
</where>
```

The outer fragment inserts the two inner fragments, creating a shared condition structure.

When a fragment with nested includes is shared across namespaces, use full identifiers for internal references that need to point to a fixed location. Do not assume solely from file location that every short refid inside a shared fragment always resolves in the namespace the reader imagines to be the original declaration site; the mapper build context in use must be kept clear.

Do not create cycles:

```text
fragmentA include fragmentB
fragmentB include fragmentA
```

This is a configuration expansion loop, not a recursive SQL query. It provides no data-driven termination condition and can prevent the configuration from building.

Deep include chains also make reading the final SQL harder. Each shared layer should represent a clearly nameable responsibility, not merely be split because a line appears twice.

## 11. include properties and configured aliases

When you want the same column list to work with different aliases, you can define a fragment with configuration variables:

```xml
<sql id="productColumnsByAlias">
    ${alias}.product_id AS product_id,
    ${alias}.product_name AS product_name,
    ${alias}.unit_price AS unit_price,
    ${alias}.active AS active
</sql>
```

Usage site:

```xml
<select id="findUsingAlias" resultMap="productViewMap">
    SELECT
    <include refid="productColumnsByAlias">
        <property name="alias" value="p"/>
    </include>
    FROM product p
    WHERE p.tenant_id = #{tenantId}
      AND p.deleted = FALSE
      AND p.product_id = #{id}
</select>
```

If implementing this illustrative statement, add a corresponding `findUsingAlias` method with `tenantId`/`id` parameters to the interface.

Here `alias` is a configuration property supplied by the mapper with the fixed value `p`. It is substituted during include expansion. The result column names remain stable thanks to the `AS product_id`, `AS product_name` aliases used by the resultMap.

### Two kinds of parameters that should not be equated

| Syntax and source | Timing, role |
|---|---|
| `alias` property with value `p` in include | Textual configuration of the fragment when building the mapper |
| `#{tenantId}` | Runtime value bound into JDBC |
| `#{id}` | Runtime value bound into JDBC |

Do not pass `@Param("alias")` and assume the include property will be re-evaluated on every call. Also do not use `#{alias}` to turn a JDBC question mark into a table alias.

The `${...}` syntax is also used in other MyBatis text-substitution contexts. Therefore, clearly identify the source and timing of substitution. The property in this example uses only a configuration value controlled by the mapper author; it does not call for injecting an arbitrary alias from the caller into SQL.

If a fragment requires a property, include sites must supply it properly or have appropriate configuration. Omitting the variable can leave a placeholder behind or cause errors in later steps rather than automatically turning the alias into a valid default value.

## 12. Sharing SQL does not share every statement setting

A condition fragment does not carry along all attributes of another mapped statement.

For example, search and report queries use the same `productReadScope`, yet each statement still independently defines:

- Return type and resultMap.
- The parameters it requires.
- Appropriate cache or timeout settings.
- Projection, JOINs, ordering, and pagination.
- Read or write behavior according to statement type.

Include does not execute another mapper method, create a separate transaction, or add an independent cache layer for the fragment.

When counting physical SQL queries, look at the final executable statements along with any nested select relationships. The number of includes in XML is not the number of queries.

## 13. The shared contract includes aliases, parameters, and result types

### Table aliases

The `productReadScope` fragment uses `p`. A caller writing `FROM product pr` while still including this fragment leaves the SQL missing alias `p`.

You can standardize the alias across the query group or use a configured property as shown above. Do not change FROM on its own while ignoring the inserted fragments.

### Runtime parameter names

The search fragment uses `filter.minPrice`. The caller must have a `filter` parameter with the matching property. Another mapper having a `criteria` object with identical data does not automatically make `filter` exist.

### Column labels and types

The column fragment together with the resultMap forms a contract. If you change label `unit_price` to `formatted_price` or change a numeric expression into a formatted string, every statement using the same resultMap must be reviewed.

### Scope semantics

A fragment reading non-deleted rows expresses a policy. An admin task needing deleted data as well must make an explicit choice; do not silently edit a shared fragment so one new caller works and thereby alter existing callers.

A role-based fragment name like `productReadScope` is easier to explain than a generic name like `whereSql` carrying hidden assumptions.

## 14. Calling search, count, and findById

The following snippet assumes `SqlSessionFactory sqlSessionFactory` has configured and registered the mapper:

```java
ProductFilter filter = new ProductFilter();
filter.setNamePrefix("Sổ");
filter.setMinPrice(java.math.BigDecimal.ZERO);
filter.setActive(true);

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    java.util.List<ProductView> page = mapper.search(1L, filter, 20, 0);
    Long total = mapper.count(1L, filter);
    ProductView byId = mapper.findById(1L, 101L);

    System.out.println(page.size());
    System.out.println(total);
    System.out.println(byId == null ? "không có" : byId.getName());
}
```

With the sample data and this filter, search and count both exclude deleted products and products from other tenants. `minPrice = 0` is still included in the condition because the non-NULL check passes.

If users submit names containing whitespace or LIKE wildcard characters, normalization and escaping rules must be defined separately. Include only reuses the SQL segment; it does not automatically validate data.

Pagination also needs valid values from the service. A shared column fragment does not replace page size limits or a stable statement ordering.

## 15. When to extract and when to keep near the statement

| Content | What to consider |
|---|---|
| Stable column list matching a DTO | Usually has a clear sharing contract |
| Search and count filters that must match | Sharing reduces the risk of condition drift |
| Conditions specific to a single query | Can stay right in the statement so readers see them clearly |
| Fragment containing too many JOINs and assumptions | Consider the dependency burden on all callers |
| Fragment taking many properties to vary nearly every part of SQL | May have become a hard-to-control template system |
| SQL that only looks similar in form but differs in meaning | Do not extract together just because of a few shared keywords |

A change in a fragment can impact many statements, even across namespaces. Reducing XML duplication is valuable when call sites truly share the same meaning and can change together.

Do not assume a fragment with ID "base" will fit every future query. A different definition may be needed for another projection, scope policy, or read model.

## 16. Diagnosing include and refid issues

| Symptom | What to check |
|---|---|
| Fragment not found | ID, namespace, loaded resources, and active configuration |
| Refid looks like a file path and does not work | Confusing a configuration identifier with a physical path |
| Configuration has duplicate definition | Unintended duplicate fragment ID within the same namespace |
| Cross-namespace include resolves the wrong inner fragment | Whether nested refids are qualified enough to keep the target clear |
| SQL reports non-existent alias | Whether the fragment and FROM/JOIN use the same alias |
| Runtime reports missing filter | Statement uses a fragment requiring a parameter that was not provided |
| Search and count numbers still differ | Different filters/JOINs outside the fragment or data changing between statements |
| ResultMap misses a field | Whether the fragment's column labels still match the mapping |
| SQL has an extra comma or missing WHERE | Whether delimiter and keyword conventions between caller and fragment are clear |
| Mapper fails to finish building after a change | Whether there is an include cycle or an unresolved identifier |

Do not inspect a fragment in isolation. Inspect the final SQL at every insertion site, because the same segment that is valid in one statement may lack context in another.

## 17. Practice exercises

Using the lesson's schema and mapper:

1. Read the final SQL of `search` and identify which part comes from each fragment.
2. Pass `active` as FALSE and `minPrice` as 0; verify whether the conditions are preserved in both `search` and `count`.
3. Look up ID 103 and ID 201 in tenant 1, and explain the role of the shared read-scope fragment.
4. Create a report mapper using full `refid` names, supplying the exact alias and parameters the fragments require.
5. In a separate change, rename the table alias from `p` to `pr` and identify all dependent locations.
6. Wrap conditions using a nested include, using full names for shared references that must remain stable.
7. Practice with a fragment that takes a static `alias` property and distinguish it from runtime values bound with `#{...}`.
8. Analyze the impact of changing a column label or type in a fragment on the `resultMap` and consuming statements.

A reusable include needs a clear `refid` and a contract covering SQL position, aliases, parameters, and results. When those dependencies are kept consistent, fragments help related queries reflect a single rule while letting each statement stay in control of the complete SQL.
