# Using ParameterExpression to Separate Structure and Values in Criteria API

In **Jakarta Persistence (JPA)**, Criteria API lets you construct queries using Java objects instead of writing the entire JPQL query as a string. A query typically consists of two parts with distinct roles:

1. **Query structure:** which entity is read, which relationships are joined, which fields are filtered, whether predicates combine with `AND` or `OR`, and whether results are sorted and aggregated.
2. **Input values:** the category code, price threshold, status, time range, or ID needed by a specific execution.

**`ParameterExpression<T>`** is the standard Criteria API mechanism for representing a **typed value placeholder** in the query tree. Instead of baking `"ACTIVE"` or `100000` directly into a condition expression, you create a parameter while building the query and bind its value at execution time:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq = cb.createQuery(Product.class);
Root<Product> product = cq.from(Product.class);

ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");

cq.select(product)
  .where(
      cb.greaterThanOrEqualTo(
          product.<BigDecimal>get("price"),
          minPrice
      )
  );

TypedQuery<Product> query = em.createQuery(cq);
query.setParameter(minPrice, new BigDecimal("100000.00"));

List<Product> results = query.getResultList();
```

The **`price >= :minPrice`** structure is built using Criteria API. The value **100000.00** is supplied only when executing the query. You can run the same query structure with `200000.00`, `500000.00`, or another price without rebuilding the condition via string manipulation.

This lesson progresses from concepts to typed Java examples, dynamic filtering, temporal parameters, enums, `LIKE`, `IN`, joins, aggregates, bulk updates/deletes, and common pitfalls.

> **Key takeaway:** `ParameterExpression<T>` represents **data values**, not entity names, field names, sort directions, operators, or arbitrary JPQL fragments. Query structure is determined by the application; values are supplied separately via `setParameter(...)`.

## 1. Why separate structure and values?

Suppose you have a product search feature:

- Category: `"keyboard"`.
- Minimum price: `100000.00`.
- Status: `ACTIVE`.
- Name contains: `"wireless"`.

The logical structure of the query is:

```text
SELECT Product
FROM Product
JOIN Category
WHERE Category.slug = ?
  AND Product.price >= ?
  AND Product.status = ?
  AND LOWER(Product.name) LIKE ?
ORDER BY Product.price ASC
```

The question marks represent **input data that varies per request**.

If you embed data directly into string-based structure:

```java
String jpql =
    "SELECT p FROM Product p WHERE p.name = '" +
    userInput + "'";
```

code can suffer from character-escaping bugs, poor query reusability, and JPQL injection risks when accepting untrusted external strings.

With Criteria API, you represent structure using objects:

```java
Root<Product> p = cq.from(Product.class);

ParameterExpression<String> nameParam =
    cb.parameter(String.class, "name");

cq.where(cb.equal(p.get("name"), nameParam));
```

Then supply the value:

```java
em.createQuery(cq)
    .setParameter(nameParam, userInput)
    .getResultList();
```

The JPA provider controls how the query is translated to SQL and binds values through parameterized query mechanisms. A value will not be interpreted as a JPQL expression fragment merely because it contains quotes, parentheses, or SQL keywords.

### 1.1. Illustrating the two layers of responsibility

```text
         QUERY BUILDING PHASE
  +-----------------------------------+
  | CriteriaBuilder                   |
  | CriteriaQuery<Product>            |
  | Root<Product>                     |
  | Predicate                         |
  | ParameterExpression<BigDecimal>   |
  +-----------------------------------+
                   |
                   | stable structure
                   v
  WHERE product.price >= :minPrice
                   |
                   v
           EXECUTION PHASE
  +-----------------------------------+
  | TypedQuery<Product>               |
  | setParameter(minPrice, 100000)    |
  | getResultList()                   |
  +-----------------------------------+
                   |
                   v
           SQL + bind values
                   |
                   v
                Database
```

This separation provides:

- **Cleaner control over input data:** values are bound via the API instead of string concatenation.
- **Explicit data types:** `ParameterExpression<BigDecimal>` is distinct from `ParameterExpression<String>`.
- **Reusable query-building logic:** swap values without altering predicate expressions.
- **Cleaner dynamic filtering:** structure adapts to enabled filters while filter values remain separately bound.
- **Opportunities for query plan caching:** executions sharing the same query shape may be reused by the provider/database, though never unconditionally guaranteed on every system.

## 2. Data model used in this lesson

We use a simple product catalog system with two entities:

- `Category`: product category with `id`, `slug`, and display name.
- `Product`: product with name, price, stock quantity, status, creation timestamp, and a `Category` reference.

Diagram:

```text
+-------------------------+
| Category                |
|-------------------------|
| id                      |
| slug                    |
| displayName             |
+-------------------------+
            1
            |
            | @ManyToOne from Product
            |
            *
+-------------------------+
| Product                 |
|-------------------------|
| id                      |
| name                    |
| price                   |
| stockQuantity           |
| status                  |
| createdAt               |
| version                 |
| category                |
+-------------------------+
```

### 2.1. Relational schema

PostgreSQL example:

```sql
CREATE TABLE categories (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    slug VARCHAR(80) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    category_id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_product_category
        FOREIGN KEY (category_id) REFERENCES categories(id),
    CONSTRAINT ck_product_price
        CHECK (price >= 0),
    CONSTRAINT ck_product_stock
        CHECK (stock_quantity >= 0)
);
```

Sample data:

**Categories**

| id | slug | display_name |
| ---: | --- | --- |
| 10 | keyboard | Keyboard |
| 20 | mouse | Mouse |
| 30 | monitor | Monitor |

**Products**

| id | name | category_id | price | stock_quantity | status |
| ---: | --- | ---: | ---: | ---: | --- |
| 101 | Wireless Keyboard | 10 | 450000.00 | 20 | ACTIVE |
| 102 | Mechanical Keyboard | 10 | 1500000.00 | 0 | ACTIVE |
| 103 | Wireless Mouse | 20 | 230000.00 | 12 | ACTIVE |
| 104 | Gaming Mouse | 20 | 780000.00 | 3 | INACTIVE |
| 105 | 27-inch Monitor | 30 | 4200000.00 | 8 | ACTIVE |

Query examples assume data has been persisted/committed and no concurrent transaction modifies rows while describing results.

### 2.2. Status enum

```java
package com.example.catalog;

public enum ProductStatus {
    ACTIVE,
    INACTIVE,
    DISCONTINUED
}
```

Using a Java enum prevents uncontrolled status strings. JPA maps the enum according to the entity's `@Enumerated` annotation.

### 2.3. Category entity

```java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String slug;

    @Column(
        name = "display_name",
        nullable = false,
        length = 120
    )
    private String displayName;

    protected Category() {
        // JPA constructor.
    }

    public Category(String slug, String displayName) {
        this.slug = slug;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getSlug() { return slug; }
    public String getDisplayName() { return displayName; }
}
```

### 2.4. Product entity

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ProductStatus status;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Version
    @Column(nullable = false)
    private Long version;

    protected Product() {
    }

    public Product(
            Category category,
            String name,
            BigDecimal price,
            int stockQuantity,
            ProductStatus status,
            LocalDateTime createdAt) {
        this.category = category;
        this.name = name;
        this.price = price;
        this.stockQuantity = stockQuantity;
        this.status = status;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public Category getCategory() { return category; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public int getStockQuantity() { return stockQuantity; }
    public ProductStatus getStatus() { return status; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public Long getVersion() { return version; }
}
```

Java examples in this lesson use `jakarta.persistence.*` (Jakarta Persistence). In legacy applications using `javax.persistence.*`, import namespaces and runtime environments must be adjusted accordingly.

## 3. Core components of Criteria API

A basic Criteria query uses:

| Component | Role |
| --- | --- |
| `CriteriaBuilder` | Factory for `CriteriaQuery`, `Predicate`, `ParameterExpression`, and other expressions. |
| `CriteriaQuery<T>` | Represents a SELECT query structure returning type `T`. |
| `Root<T>` | Root entity in the FROM clause. |
| `Path<T>` | Path to a mapped attribute. |
| `Join<X,Y>` | Represents a relationship join from entity `X` to `Y`. |
| `Predicate` | Conditional expression in WHERE, HAVING, or ON. |
| `ParameterExpression<T>` | Typed placeholder for a value bound at execution time. |
| `TypedQuery<T>` | Executable query created from `CriteriaQuery` supporting parameter binding, pagination, and execution. |

An example without an explicit parameter:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Product> cq =
    cb.createQuery(Product.class);

Root<Product> root = cq.from(Product.class);

cq.select(root)
  .where(cb.equal(root.get("status"), ProductStatus.ACTIVE));

List<Product> products =
    em.createQuery(cq).getResultList();
```

This example constructs an equality predicate with the Java value `ProductStatus.ACTIVE` passed directly to `cb.equal`.

If the application wants to **reuse the same structure across multiple statuses**, you can substitute `ParameterExpression<ProductStatus>`:

```java
ParameterExpression<ProductStatus> statusParam =
    cb.parameter(ProductStatus.class, "status");

cq.select(root)
  .where(cb.equal(root.get("status"), statusParam));

TypedQuery<Product> query = em.createQuery(cq);

query.setParameter(statusParam, ProductStatus.ACTIVE);

List<Product> activeProducts = query.getResultList();
```

**Not every Java value passed to `CriteriaBuilder` is unsafe or becomes raw SQL.** `cb.equal(path, value)` is still a typed API and providers handle values safely. The distinct benefit of `ParameterExpression` is **explicitly representing a placeholder separated from query structure**, deferring value binding to execution time and facilitating logic reuse.

## 4. Creating ParameterExpression<T>

The primary factory method:

```java
<T> ParameterExpression<T> parameter(Class<T> paramClass, String name)
```

Examples:

```java
ParameterExpression<String> nameParam =
    cb.parameter(String.class, "name");

ParameterExpression<BigDecimal> priceParam =
    cb.parameter(BigDecimal.class, "price");

ParameterExpression<Long> productIdParam =
    cb.parameter(Long.class, "productId");

ParameterExpression<ProductStatus> statusParam =
    cb.parameter(ProductStatus.class, "status");

ParameterExpression<LocalDateTime> createdAfterParam =
    cb.parameter(LocalDateTime.class, "createdAfter");
