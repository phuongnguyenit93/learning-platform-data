# DTO Projections, Constructor Expressions, and Tuple Mapping in HQL/Hibernate

## 1. Problem: A Query Can Return Multiple Result Shapes

When working with Hibernate, not every query needs to return an entity managed by the persistence context. A product listing screen might only need **code, name, selling price, and stock quantity**; a department report might only need **department name and total employees**. If the application always loads full entities and traverses associations to build responses, it can incur object hydration overhead, keep entities in the persistence context, trigger lazy loading, or cause N+1 queries.

In the context of **query results and pagination**, three result types are especially important:

1. **Entity result**: HQL returns entities such as `Product` or `Department`; Hibernate can manage their state in the persistence context.
2. **DTO projection**: the query selects only the required columns/expressions and constructs data objects such as `ProductRow`, a Java record, or a class with a constructor.
3. **Tuple result**: the query returns a row containing multiple elements that do not necessarily belong to the same entity; the application reads them by **alias** or **position**, and can then map them to a DTO.

Example of two queries with different purposes:

```java
// Returns managed Product entities.
List<Product> products = em.createQuery(
        "select p from Product p",
        Product.class
    )
    .getResultList();

// Returns data for a listing screen.
List<ProductRow> rows = em.createQuery(
        """
        select new com.example.catalog.ProductRow(
            p.id, p.sku, p.name, p.price
        )
        from Product p
        """,
        ProductRow.class
    )
    .getResultList();
```

The second query is called a **constructor projection**. `ProductRow` does not become an entity merely because it is instantiated from HQL; it is a plain result object.

### 1.1. Learning Objectives

After this lesson, you should be able to distinguish:

- When to fetch an entity, scalar, `Object[]`, DTO, or `Tuple`.
- How to write `select new fully.qualified.Dto(...)` in HQL/JPQL.
- How to map into Java records, immutable classes, or classes with constructors.
- How to read a `Tuple` by alias, index, and `getElements()`, and convert it to a DTO.
- Differences between constructor projection and `Tuple` in type checking, maintainability, and portability.
- How to combine projections with `JOIN`, aggregates, `GROUP BY`, `ORDER BY`, and pagination.
- Limitations of pagination when joining collections, as well as count query requirements.
- Practical pitfalls involving data types, nulls, aliases, duplicate rows, and complex queries.

## 2. Running Example Model

Suppose a system has product and department tables:

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : classifies
    DEPARTMENT ||--o{ EMPLOYEE : employs
    CATEGORY {
        bigint id PK
        varchar name
    }
    PRODUCT {
        bigint id PK
        varchar sku
        varchar name
        decimal price
        boolean active
        bigint category_id FK
    }
    DEPARTMENT {
        bigint id PK
        varchar name
    }
    EMPLOYEE {
        bigint id PK
        varchar full_name
        bigint department_id FK
    }
```

Illustrative entities:

```java
import java.math.BigDecimal;
import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 16, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}

    // Getters, constructors, and business methods omitted.
}
```

```java
@Entity
@Table(name = "categories")
public class Category {
    @Id
    private Long id;

    private String name;

    // Getters and constructors.
}
```

Subsequent snippets assume a `Department` entity with `id`, `name`, and an `employees` association, and an `Employee` entity with `id`, `fullName`, and `department`. Necessary Java/Jakarta imports are omitted in short snippets to focus on projection syntax. All queries should execute within a properly managed `EntityManager` or `Session` lifecycle, with a transaction when required by the use case.

### 2.1. HQL/JPQL Uses Properties, Not SQL Column Names

```hql
select p.sku, p.name, p.price
from Product p
```

The expressions `p.sku`, `p.name`, and `p.price` are properties of `Product`. Do not replace them with `p.product_sku` or SQL column names if the entity lacks matching properties.

## 3. Common Result Types

### 3.1. Returning Entities

```java
List<Product> products = em.createQuery(
        "select p from Product p where p.active = true",
        Product.class
    )
    .getResultList();
```

Each result row is typically a managed `Product` in the persistence context. Changes on managed entities can be synchronized by Hibernate on flush within an appropriate transaction. Loading entities makes sense when the use case needs business behavior, state mutations, or association traversal per a designed fetch plan.

### 3.2. Returning a Single Scalar

```java
List<String> names = em.createQuery(
        "select p.name from Product p order by p.name",
        String.class
    )
    .getResultList();
