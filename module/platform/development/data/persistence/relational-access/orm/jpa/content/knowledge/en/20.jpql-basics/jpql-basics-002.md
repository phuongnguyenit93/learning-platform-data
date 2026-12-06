# Creating Query and TypedQuery via EntityManager in Basic JPQL

In Jakarta Persistence (JPA), when you need to search, filter, sort, or aggregate data, you typically write **JPQL** (*Jakarta Persistence Query Language*) and create a query object via `EntityManager`. Two key APIs are `Query` and `TypedQuery<T>`. They help separate the **query string**, **parameters**, **execution mechanism**, and **Java result type**, instead of manually processing every row of a `ResultSet` as in plain JDBC.

Example of finding active products priced at or above a minimum threshold:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.status = :status AND p.price >= :minPrice " +
    "ORDER BY p.price ASC, p.id ASC",
    Product.class
);

query.setParameter("status", ProductStatus.ACTIVE);
query.setParameter("minPrice", new BigDecimal("100000.00"));

List<Product> products = query.getResultList();
~~~

Here, `Product` is a **Java entity**, while `p.status` and `p.price` are **JPA-mapped attributes**. JPQL does not write raw table names like `products` or column names like `price_amount` as SQL does. The JPA provider translates the object query into SQL matching the mapping and database dialect.

This lesson focuses on **how to create Query and TypedQuery via EntityManager**, from basic operations to safe parameterization, return types, single/multiple result queries, pagination, query configuration, error handling, lifecycle, and common points of confusion with native SQL.

## 1. Distinguishing JPQL, EntityManager, Query, and TypedQuery

Overview diagram:

~~~text
Java Application
     |
     | JPQL: SELECT p FROM Product p WHERE p.price >= :minPrice
     v
EntityManager
     |
     +-- createQuery(jpql) --------------------> Query
     |
     +-- createQuery(jpql, Product.class) ----> TypedQuery<Product>
     |
     v
Query object:
     - Bind parameters
     - Limit result count
     - Set flush mode, lock mode, hints
     - Call getResultList()/getSingleResult()/executeUpdate()
     |
     v
JPA Provider
     |
     | SQL matching mapping and database dialect
     v
Database
     |
     v
Entities, scalars, DTOs, or updated row count
~~~

| Component | Role |
| --- | --- |
| `EntityManager` | Entry point managing the persistence context and creating queries |
| **JPQL string** | Expresses a query based on Java entities and attributes |
| `Query` | Query interface without a specific generic result type declaration |
| `TypedQuery<T>` | Query interface with an explicit result type `T` |
| `setParameter()` | Binds values to JPQL parameters |
| `getResultList()` | Executes a SELECT query and receives a list |
| `getSingleResult()` | Executes a SELECT expecting exactly one result |
| `executeUpdate()` | Executes bulk JPQL UPDATE/DELETE |

**Key point:** `EntityManager.createQuery(...)` creates a query object; creating that object **does not mean the SQL SELECT has already been sent**. Typically, the query is executed at `getResultList()`, `getSingleResult()`, or `executeUpdate()`. The provider may parse/validate JPQL earlier, but you should not treat Query creation time as the time the database was queried.

## 2. Sample Data: Product and Category

For consistent examples, suppose a retail application has two entities:

~~~text
Category (1) -------------------- (N) Product
    id                                 id
    code                               sku
    name                               name
                                       price
                                       status
                                       stockQuantity
                                       createdAt
                                       category_id (FK)
                                       version
~~~

A product belongs to one category. A category can contain multiple products.

### 2.1. Status Enum

~~~java
package com.example.catalog;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    INACTIVE
}
~~~

### 2.2. Category

~~~java
package com.example.catalog;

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

    @Column(name = "code", nullable = false, unique = true)
    private String code;

    @Column(name = "name", nullable = false)
    private String name;

    protected Category() {
    }

    public Category(String code, String name) {
        this.code = code;
        this.name = name;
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

### 2.3. Product

~~~java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private ProductStatus status;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    protected Product() {
    }

    public Product(
            String sku,
            String name,
            BigDecimal price,
            ProductStatus status,
            int stockQuantity,
            Instant createdAt,
            Category category) {
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.status = status;
        this.stockQuantity = stockQuantity;
        this.createdAt = createdAt;
        this.category = category;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public ProductStatus getStatus() {
        return status;
    }

    public Category getCategory() {
        return category;
    }

    public void changePrice(BigDecimal price) {
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("Giá không hợp lệ");
        }
        this.price = price;
    }
}
~~~

Fields are mapped by JPA using **field access** because `@Id` is on the field. We will use the Java names `stockQuantity` and `createdAt` in JPQL, even though the SQL column names are `stock_quantity` and `created_at`.

### 2.4. Corresponding SQL Schema

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    code VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    category_id BIGINT NOT NULL,
    CONSTRAINT fk_product_category
        FOREIGN KEY (category_id) REFERENCES categories(id)
);
~~~

Exact column names and SQL types may differ by DBMS and provider. The DDL is shown so learners can visualize the mapping; JPQL examples still use the **entity name** and **persistent attribute names**, not raw SQL table names.

## 3. Creating a Query with `EntityManager.createQuery(String)`

This is the untyped result form:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;
import java.util.List;

String jpql =
        "SELECT p FROM Product p " +
        "WHERE p.status = :status";

Query query = em.createQuery(jpql);
query.setParameter("status", ProductStatus.ACTIVE);

List<?> results = query.getResultList();
~~~

`Query` is a general interface. It can be used for JPQL SELECT or bulk UPDATE/DELETE, as well as several other query types created by `EntityManager`.

**Limitation:** at the Java generic level, `Query.getResultList()` does not let the compiler know for certain that each element is a `Product`. If you write:

~~~java
List<Product> products = (List<Product>) query.getResultList();
~~~

casting like that can trigger unchecked cast warnings and risk errors when the SELECT query does not actually return `Product`. Prefer `TypedQuery<Product>` for SELECT queries with a known result type.

### When Is `Query` Still Useful?

- Writing **bulk UPDATE/DELETE** via `executeUpdate()`.
- Interacting with legacy APIs that only return the `Query` interface.
- Working with native SQL via `createNativeQuery(...)`.
- Dynamic result scenarios or projections where the caller handles types explicitly.

You do not use `Query` because it is "more powerful"; it is simply an API with **less type information** than `TypedQuery`.

## 4. Creating a TypedQuery with `createQuery(String, Class<T>)`

This is the preferred approach when a SELECT returns a known result type:

~~~java
import jakarta.persistence.TypedQuery;
import java.util.List;

TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.status = :status",
    Product.class
);

query.setParameter("status", ProductStatus.ACTIVE);
List<Product> products = query.getResultList();
~~~

The second parameter `Product.class` declares the **expected result type**, and the compiler knows `getResultList()` returns `List<Product>`.

### API Signature Difference

~~~java
Query createQuery(String qlString);

<T> TypedQuery<T> createQuery(
        String qlString,
        Class<T> resultClass);
~~~

If the JPQL actually selects a scalar or multiple expressions incompatible with `resultClass`, query creation or execution may throw an error. **`TypedQuery` does not magically convert any SELECT into `Product`**: the JPQL result must still match the declared Java type.

### Comparison

| Criterion | `Query` | `TypedQuery<Product>` |
| --- | --- | --- |
| Creation | `em.createQuery(jpql)` | `em.createQuery(jpql, Product.class)` |
| Compile-time type info | Untyped | Specific (`Product`) |
| SELECT single `Product` entity | Usable | Preferred |
| SELECT `COUNT` | Requires type checking | `TypedQuery<Long>` is appropriate |
| SELECT DTO | Usable, loses generic info | `TypedQuery<ProductSummary>` |
| JPQL UPDATE/DELETE | `executeUpdate()` | Typically uses `Query` |
| Filtering, pagination, parameter binding | Yes | Yes |

## 5. Structure of a JPQL SELECT Query

Example:

~~~java
String jpql =
        "SELECT p " +
        "FROM Product p " +
        "WHERE p.price >= :minPrice " +
        "ORDER BY p.price ASC, p.id ASC";