```

Each parameter holds key metadata:

1. **Value type `T`**, such as `BigDecimal` or `ProductStatus`.
2. **Parameter name** if supplied, such as `"minPrice"`.
3. **Position in the query structure** where the parameter is referenced.

A `ParameterExpression<T>` is a typed expression in Criteria API and also serves as query parameter metadata. When creating it, you **have not yet supplied a value**.

### 4.1. Named parameters

```java
ParameterExpression<String> categorySlug =
    cb.parameter(String.class, "categorySlug");
```

Conceptually, this corresponds to the named parameter `:categorySlug` in JPQL:

```jpql
SELECT p
FROM Product p
JOIN p.category c
WHERE c.slug = :categorySlug
```

In Criteria API, however, instead of typing `:categorySlug` inside a string, you pass the parameter object itself into the expression:

```java
cq.where(cb.equal(category.get("slug"), categorySlug));
```

### 4.2. Unnamed parameters

`CriteriaBuilder` also has an overload:

```java
ParameterExpression<BigDecimal> price =
    cb.parameter(BigDecimal.class);
```

This creates an **unnamed parameter**. When using this form, keep a reference to the object for binding:

```java
TypedQuery<Product> query = em.createQuery(cq);
query.setParameter(price, new BigDecimal("500000.00"));
```

Do not guess positional numbers `1` or `2` and call `setParameter(1, ...)` for unnamed Criteria parameters: how a provider renders unnamed parameters in SQL does not mean the application defined a stable JPQL positional parameter.

### 4.3. Named vs unnamed parameters: which to choose?

| Option | Advantages | Points to note |
| --- | --- | --- |
| `cb.parameter(T.class, "name")` | Readable; can bind by name or by object reference when appropriate. | Names must remain consistent; avoid duplicate names or type mismatches. |
| `cb.parameter(T.class)` | No need to manage string names. | Must retain the `ParameterExpression<T>` reference to bind; never assume positional indices. |

With many dynamic filters, **semantically named** parameters make reading and diagnostics easier, while binding by object reference remains the safest controlled choice.

## 5. Placing ParameterExpression inside a Predicate

Suppose you look up products priced at least `:minPrice`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Product> cq =
    cb.createQuery(Product.class);

Root<Product> p = cq.from(Product.class);

ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");

Predicate priceCondition = cb.greaterThanOrEqualTo(
    p.<BigDecimal>get("price"),
    minPrice
);

cq.select(p).where(priceCondition);
```

Here:

- `p.<BigDecimal>get("price")` is a `Path<BigDecimal>`.
- `minPrice` is a `ParameterExpression<BigDecimal>`.
- `cb.greaterThanOrEqualTo(...)` combines two expressions over a comparable domain.
- `cq.where(...)` attaches the predicate to the query structure.

**No concrete price has been bound** while constructing the predicate.

Execution:

```java
TypedQuery<Product> query = em.createQuery(cq);

query.setParameter(
    minPrice,
    new BigDecimal("500000.00")
);

List<Product> results = query.getResultList();
```

Against the sample dataset, the products priced 500000.00 or higher are #102, #104, and #105, assuming no extra conditions.

### 5.1. Why write `<BigDecimal>get("price")`?

`Path.get(String)` returns a path based on the attribute name. When calling generic overloads on `CriteriaBuilder`, you can specify the type witness:

```java
p.<BigDecimal>get("price")
```

so the compiler knows the argument is a `BigDecimal` expression.

If the project uses the **JPA static metamodel**, you can write:

```java
p.get(Product_.price)
```

to enable compile-time checks on attribute names. `Product_` must be generated by an annotation processor; it does not exist automatically in a Java project lacking metamodel generation setup.

Whether using string-based paths or the metamodel, `ParameterExpression<BigDecimal>` still separates **values** from **structure**.

## 6. Binding values with TypedQuery.setParameter()

Once `em.createQuery(cq)` returns `TypedQuery<Product>`, you bind parameter values.

### 6.1. Binding by the ParameterExpression object itself

```java
query.setParameter(minPrice, new BigDecimal("100000.00"));
```

This is very clear because `minPrice` is the exact placeholder object used while building the query.

General signature:

```java
query.setParameter(Parameter<T> parameter, T value);
```

`ParameterExpression<T>` can be passed directly to the overload accepting `Parameter<T>`.

### 6.2. Binding by name

If you created a named parameter:

```java
ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");
```

you can bind using the declared name:

```java
query.setParameter(
    "minPrice",
    new BigDecimal("100000.00")
);
```

However, if a name changes in the query tree, a string `"minPrice"` elsewhere might be missed. Thus, **binding by parameter reference** reduces typo risks.

### 6.3. Do not include a colon in the name

When creating:

```java
cb.parameter(BigDecimal.class, "minPrice");
```

the parameter name is `"minPrice"`, **not `":minPrice"`**.

The `:minPrice` syntax is how JPQL text denotes a named parameter; the name passed to `CriteriaBuilder`/`setParameter` is purely the logical name.

### 6.4. Parameter name need not match field name

You can name it:

```java
ParameterExpression<BigDecimal> threshold =
    cb.parameter(BigDecimal.class, "threshold");
```

and use:

```java
cb.greaterThanOrEqualTo(
    p.<BigDecimal>get("price"),
    threshold
);
```

`"threshold"` does not have to match the `"price"` field name. It describes the **role of the value**, while `get("price")` identifies the **queried attribute**.

## 7. Complete example: finding products by category and price

Here is a small end-to-end example suitable for a Java SE service using a `RESOURCE_LOCAL` `EntityManagerFactory`.

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Root;

public final class ProductSearchService {
    private final EntityManagerFactory factory;