```

The query returns only names; there is no need to instantiate `Product` entities. This is also a projection, with only a single output expression.

### 3.3. Returning Multiple Scalars via Object[]

```java
List<Object[]> results = em.createQuery(
        """
        select p.id, p.name, p.price
        from Product p
        order by p.id
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : results) {
    Long id = (Long) row[0];
    String name = (String) row[1];
    BigDecimal price = (BigDecimal) row[2];
}
```

`Object[]` is simple, but column order creates an implicit contract. Changing the `SELECT` order without updating the Java code can cause cast failures or assign data to the wrong variables.

### 3.4. DTO Projection and Tuple

```hql
select new com.example.catalog.ProductRow(p.id, p.sku, p.name, p.price)
from Product p
```

or:

```hql
select p.id as id, p.sku as sku, p.name as name, p.price as price
from Product p
```

In the first form, HQL constructs the DTO directly. In the second form, the application can use `Tuple` to access each element by alias. Both typically select fewer fields than an entity result and do not manage the DTO as an entity.

| Result | Typical query | Usage | Limitations |
|---|---|---|---|
| Entity | `select p` | Domain logic, updating managed state | May load unnecessary fields/associations |
| Scalar | `select p.name` | Single value per row | Cannot represent multi-field structures |
| `Object[]` | `select p.id, p.name` | Cast by index | Prone to order/type mix-ups |
| DTO constructor | `select new ...ProductRow(...)` | Fixed read models, APIs/lists | Constructor must match select list |
| `Tuple` | `select p.id as id, ...` | Dynamic results or custom mapping | Aliases and casts must be managed |

## 4. What Is a DTO Projection?

A **Data Transfer Object (DTO)** is an object used to encapsulate data exchanged across layers or returned to clients. DTOs usually do not require `@Entity`, have no managed/persisted lifecycle of their own, and do not represent a database row subject to dirty checking.

A DTO for a product listing page:

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductRow(
        Long id,
        String sku,
        String name,
        BigDecimal price
) {}
```

The DTO contains only the four fields the screen needs; it does not carry the `Product.category` association, collections, version, or persistence logic.

### 4.1. Benefits of Projections

- **Less data:** select only required expressions instead of all entity state by default.
- **Smaller object graph:** avoids accidentally initializing associations.
- **Clear API contract:** the DTO exposes only fields the client is allowed to read.
- **Easier pagination:** can return one row per logical result when the query is designed properly.
- **Supports aggregates:** represents `COUNT`, `SUM`, `AVG` without creating fake "report" entities.
- **No dirty checking on DTOs:** modifying a DTO does not automatically update the database.

Projections are **not automatically faster** in every use case. Actual gains depend on field count, query plans, result size, `JOIN`s, and mapping overhead. For operations that must mutate entities, loading managed entities is still necessary.

### 4.2. A DTO Is Not a Managed Entity

```java
ProductRow row = ...; // Obtained from constructor projection.

// No setters because records are immutable.
// Even for a class with setters, modifying a DTO does not trigger Hibernate to update Product.
```

Do not call `em.persist(row)` or `em.merge(row)` unless it is truly a mapped entity (in which case it is no longer a pure DTO). To update a product, load the managed `Product` inside a transaction, run authorization/validation, and mutate the entity's state.

### 4.3. DTOs Should Be Immutable with Clear Semantics

Java records suit concise read models. Immutable classes also work well when custom constructors, validation, or presentation logic are needed. Avoid returning raw entities over REST just to save creating a DTO class: serializers may touch lazy associations, causing N+1 queries, field exposure, or bidirectional relationship cycles.

## 5. Constructor Expressions in HQL/JPQL

### 5.1. `select new` Syntax

JPQL supports constructor expressions with this structure:

```hql
select new com.example.catalog.ProductRow(
    p.id,
    p.sku,
    p.name,
    p.price
)
from Product p
where p.active = true
order by p.name, p.id
```

In code:

```java
List<ProductRow> rows = em.createQuery(
        """
        select new com.example.catalog.ProductRow(
            p.id, p.sku, p.name, p.price
        )
        from Product p
        where p.active = :active
        order by p.name, p.id
        """,
        ProductRow.class
    )
    .setParameter("active", true)
    .getResultList();
```

Hibernate reads the selected values from the result set and invokes the matching constructor of `ProductRow`. For a Java record, the canonical constructor matches the component list.

### 5.2. Why Must the Fully Qualified Class Name Be Used?

In portable JPQL constructor expressions, `new` is followed by the fully qualified class name, such as `com.example.catalog.ProductRow`. This allows the provider to resolve the DTO when parsing the query.

Some Hibernate versions support additional HQL-specific syntax or convenient result-packaging mechanisms, but when you want queries portable across JPA providers, use the fully qualified constructor syntax.

### 5.3. No `@Entity`, `@Table`, or `@Column` Needed on the DTO

```java
public record ProductRow(
        Long id, String sku, String name, BigDecimal price
) {}
```

This record needs no mapping annotations. HQL instantiates it via the constructor with matching parameters. A class with an appropriate public constructor also works:

```java
public final class ProductRowClass {
    private final Long id;
    private final String name;
    private final BigDecimal price;

    public ProductRowClass(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
}
```

Corresponding constructor expression:

```hql
select new com.example.catalog.ProductRowClass(
    p.id, p.name, p.price
)
from Product p
```

### 5.4. Parameter Order and Types Must Match

```java
public record ProductRow(
        Long id,
        String sku,
        String name,
        BigDecimal price
) {}
```

The query must supply arguments in the exact order: `Long`, `String`, `String`, `BigDecimal`. If you write:

```hql
select new com.example.catalog.ProductRow(
    p.name, p.sku, p.id, p.price
)
from Product p
```

Hibernate cannot find a matching constructor or may fail with a type/instantiation error. If two parameters share type `String` and are swapped, the constructor still succeeds and **the data will have the wrong meaning**. Thus, select order is part of the DTO contract.

### 5.5. Aliases Do Not Override Constructor Order

```hql
select new com.example.catalog.ProductRow(
    p.id, p.sku, p.name, p.price
)
from Product p
```

In a constructor projection, mapping is **by position of the expressions and constructor arguments**. An alias like `p.name as productName` does not automatically bind data to a DTO field named `productName`.

Do not confuse constructor projection with JavaBean setter-based mapping.

### 5.6. Nulls and Primitive Fields

If a nullable column such as `description` can be null, use reference types:

```java
public record ProductDescriptionRow(
        Long id,
        String description
) {}
```

If a constructor takes primitive parameters like `int`, `long`, or `boolean` and the result can be null, unboxing can fail. For nullable fields, use `Integer`/`Long`/`Boolean` or provide a `coalesce` expression with an appropriate fallback of the same type.

Example:

```hql
select new com.example.catalog.ProductDescriptionRow(
    p.id,
    p.description
)
from Product p
```

### 5.7. Constructor Projections Can Contain Expressions, Not Just Fields

```hql
select new com.example.catalog.ProductLabel(
    p.id,
    concat(p.sku, ' - ', p.name),
    p.price
)
from Product p
```

DTOs can hold computed values. Expression types must match the constructor. When using database-specific functions, check HQL/JPQL and SQL dialect portability.

## 6. Constructor Expressions with JOIN

A page needs product information and category name. It is not necessary to load the entire `Category` entity:

```java
public record ProductCatalogRow(
        Long id,
        String sku,
        String name,
        String categoryName,
        BigDecimal price
) {}
```

HQL:

```hql
select new com.example.catalog.ProductCatalogRow(
    p.id,
    p.sku,
    p.name,
    c.name,
    p.price
)
from Product p
left join p.category c
where p.active = true
order by p.name, p.id
```

`LEFT JOIN` preserves products without a category; in that case `categoryName` is null.

Illustrative SQL:

```sql
SELECT p.id, p.sku, p.name, c.name, p.price
FROM products p
LEFT JOIN categories c ON c.id = p.category_id
WHERE p.active = true
ORDER BY p.name, p.id;
```

This DTO projection avoids hydrating `Category` entities just to read `c.name`. It also avoids calling `product.getCategory().getName()` in a loop, eliminating the lazy N+1 pattern for that use case.

### 6.1. Regular JOIN Differs from JOIN FETCH

Use:

```hql
left join p.category c
```

when you only need to select columns from the association in a DTO. **There is no need for `join fetch`**, because a constructor projection does not return the owning entity for Hibernate to hydrate the association onto. Writing `join fetch` in a pure DTO select query may be invalid or cause an error because the owner is not in the select list.

`JOIN` references related data; `JOIN FETCH` initializes an association of a returned entity. They solve different needs.

### 6.2. Joining a Collection Can Multiply Rows

If `Department` has many `Employee` records:

```hql
select new com.example.reporting.DepartmentEmployeeRow(
    d.id, d.name, e.id, e.fullName
)
from Department d
join d.employees e
```

A `Department` with 10 `Employee` records produces **10 DTO rows**. This is not a Hibernate bug: the query requests one row per Department–Employee pair.

If the goal is **one DTO per Department**, choose one of these approaches:

- Aggregate with `count(e)` and `group by`.
- Select only parent data and query children separately.
- Build nested DTOs from two queries grouped in the application.
- Paginate parents first, then load associations by parent IDs.

Do not use `distinct` as a general way to "collapse" ten different employees into a single DTO with a collection. `DISTINCT` only removes rows with identical selected values; it does not build nested lists for you.



## 7. DTO Projections with Aggregates and GROUP BY

Reports often need sums, averages, or counts rather than full entities.

### 7.1. One Row per Department

DTO:

```java
package com.example.reporting;

public record DepartmentSummary(
        Long departmentId,
        String departmentName,
        Long employeeCount
) {}
```

HQL:

```hql
select new com.example.reporting.DepartmentSummary(
    d.id,
    d.name,
    count(e.id)
)
from Department d
left join d.employees e
group by d.id, d.name
order by d.name, d.id
```

`LEFT JOIN` keeps departments with no employees; `count(e.id)` for that group is 0. Do not use `count(*)` indiscriminately with a left join if the goal is the child count, because the left-joined row still exists even when the child is null.

In JPA/HQL, `count(...)` normally produces a Java `Long` result; hence using `Long employeeCount` in the DTO expresses the type cleanly.

### 7.2. Results of Other Aggregates

| Expression | Typical Java type | Notes |
|---|---|---|
| `count(e.id)` | `Long` | 0 when the group has no non-null values |
| `sum(e.salary)` | Depends on expression type, e.g., `BigDecimal` if salary is `BigDecimal` | Can be null when there are no values to sum |
| `avg(e.salary)` | Usually `Double` per JPQL rules | Can be null when there are no values |
| `min(e.salary)` | Matches expression type | Can be null |
| `max(e.salary)` | Matches expression type | Can be null |

If an aggregate can be null, do not use primitives in the DTO unless you handle nulls via `coalesce` and verify the expression type.

### 7.3. Multiple Collection Joins Produce Wrong Counts

Suppose `Department` has two collections: `Employee` and `Project`. Query:

```hql
select d.id, count(e.id), count(p.id)
from Department d
left join d.employees e
left join d.projects p
group by d.id
```

If a `Department` has 5 employees and 3 projects, the joins can produce 15 rows, multiplying both `count(e.id)` and `count(p.id)`. In some use cases `count(distinct e.id)` and `count(distinct p.id)` can be used; for large datasets, splitting into aggregate subqueries or separate queries can be more efficient.

Projections do not automatically eliminate row multiplication caused by SQL `JOIN`s. Understanding cardinality is essential.

## 8. What Is Tuple?

`jakarta.persistence.Tuple` represents a **row of multiple typed elements**. Unlike `Object[]`, `Tuple` lets you access elements by alias, position, or `TupleElement<?>`.

Common APIs:

- `tuple.get("alias")`: retrieves the value by alias, returning `Object`.
- `tuple.get("alias", Long.class)`: retrieves by alias and expected type.
- `tuple.get(0)`: retrieves the first element by **0-based** index.
- `tuple.get(0, Long.class)`: retrieves by index and type.
- `tuple.getElements()`: lists element metadata, aliases, and Java types.
- `tuple.toArray()`: returns values as an `Object[]`.

**Note:** `Tuple.get(int)` indexes start at 0, unlike positional query parameters `?1` which start at 1.

## 9. Querying Tuple with HQL

Hibernate supports selecting `Tuple.class` as the result type for HQL queries with multiple expressions:

```java
import jakarta.persistence.Tuple;
import java.math.BigDecimal;
import java.util.List;

List<Tuple> rows = em.createQuery(
        """
        select
            p.id as productId,
            p.sku as sku,
            p.name as productName,
            p.price as price
        from Product p
        where p.active = :active
        order by p.id
        """,
        Tuple.class
    )
    .setParameter("active", true)
    .getResultList();

for (Tuple row : rows) {
    Long id = row.get("productId", Long.class);
    String sku = row.get("sku", String.class);
    String name = row.get("productName", String.class);
    BigDecimal price = row.get("price", BigDecimal.class);

    System.out.printf("%d %s %s %s%n", id, sku, name, price);
}
```

HQL is processed by Hibernate, so `Tuple.class` as a result type is supported in modern Hibernate. If you need a Jakarta Persistence portable path for `Tuple`, the **Criteria API with `CriteriaQuery<Tuple>`** is the clear standard choice.

### 9.1. Aliases Come from SELECT, Not Automatically from Property Names

In the query:

```hql
select p.id as productId, p.name as productName
from Product p
```

you can read:

```java
row.get("productId", Long.class);
row.get("productName", String.class);
```

Do not assume an alias `productName` exists if the query only says `select p.name` without `as productName`. Auto-generated alias behavior can vary by provider and query.

**Rule:** if you want to access `Tuple` elements by name, give each expression an explicit, unique alias.

### 9.2. Accessing Tuple by Index

```java
Tuple row = rows.get(0);

Long id = row.get(0, Long.class);
String sku = row.get(1, String.class);
String name = row.get(2, String.class);
BigDecimal price = row.get(3, BigDecimal.class);
```

Positions 0, 1, 2, 3 correspond to the order of expressions in `SELECT`. Changing the select order requires updating index-based code. When stable aliases exist, reading by alias is usually easier to maintain.

### 9.3. Inspecting Tuple Element Metadata

```java
for (TupleElement<?> element : row.getElements()) {
    System.out.printf(
        "alias=%s, javaType=%s%n",
        element.getAlias(),
        element.getJavaType().getName()
    );
}
```

`TupleElement` may return a null alias if the query did not set one explicitly. Metadata is useful for flexible mapping, debugging, or reporting frameworks, but do not use `getJavaType()` to avoid designing a proper DTO type contract.

### 9.4. Accessing Tuple with Wrong Alias or Wrong Type

```java
row.get("wrongAlias");
row.get("productId", String.class);
```

These calls can throw `IllegalArgumentException` if the alias does not exist or the value is not assignable to the requested type. Do not "fix" this by coercing everything via `String.valueOf` when the business expects a real `Long` or `BigDecimal`.

### 9.5. Nulls in Tuple

If a `LEFT JOIN` has no matching association:

```hql
select p.id as id, c.name as categoryName
from Product p
left join p.category c
```

then `row.get("categoryName", String.class)` can return `null`. Thus the corresponding DTO should allow `null` or handle an explicit fallback:

```java
String categoryName =
        row.get("categoryName", String.class);

String label = categoryName == null
        ? "Uncategorized"
        : categoryName;
```

Do not treat `null` in a `Tuple` as a mapping bug by default; check `LEFT JOIN` semantics and data first.

## 10. Tuple via the Jakarta Persistence Criteria API

The Criteria API lets you build tuple queries in a portable way. Example:

```java
import jakarta.persistence.Tuple;
import jakarta.persistence.criteria.*;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> product = cq.from(Product.class);

cq.multiselect(
    product.get("id").alias("productId"),
    product.get("name").alias("productName"),
    product.get("price").alias("price")
);

cq.where(cb.isTrue(product.get("active")));
cq.orderBy(
    cb.asc(product.get("name")),
    cb.asc(product.get("id"))
);

List<Tuple> tuples = em.createQuery(cq).getResultList();
```

Reading results:

```java
for (Tuple tuple : tuples) {
    Long id = tuple.get("productId", Long.class);
    String name = tuple.get("productName", String.class);
    BigDecimal price = tuple.get("price", BigDecimal.class);
}
```

With the Criteria API, aliases live on `Selection` objects and can be reused during mapping. If a `multiselect` has duplicate aliases, the query may be rejected as ambiguous; give each element a unique name.

### 10.1. Building a Tuple for JOIN

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<Product> p = cq.from(Product.class);

Join<Product, Category> c =
        p.join("category", JoinType.LEFT);

cq.multiselect(
    p.get("id").alias("productId"),
    p.get("name").alias("productName"),
    c.get("name").alias("categoryName")
);

List<Tuple> tuples = em.createQuery(cq).getResultList();
```

`JoinType.LEFT` retains `Product` rows without a `Category`. `categoryName` may then be null.

### 10.2. Criteria Constructor Queries Are Also Supported

If you want DTOs directly from the Criteria API, use `cb.construct`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<ProductRow> cq =
        cb.createQuery(ProductRow.class);
Root<Product> p = cq.from(Product.class);

cq.select(cb.construct(
    ProductRow.class,
    p.get("id"),
    p.get("sku"),
    p.get("name"),
    p.get("price")
));

List<ProductRow> rows = em.createQuery(cq).getResultList();
```

As with HQL `select new`, the order and types of constructor arguments must match the DTO. When a query has many optional predicates, Criteria helps construct both `WHERE` and `SELECT` without concatenating HQL string fragments.

## 11. Converting Tuple to DTO Manually

When a query's shape is fixed, you can map `Tuple` to DTO:

```java
public record ProductRow(
        Long id,
        String sku,
        String name,
        BigDecimal price
) {}
```

```java
List<Tuple> tuples = em.createQuery(
        """
        select p.id as id,
               p.sku as sku,
               p.name as name,
               p.price as price
        from Product p
        order by p.id
        """,
        Tuple.class
    )
    .getResultList();

List<ProductRow> rows = tuples.stream()
        .map(tuple -> new ProductRow(
            tuple.get("id", Long.class),
            tuple.get("sku", String.class),
            tuple.get("name", String.class),
            tuple.get("price", BigDecimal.class)
        ))
        .toList();
```

The strength of this approach is that every mapping rule is explicit, making fallbacks and null handling easy to write. The downside is an extra mapping step and alias strings that can be mistyped if repeated across multiple places.

### 11.1. Put Aliases in Constants When Reused Frequently

```java
private static final String ALIAS_PRODUCT_ID = "productId";
private static final String ALIAS_NAME = "name";
```

You do not have to turn every alias into a constant, but when multiple queries and mappers share a contract, avoid arbitrary string copy-pasting.

### 11.2. Mapping to a Map Only If Dynamic Shape Is Truly Needed

```java
Map<String, Object> values = new LinkedHashMap<>();

for (TupleElement<?> element : tuple.getElements()) {
    String alias = element.getAlias();
    if (alias == null || alias.isBlank()) {
        throw new IllegalStateException(
            "Projection requires explicit aliases"
        );
    }
    values.put(alias, tuple.get(element));
}
```

`Map<String, Object>` is useful for dynamic reports or frameworks, but it does not replace strongly typed DTOs for stable business APIs. Clients of a map must handle casts, nulls, and schema expectations themselves.

### 11.3. Avoid "Blind" Reflection Mapping

Guessing setters from aliases, ignoring type errors, or using uncontrolled reflection mapping can hide schema errors. If you decide to use a generic mapper, define alias conventions, null handling, coercion, exceptions, and contract tests. For critical endpoints, explicit DTO constructors are usually easier to control.



## 12. Hibernate-Specific Result Transformation

Hibernate provides row-level transformation when executing a query, useful when you want to avoid writing `stream().map(...)` everywhere. In Hibernate 6, a typical API is `TupleTransformer` via `setTupleTransformer` on a Hibernate query.

### 12.1. Converting Object[]/Aliases into a DTO

```java
import org.hibernate.query.Query;
import java.util.HashMap;
import java.util.Map;

Query<ProductRow> query = session.createQuery(
        """
        select
            p.id as id,
            p.sku as sku,
            p.name as name,
            p.price as price
        from Product p
        order by p.id
        """,
        ProductRow.class
    );

query.setTupleTransformer((tuple, aliases) -> {
    Map<String, Integer> positions = new HashMap<>();

    for (int i = 0; i < aliases.length; i++) {
        positions.put(aliases[i], i);
    }

    return new ProductRow(
        (Long) tuple[positions.get("id")],
        (String) tuple[positions.get("sku")],
        (String) tuple[positions.get("name")],
        (BigDecimal) tuple[positions.get("price")]
    );
});

List<ProductRow> rows = query.getResultList();
```

This illustrates the row-transformer idea; it is **not a portable JPQL API**. In real applications, the Hibernate query must be created with a result type compatible with what the transformer returns; if your API/version enforces strict type inference, you can create a `Query<?>` and attach a transformer with the generic result type matching your version's signature. Do not assume this snippet runs unchanged across every Hibernate 6 release if method signatures differ.

The alias array reflects the query's selections. Do not assume all aliases are non-null or unique unless you declare `as` explicitly.

### 12.2. Distinguishing Row Transformation and List Transformation

- **TupleTransformer**: transforms **each row** from values + aliases into the desired result.
- **ResultListTransformer**: can process the **entire list** after fetching rows, such as organizing a special result shape.

A list transformer is not a default fix for broken pagination caused by collection joins. Pagination must be designed at the query/database level before grouping results; otherwise, pages can have wrong sizes or drop parents.

### 12.3. When Should Transformers Be Used?

Reasonable when:

- A repository layer uses Hibernate APIs directly.
- The `SELECT` shape is flexible while still producing typed DTOs.
- Legacy query results must be transformed without rewriting many HQL queries at once.

Do not use a transformer solely to avoid writing `select new` for a simple DTO. It increases coupling to Hibernate and adds code to manage indexes, types, and aliases.

## 13. HQL-Specific Dynamic Instantiation

Beyond standard JPQL constructor expressions, some Hibernate versions support dynamic result structures like `new list(...)` or `new map(...)` in HQL. Example of Hibernate-specific syntax:

```hql
select new map(
    p.id as id,
    p.name as name,
    p.price as price
)
from Product p
```

This result form is an HQL extension, **not portable JPQL**. Map value types are typically `Object`, so the application must cast or convert them into a DTO.

For stable APIs, prefer DTO records or classes with constructors. Only use dynamic `map`/`list` instantiation for specific reasons after verifying the syntax against your project's Hibernate version.

## 14. Constructor Projection vs. Tuple: How to Choose?

| Criterion | Constructor DTO | Tuple |
|---|---|---|
| Result type | Concrete DTO/record | `Tuple` containing multiple elements |
| Field access | Getter/record accessor | Alias, index, or `TupleElement` |
| Mapping | Inside query via `select new` | In application or framework |
| Type checking | Must find matching constructor | Cast/type-check on `get(...)` |
| Reordering SELECT | Can break constructor | Explicit aliases reduce order coupling |
| Renaming alias | Little effect if constructor-only | Affects `get("alias")` code |
| Portability | Standard JPQL constructor expression | Standard Criteria `Tuple`; HQL `Tuple` via Hibernate |
| Fixed API shape | Very well suited | May be unnecessarily flexible |
| Dynamic report shape | Less flexible | Better suited |
| Nested collection DTO | Does not build nested lists automatically | Also does not build nested lists automatically |
| Persistence context interaction | DTO is not managed | Tuple is not managed; elements may hold entities |
| Code cost | Constructor + HQL | Aliases + mapping/getters/casts |

**Recommendation by use case:** for listing screens with fixed contracts, use constructor DTOs/records. For dynamic reports, flexible column selection, or frameworks needing per-selection metadata, use `Tuple`. If you need to update domain entities, load managed entities rather than DTOs.

## 15. Paginating DTO Results

HQL/JPQL does not require database-specific `LIMIT` syntax for pagination; it typically uses the query API:

```java
int pageIndex = 2; // Third page, 0-based index.
int pageSize = 20;

List<ProductRow> rows = em.createQuery(
        """
        select new com.example.catalog.ProductRow(
            p.id, p.sku, p.name, p.price
        )
        from Product p
        where p.active = true
        order by p.name, p.id
        """,
        ProductRow.class
    )
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

- `setFirstResult(offset)` takes a **0-based** offset.
- `setMaxResults(pageSize)` limits the number of returned rows.
- A stable `ORDER BY` is required for consistent pagination.
- Add a unique tie-breaker such as `p.id` when multiple products can share the same name.

With only `order by p.name`, rows with identical names can appear in non-deterministic order across runs, causing duplicates or skipped records between pages.

### 15.1. Building a Page Object with a Count

DTO:

```java
public record PageResult<T>(
        List<T> items,
        long totalElements,
        int pageIndex,
        int pageSize
) {}
```

Independent count query:

```java
Long total = em.createQuery(
        """
        select count(p.id)
        from Product p
        where p.active = :active
        """,
        Long.class
    )
    .setParameter("active", true)
    .getSingleResult();
```

The data query must share the same filtering logic:

```java
List<ProductRow> rows = em.createQuery(
        """
        select new com.example.catalog.ProductRow(
            p.id, p.sku, p.name, p.price
        )
        from Product p
        where p.active = :active
        order by p.name, p.id
        """,
        ProductRow.class
    )
    .setParameter("active", true)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();

PageResult<ProductRow> result =
        new PageResult<>(rows, total, pageIndex, pageSize);
```

The count query does not need `ORDER BY` or constructor projection. When the data query includes `JOIN`/`GROUP BY`/`DISTINCT`, do not mechanically replace `SELECT` with `count(p.id)` without verifying the logical row count.

### 15.2. Paginating DTOs with a To-One JOIN

Example:

```hql
select new com.example.catalog.ProductCatalogRow(
    p.id, p.sku, p.name, c.name, p.price
)
from Product p
left join p.category c
order by p.name, p.id
```

A `Product` normally matches at most one `Category`, so a to-one `LEFT JOIN` does not multiply `Product` rows. Direct pagination on these DTO rows is usually straightforward.

### 15.3. Paginating a To-Many JOIN

Example:

```hql
select new com.example.reporting.DepartmentEmployeeRow(
    d.id, d.name, e.id, e.fullName
)
from Department d
join d.employees e
order by d.id, e.id
```

A `Department` has multiple `Employee` records, so pagination here operates over **Department–Employee pairs**, not the number of `Department` entities. If the UI wants "20 Departments per page, each with its Employees", you cannot assume `setMaxResults(20)` yields 20 Departments.

You can paginate parent IDs first and then load children for that ID set:

```java
List<Long> departmentIds = em.createQuery(
        """
        select d.id
        from Department d
        order by d.name, d.id
        """,
        Long.class
    )
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

Then run a second query for the relevant `Department` and `Employee` rows (skipping the `IN` query if the ID list is empty). Group rows by department ID in Java. `IN :ids` does not guarantee preserving the input order, so restore the order from the ID list or specify an explicit `ORDER BY`.

In particular, never combine collection `JOIN FETCH` with pagination arbitrarily; Hibernate may fall back to in-memory pagination, warn, or fail depending on configuration.

### 15.4. Paginating Aggregate/Grouped DTOs

With `DepartmentSummary`:

```hql
select new com.example.reporting.DepartmentSummary(
    d.id, d.name, count(e.id)
)
from Department d
left join d.employees e
group by d.id, d.name
order by d.name, d.id
```

If each `Department` produces exactly one group, pagination can apply to those groups. However, the count query should count **the number of matching Departments**, not the total number of Employees:

```hql
select count(d.id)
from Department d
```

If there is a `HAVING` clause, aggregate-dependent filters, or multiple `JOIN`s multiplying rows, the group count must mirror the data query's logic. That may require a distinct count, subquery, or report redesign. The simple count above only works when each `Department` forms one group under the same filter.

### 15.5. Limitations of Offset Pagination

When the offset is large, the database may still have to skip many rows; when data changes between page fetches, duplicate or missing rows can occur despite a stable `ORDER BY`. For large data streams, consider **keyset/seek pagination** using the sort-key tuple, such as `(name, id)`, and continuing from the last row.

Conceptual example:

```hql
from Product p
where p.name > :lastName
   or (p.name = :lastName and p.id > :lastId)
order by p.name, p.id
```

When using DTOs, you can select the cursor key fields so the client/server knows the continuation marker. The cursor must align with `ORDER BY` and null/collation policies.

## 16. Native SQL Differs from HQL Projections

The following is **native SQL**, not HQL:

```java
List<Object[]> rows = em.createNativeQuery(
        """
        select p.id, p.sku, p.name, p.price
        from products p
        """
    )
    .getResultList();
```

In native SQL, `select new com.example.Dto(...)` is not valid SQL syntax. To map native SQL into a constructor, Jakarta Persistence provides `@SqlResultSetMapping` with `@ConstructorResult` and `@ColumnResult`, or Hibernate-specific result-mapping APIs.

Brief example:

```java
@SqlResultSetMapping(
    name = "ProductRowMapping",
    classes = @ConstructorResult(
        targetClass = ProductRow.class,
        columns = {
            @ColumnResult(name = "id", type = Long.class),
            @ColumnResult(name = "sku", type = String.class),
            @ColumnResult(name = "name", type = String.class),
            @ColumnResult(name = "price", type = BigDecimal.class)
        }
    )
)
@Entity
class Product {
    // ...
}
```

With this mapping, the native SQL must return matching column aliases and types. `@SqlResultSetMapping` is metadata that can be placed on a managed entity; it does not turn `ProductRow` into an entity.

If HQL/JPQL and entity properties already express the required data, a direct constructor projection is usually simpler than configuring native result mappings.



## 17. Special Issues When Mapping Projections

### 17.1. Numeric Type Conversion

Do not assume every number from the database is an `Integer`. Expressions like `count`, `sum`, arithmetic operations, and native SQL follow different type rules. For JPQL `count`, using `Long` in the DTO is the clear choice. For `BigDecimal price`, keep `BigDecimal` instead of converting monetary values to `double`.

```java
public record DepartmentSummary(
        Long id,
        String name,
        Long employeeCount
) {}
```

When reading a `Tuple`, use `get("employeeCount", Long.class)` if the query contains a matching `count(...)` expression.

### 17.2. Nulls from LEFT JOIN and Aggregates

```hql
select p.id as id, c.name as categoryName
from Product p
left join p.category c
```

`categoryName` can be null. Never declare primitive constructor parameters for nullable values. For `sum` over an empty input set, the result can be null; use `coalesce` if the business expects 0.

### 17.3. Duplicate Rows and DISTINCT

`SELECT DISTINCT` only deduplicates identical selected values. It does not guarantee one row per parent entity if the query also selects child fields.

```hql
select distinct d.id, d.name, e.fullName
from Department d
join d.employees e
```

Different employees still produce separate rows despite sharing `d.id`. If you want a parent summary, use aggregation/grouping rather than assuming `DISTINCT` merges children into a list.

### 17.4. DTOs Holding Entity References Can Still Lazy-Load

It is possible to write a constructor accepting an entity parameter:

```hql
select new com.example.catalog.ProductWithCategory(
    p.id, p.category
)
from Product p
```

However, `Category` is an entity reference; the DTO may hold a managed entity or proxy depending on the fetch plan. Accessing its properties or associations after the `Session` closes can still cause lazy-loading issues. If you want a pure DTO, select the scalar `p.category.name` or the specific fields needed.

### 17.5. Pitfall of Initializing Collections in a Mapper

Do not do this if you only need a count:

```java
List<Department> departments =
        em.createQuery("select d from Department d", Department.class)
          .getResultList();

List<DepartmentSummary> summaries = departments.stream()
    .map(d -> new DepartmentSummary(
        d.getId(), d.getName(), (long) d.getEmployees().size()
    ))
    .toList();
```

Each call to `getEmployees().size()` can initialize a lazy collection and trigger N+1 queries. Writing an aggregate `count(e.id)` query with a DTO constructor at the database level is far better.

### 17.6. Mismatched Constructor Errors

Common symptoms:

- Hibernate cannot find the DTO class due to a wrong package name.
- The constructor is not `public` or lacks accessible visibility per the provider.
- Parameter count or types do not match.
- A DTO record's component order changed without updating the query.
- Two `String` parameters were swapped, silently assigning wrong values without throwing an error.

Keep queries and DTO contracts in the appropriate cohesive module and maintain integration tests running HQL against a real schema to catch mismatches.

### 17.7. Inconsistent Tuple Aliases and Indexes

Tuple aliases are names from `SELECT`/Criteria `Selection`, whereas indexes are zero-based positions. Reading a missing alias throws an exception; reading the right index with wrong logic can put data into the wrong field.

Choose intentional aliases such as `productId`, `productName`, `categoryName`, and avoid ambiguous aliases like `id` when joining multiple entities.

### 17.8. Projections Do Not Guarantee Point-in-Time Consistency

If the data query and count query run separately across two transactions or on mutating data, `totalElements` may not match `items` exactly. Appropriate transactions and isolation may be needed depending on page consistency requirements. Immutable DTOs do not automatically resolve this race condition.

### 17.9. Projections Do Not Enforce Authorization Automatically

A query may select only a few columns yet still return records belonging to another tenant or user if authorization predicates are missing from `WHERE`. Always include tenant/ownership constraints in queries, use parameter binding, and test cross-tenant access.

## 18. Choosing an Approach by Scenario

| Use case | Option to consider | Reason |
|---|---|---|
| Editing a product | Managed `Product` entity | Dirty checking, lifecycle, and domain logic |
| Product list page with fixed fields | `select new ProductRow(...)` | Clear contract, minimal fields |
| Service needing only a list of names | Scalar `List<String>` | Simplest option |
| Employee count report by Department | Constructor aggregate DTO | One row/group, no collection hydration |
| Dynamic query with varying columns | `Tuple`/`Map` with aliases | Easy metadata inspection and flexible mapping |
| Criteria search selecting multiple fields | `CriteriaQuery<Tuple>` | Portable `Tuple` with `Selection` aliases |
| Criteria search returning a fixed DTO | `cb.construct(...)` | Typed constructor projection |
| Legacy HQL needing custom row conversion | Hibernate `TupleTransformer` | Converts values/aliases at the result layer |
| Native SQL returning DTOs | `@SqlResultSetMapping` or custom mapper | `select new` is not valid native SQL |
| Paged parent + nested child response | Page parents first, query children second | Avoids row multiplication/broken pagination |
| Secure REST API with stable payload | Immutable DTO | Avoids exposing entity graphs/proxies |

Do not force `Tuple` or constructor DTOs everywhere. The simplest choice is the one matching the result shape and lifecycle of the use case.

## 19. Complete Repository Example: DTO + Pagination + Count

The example below illustrates paginating a `Product` list by active flag. The DTO represents one row per `Product`.

```java
package com.example.catalog;

import jakarta.persistence.EntityManager;
import java.util.List;

public final class ProductReadRepository {
    private final EntityManager em;

    public ProductReadRepository(EntityManager em) {
        this.em = em;
    }

    public PageResult<ProductRow> findPage(
            boolean active,
            int pageIndex,
            int pageSize
    ) {
        if (pageIndex < 0 || pageSize <= 0 || pageSize > 200) {
            throw new IllegalArgumentException("Invalid page arguments");
        }

        long offset = (long) pageIndex * pageSize;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Offset too large");
        }

        Long total = em.createQuery(
                """
                select count(p.id)
                from Product p
                where p.active = :active
                """,
                Long.class
            )
            .setParameter("active", active)
            .getSingleResult();

        List<ProductRow> rows = em.createQuery(
                """
                select new com.example.catalog.ProductRow(
                    p.id, p.sku, p.name, p.price
                )
                from Product p
                where p.active = :active
                order by p.name, p.id
                """,
                ProductRow.class
            )
            .setParameter("active", active)
            .setFirstResult((int) offset)
            .setMaxResults(pageSize)
            .getResultList();

        return new PageResult<>(rows, total, pageIndex, pageSize);
    }
}
```

DTO records:

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductRow(
        Long id,
        String sku,
        String name,
        BigDecimal price
) {}

public record PageResult<T>(
        List<T> items,
        long totalElements,
        int pageIndex,
        int pageSize
) {}
```

`ProductReadRepository` is an illustrative class to clarify the queries. In Spring/Jakarta EE, the `EntityManager` is typically injected and transactions are managed by the container/framework. In Java SE applications, you must manage the `EntityManager` lifecycle explicitly.

**Note:** page size and offset validation must be present in real APIs. Computing `pageIndex * pageSize` as a `long` before casting prevents overflow; systems with very large offsets should consider keyset pagination or rejecting requests per contract.

## 20. Debugging HQL/Tuple Results

When a projection returns unexpected data:

1. Check **HQL `SELECT`**: expression order, aliases, `JOIN`, and `GROUP BY`.
2. Check **DTO constructor signature**: parameter count, types, and order.
3. Check **Tuple metadata**: `getElements()`, aliases, and Java types.
4. Check **nullability**: nullable columns, `LEFT JOIN`s, or null aggregates.
5. Check **row count**: whether collection joins are multiplying rows.
6. Check **`ORDER BY` and pagination**: whether a unique tie-breaker is present.
7. Check **count query**: whether it counts the same logical rows as the data query.
8. Check **generated SQL/bind values** in dev environments and avoid logging sensitive data.

You can inspect metadata in tests:

```java
Tuple first = tuples.get(0);

for (TupleElement<?> element : first.getElements()) {
    System.out.println(
        element.getAlias() + " -> " + element.getJavaType()
    );
}
```

Do not arbitrarily log entity/association objects to debug projections, because `toString()` may touch lazy fields and trigger unintended queries.

## 21. Common Misconceptions

| Misconception | Reality |
|---|---|
| DTOs returned from HQL are managed entities | DTOs are plain objects with no automatic dirty checking |
| `select new` requires `@Entity` on the DTO | No; it only requires a matching constructor |
| Aliases automatically map to constructor DTO setters | Constructor expressions map by argument position |
| `Tuple.get(1)` is the first column | Tuple indexes start at 0 |
| Positional parameter `?1` is index 0 | Positional query parameters start at 1 |
| `Tuple.get("name")` always works without declaring an alias | Never assume this; declare explicit aliases |
| `Object[]` and `Tuple` offer identical safety | `Tuple` supports alias/type access, though proper mapping is still needed |
| `DISTINCT` turns multiple child rows into a nested DTO | `DISTINCT` only deduplicates identical selected rows |
| DTO `JOIN` always yields one row per parent | To-many `JOIN`s can multiply rows |
| Combining constructor DTO with `join fetch` is always good | Fetch joins belong to entity owners; DTOs only need regular `JOIN`s |
| DTO projections automatically solve N+1 | Only if the query/mapper does not touch lazy associations |
| Count queries can always copy the data query and replace `SELECT` | `JOIN`/`GROUP BY`/`DISTINCT` can make the count wrong |
| `TupleTransformer` is portable JPQL | It is a Hibernate-specific API |
| Native SQL supports `select new package.Dto` | `select new` is HQL/JPQL, not SQL |
| Pagination does not need `ORDER BY` | Without stable ordering, rows easily duplicate or vanish across pages |

## 22. Practice Exercises

**Exercise 1 — Entity vs. DTO.** Run `select p` and `select new ProductRow(...)` on the same dataset. Compare fields, SQL, and whether the DTO is managed.

**Exercise 2 — Record Constructor.** Create a `ProductRow` record, write a constructor expression, then intentionally swap two `String` fields to observe the risk of silently swapped values.

**Exercise 3 — LEFT JOIN.** Create a `Product` without a `Category`, select `categoryName` via `LEFT JOIN`, and handle `null` in the DTO.

**Exercise 4 — Scalar and Object[].** Write `select p.name` and then `select p.id, p.name`. Compare type safety against a constructor DTO.

**Exercise 5 — Tuple Aliases.** Write an HQL `Tuple` query with `as productId`, `as productName`. Read by alias, then test a wrong alias.

**Exercise 6 — Tuple Index.** Read the same row using `get(0)` and `get(1)`. Reorder `SELECT` and explain how it differs from aliases.

**Exercise 7 — Criteria Tuple.** Write `createTupleQuery()` and `multiselect` with explicit aliases. Inspect metadata via `getElements()`.

**Exercise 8 — Criteria Constructor.** Write `cb.construct(ProductRow.class, ...)` and compare it with HQL `select new`.

**Exercise 9 — Aggregate DTO.** Count `Employee` records per `Department` with `LEFT JOIN`, `GROUP BY`, and `count(e.id)`. Verify an empty department returns count 0.

**Exercise 10 — Row Multiplication.** Join `Department` with both `Employee` and `Project`; observe inflated counts and try `count(distinct ...)` or splitting queries.

**Exercise 11 — Pagination.** Write a paginated `ProductRow` data query ordered by `name, id` plus a count query. Fetch multiple pages and verify total row counts.

**Exercise 12 — Parent Pagination.** Try paginating `Department–Employee` rows, then switch to paginating `Department` IDs first. Explain the difference in what constitutes "one page".

**Exercise 13 — Native SQL.** Write a native query returning scalars and try `@SqlResultSetMapping`; contrast it with HQL constructor expressions.

**Exercise 14 — Lazy Association Inside DTO.** Build a DTO holding a `Category` entity reference, close the `Session`, and access a lazy field; compare with a DTO holding only `categoryName`.

## 23. Self-Check Questions

**1. How does a DTO projection differ from an entity result?**

A DTO is a plain data object and is not managed for dirty checking like a managed entity.

**2. What is the JPQL constructor expression syntax?**

`select new com.example.Dto(x, y, ...) from Entity e`, with arguments matching the constructor.

**3. Can Java records be used as DTOs?**

Yes. A record's canonical constructor works with constructor expressions when types and order match.

**4. Do aliases determine constructor parameters?**

No. Constructor mapping is based on expression position.

**5. How does `Tuple` differ from `Object[]`?**

`Tuple` allows access by alias, position, and `TupleElement` metadata; `Object[]` relies primarily on indexes and casts.

**6. What index does `Tuple` start at?**

At 0; positional query parameters `?1` start at 1.

**7. When should `CriteriaQuery<Tuple>` be used?**

When building Criteria queries returning multiple expressions and wanting to read them portably via `Tuple`.

**8. Is `JOIN FETCH` needed in a constructor DTO that only selects scalars from an association?**

No. A regular `JOIN` suffices to select related fields; fetch joins are for owning entities.

**9. Why is a count query needed for a page object?**

The data query returns only one page; the count query provides the total logical results for pagination display.

**10. Why can one `Department` produce multiple DTO rows?**

Because joining the `Employee` collection produces one row per Department–Employee pair when child fields are selected.

**11. What type does `count(e.id)` usually return?**

`Long`. Define the DTO field to match the aggregate type.

**12. When should you use `Tuple` instead of a constructor DTO?**

When the result shape varies dynamically, or you need aliases/metadata or a custom mapper; constructor DTOs are usually better for fixed result contracts.

## 24. Key Takeaways

- **Entity results** are used when managed objects are needed; **DTO projections** are used for read/response data with clear contracts; **`Tuple`** is useful for multi-expression results and flexible mapping.
- `select new package.Dto(...)` is the standard JPQL constructor expression; Java records/classes require constructors matching argument order and types.
- DTOs are not automatically managed/persisted; mutating a DTO does not cause Hibernate to `UPDATE` an entity.
- `Tuple` supports `get("alias", Type.class)`, `get(index)`, and `getElements()`. Tuple indexes are **0-based**.
- Declare explicit aliases when using `Tuple`; never rely on auto-generated aliases.
- Constructor projections with `JOIN` typically need only `join`/`left join`, not entity fetch joins.
- Aggregates/`GROUP BY` can return one DTO row per group; `count` usually returns `Long`, and other aggregates can be null.
- To-many `JOIN`s can multiply rows; `DISTINCT` does not construct nested DTO lists.
- Pagination requires a stable `ORDER BY`, validated offsets/page sizes, and a count query with matching logical-row semantics.
- Hibernate `TupleTransformer` is a convenient extension but increases coupling; native SQL mapping differs from HQL `select new`.
- Choose the result shape based on the use case, and always check nulls, types, aliases, cardinality, and access permissions.

### References

- [Hibernate ORM 6.6 — HQL Query Language (projection and dynamic instantiation)](https://docs.jboss.org/hibernate/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html)
- [Hibernate ORM 6.6 User Guide — Querying](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#hql)
- [Hibernate ORM 6.6 JavaDoc — TupleTransformer](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/query/TupleTransformer.html)
- [Jakarta Persistence 3.1 Specification — Constructor expressions, Tuple, and Criteria](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence 3.1 API — Tuple](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Tuple.html)