~~~

Explanation:

| Component | Meaning |
| --- | --- |
| `SELECT p` | Selects the entity instance represented by alias `p` |
| `FROM Product p` | The `Product` entity set, declaring identification variable `p` |
| `WHERE p.price >= :minPrice` | Filters by the `price` attribute and parameter `minPrice` |
| `ORDER BY p.price ASC` | Sorts ascending by `price` |
| `p.id ASC` | Secondary sort by `id` for stable ordering |

JPQL is an **entity-oriented language**, not an arbitrary SQL string.

### 5.1. Using Entity Name Instead of Table Name

Correct:

~~~jpql
SELECT p FROM Product p
~~~

Incorrect if `products` is only an SQL table name and there is no such entity name:

~~~jpql
SELECT p FROM products p
~~~

`@Table(name = "products")` only determines the physical table. The default entity name is the unqualified class name, unless explicitly declared:

~~~java
@Entity(name = "CatalogProduct")
@Table(name = "products")
public class Product {
    // ...
}
~~~

In that case, JPQL must use:

~~~jpql
SELECT p FROM CatalogProduct p
~~~

Do not use the table name `products` or class name `Product` if the JPA entity has been renamed to `CatalogProduct`.

### 5.2. Using Java Attribute Names Instead of SQL Column Names

Correct:

~~~jpql
SELECT p FROM Product p WHERE p.stockQuantity > :minStock
~~~

Incorrect:

~~~jpql
SELECT p FROM Product p WHERE p.stock_quantity > :minStock
~~~

unless the entity genuinely has a persistent property named `stock_quantity` (which it does not in the example). The name `stock_quantity` in the DDL is mapped by `@Column(name = "stock_quantity")`; JPQL uses `stockQuantity`.

## 6. Named Parameters: `:name` and `setParameter(String, Object)`

**Named parameters** are usually the most readable:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.status = :status " +
    "AND p.price BETWEEN :low AND :high",
    Product.class
);

query.setParameter("status", ProductStatus.ACTIVE);
query.setParameter("low", new BigDecimal("100000.00"));
query.setParameter("high", new BigDecimal("500000.00"));

List<Product> products = query.getResultList();
~~~

Important rules:

- In JPQL, declare parameters with a colon `:`, e.g., `:low`.
- In `setParameter`, pass **the name without the colon**, e.g., `"low"`.
- Do not place a named parameter inside quotes as a literal: `':low'` is merely a text string in JPQL.
- Bind values for all required query parameters before execution.
- Java types must match the attribute types and JPQL expressions.

### Why Not Concatenate Values Directly into JPQL?

Avoid:

~~~java
String jpql =
        "SELECT p FROM Product p WHERE p.name = '" +
        userInput + "'";
~~~

This string concatenation easily causes quote syntax errors, increases the risk of **query injection**, makes queries harder to reuse, and complicates logs/diagnostics.

Use instead:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.name = :name",
    Product.class
);
query.setParameter("name", userInput);
~~~

The provider treats the parameter as a **value**, not as part of the query code. This is a critical practice for safe querying.

## 7. Positional Parameters: `?1`, `?2`

JPQL also supports positional parameters:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.price >= ?1 AND p.status = ?2",
    Product.class
);

query.setParameter(1, new BigDecimal("100000.00"));
query.setParameter(2, ProductStatus.ACTIVE);
~~~

Positions start at **1**, not 0.

| JPQL | Java |
| --- | --- |
| `?1` | `setParameter(1, value)` |
| `?2` | `setParameter(2, value)` |
| `:status` | `setParameter("status", value)` |

Choose one parameter style consistently within the same query. Named parameters are generally less error-prone when a long query has many conditions and later needs conditions added or removed.

### Do Not Confuse with JDBC's `?` Placeholder

JDBC `PreparedStatement` commonly uses unnumbered `?` placeholders in SQL strings. In portable JPQL, positional parameters are written as `?1`, `?2`. Syntax accepted by HQL or a provider's SQL dialect is not necessarily portable JPQL syntax.

## 8. Binding Parameters with the Right Types: Enum, BigDecimal, Instant

In the `Product` entity, `status` is `ProductStatus` and uses `@Enumerated(EnumType.STRING)`. You should pass the **Java enum**, not the status name as a string:

~~~java
TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p WHERE p.status = :status",
    Product.class
);
q.setParameter("status", ProductStatus.ACTIVE);
~~~

The provider uses the mapping to represent the enum in the DB.

### BigDecimal

~~~java
q.setParameter("minPrice", new BigDecimal("199000.00"));
~~~

Keep monetary types compatible with the `BigDecimal` field and SQL precision/scale. Do not arbitrarily use `double` for business logic requiring exact decimals.

### Instant

~~~java
TypedQuery<Product> recent = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE p.createdAt >= :since",
    Product.class
);
recent.setParameter(
    "since",
    Instant.parse("2027-01-01T00:00:00Z")
);
~~~

In modern Jakarta Persistence versions, `java.time` is supported for many date/time types; actual mapping must match the DBMS and version in use.

### Avoiding Time and Timezone Bugs

- Use `Instant` when data represents an absolute point in time.
- Use `LocalDate` for calendar dates without a timezone.
- Define timezone conversion rules at the API/database boundary.
- Do not compare timestamps by formatting them as strings unless truly necessary.

For legacy APIs using `java.util.Date` or `Calendar`, JPA has appropriate `setParameter(..., TemporalType)` overloads; determine the query's DATE/TIME/TIMESTAMP semantics explicitly rather than inferring them from variable names.

## 9. `IN` Conditions and Collection Parameters

To find a group of IDs:

~~~java
List<Long> ids = List.of(101L, 102L, 103L);

TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p WHERE p.id IN :ids",
    Product.class
);
q.setParameter("ids", ids);

List<Product> result = q.getResultList();
~~~

This is a SELECT query using a multi-valued parameter for the `IN` operator. The provider translates it into a binding strategy supported by the DBMS.

### An Empty List Is a Special Case to Handle Separately

Do not assume:

~~~java
q.setParameter("ids", List.of());
~~~

will produce valid SQL across all providers. Many dialects reject `IN ()`, and empty-set rewrite behavior can vary. A clear rule:

~~~java
public List<Product> findProductsByIds(
        EntityManager em,
        List<Long> ids) {
    if (ids == null || ids.isEmpty()) {
        return List.of();
    }

    return em.createQuery(
            "SELECT p FROM Product p WHERE p.id IN :ids",
            Product.class)
        .setParameter("ids", ids)
        .getResultList();
}
~~~

With very large lists, a single `IN` clause may hit parameter limits, excessive SQL length, or poor performance. You may need batching, temporary tables, table-valued parameters, or a different query approach depending on the DBMS.

## 10. `LIKE` Filtering and Wildcards

`LIKE` uses wildcard characters:

- `%`: matches a character sequence of any length.
- `_`: matches exactly one character.

Example:

~~~java
TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE LOWER(p.name) LIKE :pattern",
    Product.class
);

q.setParameter("pattern", "%java%");
~~~

### Distinguishing Parameter Safety from Wildcard Escaping

Parameterization prevents user input from being interpreted as JPQL code, but **does not automatically turn `%` and `_` into literal `LIKE` characters**. If a user enters "50%", the application may intend to search for an actual percent sign, not a wildcard.

A portable approach using JPQL `ESCAPE`:

~~~java
String escaped = userText
    .replace("!", "!!")
    .replace("%", "!%")
    .replace("_", "!_");

TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p " +
    "WHERE LOWER(p.name) LIKE :pattern ESCAPE '!'",
    Product.class
);

q.setParameter(
    "pattern",
    "%" + escaped.toLowerCase(Locale.ROOT) + "%"
);
~~~

The snippet uses `java.util.Locale`. Case sensitivity, collation, Unicode, and index usage depend on the database. `LOWER(p.name)` may prevent a standard B-tree index on `name` from being used optimally; for large text searches, consider functional indexes, collations, full-text search, or dedicated search engines.

## 11. Handling `NULL` in JPQL

For a nullable field, SQL/JPQL comparison syntax must distinguish null:

~~~jpql
SELECT p FROM Product p WHERE p.category IS NULL
~~~

This case only makes sense if the `category` mapping actually allows null; the sample entity declares `optional=false` and `nullable=false`.

Do not write:

~~~jpql
WHERE p.category = NULL
~~~

because comparing with `=` against NULL does not have ordinary equality semantics in SQL three-valued logic.

### Optional Filter Parameters

A common pattern:

~~~jpql
WHERE (:status IS NULL OR p.status = :status)
~~~

can be convenient, but is not always optimal for query plans, and some providers/DBMSs struggle with type inference when binding null. If a filter is truly optional, a cleaner approach is to **add the predicate only when the filter is present** (using the Criteria API or building JPQL from whitelisted fixed fragments) and then bind the non-null parameter.

**Do not concatenate raw condition strings supplied by the user into JPQL.** Only values are taken from input; field names, operators, and query structure must be controlled by the application.

## 12. Multi-Result Queries: `getResultList()`

This is the most common approach:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.status = :status " +
        "ORDER BY p.name ASC, p.id ASC",
        Product.class)
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

`getResultList()` returns a list. If no matching records exist, the result is an **empty list**, not a "not found" error.

~~~java
if (products.isEmpty()) {
    // No matching products.
}
~~~

### Do Not Cast a List to a Single Entity

Incorrect:

~~~java
Product product = (Product) query.getResultList();
~~~

`getResultList()` returns a collection, not a single `Product` instance. When you only need one result, choose the right API or intentionally limit the results.

### Entity Results Are Typically Managed

When a JPQL SELECT returns entity instances from an active persistence context, loaded entities are typically **managed** in that context. Modifying their persistent fields inside a transaction can trigger dirty checking.

Conversely, if a SELECT returns a scalar value or DTO projection, the results **do not automatically become managed entities**.

## 13. Single-Result Queries: `getSingleResult()`

For example, searching by an SKU guaranteed unique by the database:

~~~java
TypedQuery<Product> q = em.createQuery(
    "SELECT p FROM Product p WHERE p.sku = :sku",
    Product.class
);
q.setParameter("sku", sku);

Product product = q.getSingleResult();
~~~

This API has important cases:

| Situation | Outcome |
| --- | --- |
| Exactly one result | Returns that entity/value |
| No result | `NoResultException` |
| More than one result | `NonUniqueResultException` |

Example handling the non-existent case:

~~~java
import jakarta.persistence.NoResultException;
import java.util.Optional;

public Optional<Product> findBySku(
        EntityManager em, String sku) {
    try {
        Product p = em.createQuery(
                "SELECT p FROM Product p WHERE p.sku = :sku",
                Product.class)
            .setParameter("sku", sku)
            .getSingleResult();

        return Optional.of(p);
    } catch (NoResultException ex) {
        return Optional.empty();
    }
}
~~~

**Do not catch every `PersistenceException` and return empty:** doing so can swallow connection errors, malformed queries, timeouts, or database exceptions. Only handle "no result" when that is genuinely a normal business outcome.

### When to Use `setMaxResults(1)`?

If business logic only needs **the first record in order**, without requiring uniqueness:

~~~java
List<Product> cheapest = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.status = :status " +
        "ORDER BY p.price ASC, p.id ASC",
        Product.class)
    .setParameter("status", ProductStatus.ACTIVE)
    .setMaxResults(1)
    .getResultList();
~~~

Then take `cheapest.get(0)` if the list is non-empty. This approach **does not detect duplicates**, whereas `getSingleResult()` detects when a query returns more than one result.

## 14. COUNT Queries with `TypedQuery<Long>`

To count active products:

~~~java
TypedQuery<Long> q = em.createQuery(
    "SELECT COUNT(p) FROM Product p " +
    "WHERE p.status = :status",
    Long.class
);

long count = q
    .setParameter("status", ProductStatus.ACTIVE)
    .getSingleResult();
~~~

Under standard JPQL semantics, `COUNT` returns `Long`, even when the count is 0. Do not declare `TypedQuery<Integer>` just because the current record count is small.

### COUNT vs. Loading Entities to Count Them

Avoid doing:

~~~java
int count = em.createQuery(
        "SELECT p FROM Product p",
        Product.class)
    .getResultList()
    .size();
~~~

when you only need the count. That code can load every entity into memory before counting. `SELECT COUNT(p)` lets the database perform the count and return a single value.

### COUNT and JOIN

If a query joins a one-to-many relationship, an entity may appear in multiple joined rows. When you need to count **distinct Products**, consider:

~~~jpql
SELECT COUNT(DISTINCT p.id) FROM Product p JOIN p.someCollection c
~~~

`someCollection` is merely an example of a collection relationship if the actual entity has such an attribute. Choose `COUNT`, `COUNT(DISTINCT ...)`, and join conditions based on the exact business object you intend to count.

## 15. Scalar Queries and `Object[]`

You do not always need the full `Product` entity.

For example, fetching only ID and name:

~~~java
Query query = em.createQuery(
    "SELECT p.id, p.name FROM Product p " +
    "WHERE p.status = :status"
);

query.setParameter("status", ProductStatus.ACTIVE);

List<?> rows = query.getResultList();
for (Object row : rows) {
    Object[] values = (Object[]) row;
    Long id = (Long) values[0];
    String name = (String) values[1];
    System.out.println(id + " - " + name);
}
~~~

With multiple select expressions, each row is typically represented as an `Object[]` when using this form.

**Risk:** element order matches the order in `SELECT`. Changing the query from `p.id, p.name` to `p.name, p.id` will cause casting errors if the Java code is not updated accordingly.

### Using TypedQuery with `Object[]`

You can express the type more clearly:

~~~java
TypedQuery<Object[]> query = em.createQuery(
    "SELECT p.id, p.name FROM Product p",
    Object[].class
);

List<Object[]> rows = query.getResultList();
~~~

Even though the collection type is declared, each index inside the array still requires casting to the proper type. When there are multiple projected fields and the code is maintained long-term, a **constructor expression returning a DTO** is generally easier to maintain.

## 16. TypedQuery Returning a DTO via Constructor Expression

Suppose an API only needs ID, name, and price; define a DTO:

~~~java
package com.example.catalog.dto;

import java.math.BigDecimal;

public class ProductSummary {

    private final Long id;
    private final String name;
    private final BigDecimal price;

    public ProductSummary(
            Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

JPQL:

~~~java
TypedQuery<ProductSummary> query = em.createQuery(
    "SELECT NEW com.example.catalog.dto.ProductSummary(" +
    "p.id, p.name, p.price) " +
    "FROM Product p WHERE p.status = :status " +
    "ORDER BY p.name ASC, p.id ASC",
    ProductSummary.class
);

List<ProductSummary> products = query
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

### Constructor Expression Requirements

- Use the fully qualified class name including package in JPQL.
- The class must have a constructor matching the **count, order, and types of parameters**.
- The constructor must have appropriate visibility so the provider can instantiate it.
- Results are **DTO objects**, not managed `Product` entities.
- Modifying fields in the DTO does not cause JPA dirty checking to update `Product`.

This is a good option when an API only reads a subset of fields, avoiding unnecessary entity graph loading and reducing the risk of lazy loading/N+1 issues at the serialization layer.

## 17. Querying with Entity Relationship JOINs

`Product` has the attribute:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Category category;
~~~

If you need products belonging to a category with code `BOOK`:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p " +
    "JOIN p.category c " +
    "WHERE c.code = :code",
    Product.class
);

List<Product> books = query
    .setParameter("code", "BOOK")
    .getResultList();
~~~

`p.category` is the **Java relationship path**, not the FK name `category_id`.

### Navigation and JOIN

| Syntax | Meaning |
| --- | --- |
| `p.category` | Relationship attribute `Product` -> `Category` |
| `JOIN p.category c` | Joins across the relationship and sets alias `c` |
| `c.code` | Java attribute of `Category` |
| `p.category.id` | Navigates to the identity of `Category`, when appropriate |

### Distinguishing `JOIN` and `JOIN FETCH`

A regular query:

~~~jpql
SELECT p FROM Product p JOIN p.category c
~~~

does not necessarily preload `category` as an initialized entity in every situation.

Fetch join:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p " +
        "JOIN FETCH p.category " +
        "WHERE p.status = :status",
        Product.class)
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

