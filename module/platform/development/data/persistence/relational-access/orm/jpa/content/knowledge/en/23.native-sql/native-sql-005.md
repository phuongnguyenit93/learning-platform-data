# Mapping Multi-Part Results Using SqlResultSetMapping in JPA Native SQL

When using JPQL or Criteria API, the JPA provider understands entities, properties, relationships, and Java data types to build queries. However, many systems need **Native SQL** for aggregation reports, CTEs, window functions, database-tuned queries, or integrating with existing schemas. In those cases, a single SQL row sometimes contains **multiple distinct result parts**, not just one entity or one standalone scalar.

For example, an SQL query may return:

~~~text
Each result row:
┌───────────────────────┬─────────────────────┬─────────────────┐
│ Product data          │ Category data       │ line_count      │
│ id, sku, price, ...   │ id, code, name      │ COUNT(...)      │
└───────────────────────┴─────────────────────┴─────────────────┘

Desired in Java:
Object[] row
    [0] = Product entity
    [1] = Category entity
    [2] = Long lineCount
~~~

If you call `EntityManager.createNativeQuery(sql)` without declaring a mapping, the default result is usually a scalar or an `Object[]` containing **raw JDBC values**. JPA does not automatically infer that one group of aliases belongs to Product, another to Category, and an aggregated column should convert to Long.

**`@SqlResultSetMapping`** is the mechanism for declaring how JPA transforms a Native SQL result set into **one or more entities, DTOs via constructors, and scalar columns**, including combining them within **the same result row**.

That is the core focus of this lesson: multi-part mapping structure; differences between `@EntityResult`, `@ConstructorResult`, and `@ColumnResult`; using `@FieldResult` with aliases; `Object[]` shape; managed entity data vs. DTOs; handling JOINs, aggregates, primary keys, relationships, data types, pagination, and common pitfalls.

## 1. When Is SqlResultSetMapping Needed?

Suppose a system has products and categories tables. A dashboard needs to fetch:

1. Full **Product** to support a business operation requiring an entity.
2. Corresponding **Category** to display category info.
3. **Number of order lines** referencing the Product.

A Native SQL query can JOIN the data and compute COUNT at the same time:

~~~sql
SELECT
    p.id          AS prod_id,
    p.sku         AS prod_sku,
    c.id          AS cat_id,
    c.name        AS cat_name,
    COUNT(ol.id)  AS line_count
FROM products p
JOIN categories c ON c.id = p.category_id
LEFT JOIN order_lines ol ON ol.product_id = p.id
GROUP BY p.id, p.sku, c.id, c.name;
~~~

The SQL result contains multiple columns, yet **SQL does not automatically carry Java class information**. For JPA to map valid Product and Category entities, the SELECT must also supply **all persistent columns of each entity**, not just the four columns illustrated above.

`@SqlResultSetMapping` handles the translation step between **result set columns/aliases** and **Java result structures**:

| Requirement | Mapping Tool |
| --- | --- |
| One entity from an SQL row | `@EntityResult` or simple native query overloads |
| Two entities in one SQL row | Two `@EntityResult` entries in the same mapping |
| A read-only DTO | `@ConstructorResult` |
| A scalar like COUNT, SUM, code | `@ColumnResult` |
| Entity + scalar | `@EntityResult` and `@ColumnResult` |
| Entity + DTO + scalar | Combine all three result types in one `@SqlResultSetMapping` |
| Same entity type appearing in two roles | Two `@EntityResult` entries with distinct aliases |
| SQL column name differs from field name | `@FieldResult` or matching alias |

**Do not use SqlResultSetMapping just to select two properties**. If a query is simple and expressible via a JPQL constructor expression, `TypedQuery<DTO>` is usually cleaner, more portable, and easier to maintain.

## 2. Distinguishing One SQL Row from Multiple Result Sets

The name “SqlResultSetMapping” can sometimes be misleading. In this lesson, “multi-part results” means:

~~~text
One JDBC ResultSet:
  Row 1 -> Product + Category + Long
  Row 2 -> Product + Category + Long
  Row 3 -> Product + Category + Long
~~~

**Not**:

~~~text
Stored procedure:
  ResultSet #1: Products
  ResultSet #2: Categories
  ResultSet #3: Summary
~~~

Cases where a stored procedure returns **multiple separate JDBC result sets** must be handled via `StoredProcedureQuery`, `getResultList()`, `hasMoreResults()`, and stored procedure rules. SqlResultSetMapping can still define the row type of a single result set, but **a multi-part mapping does not automatically merge three separate result sets into one Object[]**.

In the remainder of this lesson, each `Object[]` corresponds to **a single SQL row** containing multiple mapped components.

## 3. Three Core Components of @SqlResultSetMapping

A typical declaration:

~~~java
@SqlResultSetMapping(
    name = "SomeMapping",
    entities = {
        @EntityResult(...)
    },
    classes = {
        @ConstructorResult(...)
    },
    columns = {
        @ColumnResult(...)
    }
)
~~~

These annotations live in the `jakarta.persistence` namespace.

| Component | Purpose | Java Output |
| --- | --- | --- |
| `@EntityResult` | Maps a set of columns to a JPA-managed entity class | Entity instance |
| `@FieldResult` | Inside EntityResult: binds Java field/property to result set column alias | Field mapping metadata |
| `@ConstructorResult` | Maps multiple columns to a constructor call | Constructed DTO/object |
| `@ColumnResult` | Defines a scalar column and desired type | Single value |
| `name` of mapping | Name used to look up from native queries | Metadata identifier |

`@ColumnResult` can appear in:

1. `columns = {...}` directly on SqlResultSetMapping, meaning an independent scalar.
2. `columns = {...}` inside `@ConstructorResult`, meaning **constructor parameters in exact order**.

Both places use the same annotation with different roles.

### One Mapping Containing Multiple Parts

~~~text
SqlResultSetMapping "ProductCategoryCount"
    |
    +-- EntityResult(Product.class)
    |      +-- FieldResult("id", "prod_id")
    |      +-- FieldResult("sku", "prod_sku")
    |      +-- ...
    |
    +-- EntityResult(Category.class)
    |      +-- FieldResult("id", "cat_id")
    |      +-- FieldResult("code", "cat_code")
    |      +-- ...
    |
    +-- ColumnResult("line_count", Long.class)
    |
    v
Object[] per row:
    Product, Category, Long
~~~

## 4. Placement and How JPA Discovers Mappings

`@SqlResultSetMapping` is an annotation on a **managed type recognized by the persistence unit**, usually placed on an `@Entity` class for easy tracking:

~~~java
@Entity
@SqlResultSetMapping(
    name = "ProductWithCount",
    entities = @EntityResult(entityClass = Product.class),
    columns = @ColumnResult(name = "line_count"))
public class Product {
    // JPA fields...
}
~~~

The name `"ProductWithCount"` can be referenced when creating native queries. A mapping **is not restricted to being used only for the entity where the annotation is placed**: it is metadata registered across the persistence unit.

### Naming Conventions

Use names with clear scope/purpose:

~~~text
Product.withCategoryAndLineCount
Category.totalLineValue
Report.productAndPeriodMetrics
~~~

Mappings must have non-conflicting names within the persistence unit. Placing multiple mappings with the same name on different entities and hoping the provider picks by context is unsafe design.

### Declaring Multiple Mappings

Via repeatable annotations or the container annotation `@SqlResultSetMappings` depending on version:

~~~java
@SqlResultSetMappings({
    @SqlResultSetMapping(
        name = "Product.basic",
        entities = @EntityResult(entityClass = Product.class)
    ),
    @SqlResultSetMapping(
        name = "Product.idOnly",
        columns = @ColumnResult(name = "id", type = Long.class)
    )
})
@Entity
public class Product {
    // ...
}
~~~

**Note:** entity mapping in the `Product.basic` example requires SQL to supply all entity columns per the default mapping. The name `idOnly` is only a Long scalar, not “a Product entity with only an id”.

Besides annotations, JPA allows defining result set mappings in **ORM XML metadata** when a project wants to separate declarations from source code. You do not need to create a dummy entity solely to avoid placing annotations on a main class if the project manages XML metadata properly.

## 5. Data Model Used Throughout

We use three tables:

~~~text
categories
--------------------------------------------------
id (PK) | code (UNIQUE) | name

products
-------------------------------------------------------------
id (PK) | tenant_id | sku | price | status | version
category_id (FK -> categories.id)

order_lines
--------------------------------------------------
id (PK) | product_id (FK) | line_total
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    category_id BIGINT NOT NULL,
    CONSTRAINT uq_product_tenant_sku
        UNIQUE (tenant_id, sku),
    CONSTRAINT fk_product_category
        FOREIGN KEY (category_id) REFERENCES categories(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    line_total NUMERIC(18, 2) NOT NULL,
    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE INDEX idx_order_lines_product
    ON order_lines(product_id);
~~~

In practice, OrderLine also needs `order_id`, quantity, price at purchase time, and order status. This simplified table is only used to explain **COUNTing lines referencing a Product** and **SUMming stored line_totals**, not a complete revenue model.

### Key Conventions

- `Product.id` is the primary key; `(tenant_id, sku)` is the unique business key.
- `Product.version` supports optimistic locking; when mapping entities from Native SQL, the version column must be included.
- `Product.category` is a many-to-one relationship owning FK `category_id`.
- `Category.code` is a display code; if it can change, use ID to establish identity.
- `order_lines.product_id` is used to count lines. Do not equate `COUNT(order_lines)` with unique Order count if one Order has multiple lines.

## 6. Entity Category

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 60)
    private String code;

    @Column(nullable = false, length = 160)
    private String name;

    protected Category() {
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getName() {
        return name;
    }
}
~~~