    public ProductSearchService(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public List<Product> findByCategoryAndMinimumPrice(
            String categorySlug,
            BigDecimal minimumPrice) {

        EntityManager em = factory.createEntityManager();
        try {
            CriteriaBuilder cb = em.getCriteriaBuilder();
            CriteriaQuery<Product> cq =
                cb.createQuery(Product.class);

            Root<Product> p = cq.from(Product.class);
            Join<Product, Category> c =
                p.join("category", JoinType.INNER);

            ParameterExpression<String> slugParam =
                cb.parameter(String.class, "categorySlug");

            ParameterExpression<BigDecimal> minParam =
                cb.parameter(BigDecimal.class, "minimumPrice");

            cq.select(p)
              .where(
                  cb.and(
                      cb.equal(
                          c.<String>get("slug"),
                          slugParam
                      ),
                      cb.greaterThanOrEqualTo(
                          p.<BigDecimal>get("price"),
                          minParam
                      )
                  )
              )
              .orderBy(
                  cb.asc(p.get("price")),
                  cb.asc(p.get("id"))
              );

            TypedQuery<Product> query = em.createQuery(cq);
            query.setParameter(slugParam, categorySlug);
            query.setParameter(minParam, minimumPrice);

            return query.getResultList();
        } finally {
            em.close();
        }
    }
}
```

Calling it:

```java
List<Product> keyboards = service
    .findByCategoryAndMinimumPrice(
        "keyboard",
        new BigDecimal("400000.00")
    );
```

In the sample data, the two keyboard products priced at least 400000.00 are #101 and #102, sorted by ascending price.

### 7.1. Equivalent JPQL query

```jpql
SELECT p
FROM Product p
JOIN p.category c
WHERE c.slug = :categorySlug
  AND p.price >= :minimumPrice
ORDER BY p.price ASC, p.id ASC
```

Criteria API is more verbose, yet the structure can be assembled dynamically by application logic, compose multiple predicates, and retain explicit typed parameter references.

### 7.2. Illustrative SQL

The JPA provider might emit SQL similar to:

```sql
SELECT p.id, p.category_id, p.name, p.price,
       p.stock_quantity, p.status, p.created_at,
       p.version
FROM products p
JOIN categories c ON c.id = p.category_id
WHERE c.slug = ?
  AND p.price >= ?
ORDER BY p.price ASC, p.id ASC;
```

The two values `"keyboard"` and `400000.00` are bound separately. Placeholder syntax, SQL dialect, column projection, and exact binding mechanics are determined by the provider and driver.

**Do not assume the provider will always emit this exact SQL string.** What matters is query semantics and keeping parameters supplied separately.

### 7.3. Opening EntityManager only for execution

In the example, each invocation opens and closes an `EntityManager`. `EntityManagerFactory` may be shared as an application-wide resource; `EntityManager` must never be shared arbitrarily across threads.

SELECT queries may run without an explicit transaction in some configurations, yet if results require a consistent snapshot or participate in read-write workflows, transaction boundaries must be designed appropriately. `ParameterExpression` does not control transactions.

## 8. Reusing a query structure with multiple value sets

Suppose the application runs the same filter:

```text
category.slug = :slug
AND product.price >= :minPrice
```

for two requests:

- Request A: `slug = "keyboard"`, `minPrice = 100000`.
- Request B: `slug = "mouse"`, `minPrice = 200000`.

There is no need to reconstruct queries by splicing values into `WHERE` strings.

You can build two `TypedQuery` instances from the same completed Criteria structure:

```java
TypedQuery<Product> queryA = em.createQuery(cq);
queryA.setParameter(slugParam, "keyboard");
queryA.setParameter(
    minParam,
    new BigDecimal("100000.00")
);

List<Product> first = queryA.getResultList();

TypedQuery<Product> queryB = em.createQuery(cq);
queryB.setParameter(slugParam, "mouse");
queryB.setParameter(
    minParam,
    new BigDecimal("200000.00")
);

List<Product> second = queryB.getResultList();
```

Here `cq`, `slugParam`, and `minParam` were created during the same query-building phase. The structure stays fixed; **two separate `TypedQuery` instances** carry distinct parameter bindings.

### 8.1. Can a single TypedQuery rebind values?

Within a single unit of work, an application can also rebind parameters before executing again:

```java
TypedQuery<Product> query = em.createQuery(cq);

query.setParameter(slugParam, "keyboard");
query.setParameter(
    minParam,
    new BigDecimal("100000.00")
);
List<Product> first = query.getResultList();

query.setParameter(slugParam, "mouse");
query.setParameter(
    minParam,
    new BigDecimal("200000.00")
);
List<Product> second = query.getResultList();
```

However, do not share the same `TypedQuery` across requests or threads. A `TypedQuery` holds **mutable state** such as parameter bindings, result bounds, and hints.

To reuse construction logic across requests, keep **the query builder** in a factory/helper while having each request obtain its own `EntityManager`/`TypedQuery` and bindings within an appropriate lifecycle scope.

### 8.2. Do not mutate a CriteriaQuery tree shared across threads

`CriteriaQuery` provides mutating methods like `where()`, `select()`, and `orderBy()`. Never treat a mutable `CriteriaQuery` instance as safe for concurrent modification across threads.

A clean approach:

1. Write a method creating the `CriteriaQuery` and its `ParameterExpression`s.
2. Have each request invoke that method or read an immutable completed structure within a controlled scope.
3. Have each request create its own `TypedQuery` from its `EntityManager`.
4. Bind values independently.
5. Never mutate the query structure once execution begins where stability is expected.

## 9. Named ParameterExpressions and consistency

In Criteria API, a parameter name identifies a logical binding. When handling distinct values, create parameters with distinct names:

```java
ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");

ParameterExpression<BigDecimal> maxPrice =
    cb.parameter(BigDecimal.class, "maxPrice");
```

Avoid creating two parameters with **the same name but different meanings or types**:

```java
// Avoid: same name "amount" for two different concepts.
ParameterExpression<BigDecimal> first =
    cb.parameter(BigDecimal.class, "amount");

ParameterExpression<Integer> second =
    cb.parameter(Integer.class, "amount");
```

This causes ambiguity or errors when the provider resolves query parameters.

### 9.1. Reusing one parameter in multiple places

If conditions share the **same logical value**, reuse the same parameter object in multiple positions:

```java
ParameterExpression<String> keyword =
    cb.parameter(String.class, "keyword");

Predicate nameMatches =
    cb.like(cb.lower(p.<String>get("name")), keyword);

Predicate categoryMatches =
    cb.like(cb.lower(c.<String>get("displayName")), keyword);

cq.where(cb.or(nameMatches, categoryMatches));
```

Then bind **once**:

```java
query.setParameter(keyword, "%wireless%");
```

Both predicates share the same `LIKE` pattern. Reuse the exact `ParameterExpression` instance when the same value is needed, rather than carelessly creating two parameters with the same name.

### 9.2. Inspecting parameter metadata

JPA queries expose parameter inspection methods:

```java
for (jakarta.persistence.Parameter<?> parameter
        : query.getParameters()) {

    System.out.println(parameter.getName());
    System.out.println(parameter.getParameterType());
}
```

For named parameters, `getName()` returns the declared name. `Query` also provides methods like `isBound(...)` or `getParameterValue(...)` for inspecting bindings when needed.

These APIs aid diagnostics, though they do not replace designing a clear binding structure upfront.

## 10. Comparing ParameterExpression with literal values

Three closely related styles differ in important ways.

### 10.1. Passing a value directly

```java
cb.equal(
    p.get("status"),
    ProductStatus.ACTIVE
);
```

The query structure embeds a predicate constructed with a **Java value known at build time**.

### 10.2. Using CriteriaBuilder.literal()

```java
cb.equal(
    p.get("status"),
    cb.literal(ProductStatus.ACTIVE)
);
```

`cb.literal(...)` builds a **literal expression** representing a known value in the Criteria tree. It is not equivalent to emitting raw arbitrary SQL text, and the provider may render it either as an SQL literal or as an internal JDBC bind parameter.

### 10.3. Using ParameterExpression

```java
ParameterExpression<ProductStatus> statusParam =
    cb.parameter(ProductStatus.class, "status");

cb.equal(p.get("status"), statusParam);
```

Here the structure explicitly marks a slot **whose concrete value is not yet set**. The value is provided later:

```java
query.setParameter(
    statusParam,
    ProductStatus.ACTIVE
);
```

Comparison table:

| Usage | When is value decided? | Has parameter object to bind at runtime? |
| --- | --- | --- |
| `cb.equal(path, value)` | At expression build time | Not explicitly this way |
| `cb.literal(value)` | At expression build time | No |
| `cb.parameter(Type.class, "name")` | At `TypedQuery` execution time | Yes |

**Do not claim that `cb.literal(value)` always causes SQL injection.** It is a Criteria expression managed by the provider, not raw JPQL string concatenation. Nonetheless, when you want **one query shape reused across multiple values**, `ParameterExpression` communicates that intent better.

## 11. Input safety and the limits of parameterization

Suppose a search term arrives over HTTP:

```text
GET /products?name=Wireless%20Keyboard
```

The application can bind it directly:

```java
ParameterExpression<String> nameParam =
    cb.parameter(String.class, "name");

cq.where(cb.equal(p.get("name"), nameParam));

query.setParameter(
    nameParam,
    requestName
);
```

The request value enters as a **data parameter**, never becoming a table name, alias, or new `WHERE` clause.

### 11.1. What parameterization prevents

It eliminates unsafe JPQL string concatenation:

```java
// Do not concatenate input directly into query structure.
String jpql =
    "SELECT p FROM Product p WHERE p.name = '" +
    requestName +
    "'";
```

If input contains quotes, strings, operators, or keywords, string concatenation can break syntax or alter query meaning.

Using `ParameterExpression` avoids that pattern.

### 11.2. What parameterization does NOT solve by itself

Parameterization **does not automatically ensure**:

- The user is authorized to view those products/tenants.
- Entered prices are valid or within business bounds.
- `LIKE` patterns handle `%` and `_` according to intent.
- An ID list is bounded in size.
- The query avoids exposing sensitive data.
- Dynamic sort/filter structures are properly whitelisted.
- Transaction isolation and concurrency satisfy requirements.

**Safe parameter binding** is an important protective layer, while validation, authorization, tenant isolation, and resource limits still must be enforced separately.

## 12. Using parameters across multiple data types

`ParameterExpression<T>` enforces types via Java generics and runtime/provider checks. This is one of Criteria API's strengths.

### 12.1. String

```java
ParameterExpression<String> slug =
    cb.parameter(String.class, "slug");

cq.where(cb.equal(c.<String>get("slug"), slug));

query.setParameter(slug, "keyboard");
```

Never pass a `Long` into a `String` parameter.

### 12.2. BigDecimal

```java
ParameterExpression<BigDecimal> min =
    cb.parameter(BigDecimal.class, "min");

cq.where(
    cb.greaterThanOrEqualTo(
        p.<BigDecimal>get("price"), min
    )
);

query.setParameter(min, new BigDecimal("120000.00"));
```

Use `BigDecimal` for monetary fields matching the mapping, rather than `double` just because users enter decimals. Preserve precision/scale and business validation when binding.

### 12.3. Enum

```java
ParameterExpression<ProductStatus> state =
    cb.parameter(ProductStatus.class, "state");

cq.where(cb.equal(
    p.<ProductStatus>get("status"),
    state
));

query.setParameter(state, ProductStatus.ACTIVE);
```

Even though the database stores `"ACTIVE"` via `@Enumerated(EnumType.STRING)`, the Criteria API parameter uses the Java type `ProductStatus`. You do not need to pass the string `"ACTIVE"` instead of the enum.

### 12.4. Long ID

```java
ParameterExpression<Long> id =
    cb.parameter(Long.class, "productId");

cq.where(cb.equal(
    p.<Long>get("id"),
    id
));

query.setParameter(id, 101L);
```

`101L` is a `Long`, matching the `Long id` primary key.

### 12.5. Boolean

Suppose another entity has a `Boolean enabled` field:

```java
ParameterExpression<Boolean> enabled =
    cb.parameter(Boolean.class, "enabled");
```

Primitive `boolean` cannot be used as generic type argument `T`; use wrapper `Boolean.class`. Even if the Java field is primitive `boolean`, predicates can still be built with the matching expression and a `Boolean` parameter.

### 12.6. LocalDateTime

```java
ParameterExpression<LocalDateTime> cutoff =
    cb.parameter(LocalDateTime.class, "cutoff");

cq.where(
    cb.greaterThanOrEqualTo(
        p.<LocalDateTime>get("createdAt"),
        cutoff
    )
);

query.setParameter(
    cutoff,
    LocalDateTime.of(2026, 1, 1, 0, 0)
);
```

`LocalDateTime` belongs to `java.time`. Jakarta Persistence supports common `java.time` types; there is no need to convert everything to `java.util.Date`.

**Note:** `LocalDateTime` carries no timezone. If the application interprets time windows in the user's timezone, apply timezone conversion rules in the API/domain layer before binding, or use a temporal type with offset/instant semantics and matching mapping.

## 13. Price ranges: multiple parameters in BETWEEN

A common filter requirement:

```text
minPrice <= product.price <= maxPrice
```

Criteria API:

```java
ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");

ParameterExpression<BigDecimal> maxPrice =
    cb.parameter(BigDecimal.class, "maxPrice");

Predicate priceBetween = cb.between(
    p.<BigDecimal>get("price"),
    minPrice,
    maxPrice
);

cq.where(priceBetween);
```

Binding:

```java
query.setParameter(
    minPrice,
    new BigDecimal("200000.00")
);
query.setParameter(
    maxPrice,
    new BigDecimal("1000000.00")
);
```

`BETWEEN` typically includes **both endpoints**. With minimum 200000 and maximum 1000000, the sample data yields #101, #103, and #104 when no status filter applies.

### 13.1. Validating before binding

```java
if (min.compareTo(BigDecimal.ZERO) < 0
        || max.compareTo(min) < 0) {
    throw new IllegalArgumentException("Invalid price range");
}
```

Even when parameter types match, values can still violate business rules. `BigDecimal` does not prevent negative prices or ensure `min <= max`.

### 13.2. Using two conditions instead of BETWEEN

```java
Predicate lower = cb.greaterThanOrEqualTo(
    p.<BigDecimal>get("price"),
    minPrice
);

Predicate upper = cb.lessThanOrEqualTo(
    p.<BigDecimal>get("price"),
    maxPrice
);

cq.where(cb.and(lower, upper));
```

Separate predicates allow toggling each bound independently. This is the foundation of dynamic filtering when a user enters only `min` or only `max`.

## 14. Dynamic filtering: adapting structure to selected filters

A search page often has **optional** filters:

- `status`: present or absent.
- `categorySlug`: present or absent.
- `minPrice`: present or absent.
- `maxPrice`: present or absent.
- `nameContains`: present or absent.

Separate two questions:

1. **Which Predicates should exist in the query?** This is a structural decision.
2. **What are the values of those Predicates?** This is the `ParameterExpression`/binding part.

When a filter is absent, you generally **omit the corresponding predicate** rather than mechanically inserting `= NULL`.

### 14.1. Input DTO

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductFilter(
    String categorySlug,
    ProductStatus status,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    String nameContains
) {}
```

Here `null` means **the filter is disabled**; that is a DTO convention, not a built-in JPQL rule.

### 14.2. Building Predicates while tracking bindings

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.*;

public final class DynamicProductSearch {

