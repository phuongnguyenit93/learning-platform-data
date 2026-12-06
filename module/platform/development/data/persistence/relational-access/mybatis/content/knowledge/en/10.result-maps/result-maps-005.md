# Organizing resultMap by Target Object and Read Purpose

In MYBATIS, the application writes SQL explicitly and declares how to map parameters and results back to Java. One table can serve multiple read needs: a short list, a detail screen, dropdown options, or an aggregate report. If every query shares a single large object and a single resultMap, the data contract becomes unclear: which fields were actually read, which are optional, and which were simply left blank?

This lesson belongs to the **resultMap** chapter and focuses on organizing mappings by target object and read purpose. This organization supports Mapper, SqlSession, dynamic queries, testing, and SQL optimization while keeping data contracts clear when integrating into Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Choose a DTO and resultMap tailored to each result shape.
- Share one resultMap when multiple queries have the same read contract.
- Separate resultMaps when queries have different needs or structures.
- Reuse child object mappings using `association` and `columnPrefix`.
- Use `extends` intentionally and understand the limits of configuration inheritance.
- Name and organize namespaces and sharing scopes so Mappers are easy to trace.

## 2. Starting from the read-side questions

Suppose a product management system has the following needs:

| Read purpose | Data needed | Suitable Java shape |
| --- | --- | --- |
| Product list | id, SKU, name, price | `ProductCardView` |
| Product details | List fields, description, category | `ProductDetailsView` |
| Product selector | id, name | `ProductOptionView` |
| Category statistics | category, product count, average price | `CategoryProductStats` |

All of these may involve the same `product` table, yet they do not necessarily share the same mapping contract.

A confusing approach is creating:

```text
Product
    id
    sku
    name
    price
    description
    category
    stock
    tags
    averagePrice
    productCount
    ...
```

and letting each `SELECT` populate a different subset. Seeing a `null` field, the caller can hardly tell whether the data does not exist, the relationship is absent, or the query never fetched that field.

Instead, define a meaningful read object for each data contract. You do not need a separate DTO for every single SQL statement; you need a clear type for each genuinely distinct result shape and read purpose.

## 3. Three things that should align

A maintainable mapping aligns three aspects:

```text
Read requirement
     |
     v
Target DTO and resultMap
     |
     v
SQL column list, aliases, and row cardinality
```

For example, for a product list:

```text
Screen needs id, SKU, name, price
    → ProductCardView
    → productCardMap
    → SELECT exact corresponding columns
```

A resultMap does not narrow the SQL statement by itself. If the query still uses `SELECT *`, the database still returns data according to that projection even if the resultMap assigns only four fields.

Conversely, having six fields on a DTO does not make SQL automatically return all six columns. The author must maintain the contract on both sides.

## 4. Complete example: product list and product details

### 4.1. Illustrative schema

```sql
CREATE TABLE category (
    id BIGINT PRIMARY KEY,
    category_name VARCHAR(120) NOT NULL
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    description VARCHAR(2000),
    category_id BIGINT,
    FOREIGN KEY (category_id) REFERENCES category(id)
);
```

The list view does not need to load long descriptions or category objects. The detail view needs that data and models the category as an object with id and name.

### 4.2. DTO for the list

```java
package com.example.catalog.read;

import java.math.BigDecimal;

public class ProductCardView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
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
}
```

### 4.3. DTO for the category object

```java
package com.example.catalog.read;

public class CategoryView {
    private Long id;
    private String name;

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
}
```

### 4.4. DTO for details

```java
package com.example.catalog.read;

import java.math.BigDecimal;

public class ProductDetailsView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private String description;
    private CategoryView category;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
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

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public CategoryView getCategory() {
        return category;
    }

    public void setCategory(CategoryView category) {
        this.category = category;
    }
}
```

The two DTOs share several properties but represent two distinct read contracts. The example uses independent classes so the reader does not have to trace Java inheritance hierarchies just to see the data shape.

### 4.5. Mapper interface grouped by read functionality

```java
package com.example.catalog.read;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    List<ProductCardView> findCardsByStatus(
        @Param("status") String status
    );

    ProductDetailsView findDetailsById(@Param("id") Long id);
}
```

Method names express shape and intent. `findCardsByStatus` creates no expectation that full product details have been loaded.