Entity Category has three persistent fields: `id`, `code`, and `name`. If Native SQL selects Category as an EntityResult, SQL must provide the data needed to construct a valid Category per the mapping.

## 7. Entity Product and @SqlResultSetMapping Placement

Below is the **core** example. We declare the mapping on Product, yet the mapping returns **Product, Category, and Long**.

~~~java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityResult;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.FieldResult;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.SqlResultSetMapping;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@SqlResultSetMapping(
    name = "ProductCategoryLinesMapping",
    entities = {
        @EntityResult(
            entityClass = Product.class,
            fields = {
                @FieldResult(
                    name = "id", column = "prod_id"),
                @FieldResult(
                    name = "tenantId", column = "prod_tenant"),
                @FieldResult(
                    name = "sku", column = "prod_sku"),
                @FieldResult(
                    name = "price", column = "prod_price"),
                @FieldResult(
                    name = "status", column = "prod_status"),
                @FieldResult(
                    name = "version", column = "prod_version"),
                @FieldResult(
                    name = "category",
                    column = "prod_category_fk")
            }
        ),
        @EntityResult(
            entityClass = Category.class,
            fields = {
                @FieldResult(
                    name = "id", column = "cat_id"),
                @FieldResult(
                    name = "code", column = "cat_code"),
                @FieldResult(
                    name = "name", column = "cat_name")
            }
        )
    },
    columns = {
        @ColumnResult(name = "line_count", type = Long.class)
    }
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ProductStatus status;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Category getCategory() {
        return category;
    }
}
~~~

Accompanying enum:

~~~java
package com.example.shop;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    INACTIVE
}
~~~

### Explaining the First @EntityResult

~~~java
@EntityResult(
    entityClass = Product.class,
    fields = {
        @FieldResult(name = "id", column = "prod_id"),
        // ...
    }
)
~~~

Meaning: take the corresponding result set columns and map them onto the persistent fields of Product.

- `name="id"` is the **JPA field/property name on Product**.
- `column="prod_id"` is the **column label/alias in the SQL result set**.
- Every field required to construct a valid entity must be present.
- The foreign key of the `category` relationship comes from alias `prod_category_fk`.

### Explaining the Second @EntityResult

~~~java
@EntityResult(
    entityClass = Category.class,
    fields = {
        @FieldResult(name = "id", column = "cat_id"),
        @FieldResult(name = "code", column = "cat_code"),
        @FieldResult(name = "name", column = "cat_name")
    }
)
~~~

JPA maps columns prefixed with `cat_` into **an independent Category entity**, rather than returning raw Category scalars inside `Object[]`.

### Explaining ColumnResult

~~~java
@ColumnResult(name = "line_count", type = Long.class)
~~~

`line_count` is a computed `COUNT(...)` column, not a persistent property of Product or Category. We keep it as an independent scalar instead of adding a `lineCount` field onto an entity just to serve one query.

## 8. The SQL Must Select All Required Columns and Use Explicit Aliases

Native SQL paired with the mapping:

~~~sql
SELECT
    p.id          AS prod_id,
    p.tenant_id   AS prod_tenant,
    p.sku         AS prod_sku,
    p.price       AS prod_price,
    p.status      AS prod_status,
    p.version     AS prod_version,
    p.category_id AS prod_category_fk,

    c.id          AS cat_id,
    c.code        AS cat_code,
    c.name        AS cat_name,

    COUNT(ol.id)  AS line_count
FROM products p
JOIN categories c
  ON c.id = p.category_id
LEFT JOIN order_lines ol
  ON ol.product_id = p.id
WHERE p.tenant_id = ?1
GROUP BY
    p.id,
    p.tenant_id,
    p.sku,
    p.price,
    p.status,
    p.version,
    p.category_id,
    c.id,
    c.code,
    c.name
ORDER BY p.id ASC;
~~~

In this example, all columns belonging to Product and Category are listed in `GROUP BY` to express consistent grouping results across multiple DBMSs. Some systems optimize or allow grouping solely by primary key via functional dependency; **do not rely on that exception** when aiming for clear examples.

### Why Use AS prod_id and AS cat_id?

Both tables have `id`. If you write:

~~~sql
SELECT p.*, c.*, COUNT(ol.id) ...
~~~

the result set may contain duplicate column labels such as `id` and `name`. The JDBC driver and provider may fail to distinguish “Product's id” from “Category's id”.

Explicit aliases establish a clear boundary:

~~~text
prod_id -> Product.id
cat_id  -> Category.id
~~~

**Practical rule:** in Native SQL with multiple entities or overlapping scalars, never use `SELECT *`; declare all columns explicitly with unique aliases for every mapped column.

### Why COUNT(ol.id) Instead of COUNT(*)?

`LEFT JOIN order_lines` keeps a Product even when it has no order lines. When there is no OrderLine:

~~~text
Product = has data
OrderLine = NULL
~~~

- `COUNT(ol.id)` returns **0** because `ol.id` has no value.
- `COUNT(*)` counts the **LEFT JOIN row** and would return 1.

Thus, which expression is counted is crucial to statistical correctness, not just Java mapping.

## 9. Executing the Query with EntityManager

Declare the corresponding SQL string:

~~~java
String sql = """
    SELECT
        p.id AS prod_id,
        p.tenant_id AS prod_tenant,
        p.sku AS prod_sku,
        p.price AS prod_price,
        p.status AS prod_status,
        p.version AS prod_version,
        p.category_id AS prod_category_fk,
        c.id AS cat_id,
        c.code AS cat_code,
        c.name AS cat_name,
        COUNT(ol.id) AS line_count
    FROM products p
    JOIN categories c ON c.id = p.category_id
    LEFT JOIN order_lines ol ON ol.product_id = p.id
    WHERE p.tenant_id = ?1
    GROUP BY
        p.id, p.tenant_id, p.sku, p.price,
        p.status, p.version, p.category_id,
        c.id, c.code, c.name
    ORDER BY p.id ASC
    """;

Query query = em.createNativeQuery(
    sql,
    "ProductCategoryLinesMapping");

query.setParameter(1, tenantId);

List<?> rows = query.getResultList();

for (Object result : rows) {
    Object[] parts = (Object[]) result;

    Product product = (Product) parts[0];
    Category category = (Category) parts[1];
    Long lineCount = (Long) parts[2];

    System.out.printf(
        "%s (%s): %d lines%n",
        product.getSku(),
        category.getCode(),
        lineCount
    );
}
~~~

Requires importing `jakarta.persistence.Query` and `java.util.List`. Java text blocks `"""` require Java 15+; older projects can concatenate multi-line strings.

### Explaining the Overload

~~~java
em.createNativeQuery(sql, "ProductCategoryLinesMapping");
~~~

- First argument: **Native SQL string**.
- Second argument: **name of the registered SqlResultSetMapping**.
- Return type of this API is `Query`.
- `getResultList()` returns the list of results; each row has multiple parts, so it is `Object[]` in this example.

### Caution with Positional Parameters

The example uses `?1` and `setParameter(1, tenantId)`, common for native queries. Using **named parameters like `:tenantId` in Native SQL** is supported by many providers but should not be assumed portable like JPQL. When targeting multiple JPA/DBMS providers, verify native query parameter binding rules on the supported stack.

### Why Not TypedQuery<Product>?

Each row returns **Product + Category + Long**, not just Product. Thus:

~~~java
TypedQuery<Product> ...
~~~

does not accurately represent this result structure. `Query` + `List<?>` + unpacking `Object[]` per the mapping is the appropriate API model for multi-part native mappings. If only a DTO is needed, a later section shows how to avoid index-based casting risks.

## 10. How Are Multi-Part Results Ordered?

When declaring multiple result components, JPA returns an `Object[]` per row. **Element order follows the result mapping declaration**, and must not be guessed arbitrarily from the `SELECT` column order.

In the mapping above:

~~~java
entities = {
    @EntityResult(entityClass = Product.class, ...),
    @EntityResult(entityClass = Category.class, ...)
},
columns = {
    @ColumnResult(name = "line_count", type = Long.class)
}
~~~

Expected shape:

| Index | Component | Java Type |
| --- | --- | --- |
| `parts[0]` | Product from first EntityResult | `Product` |
| `parts[1]` | Category from second EntityResult | `Category` |
| `parts[2]` | line_count | `Long` |

If you reorder `@EntityResult` entries or add a `@ConstructorResult`, `Object[]` unpacking must be updated. Never write code assuming “the first SQL column is the first element in Object[]”, since one entity already consumes multiple SQL columns.

### An Adapter Layer to Reduce Scattered Casts

~~~java
public record ProductCategoryLineView(
        Product product,
        Category category,
        long lineCount) {
}
~~~

Convert at the repository boundary:

~~~java
List<ProductCategoryLineView> views =
    new ArrayList<>();

for (Object raw : query.getResultList()) {
    Object[] row = (Object[]) raw;
    views.add(new ProductCategoryLineView(
        (Product) row[0],
        (Category) row[1],
        ((Number) row[2]).longValue()
    ));
}
~~~

