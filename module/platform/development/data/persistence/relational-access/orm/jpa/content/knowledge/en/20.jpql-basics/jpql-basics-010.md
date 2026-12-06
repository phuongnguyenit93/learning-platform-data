# Reading Lists, Single Results, and Handling Missing or Multiple Results

In JPA, the same JPQL query can return **no records**, **exactly one result**, or **multiple results**. Choosing the wrong retrieval method often leads to confusing errors: a list screen throws an exception when the table is empty, a detail screen accidentally picks one entity out of many, or a service assumes unique data while two rows with duplicate business keys exist in the database.

The two most fundamental methods on `Query` and `TypedQuery<T>` are:

- `getResultList()`: reads a **list** of results, which may be empty.
- `getSingleResult()`: requires **exactly one result**; if there are none or multiple results, JPA throws specific exceptions.

Example:

```java
List<Product> products = em.createQuery(
        "select p from Product p where p.active = true",
        Product.class)
    .getResultList();

Product product = em.createQuery(
        "select p from Product p where p.sku = :sku",
        Product.class)
    .setParameter("sku", "KB-100")
    .getSingleResult();
```

The first snippet fits when the use case returns **0..N** products. The second snippet is only suitable when the business logic requires **exactly one** product with that SKU and the application knows how to handle missing or non-unique data.

**Key takeaway:** the retrieval method must reflect **business cardinality**, not API calling habits. One result is not necessarily one SQL row; one data row is not necessarily one Java entity; `LIMIT 1` does not turn duplicate data into unique data.

## 1. JPQL Queries Operate on Entities and Java Attributes

JPQL (*Jakarta Persistence Query Language*) describes queries based on **entity names**, persistent attributes, and JPA relationships, not directly on physical table/column names like SQL.

Example schema:

```sql
CREATE TABLE products (
    id         BIGINT PRIMARY KEY,
    sku        VARCHAR(80) NOT NULL UNIQUE,
    name       VARCHAR(200) NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL,
    active     BOOLEAN NOT NULL,
    category_id BIGINT
);

CREATE TABLE categories (
    id   BIGINT PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);
```

The entity can be declared as:

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(name = "unit_price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal unitPrice;

    @Column(nullable = false)
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String name, BigDecimal unitPrice) {
        this.sku = sku;
        this.name = name;
        this.unitPrice = unitPrice;
        this.active = true;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getUnitPrice() { return unitPrice; }
    public boolean isActive() { return active; }
    public Category getCategory() { return category; }
}
```

Entity `Category`:

```java
package example.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    private String name;

    protected Category() {}

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

With these entities, JPQL uses:

```sql
select p from Product p where p.sku = :sku
```

Do not use:

```sql
-- This is table/column SQL, not JPQL.
SELECT * FROM products WHERE sku = ?;
```

The name `Product` in JPQL is the entity name (defaulting to the class name if `@Entity(name = "...")` is not declared), `p` is the alias, `p.sku` is the persistent attribute, and `:sku` is a **named parameter**.

If an entity is declared with `@Entity(name = "CatalogItem")`, the JPQL query must use `CatalogItem` instead of inferring it from the table name `products`. Mapping and JPQL must always match entity names and Java attributes.

## 2. Two Query Types: `Query` and `TypedQuery<T>`

JPA provides:

```java
Query query = em.createQuery(
    "select p from Product p where p.active = true");
```

and:

```java
TypedQuery<Product> query = em.createQuery(
    "select p from Product p where p.active = true",
    Product.class);
```

**Prefer `TypedQuery<T>`** when the result type is known:

- `getResultList()` returns `List<Product>` instead of raw results requiring casts.
- `getSingleResult()` returns `Product`.
- The IDE and Java compiler provide type checking at the call site receiving the result.
- Code is easier to read, showing clearly whether an entity, scalar, or DTO projection is selected.

Scalar example:

```java
TypedQuery<Long> query = em.createQuery(
    "select count(p) from Product p",
    Long.class);
Long count = query.getSingleResult();
```

DTO example:

```java
TypedQuery<ProductRow> query = em.createQuery(
    "select new example.api.ProductRow(p.id, p.sku, p.name) " +
    "from Product p order by p.name, p.id",
    ProductRow.class);
```

With:

```java
package example.api;

public record ProductRow(Long id, String sku, String name) {}
```

The type name in `select new ...` must be the fully qualified class name visible to the provider, and the constructor must match the types and order of the expressions. A returned `ProductRow` is a DTO, **not a managed entity**.

### 2.1. API Selection Table by Expected Result

| Requirement | Query Type | Read API | When No Data Exists |
|---|---|---|---|
| List of products | `TypedQuery<Product>` | `getResultList()` | Empty `List` |
| A SKU required to have exactly one product | `TypedQuery<Product>` | `getSingleResult()` | `NoResultException` |
| A SKU that may not exist yet | `TypedQuery<Product>` | `getResultList()` limited to 2 or `getSingleResultOrNull()` when supported | Empty or `null` |
| Product count | `TypedQuery<Long>` | `getSingleResult()` with `COUNT` | `0L` |
| Highest price | `TypedQuery<BigDecimal>` | `getSingleResult()` with `MAX` | Usually a `null` scalar |
| Check if at least one product exists | `TypedQuery<Long>` | `getResultList()` limited to 1 | Empty list |
| Statistics groups by category | `TypedQuery<...>` | `getResultList()` | Empty list |

Note: `getSingleResultOrNull()` belongs to a newer Jakarta Persistence API (Jakarta Persistence 3.2). If the application uses an older JPA/Jakarta Persistence version, another approach must be used; do not call a method not yet declared on the interface in the current dependency.

## 3. `getResultList()`: The Default Method for 0..N Results

When users visit list pages, filters, search, or history screens, the number of results is usually not fixed.

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.active = true " +
        "order by p.name, p.id",
        Product.class)
    .getResultList();
```

If no product matches the condition, `getResultList()` returns an **empty list**.

```java
if (products.isEmpty()) {
    // Display the "No products found" state.
}
```

There is no need to catch `NoResultException` for an empty list:

```java
try {
    List<Product> products = query.getResultList();
} catch (NoResultException ex) {
    // This is not the way to handle a list with no results.
}
```

`NoResultException` is a rule of single-result APIs, not a signal emitted by `getResultList()` for empty results.

### 3.1. What Types Can `getResultList()` Return?

It returns multiple elements **of the same type as the select expression**:

```java
// A list of entities.
List<Product> entities = em.createQuery(
    "select p from Product p", Product.class
).getResultList();

// A list of names.
List<String> names = em.createQuery(
    "select p.name from Product p", String.class
).getResultList();

// A list of IDs.
List<Long> ids = em.createQuery(
    "select p.id from Product p", Long.class
).getResultList();

// A list of DTOs.
List<ProductRow> rows = em.createQuery(
    "select new example.api.ProductRow(p.id, p.sku, p.name) " +
    "from Product p",
    ProductRow.class
).getResultList();
```

**Entities and DTOs have different semantics:**

- Entities returned by a query are managed by the appropriate persistence context, except in specific lifecycle/context scenarios.
- A DTO projection is simply a value object from a constructor, without automatic entity dirty checking.
- Scalars such as `String`, `Long`, or `BigDecimal` are not entities.

### 3.2. Selecting Multiple Expressions

If multiple columns are needed without using a DTO:

```java
List<Object[]> rows = em.createQuery(
        "select p.id, p.name, p.unitPrice " +
        "from Product p where p.active = true " +
        "order by p.id",
        Object[].class)
    .getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    String name = (String) row[1];
    BigDecimal price = (BigDecimal) row[2];
}
```

Using `Object[]` makes it easy to mix up indices and cast incorrectly, especially when queries grow long. For long-lived APIs, constructor DTOs are usually easier to maintain.

### 3.3. Never Assume Results Are Always Ordered

Without `ORDER BY`, the database does not guarantee a stable order:

```java
List<Product> products = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();
```

The fact that a product with a smaller ID appears first today is not a JPQL contract. If order matters:

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "order by p.name asc, p.id asc",
        Product.class)
    .getResultList();
```