`JOIN FETCH` instructs the provider to load the association together as part of the fetch plan, helping avoid N+1 in suitable scenarios.

**Note:** combining `JOIN FETCH` on a collection-valued association with pagination can produce unexpected results or force the provider to paginate in memory; the SQL row count can exceed the number of root entities. With to-one associations like `Product.category`, calculations are usually simpler, though you should still inspect the actual query plan.

## 18. `DISTINCT` and Duplicate Entity Results from JOINs

With one-to-many or many-to-many relationships, a `JOIN` can produce multiple SQL rows for a single root entity. For example, suppose `Product` has a `tags` collection:

~~~jpql
SELECT p FROM Product p JOIN p.tags t
WHERE t.name = :tag
~~~

If a query joins across collections, the results may contain multiple SQL rows representing the same `Product`. When you need a deduplicated set of entities, you can use:

~~~jpql
SELECT DISTINCT p FROM Product p JOIN p.tags t
WHERE t.name = :tag
~~~

`DISTINCT` defines JPQL semantics for the result; how the provider pushes `DISTINCT` down to SQL or deduplicates at the ORM layer may vary by version and configuration. Do not use `DISTINCT` merely to mask a mis-modeled `JOIN` or to patch a count query lacking clear counting criteria.

### Pagination Issue

When root entities are duplicated by a collection `JOIN`, pagination via `setFirstResult`/`setMaxResults` can yield missing or unpredictable entities per page, especially with fetch joins. A common pattern is:

1. Query a page of **root IDs** using the filter conditions and stable ordering.
2. Query to load root entities for that list of IDs using the appropriate fetch plan.
3. Re-sort results according to the ID order obtained in the first step if the second query does not guarantee the same order.

This is a query design decision, not a bug in `TypedQuery`.

## 19. Sorting Results with `ORDER BY`

Example:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p " +
    "ORDER BY p.price DESC, p.id ASC",
    Product.class
);
~~~

Without `ORDER BY`, the database **does not guarantee row order**. Even if the first run returns ascending IDs, larger datasets, indexes, query plans, or concurrency can change the order.

### Dynamic Sorting Must Use a Whitelist

You cannot bind a column name:

~~~jpql
ORDER BY p.:sortField
~~~

because parameters are for **values**, not identifiers or query structure.

Avoid:

~~~java
String jpql = "SELECT p FROM Product p ORDER BY p." + userInput;
~~~

A better approach:

~~~java
String orderExpression = switch (sortBy) {
    case "price" -> "p.price";
    case "name" -> "p.name";
    case "createdAt" -> "p.createdAt";
    default -> "p.id";
};

String jpql =
        "SELECT p FROM Product p ORDER BY " +
        orderExpression + " ASC, p.id ASC";

TypedQuery<Product> query =
        em.createQuery(jpql, Product.class);
~~~

The snippet uses a modern Java switch expression; you can write an equivalent `if/else` if your project uses an older Java version. Most importantly, **only concatenate JPQL fragments predefined by the application**, never arbitrary strings provided by users.

## 20. Pagination with `setFirstResult()` and `setMaxResults()`

`TypedQuery` inherits pagination configuration methods from `Query`:

~~~java
int page = 2;   // Page 2 if 0-based.
int size = 20;

List<Product> results = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.status = :status " +
        "ORDER BY p.createdAt DESC, p.id DESC",
        Product.class)
    .setParameter("status", ProductStatus.ACTIVE)
    .setFirstResult(page * size)
    .setMaxResults(size)
    .getResultList();
~~~

| API | Meaning |
| --- | --- |
| `setFirstResult(0)` | Starts from the first result |
| `setFirstResult(40)` | Skips the first 40 results |
| `setMaxResults(20)` | Retrieves at most 20 results |

Most providers/DBMSs translate pagination into `LIMIT/OFFSET` or equivalent syntax. Exact SQL syntax depends on the dialect.

### Avoiding Overflow and Negative Parameters

For APIs accepting `page` and `size`, validate them:

~~~java
if (page < 0 || size <= 0 || size > 200) {
    throw new IllegalArgumentException("Pagination invalid");
}

long offset = (long) page * size;
if (offset > Integer.MAX_VALUE) {
    throw new IllegalArgumentException("Offset too large");
}

query.setFirstResult((int) offset);
query.setMaxResults(size);
~~~

`setFirstResult` and `setMaxResults` take `int`; do not multiply two large `int` values and let them overflow.

### Pagination Requires Stable Ordering

If you only write `ORDER BY p.createdAt DESC` and multiple products share the same `createdAt`, pages may overlap or skip items when the DB chooses a different order across runs. Add a unique tie-breaker, such as `p.id DESC`.

Even with stable ordering, **offset pagination does not provide a consistent snapshot across multiple requests** when new data is inserted or deleted between page loads. If you need strong behavior for rapidly changing lists, consider keyset pagination and an appropriate consistency policy.

## 21. Keyset Pagination: When Large OFFSET Becomes Costly

For a list sorted by ascending ID:

~~~jpql
SELECT p FROM Product p
WHERE p.id > :lastSeenId
ORDER BY p.id ASC
~~~

And:

~~~java
List<Product> nextPage = em.createQuery(
        "SELECT p FROM Product p " +
        "WHERE p.id > :lastSeenId ORDER BY p.id ASC",
        Product.class)
    .setParameter("lastSeenId", lastSeenId)
    .setMaxResults(20)
    .getResultList();
~~~

Instead of skipping millions of rows with `OFFSET`, the application uses the key of the last item from the previous page to locate the next page. This is often more efficient when backed by a suitable index.

When sorting by multiple fields:

~~~jpql
ORDER BY p.price ASC, p.id ASC
~~~

the cursor must include both components:

~~~jpql
WHERE (p.price > :lastPrice)
   OR (p.price = :lastPrice AND p.id > :lastId)
ORDER BY p.price ASC, p.id ASC
~~~

You must handle null values, price changes between pages, filters, and access control as required. `TypedQuery` remains the tool for creating and executing that JPQL; the pagination technique is a design at the **query/application level**.

## 22. Named Queries: Declaring Named JPQL on an Entity

When a JPQL query is reused in multiple places, you can declare it as a **named query**:

~~~java
@Entity
@NamedQuery(
    name = "Product.findActive",
    query = "SELECT p FROM Product p " +
            "WHERE p.status = :status " +
            "ORDER BY p.id ASC")
public class Product {
    // ...
}
~~~

Here, you need to import `jakarta.persistence.NamedQuery` and the entity's other annotations.

Create the query by name:

~~~java
TypedQuery<Product> query = em.createNamedQuery(
    "Product.findActive",
    Product.class
);

List<Product> products = query
    .setParameter("status", ProductStatus.ACTIVE)
    .getResultList();
~~~

**Distinction:**

- `createQuery(jpql, Product.class)` accepts a **JPQL string**.
- `createNamedQuery("Product.findActive", Product.class)` accepts the **name of a declared query**.

Do not pass an entire `SELECT ...` string into `createNamedQuery`, unless a named query were strangely given that literal name (which is not good practice).

### Benefits of Named Queries

- Centralizes reused queries.
- Can be parsed/validated earlier in the lifecycle by the provider.
- Easy to associate with business names and trace usages.

However, named queries do not automatically run faster than every dynamic JPQL query, nor do they replace indexes, query plans, or testing.

## 23. Query Parameters and Metadata

JPA provides the `Parameter<T>` interface to describe query parameters. You can inspect the parameter list:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.status = :status",
    Product.class
);

for (Parameter<?> parameter : query.getParameters()) {
    System.out.println(parameter.getName());
}
~~~

The snippet uses `jakarta.persistence.Parameter`. APIs like `getParameter(...)`, `isBound(...)`, and `getParameterValue(...)` can be helpful when building dynamic query utilities and debugging parameter binding.