    public List<Product> search(
            EntityManager em,
            ProductFilter filter) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Product> cq =
            cb.createQuery(Product.class);

        Root<Product> p = cq.from(Product.class);
        List<Predicate> conditions = new ArrayList<>();

        // 1. Add join only if categorySlug is present.
        ParameterExpression<String> categoryParam = null;
        if (filter.categorySlug() != null) {
            Join<Product, Category> c =
                p.join("category", JoinType.INNER);

            categoryParam =
                cb.parameter(String.class, "categorySlug");

            conditions.add(
                cb.equal(
                    c.<String>get("slug"),
                    categoryParam
                )
            );
        }

        // 2. Add status condition only if provided.
        ParameterExpression<ProductStatus> statusParam = null;
        if (filter.status() != null) {
            statusParam = cb.parameter(
                ProductStatus.class,
                "status"
            );

            conditions.add(cb.equal(
                p.<ProductStatus>get("status"),
                statusParam
            ));
        }

        // 3. Minimum price.
        ParameterExpression<BigDecimal> minParam = null;
        if (filter.minPrice() != null) {
            minParam = cb.parameter(
                BigDecimal.class,
                "minPrice"
            );

            conditions.add(
                cb.greaterThanOrEqualTo(
                    p.<BigDecimal>get("price"),
                    minParam
                )
            );
        }

        // 4. Maximum price.
        ParameterExpression<BigDecimal> maxParam = null;
        if (filter.maxPrice() != null) {
            maxParam = cb.parameter(
                BigDecimal.class,
                "maxPrice"
            );

            conditions.add(
                cb.lessThanOrEqualTo(
                    p.<BigDecimal>get("price"),
                    maxParam
                )
            );
        }

        // 5. Name substring match.
        ParameterExpression<String> nameParam = null;
        if (filter.nameContains() != null) {
            nameParam =
                cb.parameter(String.class, "nameLike");

            conditions.add(
                cb.like(
                    cb.lower(p.<String>get("name")),
                    nameParam,
                    '\\'
                )
            );
        }

        cq.select(p)
          .where(conditions.toArray(new Predicate[0]))
          .orderBy(
              cb.asc(p.get("price")),
              cb.asc(p.get("id"))
          );

        TypedQuery<Product> query = em.createQuery(cq);

        // Bind only parameters included in the query.
        if (categoryParam != null) {
            query.setParameter(
                categoryParam,
                filter.categorySlug()
            );
        }
        if (statusParam != null) {
            query.setParameter(
                statusParam,
                filter.status()
            );
        }
        if (minParam != null) {
            query.setParameter(
                minParam,
                filter.minPrice()
            );
        }
        if (maxParam != null) {
            query.setParameter(
                maxParam,
                filter.maxPrice()
            );
        }
        if (nameParam != null) {
            String safeTerm =
                escapeLike(filter.nameContains())
                    .toLowerCase(java.util.Locale.ROOT);

            query.setParameter(nameParam, "%" + safeTerm + "%");
        }

        return query.getResultList();
    }

    private static String escapeLike(String value) {
        return value
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_");
    }
}
```

Example call:

```java
ProductFilter filter = new ProductFilter(
    "keyboard",
    ProductStatus.ACTIVE,
    new BigDecimal("300000.00"),
    null,
    "wireless"
);

List<Product> products =
    new DynamicProductSearch().search(em, filter);
```

On the sample data, the result is `Wireless Keyboard`.

### 14.3. Why bind only parameters actually used?

In the pattern above, when `filter.maxPrice() == null`:

- No upper-price predicate is created.
- `maxParam` is not added to the query structure.
- No attempt is made to bind `maxParam`.

This is critical: **every parameter present in the query must be bound before execution**, while parameters outside the query need not and must not be bound.

Many `IllegalArgumentException` failures occur because code calls `setParameter(...)` with a parameter name or object **not belonging to the constructed query**.

### 14.4. Combining predicates with AND

`cq.where(Predicate...)` combines the supplied predicates as an `AND` conjunction per Criteria API semantics.

An explicit alternative:

```java
Predicate combined = cb.and(
    conditions.toArray(new Predicate[0])
);
cq.where(combined);
```

When the list is empty, no optional filters apply. Never emit an always-false predicate when no filters are specified unless required by business rules.

### 14.5. Avoid building one query with all parameters nullable using = NULL

A common pattern elsewhere:

```jpql
WHERE (:status IS NULL OR p.status = :status)
```

This can be useful in certain systems, yet it is not always ideal:

- Null parameter typing must be handled carefully.
- `OR` conditions can hinder index usage and query plan selection.
- Providers and DBMSs differ in null-parameter type inference.
- Predicates remain in the query structure even when filters are off.

With Criteria API, **building only the predicates actually needed** usually expresses intent more cleanly. Still, if a system needs a fixed query shape for measured plan-caching reasons, nullable parameters can be evaluated and tested against the target database.

## 15. Nulls: why equal(path, nullParam) easily goes wrong

In SQL, comparing equality against `NULL` does not behave like comparing regular values. `column = NULL` evaluates to `UNKNOWN`, not `TRUE`.

Therefore:

```java
ParameterExpression<String> name =
    cb.parameter(String.class, "name");

cq.where(cb.equal(p.get("name"), name));

query.setParameter(name, null);
```

**is not a reliable way to find entities where `name IS NULL`**.

If the goal is finding null fields:

```java
cq.where(cb.isNull(p.get("name")));
```

If the goal is finding non-null fields:

```java
cq.where(cb.isNotNull(p.get("name")));
```

### 15.1. Two distinct meanings of null in a request

A request might intend:

- **`name` filter omitted**: do not filter by name.
- **Require `name` to be null**: filter `IS NULL`.

These are **two different query structures**.

Never rely on bare `null` without an explicit contract, because Criteria API cannot guess whether the caller wants to **skip the condition** or **check for `NULL`**.

Example request design:

```java
enum NameFilterMode {
    ANY,
    IS_NULL,
    IS_NOT_NULL,
    EQUALS
}
```

Then choose the predicate from the mode:

```java
switch (mode) {
    case ANY -> {
        // Add no predicate.
    }
    case IS_NULL ->
        conditions.add(cb.isNull(p.get("name")));
    case IS_NOT_NULL ->
        conditions.add(cb.isNotNull(p.get("name")));
    case EQUALS -> {
        ParameterExpression<String> value =
            cb.parameter(String.class, "name");
        conditions.add(cb.equal(p.get("name"), value));
        // Track value to bind the actual input.
    }
}
```

This separates **structure** from **values** at the domain level: a null check is a distinct operation, not merely a value passed into equality.

## 16. LIKE with parameters and wildcards

Find products whose name contains a substring:

```java
ParameterExpression<String> namePattern =
    cb.parameter(String.class, "namePattern");

Predicate condition = cb.like(
    cb.lower(p.<String>get("name")),
    namePattern
);

cq.where(condition);
```

Binding:

```java
query.setParameter(namePattern, "%wireless%");
```

On the sample data, `Wireless Keyboard` and `Wireless Mouse` match.

### 16.1. Parameterization does not automatically escape wildcards

Even when bound safely as a parameter, inside `LIKE`:

- `%` matches any sequence of characters.
- `_` matches any single character.

If the user types `"50%"` intending a literal percent sign, binding `"%50%%"` does not mean literal `"50%"`.

An approach using an explicit escape character:

```java
ParameterExpression<String> pattern =
    cb.parameter(String.class, "pattern");

Predicate like = cb.like(
    cb.lower(p.<String>get("name")),
    pattern,
    '\\'
);
```

Preparing the value:

```java
static String escapeLike(String input) {
    return input
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}

String patternValue =
    "%" +
    escapeLike(userInput).toLowerCase(java.util.Locale.ROOT) +
    "%";

query.setParameter(pattern, patternValue);
```

Notes:

- Exact SQL escape rendering can vary by dialect.
- `LOWER` provides expression-level case insensitivity, though not necessarily matching every user locale/Unicode collation rule.
- `LOWER(column)` and leading `%` patterns can limit standard index effectiveness.
- For large full-text searches, evaluate specialized search indexes or engines.

**Parameter binding stops user input from becoming query syntax; it does not alter `LIKE` pattern semantics.**

## 17. IN with a dynamic list of values

Suppose an API receives a set of product IDs:

```text
ids = [101, 103, 105]
```

Business requirement:

```jpql
WHERE p.id IN (:id1, :id2, :id3)
```

In Criteria API, you can construct an `IN` predicate where **each value is a `ParameterExpression<Long>`**. This is clear and portable as ID counts vary.

```java
List<Long> ids = List.of(101L, 103L, 105L);

if (ids.isEmpty()) {
    return List.of();
}

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq =
    cb.createQuery(Product.class);
Root<Product> p = cq.from(Product.class);

CriteriaBuilder.In<Long> idIn =
    cb.in(p.<Long>get("id"));

List<ParameterExpression<Long>> idParams =
    new ArrayList<>();

for (int i = 0; i < ids.size(); i++) {
    ParameterExpression<Long> idParam =
        cb.parameter(Long.class, "id" + i);

    idIn.value(idParam);
    idParams.add(idParam);
}

cq.select(p).where(idIn);

TypedQuery<Product> query = em.createQuery(cq);

for (int i = 0; i < ids.size(); i++) {
    query.setParameter(idParams.get(i), ids.get(i));
}