Adding `p.id` as a tie-breaker keeps results deterministic when multiple products share the same `name`.

## 4. `getSingleResult()`: Requiring Exactly One Result

For a use case looking up a product by unique `sku`:

```java
Product product = em.createQuery(
        "select p from Product p " +
        "where p.sku = :sku",
        Product.class)
    .setParameter("sku", "KB-100")
    .getSingleResult();
```

This method has three important outcomes:

| Number of JPQL Results | `getSingleResult()` Behavior |
|---|---|
| **0** | Throws `NoResultException` |
| **1** | Returns the single result of the query type |
| **More than 1** | Throws `NonUniqueResultException` |

**Do not write**:

```java
Product product = query.getSingleResult();
if (product == null) {
    // Not the standard handling branch for the "no row" case
    // with getSingleResult().
}
```

When there are no results, `getSingleResult()` throws `NoResultException`; execution does not proceed to the `product == null` check.

### 4.1. Distinguishing No Rows from a `null` Scalar

An important exception is an **aggregate query** that can return **one row whose scalar value is `null`**. For instance, `MAX` over an empty set can produce a null scalar result.

```java
BigDecimal max = em.createQuery(
        "select max(p.unitPrice) from Product p",
        BigDecimal.class)
    .getSingleResult();

// max may be null when there are no products.
```

Here, this is not "the query returned no row" in the same semantic sense as an entity-selecting query. An aggregate SQL query without `GROUP BY` typically returns one row representing the aggregation result. You must distinguish a **null value of a single result** from **having no result**.

To handle this accurately, examine the query shape:

- `select p from Product p where ...`: if there is no entity, `getSingleResult()` throws `NoResultException`.
- `select count(p) from Product p`: typically returns one `Long`, even when the count is 0.
- `select max(p.unitPrice) from Product p`: returns one scalar, which can be null if no matching prices exist.
- `select p.category.id, count(p) ... group by ...`: can return 0, 1, or multiple **groups**, depending on the data.

### 4.2. `getSingleResult()` Does Not Enforce Database Uniqueness Instead of a Constraint

Consider the query:

```java
Product product = em.createQuery(
        "select p from Product p where p.sku = :sku",
        Product.class)
    .setParameter("sku", sku)
    .getSingleResult();
```

If a business rule requires each SKU to have only one product, the database must have a constraint:

```sql
ALTER TABLE products
ADD CONSTRAINT uq_products_sku UNIQUE (sku);
```

`getSingleResult()` only detects whether a query returns more than one result **at query time**. It cannot prevent two concurrent transactions from inserting the same SKU if the database lacks a unique constraint. Query cardinality is an API contract, whereas a uniqueness constraint protects data across all write paths.

## 5. `NoResultException`: The Not-Found Case

`NoResultException` belongs to package `jakarta.persistence`:

```java
import jakarta.persistence.NoResultException;
```

Handling example:

```java
public Product requireBySku(EntityManager em, String sku) {
    try {
        return em.createQuery(
                "select p from Product p where p.sku = :sku",
                Product.class)
            .setParameter("sku", sku)
            .getSingleResult();
    } catch (NoResultException ex) {
        throw new ProductNotFoundException(
            "Product not found for SKU: " + sku, ex);
    }
}
```

`ProductNotFoundException` is a business exception defined by the project. For example:

```java
public class ProductNotFoundException extends RuntimeException {
    public ProductNotFoundException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Translating `NoResultException` into a business error helps the service distinguish "required object does not exist" from other technical failures.

### 5.1. Is "Not Found" Always an Error?

No. It depends on the use case:

- Detail endpoint `GET /products/{id}`: can return HTTP 404 if the ID does not exist.
- Method `requireBySku`: a missing product violates a business precondition.
- Checking whether a SKU already exists before creating: not finding one is a **normal** outcome.
- Product recommendation feature: finding an empty result is normal.

Therefore, provide two distinct service APIs:

```java
Product requireBySku(String sku);        // Must exist; otherwise throw an error.
Optional<Product> findBySku(String sku); // May not exist.
```

Both methods can share the same JPQL, yet **return different business contracts**.

### 5.2. Does `NoResultException` Mark the Transaction Rollback-Only?

According to JPA, a `NoResultException` thrown by `getSingleResult()` **does not automatically mark the current transaction rollback-only**. This allows the application to treat "not found" as a normal control-flow branch.

However, do not conclude that **every query exception** is similarly safe. SQL errors, lock failures, timeouts, and other `PersistenceException`s may affect transaction state depending on the exception type and provider.

In Spring, if the application catches an exception and **rethrows a business runtime exception out of a `@Transactional` method**, the transaction manager may decide to roll back according to Spring's configuration. That is a higher-level transaction framework policy and does not contradict the fact that raw JPA `NoResultException` does not itself mark rollback-only.

## 6. `NonUniqueResultException`: Multiple Results When Only One Is Accepted

`NonUniqueResultException` also belongs to `jakarta.persistence`:

```java
import jakarta.persistence.NonUniqueResultException;
```

Consider a query:

```java
Product product = em.createQuery(
        "select p from Product p " +
        "where lower(p.name) = lower(:name)",
        Product.class)
    .setParameter("name", "Mouse")
    .getSingleResult();
```

Nothing guarantees product names are unique. If two products share the name "Mouse", the query returns multiple results and `getSingleResult()` throws `NonUniqueResultException`.

### 6.1. Do Not Fix It by Arbitrarily Taking the First Element

A dangerous fix:

```java
Product product = em.createQuery(
        "select p from Product p where p.name = :name",
        Product.class)
    .setParameter("name", name)
    .setMaxResults(1)
    .getSingleResult();
```

`setMaxResults(1)` only asks the query to **return at most one result**. It does not prove the data is actually unique. If 500 rows match the condition, the query still returns one row and you lose any way to detect duplicates from that result.

Moreover, without `ORDER BY`, "the first row" has no deterministic meaning.

**If the business requires uniqueness:** place a unique constraint at the right scope and actively detect violating data. **If the business only needs one representative record:** state the selection criterion explicitly—such as newest or cheapest—then use `ORDER BY` and limit to one result.

### 6.2. When Multiple Results Indicate a Data Error

```java
public Product requireUniqueBySku(EntityManager em, String sku) {
    try {
        return em.createQuery(
                "select p from Product p where p.sku = :sku",
                Product.class)
            .setParameter("sku", sku)
            .getSingleResult();
    } catch (NoResultException ex) {
        throw new ProductNotFoundException(
            "Missing SKU: " + sku, ex);
    } catch (NonUniqueResultException ex) {
        throw new IllegalStateException(
            "Duplicate product SKU detected: " + sku, ex);
    }
}
```

`NonUniqueResultException` is a strong signal that the **single-result** assumption is wrong. Causes may include a missing constraint, a query missing a tenant filter condition, a join multiplying rows, or a business rule that genuinely allows multiple entities.

**Never randomly pick one entity** when duplicate data could cause misbilling, wrong permission grants, or attaching an order to the wrong owner.

### 6.3. `NonUniqueResultException` and Transactions

Like `NoResultException`, `NonUniqueResultException` thrown by `getSingleResult()` **does not automatically mark a JPA transaction rollback-only**. However, if the application wraps it into a runtime exception and throws it across a transaction interceptor, the framework may roll back according to policy.

In business systems, non-uniqueness is usually treated as a data error requiring investigation; continuing write operations after detecting duplicates must be carefully evaluated rather than assumed valid just because JPA did not mark rollback-only.

## 7. Flow for Handling 0, 1, and Multiple Results

```mermaid
flowchart TD
    Q["Execute JPQL to find Product by SKU"]
    C{"Required cardinality?"}
    L["0..N: getResultList()"]
    O["0..1: Optional / getSingleResultOrNull / limit 2"]
    E["Exactly 1: getSingleResult()"]
    Z["0 results: empty List"]
    N["N results: List of elements"]
    B{"0, 1, or many?"}
    BN["0: Optional.empty"]
    BO["1: Optional.of"]
    BM["Many: data or logic error"]
    X["NoResultException"]
    Y["Return single result"]
    W["NonUniqueResultException"]
    Q --> C
    C -->|"List"| L
    C -->|"May be absent, but not multiple"| O
    C -->|"Mandatory one"| E
    L --> Z
    L --> N
    O --> B
    B --> BN
    B --> BO
    B --> BM
    E --> X
    E --> Y
    E --> W