### Do Not Abuse Introspection to Replace Input Validation

Knowing which parameters a query has does not mean every user input value is safe from a business perspective. You must still:

- Validate prices, quantities, IDs, and access scopes.
- Limit `IN` lists and pagination sizes.
- Only use field/ORDER BY names from a whitelist.
- Avoid logging sensitive data when debugging bound values.

Parameterization solves **how values are passed**, not authorization, multi-tenancy, or data leakage.

## 24. Configuring Timeouts and Query Hints

`Query` and `TypedQuery` can use `setHint()`:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.status = :status",
    Product.class
);

query.setParameter("status", ProductStatus.ACTIVE);
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

The timeout hint value here is expressed in **milliseconds** per Jakarta Persistence convention. However, **not every DBMS/provider guarantees interrupting the query after exactly 3 seconds**: drivers, locking, network, DB statement timeouts, and the transaction manager also affect behavior.

Beyond standard hints, providers may have vendor-specific hints for:

- Fetch size.
- Read-only behavior.
- Query cache.
- Execution plan.
- Timeout/lock timeout.

Between Hibernate and EclipseLink, hint names and semantics may differ. If code needs to be portable across providers, rely only on specification-guaranteed behavior and have a fallback if a hint is ignored.

### Hints Cannot Replace Indexes

Setting a longer timeout will not make a full table scan efficient. If a query is slow, check the execution plan, indexes, row counts, JOINs, pagination, and returned data volume first.

## 25. Flush Mode at EntityManager and Query Levels

A JPQL SELECT may execute while the persistence context holds modified entities that have not yet been flushed.

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));

List<Product> expensive = em.createQuery(
        "SELECT p FROM Product p WHERE p.price >= :min",
        Product.class)
    .setParameter("min", new BigDecimal("240000.00"))
    .getResultList();
~~~

### `FlushModeType.AUTO`

With `AUTO`, the provider must ensure pending changes that could affect the query result are **reflected in the result** according to specification rules. Providers typically flush before relevant queries or use an equivalent mechanism.

### `FlushModeType.COMMIT`

With `COMMIT`, synchronization may be deferred until commit; the effect of pending changes on query results prior to commit is not defined the same way as `AUTO`.

It can be configured:

~~~java
em.setFlushMode(FlushModeType.AUTO);
~~~

or on a single query:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p",
    Product.class
);
query.setFlushMode(FlushModeType.COMMIT);
~~~

**Flush mode is not transaction isolation.** `AUTO/COMMIT` describes the interaction between the persistence context and the application's own queries; whether another transaction can see uncommitted writes depends on database isolation.

### Do Not Use a Query Just to "Force a Flush" Unnecessarily

If business logic genuinely needs to verify that DB constraints have been checked or SQL ordering has completed within a transaction, call `em.flush()` explicitly at the appropriate point rather than relying on a SELECT accidentally triggering a flush. Remember that flush **is not commit**, and some constraints may still be checked at transaction end.

## 26. Query Lock Mode: Reading for Update

A query returning entities can request a lock:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.id = :id",
    Product.class
);

query.setParameter("id", productId);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);

Product product = query.getSingleResult();
~~~

This snippet uses `jakarta.persistence.LockModeType` and requires an active transaction. The provider maps the lock to the DBMS, possibly using syntax similar to `SELECT ... FOR UPDATE` where supported.

### When Is Locking Needed?

- A transaction needs to read and then update an entity under high contention.
- You want to prevent/handle concurrent updates using a consistent locking protocol.
- Business logic has invariants that optimistic locking alone does not satisfy.

### Distinctions to Keep in Mind

- `PESSIMISTIC_WRITE` can cause lock waits, timeouts, and deadlocks.
- `OPTIMISTIC` checks versions at the appropriate point; it does not hold long row locks in the same way.
- Lock modes apply primarily to **entity** queries; you cannot treat `SELECT COUNT(...)` or DTO constructor queries as a portable way to lock all rows in a result set.
- Locking existing rows does not automatically lock new rows that another transaction might insert.

Do not apply pessimistic locking to every query just to "make sure you read the latest data"; data freshness also relates to isolation/snapshots and caching.

## 27. Using `Query` for JPQL UPDATE

JPA allows bulk updates using JPQL:

~~~java
int affected = em.createQuery(
        "UPDATE Product p " +
        "SET p.status = :newStatus " +
        "WHERE p.status = :oldStatus")
    .setParameter("newStatus", ProductStatus.INACTIVE)
    .setParameter("oldStatus", ProductStatus.DRAFT)
    .executeUpdate();
~~~

The result `affected` is the number of entities/rows reported as affected per query/provider semantics. **No managed `Product` entities are returned** as in a SELECT.

Points to remember:

1. Bulk UPDATE must run inside an appropriate **transaction**.
2. It directly modifies data in the DB, **without running dirty checking on individual managed entities**.
3. Previously loaded managed `Product` instances may become stale after a bulk update.
4. Standard bulk UPDATE **does not automatically perform per-entity version checking/incrementing** like modifying a managed entity with `@Version`.
5. Lifecycle callbacks such as `@PreUpdate` are not invoked per row in the same way as entity-state updates.
6. Relationships and cascades have their own semantics; do not infer from a bulk query that the provider will process the entire object graph as if calling `em.remove(entity)` one by one.

### When to Use Bulk UPDATE?

When you need to update a large number of rows matching a clear condition, and the application accepts managing stale context, versioning, auditing, and business events itself. If you only need to update a single managed `Product`, domain methods and dirty checking are usually clearer and safer.

## 28. Query for JPQL DELETE

Example deleting `DRAFT` products created before a cutoff time:

~~~java
int deleted = em.createQuery(
        "DELETE FROM Product p " +
        "WHERE p.status = :status " +
        "AND p.createdAt < :cutoff")
    .setParameter("status", ProductStatus.DRAFT)
    .setParameter(
        "cutoff",
        Instant.parse("2026-01-01T00:00:00Z"))
    .executeUpdate();
~~~

**Be especially careful with FKs:** bulk DELETE is not equivalent to deleting individual entities through JPA-managed cascade remove/orphan removal. If another table references `Product` and the DB lacks an appropriate delete policy, the SQL will be rejected.

### Do Not Use `getResultList()` for UPDATE/DELETE

Incorrect:

~~~java
em.createQuery("UPDATE Product p SET p.status = :status")
    .getResultList();
~~~

Correct for operation type:

~~~java
int count = em.createQuery(
        "UPDATE Product p SET p.status = :status")
    .setParameter("status", ProductStatus.ACTIVE)
    .executeUpdate();
~~~

`executeUpdate()` requires an appropriate transaction; calling it outside a transaction may throw `TransactionRequiredException`. Do not confuse `executeUpdate()` with fetching a list of entities.

## 29. Bulk Queries and Stale Persistence Contexts

Suppose:

~~~java
Product product = em.find(Product.class, 101L);
ProductStatus oldStatus = product.getStatus();

em.createQuery(
        "UPDATE Product p SET p.status = :status " +
        "WHERE p.id = :id")
    .setParameter("status", ProductStatus.INACTIVE)
    .setParameter("id", 101L)
    .executeUpdate();
~~~

After the bulk SQL runs, `product.getStatus()` **may still equal `oldStatus`**. This does not mean the database was not updated; the managed object still holds the pre-bulk state.

An intentional workflow:

~~~java
em.flush(); // Synchronize pending managed changes before bulk.

int count = em.createQuery(
        "UPDATE Product p SET p.status = :newStatus " +
        "WHERE p.status = :oldStatus")
    .setParameter("newStatus", ProductStatus.INACTIVE)
    .setParameter("oldStatus", ProductStatus.DRAFT)
    .executeUpdate();

em.clear(); // Detach potentially stale managed entities.
~~~

**Do not apply this pattern mechanically:** `clear()` detaches all managed entities, so code holding old references cannot continue editing them and expect dirty checking to work. If only one entity needs its state reloaded, `em.refresh(entity)` may be more suitable, though it is subject to isolation/snapshots and can overwrite pending changes.

## 30. SELECT Queries Inside and Outside Transactions