List<Product> products = query.getResultList();
```

Every ID is still bound **as data**, never concatenated into a JPQL string.

### 17.1. Why does the IN structure change when element count changes?

First run with 3 IDs:

```text
p.id IN (?, ?, ?)
```

Next run with 5 IDs:

```text
p.id IN (?, ?, ?, ?, ?)
```

These are two **different query shapes**. `ParameterExpression` separates each ID value from the structure, yet the **number of placeholders remains part of the structure**.

You cannot assume one scalar parameter can stand in for arbitrary-length lists across all JPA providers.

### 17.2. Can you bind a Collection directly to IN?

Some providers and JPQL forms support:

```jpql
WHERE p.id IN :ids
```

with `setParameter("ids", collection)`. In Criteria API, however, creating `ParameterExpression<List<Long>>` using `List.class` runs into **type erasure**, and collection-valued parameter support varies across providers and versions.

For maximum portability and moderate list sizes, **one parameter per element** is easy to control. If you prefer concise collection-valued binding, verify behavior with your exact specification version and provider.

### 17.3. Handling empty lists

Never emit:

```jpql
WHERE p.id IN ()
```

expecting every DBMS to accept it.

If "empty IDs" means "no products selected", return an empty list immediately. Or if you must execute a query returning zero rows, use an **always-false** predicate:

```java
cq.where(cb.disjunction());
```

`cb.disjunction()` with no disjuncts evaluates to FALSE under Criteria API semantics.

Conversely, `cb.conjunction()` with no conjuncts is TRUE. Both are helpful in dynamic query builders.

### 17.4. Parameter count limits

A list of tens of thousands of IDs can exceed DBMS/driver bind limits or produce poor execution plans.

Consider:

- Batching according to practical limits.
- Using a temporary/staging table when appropriate.
- Using DBMS-specific set-passing mechanisms when high throughput is needed.
- Bounding request input size.

`ParameterExpression` does not exempt queries from database resource limits.

## 18. ParameterExpression with JOINs and entity relationships

A predicate can combine parameters and joins.

Example finding products by `Category.slug` and `Product.status`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq =
    cb.createQuery(Product.class);

Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.INNER);

ParameterExpression<String> slug =
    cb.parameter(String.class, "slug");

ParameterExpression<ProductStatus> status =
    cb.parameter(ProductStatus.class, "status");

cq.select(p)
  .where(
      cb.equal(c.get("slug"), slug),
      cb.equal(p.get("status"), status)
  );

TypedQuery<Product> query = em.createQuery(cq);
query.setParameter(slug, "keyboard");
query.setParameter(status, ProductStatus.ACTIVE);
```

The **JOIN structure** remains part of the Criteria tree; `slug` and `status` are merely values.

### 18.1. Parameters cannot replace association names

Do not assume the following is a portable dynamic join:

```java
ParameterExpression<String> pathName =
    cb.parameter(String.class, "pathName");

// Not valid:
// p.join(pathName)
```

`p.join("category")` accepts an association name or metamodel attribute to define **structure**. If a query must choose between joining `category` or another association, code needs conditional branching to build the proper join rather than substituting a string parameter for a field name.

### 18.2. LEFT JOIN and conditions in ON

When an entity has an optional association and you want to preserve left-side entities even if the right side does not match, place predicates in `Join.on(...)`.

Example optional relation `Product.promotion` (a **hypothetical extension** not present in the sample `Product`):

```java
Join<Product, Promotion> promotion =
    p.join("promotion", JoinType.LEFT);

ParameterExpression<Boolean> enabled =
    cb.parameter(Boolean.class, "enabled");

promotion.on(
    cb.equal(promotion.get("enabled"), enabled)
);
```

To run this, you would need an actual `Promotion` entity and mapped association. The snippet simply illustrates that **parameters can appear inside `ON`**, not only in `WHERE`.

`LEFT JOIN ... ON condition` preserves products lacking matching promotions, whereas putting a predicate on the right-side alias in `WHERE` can drop those products. Separating structure and values does not alter outer join semantics.

## 19. ParameterExpression in ORDER BY: limits to remember

Suppose a user chooses:

```text
sortBy = "price"
direction = "desc"
```

Never imagine you can write:

```java
ParameterExpression<String> sortField =
    cb.parameter(String.class, "sortField");

// ORDER BY will NOT resolve a field name from sortField.
```

A value parameter cannot represent a **column name or structural expression**.

Whitelist allowed options instead:

```java
String requestedSort = inputSort;

jakarta.persistence.criteria.Expression<?> sortExpression =
    switch (requestedSort) {
        case "price" -> p.get("price");
        case "name" -> p.get("name");
        case "createdAt" -> p.get("createdAt");
        default -> p.get("id");
    };

boolean descending = "desc".equalsIgnoreCase(inputDirection);

cq.orderBy(
    descending
        ? cb.desc(sortExpression)
        : cb.asc(sortExpression),
    cb.asc(p.get("id"))
);
```

Notes:

- `switch` here determines **query structure** over allowed fields.
- `ParameterExpression` remains reserved for **filter values**.
- Never pass raw user input into unsafe SQL-expression builders.
- Adding `id` as a tie-breaker produces deterministic pagination.

### 19.1. Do not bind ASC or DESC as values

`ASC` and `DESC` are **ORDER BY structural choices**, not data values compared in `WHERE`.

Thus, you cannot replace an entire `ORDER BY p.price DESC` clause with a `:sortClause` parameter expecting the provider to parse string content as new JPQL.

## 20. ParameterExpression is not used for LIMIT/OFFSET

For pagination:

```java
TypedQuery<Product> query = em.createQuery(cq);

query.setFirstResult(offset);
query.setMaxResults(pageSize);
```

`offset` and `pageSize` are supplied via the `Query` API, **not via `ParameterExpression` inside `CriteriaQuery`**.

Example:

```java
int pageIndex = 2;
int pageSize = 20;

query.setFirstResult(pageIndex * pageSize);
query.setMaxResults(pageSize);
```

In production:

- Validate `pageIndex >= 0`.
- Bound `pageSize` to prevent oversized queries.
- Check for integer overflow when computing offset.
- Include a deterministic `ORDER BY` to prevent unstable pages.
- Consider keyset pagination when offsets are large or data mutates rapidly.

`ParameterExpression` handles **values inside Criteria expressions**, whereas pagination APIs control slicing the result stream.

## 21. ParameterExpression with COUNT, GROUP BY, and HAVING

Beyond `WHERE`, parameters can appear in `HAVING` to compare aggregate results.

Example requirement:

> Among ACTIVE products, which categories have at least `minimumCount` products?

Criteria implementation:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<jakarta.persistence.Tuple> cq =
    cb.createTupleQuery();

Root<Product> p = cq.from(Product.class);
Join<Product, Category> c =
    p.join("category", JoinType.INNER);

ParameterExpression<ProductStatus> state =
    cb.parameter(ProductStatus.class, "state");

ParameterExpression<Long> minimumCount =
    cb.parameter(Long.class, "minimumCount");

var countProducts = cb.count(p);

cq.multiselect(
      c.<Long>get("id").alias("categoryId"),
      c.<String>get("displayName").alias("categoryName"),
      countProducts.alias("total")
  )
  .where(cb.equal(
      p.<ProductStatus>get("status"), state
  ))
  .groupBy(
      c.get("id"),
      c.get("displayName")
  )
  .having(
      cb.ge(countProducts, minimumCount)
  );

TypedQuery<jakarta.persistence.Tuple> query =
    em.createQuery(cq);

query.setParameter(state, ProductStatus.ACTIVE);
query.setParameter(minimumCount, 2L);

List<jakarta.persistence.Tuple> rows =
    query.getResultList();
```

Here:

- `state` filters rows before grouping.
- `minimumCount` thresholds the aggregate in `HAVING`.
- `cb.count(p)` returns a `Long` expression, so the threshold parameter uses `Long`.
- `GROUP BY` groups categories by ID and name.

On the sample data, `keyboard` has 2 ACTIVE products and qualifies; `mouse` has 1 ACTIVE and `monitor` has 1 ACTIVE.

### 21.1. Do not confuse COUNT returning Long with SIZE returning Integer

Typically in JPA:

- `COUNT(...)` returns `Long`.
- `SIZE(collection)` returns `Integer` per JPQL semantics.

Accordingly, when comparing a parameter against `COUNT`, `Long.class` is natural; when thresholding `SIZE`, `Integer.class` fits.

Keeping numeric types aligned avoids unnecessary casts and binding errors.

### 21.2. Parameters in HAVING still must be bound

If the query structure includes:

```java
cq.having(cb.ge(cb.count(p), minimumCount));
```

you must call:

```java
query.setParameter(minimumCount, 2L);
```

before `getResultList()`. There is no rule where `HAVING` parameters default differently from `WHERE` parameters.

## 22. Subqueries sharing parameter values

A query can reference parameters inside a correlated subquery, for example:

> Return only categories having at least one ACTIVE product priced >= a threshold.

Criteria structure with parameters inside a subquery:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Category> cq =
    cb.createQuery(Category.class);

Root<Category> c = cq.from(Category.class);

ParameterExpression<ProductStatus> state =
    cb.parameter(ProductStatus.class, "state");

ParameterExpression<BigDecimal> price =
    cb.parameter(BigDecimal.class, "minimumPrice");

Subquery<Long> subquery = cq.subquery(Long.class);
Root<Product> p = subquery.from(Product.class);

subquery.select(p.<Long>get("id"))
        .where(
            cb.equal(p.get("category"), c),
            cb.equal(
                p.<ProductStatus>get("status"),
                state
            ),
            cb.greaterThanOrEqualTo(
                p.<BigDecimal>get("price"),
                price
            )
        );

cq.select(c)
  .where(cb.exists(subquery));

TypedQuery<Category> query = em.createQuery(cq);

query.setParameter(state, ProductStatus.ACTIVE);
query.setParameter(
    price,
    new BigDecimal("400000.00")
);

List<Category> categories = query.getResultList();
```

Parameters inside a subquery are still parameters of the **executable outer query**. Bind them once on the root `TypedQuery`.

### 22.1. Reusing one parameter across outer query and subquery

If the same threshold value applies in both the outer query and subquery, pass the **exact same `ParameterExpression`** to every expression that needs it, instead of defining two differently named parameters and binding identical data twice.

By contrast, never reuse a `Root` from an unrelated query as if it were an independent Java entity. `Root`/`Join` belong to a specific Criteria tree; construct scopes properly for subqueries and outer queries.

## 23. ParameterExpression in CriteriaUpdate