```

The flowchart emphasizes **choosing the method based on requirements**, not catching an exception and "fixing" it by discarding data.

A decision table:

| Domain Cardinality | Appropriate Method Signature | Representation |
|---|---|---|
| 0..N | `List<Product> findActive()` | Empty list or populated list |
| 1..N | `List<Product> requireAtLeastOne()` | List; application explicitly checks `isEmpty()` |
| 0..1 | `Optional<Product> findBySku()` | `empty` or one entity |
| Exactly 1 | `Product requireBySku()` | Entity or meaningful error |
| First 1 by deterministic criterion | `Optional<Product> findNewestBy...()` | `ORDER BY` + `setMaxResults(1)`; does not require data uniqueness |
| One aggregate statistic | `long countProducts()` | `COUNT` aggregate |

## 8. Building a Repository Returning `Optional<T>` Without Hiding Duplicates

Java `Optional<T>` fits very well when a method is allowed to return **0 or 1** entity. However, older JPA APIs do not return `Optional` directly from `getSingleResult()`.

There are several approaches. Each has trade-offs.

### 8.1. Approach A: Catch `NoResultException` Specifically

```java
public Optional<Product> findBySku(EntityManager em, String sku) {
    try {
        Product product = em.createQuery(
                "select p from Product p where p.sku = :sku",
                Product.class)
            .setParameter("sku", sku)
            .getSingleResult();

        return Optional.of(product);
    } catch (NoResultException ex) {
        return Optional.empty();
    }
}
```

**Pros:**

- Concise.
- Preserves at-most-one semantics: if multiple results exist, `NonUniqueResultException` is still thrown.
- Fits well when a unique result is expected.

**Cons:** uses an exception for the "not found" branch, which can happen frequently as a normal outcome. Across multiple service layers, this can clutter logging or profiling if the application over-logs every caught exception.

### 8.2. Approach B: `getSingleResultOrNull()` When Supported by the API

In Jakarta Persistence 3.2, `Query`/`TypedQuery` provides `getSingleResultOrNull()`:

```java
public Optional<Product> findBySku(EntityManager em, String sku) {
    Product result = em.createQuery(
            "select p from Product p where p.sku = :sku",
            Product.class)
        .setParameter("sku", sku)
        .getSingleResultOrNull();

    return Optional.ofNullable(result);
}
```

**Semantics:**

- No result: returns `null`.
- Exactly one result: returns the result.
- Multiple results: still throws `NonUniqueResultException`.

This method is not available in all older JPA versions. When running on Jakarta Persistence 3.0/3.1 or `javax.persistence` 2.x, verify the dependency and provider before using it. Do not confuse it with Hibernate/Spring helpers that may have a similar name but a different API.

**Note on scalars:** if the query result itself is `null` (for example `MAX` over an empty set), `getSingleResultOrNull()` does not let the caller distinguish a null scalar row from no row by return value alone. When that distinction is needed, design the query or result wrapper more explicitly.

### 8.3. Approach C: `getResultList()` with Limit 2

To handle 0..1 without relying on a "not found" exception while still **detecting multiple results**, fetch at most **two**:

```java
public Optional<Product> findUniqueBySku(
        EntityManager em, String sku) {

    List<Product> results = em.createQuery(
            "select p from Product p where p.sku = :sku",
            Product.class)
        .setParameter("sku", sku)
        .setMaxResults(2)
        .getResultList();

    if (results.isEmpty()) {
        return Optional.empty();
    }
    if (results.size() > 1) {
        throw new IllegalStateException(
            "More than one product has SKU: " + sku);
    }
    return Optional.of(results.get(0));
}
```

**Why 2 instead of 1?** Because you need to distinguish three cases: 0, 1, and **at least 2**. There is no need to load thousands of rows just to know there are more than one.

Conditions:

- The query must genuinely select entities/values reflecting the cardinality being checked.
- For queries with many-to-many or one-to-many joins, understand `DISTINCT`, multiplicity, and result projection semantics before counting.
- If durable uniqueness is required, a database unique constraint remains the ultimate safeguard.

### 8.4. Which Approach Should You Choose?

| Approach | 0 Results | Multiple Results | Best Fit |
|---|---|---|---|
| `getSingleResult()` + catch `NoResultException` | Catch exception | Throws `NonUniqueResultException` | Older JPA, concise code, preserves duplicate errors |
| `getSingleResultOrNull()` | `null` | Throws `NonUniqueResultException` | Jakarta Persistence versions supporting the method |
| `getResultList()` + `setMaxResults(2)` | Empty list | Explicitly checks `size=2` | 0..1 API with explicit branching and bounded data |
| `getResultList()` + `setMaxResults(1)` | Empty list | **Does not detect duplicates** | Only wants one representative record, no uniqueness requirement |

Depending on team convention, choose one of the first approaches and apply it consistently across repositories.

## 9. When Is `setMaxResults(1)` Reasonable?

In many business cases, "retrieve one element" does **not** mean "only one element exists."

Example: finding the newest product in a category:

```java
List<Product> newest = em.createQuery(
        "select p from Product p " +
        "where p.category.id = :categoryId " +
        "order by p.id desc",
        Product.class)
    .setParameter("categoryId", categoryId)
    .setMaxResults(1)
    .getResultList();

Optional<Product> result = newest.stream().findFirst();
```

Here:

- A category may have many products.
- We **intentionally** pick one according to `id desc`.
- If none exist, the Optional is empty.
- No `NonUniqueResultException` is needed, because multiple products are valid data.

**Distinguish the contract:**

```text
findUniqueBySku(sku)
  -> Domain says SKU must be unique.
  -> Multiple results indicate an error.

findNewestInCategory(categoryId)
  -> Domain allows multiple products.
  -> Select one deterministically via ORDER BY.
```

If "newest" actually depends on creation time, the entity should have a `createdAt` attribute and the query should use `order by p.createdAt desc, p.id desc`. Using `id desc` is only an illustrative criterion, not proof that larger IDs were always created more recently across all generators or imports.

### 9.1. Do Not Use "First Result" Without `ORDER BY`

```java
Product p = em.createQuery(
        "select p from Product p where p.category.id = :id",
        Product.class)
    .setParameter("id", categoryId)
    .setMaxResults(1)
    .getSingleResult();