Basic SELECT queries can often run without an active write transaction, depending on the environment and how `EntityManager` is managed:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p",
        Product.class)
    .getResultList();
~~~

However:

- Bulk UPDATE/DELETE requires an appropriate transaction.
- Pessimistic locking requires a transaction under JPA semantics.
- Lazy associations may require an open persistence context.
- Multiple SELECTs within a transaction wanting a consistent snapshot must rely on the actual isolation level of the DBMS.
- Modifying an entity in an open context outside a transaction does not mean write SQL will auto-commit.

### Complete RESOURCE_LOCAL Example

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    List<Product> products = em.createQuery(
            "SELECT p FROM Product p " +
            "WHERE p.status = :status",
            Product.class)
        .setParameter("status", ProductStatus.ACTIVE)
        .getResultList();

    // Process within the same unit of work.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

In Spring or Jakarta EE applications using JTA, transactions are usually managed by the framework/container. Do not manually call `em.getTransaction()` on a JTA-managed `EntityManager`.

## 31. Lifecycle of Query and EntityManager

A `Query` is created from an `EntityManager`, tied to the mapping and persistence context that `EntityManager` manages.

~~~java
EntityManager em = emf.createEntityManager();
try {
    TypedQuery<Product> query = em.createQuery(
        "SELECT p FROM Product p",
        Product.class);

    List<Product> products = query.getResultList();
} finally {
    em.close();
}
~~~

Do not store a `TypedQuery` in a singleton service and share it concurrently across multiple requests:

- `Query` holds mutable state such as parameters, pagination, and hints.
- `EntityManager` is not designed to be shared concurrently across threads.
- A query is bound to a specific `EntityManager`; after that context/manager closes, do not assume the query can still execute safely.

**Reusing JPQL strings/named queries is normal; reusing the same mutable `Query` instance across multiple transactions/threads is an improper design.**

### One EntityManager, Multiple Queries

Within the same transaction:

~~~java
TypedQuery<Long> countQuery = em.createQuery(
    "SELECT COUNT(p) FROM Product p",
    Long.class
);

TypedQuery<Product> pageQuery = em.createQuery(
    "SELECT p FROM Product p ORDER BY p.id ASC",
    Product.class
);
~~~

The two queries have separate parameter/pagination states but share the same persistence context, so flush mode, managed entities, and the `EntityManager`'s transaction can still affect both.

## 32. First-Level Cache and Query Results

When `TypedQuery<Product>` returns `Product#101`, JPA manages entity identity within the persistence context:

~~~java
Product a = em.find(Product.class, 101L);

Product b = em.createQuery(
        "SELECT p FROM Product p WHERE p.id = :id",
        Product.class)
    .setParameter("id", 101L)
    .getSingleResult();

System.out.println(a == b); // true within the same persistence context
~~~

However, a JPQL SELECT typically still executes the query to find **the result set matching the condition**, even if the corresponding entity is already managed. The database may have been modified by another transaction while the managed entity in the context retains its old state.

### Distinguishing Three Concepts

1. **Query result membership:** which IDs/rows are filtered by the database/query.
2. **Entity identity:** for the same ID in the context, the provider returns the same managed instance.
3. **Entity field freshness:** field values of the managed instance may not have been refreshed from the DB.

Therefore, re-running a JPQL query **does not guarantee that every managed entity is refreshed**. If you need to reload an entity, consider `refresh()` or a new context with appropriate isolation.

## 33. Query Cache vs. First-Level Cache

Some providers support a query cache or second-level cache to reduce DB hits. These are provider/configuration-dependent mechanisms.

| Cache Type | Meaning |
| --- | --- |
| First-level cache | Identity map within the persistence context; a core part of JPA |
| Second-level cache | Caches entity data across multiple persistence contexts depending on provider and config |
| Query cache | Caches query metadata/results depending on provider; not default portable behavior |

Do not enable the query cache just because a JPQL query is called frequently; evaluate data change frequency, invalidation, required freshness, and real performance. When investigating "JPQL returning stale data," distinguish caching from transaction snapshots or stale managed entities.

## 34. JPQL vs. Native SQL via EntityManager

JPA supports raw SQL queries:

~~~java
Query query = em.createNativeQuery(
    "SELECT * FROM products WHERE status = ?1",
    Product.class
);

query.setParameter(1, "ACTIVE");
List<?> rows = query.getResultList();
~~~

This is a **native query**, so it uses table name `products` and column `status`. Here, `STRING` enum mapping causes the DB value to be stored as the string `ACTIVE`.

Conversely, JPQL:

~~~java
TypedQuery<Product> query = em.createQuery(
    "SELECT p FROM Product p WHERE p.status = :status",
    Product.class
);
query.setParameter("status", ProductStatus.ACTIVE);
~~~

uses the `Product` entity and Java enum.

### When to Use Native SQL?

- Need DBMS-specific SQL features that JPQL does not adequately support.
- Need specially optimized queries, CTEs, window functions, or database-specific operations.
- Need to use tables/views/functions tailored to system characteristics, with clear result mapping.

However, native SQL reduces portability. Bulk native SQL can also leave the persistence context stale, just like bulk JPQL. Do not choose native SQL merely because you are unfamiliar with JPQL's `JOIN p.category` syntax.

## 35. Criteria API vs. JPQL Strings

When a query has many optional conditions, besides assembling JPQL strings from fixed fragments, JPA provides the Criteria API.

Example:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq =
        cb.createQuery(Product.class);

Root<Product> p = cq.from(Product.class);

cq.select(p)
  .where(cb.equal(p.get("status"), ProductStatus.ACTIVE))
  .orderBy(cb.asc(p.get("id")));

TypedQuery<Product> query = em.createQuery(cq);
List<Product> result = query.getResultList();
~~~

You need to import `jakarta.persistence.criteria.CriteriaBuilder`, `CriteriaQuery`, and `Root`.

It is still `EntityManager.createQuery(...)`, but the overload accepts a **CriteriaQuery** instead of a `String`.

### Choosing the Tool

| Scenario | Typically Appropriate Choice |
| --- | --- |
| Simple SELECT, few conditions | JPQL string + `TypedQuery` |
| Known and reused query | `@NamedQuery` + `createNamedQuery` |
| Dynamic filter with many conditions | Criteria API or controlled query builder |
| DBMS-specific SQL query | `NativeQuery` |
| High-volume updates/deletes | JPQL bulk DML or native SQL with context handling |

Do not assume the Criteria API is always faster than JPQL. Both are translated to SQL by the provider; performance depends on the resulting SQL, indexes, parameters, and execution plan.

## 36. Common Mistakes When Creating Query and TypedQuery

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Query reports entity does not exist | Wrote SQL table name instead of entity name | Use `Product` or `@Entity(name=...)` |
| Query reports no attribute `stock_quantity` | Used column name instead of Java field | Use `p.stockQuantity` |
| Cannot bind parameter | `:status` in JPQL but called `setParameter(":status", ...)` | Omit the `:` when setting |
| Wrong positional parameter | `?1` but called `setParameter(0, ...)` | 1-based indexing |
| Enum filter type mismatch | Bound `"ACTIVE"` instead of enum | Bind `ProductStatus.ACTIVE` |
| `getSingleResult()` throws `NoResultException` | No matching record | Handle empty case if business-valid |
| `getSingleResult()` throws `NonUniqueResultException` | Query returned multiple results | Check condition uniqueness or use list |
| `ClassCastException` when casting result | SELECT scalar but cast to `Product` | Use `TypedQuery` with matching result class |
| `List<Object[]>` has wrong field order | Changed SELECT column order | Use a DTO constructor expression |
| `IN :ids` with empty list causes SQL error | Dialect/provider does not support empty IN | Return empty list in service or alter predicate |
| Sort name causes query injection | Concatenated raw user input into ORDER BY | Whitelist expressions |
| Duplicate/missing items across pages | ORDER BY lacks tie-breaker or data changed | Use stable ordering; consider keyset |
| Fast in dev, slow in prod | Different indexes/data volume/query plan | Measure execution plan, optimize fetch/indexes |
| JPQL collection JOIN fetch paginates wrongly | Root duplicated by collection rows | Page root IDs first, fetch afterwards |
| JPQL UPDATE ran but managed entity is stale | Bulk update bypasses managed state | Flush before, clear/refresh after if appropriate |
| SELECT called `executeUpdate` | Wrong API for query type | SELECT uses `getResultList`/`getSingleResult` |
| UPDATE called `getResultList` | Wrong API | UPDATE/DELETE uses `executeUpdate` inside a transaction |
| Pessimistic query without transaction | Lock mode requires TX | Establish proper transaction boundary |
| Query used after EntityManager closes | Query bound to closed context | Create within active manager lifetime |
| Query shared across threads | Query and EntityManager are not thread-safe | Create query per unit of work |
| Read-only DTO expected to dirty-check | DTO is not a managed entity | Load managed entity when updates are needed |
| JPQL sees unexpected state after setter | Flush mode/cache/isolation | Distinguish pending state, flush, and transaction |