Criteria API offers not only `CriteriaQuery` for SELECT, but also **CriteriaUpdate** for bulk updates.

Example:

> Change INACTIVE products created before a cutoff date to DISCONTINUED.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

ParameterExpression<ProductStatus> newStatus =
    cb.parameter(ProductStatus.class, "newStatus");

ParameterExpression<ProductStatus> oldStatus =
    cb.parameter(ProductStatus.class, "oldStatus");

ParameterExpression<LocalDateTime> cutoff =
    cb.parameter(LocalDateTime.class, "cutoff");

update.set(
    p.<ProductStatus>get("status"),
    newStatus
);

update.where(
    cb.equal(
        p.<ProductStatus>get("status"),
        oldStatus
    ),
    cb.lessThan(
        p.<LocalDateTime>get("createdAt"),
        cutoff
    )
);

EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    jakarta.persistence.Query query =
        em.createQuery(update);

    query.setParameter(
        newStatus,
        ProductStatus.DISCONTINUED
    );
    query.setParameter(
        oldStatus,
        ProductStatus.INACTIVE
    );
    query.setParameter(
        cutoff,
        LocalDateTime.of(2026, 1, 1, 0, 0)
    );

    int affected = query.executeUpdate();
    tx.commit();

    System.out.println("Updated: " + affected);
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This example assumes an `EntityManager` from a `RESOURCE_LOCAL` persistence unit so the application can use `getTransaction()`. With container-managed Spring/JTA `EntityManager`s, transactions must be coordinated by the framework.

### 23.1. Important facts about bulk updates

`CriteriaUpdate` follows bulk update semantics rather than per-entity managed updates:

- Executes directly against the database.
- Does not automatically synchronize field state on managed instances already loaded in the persistence context.
- Does not invoke standard entity lifecycle logic or dirty checking.
- Does not perform optimistic version checks per entity like managed updates.
- For `@Version` fields, version updates must be handled explicitly if concurrency semantics require it.

`ParameterExpression` helps **bind values**, yet **does not turn a bulk update into a managed-entity update**.

After a bulk update, previously loaded `Product` instances in the context may hold stale Java state. Plan `clear`/`refresh`/fresh contexts carefully, accounting for unflushed changes and second-level caching.

### 23.2. Never allow arbitrary fields to be updated from input

An API allowing callers to pass arbitrary column names to update poses security and integrity risks. `ParameterExpression` only constrains **the new value**; it does not prevent the application from building `update.set(...)` on an unauthorized field.

Whitelist updatable fields according to caller permissions.

## 24. ParameterExpression in CriteriaDelete

JPA also supports bulk deletes:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<Product> delete =
    cb.createCriteriaDelete(Product.class);

Root<Product> p = delete.from(Product.class);

ParameterExpression<ProductStatus> status =
    cb.parameter(ProductStatus.class, "status");

ParameterExpression<LocalDateTime> cutoff =
    cb.parameter(LocalDateTime.class, "cutoff");

delete.where(
    cb.equal(
        p.<ProductStatus>get("status"),
        status
    ),
    cb.lessThan(
        p.<LocalDateTime>get("createdAt"),
        cutoff
    )
);
```

Binding and executing inside a transaction:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    jakarta.persistence.Query query =
        em.createQuery(delete);

    query.setParameter(
        status,
        ProductStatus.DISCONTINUED
    );

    query.setParameter(
        cutoff,
        LocalDateTime.of(2025, 1, 1, 0, 0)
    );

    int deleted = query.executeUpdate();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Keep in mind:

- This is a **bulk delete**, not calling `em.remove(product)` per entity.
- It does not automatically trigger all entity-level cascade `REMOVE` or lifecycle callbacks.
- Database foreign keys may still reject the deletion.
- Previously loaded managed `Product` entities can become stale.
- Only use hard deletes when domain rules and retention policies allow it.

`ParameterExpression` does not decide which entities are authorized for deletion; it only passes thresholds/statuses into application-approved conditions.

## 25. Data types and Java type erasure

`ParameterExpression<T>` has generic type `T` in Java, yet generics do not bypass every runtime constraint.

For example:

```java
ParameterExpression<List<Long>> ids = /* ... */;
```

Cannot simply be written as:

```java
cb.parameter(List<Long>.class, "ids");
```

because Java does not have `List<Long>.class` due to **type erasure**.

That is one reason collection-valued `IN` parameters sometimes require provider-specific handling or creating multiple `ParameterExpression<Long>` instances as shown in section 17.

### 25.1. Do not perform reckless runtime casts

Never mask errors with raw casts:

```java
// Avoid raw ParameterExpression followed by unsafe casting.
ParameterExpression raw =
    cb.parameter(String.class, "value");
```

The type may mismatch the path and bound value, leading to runtime exceptions or confusing provider behavior. Keep generic types aligned with the domain type under comparison.

### 25.2. Numeric promotion is no substitute for clean typing

If `Product.price` is `BigDecimal`, use `BigDecimal.class` for comparison thresholds. Avoid declaring a `Double` parameter hoping the provider converts monetary values accurately.

Similarly, a `Long id` field should use `Long.class`, not `Integer.class` merely because current IDs happen to be small.

## 26. Common binding mistakes

### 26.1. Forgetting to bind a parameter

```java
ParameterExpression<BigDecimal> min =
    cb.parameter(BigDecimal.class, "min");

cq.where(cb.ge(p.<BigDecimal>get("price"), min));

TypedQuery<Product> query = em.createQuery(cq);

// Forgot query.setParameter(min, value).
query.getResultList();
```

A query containing an unbound required parameter can fail at execution time depending on when the provider validates bindings.

Remedy: track the list of parameters actually added to the query and ensure every active parameter is bound before invoking `getResultList()`/`getSingleResult()`/`executeUpdate()`.

### 26.2. Binding a nonexistent name

```java
query.setParameter("minimum", new BigDecimal("100000"));
```

If the query only declares `"minPrice"`, the provider can throw `IllegalArgumentException`. Binding via the `minPrice` object reference reduces spelling errors.

### 26.3. Binding a ParameterExpression object from a different query

Query A was built with `minParamA`, while code attempts to bind `minParamB` created for a different query:

```java
queryA.setParameter(minParamB, value);
```

Do not assume two distinct objects sharing the same name act interchangeably across all binding paths. Keep the link between the **Criteria tree** and the **exact parameter objects used to construct it**.

### 26.4. Binding an incompatible type

```java
ParameterExpression<ProductStatus> status =
    cb.parameter(ProductStatus.class, "status");
```

Do not bind the string `"ACTIVE"` to this parameter object; pass `ProductStatus.ACTIVE`.

The compiler catches many mismatches through typed overloads; when going through raw `Query`, casts, or generic inputs, errors may surface only at runtime.

### 26.5. Mixing up values and field names

`ParameterExpression<String> sortField` will not make the provider interpret `"price"` as the path `p.price` in `ORDER BY`. That is **confusing data with structure**, not a minor syntax error.

### 26.6. Reusing one name for two distinct purposes

Never reuse `"threshold"` for both a `BigDecimal` parameter and a `LocalDateTime` parameter. Name parameters by domain role: `"minPrice"`, `"createdAfter"`, `"status"`.

### 26.7. Passing null parameter to skip a filter without changing structure

`WHERE p.status = :status` with `status = null` does not automatically become "no filter". When a filter is absent, omit the predicate or write explicit nullable logic intentionally.

### 26.8. Forgetting percent signs in LIKE

If a query has `LIKE :pattern` and you bind `"wireless"`, it will not perform substring matching. For substring search, bind `"%wireless%"` and escape wildcards if required.

### 26.9. Executing after EntityManager is closed

`TypedQuery` is tied to an `EntityManager`/persistence context. Do not build a query, close the `EntityManager`, and expect to use the query freely elsewhere.

### 26.10. Retaining TypedQuery as a singleton

`TypedQuery` holds mutable bindings and is unsafe for concurrent access across threads. Create a query instance per unit of work.

## 27. Separating queries and values in repository design

Large systems often want to reuse query construction without duplicating binding code everywhere. You can bundle a **query construction result** containing the `CriteriaQuery` and its `ParameterExpression`s.

Small example for mandatory filters:

```java
package com.example.catalog;

import java.math.BigDecimal;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.ParameterExpression;

public record ProductQueryTemplate(
    CriteriaQuery<Product> criteria,
    ParameterExpression<String> slug,
    ParameterExpression<BigDecimal> minimumPrice
) {}
```

Factory building the structure:

```java
public static ProductQueryTemplate buildProductQuery(
        CriteriaBuilder cb) {

    CriteriaQuery<Product> cq =
        cb.createQuery(Product.class);
    Root<Product> p = cq.from(Product.class);
    Join<Product, Category> c = p.join("category");

    ParameterExpression<String> slug =
        cb.parameter(String.class, "slug");

    ParameterExpression<BigDecimal> minimumPrice =
        cb.parameter(BigDecimal.class, "minimumPrice");

    cq.select(p)
      .where(
          cb.equal(c.get("slug"), slug),
          cb.ge(p.<BigDecimal>get("price"), minimumPrice)
      );

    return new ProductQueryTemplate(
        cq, slug, minimumPrice
    );
}
```

Note that `buildProductQuery` must reside inside a Java class with corresponding imports (`CriteriaBuilder`, `Root`, `Join`, `Product`, `Category`, `BigDecimal`). It illustrates a method, not a standalone compilation unit.

Caller:

```java
ProductQueryTemplate template =
    buildProductQuery(em.getCriteriaBuilder());

TypedQuery<Product> query =
    em.createQuery(template.criteria());

query.setParameter(template.slug(), "keyboard");
query.setParameter(
    template.minimumPrice(),
    new BigDecimal("100000.00")
);

List<Product> products = query.getResultList();
```

### 27.1. Why are records/templates helpful?

They keep a **tightly coupled pair**:

- The constructed `CriteriaQuery`.
- The exact `ParameterExpression` instances embedded within it.

The execution layer does not need to guess which parameters exist or whether names changed.

### 27.2. Do not turn templates into an uncontrolled global mutable cache

`CriteriaQuery` remains mutable via `where`/`orderBy`. If a template is shared across requests/threads, ensure nothing mutates it while queries run.

In most applications, a per-request query-building factory method is clear enough. Constructing a Criteria tree typically costs far less than database I/O, though measure against real workloads rather than guessing.

## 28. Query plan caching: conditional benefits

When running the same query repeatedly:

```text
SELECT ...
WHERE category_slug = ?
  AND price >= ?