`((Number) row[2]).longValue()` is more resilient when a provider/driver returns an unexpected concrete `Number` type. With `type=Long.class` declared in the mapping, Long is expected, yet keeping the adapter at **one controlled conversion boundary** prevents casts from spreading through controllers, services, and UIs.

## 11. EntityResult Differs from ConstructorResult in Lifecycle

This is the most important JPA distinction.

### EntityResult

~~~java
@EntityResult(entityClass = Product.class, ...)
~~~

When SQL results are mapped to entities, JPA registers instances with matching identities into the **persistence context** (within the active query context). They can be managed entities; if Product#101 was already managed earlier, the provider must preserve the identity map principle within that persistence context.

With the returned entity:

~~~java
Product product = (Product) row[0];
boolean managed = em.contains(product);
~~~

While the EntityManager remains open and the query returns managed entities, `managed` is true. Once the context is cleared/closed, the entity becomes detached. Loading via a native query does not make an entity permanently managed outside its persistence context.

### ConstructorResult

~~~java
@ConstructorResult(
    targetClass = CategorySalesDto.class,
    columns = { ... }
)
~~~

This creates **objects via constructor** from scalar columns. If the target is a plain DTO class, the DTO **is not a managed entity**. Changing a DTO field does not trigger dirty checking to UPDATE the database.

### ColumnResult

~~~java
@ColumnResult(name = "line_count", type = Long.class)
~~~

This is a **scalar value**. A Long has no entity lifecycle, no identity map, and no lazy-loading relationships.

| Result Kind | Managed in Persistence Context? | Dirty Checked on Modification? |
| --- | --- | --- |
| EntityResult(Product) | Yes, while belonging to the context and loaded as an entity | Yes, per managed entity rules |
| ConstructorResult(DTO) | No, if a plain DTO | No |
| ColumnResult(Long) | No | No |
| Object[] containing all three | Array is unmanaged; entity elements inside may be managed | Applies only to the managed entities |

Avoid setting an `@Entity` class as the target of `ConstructorResult` unless you thoroughly understand new/detached state semantics when a constructor instantiates objects with or without primary keys. For read-only queries, a **plain DTO** is clearer and less error-prone.

## 12. Reloading an Already-Managed Entity via Native SQL

Suppose:

~~~java
Product existing = em.find(Product.class, 101L);

// Another transaction may have changed price and committed.

Query query = em.createNativeQuery(
    sql,
    "ProductCategoryLinesMapping");
query.setParameter(1, tenantId);

List<?> rows = query.getResultList();
~~~

If an SQL row represents Product#101, the entity returned in the context must obey the identity map: the provider will not create two independent managed instances with the same entity identity in the same context.

However, **do not assume a native query automatically refreshes every field of an already-managed entity**:

- The context may hold previously loaded state.
- SQL SELECT executes under the transaction's snapshot/isolation.
- The entity may have pending in-memory edits.
- The provider governs how result hydration interacts with managed state per persistence rules.

If the goal is “get the latest data for Product#101”, examine `em.refresh(product)`, transaction isolation, and cache strategies. `@SqlResultSetMapping` describes result set structure, **not a refresh command or isolation change**.

## 13. Why Must EntityResult Have All Required Columns?

In the Product example, persistent fields include:

~~~text
id
tenantId
sku
price
status
version
category
~~~

With EntityResult, SQL must supply required data for all corresponding fields, including keys and relationship FK columns. Do not write:

~~~sql
SELECT
    p.id AS prod_id,
    p.sku AS prod_sku
FROM products p;
~~~

and apply an EntityResult requiring `price`, `status`, `version`, and `category`. When required data is missing, the outcome is not a safe “partial managed entity” guaranteed by standard JPA; it can fail or behave unpredictably.

### Mistake: Treating EntityResult as a DTO Projection

If the dashboard only needs:

~~~text
Product ID, SKU, Category code, lineCount
~~~

there is no need to load full Product/Category entities. Instead use:

- One `@ConstructorResult` with a DTO holding four values.
- Multiple `@ColumnResult`s and convert the `Object[]`.
- JPQL constructor projection if no special SQL is needed.

**Never use a partial entity just to save columns.** Switch the result type to a DTO when the true requirement is a read-only projection.

## 14. Primary Keys Must Not Be Missing or Ambiguous

EntityResult needs to identify entity identity. With:

~~~java
@Id
private Long id;
~~~

SQL must select the right ID and mapping:

~~~sql
p.id AS prod_id
~~~

~~~java
@FieldResult(name = "id", column = "prod_id")
~~~

If alias `prod_id` does not exist, has the wrong type, or is misbound to Category ID due to a JOIN, the provider may throw an exception or misidentify the entity.

### Different Aliases with the Same Value Do Not Mean the Same Entity

Product#10 and Category#10 share the numeric ID 10, yet they are **two distinct entity types**:

~~~text
(Product.class, 10)
(Category.class, 10)
~~~

JPA identity consists of the entity type together with the primary key, not just a bare Long. Therefore, an `Object[]` can contain both Product#10 and Category#10 simultaneously without identity conflict.

## 15. Mapping @ManyToOne Relationships in EntityResult

Product has:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "category_id", nullable = false)
private Category category;
~~~

The relationship's foreign key is `products.category_id`. In SQL, we alias it:

~~~sql
p.category_id AS prod_category_fk
~~~

And in EntityResult:

~~~java
@FieldResult(
    name = "category",
    column = "prod_category_fk")
~~~

Meaning: the FK column in the result set maps the `Product.category` association according to the relationship metadata.

### Why Not Use cat_id Instead of Product's FK?

In a valid INNER JOIN, `p.category_id` and `c.id` usually have equal values. Yet the two columns play **different roles**:

- `prod_category_fk` is foreign key data belonging to Product.
- `cat_id` is the primary key of the independently returned Category entity.

Giving each role its own alias keeps the query clear and avoids relying on the provider inferring overlapping column names.

### Relationships Are Not Necessarily Eagerly Loaded

Even when SQL also returns Category as an EntityResult, do not assume every navigation path on Product is eagerly fetched by a rule overriding mapping and provider behavior. Whether `Product.category` points to the same managed Category instance in the context, is initialized immediately, or follows the fetch policy depends on how the provider performs hydration and identity resolution.

If the goal is merely displaying `categoryCode` in a report, a DTO is simpler and less surprising than combining two managed entities.

## 16. Two Entities of the Same Type in One SQL Row

Another case is self-joining an entity table, e.g., both employee and manager are `Employee`:

~~~sql
SELECT
    e.id AS employee_id,
    e.full_name AS employee_name,
    m.id AS manager_id,
    m.full_name AS manager_name
FROM employees e
LEFT JOIN employees m ON m.id = e.manager_id;
~~~

You can declare **two `@EntityResult` entries with the same `entityClass = Employee.class`** using distinct alias sets:

~~~java
@SqlResultSetMapping(
    name = "EmployeeAndManager",
    entities = {
        @EntityResult(
            entityClass = Employee.class,
            fields = {
                @FieldResult(name = "id",
                             column = "employee_id"),
                @FieldResult(name = "fullName",
                             column = "employee_name")
                // Add all other persistent fields/FKs of Employee.
            }
        ),
        @EntityResult(
            entityClass = Employee.class,
            fields = {
                @FieldResult(name = "id",
                             column = "manager_id"),
                @FieldResult(name = "fullName",
                             column = "manager_name")
                // Add all other persistent fields/FKs of Employee.
            }
        )
    }
)
~~~

This is an **abbreviated mapping sketch**: if Employee actually has more persistent fields like `manager`, `version`, `department`, select all needed columns and declare them accordingly. Never treat a two-field illustration as a complete mapping for a multi-field entity.

### Nullable Manager

With a LEFT JOIN, manager can be NULL. Verify provider behavior when all identity columns of the manager EntityResult are NULL and handle a nullable manager element under actual semantics. If you always want a predictable shape for nullable structures, constructor projection with a nullable `managerName` can be easier to manage.

### Never Create Two Independent Managed Employees with the Same Identity

If employee and manager share the same ID in a model-permitted scenario, JPA still respects the identity map. Two slots in `Object[]` do not mean the provider creates two distinct managed Employee instances for the same ID.

## 17. Mapping DTOs with @ConstructorResult

For read-only reports, mapping to a DTO is usually better than loading full entities.

Suppose we want a DTO for:

~~~text
Category code | Total line_total of products in category
~~~

Java DTO:

~~~java
package com.example.shop.dto;

import java.math.BigDecimal;

public class CategoryLineValueDto {

    private final String categoryCode;
    private final BigDecimal totalLineValue;

    public CategoryLineValueDto(
            String categoryCode,
            BigDecimal totalLineValue) {
        this.categoryCode = categoryCode;
        this.totalLineValue = totalLineValue;
    }

    public String getCategoryCode() {
        return categoryCode;
    }

    public BigDecimal getTotalLineValue() {
        return totalLineValue;
    }
}
~~~

Declare the mapping on a persistence-unit-scanned entity:

~~~java
@SqlResultSetMapping(
    name = "CategoryLineValueMapping",
    classes = {
        @ConstructorResult(
            targetClass =
                com.example.shop.dto.CategoryLineValueDto.class,
            columns = {
                @ColumnResult(
                    name = "cat_code",
                    type = String.class),
                @ColumnResult(
                    name = "total_line_value",
                    type = BigDecimal.class)
            }
        )
    }
)
~~~

Columns `cat_code` and `total_line_value` are passed **in exact declaration order** to the constructor:

~~~java
new CategoryLineValueDto(
    (String) catCode,
    (BigDecimal) totalLineValue);
~~~

**Requirement:** the class must have a matching constructor in parameter order, count, and data types. The provider does not match constructor arguments by Java DTO field names.

### Matching Native SQL

~~~sql
SELECT
    c.code AS cat_code,
    COALESCE(
        SUM(ol.line_total),
        CAST(0 AS NUMERIC(18, 2))
    ) AS total_line_value
FROM categories c
JOIN products p ON p.category_id = c.id
LEFT JOIN order_lines ol ON ol.product_id = p.id
WHERE p.tenant_id = ?1
GROUP BY c.id, c.code
ORDER BY c.code;
~~~

`COALESCE(SUM(...), 0)` lets Categories with Products but no OrderLines return 0 under this report policy. **Categories with no Products in the tenant** are excluded because of INNER JOIN products; keeping those Categories requires adjusting JOIN/tenant semantics carefully.

This sum represents **the value of stored OrderLine rows**, which should not automatically be equated with “paid revenue” without accounting for payment status, refunds, taxes, and business adjustments.

### Execution

~~~java
Query query = em.createNativeQuery(
    sql,
    "CategoryLineValueMapping");
query.setParameter(1, tenantId);

List<?> results = query.getResultList();

for (Object raw : results) {
    CategoryLineValueDto dto = (CategoryLineValueDto) raw;
    System.out.println(
        dto.getCategoryCode() + " = "
        + dto.getTotalLineValue());
}
~~~

With **only one ConstructorResult** and no other standalone mapping components, each row is usually returned directly as the DTO. Adding an external scalar `@ColumnResult` outside ConstructorResult changes the shape to a multi-part `Object[]`.

## 18. ConstructorResult + ColumnResult on the Same Row

This example has **two components of different kinds**:

~~~text
Part 1: CategoryLineValueDto(categoryCode, totalLineValue)
Part 2: Long lineCount
~~~

Declaration:

~~~java
@SqlResultSetMapping(
    name = "CategoryValueAndCountMapping",
    classes = {
        @ConstructorResult(
            targetClass =
                com.example.shop.dto.CategoryLineValueDto.class,
            columns = {
                @ColumnResult(
                    name = "cat_code",
                    type = String.class),
                @ColumnResult(
                    name = "total_line_value",
                    type = BigDecimal.class)
            }
        )
    },
    columns = {
        @ColumnResult(
            name = "line_count",
            type = Long.class)
    }
)
~~~

Native SQL:

~~~sql
SELECT
    c.code AS cat_code,
    COALESCE(
        SUM(ol.line_total),
        CAST(0 AS NUMERIC(18,2))
    ) AS total_line_value,
    COUNT(ol.id) AS line_count
FROM categories c
JOIN products p ON p.category_id = c.id
LEFT JOIN order_lines ol ON ol.product_id = p.id
WHERE p.tenant_id = ?1
GROUP BY c.id, c.code;
~~~

Java:

~~~java
Query query = em.createNativeQuery(
    sql, "CategoryValueAndCountMapping");
query.setParameter(1, tenantId);

for (Object raw : query.getResultList()) {
    Object[] row = (Object[]) raw;
    CategoryLineValueDto dto =
        (CategoryLineValueDto) row[0];
    Long numberOfLines = (Long) row[1];
}
~~~

**Subtle point:** the two `@ColumnResult` entries **inside ConstructorResult** do not become two standalone `Object[]` elements. They serve as **two parameters constructing one DTO**, and that DTO occupies a single slot in `Object[]`. Only the top-level `@ColumnResult(name="line_count")` on SqlResultSetMapping becomes a separate scalar element.

## 19. Two or More ConstructorResults in One Mapping

If an SQL row has two independent groups of data, two constructor projections can be defined:

~~~java
@SqlResultSetMapping(
    name = "ProductAndCategoryCards",
    classes = {
        @ConstructorResult(
            targetClass = ProductCardDto.class,
            columns = {
                @ColumnResult(name = "prod_id", type = Long.class),
                @ColumnResult(name = "prod_sku", type = String.class)
            }
        ),
        @ConstructorResult(
            targetClass = CategoryCardDto.class,
            columns = {
                @ColumnResult(name = "cat_id", type = Long.class),
                @ColumnResult(name = "cat_name", type = String.class)
            }
        )
    }
)
~~~

With:

~~~java
public record ProductCardDto(Long id, String sku) {
}

public record CategoryCardDto(Long id, String name) {
}
~~~

Java 17+ example using records; if the provider/version does not reliably support record constructors in your setup, use POJOs with matching public constructors. The annotations above must be placed on an appropriate entity/metadata class, not arbitrarily on a DTO assuming JPA will scan DTOs automatically.

Each row can become:

~~~text
Object[]:
  [0] ProductCardDto
  [1] CategoryCardDto
~~~

This is a **pure DTO projection**, producing no managed entities. In many read-only APIs, this is safer for lifecycle management than returning managed Product and Category entities.

### Are Two DTOs Always Necessary?

No. If the service always uses both parts together, **one combined DTO**:

~~~java
public record ProductCategoryCard(
        Long productId,
        String sku,
        Long categoryId,
        String categoryName) {
}
~~~

can be easier to read than an `Object[]` containing two DTOs. Choose multiple ConstructorResults when there is a clear reuse benefit, not to multiply classes unnecessarily.

## 20. EntityResult + ConstructorResult + ColumnResult

SqlResultSetMapping permits declaring all three groups:

~~~java
@SqlResultSetMapping(
    name = "MixedReportMapping",
    entities = {
        @EntityResult(
            entityClass = Product.class,
            fields = { /* Complete FieldResults */ })
    },
    classes = {
        @ConstructorResult(
            targetClass = CategoryCardDto.class,
            columns = {
                @ColumnResult(name = "cat_id", type = Long.class),
                @ColumnResult(name = "cat_name", type = String.class)
            })
    },
    columns = {
        @ColumnResult(name = "line_count", type = Long.class)
    }
)
~~~

This is a **syntax outline**, not a standalone runnable mapping: replace `/* Complete FieldResults */` with the real FieldResults of Product and SELECT all corresponding columns.

Conceptual row structure:

~~~text
Each row:
  Product entity
  CategoryCardDto DTO
  Long lineCount
~~~

When combining multiple result kinds, verify element order against the mapping definition, document the shape in the repository adapter, and avoid leaking arbitrary `Object[]` up into business layers.

**Important:** having multiple parts in one row does not turn the whole row into a managed aggregate root. Only the entity parts have entity lifecycle; DTOs/scalars are plain result data.

## 21. Choosing EntityResult or ConstructorResult?

| Question | Favors EntityResult | Favors ConstructorResult |
| --- | --- | --- |
| Need to modify the entity in the transaction after querying? | Yes | No |
| Need JPA's identity map? | Yes | No |
| Only need 2–5 columns for display? | Usually too heavy | Suitable |
| Does SQL return every entity column? | Mandatory attention | Not needed |
| Data comes from many tables for a report? | Possible, but complex | Usually clearer |
| Computed fields like COUNT/SUM? | Add ColumnResult | Can fold directly into DTO |
| Want to avoid unintended dirty checking? | Unsuitable if entity is managed | Suitable |
| Results can diverge from entity state independently? | Beware stale state | DTO reflects query snapshot |

### An Architectural Rule of Thumb

For **display/reporting queries**, prefer projections with clear semantics, usually DTOs. For **business operations actively modifying entities**, EntityResult can fit, provided all columns are selected and the persistence context is managed properly.

Do not pick EntityResult merely for convenient Java type casting and then try to “SELECT a few fields” into a half-baked managed entity.

## 22. ColumnResult and Scalar Type Conversion

Databases and JDBC drivers may return raw data types different from the desired domain types:

| SQL Expression | Possible JDBC Value | Desired Java Type |
| --- | --- | --- |
| `COUNT(*)` | Long, BigInteger, or another Number type by provider/dialect | Long |
| `SUM(NUMERIC)` | BigDecimal | BigDecimal |
| `id BIGINT` | Long or compatible Number | Long |
| `VARCHAR` | String | String |
| `DATE` | Date/LocalDate depending on stack | LocalDate per supported mapping |
| `BOOLEAN` or CASE | Boolean/Number/String depending on DB | Boolean/Enum per requirement |

Declaring:

~~~java
@ColumnResult(name = "line_count", type = Long.class)
~~~

specifies the **requested type**. Still, actual conversion depends on compatibility across JDBC data, provider, and DBMS; not every custom type converts simply by setting `type`.

### Do Not Use Integer for COUNT Just Because Tables Are Small

`COUNT` can exceed `int` range. `Long` is the standard choice for large counts.

### NUMERIC and BigDecimal

~~~java
@ColumnResult(
    name = "total_line_value",
    type = BigDecimal.class)
~~~

fits monetary totals from `NUMERIC(18,2)` columns. Never cast to `double` when decimal precision must be preserved.

### Handling NULL Values

With:

~~~sql
SUM(ol.line_total) AS total_line_value
~~~

if a group has no values, SUM can be NULL. Constructors should accept nullable `BigDecimal`, not primitives. If the domain wants 0 displayed, use `COALESCE` in SQL or handle NULL in DTO/service via a clear convention.

## 23. Column Names in ColumnResult Are Result Set Labels

Suppose:

~~~sql
SELECT COUNT(*) AS product_count
FROM products;
~~~

Mapping:

~~~java
@SqlResultSetMapping(
    name = "ProductCount",
    columns = {
        @ColumnResult(name = "product_count", type = Long.class)
    }
)
~~~

`name="product_count"` points to the **SELECT alias**, not necessarily a physical table column name.

If SQL changes to:

~~~sql
SELECT COUNT(*) AS total_products
FROM products;
~~~

while the mapping still points to `product_count`, the query can report a missing column label or conversion error.

### Aliases Can Be Case-Folded by the DBMS

For example, PostgreSQL folds unquoted identifiers to lowercase. Using simple aliases:

~~~sql
AS product_count
~~~

and:

~~~java
@ColumnResult(name = "product_count")
~~~

avoids confusion. If using quoted mixed-case aliases:

~~~sql
AS "productCount"
~~~

then the mapping must match consistently:

~~~java
@ColumnResult(name = "productCount")
~~~

Some providers/drivers handle case differently; for better portability, prefer simple lowercase aliases without spaces or special characters.

## 24. Why Not Use SELECT * When Mapping Multiple Entities?

Example:

~~~sql
SELECT p.*, c.*, ol.*
FROM products p
JOIN categories c ON ...
LEFT JOIN order_lines ol ON ...;
~~~

This SQL has multiple issues:

- `id` repeats across all three tables.
- `name` or `status` can collide.
- Column count changes whenever schema migrations add columns.
- Column order may not hold under application assumptions.
- One Product repeats per OrderLine due to the JOIN.
- JPA does not know which table/column populates which entity unless mapping distinguishes aliases.

With multi-part SqlResultSetMapping, write:

~~~sql
SELECT
    p.id AS prod_id,
    p.sku AS prod_sku,
    -- Remaining Product columns...
    c.id AS cat_id,
    c.code AS cat_code,
    -- Remaining Category columns...
    COUNT(ol.id) AS line_count
...
~~~

The comments merely illustrate structure; real queries must **select all required columns**. That is the explicitness cost that Native SQL + multiple EntityResults typically incur.

## 25. What Role Does @Version Play When Receiving EntityResult?

Product has:

~~~java
@Version
private Long version;
~~~

For JPA optimistic locking to work properly, the entity's version state must be managed consistently. With native entity results, include:

~~~sql
p.version AS prod_version
~~~

and:

~~~java
@FieldResult(
    name = "version",
    column = "prod_version")
~~~

### Having Version Does Not Mean the Query Acquires Locks

The native SELECT above only reads Product and COUNT; it does not apply `PESSIMISTIC_WRITE` or raise isolation. When two transactions concurrently modify Product, optimistic version checks typically fire when flushing/committing managed entity updates.

### External Bulk/Native UPDATEs Can Break Versioning

Example:

~~~sql
UPDATE products
SET price = 999000
WHERE id = 101;
~~~

without checking/updating version under the proper protocol, a native write path may bypass JPA optimistic locking detection.

**SqlResultSetMapping only maps SELECT result sets**. It does not automatically inject version checks into SQL UPDATEs across the system.

## 26. @EmbeddedId and Composite Keys

If an entity has a composite key:

~~~java
@Embeddable
public class ProductKey {
    private Long tenantId;
    private String sku;
}
~~~

with:

~~~java
@EmbeddedId
private ProductKey id;
~~~

then EntityResult mapping must specify **all columns of the embedded key**. Where nested attribute mapping is supported by the JPA version/provider, `@FieldResult.name` can express paths like:

~~~java
@FieldResult(
    name = "id.tenantId",
    column = "key_tenant_id"),
@FieldResult(
    name = "id.sku",
    column = "key_sku")
~~~

These examples illustrate traversing embedded properties. When using `@IdClass`, multiple `@Id` fields, or composite FKs, map **each field and join column** per the exact metadata.

### Why Is Omitting One Composite Key Column Dangerous?

If real identity is:

~~~text
(tenantId=10, sku=BK-01)
~~~

and SQL selects only `sku`, the application cannot distinguish tenant 10's Product from tenant 20's Product with the same SKU. That is not merely a casting error—it breaks entity identity.

### Embedded Key Data Types

An `@Embeddable` used as a key must implement `equals()/hashCode()` accurately over its identity fields. SqlResultSetMapping cannot fix broken `equals()/hashCode()`, nor does it replace composite UNIQUE/PK constraints in the database.

## 27. Entity Inheritance and discriminatorColumn

If Product belongs to an inheritance hierarchy:

~~~java
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "product_type")
public class Product {
    // ...
}
~~~

then Native SQL mapped via EntityResult may need to supply the **discriminator column** so the provider can determine the subtype.

`@EntityResult` has the attribute:

~~~java
@EntityResult(
    entityClass = Product.class,
    discriminatorColumn = "prod_type",
    fields = { /* Complete mapping of required columns */ }
)
~~~

and SQL:

~~~sql
p.product_type AS prod_type
~~~

This is an illustrative outline; actual inheritance mapping depends on SINGLE_TABLE/JOINED/TABLE_PER_CLASS, subtype-specific fields, and provider SQL requirements. Never copy a simple EntityResult onto a complex hierarchy expecting the provider to discover missing columns automatically.

### Do Not Fabricate Subtypes from Scalar DTOs

If a query only needs to display product type, a `ColumnResult(name="prod_type")` or DTO field can be cleaner than instantiating a full managed hierarchy. The choice depends on whether entity lifecycle is genuinely needed.

## 28. ConstructorResult with Enums or Non-Standard Data

Suppose SQL returns:

~~~sql
SELECT p.status AS prod_status
FROM products p;
~~~

On the entity, `Product.status` is `ProductStatus` via `@Enumerated(EnumType.STRING)`. However, in a **ConstructorResult scalar**, `prod_status` may be returned by JDBC as a String from VARCHAR.

If the DTO constructor takes an enum:

~~~java
public ProductStatusDto(ProductStatus status) {
    // ...
}
~~~

do not assume `@ColumnResult(name="prod_status", type=ProductStatus.class)` will automatically convert String to enum across all providers like entity `@Enumerated` does.

A more semantically portable approach is:

~~~java
public class ProductStatusDto {
    private final ProductStatus status;

    public ProductStatusDto(String status) {
        this.status = ProductStatus.valueOf(status);
    }
}
~~~

with:

~~~java
@ColumnResult(
    name = "prod_status",
    type = String.class)
~~~

Validate invalid strings when the database might contain unexpected values, and apply only if the schema truly stores enum names as VARCHAR. Parsing the String can also live in an adapter after the query instead of the constructor for explicit error handling.

### Date and Time Types

`DATE`, `TIMESTAMP`, and `TIMESTAMP WITH TIME ZONE` may be mapped differently by drivers. If a DTO needs `Instant` or `LocalDate`, verify how `ColumnResult.type` is supported by the provider/driver; if unstable, accept a compatible JDBC type and convert in an adapter with an explicit timezone policy.

## 29. Do Not Confuse SqlResultSetMapping with @Converter

`AttributeConverter<X,Y>` converts a **persistent basic attribute** of an entity between domain type and DB type. It is not a general mapper saying “column 1 to Product, column 2 to Category, column 3 to DTO”.

Comparison:

| Feature | Scope |
| --- | --- |
| `@Convert`/`AttributeConverter` | Type conversion for a single persistent attribute |
| `@ColumnResult(type=...)` | Specifies scalar type in a native query result mapping |
| `@FieldResult` | Maps an SQL alias to an entity field/property |
| `@EntityResult` | Constructs an entity from multiple columns per mapping |
| `@ConstructorResult` | Constructs a DTO/object via constructor |
| `@SqlResultSetMapping` | Bundles the result parts above into a named result mapping |

A converter may participate in handling an entity attribute under mapping rules, but it does not replace SQL aliases or multi-entity mappings.

## 30. NamedNativeQuery Combined with SqlResultSetMapping

If SQL is static and reused across multiple places, declare `@NamedNativeQuery` with `resultSetMapping`:

~~~java
@NamedNativeQuery(
    name = "Category.countProducts",
    query = """
        SELECT
            c.code AS cat_code,
            COUNT(p.id) AS product_count
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.id
        GROUP BY c.id, c.code
        ORDER BY c.code
        """,
    resultSetMapping = "CategoryProductCountMapping"
)
@SqlResultSetMapping(
    name = "CategoryProductCountMapping",
    columns = {
        @ColumnResult(
            name = "cat_code",
            type = String.class),
        @ColumnResult(
            name = "product_count",
            type = Long.class)
    }
)
@Entity
public class Category {
    // Standard Category entity mapping.
}
~~~

Both annotations are placed on the entity in this example; Java 15+ allows text blocks. On older source levels, use ordinary string literals.

Execution:

~~~java
Query query = em.createNamedQuery(
    "Category.countProducts");

List<?> rows = query.getResultList();

for (Object raw : rows) {
    Object[] values = (Object[]) raw;
    String code = (String) values[0];
    Long count = (Long) values[1];
}
~~~

### Two Distinct Names

`"Category.countProducts"` is the **named native query name**.

`"CategoryProductCountMapping"` is the **result set mapping name**.

Do not swap them:

~~~java
em.createNamedQuery("Category.countProducts");
~~~

differs from:

~~~java
em.createNativeQuery(sql, "CategoryProductCountMapping");
~~~

The first looks up a declared query. The second accepts dynamic SQL and the mapping name to apply.

### Do Not Arbitrarily Mix resultClass and resultSetMapping for the Same Target