```

When multiple valid results exist, which row comes first can change with query plans, indexes, data updates, and providers. If order has meaning, always declare it.

### 9.2. Why Not Use `getSingleResult()` on a Limit-1 Query and Treat Data as Unique?

`getSingleResult()` only sees the result set **after the limit is applied**, so it cannot know how many other rows originally matched. If duplicates are a concern, remove the limit, use the `setMaxResults(2)` pattern, or enforce a unique constraint.

## 10. `getResultList()` on Large Datasets: Paginate at the Query Level

`getResultList()` returns the result elements fetched by the query. If a table has 10 million products, calling:

```java
List<Product> all = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();
```

can consume excessive RAM, SQL time, and network bandwidth, instantiate huge numbers of managed entities, and bloat the persistence context. Never load a massive list just to display 20 rows.

### 10.1. Offset Pagination

```java
public List<Product> findPage(
        EntityManager em, int page, int pageSize) {

    if (page < 0 || pageSize < 1 || pageSize > 200) {
        throw new IllegalArgumentException("Invalid page");
    }

    long offset = (long) page * pageSize;
    if (offset > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Offset too large");
    }

    return em.createQuery(
            "select p from Product p " +
            "order by p.name asc, p.id asc",
            Product.class)
        .setFirstResult((int) offset)
        .setMaxResults(pageSize)
        .getResultList();
}
```

JPA provides `setFirstResult(int)` and `setMaxResults(int)`. The provider translates them into the appropriate pagination syntax for the database.

Notes:

- `page` in this example is 0-based.
- `setFirstResult` uses an offset; very deep pages can incur high database cost.
- `ORDER BY` must be stable; add an ID as a tie-breaker.
- Do not arbitrarily paginate a parent using `JOIN FETCH` on a large collection, because SQL joins can multiply rows and force the provider to paginate in memory.

### 10.2. Cursor/Keyset Pagination

When scanning through millions of products by ID:

```java
List<Product> nextPage = em.createQuery(
        "select p from Product p " +
        "where p.id > :afterId " +
        "order by p.id",
        Product.class)
    .setParameter("afterId", lastId)
    .setMaxResults(100)
    .getResultList();
```

This avoids skipping a large offset when an appropriate index exists. However, it does not create an immutable snapshot: records inserted, deleted, or modified with respect to filter criteria during traversal still affect subsequent pages.

### 10.3. `getResultStream()` Does Not Automatically Guarantee Low-Memory Streaming

JPA also offers `getResultStream()` on `Query` in supported versions. However, depending on the provider, the stream may be backed by a fully fetched list or optimized with a cursor. Even when JDBC uses a cursor, managed entities can still accumulate in the persistence context.

To process large datasets controllably, consider paging, DTO projections, short transactions, and deliberate `flush/clear` calls. Do not equate the Java `Stream` API with a guarantee of constant-memory database streaming.

## 11. `COUNT` Queries: No Rows Differs from a Count of Zero

A classic question: "If there are no products, does `getSingleResult()` with `COUNT` throw `NoResultException`?"

For a JPQL aggregate without `GROUP BY`:

```java
Long count = em.createQuery(
        "select count(p) from Product p " +
        "where p.active = true",
        Long.class)
    .getSingleResult();
```

When there are no active products, `count` receives **`0L`**. That is **one aggregate result**, not "no result."

### 11.1. `COUNT` Returns `Long`

```java
Long total = em.createQuery(
    "select count(p) from Product p",
    Long.class
).getSingleResult();
```

Do not cast directly to `Integer` by default:

```java
// Incorrect standard return type for COUNT:
// Integer total = (Integer) query.getSingleResult();
```

When an application API requires `int`, convert only with range checks. For large datasets, `long` is usually more appropriate.

### 11.2. `SUM`, `AVG`, `MIN`, `MAX` Can Return a Null Scalar

Example:

```java
BigDecimal highestPrice = em.createQuery(
        "select max(p.unitPrice) " +
        "from Product p where p.active = true",
        BigDecimal.class)
    .getSingleResult();

if (highestPrice == null) {
    // No matching prices to compute MAX.
}
```

For an empty set, aggregates other than `COUNT` typically return `null` when there are no values to aggregate. The result type of `AVG` is usually `Double` for numeric expressions under JPA rules; verify the exact type for each operation rather than assuming all are `BigDecimal`.

### 11.3. `GROUP BY` Changes Cardinality

```java
List<Object[]> summary = em.createQuery(
        "select p.category.id, count(p) " +
        "from Product p " +
        "where p.active = true " +
        "group by p.category.id",
        Object[].class)
    .getResultList();
```

The result has **one row per group**, so the row count can be 0, 1, or N. If there are no active products, the group list is empty.

Avoid:

```java
Object[] onlyCategory = em.createQuery(
        "select p.category.id, count(p) " +
        "from Product p group by p.category.id",
        Object[].class)
    .getSingleResult();
```

unless business conditions guarantee the query has exactly one group. Otherwise, `NonUniqueResultException` is the expected outcome.

### 11.4. `HAVING` Can Also Filter Out All Groups

```java
List<Object[]> categories = em.createQuery(
        "select p.category.id, count(p) " +
        "from Product p " +
        "group by p.category.id " +
        "having count(p) >= :minCount",
        Object[].class)
    .setParameter("minCount", 10L)
    .getResultList();
```

If no group has at least 10 products, the list is empty. Do not use `getSingleResult()` for grouped summary queries when the domain allows multiple categories.

## 12. Checking Existence Without Loading Entities

To ask "Does any product have SKU X?", you do not always need to load the entire entity or call `COUNT`.

### 12.1. Querying ID Limited to One Element

```java
public boolean existsBySku(EntityManager em, String sku) {
    return !em.createQuery(
            "select p.id from Product p " +
            "where p.sku = :sku",
            Long.class)
        .setParameter("sku", sku)
        .setMaxResults(1)
        .getResultList()
        .isEmpty();
}
```

Meaning:

- The query selects only the ID.
- `setMaxResults(1)` returns at most one ID.
- If there are no results, the list is empty and returns `false`.
- If at least one result exists, it returns `true`.

Here, **duplicate detection is unnecessary**, because the question is simply "does at least one exist?". Even so, if SKU must be unique, the database still needs a constraint.

### 12.2. Using `COUNT` When You Actually Need the Count

```java
boolean exists = em.createQuery(
        "select count(p) from Product p " +
        "where p.sku = :sku",
        Long.class)
    .setParameter("sku", sku)
    .getSingleResult() > 0;
```

This is clear and portable, though depending on data and indexes, the database may have to count all matching rows. For simple existence checks, a query limited to one result can be more efficient.

### 12.3. `EXISTS` in a Subquery

JPQL supports `EXISTS` in conditional expressions, which is especially useful with relationships:

```java
List<Category> categories = em.createQuery(
        "select c from Category c " +
        "where exists (" +
        "  select p.id from Product p " +
        "  where p.category = c and p.active = true" +
        ")",
        Category.class)
    .getResultList();
```

This retrieves categories that have at least one active product. `EXISTS` is a JPQL query predicate; it does not force the application to load all `Product` entities to check.

## 13. Querying by ID: When to Use `EntityManager.find`

If you already know the entity's **primary key**:

```java
Product product = em.find(Product.class, productId);
```

`find` has different semantics from `getSingleResult()`:

- If an entity exists for the ID: returns the managed entity in the context.
- If not found: **returns `null`**.
- There is no concept of "multiple entities with the same primary key" in a table with a proper PK constraint.
- Can leverage the persistence context's identity map and provider caching.

### Comparison Table

| Task | Call Pattern | Not Found | Multiple Results |
|---|---|---|---|
| Lookup by primary key | `em.find(Product.class, id)` | `null` | Not applicable with a valid PK |
| Lookup by unique SKU | JPQL + `getSingleResult()` | `NoResultException` | `NonUniqueResultException` |
| Lookup by name, possibly duplicate | JPQL + `getResultList()` | Empty list | List with multiple elements |
| Pick newest in category | JPQL `ORDER BY` + `setMaxResults(1)` | Empty list | Returns only one by criterion |

For a primary key lookup, `find` is usually cleaner and expresses intent better than writing:

```java
em.createQuery(
    "select p from Product p where p.id = :id", Product.class
).setParameter("id", id).getSingleResult();
```

However, if you need extra filters such as **tenantId**, access permissions, `active` status, or soft-delete conditions in the query, a conditional JPQL query may be required instead of a pure PK `find`.

## 14. Distinguishing "One SQL Row" from "One JPQL Result"

A JPQL query with a join can produce multiple **SQL rows** for the same root entity:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}
```

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o " +
        "join o.lines l " +
        "where l.quantity > :minQty",
        PurchaseOrder.class)
    .setParameter("minQty", 10)
    .getResultList();