### 4.6. XML with clearly separated resultMaps

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.read.ProductQueryMapper">

    <resultMap id="productCardMap"
               type="com.example.catalog.read.ProductCardView"
               autoMapping="false">
        <id property="id" column="product_id" />
        <result property="sku" column="product_sku" />
        <result property="name" column="product_name" />
        <result property="price" column="product_price" />
    </resultMap>

    <resultMap id="categoryViewMap"
               type="com.example.catalog.read.CategoryView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="name" column="name" />
    </resultMap>

    <resultMap id="productDetailsMap"
               type="com.example.catalog.read.ProductDetailsView"
               autoMapping="false">
        <id property="id" column="product_id" />
        <result property="sku" column="product_sku" />
        <result property="name" column="product_name" />
        <result property="price" column="product_price" />
        <result property="description" column="product_description" />

        <association property="category"
                     resultMap="categoryViewMap"
                     columnPrefix="category_"
                     notNullColumn="id" />
    </resultMap>

    <select id="findCardsByStatus" resultMap="productCardMap">
        SELECT
            p.id AS product_id,
            p.sku AS product_sku,
            p.product_name AS product_name,
            p.price AS product_price
        FROM product p
        WHERE p.status = #{status}
        ORDER BY p.id
    </select>

    <select id="findDetailsById" resultMap="productDetailsMap">
        SELECT
            p.id AS product_id,
            p.sku AS product_sku,
            p.product_name AS product_name,
            p.price AS product_price,
            p.description AS product_description,
            c.id AS category_id,
            c.category_name AS category_name
        FROM product p
        LEFT JOIN category c
            ON c.id = p.category_id
        WHERE p.id = #{id}
    </select>

</mapper>
```

Visible contracts:

- `productCardMap` describes only the list object.
- `productDetailsMap` contains the detail fields and the category relationship.
- `categoryViewMap` independently describes a category object.
- `columnPrefix="category_"` maps relative columns `id` and `name` to `category_id` and `category_name` in the detail query.
- `notNullColumn="id"` is evaluated in the prefix context to represent the absence of a matching category row.
- `autoMapping="false"` makes each mapping contract explicit in this example.

The two queries do not have to select the same number of columns simply because they both read the `product` table.

## 5. When to share one resultMap?

Sharing makes sense when queries return the same object shape with the same data semantics.

For example:

```java
List<ProductCardView> findCardsByStatus(String status);
List<ProductCardView> findCardsByCategory(Long categoryId);
List<ProductCardView> findCardsByIds(List<Long> ids);
```

These queries differ in filtering conditions, yet all return id, SKU, name, and price under the same rules. They can all reference `productCardMap` as long as their SQL returns the matching labels.

There is no need to duplicate them into:

```text
productCardByStatusMap
productCardByCategoryMap
productCardByIdsMap
```

simply because the method names differ.

Aspects that should match in order to share:

1. Target object type and provided properties.
2. Column labels read by the resultMap.
3. Value semantics, data types, and `NULL` behavior.
4. Relationship representation and object identity if applicable.

Matching property names alone are not enough. One query returning list price and another returning discounted price while both use the `price` label may be hiding two different business contracts.

## 6. When should resultMaps be separated?

### 6.1. One shape is a purposeful subset

A product dropdown only needs `id` and `name`. You can use `ProductOptionView` and a separate resultMap instead of returning `ProductDetailsView` with a host of unread fields.

This tells callers exactly what data is available and avoids loading unused columns.

### 6.2. One query includes relationships while another does not

A short list does not need full categories, tags, or images. A detail screen may need those relationships. Separating maps avoids forcing callers of the list query to guess whether relationships were omitted or genuinely empty.

### 6.3. Aggregated data differs from single-table row data

A report might return:

```sql
SELECT
    c.id AS category_id,
    c.category_name AS category_name,
    COUNT(p.id) AS product_count,
    AVG(p.price) AS average_price
FROM category c
LEFT JOIN product p
    ON p.category_id = c.id
GROUP BY
    c.id,
    c.category_name;
```

The result represents per-category statistics. It fits `CategoryProductStats`, not a `ProductDetailsView` padded with count and average fields.

Define the `NULL` semantics of `average_price` when a category has no products along with the proper Java type. A separate resultMap makes the statistics contract explicit.

### 6.4. Same source data but different business rules

An internal read model may include fields that a public screen does not need. Queries and DTOs should reflect the data scope of the use case. Simply omitting a few fields during serialization does not replace selecting the right data at the query layer when required.

Do not split a resultMap just to rename it if all semantics and structures are identical. Split to announce real differences, not to multiply XML entries.

## 7. Intentional reuse with extends

MyBatis allows one resultMap to inherit mapping definitions from another resultMap. In the example, if the four shared fields truly form a stable contract, an alternative can be written:

```xml
<resultMap id="productDetailsMap"
           type="com.example.catalog.read.ProductDetailsView"
           extends="productCardMap"
           autoMapping="false">
    <result property="description" column="product_description" />

    <association property="category"
                 resultMap="categoryViewMap"
                 columnPrefix="category_"
                 notNullColumn="id" />