```

the database may reuse parsed trees/execution plans or prepared-statement caches, and the JPA provider may cache internal query representations. Parameterization typically helps enable this.

However, never assert:

> "Using `ParameterExpression` guarantees the database compiles an execution plan only once."

In practice it depends on:

- The JPA provider and version.
- The JDBC driver and statement cache.
- The database engine, table statistics, indexes, and parameter-sensitive optimizations.
- Call frequency, connections, and pooling.
- Query shape: optional predicates, `IN` list sizes, joins, `ORDER BY`.
- Skewed data distributions causing the optimizer to select different plans.

In particular, queries whose filters toggle on and off produce **different structures**, even when values within each shape use `ParameterExpression`.

### 28.1. Security and performance are distinct benefits

- **Security:** data is never misinterpreted as query syntax via manual string concatenation.
- **Plan reuse potential:** can improve when query shape stays stable and bind parameters are used.

Never rewrite a clean, logically sound query into one stuffed with `OR :param IS NULL` solely on the rumor that "fewer shapes are always faster". Base decisions on `EXPLAIN` plans and measurements.

## 29. Multi-tenancy and authorization

A SaaS application may have a `tenantId` field on `Product` or other entities. When data belongs to distinct tenants, filtering by tenant is a **mandatory security predicate**, not an optional filter like `minPrice`.

Example entity with `tenantId`:

```java
ParameterExpression<Long> tenantId =
    cb.parameter(Long.class, "tenantId");

conditions.add(
    cb.equal(root.<Long>get("tenantId"), tenantId)
);
```

Binding:

```java
query.setParameter(
    tenantId,
    authenticatedTenantId
);
```

`authenticatedTenantId` must originate from a **trusted authentication context**, not blindly from a user-modifiable request parameter.

`ParameterExpression` binds the tenant ID as a value, yet **does not automatically enforce access control**. The query structure must always include proper tenant predicates or rely on database/provider-level isolation mechanisms.

Never drop mandatory predicates just because a request omits a tenant ID. Unlike optional filters, a missing tenant context must typically be treated as an authorization or configuration error.

## 30. Transactions and data visibility timing

`ParameterExpression` does not govern data freshness. Two queries with identical `minPrice` inside one transaction may observe identical or different rows depending on isolation level, flushing, and pending changes.

Factors to consider:

- `FlushModeType.AUTO` may cause the provider to synchronize pending changes before certain queries to preserve semantics.
- Another transaction may commit changes between two queries.
- `READ COMMITTED`, `REPEATABLE READ`, and snapshot isolation behave differently across DBMSs.
- The persistence context has an identity map; returned entities may resolve to existing managed instances.
- `CriteriaQuery` does not automatically start transactions or acquire locks.

If business logic must update stock safely, use `@Version`, locking, or atomic updates as needed. **Parameter binding is not a concurrency control mechanism.**

### 30.1. Using ParameterExpression with lock modes

`TypedQuery` can be configured with a lock mode when appropriate:

```java
TypedQuery<Product> query = em.createQuery(cq);

query.setParameter(idParam, productId);
query.setLockMode(
    jakarta.persistence.LockModeType.PESSIMISTIC_WRITE
);
```

Requesting a pessimistic lock requires transaction/DBMS support and can raise lock timeouts or contention errors. `idParam` remains purely a filter value; the lock mode is an **execution property of the query**.

## 31. Java SE, Spring Data JPA, and Criteria API

### 31.1. Java SE

With `RESOURCE_LOCAL`, applications typically create an `EntityManager` from `EntityManagerFactory`, build the query, bind, and execute:

```java
EntityManager em = factory.createEntityManager();
try {
    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<Product> cq =
        cb.createQuery(Product.class);
    Root<Product> p = cq.from(Product.class);

    ParameterExpression<Long> id =
        cb.parameter(Long.class, "id");

    cq.select(p).where(cb.equal(p.get("id"), id));

    Product product = em.createQuery(cq)
        .setParameter(id, 101L)
        .getResultStream()
        .findFirst()
        .orElse(null);
} finally {
    em.close();
}
```

The example uses `getResultStream().findFirst()` to avoid catching `NoResultException`. When looking up by primary key without dynamic structure, `em.find(Product.class, id)` is shorter; the Criteria example here merely illustrates parameters.

### 31.2. Spring Data JPA

In Spring, you can inject `EntityManager`:

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.criteria.*;
import org.springframework.stereotype.Repository;

@Repository
public class ProductCriteriaRepository {

    @PersistenceContext
    private EntityManager em;

    public List<Product> findAtLeast(BigDecimal minimumPrice) {
        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Product> cq =
            cb.createQuery(Product.class);

        Root<Product> p = cq.from(Product.class);

        ParameterExpression<BigDecimal> min =
            cb.parameter(BigDecimal.class, "minPrice");

        cq.select(p).where(
            cb.ge(p.<BigDecimal>get("price"), min)
        );

        return em.createQuery(cq)
            .setParameter(min, minimumPrice)
            .getResultList();
    }
}
```

Spring's transaction manager and `EntityManager` lifecycle follow framework configuration. Never manually call `em.getTransaction().begin()` on an injected framework/container-managed `EntityManager`.

### 31.3. Do Spring Data Specifications need ParameterExpression?

Spring Data JPA provides `Specification<T>` to construct Criteria predicates, commonly via lambdas:

```java
Specification<Product> minPrice(BigDecimal value) {
    return (root, query, cb) ->
        cb.ge(root.<BigDecimal>get("price"), value);
}
```

This is convenient for composing filters, and the provider handles directly supplied values. When you want **explicit detached query parameters** bound in a separate step, custom repositories constructing `CriteriaQuery` and `ParameterExpression` offer finer binding control.

`Specification` and `ParameterExpression` are not technically mutually exclusive, yet the `Specification` API itself does not expose an external parameter-binding workflow like manual query construction. Pick the right abstraction level and avoid creating parameter objects when callers have no way to bind them.

## 32. Calling setParameter by object or by name?

Both approaches are valid for named parameters belonging to a query:

```java
query.setParameter(minPrice, new BigDecimal("100000"));
```

and:

```java
query.setParameter("minPrice", new BigDecimal("100000"));
```

Recommendations by scenario:

| Scenario | Typically easier to control |
| --- | --- |
| Building and binding inside the same method | By `ParameterExpression<T>` object |
| Passing a pre-built template with parameter refs | By object refs in the template |
| Framework mapping names/values from metadata | By name, when names stay consistent |
| Dynamic queries with many optional filters | Store actually used parameter refs and bind them |
| Unnamed parameters | By parameter object |
| Multiple parameters of the same type | Distinct names or explicit separate refs |

When debugging binding errors, check **which parameters ended up in the final `CriteriaQuery`**, not merely which parameters were created earlier via `CriteriaBuilder`.

## 33. Testing and query error handling

A query can fail at several stages:

1. **Structure construction:** invalid field name, wrong `Path` type, nonexistent association join.
2. **TypedQuery creation:** provider validates the query tree, metadata, and translation.
3. **Binding:** missing parameter, incompatible type, or parameter foreign to the query.
4. **Execution:** SQL error, timeout, connection failure, constraint violation, or database error.
5. **Reading results:** unexpected cardinality with `getSingleResult()`.

Code to avoid:

```java
try {
    return query.getResultList();
} catch (RuntimeException ex) {
    return List.of(); // Swallows every failure as "no results".
}
```

A broken query is not equivalent to a valid query returning zero products.

Distinguish clearly:

- **Invalid input:** fail with validation errors before binding.
- **No matches:** `getResultList()` returns an empty list.
- **Wrong parameter or field name:** programming bug, fix in code.
- **Database unavailable/timeout:** infrastructure failure, log and alert.
- **Optimistic/pessimistic lock conflict:** handle transaction/retry per domain policy.

Never log raw parameters containing sensitive data or personal information without appropriate data-protection policies.

## 34. Common misconceptions

### "ParameterExpression makes CriteriaQuery run automatically"

No. It is merely an expression placeholder. You must call `em.createQuery(cq)` and execute `getResultList()`, `getSingleResult()`, or the appropriate execution method.

### "Calling cb.parameter(...) assigns a default value"

No. `parameter(Class<T>, name)` only creates a placeholder. Values are supplied via `setParameter` on `Query`/`TypedQuery`.

### "Parameter names must match SQL column names"

No. `"minPrice"` is a logical name in the query. `Product.price` is the Java property; the SQL column name may differ.

### "Use ParameterExpression for everything, including ORDER BY columns"

No. Parameters carry values; field names and sort directions belong to the Criteria structure.

### "ParameterExpression always makes queries faster"

No guarantee. It can stabilize query shapes and enable caching opportunities, yet SQL plans, indexes, data skew, and the provider determine actual speed.

### "CriteriaBuilder.literal is an injection vulnerability"

Not inherently. It is a provider-managed Criteria expression. Injection risks arise primarily from **manually concatenating untrusted input into JPQL/SQL strings**.

### "Using setParameter eliminates the need for input validation"

False. Negative prices, invalid date ranges, oversized lists, and missing tenant authorization remain application concerns.

### "Binding NULL into equal automatically becomes IS NULL"

Do not assume that. Use `cb.isNull(path)` when intentionally testing for null, or omit the predicate when the filter is absent.

### "LIKE parameters automatically treat % and _ as literal characters"

No. They act as wildcards under `LIKE` semantics; escape them when business logic searches for literal substrings.

### "Two different ParameterExpression objects with the same name always bind identically"

Do not rely on that. Reuse the exact same `ParameterExpression` object for a single logical value, and give distinct names to distinct values.

### "A created parameter unused in where still must be bound"

No. Only bind parameters actually present in the query; attempting to bind parameters absent from the query can fail.

### "ParameterExpression<List<Long>> is always portable for IN"

Not guaranteed. Generic collections face Java type erasure and collection-parameter binding varies by specification/provider; create individual `Long` parameters when portability matters.

### "CriteriaUpdate checks @Version automatically like entity updates"

No. Bulk updates follow distinct semantics and bypass per-entity managed lifecycle/version checks.