`@NamedNativeQuery` offers mapping options via `resultClass` and `resultSetMapping`. For multi-part results, choose `resultSetMapping` explicitly describing the structure rather than declaring `resultClass` as if the query returned a single entity. Check the API/annotation contract for your version when configuring these two attributes.

## 31. Comparing Three Overloads of createNativeQuery

Common forms:

~~~java
em.createNativeQuery(sql);

em.createNativeQuery(sql, Product.class);

em.createNativeQuery(sql, "ProductCategoryLinesMapping");
~~~

| Creation Call | Meaning |
| --- | --- |
| `createNativeQuery(sql)` | Default/scalar native results without custom mapping |
| `createNativeQuery(sql, Product.class)` | Maps result set to a suitable entity result class |
| `createNativeQuery(sql, "MappingName")` | Uses the `@SqlResultSetMapping` declared with that name |

### When Is resultClass Sufficient?

When SQL selects only **one entity** and supplies all columns matching its mapping, e.g.:

~~~sql
SELECT p.*
FROM products p
WHERE p.id = ?1
~~~

`createNativeQuery(sql, Product.class)` can fit. For SQL joining multiple tables with overlapping column names, or returning entities plus aggregates, **explicit mapping** is usually safer and clearer.

### Do Not Treat the String Overload as a Class Name

~~~java
em.createNativeQuery(sql, "ProductCategoryLinesMapping");
~~~

requires a registered mapping metadata name; it is neither an arbitrary class name nor an SQL table name.

## 32. Sorting and Paginating Multi-Part Result Sets

After creating a native query:

~~~java
Query query = em.createNativeQuery(
    sql,
    "ProductCategoryLinesMapping");

query.setParameter(1, tenantId);
query.setFirstResult(0);
query.setMaxResults(20);

List<?> page = query.getResultList();
~~~

The JPA provider can translate pagination to dialect SQL syntax, subject to its own limitations. **Page ordering must rely on Native SQL's ORDER BY**, not on post-query map/collection ordering.

### Caution When JOINs Multiply Products

Without GROUP BY or semantically accurate DISTINCT:

~~~text
Product#101 + OrderLine#1
Product#101 + OrderLine#2
Product#101 + OrderLine#3
~~~

SQL returns three rows for the same Product. Although EntityResult across those three rows points to the same managed Product instance, **the result list can still contain three `Object[]` rows**, each paired with its own scalar/association.

Never deduce “because Product is the same entity, resultList automatically deduplicates every row in a multi-part result”.

### If Exactly One Row per Product Is Wanted

In the COUNT example, we used:

~~~sql
GROUP BY p.id, ...
~~~

to return one row per Product with its OrderLine count. When joining multiple other collections, examine fan-out and aggregate semantics carefully; `DISTINCT` in SELECT alone cannot fix miscomputed SUM/COUNT expressions.

## 33. COUNT and SUM Easily Break When Joining Multiple Relationships

Suppose a Product has:

~~~text
3 OrderLines
2 Tags
~~~

If SQL joins both:

~~~sql
FROM products p
JOIN order_lines ol ON ol.product_id = p.id
JOIN product_tags pt ON pt.product_id = p.id
~~~

the intermediate result set can have:

~~~text
3 lines × 2 tags = 6 rows
~~~

Computing:

~~~sql
COUNT(ol.id)
~~~

yields 6 instead of 3. You can use:

~~~sql
COUNT(DISTINCT ol.id)
~~~

for the true number of OrderLine rows, yet **`SUM(ol.line_total)` is also multiplied** unless you fix the JOIN or aggregate data at its proper identity.

**Never use `SUM(DISTINCT ol.line_total)` as a general fix**: two distinct OrderLines with identical amounts are still two valid business lines; applying DISTINCT on amounts drops a valid line.

### Correct Approaches

- Remove unnecessary JOINs.
- Use CTEs/derived tables to pre-aggregate each relationship before joining onto Product.
- Split into two native queries when easier to maintain.
- Build a read model/materialized view when the dashboard is large and heavily read.

`@SqlResultSetMapping` only converts **SQL results into Java objects**. It cannot repair **semantically broken SQL aggregates**.

## 34. Is Combining DTOs and Entities Really Necessary?

A query returning:

~~~text
Product entity + Category DTO + line_count
~~~

can be convenient when Product needs subsequent updates in the transaction while Category info is strictly for display.

However, ask yourself:

1. Is managed Product truly needed, or only Product ID/SKU?
2. Does the query carry many entity columns that require maintenance on schema changes?
3. Do report objects need to outlive EntityManager closure?
4. Do you want to avoid lazy-loading and entity serialization issues?
5. Can all scalars be combined into a single DTO?

For read APIs:

~~~java
public record ProductReportRow(
    Long productId,
    String sku,
    String categoryCode,
    long lineCount) {
}
~~~

a single ConstructorResult is usually easier to understand than a multi-part `Object[]`.

When the requirement genuinely calls for **multiple managed entities plus scalars in a single SQL query**, combining EntityResult/ColumnResult is the right tool, provided lifecycle costs are clearly understood.

## 35. NULL Issues with LEFT JOIN and Optional EntityResult

For instance, a Category might not yet be assigned to a Product:

~~~sql
SELECT ...
FROM products p
LEFT JOIN categories c ON c.id = p.category_id
~~~

When Category is absent:

~~~text
p.id  = 101
c.id  = NULL
c.code = NULL
c.name = NULL
~~~

If the mapping includes `@EntityResult(Category.class)`, the Category slot may be NULL when the right side has no identity, though hydration behavior when an entity result has all-null or missing columns depends on mapping and provider.

### Safer Design for Nullable Associations

If only a few pieces of Category info are needed:

~~~sql
c.code AS cat_code
~~~

and:

~~~java
@ColumnResult(name = "cat_code", type = String.class)
~~~

then the application can handle null directly inside a DTO. This avoids constructing a managed Category from an all-NULL set of columns.

### Do Not Use INNER JOIN If Products Without Categories Must Be Kept

Right at the SQL level:

~~~sql
JOIN categories c ...
~~~

already filters out Products lacking the relationship. Rows are lost before SqlResultSetMapping ever runs. Mappings cannot recover rows that SQL never returned.

## 36. Where Do Errors Surface?

A Native SQL query with multi-part mapping can fail at several stages:

| Stage | Example Error |
| --- | --- |
| Persistence unit startup | Duplicate mapping names / invalid annotation metadata |
| Calling `createNativeQuery` | Nonexistent SqlResultSetMapping name |
| Binding parameters | Missing parameters or incompatible binding |
| SQL execution | Wrong table/column names, SQL syntax, permissions, timeout, lock conflict |
| Converting result set to entity | Missing alias, missing PK/FK/version, wrong field mapping |
| Constructing DTO | Missing constructor / type mismatch, scalar NULL passed to primitive |
| Casting Object[] | Wrong assumption about element order or count in mapping |
| Accessing associations post-query | Lazy initialization when context is closed |
| Editing entity and committing | Dirty checking, optimistic lock exception, or constraint error |

### Alias Error Example

SQL:

~~~sql
SELECT p.id AS product_id ...
~~~

Mapping:

~~~java
@FieldResult(name = "id", column = "prod_id")
~~~

Because the query has no `prod_id`, the provider cannot find the expected column label. This error usually surfaces **during execution/result set hydration**, not necessarily when Java calls `createNativeQuery(...)`.

### Constructor Error Example

DTO:

~~~java
CategoryLineValueDto(String, BigDecimal)
~~~

Mapping:

~~~java
@ColumnResult(name = "cat_code", type = String.class),
@ColumnResult(name = "total_line_value", type = Long.class)
~~~

Here the constructor expects BigDecimal while the mapping requests Long. Fix the ColumnResult type rather than forcing all Numbers into Long.

### Provider-Specific Error Behavior

One provider may validate mapping names eagerly at bootstrap, while another reports errors only when the query is created or executed. Therefore, **never assume absolute exception types or failure timing** without checking your current stack.

## 37. Native SQL Does Not Solve Query Security Automatically

Tenant filtering example:

~~~sql
WHERE p.tenant_id = ?1
~~~

The tenant parameter must come from a **trusted authentication context**, not taken directly from a request and treated as valid access.

### Never Concatenate Input Directly into SQL

Avoid:

~~~java
String sql =
    "SELECT ... FROM products WHERE sku = '" +
    userInput + "'";
~~~

This carries SQL injection risk.

Prefer:

~~~sql
WHERE p.sku = ?1
~~~

and:

~~~java
query.setParameter(1, userInput);
~~~

### Dynamic ORDER BY Must Be Whitelisted

You cannot bind a column name:

~~~sql
ORDER BY ?1
~~~

as if it were an SQL identifier; parameters represent **values**, not column names.

Map input to fixed SQL fragments:

~~~java
String orderBy = switch (sortBy) {
    case "sku" -> "p.sku ASC, p.id ASC";
    case "price" -> "p.price ASC, p.id ASC";
    default -> "p.id ASC";
};
~~~

Then append only the application-controlled whitelisted `orderBy`.

### Caution with Row-Level Security

When the DB uses RLS or the app uses provider-level tenant filters, verify whether Native SQL receives the same policies as JPQL/Criteria. Do not assume provider-specific filters are automatically injected into native queries.

## 38. Flush, Transactions, and Native SQL Results

Suppose:

~~~java
Product product = em.find(Product.class, 101L);
// product.changePrice(...);