</resultMap>
```

This replaces the earlier `productDetailsMap` declaration; do not declare two maps with the same id.

### 7.1. extends inherits configuration, not Java inheritance

`ProductCardView` and `ProductDetailsView` in the example can remain independent classes. ResultMap `extends` reuses mapping declarations; it does not modify Java class definitions.

The child map's target type must support the inherited properties. If the parent map maps `sku`, `name`, and `price`, the child target class must have a compatible contract for those properties.

### 7.2. extends does not inherit SQL statements

The child map does not automatically add the parent map's columns to `SELECT`. The detail query must still return `product_id`, `product_sku`, `product_name`, `product_price` along with its additional columns.

Nor does it generate joins or fetch the category object automatically. SQL still has to be written properly.

### 7.3. Accounting for dependencies when the parent map changes

If a new mapping is added to the parent map, child maps inherit that configuration expectation. A change seemingly meant only for the list screen can affect the detail query.

Use `extends` when:

- The shared part has stable semantics and is intentionally shared across contracts.
- All target types support those properties.
- Readers can easily trace back to the parent map.
- Child queries are checked whenever the shared part changes.

For two short maps, repeating a few clear declarations can be easier to maintain than building a long inheritance chain. The goal is an understandable contract, not eliminating every repeated line of XML.

## 8. Reusing child objects vs. inheriting the entire shape

`categoryViewMap` is an example of object-level reuse. Multiple read models can include a category with the same id and name contract:

```text
ProductDetailsView.category
PromotionDetailsView.category
CategorySelectionView.category
```

If those roles genuinely need the same shape, they can reference the same child map and apply prefixes tailored to each SQL query.

A child resultMap using relative names:

```xml
<id property="id" column="id" />
<result property="name" column="name" />
```

used with `columnPrefix="category_"` reads prefixed labels. If another query uses `featured_category_`, its SQL must return the corresponding prefixed labels.

Do not share the same map merely because they read from the same source table. A full category with many attributes and a selector option with only id and name are two shapes that may need to be separated.

## 9. Naming and namespace organization

### 9.1. Map names reflect the read object

Names such as:

```text
productCardMap
productDetailsMap
productOptionMap
categoryProductStatsMap
```

tell readers immediately which data type the map produces.

Names like `baseMap`, `commonMap`, `resultMap1`, or `allFieldsMap` often force readers to open multiple files to understand their purpose. Even a base map meant for inheritance should have a name describing its shared contract.

### 9.2. Keep maps close to the contract owner

An illustrative layout:

```text
catalog/read/
    ProductQueryMapper.java
    ProductQueryMapper.xml
    ProductCardView.java
    ProductDetailsView.java
    ProductOptionView.java
    CategoryView.java