## 37. Example Query Service with Parameters, Pagination, and DTO

After understanding each API, we combine them into a service returning a page of summaries. This example assumes inputs are validated and the transaction/persistence context is managed by the caller.

~~~java
package com.example.catalog;

import com.example.catalog.dto.ProductSummary;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.math.BigDecimal;
import java.util.List;

public class ProductSearchService {

    private final EntityManager em;

    public ProductSearchService(EntityManager em) {
        this.em = em;
    }

    public List<ProductSummary> searchActive(
            BigDecimal minPrice,
            int page,
            int size) {

        if (minPrice == null || minPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid minimum price");
        }
        if (page < 0 || size <= 0 || size > 100) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        long offset = (long) page * size;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Offset too large");
        }

        TypedQuery<ProductSummary> q = em.createQuery(
            "SELECT NEW com.example.catalog.dto.ProductSummary(" +
            "p.id, p.name, p.price) " +
            "FROM Product p " +
            "WHERE p.status = :status " +
            "AND p.price >= :minPrice " +
            "ORDER BY p.price ASC, p.id ASC",
            ProductSummary.class
        );

        return q
            .setParameter("status", ProductStatus.ACTIVE)
            .setParameter("minPrice", minPrice)
            .setFirstResult((int) offset)
            .setMaxResults(size)
            .getResultList();
    }
}
~~~

### What This Service Demonstrates

1. `createQuery(jpql, ProductSummary.class)` creates a **TypedQuery of DTO**, not an entity.
2. Status and price are **parameters**, without concatenating user values into JPQL.
3. Pagination is validated against negative values or overflow.
4. `ORDER BY p.price ASC, p.id ASC` establishes clear order with a tie-breaker.
5. The DTO only fetches fields needed by the API, avoiding loading the full `Product`.
6. The query does not automatically enforce access rights or tenant isolation; in a multi-tenant system, appropriate predicates/authorization must be added.

### If the API Needs Total Page Count

Run a separate COUNT query with the **same filter conditions**:

~~~java
long total = em.createQuery(
        "SELECT COUNT(p) FROM Product p " +
        "WHERE p.status = :status " +
        "AND p.price >= :minPrice",
        Long.class)
    .setParameter("status", ProductStatus.ACTIVE)
    .setParameter("minPrice", minPrice)
    .getSingleResult();
~~~

Then calculate total pages:

~~~java
long totalPages = (total + size - 1L) / size;
~~~

**Note:** if the page query and count query execute in different transactions/snapshots or data changes between the two queries, the count and page contents may not match completely. This is a DBMS isolation/consistency matter, not a bug in `TypedQuery`.

## 38. Error Handling and Transactions

In real code, exceptions can arise during **query creation**, **parameter binding**, or **execution**:

| Stage | Typical Issue |
| --- | --- |
| `em.createQuery(...)` | JPQL syntax error, invalid entity/attribute, or incompatible result class |
| `query.setParameter(...)` | Non-existent parameter, invalid binding type or value |
| `query.getResultList()` | SQL/DB error, timeout, lock conflict, flush failure |
| `query.getSingleResult()` | `NoResultException`, `NonUniqueResultException`, or execution error |
| `query.executeUpdate()` | Missing transaction, constraint violation, SQL/DB error |
| `tx.commit()` | Pending flush, optimistic lock conflict, deferred constraint, transaction failure |

A general catch block:

~~~java
catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

is suitable for `RESOURCE_LOCAL` examples to roll back without swallowing errors. However, in Spring/JTA, rollback is usually handled by the transaction manager based on exceptions and annotations/configuration, rather than calling `tx.rollback()` manually on a JTA-managed `EntityManager`.

### Do Not Continue a Transaction After an SQL Error

If the database reports a constraint violation during flush or query execution, the transaction may already be marked rollback-only or the connection may require a rollback. Do not catch the exception and continue performing updates within the same transaction as if it were still clean.

### What Does `NoResultException` Mean?

`NoResultException` from `getSingleResult()` normally represents no data found. It differs from an SQL error or timeout; it can be translated into `Optional.empty()` or HTTP 404 depending on business logic. Do not apply that handling to every `PersistenceException`.

## 39. JPQL, Multitenancy, and Authorization

Suppose an application has multiple tenants. A query:

~~~jpql
SELECT p FROM Product p WHERE p.id = :id
~~~

only searches by ID; it does not automatically check whether the current user is permitted to view the product. If the model has a tenant attribute or owner association, the query needs the corresponding condition:

~~~jpql
SELECT p FROM Product p
WHERE p.id = :id
AND p.tenantId = :tenantId
~~~

This snippet is only valid if the entity actually has a persistent attribute `tenantId`; the sample `Product` entity does not declare it yet.

### Do Not Treat Seemingly Random IDs as Access Control

A UUID or long ID is only an identifier; it does not enforce authorization. Every query must enforce tenant scoping, ownership checks, or policies via a mechanism suited to the architecture.

If the provider has tenant filters or database row-level security, understand how they behave with JPQL, native queries, bulk DML, and background jobs. **`TypedQuery` provides result typing, not automatic authorization.**

## 40. Best Practices When Using Query and TypedQuery

Habits worth applying:

1. **Choose the right projection:** prefer DTOs when only displaying a few fields; select managed entities when modifications are needed.
2. **Use named/positional parameters:** never concatenate user values directly into JPQL.
3. **Add ORDER BY when paginating:** include a unique tie-breaker.
4. **Limit result counts:** search APIs should not allow unbounded full-table loads.
5. **Avoid N+1:** understand lazy associations, fetch joins/entity graphs, and DTO projections.
6. **Inspect query plans:** JOINs, indexes, and predicates determine database cost.
7. **Do not abuse DISTINCT:** resolve root duplication semantically rather than masking broken queries.
8. **Be careful with bulk DML:** stale context state, versioning, cascades, and lifecycle callbacks.
9. **Separate queries from transaction semantics:** flush mode differs from isolation level.
10. **Do not share an EntityManager/Query across threads:** create them per unit of work.
11. **Test on a real DBMS:** dialect and mapping differences may not show up in mocked unit tests.
12. **Observe SQL safely:** log SQL/bind parameters in secure environments, avoiding exposure of sensitive data.

### Which Queries Should Return Entities vs. DTOs?

| Need | Suggested SELECT Form | Type |
| --- | --- | --- |
| Fetch `Product` to update price in transaction | `SELECT p FROM Product p ...` | `TypedQuery<Product>` |
| Public catalog listing | `SELECT NEW ...ProductSummary(...) ...` | `TypedQuery<ProductSummary>` |
| Count `ACTIVE` products | `SELECT COUNT(p) ...` | `TypedQuery<Long>` |
| Grouped report by category | `SELECT c.code, COUNT(p) ... GROUP BY c.code` | `TypedQuery<Object[]>` or DTO |
| Bulk status update | `UPDATE Product p SET ...` | `Query.executeUpdate()` |
| Conditional record deletion | `DELETE FROM Product p WHERE ...` | `Query.executeUpdate()` |

The key point is that **the result type must reflect the SELECT expression**, rather than choosing `Product.class` for every query simply because the main table is `Product`.