Query report = em.createNativeQuery(
    sql, "ProductCategoryLinesMapping");
report.setParameter(1, tenantId);

List<?> rows = report.getResultList();
~~~

If Product was modified in RAM without flushing, the reporting SQL may read database state depending on flush mode, provider, and how Native SQL executes.

### Distinguish Three State Layers

1. **Managed entity in RAM**: persistent fields may have changed without an UPDATE yet.
2. **Database after flush**: SQL has executed within the transaction, though not necessarily committed.
3. **Other transactions**: visibility of changes depends on isolation and commit.

`@SqlResultSetMapping` does not control flush, commit, or isolation; it only describes results once SQL returns columns.

### Synchronize Before Native Reports When Needed

If a report must include pending changes from the current transaction, consider:

~~~java
em.flush();
List<?> rows = report.getResultList();
~~~

However, flush synchronizes the entire persistence context, which can trigger constraint errors and acquire locks early; it **does not commit**. Base flush decisions on consistency requirements rather than calling it blindly before every SELECT.

### Bulk Native UPDATE Differs from SELECT Mapping

`@SqlResultSetMapping` is primarily for **returned result sets**. Native UPDATE/DELETE executed via `executeUpdate()` does not return an `Object[]` of EntityResults just because a class carries the annotation.

After bulk/native DML, managed entities may become stale; plan appropriate refresh/clear steps before continuing operations.

## 39. Multi-Part Query Results and Architectural Layering

A repository may know:

~~~text
parts[0] = Product
parts[1] = Category
parts[2] = lineCount
~~~

However, controllers/APIs should not depend directly on these indices.

Recommended design:

~~~text
Database
   |
   v
Native SQL + SqlResultSetMapping
   |
   v
Repository Adapter
   - reads Object[]
   - checks/casts types
   - converts to result model
   |
   v
Service
   - business logic, authorization, transactions
   |
   v
API DTO
~~~

If the service needs managed Product for further modifications, the result model can hold the entity reference alongside report metrics. If the service is read-only, converting to an immutable DTO early keeps the contract simpler.

### Result Model Example

~~~java
public record ProductWithCategoryAndCount(
        Product product,
        Category category,
        long lineCount) {
}
~~~

Repository:

~~~java
List<ProductWithCategoryAndCount> answer =
    new ArrayList<>();

for (Object raw : nativeQuery.getResultList()) {
    Object[] values = (Object[]) raw;
    answer.add(new ProductWithCategoryAndCount(
        (Product) values[0],
        (Category) values[1],
        ((Number) values[2]).longValue()
    ));
}
~~~

Keeping index/cast logic inside the repository lets you change mappings or SQL without leaking JDBC/ORM technicalities across the application.

## 40. Complete Example Using @NamedNativeQuery

To keep the **query name and mapping** side by side for easier management, you can write:

~~~java
@NamedNativeQuery(
    name = "Product.fetchCategoryAndLineCount",
    query = """
        SELECT
            p.id AS prod_id,
            p.tenant_id AS prod_tenant,
            p.sku AS prod_sku,
            p.price AS prod_price,
            p.status AS prod_status,
            p.version AS prod_version,
            p.category_id AS prod_category_fk,
            c.id AS cat_id,
            c.code AS cat_code,
            c.name AS cat_name,
            COUNT(ol.id) AS line_count
        FROM products p
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN order_lines ol ON ol.product_id = p.id
        WHERE p.tenant_id = ?1
        GROUP BY
            p.id, p.tenant_id, p.sku, p.price,
            p.status, p.version, p.category_id,
            c.id, c.code, c.name
        ORDER BY p.id ASC
        """,
    resultSetMapping = "ProductCategoryLinesMapping"
)
@Entity
public class Product {
    // Entity fields and @SqlResultSetMapping shown earlier.
}
~~~

This is an **additional annotation** on Product, not a second Product class declaration in the same source file. When implementing, place `@NamedNativeQuery` alongside `@SqlResultSetMapping` on the Product class defined in section 7.

Invocation:

~~~java
Query query = em.createNamedQuery(
    "Product.fetchCategoryAndLineCount");
query.setParameter(1, tenantId);
query.setMaxResults(50);

List<?> rows = query.getResultList();
~~~

### Advantages

- SQL and mapping names are bound into deployment metadata.
- Call sites only need to know the query name.
- Easy to search and can be checked early by the provider at bootstrap.

### Disadvantages

- Long SQL clutters entity classes with metadata.
- SQL changes during schema migrations require updating annotations.
- Some reports need dynamic predicate structures; native SQL strings built from whitelisted fragments can fit better.

Choosing between a named native query and dynamically constructed native SQL is a code-organization decision and **does not alter SqlResultSetMapping semantics**.

## 41. Testing Multi-Part Mappings

A unit test mocking `Query.getResultList()` to return `Object[]` does not verify that the JPA provider maps aliases, FKs, and constructors properly. Integration tests with a provider and DBMS close to production are needed.

### Small Dataset

~~~text
Category:
    id=1, code=BOOK, name=Sách
    id=2, code=TECH, name=Thiết bị

Product:
    id=101, tenant=10, sku=BK-01, category=1, price=100000
    id=102, tenant=10, sku=BK-02, category=1, price=150000
    id=201, tenant=20, sku=TC-01, category=2, price=900000

OrderLine:
    id=1, product=101, lineTotal=100000
    id=2, product=101, lineTotal=200000
    id=3, product=102, lineTotal=150000
~~~

With `tenant=10`, the `ProductCategoryLinesMapping` query must return:

| Product | Category | line_count |
| --- | --- | ---: |
| BK-01 | BOOK | 2 |
| BK-02 | BOOK | 1 |

Product TC-01 must not be returned because it belongs to tenant 20.

### Scenarios to Test

1. Product with **0 OrderLines**: COUNT=0 via LEFT JOIN and COUNT(ol.id).
2. Two entities sharing ID 1: correct identity mapping per class.
3. `Product.category` mandatory FK: mapping does not omit FK alias.
4. SQL changes an alias while annotation is unchanged: test catches mapping failure.
5. Large scalar COUNT: handled by appropriate Long/Number.
6. DTO constructor matches argument count, order, and types.
7. Returned entity satisfies `em.contains(entity)` in the persistence context.
8. Query does not leak another tenant's data into `Object[]`.
9. Pagination has a stable ORDER BY.
10. Native reports and managed state behave properly after flush/clear/refresh within transactions.

### Why Test on the Active DBMS?

Native SQL depends on dialect. PostgreSQL, MySQL, SQL Server, and Oracle differ in:

- Numeric data types.
- Alias casing/quoting.
- Pagination syntax.
- `CAST`/`COALESCE` behavior.
- SQL functions and aggregates.
- Driver return types for DATE/TIMESTAMP/NUMERIC.

`@SqlResultSetMapping` does not turn a DBMS-specific SQL query into portable SQL.

## 42. Common Errors and How to Handle Them

| Error | Common Cause | Resolution |
| --- | --- | --- |
| Mapping not found | Wrong result set mapping name or unscanned class | Register metadata and verify exact name |
| Using `createNativeQuery(sql)` alone expecting Entity + DTO | No result mapping declared | Use overload with mapping name |
| `ClassCastException` casting row to Product | Mapping returns multi-part `Object[]` | Handle row structure properly |
| `parts[1]` is not Category | Reordered declarations or misunderstood mapping | Sync mapping with repository adapter |
| SQL selects `p.id` and `c.id` without aliases | Duplicate column labels | Distinct aliases `prod_id`, `cat_id` |
| FieldResult points to `price`, SQL alias is `prod_price` | Column name mismatch | `@FieldResult(name="price", column="prod_price")` |
| EntityResult returns entity with missing state | SQL only selects a few columns | Select all persistent columns/FK/version or switch to DTO |
| Entity with composite key gets wrong identity | Missing part of composite PK | Map the entire key |
| Hibernate/JPA reports FK error during hydration | Missing `category_id` or wrong relationship alias | Select and map association join column |
| DTO constructor not invoked | Wrong ColumnResult count/order/type | Sync with constructor signature |
| COUNT receives wrong type | Driver/provider returns different Number | Declare `type=Long.class` appropriately and verify in adapter |
| Empty SUM returns null | SQL aggregate does not default to 0 | COALESCE or nullable DTO |
| COUNT Product=1 when no OrderLine exists | Using COUNT(*) on LEFT JOIN | COUNT(ol.id) |
| COUNT/SUM doubled | Joining multiple to-many associations | Fix JOIN/fan-out before mapping |
| Product data stale after native query | Identity map or transaction snapshot | Check refresh/clear and isolation |
| Modified entity fails to commit | Transaction/optimistic version/constraint issue | Manage transactions and `@Version` properly |
| SQL reports syntax error | Native SQL invalid for DBMS | Verify dialect and execution plan |
| Named native query not found | Confused query name with mapping name | Use `createNamedQuery(queryName)` |
| Using `getSingleResult()` when query returns many Products | Missing unique condition | Use list/pagination or ID condition |
| DTO not dirty-checked | DTO is unmanaged | Load managed entity to update |
| SQL omits tenant filter | Native SQL does not auto-inherit all filters | Enforce ACL/tenant in SQL and infrastructure |
| Paginated query duplicates Products | JOIN multiplies rows | Group/deduplicate at right unit; page IDs first |
| Data leaked via logs | Logging sensitive SQL parameters | Log with control, mask sensitive data |