```

Directory names are a project organizational choice, not a MyBatis requirement. What matters is that readers can locate the interface, XML, and result types together seamlessly.

Read Mappers and write Mappers can be separated when operation count or responsibilities warrant it. Do not impose a heavy architecture just for two small queries.

### 9.3. Cross-namespace sharing when ownership is clear

MyBatis allows referencing a resultMap by full name consisting of namespace and id, such as:

```xml
resultMap="com.example.catalog.read.CategoryQueryMapper.categoryViewMap"
```

When doing so, the configuration containing that map must be loaded, and its contract becomes an inter-Mapper dependency.

Only move a map into a shared location when there is a real need and clear ownership. A central dump of maps for every table in the system tends to create hard-to-track dependencies: changing one use case silently impacts unrelated callers.

## 10. Keeping SQL and resultMap evolving together

A result-shape change may require synchronized updates across:

| Change | Areas to review |
| --- | --- |
| Adding a field to a read model | DTO, SELECT, resultMap, value assertions |
| Renaming an alias | All mappings reading that label, related SQL fragments |
| Changing data source while keeping alias | Semantics, types, NULL handling, business tests |
| Adding an association | DTO, SQL join or fetch strategy, prefix, relationship tests |
| Modifying an inherited map | All child maps and queries using them |
| Splitting a large DTO into smaller types | Mapper signatures, callers, per-query data contracts |

`autoMapping="false"` keeps configuration explicit, but it does not automatically turn every missing column into an error. A fully declared resultMap can still pair with SQL that forgot to select a column. Always verify actual field values.

With dynamic queries, avoid letting one method and one DTO return different subsets of "populated" fields unknown to the caller. If options substantially alter the result shape, publish separate read contracts.

## 11. Relating to performance without mixing responsibilities

Organizing by read purpose generally helps select only needed columns, avoiding loading long descriptions or unused relationships. However, a resultMap does not optimize execution plans, indexes, or query counts on its own.

Distinguish clearly:

- DTO/resultMap determines the target object shape.
- SQL determines what data is queried and what filters apply.
- Relationship fetching strategy determines whether joins, nested selects, or another approach is used.
- Session configuration, transactions, and caching affect execution and data visibility.

A detail map using nested selects can issue many queries when loading relationships for many objects. A join across multiple collections can multiply SQL row counts drastically. Separating maps by purpose helps pick the right strategy, but you still need to measure and inspect actual queries.

Do not share one giant map hoping caching will make the extra data negligible. Design the data contract properly first, then optimize where needed.

## 12. Verifying each read contract

Tests should reflect each map's purpose rather than merely asserting the query returns a non-`null` object.

### 12.1. List queries

For `findCardsByStatus`, verify:

- Expected number of products matching the condition.
- Correct id, SKU, name, and price on elements.
- Ordering if the method guarantees order via SQL.
- No assumption that descriptions or detail relationships were loaded.

### 12.2. Detail queries

For `findDetailsById`, verify:

- Shared properties have accurate values.
- Description maps accurately, including possible `NULL` cases.
- Category has expected id and name when present.
- Category is `null` when the optional relationship is absent.
- When no matching product exists, the return matches the single-object query contract.

Example partial expectations, assuming test data and framework are set up:

```java
ProductDetailsView details = mapper.findDetailsById(10L);

assertNotNull(details);
assertEquals(Long.valueOf(10L), details.getId());
assertEquals("KB-001", details.getSku());
assertEquals("Bàn phím", details.getName());
assertEquals("Bàn phím cơ", details.getDescription());

assertNotNull(details.getCategory());
assertEquals(Long.valueOf(3L), details.getCategory().getId());
assertEquals("Thiết bị nhập", details.getCategory().getName());
```

### 12.3. Shared configuration parts

If multiple queries share `productCardMap`, each query still needs its filters and column list tested. Testing one query does not prove the remaining queries return the right aliases.

When changing a shared parent or child map, test all dependent contracts. Do not run a single test in the defining mapper and assume every referencing mapper still works.

## 13. Organizational patterns that hurt maintainability

| Pattern | Common issue |
| --- | --- |
| One huge resultMap for every query on a table | Unclear which fields were read; loads unnecessary data |
| A brand new resultMap for every statement with the same shape | Duplicates configuration and invites drift |
| Multi-level inheritance just to save a few lines | Hard to trace the effective contract of child maps |
| Sharing a map solely because it touches the same table | Hides differences in data semantics and shape |
| An unowned shared map directory | Broad blast radius; hidden dependencies |
| Using write entities as every read DTO | Mixes write data expectations with partial read shapes |
| Generic names like `baseMap`, `map1` | Extra effort needed to trace intent |

There is no universal optimal number of maps for every system. The criterion is that every read contract is explainable, sharing is justified, and changes have a visible scope.

## 14. Practice exercises

### Exercise 1: splitting read models

A `Product` class currently has 20 properties. Three screens use it:

1. A list needing id, name, and price.
2. Details needing full info and category.
3. A selector needing only id and name.

Propose DTOs/resultMaps for each need. Explain which cases warrant splitting and which could share if actual contracts match.

### Exercise 2: sharing by shape

Two queries filtering products by status and by category both need the same four properties of `ProductCardView`. Write two statements referencing one resultMap, ensuring both alias lists are compatible.

### Exercise 3: evaluating extends

`productDetailsMap` extends `productCardMap`. A new requirement wants to add a list-screen-only property to the parent map. Analyze all affected places and decide whether to keep the inheritance or extract a more stable shared base.

### Exercise 4: statistics are not details

Write a read model for per-category results containing `categoryId`, `categoryName`, `productCount`, and `averagePrice`. Explain why this is a different resultMap from `productDetailsMap`, even though both SQL queries read the `product` table.

## 15. Takeaways

Organize resultMaps by target object and read purpose. Multiple queries with the same shape and semantics can share a single map; distinct contracts should be published clearly via appropriate DTOs and mappings.

Reusing child maps or `extends` helps when the shared portion is stable and easy to trace. Keep SQL, aliases, target types, and tests aligned so every Mapper method delivers the exact data promised by its name and signature.