```

If an order has three lines matching the condition, the SQL join may contain three rows corresponding to that same order. The Java result and how the provider handles duplicate entity references depend on the query type and `DISTINCT` semantics.

If the business requires each order to appear once:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "join o.lines l " +
        "where l.quantity > :minQty",
        PurchaseOrder.class)
    .setParameter("minQty", 10)
    .getResultList();
```

`DISTINCT` in JPQL deduplicates results according to the semantics of the selected expression. The SQL generated by providers may vary; what matters is the cardinality of the **JPQL result**, not looking at one SQL join and guessing every duplicate in Java.

### 14.1. Why Does `getSingleResult()` on a Join Require Caution?

If a query selects the root entity and joins a collection, a one-to-many relationship can produce multiple SQL rows. Conversely, if a query selects individual children or multiple scalars, one owner having multiple children means **genuinely multiple results**.

Example:

```java
// Can return multiple OrderLines, even though all belong to one order.
OrderLine line = em.createQuery(
        "select l from OrderLine l where l.order.id = :orderId",
        OrderLine.class)
    .setParameter("orderId", orderId)
    .getSingleResult();
```

If an order has multiple lines, `getSingleResult()` is wrong for the "read all lines" use case. That is not a database duplicate bug; the code requested the wrong cardinality.

### 14.2. `DISTINCT` Is Not a Cure for a Missing Unique Constraint

```java
select distinct p from Product p where p.sku = :sku
```

If two `Product` entities have different IDs but share the same SKU, `DISTINCT` **does not merge** them into one entity, because they are two distinct entity results. To guarantee SKU uniqueness, a unique constraint must be enforced.

## 15. Empty Results and `LEFT JOIN`

A confusing cause of "no results" is using `INNER JOIN` when the relationship on the other side is optional.

For example, a product might not have a category assigned yet:

```java
List<Product> products = em.createQuery(
        "select p from Product p join p.category c " +
        "where p.active = true",
        Product.class)
    .getResultList();
```

`JOIN` defaults to an inner join; products without a category will have no corresponding row in the result.

To keep all active products, even when they have no category:

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "left join p.category c " +
        "where p.active = true",
        Product.class)
    .getResultList();
```

However, if you add a condition:

```java
where c.name = :name
```

then products with `c == null` are usually filtered out by the `WHERE` clause, making the outcome effectively behave like an inner join in many cases. If you need to preserve the optional side, design explicit null-handling conditions or use an appropriate join condition syntax.

**Lesson:** when a query unexpectedly returns 0 records, do not just inspect `getResultList/getSingleResult`; re-read all `JOIN` and `WHERE` clauses.

## 16. Using Parameters Properly

### 16.1. Named Parameters

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.name like :pattern and p.active = :active",
        Product.class)
    .setParameter("pattern", "%mouse%")
    .setParameter("active", true)
    .getResultList();
```

Advantages:

- Separates data from JPQL syntax.
- Avoids building queries by concatenating user input.
- With many parameters, meaningful names are easier to read than positions.

Avoid:

```java
String jpql = "select p from Product p where p.sku = '" + sku + "'";
```

Concatenating input directly into JPQL can cause injection vulnerabilities and character escaping bugs.

### 16.2. Positional Parameters

```java
Product product = em.createQuery(
        "select p from Product p where p.sku = ?1",
        Product.class)
    .setParameter(1, sku)
    .getSingleResult();
```

JPQL positional parameters are **1-indexed**. For complex queries, named parameters are usually easier to maintain.

### 16.3. A Null Parameter Is Not the Same as `IS NULL`

To find products without a category:

```java
List<Product> noCategory = em.createQuery(
        "select p from Product p where p.category is null",
        Product.class)
    .getResultList();
```

Do not rely on:

```java
where p.category = :category
```

with `category == null` as a substitute for `IS NULL`; under SQL/JPQL three-valued logic, equality comparison with `NULL` does not behave like ordinary value comparison.

### 16.4. `LIKE` and Pattern Handling

```java
where lower(p.name) like :pattern
```

If you need literal matching on user-entered strings, handle wildcard characters `%` and `_` according to business requirements. Named parameters prevent query syntax injection but **do not automatically escape LIKE wildcards**. Using `ESCAPE` must be designed appropriately for JPQL and your database/provider.

## 17. Difference Between Result Errors and Query Execution Errors

Not every error thrown when calling `getResultList()` or `getSingleResult()` relates to cardinality.

Some exception types:

| Exception | Typical Situation | Appropriate Response |
|---|---|---|
| `NoResultException` | `getSingleResult()` finds nothing | Decide whether "not found" is valid |
| `NonUniqueResultException` | `getSingleResult()` gets multiple results | Check business cardinality, `WHERE` clauses, and unique constraints |
| `IllegalArgumentException` | Wrong parameter name/type or invalid usage | Fix query API usage |
| `QueryTimeoutException` | Query timeout that only rolls back the statement per exception contract | Handle timeout, measure performance, retry if appropriate |
| `LockTimeoutException` | Failed to acquire lock within timeout per exception semantics | Retry or adjust concurrency strategy |
| `PessimisticLockException` | Locking failure requiring transaction rollback | Roll back per policy |
| `PersistenceException` | Other persistence/SQL/provider errors | Check transaction state, roll back, and diagnose |
| `TransactionRequiredException` | Operation requires an active transaction but none exists | Fix transaction boundary |

Exact rollback state details depend on the specific exception, transaction manager, and provider. Never catch every `PersistenceException` and return an empty list:

```java
try {
    return query.getResultList();
} catch (PersistenceException ex) {
    return List.of(); // Dangerous: masks a DB failure as "no data".
}
```

A query failing due to a connection error is **completely different** from a query succeeding with 0 results. Your API must preserve that distinction so the application does not make wrong decisions.

## 18. How Should a Service Return Results?

A repository can provide three groups of methods:

```java
public interface ProductReader {
    List<ProductRow> findActive(int page, int pageSize);

    Optional<Product> findBySku(String sku);

    Product requireBySku(String sku);
}
```

These methods express:

- `findActive`: 0..N results.
- `findBySku`: 0..1 result; absence is a normal state.
- `requireBySku`: must have exactly one result; absence is an error, duplicates indicate a data error.

### 18.1. An Implementation Reusing Query Semantics

```java
public class JpaProductReader {
    private final EntityManager em;

    public JpaProductReader(EntityManager em) {
        this.em = em;
    }

    public Optional<Product> findBySku(String sku) {
        List<Product> rows = em.createQuery(
                "select p from Product p where p.sku = :sku",
                Product.class)
            .setParameter("sku", sku)
            .setMaxResults(2)
            .getResultList();

        if (rows.isEmpty()) {
            return Optional.empty();
        }
        if (rows.size() != 1) {
            throw new IllegalStateException(
                "Duplicate SKU: " + sku);
        }
        return Optional.of(rows.get(0));
    }

    public Product requireBySku(String sku) {
        return findBySku(sku)
            .orElseThrow(() -> new IllegalArgumentException(
                "Unknown SKU: " + sku));
    }
}
```

This example illustrates **data contracts**, excluding transaction management or `EntityManager` lifecycle. In Jakarta EE/Spring applications, the service or container typically owns transactions. If a repository holds an `EntityManager`, ensure its instance scope is appropriate and never share an application-managed `EntityManager` as a multi-threaded singleton.

### 18.2. Should Managed Entities Be Returned Directly from a REST API?

For read APIs, returning a managed entity directly can cause serializers to traverse lazy associations, triggering N+1 queries, circular references, or errors after the context closes. DTO projections are better suited for lists, while detail endpoints should define explicitly which data to return.

For update commands, a service can load a managed entity using `find`/JPQL, verify permissions/tenant ownership, and mutate state inside a transaction. Never expose an entire entity graph beyond the transaction boundary while assuming it remains managed.