## 41. Example GROUP BY and HAVING Report

A common need is counting products per category:

~~~java
TypedQuery<Object[]> report = em.createQuery(
    "SELECT c.code, COUNT(p) " +
    "FROM Product p JOIN p.category c " +
    "WHERE p.status = :status " +
    "GROUP BY c.code " +
    "HAVING COUNT(p) >= :minCount " +
    "ORDER BY c.code ASC",
    Object[].class
);

List<Object[]> rows = report
    .setParameter("status", ProductStatus.ACTIVE)
    .setParameter("minCount", 5L)
    .getResultList();

for (Object[] row : rows) {
    String categoryCode = (String) row[0];
    Long count = (Long) row[1];
    System.out.println(categoryCode + ": " + count);
}
~~~

In this example:

- `JOIN p.category c` traverses the entity relationship.
- `GROUP BY c.code` groups by category code.
- `HAVING COUNT(p) >= :minCount` filters after grouping.
- `COUNT(p)` returns `Long`.
- Each result has two elements in `Object[]`.

If an API uses this report frequently, a DTO projection with constructor `(String categoryCode, Long count)` avoids index-based casting.

### Distinguishing WHERE and HAVING

`WHERE` filters individual `Product` rows before grouping. `HAVING` filters **result groups** based on aggregates. You cannot replace `HAVING COUNT(p) >= :minCount` with `WHERE COUNT(p) >= :minCount` in a standard JPQL grouping query.

## 42. Practice Exercises

### Exercise 1 — Query or TypedQuery?

Find all `ACTIVE` products. Which API should you choose to receive `List<Product>` directly without an unchecked cast?

**Hint:** `TypedQuery<Product> query = em.createQuery("SELECT p FROM Product p WHERE p.status = :status", Product.class)`.

### Exercise 2 — Entity Name and Table Name

Class `Product` has `@Table(name="products")`. In JPQL, should you write `FROM Product p` or `FROM products p`?

**Hint:** use the entity name `Product`, unless `@Entity(name=...)` has renamed the entity.

### Exercise 3 — Attribute Name

Java field `stockQuantity` maps to SQL column `stock_quantity`. What is the correct JPQL condition?

**Hint:** `p.stockQuantity > :minStock`.

### Exercise 4 — Named Parameter

JPQL contains `:minPrice`. When binding, is calling `setParameter(":minPrice", amount)` correct?

**Hint:** no. Pass `setParameter("minPrice", amount)`.

### Exercise 5 — Enum

`status` is `ProductStatus` mapped with `@Enumerated(EnumType.STRING)`. Should you bind `"ACTIVE"` to `:status`?

**Hint:** bind `ProductStatus.ACTIVE`; the provider handles Enum mapping.

### Exercise 6 — getSingleResult

A lookup by SKU returns 0 rows. Does `getSingleResult()` return null or throw an exception?

**Hint:** `NoResultException` in the traditional JPA API.

### Exercise 7 — COUNT

Write a query counting products priced from 100000 and declare the result type.

**Hint:** `TypedQuery<Long>` with `SELECT COUNT(p) FROM Product p WHERE p.price >= :minPrice`.

### Exercise 8 — Pagination

An API requests page 3, size 20 (0-based page numbers). What do `setFirstResult()` and `setMaxResults()` receive?

**Hint:** offset 60 and max 20; stable `ORDER BY` is required.

### Exercise 9 — Dynamic Sort

The user passes `sortBy=name`. Should you concatenate the user string directly onto `ORDER BY p.`?

**Hint:** no. Whitelist allowed attributes.

### Exercise 10 — DTO Projection

A query only needs `p.id`, `p.name`, and `p.price`. To receive `List<ProductSummary>`, which syntax should you use?

**Hint:** `SELECT NEW com.example.catalog.dto.ProductSummary(p.id, p.name, p.price)` and `ProductSummary.class`.

### Exercise 11 — Empty IN

A search receives an empty list of IDs. Why should you not blindly send `IN :ids` with an empty collection?

**Hint:** empty `IN` syntax/behavior depends on provider/DBMS; return an empty list in the service when semantics mean no IDs.

### Exercise 12 — JOIN and FK

You want to find `Product` by `Category.code`. Should you use `JOIN p.category c` or put the column name `category_id` directly in JPQL?

**Hint:** traverse the persistent association `p.category`, then filter `c.code`.

### Exercise 13 — Bulk Update

Code calls `executeUpdate()` to change the status of 100 `Product` entities. Why might 100 previously loaded managed `Product` entities still retain their old state?

**Hint:** bulk DML bypasses per-managed-entity field updates; an appropriate flush/refresh/clear strategy is needed.

### Exercise 14 — Query Lock

A `TypedQuery<Product>` uses `setLockMode(PESSIMISTIC_WRITE)`. What must be prepared?

**Hint:** an active transaction, supported DB locking, and timeout/deadlock handling; do not use lock mode as a pagination tool or to turn scalars into entities.

### Exercise 15 — First-Level Cache

A JPQL SELECT returns `Product#101`, which is already managed and stale in the context. Can you assume the query automatically refreshes all fields from the database?

**Hint:** no. JPA preserves the identity of the managed instance; to reload, consider `refresh()`, context boundaries, and isolation.

### Exercise 16 — Named Query

What is the difference between `createQuery("Product.findActive", Product.class)` and `createNamedQuery("Product.findActive", Product.class)`?

**Hint:** the first tries to parse the string as JPQL; the second looks up a declared named query.

## 43. Daily Query-Selection Workflow

When writing a new query requirement, you can follow this order:

1. **Determine the result type:** entity, scalar, multi-column array, or DTO.
2. **Identify entities and attributes:** only use JPA entity names/attribute paths in JPQL.
3. **Choose TypedQuery for SELECT:** `Product.class`, `Long.class`, `ProductSummary.class`, or `Object[].class` as appropriate.
4. **Add parameterized conditions:** pass request values via `setParameter()`, never concatenate into the query.
5. **Handle empty/null cases:** empty IN, optional filters, no results.
6. **Choose result cardinality:** `getResultList()` or `getSingleResult()` per business rules.
7. **Limit payload:** pagination, DTO projections, and fetch plans.
8. **Sort explicitly:** use stable `ORDER BY`, whitelist dynamic sorts.
9. **Check transactions:** SELECT, bulk DML, locking, and flushing have distinct requirements.
10. **Use the right update tool:** managed entity + dirty checking for editing single entities; bulk `Query` when appropriate.
11. **Inspect SQL and execution plans:** do not evaluate performance from the JPQL string alone.
12. **Test data semantics:** including empty results, duplicates, concurrency, authorization, and pagination.

### Design Takeaway

`Query` and `TypedQuery` are not merely two different names for the same call. The key difference is **an explicitly declared result type** and **the intended use of the query**. For typical SELECTs, `TypedQuery<T>` makes code clearer, more type-safe, and easier to refactor. For bulk UPDATE/DELETE, `Query.executeUpdate()` expresses the operation properly and returns the affected count.

## Conclusion

**Creating `Query` and `TypedQuery` via `EntityManager`** is the foundational operation of JPQL. `em.createQuery(jpql)` returns a `Query` without a specific generic result type; `em.createQuery(jpql, ResultClass.class)` returns a `TypedQuery<ResultClass>`, suited for selecting entities, `COUNT`, scalars, DTOs, and typed multi-column results. You bind data with `setParameter()`, execute SELECT via `getResultList()` or `getSingleResult()`, and execute bulk UPDATE/DELETE via `executeUpdate()`.

To use them properly, always distinguish **entity/attribute names in JPQL** from **table/column names in SQL**, use parameters instead of concatenating values into query strings, declare a result class matching the SELECT expression, and explicitly handle empty results, multiple results, list parameters, and pagination. Entity-returning queries also interact with the persistence context, flush mode, and lifecycle; bulk DML can leave managed state stale and requires proper transactions.

When you select the right query type, manage transactions/locking consistently, and inspect the actual SQL, a JPA application can query relational data clearly and type-safely in alignment with business rules without mixing object logic with DBMS-specific SQL syntax.