## 43. Designing a Multi-Part SqlResultSetMapping Step by Step

For each new Native SQL query, follow this sequence:

1. **Determine the meaning of one result row:** Product, OrderLine, or an aggregated group?
2. **List the components to return:** entities, DTOs, scalars; is a managed entity truly needed?
3. **Design accurate business SQL:** JOIN cardinality, WHERE, GROUP BY, NULL semantics.
4. **Assign unique aliases to every column:** avoid `SELECT *` across multiple tables.
5. **Select all persistent fields for EntityResult:** PK, FK, version, and all required fields.
6. **Declare FieldResults by alias:** never confuse Java field names with physical column names or labels.
7. **Declare ConstructorResult:** pick DTO and public constructor with parameters in order.
8. **Declare ColumnResult:** specify alias name and matching scalar type.
9. **Give the mapping a unique name:** so the repository creates NativeQuery by name.
10. **Build an adapter for `Object[]`:** centralize casts/type handling and hide indices from services.
11. **Apply security filters:** never omit tenant/authorization predicates.
12. **Manage transactions/lifecycle:** EntityResult is managed, DTO is unmanaged, flush/isolation remain distinct.
13. **Add ORDER BY when paginating:** include a stable tie-breaker.
14. **Run integration tests on a real DBMS:** covering NULL columns, scalar aggregates, multiple entities, and mismatches.
15. **Inspect the SQL plan:** native queries still need indexes, statistics, and result limits.

### Short Decision Tree

~~~text
Need Native SQL returning data to Java
                 |
                 v
           Only 1 entity?
           /           \
         Yes            No
         |               |
         v               v
  SQL has all fields?  Need managed entity?
      /     \            /           \
    Yes      No        Yes            No
    |         |         |              |
    v         v         v              v
 resultClass  DTO    EntityResult    ConstructorResult
    or     projection   +            or ColumnResult
 EntityResult        DTO/scalar
                        |
                        v
             Multi-part SqlResultSetMapping
                        |
                        v
                Object[] / Adapter
                        |
                        v
                Service / API DTO
~~~

## 44. Practice Exercises

### Exercise 1 — Entity and Scalar

A Native SQL query returns all Product columns and `COUNT(ol.id) AS line_count`. Which annotations are needed?

**Hint:** `@SqlResultSetMapping` containing `@EntityResult(Product.class)` and `@ColumnResult(name="line_count",type=Long.class)`; SQL must select all Product columns.

### Exercise 2 — Two Entities

SQL joins `products` and `categories`, both having an `id` column. Why use `prod_id` and `cat_id`?

**Hint:** prevents duplicate column labels; each EntityResult's `@FieldResult` points to its exact alias.

### Exercise 3 — Object[] Shape

A mapping declares one Product EntityResult, one Category EntityResult, and one Long ColumnResult. What does `getResultList()` return for each row?

**Hint:** an `Object[]` containing Product, Category, Long per the mapping structure.

### Exercise 4 — ConstructorResult

DTO `CategoryLineValueDto(String, BigDecimal)`. SQL returns `cat_code` and `total_line_value`. Write two ColumnResults inside a ConstructorResult in the proper order.

**Hint:** `@ColumnResult(name="cat_code",type=String.class)` first, `@ColumnResult(name="total_line_value",type=BigDecimal.class)` second.

### Exercise 5 — ConstructorResult + ColumnResult

A mapping has a ConstructorResult DTO with two fields, and an outer ColumnResult `line_count`. How many elements does `Object[]` have?

**Hint:** two: the DTO and the Long. The two constructor fields do not become two standalone array elements.

### Exercise 6 — Partial Entity

SQL returns only `p.id, p.sku`, yet maps to Product which has price/status/version/category. Should that be treated as a full managed Product?

**Hint:** no. Select all persistent columns or return a DTO containing only ID/SKU.

### Exercise 7 — Optimistic Version

Product has `@Version Long version`. When a Native SQL mapping returns Product entities, why must the version column be included?

**Hint:** version belongs to persistent state supporting optimistic locking; omitting it leaves the entity result incomplete.

### Exercise 8 — Association FK

`Product.category` is ManyToOne via `category_id`. Which alias should the EntityResult mapping reference?

**Hint:** the Product FK column alias such as `prod_category_fk`; map the relationship via `@FieldResult(name="category",column="prod_category_fk")`.

### Exercise 9 — COUNT in LEFT JOIN

A Product has no OrderLine. How do `COUNT(*)` and `COUNT(ol.id)` differ?

**Hint:** `COUNT(*)` may be 1 because LEFT JOIN preserves a NULL-extended row; `COUNT(ol.id)=0`.

### Exercise 10 — Managed or DTO?

A query returns `CategorySalesDto` from ConstructorResult. Does modifying DTO properties inside a transaction automatically UPDATE Category/Product?

**Hint:** no. DTOs are not managed entities.

### Exercise 11 — Named Query

Distinguish `createNamedQuery("Product.fetchCategoryAndLineCount")` from `createNativeQuery(sql,"ProductCategoryLinesMapping")`.

**Hint:** the first name looks up a NamedNativeQuery; the second looks up a result set mapping for the supplied SQL.

### Exercise 12 — SQL Aliases

A mapping requests `@ColumnResult(name="line_count")`, yet SQL writes `AS lines_total`. What issue can occur?

**Hint:** column label not found. Keep alias names and metadata consistent.

### Exercise 13 — Row-Multiplying JOIN

A Product has 2 tags and 3 order lines; SQL joins both and computes `SUM(line_total)`. How can the result go wrong?

**Hint:** 6 intermediate rows, doubling each `line_total`. Fix the query/aggregate; mappings cannot repair it.

### Exercise 14 — Tenant Scope

A native query lacks a tenant predicate, even though the JPA entity has a tenant field. Can you assume every provider automatically injects tenant conditions into native SQL?

**Hint:** no. Verify stack policies; enforce access filters in a trusted place.

### Exercise 15 — Scalar Type

`SUM(NUMERIC(18,2))` returns a monetary sum. Should a financial DTO choose `BigDecimal` or `Double`?

**Hint:** BigDecimal, with explicit null/rounding rules per business logic.

### Exercise 16 — Multi-Part DTO

An API only needs Product ID, SKU, Category code, and Count; must it return managed Product + Category entities?

**Hint:** no. A single DTO constructor projection is simpler, lighter, and decoupled from the persistence context.

### Exercise 17 — Composite ID

Product identity is `(tenantId, sku)`. Native SQL selects only `sku`. Why is that insufficient for EntityResult?

**Hint:** cannot uniquely identify entities across tenants; must select the complete composite key.

### Exercise 18 — Stored Procedures

A procedure returns two separate ResultSets, one with Products and one with Categories. Can a multi-part SqlResultSetMapping merge two ResultSets into one `Object[]` automatically?

**Hint:** no. These are two separate JDBC result sets; use `StoredProcedureQuery` and process each result set per its contract.

## 45. Quick Reference Table

| Goal | Approach |
| --- | --- |
| Map one entity with full columns | `@EntityResult` |
| Map two entities on the same row | Two `@EntityResult` entries, separate aliases |
| Map SQL alias to Java field | `@FieldResult(name="field", column="alias")` |
| Map COUNT to Long | `@ColumnResult(name="count_alias",type=Long.class)` |
| Map monetary SUM to BigDecimal | `@ColumnResult(name="sum_alias",type=BigDecimal.class)` |
| Map multiple scalars into a DTO | `@ConstructorResult(targetClass=...,columns=...)` |
| Entity + DTO + scalar | Combine `entities`, `classes`, and `columns` |
| Run dynamic SQL with mapping | `em.createNativeQuery(sql,"MappingName")` |
| Run named query | `em.createNamedQuery("QueryName")` |
| Retrieve mapped parts | `Object[]` per row when multi-part |
| Avoid scattered indices/casts | Repository adapter converting to a result model |
| Entity with `@Version` | Select/map version column and persistent fields |
| Overlapping SQL column names | Distinct aliases like `prod_id`, `cat_id` |
| Entity missing columns | Select all columns or use DTO projection |
| SQL joining multiple collections | Check fan-out and pre-aggregate before mapping |
| Paginated query | Stable ORDER BY, page limits |
| Multi-tenant query | Enforce tenant/ACL in SQL or verified policy |

## Conclusion

**`@SqlResultSetMapping` enables JPA to map a Native SQL row into multiple semantically clear components**, rather than forcing the application to treat every JDBC column as an untyped list. `@EntityResult` builds entities from complete column sets, `@FieldResult` links persistent fields to SQL aliases, `@ConstructorResult` builds DTOs via constructors from ordered `@ColumnResult`s, and `@ColumnResult` directly represents scalars like COUNT or SUM.

When a mapping has multiple result parts, each row is normally handled as an **`Object[]` holding entities, DTOs, and/or scalars per the declared structure**. Only entity elements have a managed/detached lifecycle in the persistence context; DTOs and scalars are not dirty-checked. If only a read projection is needed, a plain DTO is usually far better than mapping a partial entity.

To use SqlResultSetMapping accurately and sustainably, **design SQL with unique aliases, select complete columns and entity keys, keep constructors/types consistent, understand JOIN/NULL/aggregate effects, enforce security predicates, and encapsulate `Object[]` inside repository adapters**. Good mapping integrates Native SQL cleanly with the Java model, though it never replaces business-accurate SQL, testing on a real DBMS, or sound transaction and concurrency management.