## 19. Multi-Tenant Cases: One Result Within What Scope?

In a multi-tenant application, multiple products can have the same `sku` across different tenants:

```text
tenant_id | sku    | product_id
----------+--------+-----------
T1        | KB-100 | 10
T2        | KB-100 | 20
```

The query:

```java
select p from Product p where p.sku = :sku
```

can return **two valid results**, even though each tenant has only one product with that SKU.

If the entity has a `tenantId` attribute, you need:

```java
Product product = em.createQuery(
        "select p from Product p " +
        "where p.tenantId = :tenantId " +
        "and p.sku = :sku",
        Product.class)
    .setParameter("tenantId", tenantId)
    .setParameter("sku", sku)
    .getSingleResult();
```

In the schema, you may need:

```sql
UNIQUE (tenant_id, sku)
```

instead of a global unique constraint on SKU. That is why `NonUniqueResultException` does not automatically prove "corrupt data": sometimes **the query is missing business scope**.

Furthermore, do not blindly trust a tenant ID supplied directly by the client; obtain or verify it from the authentication/authorization context. Both cardinality and data isolation must be designed at the domain and security layers.

## 20. Soft Delete: Queries Missing Conditions Can See Multiple Results

Consider a system with a soft-delete policy:

```text
products:
id=10, sku=KB-100, deleted_at=2026-01-01
id=25, sku=KB-100, deleted_at=NULL
```

If business rules allow only one **active** product per SKU, the query:

```java
select p from Product p where p.sku = :sku
```

can yield two results even though the UI considers only one product current.

The query may need:

```java
select p from Product p
where p.sku = :sku and p.deletedAt is null
```

This snippet assumes the entity has a `deletedAt` attribute. If you use provider-level filters or Hibernate-style `@SQLRestriction`, query semantics also depend on filter configuration.

At the database level, uniqueness for "only one non-soft-deleted row per SKU" can use a unique partial index or an equivalent construct depending on the RDBMS. Do not assume a unique constraint on `(sku, deleted_at)` has the same semantics when `deleted_at` is `NULL` across all databases.

**Lesson:** "exactly one result" is a rule **within the query's filter scope**. Make active/deleted/tenant/version conditions and data variants explicit.

## 21. Spring Data JPA: `List`, `Optional`, and Non-Unique Errors

When using Spring Data JPA, a repository may declare:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    List<Product> findByActiveTrueOrderByNameAsc();

    Optional<Product> findBySku(String sku);

    boolean existsBySku(String sku);

    long countByActiveTrue();
}
```

The return types convey similar meanings:

- `List<Product>`: 0..N.
- `Optional<Product>`: 0..1, returning `Optional.empty()` when absent.
- `boolean`: existence check.
- `long`: count.

If a method returns a single entity or `Optional` while the query yields multiple results, Spring Data/JPA may throw or translate an exception related to **incorrect result size**, rather than silently picking an arbitrary row. The exact exception type may depend on Spring's exception translation mechanism.

To fetch "the first record by criterion":

```java
Optional<Product> findFirstByActiveTrueOrderByIdDesc();
```

This is an ordered **limiting query**, not a claim that only one active product exists in the entire system.

### 21.1. `Page` and `Slice`

A repository may use:

```java
Page<Product> findByActiveTrue(Pageable pageable);
```

or:

```java
Slice<Product> findByActiveTrue(Pageable pageable);
```

`Page` provides total element/page counts and may require a count query. `Slice` focuses on the current page's results and whether a next page exists, often avoiding a total-count query when the UI only uses "Load more."

These are Spring Data-specific APIs, not `EntityManager` method names. When learning JPQL basics, understand `getResultList` and query limits first before applying repository abstractions.

## 22. Concurrency: A Single-Result Query Does Not Lock the Entire Domain

Suppose two transactions simultaneously create a SKU that does not exist yet:

```text
T1: findBySku("KB-100") -> none
T2: findBySku("KB-100") -> none
T1: INSERT Product(sku="KB-100")
T2: INSERT Product(sku="KB-100")
```

If the database has no unique constraint, both can succeed. Calling `getSingleResult()` or `getResultList()` in T1 and T2 does not create exclusivity for the SKU.

To protect data:

1. Declare `UNIQUE(sku)` or `UNIQUE(tenant_id, sku)` at the appropriate scope.
2. Perform the `INSERT` inside a transaction.
3. Handle unique constraint violations properly when a race occurs.
4. Depending on the business case, use appropriate retry, upsert, or locking strategies supported by the DB.

A "check then insert" relying solely on `SELECT` has no atomicity guarantee against duplicates.

### 22.1. Query Results Changing Between Two Calls

```java
Optional<Product> before = findBySku(sku);
// Another transaction executes INSERT/DELETE/UPDATE.
Optional<Product> after = findBySku(sku);
```

Two queries can produce different results depending on isolation level, transaction snapshots, caches, and data state. Within one persistence context, `find` may also return an already-managed entity from the identity map instead of re-reading the latest row.

Never use a single-result check as a substitute for `@Version` optimistic locking or database constraints.

## 23. Read-Only Queries and Transactions

JPQL `SELECT` statements are often permitted outside write transactions in many JPA configurations, but **whether returned entities are managed or detached** depends on the persistence context scope.

- With an open resource-local application-managed `EntityManager`, entities retrieved via `getResultList`/`getSingleResult` can remain managed in that context.
- With a container-managed transaction-scoped `EntityManager` without a JTA transaction, the provider may use a temporary context and returned entities become detached after the call.
- With an extended persistence context, managed state can span multiple interactions.

**Do not equate "the query returned an entity" with "the entity is inside a transaction and guaranteed to be updatable."**

Example:

```java
Product product = query.getSingleResult();
boolean managed = em.contains(product);
```

`em.contains(product)` checks whether the instance belongs to the current context, not whether a transaction is active. When updates are needed, the service should establish an explicit write transaction and appropriate managed state.

### 23.1. Flushing Before a Query

With `FlushModeType.AUTO` inside a transaction, the provider ensures query semantics reflect pending changes that could affect the result. It may flush before `SELECT` or use another equivalent mechanism.

```java
em.getTransaction().begin();
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("99.00"));

List<Product> cheap = em.createQuery(
        "select p from Product p " +
        "where p.unitPrice < :max",
        Product.class)
    .setParameter("max", new BigDecimal("100.00"))
    .getResultList();
```

In `AUTO` mode, the provider handles pending changes in the transaction that affect the query. With `FlushModeType.COMMIT`, the effect of pending changes on a query before commit is undefined under JPA.

### 23.2. Row Counts in a Query May Not Reflect the Latest Global State

`COUNT` and `EXISTS` obey database transaction isolation, snapshots, locking, and visibility rules. A query inside a transaction using an older snapshot may not see rows just committed by another transaction, even if `getSingleResult()` succeeds. Getting one aggregate result does not mean you are seeing an instantaneous global state.

## 24. Exception Handling at the API Boundary

A REST endpoint might want to return:

| Situation | Business / API Behavior |
|---|---|
| Product not found by ID | Return HTTP 404 |
| SKU does not exist during user search | Return empty search results or `Optional.empty()` |
| Two products share a SKU despite schema requiring uniqueness | Server-side data error; trigger operational alert |
| SQL connection failure | HTTP 5xx or monitored infrastructure error |
| User lacks permission to access product | Return 403/404 per security policy without leaking out-of-scope data |

Service example:

```java
public ProductDetails getDetails(Long id) {
    Product product = em.find(Product.class, id);

    if (product == null) {
        throw new ProductNotFoundException(
            "Product with id " + id + " not found", null);
    }

    return new ProductDetails(
        product.getId(),
        product.getSku(),
        product.getName(),
        product.getUnitPrice());
}
```

`ProductDetails` is an application DTO, which could be:

```java
public record ProductDetails(
    Long id,
    String sku,
    String name,
    BigDecimal unitPrice
) {}
```

This example omits the controller or JAX-RS/Spring MVC exception mapper; translating business exceptions into HTTP status codes should be done intentionally at the API boundary.

Do not turn `NonUniqueResultException` into a 404. Having too many results is completely different from having none, and usually requires logging and investigating constraints or query predicates.

## 25. Practical JPQL Query Examples

### 25.1. Active Products Ordered by Ascending Price

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.active = true " +
        "order by p.unitPrice asc, p.id asc",
        Product.class)
    .getResultList();
```