### "Accepting a tenantId query param suffices for authorization"

No. Tenant identity must come from a trusted authentication source and security predicates must always be enforced.

### "Sharing an EntityManager and TypedQuery across threads is fine"

No. Never share mutable queries or persistence contexts across threads; scope them per unit of work.

### "setParameter controls which JOINs appear in a query"

No. JOINs must be constructed in the Criteria tree. Parameters supply condition values only.

## 35. Practice exercises

### Exercise 1 — Find products priced at least 1,000,000

**Task:** Create a typed `ParameterExpression` and bind the value.

**Solution:**

```java
ParameterExpression<BigDecimal> min =
    cb.parameter(BigDecimal.class, "minPrice");

cq.where(cb.ge(p.<BigDecimal>get("price"), min));

TypedQuery<Product> query = em.createQuery(cq);
query.setParameter(min, new BigDecimal("1000000.00"));
```

### Exercise 2 — Vary values while preserving query shape

**Task:** Use one minimum-price filter structure for 200000 and 500000.

**Hint:** Create the `CriteriaQuery` and `ParameterExpression<BigDecimal>` once within a unit of work, then create two `TypedQuery` objects or rebind before two executions without altering `price >= ...`.

### Exercise 3 — Find ACTIVE products

```java
ParameterExpression<ProductStatus> state =
    cb.parameter(ProductStatus.class, "state");

cq.where(cb.equal(
    p.<ProductStatus>get("status"),
    state
));

query.setParameter(state, ProductStatus.ACTIVE);
```

Explanation: bind the `ProductStatus` enum, not a string, when the field maps to an enum.

### Exercise 4 — Two-sided price filter

**Task:** User enters `min = 100000` and `max = 500000`.

**Hint:** Create two `BigDecimal` parameters and use `cb.between` or separate `>=` and `<=` predicates; verify `max >= min` before binding.

### Exercise 5 — Status filter omitted

**Task:** If `status` is null, do not filter by status.

**Hint:** Omit the status predicate from `CriteriaQuery`. Never bind null into `p.status = :status` expecting it to turn the filter off.

### Exercise 6 — Find null fields

**Task:** Find products where an optional `description` field is null.

**Hint:** `cb.isNull(p.get("description"))`. That is a structurally different predicate from `cb.equal(path, parameter)`.

### Exercise 7 — Name contains literal `%`

**Task:** User enters `"50%"` and wants an exact substring match.

**Hint:** Create a `LIKE` predicate with an escape character, escape `%`/`_`/escape char in input, then wrap with leading and trailing `%` when binding.

### Exercise 8 — Filter by three Product IDs

**Task:** Use `IN` with three IDs.

**Hint:** Create three `ParameterExpression<Long>` objects and pass them to `CriteriaBuilder.In<Long>.value(parameter)`. Bind each ID on `TypedQuery`. Handle empty lists in domain logic rather than emitting `IN ()`.

### Exercise 9 — Count products by status

**Task:** Count `ACTIVE` products priced at least 500000.

**Hint:**

```java
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<Product> p = cq.from(Product.class);

ParameterExpression<ProductStatus> state =
    cb.parameter(ProductStatus.class, "state");

ParameterExpression<BigDecimal> minPrice =
    cb.parameter(BigDecimal.class, "minPrice");

cq.select(cb.count(p))
  .where(
      cb.equal(p.get("status"), state),
      cb.ge(p.<BigDecimal>get("price"), minPrice)
  );
```

Bind both parameters before calling `getSingleResult()`.

### Exercise 10 — Optional sort field

**Task:** Client selects sorting by `price`, `name`, or `createdAt`.

**Hint:** Use a `switch`/whitelist to select `Path<?>` and `cb.asc`/`desc`. Never pass `"price DESC"` into a `ParameterExpression<String>` expecting an SQL clause.

### Exercise 11 — Bulk price update

**Task:** Increase prices by a fixed adjustment for a group of products.

**Hint:** Use `CriteriaUpdate<Product>`, parameters for new price or adjustment, explicit target predicates, and a transaction. After bulk updates, handle stale persistence context state.

### Exercise 12 — Tenant filter

**Task:** Every query on an endpoint must be scoped to the logged-in user's tenant.

**Hint:** Add a mandatory tenant predicate and bind the tenant ID from the authentication context. Never omit the predicate if a request omits a tenant parameter.

### Exercise 13 — Reusing the same keyword across two fields

**Task:** Search a keyword in `Product.name` or `Category.displayName`.

**Hint:** Create **one** `ParameterExpression<String> keyword`, pass it into both `cb.like(...)` predicates, and bind the escaped pattern once.

### Exercise 14 — Binding the wrong parameter

**Scenario:** A query was built with `minPrice`, yet the caller only holds a `maxPrice` object created in a different query.

**Explanation:** Never bind mismatched parameter objects. Encapsulate `CriteriaQuery` alongside its parameter refs or use disciplined naming at the factory/query-template layer.

### Exercise 15 — Query plan reuse

**Question:** Do two calls with the same `WHERE price >= :min` structure but different values guarantee the database builds only one execution plan?

**Explanation:** Not guaranteed. `ParameterExpression` stabilizes query shape and aids caching, while actual plan reuse depends on the provider, driver, DBMS, parameter-sensitive plans, and configuration.

## 36. Self-check questions

**1. What is `ParameterExpression<T>`?**

A typed parameter expression in Criteria API representing a value slot bound at query execution time.

**2. Which method creates a named parameter?**

`CriteriaBuilder.parameter(Class<T>, String name)`.

**3. Can you create an unnamed parameter?**

Yes, via `CriteriaBuilder.parameter(Class<T>)`; keep the object reference to bind it.

**4. Does ParameterExpression hold a value right when `cb.parameter` is called?**

No. The value is attached separately via `setParameter` on `Query`/`TypedQuery`.

**5. Should you bind by object reference or by name?**

Both work for valid named parameters, though binding by the `ParameterExpression` object keeps a typed link to the constructed structure.

**6. Should you write `cb.parameter(BigDecimal.class, ":minPrice")`?**

No colon is needed. The logical name is `"minPrice"`.

**7. Why is `ParameterExpression<BigDecimal>` better than `ParameterExpression<Double>` for `Product.price`?**

Because the field maps to `BigDecimal` to represent currency accurately and avoid imprecise type conversions.

**8. Can ParameterExpression select an ORDER BY column name?**

No. Field names and sort directions are part of query structure; whitelist fields and construct `orderBy` explicitly.

**9. When searching for NULL fields, is binding null into equal sufficient?**

No. Use `cb.isNull(path)` to express intent cleanly.

**10. If an optional filter is omitted, what should you do?**

Typically omit that filter's predicate and parameter; bind only parameters actually included in the query.

**11. What happens when LIKE input contains `%`?**

`%` is a `LIKE` wildcard; escape it when searching for a literal percent sign.

**12. Which Class argument creates a `Long` ID parameter?**

`Long.class`.

**13. If a query has two `BigDecimal` parameters, must they share one object?**

Not if they represent two distinct logical values. Create separate `minPrice` and `maxPrice` parameters.

**14. When should you reuse the same `ParameterExpression` in multiple places?**

When multiple predicates require the **same logical value**, such as one keyword pattern searched across Product and Category names.

**15. Why shouldn't `ParameterExpression<List<Long>>` be assumed portable for `IN`?**

Generic collections suffer from Java type erasure and collection-parameter binding varies across providers and versions. You can create individual `Long` parameters instead.

**16. Can `ParameterExpression` be used in `HAVING`?**

Yes, for example comparing `COUNT(p) >= :minimumCount`.

**17. Where is a `ParameterExpression` inside a subquery bound?**

On the `Query`/`TypedQuery` executing the enclosing query.

**18. Does `CriteriaUpdate` with parameters increment `@Version` and sync managed entities automatically?**

Not like regular managed updates. Bulk updates have version/lifecycle limitations and can leave the persistence context stale.

**19. Are `setFirstResult` and `setMaxResults` `ParameterExpression`s?**

No. They are pagination methods on `Query`.

**20. Does `ParameterExpression` automatically block users from accessing another tenant's data?**

No. The application must include mandatory security predicates and bind a trusted tenant ID.

**21. What happens if you forget to bind a required parameter?**

The provider can throw an exception at execution time. Every active query parameter must be bound before fetching results.

**22. Should a `TypedQuery` be shared across requests to save resources?**

No. `TypedQuery` is mutable and tied to an `EntityManager`; each unit of work needs its own query/bindings.

**23. Does using `ParameterExpression` eliminate JPQL injection from dynamic field names?**

No. It only binds values; dynamic field names still must be whitelisted and built as trusted structure.

**24. Is `CriteriaBuilder.literal(value)` a parameter awaiting `setParameter`?**

No. It constructs an expression representing an already-known value inside the Criteria tree.

## 37. Summary

**`ParameterExpression<T>` is the central tool for separating query structure from values in Criteria API.** You build entity roots, joins, predicates, grouping, and ordering using `CriteriaBuilder`/`CriteriaQuery`, while creating placeholders with `cb.parameter(Type.class, "name")`. At execution time, `TypedQuery.setParameter(parameter, value)` supplies concrete values for each slot without rebuilding conditions via string concatenation.

To use it effectively:

- **Match parameter types to attribute types:** `BigDecimal` for prices, enums for statuses, `Long` for IDs, `LocalDateTime` for timestamps.
- **Keep parameter objects tied to their query tree** and bind every parameter actually included.
- **Separate structure from data:** field names, JOINs, sort directions, operators, and optional predicates belong to code logic; never try to smuggle JPQL fragments inside parameters.
- **Handle null, `LIKE`, and `IN` per their semantics:** check null with `isNull`, escape wildcards when literal matching is needed, and respect empty lists and bind limits.
- **Keep security and performance in perspective:** parameterization neither optimizes SQL automatically nor replaces authorization, tenant isolation, or validation.
- **Remember bulk DML and transaction limits:** `ParameterExpression` only binds values; it does not give `CriteriaUpdate`/`CriteriaDelete` full managed-entity cascades, callbacks, or optimistic version checks.

When these principles are followed, Criteria API does more than enable dynamic queries — it **draws a clear line between application-controlled query structure and per-execution input values**, forming a maintainable, strongly typed, extensible, and safer JPA repository foundation.