**Cardinality:** 0..N. Use `getResultList()`.

### 25.2. One Product by Unique SKU

```java
Product product = em.createQuery(
        "select p from Product p " +
        "where p.sku = :sku",
        Product.class)
    .setParameter("sku", sku)
    .getSingleResult();
```

**Cardinality:** exactly 1 assuming a unique constraint. Handle `NoResultException`/`NonUniqueResultException` per the service contract.

### 25.3. First Product with the Lowest Price

```java
List<Product> cheapest = em.createQuery(
        "select p from Product p " +
        "where p.active = true " +
        "order by p.unitPrice asc, p.id asc",
        Product.class)
    .setMaxResults(1)
    .getResultList();
```

**Cardinality:** 0..1 in the response, although the database may have many active products. `ORDER BY` deterministically selects which product is picked.

### 25.4. Counting Products in a Category

```java
long count = em.createQuery(
        "select count(p) from Product p " +
        "where p.category.id = :categoryId",
        Long.class)
    .setParameter("categoryId", categoryId)
    .getSingleResult();
```

**Cardinality:** one `Long` scalar; `0` is valid.

### 25.5. Maximum Price of Products in a Category

```java
BigDecimal maxPrice = em.createQuery(
        "select max(p.unitPrice) from Product p " +
        "where p.category.id = :categoryId",
        BigDecimal.class)
    .setParameter("categoryId", categoryId)
    .getSingleResult();
```

**Cardinality:** one aggregate scalar, which may be null if the set is empty.

### 25.6. Categories with at Least 5 Products

```java
List<Object[]> rows = em.createQuery(
        "select p.category.id, count(p) " +
        "from Product p " +
        "group by p.category.id " +
        "having count(p) >= :min",
        Object[].class)
    .setParameter("min", 5L)
    .getResultList();
```

**Cardinality:** 0..N groups. Do not use `getSingleResult()` unless another predicate guarantees a single group.

### 25.7. Searching Products by Partial Name

```java
List<Product> matches = em.createQuery(
        "select p from Product p " +
        "where lower(p.name) like :pattern " +
        "order by p.name, p.id",
        Product.class)
    .setParameter("pattern", "%keyboard%")
    .setMaxResults(50)
    .getResultList();
```

**Cardinality:** multiple valid results; use a list plus an appropriate limit.

### 25.8. Selecting a Record Using a Subquery

```java
List<Product> expensive = em.createQuery(
        "select p from Product p " +
        "where p.unitPrice = (" +
        "  select max(p2.unitPrice) from Product p2" +
        ") " +
        "order by p.id",
        Product.class)
    .getResultList();
```

**Important:** if multiple products share the maximum price, the query returns **multiple products**. The `MAX` subquery only selects **one price value**; it does not guarantee only one entity has that price. Calling `getSingleResult()` can throw `NonUniqueResultException` when there is a tie.

If the business wants a single most expensive product with a tie-breaker rule, use `ORDER BY p.unitPrice DESC, p.id ASC` + `setMaxResults(1)`.

## 26. Common Pitfalls

| Symptom | Cause | Solution |
|---|---|---|
| `NoResultException` when looking up SKU | Query returned no entities | Decide between Optional or a not-found error |
| `NonUniqueResultException` when looking up by name | Name is not a unique key | Return a list or define an order and pick one |
| `getResultList()` returns an empty list | No matching rows or `JOIN`/`WHERE` filters data out | Inspect predicates and handle empty UI state |
| `if (entity == null)` branch never executes | `getSingleResult()` already threw `NoResultException` | Catch the specific exception or use nullable/list API |
| `COUNT` returns 0 but code expects `NoResult` | Confusing aggregates with entity queries | `COUNT` returns a `Long` number |
| `MAX` returns null and code breaks | No values exist to compute max | Handle nullable aggregates |
| Grouped query throws `NonUniqueResultException` | Multiple groups exist | Use `getResultList()` |
| Using `setMaxResults(1)` and ignoring duplicate SKUs | Response limit hides duplicates | Add unique constraint, or fetch up to 2 to detect duplicates |
| List page order shifts inconsistently | Missing stable `ORDER BY` | Sort with a tie-breaker |
| Huge list exhausts heap memory | No pagination or selecting full entities instead of DTOs | Add paging / DTO projections |
| JPQL "finds nothing" even though raw SQL has rows | Wrong entity/attribute name, `JOIN`, soft delete, tenant filter | Review mappings and query predicates |
| Just-modified entity not reflected in results | Flush mode / transaction / context semantics | Understand `AUTO`/`COMMIT` and context scope |
| Query with `p.id = :id` behaves differently from `find` | Query has extra filters/joins or different context/cache behavior | Compare exact criteria and scope |
| App treats database errors as an empty list | Catching `PersistenceException` too broadly | Distinguish empty query success from infrastructure failure |
| Duplicates created between two product-creation requests | Check-via-SELECT only, missing constraint | Add DB unique constraint and handle race conditions |
| Constructor projection fails at runtime | Wrong DTO class name, constructor, or argument types | Align `select new ...` with DTO constructor |

### 26.1. Wrong: Calling `getSingleResult()` for a List Query

```java
Product product = em.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getSingleResult();
```

If multiple active products exist, an exception is expected. Change this to `getResultList()`.

### 26.2. Wrong: Treating Any Generic Exception as "Not Found"

```java
try {
    return query.getSingleResult();
} catch (Exception ex) {
    return null;
}
```

This hides `NonUniqueResultException`, query timeouts, database outages, and many other failures. Only handle exceptions **expected by the business logic**, such as `NoResultException` when "not found" is genuinely permitted.

### 26.3. Wrong: Calling `getResultList().get(0)` Without Checking

```java
Product product = query.getResultList().get(0);
```

When the list is empty, Java throws `IndexOutOfBoundsException`. If you need an `Optional`, check `isEmpty()` first; if you need exactly one, use clear cardinality-checking APIs and logic.

### 26.4. Wrong: Using `setMaxResults(1)` and Calling It "Unique"

```java
List<Product> result = em.createQuery(
        "select p from Product p where p.sku = :sku",
        Product.class)
    .setParameter("sku", sku)
    .setMaxResults(1)
    .getResultList();
```

This only means "fetch at most one." If the domain requires a unique SKU, add a unique constraint or at least detect multiple results in the repository.

### 26.5. Wrong: Using `getSingleResult()` for All Aggregate Queries

```java
Object[] group = em.createQuery(
    "select p.category.id, count(p) " +
    "from Product p group by p.category.id",
    Object[].class
).getSingleResult();
```

Aggregations with `GROUP BY` can return multiple groups. Choose `getResultList()` or add a filter restricting to one group if the business genuinely requires it.

## 27. Hands-On Exercises

### Exercise 1 — Empty List

Write a JPQL query to retrieve active products priced at most 100:

```java
select p from Product p
where p.active = true and p.unitPrice <= :maxPrice
order by p.unitPrice, p.id
```

**Requirements:** use `getResultList()`, handle empty results cleanly, return a suitable DTO for the UI, and do not throw `NoResultException` merely because no rows matched.

### Exercise 2 — Looking Up SKU with a 0..1 Contract

Implement `Optional<Product> findBySku(String sku)` in two ways:

1. `getSingleResult()`, catching `NoResultException` specifically.
2. `getResultList()` + `setMaxResults(2)`.

**Requirements:** do not silently ignore duplicates; compare the outcomes for 0, 1, and 2 products.

### Exercise 3 — Failure Caused by `getSingleResult()`

Given data:

```text
id   name       sku
10   Mouse      M-10
11   Mouse      M-11
12   Keyboard   K-12
```

Execute:

```java
select p from Product p where p.name = 'Mouse'
```

**Questions:** what happens when calling `getSingleResult()`? If the user needs **all** products named Mouse, which method is correct? If only the product with the smallest ID is needed, how should the query and limit be written?

**Hint:** multiple results are valid by name, so use `getResultList()`. To pick one by ID, use `order by p.id asc` and `setMaxResults(1)`.

### Exercise 4 — `COUNT` and `MAX` on an Empty Table

Write two queries:

```java
select count(p) from Product p
select max(p.unitPrice) from Product p
```

**Requirements:** predict the results when the `products` table has no rows. Explain why `COUNT` returns 0 and `MAX` can return null instead of both throwing `NoResultException`.

### Exercise 5 — `GROUP BY` with Multiple Groups

Write a query counting products in each category:

```java
select p.category.id, count(p)
from Product p
group by p.category.id
```

**Requirements:** use `getResultList()`, represent each group with a DTO, and handle an empty list of groups. Explain why `getSingleResult()` is inappropriate if multiple categories exist.

### Exercise 6 — Multi-Tenant SKU

A database allows the same SKU across two tenants. Add `tenantId` to the entity and a unique constraint on `(tenant_id, sku)`.

**Requirements:** write a query returning at most one product **in the current tenant**; handle 0..1, restrict authorization scope, and demonstrate why omitting `tenantId` can throw `NonUniqueResultException` even with valid data.

### Exercise 7 — Paginated Listing

Write a repository method taking `page` and `pageSize` to fetch active products ordered by `unitPrice ASC, id ASC`.

**Requirements:** validate parameters, use `setFirstResult`/`setMaxResults`, return an empty list when the page is out of range, and never load all products and call `subList` in Java.

### Exercise 8 — Existence and Uniqueness

Write `existsBySku(sku)` fetching at most one ID. Then explain why this method still returns `true` when two products share the same SKU, and why a database unique constraint is needed even when `existsBySku` is called before `INSERT`.

## 28. Self-Check Questions

**1. What does `getResultList()` return when there are no results?**

An empty list; it does not throw `NoResultException` just because there are no rows.

**2. Which exception does `getSingleResult()` throw when there are no results?**

`NoResultException`.

**3. Which exception does `getSingleResult()` throw when there are multiple results?**

`NonUniqueResultException`.

**4. Should you use `if (result == null)` after `getSingleResult()` to handle a missing entity?**

No. For an entity query returning 0 results, the method has already thrown `NoResultException`. A null scalar aggregate is a different situation.

**5. Why does `COUNT` usually return 0 instead of throwing `NoResultException`?**

Because an aggregate `COUNT` without `GROUP BY` returns a single count result, even when the dataset is empty.

**6. What can `MAX` return on an empty set?**

A scalar `null`, which is not necessarily "no result" under `getSingleResult()` semantics.

**7. When using `GROUP BY`, can you use `getSingleResult()`?**

Only if the query predicates genuinely guarantee exactly one group. Normally the number of groups is 0..N, so use `getResultList()`.

**8. Does `setMaxResults(1)` guarantee unique data?**

No. It only caps the returned results and can hide duplicate records.

**9. Why is `setMaxResults(2)` useful when querying for 0..1?**

Because it is enough to distinguish 0, 1, and **at least two** results without loading everything.

**10. What is the difference between `findBySku` and `findNewestByCategory`?**

`findBySku` may enforce domain uniqueness; `findNewestByCategory` intentionally picks one ordered item from a potentially multi-element set.

**11. What does `em.find(Product.class, id)` do if the ID does not exist?**

Returns `null`; it does not throw `NoResultException` in normal not-found lookups.

**12. What advantage does `TypedQuery<Product>` have over raw `Query`?**

It expresses and checks the result type at compile time, reducing unnecessary casts.

**13. Do `getResultList()` results have a default order?**

There is no guarantee of stable ordering unless `ORDER BY` is declared.

**14. Does `DISTINCT` replace a unique constraint on SKU?**

No. Two entities with different IDs and the same SKU remain two distinct entities.

**15. Why can using `getSingleResult()` on a collection join query be dangerous?**

Because the query may actually return multiple results; you must understand the select expression, join multiplicity, and `DISTINCT`.

**16. Does `NoResultException` automatically mark a JPA transaction rollback-only?**

No, according to the semantics of this exception; however, a transaction framework may roll back if an exception propagates outward under its policy.

**17. Is `getSingleResultOrNull()` available in every JPA version?**

No. It belongs to newer Jakarta Persistence; verify your dependency and version before using it.

**18. Why shouldn't you catch every `PersistenceException` and return an empty list?**

Because connection errors, timeouts, or broken SQL are not valid queries returning no data.

**19. If multiple users create a SKU concurrently, is an existence `SELECT` enough to prevent duplicates?**

No. You need a database unique constraint and concurrent-write handling.

**20. When you only need to know whether data exists, why is querying at most one ID usually better than loading the entity?**

Because it reduces returned data, avoids instantiating managed entities, and avoids counting the entire dataset.

## 29. Pre-API Decision Checklist

Before writing `getResultList()` or `getSingleResult()`, determine:

1. **How many results does the domain allow?** 0..N, 0..1, or exactly 1?
2. **Is having no results normal or an error?** List/Optional or a business exception?
3. **Are multiple results normal or an error?** Return a list, pick one in order, or report a uniqueness violation?
4. **Does the database have a uniqueness constraint at the right scope?** Global SKU, per-tenant SKU, or active SKU?
5. **Does the query select an entity, scalar, or DTO?** The `TypedQuery` type must match.
6. **Does the query use `JOIN`, `DISTINCT`, `GROUP BY`, or aggregates?** These change cardinality.
7. **Is there a deterministic `ORDER BY`?** Required when paginating or picking "first."
8. **Should the data volume be bounded?** `setMaxResults`, paging, or projections.
9. **Are execution failures distinguished from empty results?** Do not catch exceptions too broadly.
10. **How are transactions, context, and concurrency handled?** Queries do not replace constraints or locking.

These are questions about **query and data contracts**, not merely syntax choices.

## 30. Summary

JPQL offers simple ways to read results that carry very different meanings:

- **`getResultList()`** is the right choice for queries with **0 to many** results. When empty, you get an empty list and handle it as normal data.
- **`getSingleResult()`** expresses the requirement for **exactly one result**. It throws `NoResultException` when none exist and `NonUniqueResultException` when multiple exist.
- **`getSingleResultOrNull()`**, when supported by the Jakarta Persistence version, returns `null` when no results exist while still throwing an error on multiple results. In older APIs, catch `NoResultException` or fetch at most two results.
- **`setMaxResults(1)` does not prove uniqueness**; it only caps output to one result. To detect duplicates while bounding data, use `setMaxResults(2)` or rely on single-result APIs.
- **`COUNT`/`MAX` and `GROUP BY` have their own cardinality:** `COUNT` on an empty set returns 0; other aggregates can return a null scalar; `GROUP BY` can produce 0..N groups.
- **Business contracts and database constraints** define what is "unique." `getSingleResult()` does not replace `UNIQUE`, and existence checks do not eliminate race conditions during concurrent writes.
- **Pagination, DTO projections, and `ORDER BY`** should be designed from the start when data is large or the UI requires stable ordering.

**Final principle:** do not ask "which method gets the data?" before asking "how many results are valid, and what should the application do if cardinality differs from expectations?". Answering that question clearly makes choosing `getResultList()`, `getSingleResult()`, or an `Optional` API accurate, testable, and less error-prone.
